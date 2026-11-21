# Planning, views, content: Knowledge base and planning history

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 14 tables, 22 relationships drawn, 4 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  kb_sites {
    uuid id PK
    uuid workspace_id UK
    boolean is_public_enabled
    text public_slug UK
    text custom_domain "null"
    timestamptz domain_verified_at "null"
    text domain_txt_token "null"
    timestamptz domain_check_at "null"
    text domain_status
    jsonb renderer_state
    text default_language
    text_array enabled_languages
    jsonb seo
    bigint content_version
    jsonb layout
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  kb_categories {
    uuid id PK
    uuid workspace_id
    uuid parent_id FK "-> kb_categories"
    text slug
    text language
    uuid translation_group_id FK "-> kb_translation_groups"
    text name
    text description "null"
    text icon "null"
    text audience
    text sort_key
    int article_count
    text path
    smallint depth
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
  }
  kb_translation_groups {
    uuid id PK
    uuid workspace_id
    text default_language
    text kind
    timestamptz created_at
    timestamptz updated_at
  }
  kb_articles {
    uuid id PK
    uuid workspace_id
    uuid category_id FK "-> kb_categories"
    uuid translation_group_id FK "-> kb_translation_groups"
    text language
    text slug
    text audience
    text status
    text title
    text summary "null"
    jsonb body_json "null"
    text body_text "null"
    text_array tags
    regconfig search_config
    tsvector search
    uuid published_version_id FK "-> kb_article_versions"
    uuid draft_version_id FK "-> kb_article_versions"
    timestamptz published_at "null"
    timestamptz scheduled_publish_at "null"
    uuid owner_id FK "-> users"
    timestamptz review_due_at "null"
    bool is_machine_translated_draft
    uuid source_article_id "null"
    bigint view_count
    int helpful_yes
    int helpful_no
    text etag
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  kb_article_versions {
    uuid id PK
    uuid workspace_id
    uuid article_id FK "-> kb_articles"
    int version_no
    text state
    text title
    text summary "null"
    jsonb body_json
    text body_text
    uuid category_id FK "-> kb_categories"
    text audience
    uuid author_id FK "-> workspace_members"
    uuid reviewer_id FK "-> workspace_members"
    text review_state "null"
    text review_comment "null"
    text change_note "null"
    boolean machine_translated
    uuid source_version_id FK "-> kb_article_versions"
    text review_hash "null"
    boolean reviewed_human
    timestamptz created_at
  }
  kb_audience_scopes {
    uuid id PK
    uuid workspace_id
    text target_type
    uuid target_id
    text scope_type
    uuid scope_id
    timestamptz created_at
    timestamptz updated_at
  }
  kb_feedback {
    uuid id PK
    uuid workspace_id
    uuid article_id FK "-> kb_articles"
    boolean helpful
    text comment "null"
    uuid user_id FK "-> workspace_members"
    bytea session_hash "null"
    text channel
    text language "null"
    uuid article_version_id FK "-> kb_article_versions"
    timestamptz handled_at "null"
    timestamptz created_at
  }
  kb_search_log {
    uuid id PK
    uuid workspace_id
    timestamptz created_at PK
    text query
    text normalized_query
    text language "null"
    text channel
    int result_count
    uuid clicked_article_id "null"
    uuid user_id "null"
    bytea session_hash "null"
  }
  kb_deflections {
    uuid id PK
    uuid workspace_id
    bytea session_hash "null"
    uuid user_id FK "-> workspace_members"
    uuid_array suggested_article_ids
    timestamptz shown_at
    text outcome
    uuid article_id FK "-> kb_articles"
    uuid issue_id FK "-> issues"
    text query_text "null"
    timestamptz created_at
  }
  kb_article_stats_daily {
    uuid workspace_id
    uuid article_id PK,FK "-> kb_articles"
    date stat_date PK
    text channel PK
    int views
    int unique_viewers
    int helpful_yes
    int helpful_no
    int search_clicks
    int deflected
    int inserted_in_replies
  }
  kb_daily_stats {
    uuid workspace_id PK
    date stat_date PK
    text language PK
    text channel PK
    int searches
    int searches_no_result
    int suggestions_shown
    int deflected
    int tickets_after_suggestion
  }
  kb_slug_redirects {
    uuid workspace_id PK
    text language PK
    text old_path PK
    text target_type
    uuid target_id
    timestamptz created_at
  }
  kb_event_buffer {
    bigserial id PK
    uuid workspace_id
    uuid article_id
    text kind
    text channel
    text language "null"
    bytea session_hash "null"
    timestamptz created_at
  }
  planning_events {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    text entity_kind
    uuid entity_id
    text event_type
    text actor_type
    uuid actor_id "null"
    uuid change_group_id
    bigint sync_id
    text visibility
    jsonb payload
  }
  users {
    uuid id PK
  }
  versions {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  kb_translation_groups |o--o{ kb_categories : "translation_group_id (tenant)"
  kb_categories |o--o{ kb_categories : "parent_id (tenant)"
  kb_categories |o--o{ kb_articles : "category_id (tenant)"
  kb_article_versions |o--o{ kb_articles : "draft_version_id (tenant)"
  kb_article_versions |o--o{ kb_articles : "published_version_id (tenant)"
  kb_translation_groups ||--o{ kb_articles : "translation_group_id (tenant)"
  users |o--o{ kb_articles : "owner_id"
  versions |o--o{ kb_article_versions : "source_version_id (tenant)"
  kb_articles ||--o{ kb_article_versions : "article_id (tenant)"
  kb_categories |o--o{ kb_article_versions : "category_id (tenant)"
  workspace_members |o--o{ kb_article_versions : "author_id (tenant)"
  workspace_members |o--o{ kb_article_versions : "reviewer_id (tenant)"
  kb_article_versions |o--o{ kb_article_versions : "source_version_id (tenant)"
  workspace_members |o--o{ kb_feedback : "user_id (tenant)"
  kb_articles ||--o{ kb_feedback : "article_id (tenant)"
  kb_article_versions |o--o{ kb_feedback : "article_version_id (tenant)"
  workspace_members |o--o{ kb_deflections : "user_id (tenant)"
  issues |o--o{ kb_deflections : "issue_id (tenant)"
  kb_articles |o--o{ kb_deflections : "article_id (tenant)"
  kb_articles ||--o{ kb_article_stats_daily : "article_id (tenant)"
  kb_sites ||..o{ kb_categories : "has (erd)"
  kb_articles ||..o{ kb_audience_scopes : "restricted (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`kb_sites`](../tables/04-planning-views-content.md#kb_sites) | 18 | `id` | 0 | 1 | - |
| [`kb_categories`](../tables/04-planning-views-content.md#kb_categories) | 19 | `id` | 3 | 3 | - |
| [`kb_translation_groups`](../tables/04-planning-views-content.md#kb_translation_groups) | 6 | `id` | 0 | 2 | - |
| [`kb_articles`](../tables/04-planning-views-content.md#kb_articles) | 34 | `id` | 5 | 5 | - |
| [`kb_article_versions`](../tables/04-planning-views-content.md#kb_article_versions) | 21 | `id` | 6 | 4 | - |
| [`kb_audience_scopes`](../tables/04-planning-views-content.md#kb_audience_scopes) | 8 | `id` | 1 | 0 | - |
| [`kb_feedback`](../tables/04-planning-views-content.md#kb_feedback) | 12 | `id` | 3 | 0 | - |
| [`kb_search_log`](../tables/04-planning-views-content.md#kb_search_log) | 11 | `created_at`, `id` | 0 | 0 | partitioned |
| [`kb_deflections`](../tables/04-planning-views-content.md#kb_deflections) | 11 | `id` | 3 | 0 | - |
| [`kb_article_stats_daily`](../tables/04-planning-views-content.md#kb_article_stats_daily) | 11 | `article_id`, `stat_date`, `channel` | 1 | 0 | - |
| [`kb_daily_stats`](../tables/04-planning-views-content.md#kb_daily_stats) | 9 | `workspace_id`, `stat_date`, `language`, `channel` | 0 | 0 | - |
| [`kb_slug_redirects`](../tables/04-planning-views-content.md#kb_slug_redirects) | 6 | `workspace_id`, `language`, `old_path` | 0 | 0 | - |
| [`kb_event_buffer`](../tables/04-planning-views-content.md#kb_event_buffer) | 8 | `id` | 0 | 0 | ephemeral |
| [`planning_events`](../tables/04-planning-views-content.md#planning_events) | 12 | `created_at`, `id` | 0 | 0 | append-only, audit, partitioned |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
