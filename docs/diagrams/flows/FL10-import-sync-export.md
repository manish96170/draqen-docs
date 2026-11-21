# FL10 Import, sync and export

Features: F21 (primary), F06 (gate bypass), F25 (plan limits, ban), F02 (placeholders). UI: `ui/admin-data.md`.

---

## 1. Import wizard state machine

```mermaid
stateDiagram-v2
    [*] --> draft: create job
    draft --> connecting: pick source Linear, Jira, GitHub, CSV
    connecting --> scoping: credentials sealed in integrations, source read-only
    scoping --> mapping: choose teams, projects, date range, options
    mapping --> dry_run_running: start dry run
    dry_run_running --> dry_run_done: report with counts, warnings, plan limits
    dry_run_done --> mapping: edit mapping
    mapping --> queued: run now
    dry_run_done --> queued: run now
    queued --> running: slot free (2 per workspace, 1 per integration)
    running --> paused: pause at next chunk
    paused --> running: resume from checkpoint
    running --> completed
    running --> completed_with_errors
    running --> failed
    running --> canceled: stops after current chunk
    completed --> rolling_back: rollback with impact_token
    completed_with_errors --> rolling_back
    failed --> rolling_back
    canceled --> rolling_back
    rolling_back --> rolled_back
    rolled_back --> [*]
```

**What the user sees:** a step-by-step wizard (Connect, Scope, Map people and statuses, Dry run report, Run), a live progress page with pause, cancel and an errors table, and a rollback dialog showing what will be deleted.

**What the system does:** edits (`PATCH` with `expected_version`) only in draft states (409 `import_state` otherwise); source credentials live only in `integrations.config_enc`; adapters issue read-only calls (a lint rejects GraphQL `mutation`).

**Touches:** tables `import_jobs`, `import_errors`, `import_mapping_presets`, `integrations`, `files` (CSV purpose `import`); events `import_job.created|started|progress|paused|resumed|dry_run_completed|completed|failed|canceled|rollback_started|rollback_completed`, `import_mapping_preset.saved`; permissions `import.create`, `import.read`, `import.rollback`; entitlement `import`; RULE-1..5, 29..32 (F21).

---

## 2. Dry run and plan-limit check

```mermaid
flowchart TD
    A["Start dry run"] --> B["Engine with NullSink: reads source, writes nothing"]
    B --> C["Map users: overrides, exact email, optional name match, else placeholder plan"]
    C --> D["Map statuses, types, labels, fields, rich text conversion preview"]
    D --> E["Count issues, comments, attachments bytes, teams to create, custom fields"]
    E --> F{"Entitlements.Limit: issues.max, storage.bytes, teams.max, custom_fields.max"}
    F -- over --> G["Report blocks run: upgrade or reduce scope"]
    F -- ok --> H["Report: placeholders, unmapped values, degraded nodes, security level quarantine"]
    H --> I["dry_run_completed, user edits mapping or runs"]
```

**What the user sees:** a report with counts, a list of unmapped users and statuses, warnings about degraded rich text and Jira security levels.

**What the system does:** nothing is persisted (no placeholders, refs or outbox rows); estimates drive the default path (`private_fast` above 2,000 items or any file source).

**Touches:** tables none written; events `import_job.dry_run_completed`, `import_job.progress`; permissions `import.create`; RULE-5, 6, 11, 12, 22, 28 (F21).

---

## 3. Fast path versus public API path, chunks and checkpoints

```mermaid
sequenceDiagram
    autonumber
    participant Q as jobs queue
    participant E as Import engine
    participant S as Source adapter
    participant W as BulkWriter
    participant DB as Postgres
    Q->>E: chunk message (at most 250 issues)
    E->>S: fetch page under Governor (rate limit headers)
    E->>E: map users, statuses, rich text, numbers block
    alt private_fast (needs import.bypass_gates, confirm)
        E->>W: direct set status, suppress rules, webhooks, notifications
        W->>DB: one tx per chunk, external_refs, origin imported
        E->>DB: emit gate.bypassed once before first chunk
    else public_api
        E->>DB: normal services, gates apply, events normal
    end
    E->>DB: checkpoint and counters in same tx
    E->>Q: enqueue next chunk
    Note over E,S: Retry 6 attempts with jitter, permanent errors go to import_errors
```

**What the user sees:** a progress bar updated per chunk; imported items carry an "Imported from Jira" label and original timestamps and authors.

**What the system does:** passes P0 catalog, P1 issues, P2 parents, P3 relations; idempotency key `(workspace, source, entity_type, external_id)`; counters from `team_counters` in blocks; `private_fast` writes events with `suppress` so rules and notifications do not fire, with one summary `system_notice`.

**Touches:** tables `issues`, `comments`, `attachments`, `external_refs`, `import_created_entities`, `team_counters`, `import_errors`; events `issue.created` (origin import), `gate.bypassed`, `member.placeholder_created`; permissions `import.bypass_gates`; RULE-7..10, 14, 17, 18, 26, 27 (F21).

---

## 4. Rollback of an import

```mermaid
flowchart TD
    A["Open rollback on a finished job"] --> B["Preview: to_delete_count, blocked_edited_count, reasons"]
    B --> C{"Blocked items"}
    C -- yes --> D["Show per item reason: edited, foreign children, relations, parent of others"]
    C -- no --> E["Type job name to confirm, impact_token valid 10 min"]
    D --> E
    E --> F["Execute with import.rollback"]
    F --> G["Order: relations, attachments, comments, issues, then created entities"]
    G --> H["Blocked items kept unless force and import.bypass_gates"]
    H --> I["Audit record lists forced deletions"]
    I --> J["import_job.rollback_completed"]
```

**What the user sees:** exact counts before deleting, a list of what cannot be removed and why, a result summary.

**What the system does:** deletes only rows created by this job (`import_created_entities`), never edited ones by default; blocks concurrent import with overlapping scope while rolling back.

**Touches:** tables `import_jobs`, `import_created_entities`, `issues`, `audit_log`; events `import_job.rollback_started|rollback_completed`, `issue.deleted`; permissions `import.rollback`, `import.bypass_gates` (force); RULE-24, 29 (F21).

---

## 5. Incremental re-run with on_existing handling

```mermaid
flowchart TD
    A["Re-run job is_incremental"] --> B["Fetch items updated since previous high_watermark minus 5 min, or options.since"]
    B --> C["Look up external_refs by workspace, source, entity_type, external_id"]
    C --> D{"Exists"}
    D -- no --> E["Create as new"]
    D -- yes --> F{"on_existing option"}
    F -- skip --> G["No change"]
    F -- update_untouched --> H{"Draqen row edited since import"}
    H -- no --> I["Update from source"]
    H -- yes --> J["Report conflict in import_errors"]
    F -- overwrite --> I
    E --> K["New high_watermark stored on job"]
    I --> K
```

**What the user sees:** a "Run again" button that fetches only changes, with a report of created, updated, skipped and conflicting items.

**What the system does:** compares per item and keeps idempotency by external id (Jira numeric id rather than key, so renamed keys do not duplicate).

**Touches:** tables `import_jobs.high_watermark`, `external_refs`, `import_errors`; events `import_job.created` (with `incremental_of_job_id`), `issue.updated`; RULE-8, 21 (F21).

---

## 6. Two-way sync connector and conflict resolution

```mermaid
sequenceDiagram
    autonumber
    participant X as External system
    participant E as Inbound edge
    participant S as events-sync consumer
    participant DB as Postgres
    participant U as Admin
    X->>E: webhook issue updated (signature, timestamp, delivery id)
    E->>DB: sync_log receipt, idempotency claim
    E->>S: process item
    S->>S: echo checks: origin_tag, external_updated_at and hash, own actor
    S->>DB: read base, Draqen and external values per field hash
    alt only one side changed
        S->>DB: propagate to the other side
    else both changed and equal
        S->>DB: noop
    else both changed differently
        S->>S: owner_side then conflict_policy
        alt manual
            S->>DB: sync_conflicts pending_review, system_notice to connector owner
            U->>DB: resolve local or remote, sync_conflict.resolved
        else last_writer_wins or source_wins or draqen_wins
            S->>DB: apply winner, sync_conflict.resolved
        end
    end
    S->>DB: errors to sync_errors queue with retry and skip
```

**What the user sees:** an External links chip with remote key and status; an admin Conflicts tab with side-by-side values; lag and drift alerts.

**What the system does:** four loop-prevention layers, field sets with one owner each, status `value_map` (missing mapping becomes a retryable error, drift raised hourly), outbound limited to connector scope, restricted issues never pushed unless explicitly allowed.

**Touches:** tables `sync_connectors`, `external_refs` (`field_hashes`, `sync_origin_tag`), `sync_log`, `sync_errors`, `sync_conflicts`; events `sync_event.received`, `sync_item.synced`, `sync_conflict.detected|resolved`, `sync_error.queued|retried|skipped`, `sync_connector.lag_alert|drift_detected`; jobs `tick-sync`; permissions `sync.connector.manage`, `sync.conflict.resolve`, `sync.unlink`; entitlement `sync_connectors`; RULE-33..41 (F21).

---

## 7. Export job (workspace, view, scheduled)

```mermaid
sequenceDiagram
    autonumber
    participant U as Admin
    participant API as Export API
    participant J as Export worker
    participant S3 as Object storage
    participant N as Notifier
    U->>API: POST export (scope, format, include options)
    API->>API: authz export.view or export.workspace, ban check, entitlement
    API->>DB: export_jobs requested, audit for workspace scope
    J->>J: read as actor visibility, strip internal unless allowed, security overrides audited
    J->>S3: write file, signed download link
    J->>DB: export_job.completed
    DB-->>N: system_notice with link
    U->>API: download
    API->>DB: export_job.downloaded with ip_hash
    Note over S3: Link expires, export_job.expired
```

**What the user sees:** an export request, a notification when ready, a time-limited download; schedules with recipients.

**What the system does:** export honours the actor's visibility predicates; customer data export needs `export.customer_data`; banned scopes refuse every export, import and sync path (see FL14).

**Touches:** tables `export_jobs`, `export_schedules`, `export_recipients`, `files`; events `export_job.requested|started|completed|failed|downloaded|expired`, `export_schedule.created|updated|deleted`, `security.override_used`; permissions `export.view`, `export.workspace`, `export.download`, `export.customer_data`, `export.scheduled.manage`, `export.compat`; F21 section 5.
