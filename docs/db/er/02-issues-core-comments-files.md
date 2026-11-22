# Issues core: Comments, reactions, mentions, files, attachments

Domain `issues-core` (data-model file `02-issues-core.md`). 6 tables, 18 relationships drawn, 4 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  comments {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid parent_comment_id FK "-> comments"
    text author_type
    uuid author_id "null"
    text visibility
    jsonb body_json
    text body_text
    text source_lang "null"
    text source
    uuid email_message_id FK "-> email_messages"
    timestamptz customer_seen_at "null"
    text anchor_field "null"
    uuid anchor_mark_id "null"
    text anchor_quote "null"
    text anchor_state "null"
    timestamptz exposed_at "null"
    timestamptz edited_at "null"
    timestamptz resolved_at "null"
    uuid resolved_by_id FK "-> workspace_members"
    uuid merged_from_issue_id "null"
    text sent_translation_lang "null"
    jsonb sent_translation_json "null"
    text sent_translation_provider "null"
    text origin
    text origin_source "null"
    uuid import_job_id FK "-> import_jobs"
    tsvector search
    int version
    timestamptz deleted_at "null"
    text deleted_by_type "null"
    uuid deleted_by_id "null"
    timestamptz created_at
    timestamptz updated_at
  }
  reactions {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    text target_type
    uuid target_id
    uuid user_id FK "-> workspace_members"
    text emoji
    timestamptz created_at
  }
  mentions {
    uuid workspace_id
    text entity_type PK
    uuid entity_id PK
    uuid issue_id FK "-> issues"
    uuid user_id PK,FK "-> workspace_members"
    text visibility
    uuid actor_id "null"
    timestamptz created_at
  }
  files {
    uuid id PK
    uuid workspace_id
    text storage_key UK
    text filename
    text mime_type
    bigint size_bytes
    bytea sha256 "null"
    text purpose
    text status
    text scan_status
    text scan_engine "null"
    timestamptz scanned_at "null"
    int width "null"
    int height "null"
    text extract_status "null"
    text extracted_text "null"
    tsvector extracted_search "null"
    text uploaded_by_type
    uuid uploaded_by_id "null"
    text importance
    uuid marked_by_id FK "-> workspace_members"
    timestamptz marked_at "null"
    timestamptz deleted_at "null"
    timestamptz created_at
  }
  rich_text_file_refs {
    uuid workspace_id
    uuid file_id PK,FK "-> files"
    text entity_type PK
    uuid entity_id PK
    uuid issue_id FK "-> issues"
    text visibility
    timestamptz created_at
  }
  attachments {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid comment_id FK "-> comments"
    text kind
    uuid file_id FK "-> files"
    text url "null"
    text title "null"
    text visibility
    text source
    text created_by_type
    uuid created_by_id "null"
    text origin
    text origin_source "null"
    uuid import_job_id FK "-> import_jobs"
    timestamptz deleted_at "null"
    timestamptz created_at
  }
  import_jobs {
    uuid id PK
  }
  issues {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  email_messages {
    uuid id PK
  }
  import_jobs |o--o{ comments : "import_job_id (tenant)"
  issues ||--o{ comments : "issue_id (tenant)"
  comments |o--o{ comments : "parent_comment_id (tenant)"
  workspace_members |o--o{ comments : "resolved_by_id (tenant)"
  email_messages |o--o{ comments : "email_message_id (tenant)"
  issues |o--o{ reactions : "issue_id (tenant)"
  workspace_members ||--o{ reactions : "user_id (tenant)"
  issues |o--o{ mentions : "issue_id (tenant)"
  workspace_members ||--o{ mentions : "user_id (tenant)"
  workspace_members |o--o{ files : "marked_by_id (tenant)"
  files ||--o{ rich_text_file_refs : "file_id (tenant)"
  issues ||--o{ rich_text_file_refs : "issue_id (tenant)"
  import_jobs |o--o{ attachments : "import_job_id (tenant)"
  issues ||--o{ attachments : "issue_id (tenant)"
  comments |o--o{ attachments : "comment_id (tenant)"
  files |o--o{ attachments : "file_id (tenant)"
  comments ||..o{ reactions : "react (erd)"
  comments ||..o{ mentions : "mention (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`comments`](../tables/02-issues-core.md#comments) | 35 | `id` | 5 | 6 | - |
| [`reactions`](../tables/02-issues-core.md#reactions) | 8 | `id` | 3 | 0 | - |
| [`mentions`](../tables/02-issues-core.md#mentions) | 8 | `entity_type`, `entity_id`, `user_id` | 3 | 0 | - |
| [`files`](../tables/02-issues-core.md#files) | 24 | `id` | 1 | 11 | - |
| [`rich_text_file_refs`](../tables/02-issues-core.md#rich_text_file_refs) | 7 | `entity_type`, `entity_id`, `file_id` | 2 | 0 | - |
| [`attachments`](../tables/02-issues-core.md#attachments) | 17 | `id` | 4 | 1 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
