# FL02 Issue lifecycle flows

Features: F04 (primary), F06 (workflow, gates), F26 (client mutations), F16 (merge hook), S1 (security levels). UI: `ui/issue-create.md`, `ui/issue-detail.md`, `ui/issue-list.md`.

Write invariant (catalogues/events.md 1.1): one Postgres transaction does authorisation, gates, business change, `sync_id`, history rows (`issue_events`), `outbox` rows and `change_log` rows. Gate failure rolls back everything and returns `422 gate_failed`.

---

## 1. Create issue with defaults, gates and number allocation

```mermaid
sequenceDiagram
    autonumber
    participant UI as Composer
    participant L as Local store
    participant API as POST /v1/issues
    participant DB as Postgres
    UI->>L: apply template and defaults, save issue_drafts
    UI->>L: optimistic row with client id
    UI->>API: create with Idempotency-Key and draft_id
    API->>DB: begin, set_context, authz issue.create
    API->>DB: resolve type, initial status, visibility default
    API->>DB: allocate number from team_counters
    API->>DB: insert issue, assignees, labels, children
    API->>DB: evaluate gates and field requirements
    alt gate or requirement fails
        DB-->>API: rollback, number returned
        API-->>UI: 422 gate_failed or validation_failed
    else ok
        API->>DB: sync_id, issue_events, outbox, change_log, delete draft
        DB-->>API: commit
        API-->>UI: 201 issue and last_sync_id
    end
    UI->>L: replace optimistic row with server row
```

**What the user sees:** the issue appears instantly in the list with a key (`DQ-123`) arriving after the ack; a toast with Undo; on failure the dialog stays open with field errors.

**What the system does:** defaults from the team (type, status, estimate scale, assignee rules); triage status sets `triage_state='pending'`; staff-created visibility defaults from `issue_types.default_customer_visible`; security default level from S1; entitlement `issues.max` checked in the same tx.

**Touches:** tables `issues`, `team_counters`, `issue_drafts`, `issue_assignees`, `issue_labels`, `issue_events`, `outbox`, `change_log`, `idempotency_keys`; events `issue.created` (and child `issue.created`), `issue.triage_entered`; permissions `issue.create`, `issue.create.on_behalf`, `issue.visibility.customer.set`, `security.level.assign`; rules RULE-1, 5, 10, 17, 21, 23, 33, 34 (F04).

---

## 2. Edit field with optimistic mutation and conflict handling

```mermaid
flowchart TD
    A["User edits field"] --> B["Apply to local overlay same task"]
    B --> C["Persist mutation row in IndexedDB"]
    C --> D["Send PATCH with Idempotency-Key and expected_version"]
    D --> E{"Response"}
    E -- "200" --> F["Write server entity as base, drop overlay"]
    E -- "409 conflict" --> G{"Same field changed remotely"}
    G -- no --> H["Resend with current version"]
    H --> D
    G -- yes --> I["Show conflict toast, server value wins, offer reapply"]
    E -- "422 gate_failed" --> J["Keep mutation blocked_gate, open gate dialog"]
    E -- "other 4xx" --> K["Rollback overlay, toast with request id"]
    E -- "5xx or network" --> L["Retry 1 2 4 8 16 s with jitter"]
    L --> D
    L -- "5 attempts failed" --> M["State failed, Retry or Discard in pending panel"]
```

**What the user sees:** the change shows immediately; a small "pending" indicator offline; conflict and failure toasts with Retry.

**What the system does:** per entity strictly serial queue, up to 4 entities in flight, coalescing queued updates, `Mod+Z` undo creates an inverse mutation with `X-Draqen-Origin: undo`.

**Touches:** local DB `draqen:<ws>:<user>`, tables `issues`, `issue_events`; events one fine-grained event per changed field (`issue.priority_changed`, `issue.assignee_added`, `issue.label_added`...) plus rollup `issue.updated`; permission `issue.update` (and `field.<key>.edit`); rules RULE-22 (F04), RULE-28..34 (F26).

---

## 3. Status change with gate_failed prompt and atomic retry

```mermaid
sequenceDiagram
    autonumber
    participant UI as Board or detail
    participant Q as Mutation queue
    participant API as PATCH /v1/issues/id
    participant DB as Postgres
    participant EV as Event relay
    UI->>Q: set status Done
    Q->>API: PATCH status_id with expected_version
    API->>DB: begin, check transition ACL and edge
    API->>DB: evaluate all gates for edge F to T and wildcard edge
    DB-->>API: missing fields and comment_required failed
    API->>DB: rollback
    API-->>Q: 422 gate_failed with missing[] and can_override
    API-->>EV: detached gate.failed (rate limited 1 per 10 s)
    Q->>UI: bus gate:failed, state blocked_gate
    UI->>UI: dialog asks resolution notes and comment
    UI->>API: same PATCH plus listed fields and comment
    API->>DB: apply fields, comment and status in one tx
    API-->>UI: 200 issue
    Note over UI,API: Actor with gate.override may submit reason (1 to 500 chars)
```

**What the user sees:** dragging a card to Done opens a dialog listing exactly what is missing (fields, required comment, merged PR). Submitting completes the move. Admins also see an "override with reason" option.

**What the system does:** all gates evaluated together, none short-circuits; ACL denial is not overridable; there is no server-side pending state, the retry is a full atomic PATCH; derived events `issue.completed`/`issue.canceled`/`issue.reopened` follow `issue.status_changed`.

**Touches:** tables `workflow_transitions`, `gates`, `issues`, `comments`, `issue_events`, `gate_overrides`; events `gate.failed`, `gate.overridden`, `issue.status_changed`, `issue.completed`, `comment.created`, `issue_sla.met`; permissions `issue.transition`, `workflow.transition.<from>.<to>`, `gate.override`; rules RULE-8..26 (F06), RULE-32 (F26).

---

## 4. Move issue to another team

```mermaid
flowchart TD
    A["Move to team command"] --> B["Pick target team"]
    B --> C{"Type enabled in target team"}
    C -- no --> D["Choose another issue type"]
    C -- yes --> E["Propose status mapping by system_key then category"]
    D --> E
    E --> F["Preview: labels and components cleared, cycle cleared, SLA rebase"]
    F --> G["Confirm"]
    G --> H["Tx: new key, old key stored in external_refs old_key"]
    H --> I["Remap status, clear team scoped labels, cycle, components"]
    I --> J["SLA rebase and subscribers access check"]
    J --> K["Events and redirect from old key"]
```

**What the user sees:** a dialog with the status mapping, a warning about what will be cleared, then the issue under its new key; the old key still opens it.

**What the system does:** resolution order for a ref is UUID, current team key, `old_key`, key alias (F04 RULE-3); workflow mismatch uses `ProposeStatusMapping`; SLA policy re-resolved (rebase carries consumed time).

**Touches:** tables `issues`, `external_refs`, `issue_labels`, `issue_sla`; events `issue.moved`, `issue.label_removed`, `issue.component_removed`, `issue.cycle_changed` (reason `move`), `issue_sla.set`; permission `issue.move_team` (source) and `issue.create` (target); RULE-31 (F04), RULE-8 (F15).

---

## 5. Delete, restore, undo and purge

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Archived: archive
    Archived --> Active: unarchive
    Active --> Trash: delete (children detach by default)
    Archived --> Trash: delete
    Trash --> Active: restore within retention
    Trash --> Purged: purge job after purge_after
    Active --> Active: undo toast restores previous values
    Purged --> [*]
```

**What the user sees:** "Issue deleted" toast with Undo for 24 h (actor or admin), Trash view for restore, archived issues hidden from default lists.

**What the system does:** delete is soft (`deleted_at`) and keeps sub-issues unless `children=cascade` is explicit; undo uses `issue_undo_entries` and fails with 409 if the version moved; restore fails with `parent_container_gone` when the team or type is gone; live SLA timers stop on delete and resume on restore; clients purge rows via `access_revoked` tombstones.

**Touches:** tables `issues`, `issue_undo_entries`, `issue_sla`; events `issue.archived`, `issue.unarchived`, `issue.deleted`, `issue.restored`, `issue.purged`, `issue.undo_applied`; job `issues.purge` (daily tick); permissions `issue.delete`, `issue.restore`, `issue.archive`, `issue.purge`; RULE-25..28 (F04).

---

## 6. Mark duplicate

```mermaid
sequenceDiagram
    autonumber
    participant U as Agent
    participant API as Issues service
    participant DB as Postgres
    participant N as Notifier
    U->>API: mark DQ-12 duplicate of DQ-7
    API->>DB: begin, authz issue.relation.manage
    API->>DB: insert issue_relations duplicate
    API->>DB: set status to is_duplicate_target, resolution duplicate
    API->>DB: move subscribers to DQ-7 (reason duplicate_merge)
    API->>DB: events and outbox, commit
    API-->>U: 200 with both issues
    DB-->>N: issue.duplicate_marked, issue.canceled
    N-->>U: reporter notified through status_change rules
```

**What the user sees:** DQ-12 shows as Duplicate of DQ-7 with a link; subscribers now follow DQ-7.

**What the system does:** `workflow.duplicate_behavior = move_and_link` sets the relation, the duplicate target status and resolution in one transaction; relation cycles are refused.

**Touches:** tables `issue_relations`, `issue_subscribers`, `issues`; events `issue_relation.created`, `issue.duplicate_marked`, `issue.status_changed` (via duplicate), `issue.canceled`, `issue.resolution_changed`, `subscriber.added`; permissions `issue.relation.manage`, `issue.transition`; RULE-29, 32 (F04).

---

## 7. Merge tickets (service desk) with undo

```mermaid
flowchart TD
    A["Select source and target ticket"] --> B{"Checks"}
    B -- "self, already merged, other level" --> X["409 refused"]
    B -- ok --> C["Preview moved counts and visibility changes"]
    C --> D["Confirm"]
    D --> E["Tx: issue_merges row with undo_until"]
    E --> F["Move comments, attachments, participants, CSAT, requests"]
    F --> G["Source: canceled, merged_into_issue_id set"]
    G --> H["Subscribers copied, SLA of source stopped"]
    H --> I["Events issue.merged"]
    I --> J["Mail to requester ticket_merged if enabled"]
    I --> K["Undo available until undo_until"]
```

**What the user sees:** merged ticket redirects to the target, the target shows a merge note, a notification email may reach the requester, and an Undo button is available for a limited time.

**What the system does:** `MergeHook.OnMerge` repoints `email_messages`, `issue_email_participants`, `customer_request_issues`; later mail with the source key lands on the target via `merged_into_issue_id`; undo refuses with `undo_expired` or `conflict`.

**Touches:** tables `issue_merges`, `comments`, `attachments`, `email_messages`, `issue_email_participants`, `customer_request_issues`, `csat_surveys`; events `issue.merged`, `issue.merge_undone`, `subscriber.added`, `issue_sla.stopped`; permission `issue.merge`; RULE-30 (F04), RULE-24..29 (F16).
