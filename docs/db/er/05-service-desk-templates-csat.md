# Service desk: Canned responses, macros, CSAT

Domain `service-desk` (data-model file `05-service-desk.md`). 8 tables, 20 relationships drawn, 6 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  canned_response_categories {
    uuid id PK
    uuid workspace_id
    jsonb name
    uuid team_id FK "-> teams"
    text sort_key
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  canned_responses {
    uuid id PK
    uuid workspace_id
    text scope
    uuid team_id FK "-> teams"
    uuid owner_id "null"
    uuid category_id FK "-> canned_response_categories"
    text title
    text shortcut "null"
    text default_language FK "-> languages"
    text_array merge_fields
    text visibility
    boolean is_active
    int usage_count
    timestamptz last_used_at "null"
    text sort_key
    int version
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  canned_response_translations {
    uuid canned_response_id PK,FK "-> canned_responses"
    text language_code PK,FK "-> languages"
    text subject "null"
    jsonb body_json
    text body_text
    boolean is_machine_translated
  }
  macros {
    uuid id PK
    uuid workspace_id
    text scope
    uuid team_id FK "-> teams"
    uuid owner_id "null"
    text name
    text description "null"
    jsonb actions
    text shortcut "null"
    boolean is_active
    boolean is_valid
    jsonb validation_errors "null"
    int usage_count
    timestamptz last_used_at "null"
    text sort_key
    int version
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  template_usage_daily {
    uuid workspace_id PK
    text entity_type PK
    uuid entity_id PK
    date day PK
    uuid team_id "null"
    uuid user_id PK
    int uses
    int csat_sum
    int csat_count
    text team_key PK
  }
  csat_survey_templates {
    uuid id PK
    uuid workspace_id
    text name
    uuid team_id FK "-> teams"
    boolean is_default
    smallint scale_max
    jsonb question
    jsonb comment_prompt "null"
    jsonb thanks_message "null"
    boolean allow_comment
    smallint comment_required_below "null"
    boolean deliver_email
    boolean deliver_in_ticket
    smallint expires_after_days
    text email_template_key
    int version
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  csat_surveys {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid template_id
    uuid team_id FK "-> teams"
    uuid customer_id FK "-> customers"
    uuid recipient_user_id FK "-> users"
    citext recipient_email "null"
    uuid agent_id "null"
    text language_code FK "-> languages"
    text state
    text skip_reason "null"
    timestamptz scheduled_at
    timestamptz sent_at "null"
    timestamptz answered_at "null"
    timestamptz expires_at
    bytea token_hash UK
    uuid delivery_email_message_id FK "-> email_messages"
    timestamptz in_ticket_shown_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  csat_responses {
    uuid id PK
    uuid workspace_id
    uuid survey_id
    uuid issue_id FK "-> issues"
    uuid team_id FK "-> teams"
    uuid customer_id FK "-> customers"
    uuid agent_id "null"
    smallint score
    text comment_text "null"
    text source
    text language_code "null"
    uuid answered_by_id FK "-> users"
    bytea ip_hash "null"
    timestamptz created_at
    timestamptz updated_at
  }
  teams {
    uuid id PK
  }
  languages {
    text code PK
  }
  customers {
    uuid id PK
  }
  email_messages {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  users {
    uuid id PK
  }
  teams |o--o{ canned_response_categories : "team_id (tenant)"
  canned_response_categories |o--o{ canned_responses : "category_id (tenant)"
  teams |o--o{ canned_responses : "team_id (tenant)"
  languages ||--o{ canned_responses : "default_language"
  canned_responses ||--o{ canned_response_translations : "canned_response_id"
  languages ||--o{ canned_response_translations : "language_code"
  teams |o--o{ macros : "team_id (tenant)"
  teams |o--o{ csat_survey_templates : "team_id (tenant)"
  customers |o--o{ csat_surveys : "customer_id (tenant)"
  email_messages |o--o{ csat_surveys : "delivery_email_message_id (tenant)"
  issues ||--o{ csat_surveys : "issue_id (tenant)"
  users |o--o{ csat_surveys : "recipient_user_id"
  teams ||--o{ csat_surveys : "team_id (tenant)"
  languages ||--o{ csat_surveys : "language_code"
  users |o--o{ csat_responses : "answered_by_id"
  customers |o--o{ csat_responses : "customer_id (tenant)"
  issues ||--o{ csat_responses : "issue_id (tenant)"
  teams ||--o{ csat_responses : "team_id (tenant)"
  csat_survey_templates ||..o{ csat_surveys : "used (erd)"
  csat_surveys ||..o{ csat_responses : "answered (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`canned_response_categories`](../tables/05-service-desk.md#canned_response_categories) | 8 | `id` | 1 | 1 | - |
| [`canned_responses`](../tables/05-service-desk.md#canned_responses) | 19 | `id` | 3 | 1 | - |
| [`canned_response_translations`](../tables/05-service-desk.md#canned_response_translations) | 6 | `canned_response_id`, `language_code` | 2 | 0 | - |
| [`macros`](../tables/05-service-desk.md#macros) | 19 | `id` | 1 | 0 | - |
| [`template_usage_daily`](../tables/05-service-desk.md#template_usage_daily) | 10 | `workspace_id`, `entity_type`, `entity_id`, `day`, `team_key`, `user_id` | 0 | 0 | - |
| [`csat_survey_templates`](../tables/05-service-desk.md#csat_survey_templates) | 19 | `id` | 1 | 1 | - |
| [`csat_surveys`](../tables/05-service-desk.md#csat_surveys) | 21 | `id` | 7 | 1 | - |
| [`csat_responses`](../tables/05-service-desk.md#csat_responses) | 15 | `id` | 5 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
