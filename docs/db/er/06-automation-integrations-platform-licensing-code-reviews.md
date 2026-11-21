# Automation, integrations, platform: Licences, abuse state, code reviews

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 14 tables, 20 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  deployment_licences {
    uuid id PK
    uuid workspace_id
    text hosting
    boolean ban_enforced
    text source
    uuid license_id FK "-> licenses"
    text state
    timestamptz trial_started_at
    timestamptz trial_ends_at
    timestamptz grace_ends_at "null"
    timestamptz banned_at "null"
    timestamptz state_changed_at
    bytea install_record "null"
    text instance_fingerprint "null"
    boolean is_current
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_account_state {
    uuid id PK
    uuid workspace_id
    text scope_type
    uuid scope_id
    text state
    text source
    uuid deployment_licence_id FK "-> deployment_licences"
    timestamptz trial_started_at "null"
    timestamptz trial_ends_at "null"
    timestamptz grace_started_at "null"
    timestamptz grace_ends_at "null"
    timestamptz banned_at "null"
    text ban_reason_code "null"
    text ban_note "null"
    boolean allow_export
    uuid granted_by_id FK "-> users"
    timestamptz granted_at "null"
    timestamptz expires_at "null"
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  ban_events {
    uuid id PK
    uuid workspace_id "null"
    uuid deployment_licence_id FK "-> deployment_licences"
    text scope_type "null"
    text scope_id "null"
    text event
    text from_state "null"
    text to_state "null"
    text actor_kind
    uuid actor_user_id FK "-> users"
    text reason_code
    text note "null"
    boolean allow_export "null"
    text request_id "null"
    text ip "null"
    timestamptz created_at
  }
  account_identifiers {
    uuid id PK
    uuid workspace_id
    text kind
    bytea hash
    smallint pepper_version
    text standing
    timestamptz first_seen_at
    timestamptz last_seen_at
    timestamptz retain_until "null"
  }
  trial_abuse_signals {
    uuid id PK
    uuid workspace_id
    uuid new_workspace_id
    uuid matched_workspace_id
    text matched_standing
    numeric score
    jsonb evidence
    text status
    boolean needs_review
    timestamptz notified_at "null"
    uuid reviewed_by_id FK "-> users"
    timestamptz reviewed_at "null"
    text review_note "null"
    timestamptz retain_until "null"
    timestamptz created_at
    timestamptz updated_at
  }
  automation_detections {
    uuid id PK
    uuid workspace_id "null"
    text scope_type "null"
    text scope_id "null"
    uuid user_id FK "-> users"
    uuid session_id "null"
    uuid api_key_id FK "-> api_keys"
    text actor_type
    jsonb signals
    smallint score
    bytea client_fingerprint_hash "null"
    inet ip "null"
    text user_agent "null"
    text method "null"
    text route "null"
    boolean was_banned_scope
    text action_taken
    text dedupe_key UK
    int occurrences
    timestamptz first_seen_at
    timestamptz last_seen_at
    text review_status
    uuid reviewed_by_id FK "-> users"
    timestamptz reviewed_at "null"
    timestamptz retain_until
    timestamptz created_at
  }
  git_pull_requests {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid integration_id FK "-> integrations"
    uuid repo_link_id
    text provider
    text provider_repo_id
    text repo_full_name
    bigint number
    text external_id "null"
    text url
    text title
    text author_external "null"
    uuid author_user_id FK "-> users"
    boolean author_is_bot
    text state
    boolean draft
    text head_branch "null"
    text base_branch "null"
    text head_sha "null"
    text base_sha "null"
    text review_state
    int approvals_count
    int approvals_required "null"
    text checks_state
    jsonb checks_summary "null"
    text merge_state
    int merge_queue_position "null"
    int total_additions
    int total_deletions
    int total_files
    int impl_additions
    uuid primary_issue_id FK "-> issues"
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    text more_columns "+28 more, see tables doc"
  }
  git_pr_reviewers {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid pr_id
    text reviewer_kind
    text reviewer_external
    uuid reviewer_user_id FK "-> users"
    boolean is_bot
    text via_team "null"
    int team_member_count "null"
    text status
    timestamptz requested_at "null"
    timestamptz reviewed_at "null"
    text last_review_sha "null"
  }
  review_threads_sync {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid pr_id
    text provider_thread_id
    text root_comment_id "null"
    text kind
    text path "null"
    text side "null"
    int line "null"
    int start_line "null"
    boolean outdated
    boolean resolved
    int comment_count
    timestamptz last_comment_at "null"
    text last_comment_author_external "null"
    boolean last_comment_is_bot
  }
  review_user_state {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid user_id FK "-> users"
    uuid pr_id
    timestamptz last_seen_at "null"
    text last_seen_head_sha "null"
    timestamptz last_seen_comment_at "null"
    text snooze_mode "null"
    timestamptz snooze_until "null"
    timestamptz snoozed_at "null"
    timestamptz snooze_baseline_comment_at "null"
    jsonb reviewed_paths
    int version
  }
  review_preferences {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid user_id FK "-> users"
    boolean enabled
    text_array tab_order
    jsonb list_display
    boolean include_team_requests_in_list
    boolean count_team_requests_in_badge
    text merge_strategy
    boolean auto_convert_drafts
    text diff_layout
    boolean structural_highlight
    boolean hide_test
    boolean hide_generated
    boolean hide_reviewed
    text code_theme_light
    text code_theme_dark
    boolean theme_use_background
    boolean show_diagonal_lines
    smallint font_size
    smallint line_height
    text notif_comments
    boolean notif_review_requests
    boolean notif_team_review_requests
    boolean notif_checks
    text open_prs_in
    int version
  }
  repo_review_settings {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid repo_link_id UK
    boolean ai_allowed
    uuid ai_allowed_by_id FK "-> users"
    timestamptz ai_allowed_at "null"
    boolean allow_merge_from_draqen
    boolean secret_scan "null"
    jsonb category_overrides
    jsonb attr_rules "null"
    text attr_rules_sha "null"
    timestamptz attr_rules_fetched_at "null"
    boolean attr_rules_truncated
    text_array trusted_extension_authors
    text_array allowed_merge_methods
    timestamptz merge_methods_checked_at "null"
    boolean hook_has_review_events
    int version
  }
  review_guides {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid pr_id
    text head_sha
    smallint prompt_version
    text model_id
    text status
    text error_code "null"
    uuid requested_by_id FK "-> users"
    text trigger
    jsonb sections "null"
    jsonb risk_areas "null"
    int input_tokens "null"
    int output_tokens "null"
    timestamptz generated_at "null"
  }
  review_cache_entries {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    uuid repo_link_id
    uuid pr_id "null"
    text head_sha
    bytea key_hash
    text storage
    text s3_key "null"
    int bytes
    timestamptz expires_at
  }
  licenses {
    uuid id PK
  }
  users {
    uuid id PK
  }
  api_keys {
    uuid id PK
  }
  integrations {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  projects {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  licenses |o--o{ deployment_licences : "license_id"
  deployment_licences |o--o{ workspace_account_state : "deployment_licence_id (tenant)"
  users |o--o{ workspace_account_state : "granted_by_id"
  users |o--o{ workspace_account_state : "revoked_by_id"
  users |o--o{ ban_events : "actor_user_id"
  deployment_licences |o--o{ ban_events : "deployment_licence_id (tenant)"
  users |o..o{ trial_abuse_signals : "reviewed_by_id"
  api_keys |o--o{ automation_detections : "api_key_id (tenant)"
  users |o--o{ automation_detections : "user_id"
  users |o..o{ automation_detections : "reviewed_by_id"
  users |o--o{ git_pull_requests : "author_user_id"
  integrations ||--o{ git_pull_requests : "integration_id (tenant)"
  issues |o--o{ git_pull_requests : "primary_issue_id (tenant)"
  projects |o--o{ git_pull_requests : "project_id (tenant)"
  teams ||--o{ git_pull_requests : "team_id (tenant)"
  users |o--o{ git_pr_reviewers : "reviewer_user_id"
  users ||--o{ review_user_state : "user_id"
  users ||--o| review_preferences : "user_id"
  users |o..o{ repo_review_settings : "ai_allowed_by_id"
  users |o..o{ review_guides : "requested_by_id"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`deployment_licences`](../tables/06-automation-integrations-platform.md#deployment_licences) | 17 | `id` | 1 | 2 | - |
| [`workspace_account_state`](../tables/06-automation-integrations-platform.md#workspace_account_state) | 23 | `id` | 3 | 0 | - |
| [`ban_events`](../tables/06-automation-integrations-platform.md#ban_events) | 16 | `id` | 2 | 0 | append-only, audit |
| [`account_identifiers`](../tables/06-automation-integrations-platform.md#account_identifiers) | 9 | `id` | 0 | 0 | - |
| [`trial_abuse_signals`](../tables/06-automation-integrations-platform.md#trial_abuse_signals) | 16 | `id` | 1 | 0 | - |
| [`automation_detections`](../tables/06-automation-integrations-platform.md#automation_detections) | 26 | `id` | 3 | 0 | - |
| [`git_pull_requests`](../tables/06-automation-integrations-platform.md#git_pull_requests) | 64 | `id` | 5 | 0 | - |
| [`git_pr_reviewers`](../tables/06-automation-integrations-platform.md#git_pr_reviewers) | 15 | `id` | 1 | 0 | - |
| [`review_threads_sync`](../tables/06-automation-integrations-platform.md#review_threads_sync) | 18 | `id` | 0 | 0 | - |
| [`review_user_state`](../tables/06-automation-integrations-platform.md#review_user_state) | 15 | `id` | 1 | 0 | - |
| [`review_preferences`](../tables/06-automation-integrations-platform.md#review_preferences) | 29 | `id` | 1 | 0 | - |
| [`repo_review_settings`](../tables/06-automation-integrations-platform.md#repo_review_settings) | 20 | `id` | 1 | 0 | - |
| [`review_guides`](../tables/06-automation-integrations-platform.md#review_guides) | 17 | `id` | 1 | 0 | - |
| [`review_cache_entries`](../tables/06-automation-integrations-platform.md#review_cache_entries) | 11 | `id` | 0 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
