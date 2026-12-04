# Automation, integrations, platform: Queue, outbox, sync id, idempotency

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 11 tables, 5 relationships drawn, 1 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  jobs {
    uuid id PK
    uuid workspace_id "null"
    text queue
    text kind FK "-> job_kinds"
    jsonb payload
    text group_key "null"
    smallint priority
    text state
    timestamptz run_at
    smallint attempts
    smallint max_attempts
    int backoff_s
    text locked_by "null"
    timestamptz locked_until "null"
    timestamptz heartbeat_at "null"
    text idempotency_key "null"
    uuid chain_id "null"
    smallint chain_depth "null"
    text request_id "null"
    uuid requested_by_id FK "-> users"
    jsonb result "null"
    text last_error "null"
    timestamptz created_at
    timestamptz started_at "null"
    timestamptz finished_at "null"
    timestamptz dispatched_at "null"
  }
  outbox {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id "null"
    bigint sync_id "null"
    int seq
    text type
    text entity_type
    uuid entity_id
    text ordering_key
    text_array topics
    jsonb envelope
    text payload_ref "null"
    text idempotency_key
    timestamptz relayed_at "null"
    smallint attempts
    timestamptz next_attempt_at "null"
  }
  outbox_relay_state {
    text relay_name PK
    text_array topics
    text leader_id "null"
    timestamptz lease_until "null"
    timestamptz last_relayed_at "null"
    jsonb last_relayed_ref "null"
    int lag_seconds
    boolean paused
  }
  idempotency_keys {
    uuid workspace_id PK
    text credential_ref PK
    text scope PK
    text key PK
    bytea request_hash
    uuid actor_id "null"
    text state
    timestamptz claimed_until "null"
    bigint generation
    smallint response_status "null"
    uuid resource_ref "null"
    bigint last_sync_id "null"
    uuid change_group_id "null"
    boolean applied
    text etag "null"
    jsonb chunk_results "null"
    jsonb response_body "null"
    jsonb response_headers "null"
    boolean response_withheld
    timestamptz created_at
    timestamptz expires_at
  }
  workspace_sync {
    uuid workspace_id PK
    bigint last_sync_id
    timestamptz updated_at
  }
  change_log {
    uuid workspace_id PK
    bigint sync_id PK
    int seq PK
    text entity_type
    uuid entity_id
    text action
    jsonb scope
    jsonb audience
    uuid security_level_id "null"
    text_array channels
    timestamptz created_at PK
  }
  consumer_inbox {
    text consumer PK
    uuid event_id PK
    uuid workspace_id "null"
    timestamptz processed_at PK
  }
  user_cursors {
    uuid workspace_id PK
    uuid user_id PK,FK "-> users"
    uuid id
    bigint seq
  }
  job_kinds {
    text key PK
    text queue
    text owner_domain
    text cadence "null"
    text schedule_slot "null"
    text schedule_class "null"
    text run_mode
    smallint max_attempts
    int timeout_s
    boolean supports_dry_run
    text retention_key "null"
    boolean enabled
    text event_kind "null"
    text description
  }
  job_schedules {
    text key
    uuid workspace_id PK
    timestamptz next_run_at
    timestamptz last_run_at "null"
    timestamptz last_success_at "null"
    text last_status "null"
    int last_duration_ms "null"
    text last_error "null"
    smallint consecutive_failures
    uuid last_job_id "null"
    boolean enabled
    timestamptz created_at
  }
  daily_job_runs {
    uuid workspace_id PK
    text job PK
    date day PK
    timestamptz ran_at
  }
  users {
    uuid id PK
  }
  job_kinds ||--o{ jobs : "kind"
  users |o..o{ jobs : "requested_by_id"
  users ||..o| user_cursors : "user_id"
  workspace_sync ||..o{ change_log : "numbers (erd)"
  workspace_sync ||..o{ outbox : "numbers (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`jobs`](../tables/06-automation-integrations-platform.md#jobs) | 26 | `id` | 2 | 6 | - |
| [`outbox`](../tables/06-automation-integrations-platform.md#outbox) | 16 | `id`, `created_at` | 1 | 0 | partitioned |
| [`outbox_relay_state`](../tables/06-automation-integrations-platform.md#outbox_relay_state) | 8 | `relay_name` | 0 | 0 | system |
| [`idempotency_keys`](../tables/06-automation-integrations-platform.md#idempotency_keys) | 21 | `workspace_id`, `credential_ref`, `scope`, `key` | 0 | 0 | - |
| [`workspace_sync`](../tables/06-automation-integrations-platform.md#workspace_sync) | 3 | `workspace_id` | 0 | 2 | - |
| [`change_log`](../tables/06-automation-integrations-platform.md#change_log) | 11 | `workspace_id`, `sync_id`, `seq`, `created_at` | 1 | 0 | audit, partitioned |
| [`consumer_inbox`](../tables/06-automation-integrations-platform.md#consumer_inbox) | 4 | `consumer`, `event_id`, `processed_at` | 0 | 0 | partitioned, system |
| [`user_cursors`](../tables/06-automation-integrations-platform.md#user_cursors) | 4 | `workspace_id`, `user_id` | 1 | 0 | - |
| [`job_kinds`](../tables/06-automation-integrations-platform.md#job_kinds) | 14 | `key` | 0 | 1 | instance-level |
| [`job_schedules`](../tables/06-automation-integrations-platform.md#job_schedules) | 12 | `workspace_id` | 0 | 0 | system |
| [`daily_job_runs`](../tables/06-automation-integrations-platform.md#daily_job_runs) | 4 | `job`, `day`, `workspace_id` | 0 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
