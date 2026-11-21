# FL11 Planning: cycles, projects, roadmap and releases

Features: F11 (cycles, releases), F10 (projects, roadmap), F12 (cycle review doc), F17. UI: `ui/planning.md`.

---

## 1. Cycle auto-create and start

```mermaid
sequenceDiagram
    autonumber
    participant T as tick (planning)
    participant P as Planning service
    participant DB as Postgres
    participant N as Notifier
    T->>P: for each team with cycles.enabled
    P->>DB: count future non completed cycles
    alt fewer than auto_create_ahead
        P->>DB: create cycle at next start_weekday, local midnight, no overlap (gist exclusion)
        P->>DB: copy forward member_capacity rows, auto_copied true
        DB-->>N: cycle.created source auto
    end
    T->>P: starts_at reached
    P->>DB: guard cycle_id and started marker
    DB-->>N: cycle.started
    T->>P: ends_at reached and cooldown exists
    DB-->>N: cycle.cooldown_started
```

**What the user sees:** upcoming cycles always exist on the Cycles page; the current cycle shows burndown and scope; nothing to do for the schedule.

**What the system does:** cycles never overlap including cooldown (`23P01` becomes `409 cycle_overlap`); times are team-timezone midnight; deleting an auto cycle only while upcoming and empty; the tick is idempotent through outbox keys.

**Touches:** tables `cycles`, `member_capacity`, `team_settings`; events `cycle.created`, `cycle.started`, `cycle.cooldown_started`, `capacity.updated`; settings `cycles.enabled`, `cycles.auto_create_ahead`; permissions `cycle.manage`, `cycle.capacity.edit`; RULE-1..6, 15, 16 (F11).

---

## 2. Cycle completion, rollover and undo

```mermaid
flowchart TD
    A["Manual Complete or tick at ends_at"] --> B["Lock cycle row FOR UPDATE, completed_at must be null"]
    B --> C{"More than 200 unfinished issues"}
    C -- yes --> D["Job planning.cycle_rollover in chunks of 500"]
    C -- no --> E["Single tx"]
    D --> F["Set default_action: rollover to next cycle or leave in place"]
    E --> F
    F --> G["issue.cycle_changed reason rollover per issue, scope counters"]
    G --> H["Create review document from template cycle_review"]
    H --> I["cycle.completed with undo_until completed_at plus 24 h"]
    I --> J{"Undo within window"}
    J -- yes --> K["Restore from_cycle_id only if issue unchanged, cycle.completion_undone"]
    K --> L["Tick never auto-completes again, manual only"]
    J -- no --> M["Final"]
```

**What the user sees:** a Complete dialog with the carry-over choice and counts, a generated cycle review document, an Undo for 24 h.

**What the system does:** double clicks are serialised by the row lock; auto-complete only at the first tick after `ends_at`; nightly snapshots (`planning.snapshot_nightly`) produce immutable burndown rows per team-timezone day; velocity uses completed cycles.

**Touches:** tables `cycles`, `cycle_completion_items`, `cycle_snapshots`, `documents` (scope cycle), `issues.cycle_id`; events `cycle.completed`, `cycle.completion_undone`, `cycle.snapshot_taken`, `issue.cycle_changed`, `document.created`, `job.started|progress|completed`; jobs `planning.cycle_rollover`, `planning.snapshot_nightly`; permissions `cycle.complete`, `cycle.review.edit`; RULE-8..14, 19, 20 (F11).

---

## 3. Plan a cycle (drag issues into cycle with capacity)

```mermaid
flowchart LR
    A["Planning view: backlog left, cycle right"] --> B["Drag or Shift C on selection"]
    B --> C["Batch assign max 250, reason planning"]
    C --> D{"Issue visible and allowed"}
    D -- no --> E["Not listed, skipped_forbidden"]
    D -- yes --> F["Set cycle_id, scope_added_count if cycle already started"]
    F --> G["Capacity bar: planned sum of estimates vs effective capacity"]
    G --> H{"Over capacity"}
    H -- yes --> I["Amber warning only, no block"]
    H -- no --> J["OK"]
```

**What the user sees:** a capacity bar per person that turns amber when over capacity; scope-change markers on the burndown after the cycle started.

**What the system does:** effective capacity subtracts availability and time off over working days; assigning a restricted issue the user cannot see is impossible; snapshot records `scope_added` for the day.

**Touches:** tables `issues`, `cycles`, `member_capacity`; events `issue.cycle_changed` (reason planning), `capacity.updated`; permissions `issue.update`, `cycle.read`, `cycle.capacity.edit` (own_only); RULE-7, 8, 17, 18, 21 (F11).

---

## 4. Post a project update and health

```mermaid
sequenceDiagram
    autonumber
    participant L as Project lead
    participant UI as Project page
    participant API as Projects API
    participant DB as Postgres
    participant N as Notifier
    L->>UI: write update, choose health
    UI->>API: POST /v1/projects/id/updates body and health
    API->>API: authz project.update.post, project not archived
    API->>DB: insert project_updates with scope_snapshot, mentions
    API->>DB: set projects health, health_source manual, latest_update_id
    DB-->>N: project_update.created, project.health_changed
    N-->>L: subscribers and mentioned users notified
    Note over API,DB: Nightly auto health suggest compares expected vs actual progress, suggestion only unless auto-applied
```

**What the user sees:** the update in the project timeline and the health badge on the roadmap; optional suggestion banner when auto-suggest is enabled.

**What the system does:** editing the latest update's health changes the project health, editing older ones does not; reminders are off by default; archived or deleted projects are read-only.

**Touches:** tables `project_updates`, `projects`, `project_subscribers`; events `project_update.created|updated|deleted`, `project.health_changed`, `project.health_suggested`; permissions `project.update.post`, `project.update.manage`; RULE-15, 16, 22..25 (F10).

---

## 5. Roadmap sharing by link

```mermaid
flowchart TD
    A["Open Roadmap and Share"] --> B{"roadmap.share.manage"}
    B -- no --> X["403"]
    B -- yes --> C["Choose scope, expiry within share.max_expiry_days, optional restrict"]
    C --> D["Create share_links: 32 random bytes, only hash stored, link principal is guest"]
    D --> E["Link shown once, share_link.created"]
    E --> F["Visitor opens link"]
    F --> G{"Valid, not expired, not revoked"}
    G -- no --> H["404"]
    G -- yes --> I["Project list only for customer_visible projects, restricted issues excluded"]
    I --> J["share_link.accessed sampled 1 per 100"]
    D --> K["Revoke at any time, share_link.revoked"]
```

**What the user sees:** a public read-only roadmap page; the admin sees the link once and an access count.

**What the system does:** projects set back to `internal` disappear at the next read; restricted-level issues are excluded and reported as `restricted_excluded`; PNG or PDF export emits `roadmap.exported`.

**Touches:** tables `share_links`, `projects` (`visibility`), `roadmap_exports`; events `share_link.created|revoked|expired|accessed`, `roadmap.exported`; permissions `roadmap.share.manage`, `roadmap.read`, `roadmap.export`; RULE-7 (F10), RULE-30 (F07).

---

## 6. Release lifecycle and release notes

```mermaid
stateDiagram-v2
    [*] --> planned: release.created
    planned --> in_progress
    planned --> released: direct release
    in_progress --> released: release with move_unresolved_to
    released --> in_progress: reopen (published notes only warn)
    released --> archived
    archived --> released: unarchive
    state released {
        [*] --> NotesDraft
        NotesDraft --> NotesPublished: release.notes_published, public share link optional
        NotesPublished --> NotesDraft: unpublish
        NotesPublished --> Announced: release.announced to channels
    }
```

**What the user sees:** a release page with the issues grouped by type or label, a notes editor with a generated draft, publish and announce buttons; unresolved issues dialog when releasing.

**What the system does:** generator output is deterministic (groups by configured order, items sorted by `completed_at, number`); move-unresolved is job-backed above 100 issues and skips issues the actor cannot update; slug immutable after first publish; plan limit `releases.max_pipelines`.

**Touches:** tables `versions`, `issue_versions`, `releases`, `release_notes`, `share_links`; events `release.created|updated|state_changed|released|issues_moved|deleted`, `release.notes_updated|published|unpublished|announced`, `issue.field_changed` (`fix_versions`), `job.*` kinds `release_move`, `release_announce`; permissions `release.manage`, `release.read`, `release.notes.publish`; RULE-22..32 (F11).
