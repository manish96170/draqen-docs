# Planning, views, content: Documents and collaboration

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 14 tables, 30 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  documents {
    uuid id PK
    uuid workspace_id
    text scope_type
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    uuid cycle_id FK,UK "-> cycles"
    uuid customer_id FK "-> customers"
    uuid parent_id FK "-> documents"
    text title
    text icon "null"
    text sort_key
    jsonb content_json "null"
    text content_text "null"
    bigint content_seq
    bigint last_seq
    bigint snapshot_seq
    text collab_state
    text status
    text visibility
    uuid last_edited_by_id FK "-> users"
    timestamptz last_edited_at "null"
    bool is_folder
    uuid edit_lock_holder FK "-> users"
    timestamptz edit_lock_until "null"
    text edit_lock_conn "null"
    timestamptz edit_lock_since "null"
    int edit_lock_epoch
    timestamptz edit_lock_idle_since "null"
    timestamptz edit_lock_last_beat_at "null"
    bigint content_version
    text content_mode
    text mode_handover "null"
    int word_count
    tsvector search
    timestamptz created_at
    uuid import_job_id FK "-> import_jobs"
    text more_columns "+8 more, see tables doc"
  }
  document_versions {
    uuid id PK
    uuid workspace_id
    int version_no
    text title "null"
    jsonb content_json
    text content_text
    bigint ydoc_seq
    text reason
    text label "null"
    uuid_array authors
    int size_bytes "null"
    timestamptz created_at
    timestamptz updated_at
    uuid document_id FK "-> documents"
  }
  document_comments {
    uuid id PK
    uuid workspace_id
    uuid document_id FK "-> documents"
    uuid parent_id FK "-> document_comments"
    uuid author_id FK "-> workspace_members"
    jsonb body_json
    text body_text
    jsonb anchor "null"
    text quoted_text "null"
    timestamptz resolved_at "null"
    uuid resolved_by_id FK "-> workspace_members"
    timestamptz edited_at "null"
    boolean is_orphaned
    timestamptz created_at
    timestamptz updated_at
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  document_templates {
    uuid id PK
    uuid workspace_id
    text key "null"
    text name
    text description "null"
    text scope_type
    uuid team_id FK "-> teams"
    jsonb content_json
    text suggested_title "null"
    boolean is_system
    text sort_key
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  document_links {
    uuid id PK
    uuid workspace_id
    text target_type
    uuid target_id "null"
    text url "null"
    text link_kind
    timestamptz created_at
    uuid document_id FK "-> documents"
  }
  doc_updates {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid document_id FK "-> documents"
    bigint seq
    bytea update
    text client_id "null"
    uuid user_id "null"
    text origin
    int size_bytes
  }
  doc_snapshots {
    uuid workspace_id
    uuid document_id PK,FK "-> documents"
    bigint seq PK
    bytea state
    bytea state_vector
    int size_bytes "null"
    timestamptz created_at
    text created_by_type
    uuid created_by_id "null"
  }
  doc_rooms {
    uuid workspace_id
    uuid document_id PK,FK "-> documents"
    int connection_count
    int editor_count
    int max_editors
    timestamptz opened_at
    timestamptz last_activity_at
    text state
    text lease_owner "null"
    timestamptz lease_until "null"
    bigint last_seq_seen
  }
  collab_connections {
    uuid workspace_id
    text connection_id PK
    uuid document_id FK "-> documents"
    uuid user_id FK "-> users"
    text member_type
    boolean can_edit
    text display_name
    text color
    text endpoint
    timestamptz connected_at
    timestamptz last_seen_at
    timestamptz perm_checked_at
    timestamptz expires_at
  }
  collab_tickets_used {
    text jti PK
    timestamptz expires_at
  }
  collab_chunks {
    uuid workspace_id
    uuid document_id PK,FK "-> documents"
    text msg_id PK
    smallint idx PK
    smallint total
    uuid user_id FK "-> workspace_members"
    bytea data
    timestamptz expires_at
  }
  doc_edit_requests {
    uuid id PK
    uuid workspace_id
    uuid document_id FK "-> documents"
    uuid requester_id FK "-> workspace_members"
    text message "null"
    text state
    timestamptz created_at
    timestamptz expires_at
    timestamptz notified_at "null"
    timestamptz resolved_at "null"
    uuid resolved_by_id FK "-> workspace_members"
  }
  doc_drafts {
    uuid workspace_id
    uuid document_id PK,FK "-> documents"
    uuid user_id PK,FK "-> workspace_members"
    bigint base_content_version
    int lock_epoch "null"
    bigint seq
    text encoding
    jsonb content_json "null"
    bytea content_z "null"
    bytea content_hash
    int content_bytes
    int compressed_bytes
    text device "null"
    timestamptz updated_at
    timestamptz expires_at
  }
  doc_draft_deltas {
    uuid workspace_id
    uuid document_id PK,FK "-> doc_drafts"
    uuid user_id PK,FK "-> doc_drafts"
    bigint seq PK
    bytea delta
    int bytes
    timestamptz created_at
  }
  customers {
    uuid id PK
  }
  cycles {
    uuid id PK
  }
  import_jobs {
    uuid id PK
  }
  projects {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  users {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  customers |o--o{ documents : "customer_id (tenant)"
  cycles |o--o| documents : "cycle_id (tenant)"
  import_jobs |o--o{ documents : "import_job_id (tenant)"
  documents |o--o{ documents : "parent_id (tenant)"
  projects |o--o{ documents : "project_id (tenant)"
  teams |o--o{ documents : "team_id (tenant)"
  users |o--o{ documents : "last_edited_by_id"
  users |o--o{ documents : "edit_lock_holder"
  documents ||--o{ document_versions : "document_id (tenant)"
  documents ||--o{ document_comments : "document_id (tenant)"
  document_comments |o--o{ document_comments : "parent_id (tenant)"
  workspace_members ||--o{ document_comments : "author_id (tenant)"
  workspace_members |o--o{ document_comments : "resolved_by_id (tenant)"
  teams |o--o{ document_templates : "team_id (tenant)"
  documents ||--o{ document_links : "document_id (tenant)"
  documents ||--o{ doc_updates : "document_id (tenant)"
  documents ||--o{ doc_snapshots : "document_id (tenant)"
  documents ||--o| doc_rooms : "document_id (tenant)"
  workspace_members ||--o{ collab_connections : "user_id (tenant)"
  documents ||--o{ collab_connections : "document_id (tenant)"
  users ||--o{ collab_connections : "user_id"
  documents ||--o{ collab_chunks : "document_id (tenant)"
  workspace_members ||--o{ collab_chunks : "user_id (tenant)"
  documents ||--o{ doc_edit_requests : "document_id (tenant)"
  workspace_members ||--o{ doc_edit_requests : "requester_id (tenant)"
  workspace_members |o--o{ doc_edit_requests : "resolved_by_id (tenant)"
  documents ||--o{ doc_drafts : "document_id (tenant)"
  workspace_members ||--o{ doc_drafts : "user_id (tenant)"
  doc_drafts ||--o{ doc_draft_deltas : "document_id, user_id (tenant)"
  doc_rooms ||..o{ collab_connections : "connections (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`documents`](../tables/04-planning-views-content.md#documents) | 44 | `id` | 8 | 12 | - |
| [`document_versions`](../tables/04-planning-views-content.md#document_versions) | 14 | `id` | 1 | 0 | - |
| [`document_comments`](../tables/04-planning-views-content.md#document_comments) | 19 | `id` | 4 | 1 | - |
| [`document_templates`](../tables/04-planning-views-content.md#document_templates) | 18 | `id` | 1 | 0 | - |
| [`document_links`](../tables/04-planning-views-content.md#document_links) | 8 | `id` | 1 | 0 | - |
| [`doc_updates`](../tables/04-planning-views-content.md#doc_updates) | 10 | `created_at`, `id` | 1 | 0 | partitioned |
| [`doc_snapshots`](../tables/04-planning-views-content.md#doc_snapshots) | 9 | `document_id`, `seq` | 1 | 0 | - |
| [`doc_rooms`](../tables/04-planning-views-content.md#doc_rooms) | 11 | `document_id` | 1 | 1 | ephemeral |
| [`collab_connections`](../tables/04-planning-views-content.md#collab_connections) | 13 | `connection_id` | 4 | 0 | ephemeral |
| [`collab_tickets_used`](../tables/04-planning-views-content.md#collab_tickets_used) | 2 | `jti` | 0 | 0 | ephemeral |
| [`collab_chunks`](../tables/04-planning-views-content.md#collab_chunks) | 8 | `document_id`, `msg_id`, `idx` | 2 | 0 | ephemeral |
| [`doc_edit_requests`](../tables/04-planning-views-content.md#doc_edit_requests) | 11 | `id` | 3 | 0 | - |
| [`doc_drafts`](../tables/04-planning-views-content.md#doc_drafts) | 15 | `document_id`, `user_id` | 2 | 1 | - |
| [`doc_draft_deltas`](../tables/04-planning-views-content.md#doc_draft_deltas) | 7 | `document_id`, `user_id`, `seq` | 1 | 0 | append-only, ephemeral |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
