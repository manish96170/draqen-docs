# Service desk: Email channel, intake, presence

Domain `service-desk` (data-model file `05-service-desk.md`). 11 tables, 29 relationships drawn, 11 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  email_domains {
    uuid id PK
    uuid workspace_id
    citext domain UK
    uuid integration_id FK "-> integrations"
    text status
    text spf_status
    text dkim_status
    text dmarc_status
    jsonb dns_records
    timestamptz last_checked_at "null"
    timestamptz verified_at "null"
    timestamptz next_check_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  intake_sources {
    uuid id PK
    uuid workspace_id
    text kind
    text name
    uuid team_id FK "-> teams"
    uuid issue_type_id FK "-> issue_types"
    uuid integration_id FK "-> integrations"
    uuid template_id FK "-> issue_templates"
    smallint default_priority "null"
    uuid default_assignee_id "null"
    uuid initial_status_id "null"
    text default_visibility
    boolean is_enabled
    jsonb config
    timestamptz last_received_at "null"
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  email_addresses {
    uuid id PK
    uuid workspace_id
    uuid intake_source_id FK "-> intake_sources"
    citext address UK
    text display_name "null"
    uuid domain_id FK "-> email_domains"
    text inbound_mode
    uuid inbound_integration_id FK "-> integrations"
    text inbound_state
    timestamptz inbound_last_polled_at "null"
    text inbound_cursor "null"
    text inbound_last_error "null"
    uuid outbound_integration_id FK "-> integrations"
    text reply_to_mode
    text sender_policy
    text unknown_sender_action
    boolean send_ack
    text ack_template_key
    jsonb signature_json "null"
    text signature_text "null"
    int max_attachment_bytes
    boolean is_enabled
    timestamptz created_at
    timestamptz updated_at
  }
  email_messages {
    uuid id PK
    uuid workspace_id
    text direction
    text purpose
    text template_key "null"
    uuid notification_id "null"
    text status
    text status_detail "null"
    uuid email_address_id FK "-> email_addresses"
    uuid issue_id FK "-> issues"
    uuid comment_id FK "-> comments"
    text match_method "null"
    text message_id_header
    text in_reply_to "null"
    text_array references_ids
    text thread_key "null"
    citext from_address
    text from_name "null"
    jsonb to_addrs
    jsonb cc_addrs
    jsonb bcc_addrs
    citext reply_to_address "null"
    text subject "null"
    text body_text "null"
    boolean body_has_html
    text raw_s3_key "null"
    int raw_size_bytes "null"
    bytea raw_sha256 "null"
    boolean is_auto_submitted
    text auto_reason "null"
    real spam_score "null"
    text provider "null"
    text provider_message_id "null"
    smallint attempts
    timestamptz next_attempt_at "null"
    uuid marked_by_id FK "-> users"
    text more_columns "+15 more, see tables doc"
  }
  email_message_attachments {
    uuid id PK
    uuid workspace_id
    uuid email_message_id PK,FK "-> email_messages"
    uuid file_id PK,FK "-> files"
    uuid attachment_id FK "-> attachments"
    text content_id "null"
    text disposition
    text original_filename "null"
    text skipped_reason "null"
    timestamptz created_at
    timestamptz updated_at
  }
  issue_email_participants {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    citext email
    text name "null"
    text role
    uuid contact_id FK "-> customer_contacts"
    uuid user_id FK "-> users"
    uuid added_from_message_id FK "-> email_messages"
    boolean is_muted
    timestamptz removed_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  email_suppressions {
    uuid id PK
    uuid workspace_id
    citext address
    text reason
    uuid integration_id FK "-> integrations"
    uuid source_message_id FK "-> email_messages"
    timestamptz expires_at "null"
    uuid created_by_id FK "-> users"
    timestamptz released_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  email_loop_state {
    uuid workspace_id PK
    citext sender_address PK
    timestamptz window_started_at
    int inbound_count
    timestamptz blocked_until "null"
    timestamptz last_ack_at "null"
    smallint auto_reply_count_24h
    timestamptz updated_at
  }
  presence {
    uuid id PK
    uuid workspace_id PK
    uuid issue_id PK,FK "-> issues"
    uuid user_id PK,FK "-> users"
    text state
    text composing_visibility "null"
    text client_id PK
    timestamptz heartbeat_at
    timestamptz expires_at
    timestamptz created_at
    timestamptz updated_at
  }
  email_templates {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    text event_key
    text language_code FK "-> languages"
    text subject
    jsonb body_json
    text body_html
    text body_text
    boolean is_enabled
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  queue_rr_state {
    uuid team_id PK,FK "-> teams"
    uuid last_user_id FK "-> users"
    timestamptz updated_at
    uuid workspace_id PK
  }
  integrations {
    uuid id PK
  }
  issue_types {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  issue_templates {
    uuid id PK
  }
  comments {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  users {
    uuid id PK
  }
  attachments {
    uuid id PK
  }
  files {
    uuid id PK
  }
  customer_contacts {
    uuid id PK
  }
  languages {
    text code PK
  }
  integrations |o--o{ email_domains : "integration_id (tenant)"
  integrations |o--o{ intake_sources : "integration_id (tenant)"
  issue_types |o--o{ intake_sources : "issue_type_id (tenant)"
  teams ||--o{ intake_sources : "team_id (tenant)"
  issue_templates |o--o{ intake_sources : "template_id (tenant)"
  email_domains |o--o{ email_addresses : "domain_id (tenant)"
  intake_sources ||--o{ email_addresses : "intake_source_id (tenant)"
  integrations |o--o{ email_addresses : "inbound_integration_id (tenant)"
  integrations |o--o{ email_addresses : "outbound_integration_id (tenant)"
  comments |o--o{ email_messages : "comment_id (tenant)"
  email_addresses |o--o{ email_messages : "email_address_id (tenant)"
  issues |o--o{ email_messages : "issue_id (tenant)"
  users |o..o{ email_messages : "marked_by_id"
  attachments |o--o{ email_message_attachments : "attachment_id (tenant)"
  email_messages ||--o{ email_message_attachments : "email_message_id (tenant)"
  files ||--o{ email_message_attachments : "file_id (tenant)"
  email_messages |o--o{ issue_email_participants : "added_from_message_id (tenant)"
  customer_contacts |o--o{ issue_email_participants : "contact_id (tenant)"
  issues ||--o{ issue_email_participants : "issue_id (tenant)"
  users |o--o{ issue_email_participants : "user_id"
  email_messages |o--o{ email_suppressions : "source_message_id (tenant)"
  integrations |o--o{ email_suppressions : "integration_id (tenant)"
  users |o..o{ email_suppressions : "created_by_id"
  issues ||--o{ presence : "issue_id (tenant)"
  users ||--o{ presence : "user_id"
  teams |o--o{ email_templates : "team_id (tenant)"
  languages ||--o{ email_templates : "language_code"
  users |o--o{ queue_rr_state : "last_user_id"
  teams ||--o| queue_rr_state : "team_id (tenant)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`email_domains`](../tables/05-service-desk.md#email_domains) | 14 | `id` | 1 | 1 | - |
| [`intake_sources`](../tables/05-service-desk.md#intake_sources) | 18 | `id` | 4 | 2 | - |
| [`email_addresses`](../tables/05-service-desk.md#email_addresses) | 24 | `id` | 4 | 1 | - |
| [`email_messages`](../tables/05-service-desk.md#email_messages) | 51 | `id` | 4 | 6 | - |
| [`email_message_attachments`](../tables/05-service-desk.md#email_message_attachments) | 11 | `email_message_id`, `file_id` | 3 | 0 | - |
| [`issue_email_participants`](../tables/05-service-desk.md#issue_email_participants) | 13 | `id` | 4 | 0 | - |
| [`email_suppressions`](../tables/05-service-desk.md#email_suppressions) | 11 | `id` | 3 | 0 | instance-level |
| [`email_loop_state`](../tables/05-service-desk.md#email_loop_state) | 8 | `workspace_id`, `sender_address` | 0 | 0 | ephemeral |
| [`presence`](../tables/05-service-desk.md#presence) | 11 | `workspace_id`, `issue_id`, `user_id` | 2 | 0 | ephemeral |
| [`email_templates`](../tables/05-service-desk.md#email_templates) | 13 | `id` | 2 | 0 | - |
| [`queue_rr_state`](../tables/05-service-desk.md#queue_rr_state) | 4 | `workspace_id`, `team_id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
