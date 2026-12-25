# F11 Cycles, releases, jobs and schedulers (feature doc v2)

Status: ready for build review. Conventions: `features/_CONVENTIONS-v2.md`. Sources read: `data-model/04` sections 4, 6, 7, 8.1, 14a, 15, 17b; `data-model/02` 3.6 (issues columns); `data-model/03` settings rows 722-730; `data-model/06` 9.1 `jobs`, 9.9 `daily_job_runs`, limits `releases.max_pipelines`; `catalogs/events.md` 3.9, 3.10, 5.x, tick table; `catalogs/addenda/04-events.md`, `06-permissions.md` F.4; `catalogs/permissions.md` 2.7, 2.8; `ui/planning.md` sections 2, 4, 5; `16-editions-and-plans.md`; ADR-004, 008, 012; `15-performance-budget.md`; `08-keyboard-shortcuts.md`.

## 1. Summary and scope

**In scope (launch)**
- Cycles per team: manual create/edit/delete, auto-create N ahead, cooldown, auto-complete at end, rollover (per-issue choice or default), 24 h undo of completion, capacity per member with over-capacity warning, nightly snapshots, charts (burndown, velocity, capacity, scope creep, cumulative flow), planning view (backlog vs next cycle), review notes (document scope `cycle`, template `cycle_review`).
- **Releases** (user-facing name; owner decision Nov 24, batch 28: Linear names win, Jira "Version" is an alias only). One Release is the scope container (table `versions`, internal name unchanged; Jira-style `affects_versions` / `fix_versions` via `issue_versions`, shown as "Affects release" and "Fix release"), with states (planned, in_progress, released, archived), a release page with scope and unresolved issues, "move unresolved to next release" (job).
- Release notes and publication (table `releases`, 0..1 per Release): notes generator, rich-text edit, publish (internal / customers / link), unpublish, announce to Slack/Teams/email, share link for audience `link`. Plan limit `releases.max_pipelines` (Plus 15, Enterprise unlimited).
- Jobs and schedulers owned here: `tick-cycles` handler, nightly snapshot, counters reconcile, rollover job, release-move job, announce job, completion-item purge.
- Cycle/release permissions (existing atoms only).
- UI: `src/features/cycles/`, `src/features/releases/`.

**Out of scope**: projects/milestones/roadmap (F10 planning-projects), initiatives (built and counted, owned by F10: several parents and several initiatives per project, owner-approved Dec 2 and Dec 3 2026; no cycle or release rule depends on them), sprint "start" ceremonies, per-issue story-point re-estimation, git-driven release detection (F-integrations may emit `release.state_changed` through the same service), release approvals/gates, deployment tracking, customer release-notes subscription management UI (05), the share-link service itself (consumed), documents editor (consumed).

**Links**: UI `ui/planning.md` 2/4/5; data `data-model/04` 6, 7, 8.1; ADR-004 (jobs), ADR-008 (visibility), ADR-012 (sync store); budget `15-performance-budget.md`.

**Glossary decisions (used throughout)**
- *Pipeline* (plan limit) = a distinct release scope: `(scope_type, scope_id)` where `scope_id = team_id | project_id | workspace_id`, counted when at least one non-deleted, non-archived `releases` row exists for a version of that scope (Linear parity: a release pipeline is the stream of releases for a team/project). See D-F11-1.
- *Unresolved issue* = `issues.status_category NOT IN ('completed','canceled')`.
- *Estimate* = `issues.estimate_points` for cycle unit `points`, `remaining_estimate_s/3600` for `hours`, `1` for `issues`.

## 2. Dependencies

### 2.1 Consumed

| From | Interface | Assumption |
|---|---|---|
| 01 authz | `authz.Can(actor, atom, resource) -> Decision`; `authz.Plan(actor, atom) -> Plan`; `security.row_visible(ws, uid, member_type, issue_id)` | atoms in section 6; list queries embed the plan predicate |
| 01 teams | `teams.Get(ctx, id)`; team setting resolution | team timezone = setting `regional.timezone` (team scope, falls back to workspace `workspace_regional.timezone`) |
| 02 issues | `issues.port.BatchSetCycle(ctx, tx pgx.Tx, ids []uuid.UUID, cycleID *uuid.UUID, reason CycleReason, changeGroup uuid.UUID) (BatchResult, error)` | writes `issues.cycle_id`, bumps `version`, writes `issue_events` + outbox `issue.cycle_changed` with `reason` in (`manual`,`planning`,`rollover`,`bulk`,`move`); enforces trigger `cycle.team_id = issue.team_id` (REQUEST R-F11-1: add `rollover` support and the tx-accepting signature) |
| 02 issues | `issues.port.SetVersions(ctx, tx, issueID, kind VersionKind, versionIDs []uuid.UUID) error` | emits `issue.field_changed` (key `fix_versions`/`affects_versions`); checks `field.<key>.edit` |
| 03 settings | `settings.Resolve(ctx, scope, key) (any, error)` for `cycles.*`, `regional.timezone`, `security.show_hidden_counts` | `cycles.*` rows exist in `setting_defs` (rows 722-729) |
| 04 documents | `documents.CreateInScope(ctx, DocCreate{ScopeType:"cycle", CycleID, TemplateKey:"cycle_review", Title}) (Document, error)` | one per cycle (partial unique `documents(cycle_id)`); template key `cycle_review` seeded by F-docs (REQUEST R-F11-2) |
| 04 share links | `sharelinks.Create(ctx, ShareLinkCreate) (ShareLink, token string, error)`, `sharelinks.RevokeByTarget(ctx, targetType, targetID)` | `target_type='release_notes'`, `target_id=releases.id` |
| 05/06 channels | `channels.Post(ctx, routeID uuid.UUID, msg ChatBlocks) (messageRef string, error)` (Slack/Teams); `mail.SendTemplate(ctx, MailSend{Template:"release_notes", Recipients, Vars}) error` | idempotency via `Idempotency-Key = release:{id}:{channel}:{route}:{publish_seq}` |
| 06 jobs | `jobs.Enqueue(ctx, tx, JobSpec{Queue, Kind, Payload, GroupKey, IdempotencyKey, RequestedBy}) (uuid.UUID, error)`; `jobs.Progress(ctx, id, done, total)`; `daily_job_runs` marker `daily.Once(ctx, ws, job, day) (bool, error)` | queue names `jobs-bulk`, `events-rollups`, `events-publish`, `notify-*` |
| 06 entitlements | `entitlements.Has(ctx, key) bool`; `entitlements.Limit(ctx, key) (n *int)`; `usage_counters` | keys `core`, `versions`, `releases`, `releases.max_pipelines`, `share_links` |
| 06 outbox | `outbox.Emit(tx, Event)` | events by catalogue name |
| 06 audit | `audit.Write(tx, AuditEntry)` | levels per section 6 |

### 2.2 Provided

```go
// internal/cycles/api.go
type Service interface {
    Get(ctx context.Context, id uuid.UUID) (Cycle, error)
    List(ctx context.Context, q CycleQuery) (Page[Cycle], error)            // keyset by starts_at desc,id desc
    Create(ctx context.Context, in CycleCreate) (Cycle, error)               // manual; advisory lock per team
    Update(ctx context.Context, id uuid.UUID, in CyclePatch, expectedVersion int) (Cycle, error)
    Delete(ctx context.Context, id uuid.UUID) error                          // only never-started (starts_at > now) and no issues
    CompletePreview(ctx context.Context, id uuid.UUID) (CompletionPreview, error)
    Complete(ctx context.Context, id uuid.UUID, in CompleteInput) (CompleteResult, error) // sync <=200 unfinished else 202 job
    UndoCompletion(ctx context.Context, id uuid.UUID) (UndoResult, error)
    Snapshots(ctx context.Context, id uuid.UUID) (SnapshotSeries, error)
    PutCapacity(ctx context.Context, id uuid.UUID, rows []CapacityInput) ([]MemberCapacity, error)
    CapacityStatus(ctx context.Context, id uuid.UUID) ([]CapacityStatus, error)
    EnsureReviewDoc(ctx context.Context, id uuid.UUID) (documentID uuid.UUID, err error)
}
// internal/cycles/scheduler.go  (called by jobs worker, kind planning.cycles_tick)
func (s *Scheduler) Tick(ctx context.Context, now time.Time, workspaceID uuid.UUID) (TickResult, error)

// internal/releases/api.go
type VersionService interface {
    Get(ctx context.Context, id uuid.UUID) (Version, error)
    List(ctx context.Context, q VersionQuery) (Page[Version], error)
    Create(ctx context.Context, in VersionCreate) (Version, error)
    Update(ctx context.Context, id uuid.UUID, in VersionPatch, expectedVersion int) (Version, error)
    SetState(ctx context.Context, id uuid.UUID, to VersionState, opts SetStateOpts) (Version, error)
    Issues(ctx context.Context, id uuid.UUID, q VersionIssuesQuery) (Page[IssueRef], error)
    MoveUnresolved(ctx context.Context, fromID, toID uuid.UUID, kind VersionKind) (JobRef, error)
    Delete(ctx context.Context, id uuid.UUID) error
}
type ReleaseService interface {
    Create(ctx context.Context, versionID uuid.UUID, in ReleaseCreate) (Release, error) // enforces releases + max_pipelines
    Get(ctx context.Context, id uuid.UUID) (Release, error)
    List(ctx context.Context, q ReleaseQuery) (Page[Release], error)
    PutNotes(ctx context.Context, id uuid.UUID, in NotesPut, expectedVersion int) (Release, error)
    GenerateNotes(ctx context.Context, id uuid.UUID, in GenerateInput) (NotesDoc, error)
    Publish(ctx context.Context, id uuid.UUID, in PublishInput) (Release, error)
    Unpublish(ctx context.Context, id uuid.UUID) (Release, error)
    Announce(ctx context.Context, id uuid.UUID, in AnnounceInput) (JobRef, error)
    PipelineUsage(ctx context.Context) (PipelineUsage, error)
}
```

**Store entities (UI sync store, ADR-012)**: `cycles` (+ computed `state`), `member_capacity`, `versions`, `releases` (metadata only, not notes body). Snapshots, completion preview, release notes body, version issue lists are server-driven (RTK Query).

**Events provided**: section 5. **REST**: section 4.

## 3. Data

Tables are owned by `data-model/04` (sections 6, 7). Not redefined here.

| Table | Owner (file, section) | Use |
|---|---|---|
| `cycles` | 04 6.1 | CRUD, scheduler, counters |
| `cycle_snapshots` | 04 6.2 | nightly + live-today charts |
| `member_capacity` | 04 6.3 | capacity edit, over-capacity |
| `cycle_completions`, `cycle_completion_items` | 04 6.4 | complete flow and undo |
| `versions` | 04 7.1 | version lists/pages |
| `issue_versions` | 04 7.2 | affects/fix links |
| `releases` | 04 7.3 | notes artefact |
| `share_links` | 04 8.1 | `release_notes` link audience |
| `planning_events` | 04 14a | activity tab (`entity_kind` `cycle`,`release`) |
| `documents` | 04 13.1 | cycle review note (scope `cycle`) |
| `issues` (cols `cycle_id`, `estimate_points`, `remaining_estimate_s`, `status_category`, `started_at`, `completed_at`, `visibility`, `security_level_id`) | 02 3.6 | read/write via issue service only |
| `jobs`, `daily_job_runs`, `usage_counters`, `outbox` | 06 9.1, 9.9, 13.7, 9.2 | schedulers |

### 3.1 Column and index requests (never redefine; owner adds in its migration)

| ID | Table (owner) | Request | Why |
|---|---|---|---|
| R-F11-3 | `cycles` (04) | `completion_undone_at timestamptz null` | stops the hourly tick from re-completing a cycle whose completion was undone (RULE-14) |
| R-F11-4 | `cycles` (04), `versions` (04) | `restricted_issue_count int not null default 0` (maintained by rollups consumer; same semantic as `versions.restricted_issue_count` that 04 8.1 already assumes but does not define) | viewer-correct counts when restricted issues exist (S1) |

**Implementation status (Dec 26 2026):** the version counters consumer (F11-12, api #290) is built but not registered, pending an elevated restricted-aware issue read for system consumers. Until then the stored column is named `restricted_count` (not `restricted_issue_count`), is written as a lower bound (fix links minus readable linked issues) so it is above 0 whenever a restricted issue exists, and `Versions.withLive` falls back to live counts. See docs/build/claims/F11-12.md.

| R-F11-5 | `releases` (04) | `publish_seq int not null default 0` (incremented on every publish) | idempotency key for announce |
| R-F11-6 | `cycles` (04) | index `(workspace_id, team_id, cooldown_ends_at) WHERE deleted_at IS NULL` | "next cycle after X" lookup in rollover and planning |
| R-F11-7 | `issue_versions` (04) | index `(workspace_id, issue_id, kind)` is covered by PK prefix; add `(workspace_id, version_id, issue_id) WHERE kind='fix'` | unresolved-issue scan per version |
| R-F11-8 | `issues` (02) | existing index list item 25 must contain `ix_issues_cycle (workspace_id, cycle_id, sort_key, id) WHERE deleted_at IS NULL AND cycle_id IS NOT NULL` and `ix_issues_team_backlog (workspace_id, team_id, sort_key, id) WHERE deleted_at IS NULL AND archived_at IS NULL AND cycle_id IS NULL AND status_category IN ('triage','backlog','unstarted')` | planning backlog pane |
| R-F11-9 | `versions` (04) | unique partial `(workspace_id, scope_type, coalesce(team_id, project_id, NIL), lower(name)) WHERE deleted_at IS NULL` already exists; also needed: `releases(workspace_id, version_id)` unique (exists via `version_id unique`) | no change, listed for tests |
| R-F11-10 | jobs registry (06 9.8) | job kinds `planning.cycle_rollover`, `planning.release_move`, `planning.release_announce`, `planning.completion_items_purge` (queue `jobs-bulk`, last `notify-*` via channels) | section 8.6 |
| R-F11-11 | `job.started.kind` enum (events.md) | already has `cycle_rollover`, `release_move`; add `release_announce` | job events |
| R-F11-12 | settings (03 `setting_defs`) | `cycles.default_rollover_action` enum(`rollover`,`backlog`,`keep`) default `rollover`, scope W,T (inherit `cycles`); used when `cycles.auto_rollover=false` is overridden per complete | optional preselect in dialog (defaults to `rollover`; if absent, UI uses `rollover`) |
| R-F11-13 | settings (03 `setting_defs`) | `cycles.list_page_cap` and `releases.list_page_cap`, workspace scope int, default 100, bounds 1..250 (hard ceiling 250); per-workspace page cap for listCycles and complete-preview (`cycles.list_page_cap`; the complete-preview handler is not built yet, the contract promises the cap and F11-03 enforces it when the handler lands) and listVersions, listVersionIssues (`releases.list_page_cap`); listReleases is not capped by a setting (shared `First`, default 50, max 250); unreadable or out-of-range falls back to 100 | none (server enforced) |

**Migration ordering**: requires 04 migrations for cycles/versions/releases/documents (stream 6), 02 `issues`, 06 `jobs`/`outbox`. This feature adds no tables. Requested columns go into the 04 cycles/versions/releases migrations (before first release) or a follow-up expand migration `04_0xx_f11_requests`.

## 4. API contract

All routes under `/v1`. Auth: Bearer. Common params/responses come from `contract/common.yaml` (F2: `Cursor`, `PageInfo`, `Problem`, error codes `forbidden`, `not_found`, `validation_failed`, `conflict`, `gate_failed`, `ratelimited`, `entitlement_required`). Pagination `first` / `after`: default `min(50, cap)`; applies to `listCycles` and complete-preview (workspace setting `cycles.list_page_cap`) and `listVersions`, `listVersionIssues` (workspace setting `releases.list_page_cap`), default cap 100, bounds 1..250; `first` above that cap answers 400 `validation_failed` (path `first`, code `out_of_range`); the contract advertises the hard maximum 250 and says the default per-workspace cap is 100. complete-preview `first` is 1..250, default 100, capped by `cycles.list_page_cap` per the contract (handler not built yet, F11-03). `listReleases` is not setting-capped (shared `First`, default 50, max 250). Writes accept `Idempotency-Key`; user-editable aggregates (`cycles`, `versions`, `releases`) take `expected_version` (body) or `If-Match`. Rate-limit cost (`x-rate-limit-cost`): list = 1 + 0.1/scalar per object as in `12-api-conventions.md` 8; heavy ones are stated. All list responses are visibility-filtered (RULE-30).

Special behaviour:
- `POST /cycles/{id}/complete`: `200` when unfinished issues <= 200, else `202` with `job` (kind `planning.cycle_rollover`); `409 conflict` if already completed; `422 validation_failed` for an unknown action/target; `gate_failed` can occur per issue when rollover changes status (it does not; it only changes `cycle_id`), so per-issue failures return in `failed[]`, never as a request error.
- Plan limit: `POST /releases` returns `402 entitlement_required` with `extensions.feature = "releases"` or `"releases.max_pipelines"` and `extensions.limit`, `extensions.used`.

```yaml
# contract/planning-cycles-releases.yaml  (module: cycles + releases, F11)
openapi: 3.1.0
info:
  title: Draqen cycles, versions and releases
  version: 1.0.0
paths:
  /v1/cycles:
    get:
      operationId: listCycles
      summary: List cycles (keyset by starts_at desc, id desc)
      x-permission: cycle.read
      x-entitlement: core
      x-rate-limit-cost: "1 per object"
      parameters:
        - {name: team_id, in: query, required: true, schema: {type: string, format: uuid}}
        - {name: state, in: query, schema: {type: array, items: {$ref: '#/components/schemas/CycleState'}}, style: form, explode: false}
        - {name: include_deleted, in: query, schema: {type: boolean, default: false}}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50, description: 'default per-workspace cap is 100 (setting cycles.list_page_cap, 1..250)'}}
        - {name: after, in: query, schema: {type: string}}
        - {name: count, in: query, schema: {type: boolean, default: false}}
        - {name: order, in: query, schema: {type: string, enum: [starts_at_desc, starts_at_asc], default: starts_at_desc}, description: 'batch 33 (F11-34): starts_at_asc with state=upcoming and first=1 gives the next cycle (End of next cycle, Next cycle reminder preset)'}
        - {name: fields, in: query, schema: {type: string, enum: [full, picker]}, description: 'batch 33: picker returns {id, number, name, starts_at, ends_at, state} only (menu cycle picker; same visibility)'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CyclePage'}}}}
        '403': {$ref: 'common.yaml#/components/responses/Forbidden'}
    post:
      operationId: createCycle
      summary: Create a cycle manually (must not overlap another cycle incl. cooldown)
      x-permission: cycle.manage
      x-entitlement: core
      x-rate-limit-cost: 5
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/CycleCreate'}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/CycleResult'}}}}
        '409': {description: "conflict: cycle_overlap or cycles_disabled", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
        '422': {$ref: 'common.yaml#/components/responses/ValidationFailed'}
  /v1/cycles/{id}:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    get:
      operationId: getCycle
      x-permission: cycle.read
      x-entitlement: core
      x-rate-limit-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Cycle'}}}}
        '404': {$ref: 'common.yaml#/components/responses/NotFound'}
    patch:
      operationId: updateCycle
      summary: Edit name, description, dates (dates only while upcoming or current), capacity unit (upcoming only)
      x-permission: cycle.manage
      x-entitlement: core
      x-rate-limit-cost: 3
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/CyclePatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CycleResult'}}}}
        '409': {$ref: 'common.yaml#/components/responses/Conflict'}
        '422': {$ref: 'common.yaml#/components/responses/ValidationFailed'}
    delete:
      operationId: deleteCycle
      summary: Soft delete; only cycles that never started and hold no issues
      x-permission: cycle.manage
      x-entitlement: core
      x-rate-limit-cost: 3
      responses:
        '204': {description: Deleted}
        '409': {description: "conflict: cycle_started or cycle_has_issues", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/cycles/{id}/complete-preview:
    get:
      operationId: previewCycleCompletion
      summary: Unfinished issues, suggested target cycle, default action
      x-permission: cycle.complete
      x-entitlement: core
      x-rate-limit-cost: 10
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 100}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CompletionPreview'}}}}
  /v1/cycles/{id}/complete:
    post:
      operationId: completeCycle
      summary: Complete a cycle with rollover decisions; undo within 24 h
      x-permission: cycle.complete
      x-entitlement: core
      x-rate-limit-cost: 25
      x-idempotent: true
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/CompleteRequest'}}}
      responses:
        '200': {description: Completed synchronously, content: {application/json: {schema: {$ref: '#/components/schemas/CompleteResult'}}}}
        '202': {description: Rollover running as a job, content: {application/json: {schema: {$ref: '#/components/schemas/CompleteResult'}}}}
        '409': {$ref: 'common.yaml#/components/responses/Conflict'}
        '422': {$ref: 'common.yaml#/components/responses/ValidationFailed'}
  /v1/cycles/{id}/complete/undo:
    post:
      operationId: undoCycleCompletion
      summary: Revert the latest completion within undo_until (24 h); touched issues are skipped and reported
      x-permission: cycle.complete
      x-entitlement: core
      x-rate-limit-cost: 25
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/UndoResult'}}}}
        '409': {description: "conflict: undo_expired or nothing_to_undo", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/cycles/{id}/snapshots:
    get:
      operationId: getCycleSnapshots
      summary: Daily series for burndown, velocity inputs, CFD, scope creep; today row computed live (cached 60 s); sums NIL + visible security levels
      x-permission: cycle.read
      x-entitlement: core
      x-rate-limit-cost: 5
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
        - {name: basis, in: query, schema: {type: string, enum: [count, estimate], default: estimate}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/SnapshotSeries'}}}}
  /v1/teams/{team_id}/cycle-stats:
    get:
      operationId: getTeamCycleStats
      summary: Velocity over the last N completed cycles (default 6, max 24) and average of last 3
      x-permission: cycle.read
      x-entitlement: core
      x-rate-limit-cost: 5
      parameters:
        - {name: team_id, in: path, required: true, schema: {type: string, format: uuid}}
        - {name: last, in: query, schema: {type: integer, minimum: 1, maximum: 24, default: 6}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/TeamCycleStats'}}}}
  /v1/cycles/{id}/capacity:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    get:
      operationId: getCycleCapacity
      summary: Capacity rows plus planned load and over-capacity flag per member
      x-permission: cycle.read
      x-entitlement: core
      x-rate-limit-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CapacityStatusList'}}}}
    put:
      operationId: putCycleCapacity
      summary: Upsert capacity rows. Users holding only cycle.capacity.edit with own_only may send exactly their own row.
      x-permission: cycle.capacity.edit
      x-entitlement: core
      x-rate-limit-cost: 5
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/CapacityPut'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CapacityStatusList'}}}}
        '403': {$ref: 'common.yaml#/components/responses/Forbidden'}
  /v1/cycles/{id}/review:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    get:
      operationId: getCycleReview
      summary: Review note document reference (null until created)
      x-permission: cycle.read
      x-entitlement: core
      x-rate-limit-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CycleReview'}}}}
    patch:
      operationId: patchCycleReview
      summary: Create the review document from template if absent (ensure=true) and/or set its title; body edits go through the documents API/collab
      x-permission: cycle.review.edit
      x-entitlement: core
      x-rate-limit-cost: 5
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/CycleReviewPatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CycleReview'}}}}
  /v1/versions:
    get:
      operationId: listVersions
      x-permission: version.read
      x-entitlement: versions
      x-rate-limit-cost: "1 per object"
      parameters:
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: project_id, in: query, schema: {type: string, format: uuid}}
        - {name: state, in: query, schema: {type: array, items: {$ref: '#/components/schemas/VersionState'}}, style: form, explode: false}
        - {name: q, in: query, schema: {type: string, maxLength: 100}}
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50, description: 'default per-workspace cap is 100 (setting releases.list_page_cap, 1..250)'}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/VersionPage'}}}}
    post:
      operationId: createVersion
      x-permission: version.manage
      x-entitlement: versions
      x-rate-limit-cost: 3
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/VersionCreate'}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/VersionResult'}}}}
        '409': {description: "conflict: version_name_taken", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
        '422': {$ref: 'common.yaml#/components/responses/ValidationFailed'}
  /v1/versions/{id}:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    get:
      operationId: getVersion
      x-permission: version.read
      x-entitlement: versions
      x-rate-limit-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Version'}}}}
        '404': {$ref: 'common.yaml#/components/responses/NotFound'}
    patch:
      operationId: updateVersion
      summary: Edit metadata; `state` change uses the same body (planned|in_progress|released|archived) with optional move_unresolved_to
      x-permission: release.manage
      x-entitlement: versions
      x-rate-limit-cost: 5
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/VersionPatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/VersionResult'}}}}
        '409': {$ref: 'common.yaml#/components/responses/Conflict'}
        '422': {$ref: 'common.yaml#/components/responses/ValidationFailed'}
    delete:
      operationId: deleteVersion
      summary: Soft delete; links in issue_versions are removed; blocked while a published release exists
      x-permission: version.manage
      x-entitlement: versions
      x-rate-limit-cost: 5
      responses:
        '204': {description: Deleted}
        '409': {description: "conflict: release_published", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/versions/{id}/issues:
    get:
      operationId: listVersionIssues
      summary: Scope of a version (kind fix or affects), keyset by issue sort; supports filter AST
      x-permission: release.read
      x-entitlement: versions
      x-rate-limit-cost: "1 per object"
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
        - {name: kind, in: query, schema: {type: string, enum: [fix, affects], default: fix}}
        - {name: unresolved, in: query, schema: {type: boolean}}
        - {name: filter, in: query, schema: {type: string}, description: URL-encoded filter AST (12-api-conventions 5)}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50, description: 'default per-workspace cap is 100 (setting releases.list_page_cap, 1..250)'}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/VersionIssuesPage'}}}}
  /v1/versions/{id}/move-unresolved:
    post:
      operationId: moveUnresolvedIssues
      summary: Move unresolved fix-version links from this version to another (job when more than 100)
      x-permission: release.manage
      x-entitlement: versions
      x-rate-limit-cost: 25
      x-idempotent: true
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/MoveUnresolvedRequest'}}}
      responses:
        '200': {description: Done synchronously, content: {application/json: {schema: {$ref: '#/components/schemas/MoveUnresolvedResult'}}}}
        '202': {description: Job accepted, content: {application/json: {schema: {$ref: '#/components/schemas/MoveUnresolvedResult'}}}}
        '422': {$ref: 'common.yaml#/components/responses/ValidationFailed'}
  /v1/releases:
    get:
      operationId: listReleases
      x-permission: release.read
      x-entitlement: releases
      x-rate-limit-cost: "1 per object"
      parameters:
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: project_id, in: query, schema: {type: string, format: uuid}}
        - {name: status, in: query, schema: {type: array, items: {$ref: '#/components/schemas/ReleaseStatus'}}, style: form, explode: false}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ReleasePage'}}}}
    post:
      operationId: createRelease
      summary: Create the release (notes artefact) of a version; counts toward releases.max_pipelines
      x-permission: release.manage
      x-entitlement: releases
      x-rate-limit-cost: 5
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ReleaseCreate'}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/ReleaseResult'}}}}
        '402': {description: "entitlement_required (feature releases | releases.max_pipelines)", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
        '409': {description: "conflict: release_exists or slug_taken", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/releases/pipeline-usage:
    get:
      operationId: getPipelineUsage
      x-permission: release.read
      x-entitlement: releases
      x-rate-limit-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/PipelineUsage'}}}}
  /v1/releases/{id}:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    get:
      operationId: getRelease
      x-permission: release.read
      x-entitlement: releases
      x-rate-limit-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Release'}}}}
        '404': {$ref: 'common.yaml#/components/responses/NotFound'}
    patch:
      operationId: updateRelease
      summary: Title, slug, audience (audience change on a published release is rejected; unpublish first)
      x-permission: release.manage
      x-entitlement: releases
      x-rate-limit-cost: 3
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ReleasePatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ReleaseResult'}}}}
        '409': {$ref: 'common.yaml#/components/responses/Conflict'}
    delete:
      operationId: deleteRelease
      summary: Delete the artefact (version stays); blocked while published
      x-permission: release.manage
      x-entitlement: releases
      x-rate-limit-cost: 3
      responses:
        '204': {description: Deleted}
        '409': {description: "conflict: release_published", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/releases/{id}/notes:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    get:
      operationId: getReleaseNotes
      x-permission: release.read
      x-entitlement: releases
      x-rate-limit-cost: 2
      parameters:
        - {name: format, in: query, schema: {type: string, enum: [json, markdown], default: json}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Notes'}}}}
    put:
      operationId: putReleaseNotes
      summary: Replace notes (rich text, ADR-007) and generator_config; last-write-wins with expected_version
      x-permission: release.manage
      x-entitlement: releases
      x-rate-limit-cost: 5
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/NotesPut'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ReleaseResult'}}}}
        '409': {$ref: 'common.yaml#/components/responses/Conflict'}
  /v1/releases/{id}/notes/generate:
    post:
      operationId: generateReleaseNotes
      summary: Build draft notes from the fix-version scope. Does not save unless save=true. Never includes restricted issues; customers/link audience only customer_shared issues.
      x-permission: release.manage
      x-entitlement: releases
      x-rate-limit-cost: 30
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/GenerateRequest'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/GenerateResult'}}}}
  /v1/releases/{id}/notes/publish:
    post:
      operationId: publishReleaseNotes
      summary: Publish the notes page; audience link creates a share link (token returned once)
      x-permission: release.notes.publish
      x-entitlement: releases
      x-rate-limit-cost: 10
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/PublishRequest'}}}
      responses:
        '200': {description: Published, content: {application/json: {schema: {$ref: '#/components/schemas/PublishResult'}}}}
        '402': {description: "entitlement_required (share_links for audience link)", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
        '409': {$ref: 'common.yaml#/components/responses/Conflict'}
        '422': {description: "validation_failed: notes_empty, version_not_released_warning is a warning not an error", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/releases/{id}/notes/unpublish:
    post:
      operationId: unpublishReleaseNotes
      summary: Take the page down, revoke the link
      x-permission: release.notes.publish
      x-entitlement: releases
      x-rate-limit-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ReleaseResult'}}}}
  /v1/releases/{id}/notes/announce:
    post:
      operationId: announceReleaseNotes
      summary: Post to Slack/Teams route or email customer contacts; repeatable per channel (job)
      x-permission: release.notes.publish
      x-entitlement: releases
      x-rate-limit-cost: 20
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/AnnounceRequest'}}}
      responses:
        '202': {description: Accepted, content: {application/json: {schema: {$ref: '#/components/schemas/JobRef'}}}}
        '409': {description: "conflict: not_published", content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
components:
  schemas:
    CycleState: {type: string, enum: [upcoming, current, cooldown, completed]}
    CapacityUnit: {type: string, enum: [points, hours, issues]}
    CycleAction: {type: string, enum: [rollover, backlog, keep]}
    Cycle:
      type: object
      required: [id, team_id, number, starts_at, ends_at, cooldown_ends_at, state, capacity_unit, version, created_at, updated_at]
      properties:
        id: {type: string, format: uuid}
        team_id: {type: string, format: uuid}
        number: {type: integer}
        name: {type: [string, 'null']}
        description: {type: [string, 'null']}
        starts_at: {type: string, format: date-time}
        ends_at: {type: string, format: date-time}
        cooldown_ends_at: {type: string, format: date-time}
        completed_at: {type: [string, 'null'], format: date-time}
        state: {$ref: '#/components/schemas/CycleState'}
        auto_created: {type: boolean}
        review_document_id: {type: [string, 'null'], format: uuid}
        capacity_unit: {$ref: '#/components/schemas/CapacityUnit'}
        counters:
          type: object
          properties:
            scope_count: {type: integer}
            started_count: {type: integer}
            completed_count: {type: integer}
            canceled_count: {type: integer}
            scope_estimate: {type: number}
            completed_estimate: {type: number}
            scope_added_count: {type: integer}
            scope_removed_count: {type: integer}
            capacity_total: {type: number}
            hidden_count: {type: integer, description: restricted issues not visible to the viewer (S1); 0 when show_hidden_counts is false}
        completion:
          type: [object, 'null']
          properties:
            undo_until: {type: string, format: date-time}
            undone_at: {type: [string, 'null'], format: date-time}
            summary: {$ref: '#/components/schemas/CompletionSummary'}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
    CycleResult:
      type: object
      required: [success, cycle, last_sync_id]
      properties:
        success: {type: boolean}
        cycle: {$ref: '#/components/schemas/Cycle'}
        last_sync_id: {type: integer, format: int64}
    CyclePage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: '#/components/schemas/Cycle'}}
        page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}
        total_count: {type: integer}
    CycleCreate:
      type: object
      required: [team_id, starts_at, ends_at]
      properties:
        team_id: {type: string, format: uuid}
        name: {type: string, maxLength: 120}
        description: {type: string, maxLength: 4000}
        starts_at: {type: string, format: date-time}
        ends_at: {type: string, format: date-time}
        cooldown_ends_at: {type: string, format: date-time, description: defaults to ends_at + team cooldown_days}
    CyclePatch:
      type: object
      properties:
        expected_version: {type: integer}
        name: {type: [string, 'null'], maxLength: 120}
        description: {type: [string, 'null'], maxLength: 4000}
        starts_at: {type: string, format: date-time}
        ends_at: {type: string, format: date-time}
        cooldown_ends_at: {type: string, format: date-time}
        capacity_unit: {$ref: '#/components/schemas/CapacityUnit'}
    CompletionSummary:
      type: object
      required: [v, completed, rolled_over, moved_to_backlog, kept, scope_added, scope_removed, velocity]
      properties:
        v: {type: integer, const: 1}
        completed: {type: integer}
        rolled_over: {type: integer}
        moved_to_backlog: {type: integer}
        kept: {type: integer}
        scope_added: {type: integer}
        scope_removed: {type: integer}
        velocity: {type: number}
    PreviewIssue:
      type: object
      required: [id, identifier, title, status_id, status_category, assignee_ids]
      properties:
        id: {type: string, format: uuid}
        identifier: {type: string}
        title: {type: string}
        status_id: {type: string, format: uuid}
        status_category: {type: string}
        estimate: {type: [number, 'null']}
        assignee_ids: {type: array, items: {type: string, format: uuid}}
        suggested_action: {$ref: '#/components/schemas/CycleAction'}
    CompletionPreview:
      type: object
      required: [cycle_id, unfinished_count, issues, default_action, page_info]
      properties:
        cycle_id: {type: string, format: uuid}
        unfinished_count: {type: integer}
        hidden_count: {type: integer}
        issues: {type: array, items: {$ref: '#/components/schemas/PreviewIssue'}}
        target_cycle: {type: [object, 'null'], properties: {id: {type: string, format: uuid}, number: {type: integer}, starts_at: {type: string, format: date-time}}}
        default_action: {$ref: '#/components/schemas/CycleAction'}
        will_create_target: {type: boolean, description: no next cycle exists; one will be created on completion}
        page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}
    CompleteRequest:
      type: object
      required: [default_action]
      properties:
        default_action: {$ref: '#/components/schemas/CycleAction'}
        overrides:
          type: array
          maxItems: 5000
          items:
            type: object
            required: [issue_id, action]
            properties:
              issue_id: {type: string, format: uuid}
              action: {$ref: '#/components/schemas/CycleAction'}
        target_cycle_id: {type: [string, 'null'], format: uuid}
        create_review_note: {type: boolean, default: true}
    CompleteResult:
      type: object
      required: [cycle]
      properties:
        cycle: {$ref: '#/components/schemas/Cycle'}
        summary: {$ref: '#/components/schemas/CompletionSummary'}
        undo_until: {type: string, format: date-time}
        review_document_id: {type: [string, 'null'], format: uuid}
        failed: {type: array, items: {type: object, required: [issue_id, code], properties: {issue_id: {type: string, format: uuid}, code: {type: string}}}}
        job: {$ref: '#/components/schemas/JobRef'}
        last_sync_id: {type: integer, format: int64}
    UndoResult:
      type: object
      required: [cycle, restored, skipped]
      properties:
        cycle: {$ref: '#/components/schemas/Cycle'}
        restored: {type: integer}
        skipped: {type: array, items: {type: object, required: [issue_id, reason], properties: {issue_id: {type: string, format: uuid}, reason: {type: string, enum: [issue_moved, issue_deleted]}}}}
    SnapshotRow:
      type: object
      required: [snapshot_date, scope, unstarted, started, completed, canceled]
      properties:
        snapshot_date: {type: string, format: date}
        scope: {type: number}
        unstarted: {type: number}
        started: {type: number}
        completed: {type: number}
        canceled: {type: number}
        scope_added: {type: integer}
        scope_removed: {type: integer}
        capacity_total: {type: [number, 'null']}
        by_status: {type: object, additionalProperties: {type: object, properties: {n: {type: integer}, est: {type: number}}}}
        is_final: {type: boolean}
    SnapshotSeries:
      type: object
      required: [cycle_id, basis, days, ideal]
      properties:
        cycle_id: {type: string, format: uuid}
        basis: {type: string, enum: [count, estimate]}
        days: {type: array, items: {$ref: '#/components/schemas/SnapshotRow'}}
        ideal: {type: array, description: ideal remaining per working day, items: {type: object, properties: {date: {type: string, format: date}, remaining: {type: number}}}}
        hidden_count: {type: integer}
        computed_at: {type: string, format: date-time}
    TeamCycleStats:
      type: object
      required: [unit, cycles, avg_last_3]
      properties:
        unit: {$ref: '#/components/schemas/CapacityUnit'}
        avg_last_3: {type: number}
        cycles: {type: array, items: {type: object, properties: {cycle_id: {type: string, format: uuid}, number: {type: integer}, committed: {type: number}, completed: {type: number}, capacity: {type: number}, scope_added: {type: integer}}}}
    CapacityInput:
      type: object
      required: [user_id, capacity]
      properties:
        user_id: {type: string, format: uuid}
        capacity: {type: number, minimum: 0}
        availability_pct: {type: integer, minimum: 0, maximum: 100, default: 100}
        time_off_days: {type: number, minimum: 0, maximum: 99.9}
        note: {type: [string, 'null'], maxLength: 500}
    CapacityPut:
      type: object
      required: [rows]
      properties:
        rows: {type: array, maxItems: 200, items: {$ref: '#/components/schemas/CapacityInput'}}
    CapacityStatus:
      type: object
      required: [user_id, capacity, effective_capacity, planned, over_capacity, unit]
      properties:
        user_id: {type: string, format: uuid}
        capacity: {type: number}
        availability_pct: {type: integer}
        time_off_days: {type: number}
        effective_capacity: {type: number}
        planned: {type: number}
        completed: {type: number}
        over_capacity: {type: boolean}
        auto_copied: {type: boolean}
        unit: {$ref: '#/components/schemas/CapacityUnit'}
    CapacityStatusList:
      type: object
      required: [rows, capacity_total, planned_total]
      properties:
        rows: {type: array, items: {$ref: '#/components/schemas/CapacityStatus'}}
        capacity_total: {type: number}
        planned_total: {type: number}
        unassigned_planned: {type: number}
    CycleReview:
      type: object
      properties:
        document_id: {type: [string, 'null'], format: uuid}
        shareable_link_hint: {type: boolean, description: true when the caller may create a doc share link (doc.share_link.manage)}
    CycleReviewPatch:
      type: object
      properties:
        ensure: {type: boolean, default: true}
        title: {type: string, maxLength: 200}
    VersionState: {type: string, enum: [planned, in_progress, released, archived]}
    VersionScopeType: {type: string, enum: [workspace, team, project]}
    Version:
      type: object
      required: [id, scope_type, name, state, version, created_at, updated_at]
      properties:
        id: {type: string, format: uuid}
        scope_type: {$ref: '#/components/schemas/VersionScopeType'}
        team_id: {type: [string, 'null'], format: uuid}
        project_id: {type: [string, 'null'], format: uuid}
        name: {type: string}
        description: {type: [string, 'null']}
        state: {$ref: '#/components/schemas/VersionState'}
        start_date: {type: [string, 'null'], format: date}
        release_date: {type: [string, 'null'], format: date}
        released_at: {type: [string, 'null'], format: date-time}
        progress_pct: {type: number}
        issue_count: {type: integer}
        fixed_count: {type: integer}
        done_count: {type: integer}
        unresolved_count: {type: integer}
        hidden_count: {type: integer}
        release_id: {type: [string, 'null'], format: uuid}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
    VersionResult:
      type: object
      required: [success, version, last_sync_id]
      properties:
        success: {type: boolean}
        version: {$ref: '#/components/schemas/Version'}
        job: {$ref: '#/components/schemas/JobRef'}
        last_sync_id: {type: integer, format: int64}
    VersionPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: '#/components/schemas/Version'}}
        page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}
    VersionCreate:
      type: object
      required: [scope_type, name]
      properties:
        scope_type: {$ref: '#/components/schemas/VersionScopeType'}
        team_id: {type: string, format: uuid}
        project_id: {type: string, format: uuid}
        name: {type: string, minLength: 1, maxLength: 80}
        description: {type: string, maxLength: 4000}
        start_date: {type: string, format: date}
        release_date: {type: string, format: date}
    VersionPatch:
      type: object
      properties:
        expected_version: {type: integer}
        name: {type: string, minLength: 1, maxLength: 80}
        description: {type: [string, 'null'], maxLength: 4000}
        start_date: {type: [string, 'null'], format: date}
        release_date: {type: [string, 'null'], format: date}
        state: {$ref: '#/components/schemas/VersionState'}
        move_unresolved_to: {type: [string, 'null'], format: uuid, description: only with state=released}
        sort_before_id: {type: [string, 'null'], format: uuid}
    VersionIssuesPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {type: object, required: [id, identifier, title, status_id, status_category], properties: {id: {type: string, format: uuid}, identifier: {type: string}, title: {type: string}, status_id: {type: string, format: uuid}, status_category: {type: string}, issue_type_id: {type: string, format: uuid}, assignee_ids: {type: array, items: {type: string, format: uuid}}, priority: {type: integer}}}}
        page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}
        hidden_count: {type: integer}
    MoveUnresolvedRequest:
      type: object
      required: [to_version_id]
      properties:
        to_version_id: {type: string, format: uuid}
        kind: {type: string, enum: [fix], default: fix}
    MoveUnresolvedResult:
      type: object
      properties:
        moved: {type: integer}
        skipped_forbidden: {type: integer}
        job: {$ref: '#/components/schemas/JobRef'}
    ReleaseStatus: {type: string, enum: [draft, published, unpublished]}
    ReleaseAudience: {type: string, enum: [internal, customers, link]}
    Release:
      type: object
      required: [id, version_id, status, title, slug, audience, version, created_at, updated_at]
      properties:
        id: {type: string, format: uuid}
        version_id: {type: string, format: uuid}
        status: {$ref: '#/components/schemas/ReleaseStatus'}
        title: {type: string}
        slug: {type: string}
        audience: {$ref: '#/components/schemas/ReleaseAudience'}
        published_at: {type: [string, 'null'], format: date-time}
        published_by_id: {type: [string, 'null'], format: uuid}
        announced_at: {type: [string, 'null'], format: date-time}
        url: {type: [string, 'null'], format: uri}
        notes_text_preview: {type: [string, 'null'], maxLength: 300}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    ReleaseResult:
      type: object
      required: [success, release, last_sync_id]
      properties:
        success: {type: boolean}
        release: {$ref: '#/components/schemas/Release'}
        last_sync_id: {type: integer, format: int64}
    ReleasePage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: '#/components/schemas/Release'}}
        page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}
    ReleaseCreate:
      type: object
      required: [version_id]
      properties:
        version_id: {type: string, format: uuid}
        title: {type: string, maxLength: 200}
        slug: {type: string, pattern: '^[a-z0-9][a-z0-9-]{1,78}$'}
        audience: {$ref: '#/components/schemas/ReleaseAudience'}
        generate: {type: boolean, default: true}
    ReleasePatch:
      type: object
      properties:
        expected_version: {type: integer}
        title: {type: string, maxLength: 200}
        slug: {type: string, pattern: '^[a-z0-9][a-z0-9-]{1,78}$'}
        audience: {$ref: '#/components/schemas/ReleaseAudience'}
    GeneratorConfig:
      type: object
      properties:
        v: {type: integer, const: 1}
        group_by: {type: string, enum: [issue_type, label, component, priority, none], default: issue_type}
        include_types: {type: array, items: {type: string}}
        exclude_label_ids: {type: array, items: {type: string, format: uuid}}
        include_statuses: {type: string, enum: [completed, all], default: completed}
        show_assignee: {type: boolean, default: false}
        show_identifier: {type: boolean, default: true}
    RichText:
      type: object
      required: [json]
      properties:
        json: {type: object, description: ADR-007 schema-versioned ProseMirror document}
        text: {type: string}
        markdown: {type: string}
    Notes:
      type: object
      required: [release_id, version]
      properties:
        release_id: {type: string, format: uuid}
        notes: {$ref: '#/components/schemas/RichText'}
        generator_config: {$ref: '#/components/schemas/GeneratorConfig'}
        version: {type: integer}
    NotesPut:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        notes: {$ref: '#/components/schemas/RichText'}
        generator_config: {$ref: '#/components/schemas/GeneratorConfig'}
    GenerateRequest:
      type: object
      properties:
        generator_config: {$ref: '#/components/schemas/GeneratorConfig'}
        mode: {type: string, enum: [replace, merge], default: merge, description: merge replaces only generated blocks and keeps hand-written ones}
        save: {type: boolean, default: false}
    GenerateResult:
      type: object
      required: [notes, included_count, excluded]
      properties:
        notes: {$ref: '#/components/schemas/RichText'}
        included_count: {type: integer}
        excluded: {type: object, properties: {restricted: {type: integer}, not_customer_visible: {type: integer}, filtered: {type: integer}}}
        saved: {type: boolean}
    PublishRequest:
      type: object
      required: [audience]
      properties:
        audience: {$ref: '#/components/schemas/ReleaseAudience'}
        expected_version: {type: integer}
        link:
          type: object
          description: required when audience=link
          properties:
            expires_at: {type: string, format: date-time}
            restrict_customer_id: {type: [string, 'null'], format: uuid}
            restrict_mode: {type: string, enum: [visibility, login]}
            hide_fields: {type: array, items: {type: string}}
    PublishResult:
      type: object
      required: [release]
      properties:
        release: {$ref: '#/components/schemas/Release'}
        link_token: {type: [string, 'null'], description: shown once, only for audience link}
        warnings: {type: array, items: {type: string, enum: [version_not_released, empty_scope]}}
    AnnounceRequest:
      type: object
      required: [channel]
      properties:
        channel: {type: string, enum: [slack, teams, email]}
        channel_route_id: {type: string, format: uuid}
        customer_ids: {type: array, maxItems: 500, items: {type: string, format: uuid}}
        all_opted_in_customers: {type: boolean, default: false}
    PipelineUsage:
      type: object
      required: [used, limit]
      properties:
        used: {type: integer}
        limit: {type: [integer, 'null'], description: null = unlimited}
        pipelines: {type: array, items: {type: object, properties: {scope_type: {$ref: '#/components/schemas/VersionScopeType'}, scope_id: {type: string, format: uuid}, release_count: {type: integer}}}}
    JobRef:
      type: object
      required: [id, kind]
      properties:
        id: {type: string, format: uuid}
        kind: {type: string}
```

## 5. Events, notifications, webhooks, realtime

All names exist in `catalogs/events.md` 3.9/3.10/3.12 or `addenda/04-events.md`; **no new events** (so no `catalogs/addenda/F11-events.md`; none needed). Payloads as catalogued; deltas below.

| Event | Emitted by | Delta / note |
|---|---|---|
| `cycle.created` | `Create`, scheduler (`source` auto/manual) | |
| `cycle.updated` | `Update` | changed fields incl. dates |
| `cycle.started` | tick when `starts_at <= now` | idempotent via `cycles.started_event_marker`: tick uses `daily_job_runs`-style guard `(cycle_id,'started')` in `outbox.idempotency_key = cycle:{id}:started` |
| `cycle.cooldown_started` | tick at `ends_at` when `cooldown_ends_at > ends_at` | |
| `cycle.completed` | `Complete` / tick | `rollover_mode` auto/manual; `undo_until = completed_at + 24h`; `review_document_id` |
| `cycle.completion_undone` | `UndoCompletion` | |
| `cycle.deleted` | `Delete` | |
| `cycle.snapshot_taken` | `planning.snapshot_nightly` | one event per cycle per day (NIL row values) |
| `capacity.updated` | `PutCapacity` | one event per changed row; `unit` enum also `issues` (catalogue lists `points,hours`; REQUEST R-F11-13 to extend enum) |
| `issue.cycle_changed` | issue service from `BatchSetCycle` | `reason` `rollover` for auto/manual rollover; `planning` for planning-view drag |
| `release.created/updated/state_changed/released/issues_moved/deleted` | `VersionService` (table `versions`) | payload `release {...}` is built from the version row; `release.created` also fires when a `releases` row is created? **No**: release (artefact) creation emits `release.updated` with `changed=['notes_artefact']` (D-F11-2 default) |
| `release.notes_updated/published/unpublished/announced` | `ReleaseService` | `posted_to` lists channel names after announce |
| `issue.field_changed` | `issues.port.SetVersions`, move-unresolved | key `fix_versions`/`affects_versions` |
| `share_link.created/revoked` | share service | `resource_type=release_notes` |
| `job.started/progress/completed/failed` | worker | kinds `cycle_rollover`, `release_move`, `release_announce` |
| `document.created` | documents service | scope `cycle` |

**Consumers**: `events-rollups` (`rollups.Recompute` on scope key `cycle:{id}`, `version:{id}`) handles `issue.cycle_changed|completed|canceled|reopened|estimate_changed|created|deleted|security_level_changed` and `issue.field_changed` of version keys; `events-publish` renders release notes page on `release.notes_published|unpublished|updated(published)` and `share_link.*`; `events-notifications` handles `NT: system_notice` (cycle started/completed to team; `release.released` to owner) and `NT: release_notes` (customer contacts opted in, audience customers).
**Webhooks**: resource `Cycle` (`cycle.*`), `Release` (`release.*`). Class B payload: customer-safe projection excludes counters for webhooks without `include_internal`; `Release` payload for `release.notes_published` uses `P-RELNOTES`.
**Realtime**: SSE invalidation `{type: "cycle"|"release"|"version"|"member_capacity", id, sync_id}` (channels `ws`, per catalogue 6). `job.progress` ephemeral for rollover/move progress bars.
**Notifications**: `system_notice` cycle started/completed (team subscribers, optional per team setting `notifications.cycle_system_notice`, default on for completed only; existing 03 notification defaults decide), `release_notes` to customers per `release.notes_published`.

## 6. Permissions and visibility

| Operation | Atom (existing) | Scope | Audit |
|---|---|---|---|
| List/get cycles, snapshots, capacity read, stats | `cycle.read` | team | none |
| Create/edit/delete cycle | `cycle.manage` | team | log |
| Complete, undo | `cycle.complete` | team | log |
| Edit capacity | `cycle.capacity.edit` (cond `own_only` = row of self) | team | log |
| Review note ensure/title | `cycle.review.edit`; body edit via `doc.edit` on the doc (scope inherits team) | team | log |
| Assign issue to cycle | `issue.update` + `field.cycle.edit` on the issue (planning drag uses `issue.bulk_update` for batches) | team | log |
| Cycle settings | `team.settings.cycles.edit` (not in this API; writes `settings`) | team | log |
| List/get versions, pickers | `version.read` | workspace/team/project | none |
| Create/delete version, rename, reorder | `version.manage` | | log |
| Change state, dates, move unresolved, create/edit/delete release artefact, generate notes | `release.manage` | | log |
| Read releases and notes | `release.read` (internal and guest/link principal) | | none |
| Publish, unpublish, announce | `release.notes.publish` (+ `share_links` entitlement for audience `link`; creating the link also needs the link creator's `release.notes.publish`, no separate `*.share_link.manage` atom for releases) | | security |
| Set `fix_versions`/`affects_versions` on issues | `issue.update` + `field.fix_versions.edit` / `field.affects_versions.edit` | | log |
| Pipeline usage | `release.read` | | none |

No new atoms; no `catalogs/addenda/F11-permissions.md`.

**Customers/guests/security levels**
- Cycles are never customer visible (`events.md` R9). Customer principals get `403`/`404` on every cycle route; `issues.cycle_id` is stripped from customer-shaped issues.
- Release notes: customers see only published notes with `audience in ('customers','link')` (customer list route uses `draqen_public` path for `link`); the **content** was generated excluding `visibility='internal'` and restricted issues; page excludes `hide_fields`.
- Issue security levels (S1): generator, release page lists, version counters shown to a link principal and cycle charts use the viewer predicate; internal viewers see `hidden_count` (only if `security.show_hidden_counts`), never a breakdown.
- Private teams: cycles of a private team inherit team visibility; `/v1/versions` with `scope_type=team` obeys team membership; workspace versions visible to all internal.

## 7. Business rules and edge cases

Cycles
- RULE-1 Cycles are enabled per team by `cycles.enabled`; when false, `POST /cycles` returns `409 cycles_disabled`, the tick ignores the team, and existing cycles stay readable. i18n `cycles.error.disabled`.
- RULE-2 `starts_at`/`ends_at`/`cooldown_ends_at` are normalised to team-timezone local midnight; `ends_at > starts_at`; `cooldown_ends_at >= ends_at`; violation `validation_failed` `cycles.error.dates`.
- RULE-3 Cycles of a team never overlap, cooldown included (DB gist exclusion); the API maps SQLSTATE `23P01` to `409 cycle_overlap` with `extensions.conflicting_cycle_id`. Concurrent creates: `pg_advisory_xact_lock(hashtext('cycle:'||team_id))`; `number = max+1` under that lock; `23505` on `(team_id, number)` is retried once.
- RULE-4 `PATCH` dates allowed only while `state in (upcoming, current)`; changing `starts_at` of a started cycle is rejected (`cycles.error.started_start_locked`); extending `ends_at` of a current cycle is allowed and shifts nothing else; `capacity_unit` only while `upcoming`.
- RULE-5 Delete only when `starts_at > now()` and zero issues; otherwise `409`. Deleted cycles' issues (none) n/a; deleted auto cycles are not re-created into the same slot by the tick that day (tick considers soft-deleted rows' range as gap only after `cycles.auto_create_ahead` recount; a manual deletion inside the horizon is respected until settings change) — implemented by recreating only when `count(non-completed future) < ahead` which would refill; to avoid fights the tick skips teams with `cycles.auto_create_ahead` unchanged and a deletion in the last 24 h (stored in `daily_job_runs` marker `cycles.tick:{team}:{day}`).
- RULE-6 State is computed (view `cycles_v`): `upcoming` (`now < starts_at`), `current` (`starts_at <= now < ends_at` and `completed_at` null... `completed_at` may be set early by manual complete, then state `completed`), `cooldown` (`ends_at <= now < cooldown_ends_at`), `completed` (otherwise or `completed_at` not null and `now >= ends_at`). A manual complete before `ends_at` makes state `completed` immediately and leaves the remaining days as free time.
- RULE-7 An issue belongs to at most one cycle (`issues.cycle_id`), the cycle must belong to the issue's team (DB trigger in 02); assigning to a completed cycle is rejected `422 cycle_completed` except undo; assigning to a past, uncompleted cycle (pending auto-complete) is allowed.
- RULE-8 Scope change: if an issue enters the cycle while `now >= starts_at` and `completed_at` null then `scope_added_count += 1` and today's snapshot `scope_added`; if it leaves, `scope_removed_count += 1`. Moves before start and rollover entries never count. Created-in-cycle issues count as added. Counters are recomputed from `issue_events` by reconcile, so redelivery is idempotent.
- RULE-9 Complete (manual): requires `completed_at IS NULL`; `409 conflict` if already completed (incl. concurrent double click: row lock `SELECT ... FOR UPDATE` on the cycle). Unfinished = `status_category NOT IN ('completed','canceled')`. `canceled` counts as finished but not toward velocity. Each unfinished issue gets exactly one action: override > `default_action`. `rollover` requires a target cycle: `target_cycle_id` or the next non-deleted, non-completed cycle by `starts_at`; if none exists one is created at `cooldown_ends_at` (`will_create_target=true`); if the team has `cycles.enabled=false` target missing -> action downgrades to `backlog` and `summary` records it. `backlog`: `cycle_id = NULL`, status unchanged. `keep`: stays in the completed cycle (shown as unfinished in review).
- RULE-10 Auto-complete runs from the tick at the first tick with `now >= ends_at` for cycles with `completed_at IS NULL AND completion_undone_at IS NULL`: `default_action = rollover` when `cycles.auto_rollover` else `keep`; mode `auto`; `completed_by_id` null. `cycle.cooldown_started` is emitted first when cooldown is on, then `cycle.completed`.
- RULE-11 > 200 unfinished issues: completion is a job (`planning.cycle_rollover`, queue `jobs-bulk`), chunked 500 issues per tx; `cycle.completed` is emitted when the last chunk commits; the cycle shows `state=current` with `completion_in_progress=true` (`cycle_completions` row exists with `summary.v=1`, `undo_until` set at finish). Re-run safe: items already in `cycle_completion_items` are skipped.
  - Implementation status (Dec 25 2026): api #287 implements the plan as a header-only row in `cycle_completions` (pending summary without `v`) plus `cycle_completion_items` only for explicit per-issue overrides (at most 5000); issues without an item get the header default action in the job (F11-05), so there is no plan item row per issue. Spec text above unchanged.
- RULE-12 Undo (`POST complete/undo`) allowed while `now < undo_until` and `undone_at IS NULL`, on the latest completion. For each item: restore `cycle_id = from_cycle_id` only if the issue's current `cycle_id = to_cycle_id` and not deleted; otherwise reported in `skipped`. Then `completed_at = NULL`, `completion_undone_at = now()`, `cycle_completions.undone_at/by` set, auto-created target cycle is **kept** (not deleted). Review document is kept. Counters recomputed. `409 undo_expired` after 24 h.
- RULE-13 The review document is created at completion when `create_review_note` (default true) using template `cycle_review` pre-filled with the summary (completed list, carried over, scope added/removed, velocity); created once per cycle (partial unique); on undo it stays.
- RULE-14 After undo the tick never auto-completes that cycle again; only manual complete is possible (`completion_undone_at` set; R-F11-3).
- RULE-15 Auto-create: tick keeps `cycles.auto_create_ahead` non-completed future cycles (`starts_at > now`) per team. First cycle starts at the next local `start_weekday` (today if it is that weekday and local time is before 23:59 -> today 00:00 is already past, so use next occurrence strictly after now). Subsequent cycles start at previous `cooldown_ends_at`. Changing `length_days`, `cooldown_days`, `start_weekday` affects **only cycles created afterwards**; existing future cycles keep dates (user edits them). Setting change enqueues an immediate tick for the team (consumer of `setting.updated` keys `cycles.*`).
- RULE-16 Auto-created cycles copy forward capacity: for each `member_capacity` row of the previous cycle where the user is still an active team member, insert `(auto_copied=true, set_by_id=null)`; inactive or removed members skipped. `capacity_total` maintained by the same statement.
- RULE-17 Capacity: `effective_capacity = capacity * availability_pct/100 - time_off_days * (capacity / working_days_in_cycle)` floored at 0, `working_days` from the workspace calendar (regional working days, default Mon-Fri); for unit `issues` time off is ignored. `planned` = sum of estimate of open assigned issues in the cycle (primary assignee only; multi-assignee issues count fully for the primary assignee, D-F11-3). `over_capacity = planned > effective_capacity AND effective_capacity > 0`. `cycles.capacity_enabled=false` hides capacity UI and API returns 409 `capacity_disabled` on PUT. Issues without estimate count 0 for points/hours and 1 for `issues`; the UI shows "N unestimated".

**Implementation status (Dec 26 2026):** api #288 (F11-09, PARTIAL) mounts `getCycleCapacity` and `putCycleCapacity`. The setting `cycles.capacity_enabled` (default false) gates the put: while false it returns 409 `capacity_disabled`; reads stay available. The stored-body replay of the put enforces the same gate (a settings read error refuses the replay). The `capacity.updated` unit enum in the catalogue lists only `points` and `hours`, while a cycle in unit `issues` sends `issues`: gap, covered by R-F11-13 (ask Michael or fix the enum in the docs; not decided here). The spec text above is unchanged.

- RULE-18 `cycle.capacity.edit` with `own_only`: a request containing any row other than the caller's returns `403` for the whole request (no partial application); a holder of `cycle.manage` can set any.
- RULE-19 Snapshots: nightly job writes yesterday's final row (per security level present) in the **team** timezone day; today's row is live; all rows of finished days are immutable (`is_final`). Cycles imported mid-flight are backfilled from `issue_events`. Series for a viewer = NIL row + rows of levels the viewer can see; `hidden_count` = sum of other levels (only when `security.show_hidden_counts`).
- RULE-20 Velocity = `completed_estimate` of completed cycles (excluding canceled); `avg_last_3` over the last 3 completed cycles; uses cycle's own unit; cycles with different units are listed but averaged only within the latest unit.
- RULE-21 Planning drag/`Shift+C` assigns via `issue.bulk_update`-class path with `reason='planning'`; assigning a **restricted** issue the user cannot see is impossible (not listed); batch max 250 per call (convention).

Versions and releases
- RULE-22 Version name unique per scope (case-insensitive, among non-deleted); `409 version_name_taken`. A scope of `team` requires `team_id`, `project` requires `project_id`; checks mirror DB.
- RULE-23 An issue can only receive a version whose scope contains it: `workspace` any, `team` same team, `project` same project. Violation `422 version_scope_mismatch`. Multiple fix versions per issue allowed; `affects` and `fix` are independent.
- RULE-24 State machine: `planned -> in_progress -> released -> archived`, plus `released -> in_progress` (reopen, allowed only while no published release exists... published releases do not block reopen, they only warn) and `planned -> released` direct; `archived -> released` (unarchive restores prior state `released`); any other transition `422 invalid_state_transition`. Setting `released` sets `released_at = now()` (clears on reopen) and emits `release.state_changed` + `release.released` (`issue_count`, `unresolved_count`).
- RULE-25 Releasing with unresolved issues: request may pass `move_unresolved_to` (a non-archived, non-released version in a scope compatible with each issue) or `null` to leave them. The UI always asks; API default leaves them and returns warning `unresolved_remaining` in headers is not used (no header; the response `version.unresolved_count` tells).
- RULE-26 Move unresolved: set `issue_versions(kind='fix')` of the source to the target for issues with `status_category NOT IN ('completed','canceled')`; issues that already have the target just lose the source link; issues for which the actor lacks `issue.update` or `field.fix_versions.edit` are skipped and counted `skipped_forbidden`; only target scopes compatible with the issue (RULE-23) else `422 version_scope_mismatch` for the whole call if target scope is narrower than source in a way that excludes any issue (checked up front with a count query). Idempotent (a rerun moves nothing). > 100 issues -> job `planning.release_move`, group key `version:{from}`.
- RULE-27 Delete version: removes `issue_versions` rows (emits `issue.field_changed` per issue via job when > 100) and soft-deletes; blocked (`409 release_published`) while a `releases` row with `status='published'` exists. Archive hides from pickers but keeps links.
- RULE-28 One `releases` row per version (unique `version_id`); creating requires entitlement `releases` and pipeline capacity (RULE-31); slug unique per workspace (`409 slug_taken`), default slug = slugified `title` plus `-` + short id on conflict; slug immutable after first publish (changing it breaks links) unless unpublished.
- RULE-29 Notes concurrency: `PUT notes` uses `expected_version`; mismatch `409 conflict` with current object (ADR-007 last-write-wins with check); generation never overwrites unsaved edits (client sends `save=false` then PUTs).
- RULE-30 Visibility of data: every list/count query appends the viewer predicate (visibility function of 01 4.4) and customer-scoped principals the ADR-008 predicate; stored counters on `versions`/`cycles` are used only when `restricted_issue_count = 0` and the principal is internal; otherwise live counts.
- RULE-31 Pipeline limit: entitlement `releases.max_pipelines` (Free/Pro 0, Plus 15, Enterprise null). `used` = count of distinct pipelines (glossary) with a non-deleted, non-archived release row. Creating the first release in a new scope when `used >= limit` returns `402 entitlement_required` (`feature=releases.max_pipelines`, `limit`, `used`). Releasing the last release row of a scope (delete, or its version archived) frees the slot. Downgrade below limit: nothing is deleted; existing releases stay editable; creating in new scopes is blocked (like Linear). `releases=false` plans (Free, Pro): versions work, release artefact routes return `402 releases`.
- RULE-32 Generator output is deterministic: sort groups by group order (`issue_types.position`, label name, component name, priority 1..4,0), items by `issues.completed_at, number`; per item `[DQ-12] Title` (identifier link) plus optional assignee display; titles are HTML-escaped via the ProseMirror schema only; max 2000 items (then adds a truncation note and `excluded.filtered`). Customers/link audience: only `visibility='customer_shared'` and `security_level_id IS NULL`; internal audience: excludes restricted too (S1 P04.3: restricted never in notes).
- RULE-33 Merge mode: generated blocks carry attr `generated=true` and `group_key`; regeneration replaces blocks whose `group_key` still exists, appends new groups, keeps blocks with `generated=false` (hand-written) untouched, drops generated blocks with no items.
- RULE-34 Publish: requires non-empty notes (`422 notes_empty`); audience `internal` makes the page visible to members with `release.read`; `customers` makes it visible to customer contacts via the customer portal and notifies those who opted in (`release_notes` notification) only through `announce`, never implicitly; `link` creates a `share_links` row (`target_type='release_notes'`, mode `live`, `expires_at` required and <= `share.max_expiry_days`) and returns the token once. Re-publish bumps `publish_seq`, keeps the link unless audience changed; changing audience requires unpublish.
- RULE-35 Unpublish: `status='unpublished'`, revokes the share link, emits `release.notes_unpublished`, `events-publish` removes the pre-rendered page and invalidates CDN.
- RULE-36 Announce: only when `status='published'`; channels `slack|teams` need `channel_route_id` of an enabled route; `email` goes to contacts of `customer_ids` (or all opted-in when `all_opted_in_customers`), only when audience is `customers` or `link`; at most one pending announce job per `(release, channel, route)`; each run writes `announce.sent[]` and `announced_at`; `Idempotency-Key` header prevents double sends; failure of one recipient does not fail the job (partial results in `result`).
- RULE-37 Import/sync origin: versions/releases created by importers carry `origin`; the generator and state machine do not apply to `origin='synced'` versions' state (state follows the source; manual change returns `409 synced_readonly` unless the connector allows write-back).
- RULE-38 Tenant isolation: all queries run under RLS GUCs; cross-tenant ids return `404`, never `403`.
- RULE-39 Soft delete/undo: deleted cycles/versions/releases are in the trash 30 days (04 retention `planning.trash`); restoring a version re-creates `issue_versions` only if the delete was not job-purged (links are soft-deleted with `deleted_at`? no: `issue_versions` has no soft delete, so delete of a version with links is permanent for links; UI warns, D-F11-4).
- RULE-40 Error messages are i18n keys in section 9.12; server returns `code` plus `message` in the user's language, `fields[]` where relevant.

## 8. Backend design

### 8.1 Package layout (`internal/`; each handler file <= ~80 lines)

```
internal/cycles/
  api.go                 // interfaces (2.2)
  model.go               // Cycle, state computation, DTO mapping
  state.go               // ComputeState(now, c) CycleState; cycles_v SQL mirror
  repo.go                // pgx queries (list, get, insert, lock, update)
  repo_planning.go       // backlog/next-cycle queries, capacity status
  service_create.go      // Create, Update, Delete (+ advisory lock)
  service_complete.go    // Complete orchestration, preview
  service_rollover.go    // chunk apply, items write
  service_undo.go
  service_capacity.go
  service_snapshots.go   // live-today + series assembly + ideal line
  service_review.go
  scheduler.go           // Tick
  scheduler_autocreate.go
  scheduler_autocomplete.go
  jobs_snapshot.go       // planning.snapshot_nightly
  jobs_rollover.go       // planning.cycle_rollover
  jobs_reconcile.go      // planning.reconcile (cycle part)
  consumer_rollups.go    // events-rollups: cycle counters + scope creep
  handlers_cycles.go, handlers_complete.go, handlers_capacity.go, handlers_charts.go, handlers_review.go
internal/releases/
  api.go, model.go, repo.go
  version_service.go, version_state.go, version_issues.go
  release_service.go, release_pipeline.go     // plan limit
  notes_generate.go, notes_merge.go, notes_render.go
  publish.go, announce.go
  jobs_move.go                                 // planning.release_move
  jobs_announce.go                             // planning.release_announce
  consumer_rollups.go                          // version counters
  handlers_versions.go, handlers_releases.go, handlers_notes.go, handlers_publish.go
```
Wiring: `cmd/api` mounts handlers; `cmd/worker` registers job kinds and the `tick-cycles` handler; `cmd/consumers` registers `events-rollups` handlers.

### 8.2 Hot queries and indexes

Cycle list (`ix cycles(workspace_id, team_id, starts_at desc, id desc) WHERE deleted_at IS NULL`):
```sql
SELECT c.* FROM cycles_v c
WHERE c.workspace_id=$1 AND c.team_id=$2 AND c.deleted_at IS NULL
  AND ($3::text[] IS NULL OR c.state = ANY($3))
  AND (c.starts_at, c.id) < ($4, $5)          -- keyset
ORDER BY c.starts_at DESC, c.id DESC LIMIT $6;
```
Tick selection (index `(workspace_id, ends_at) WHERE completed_at IS NULL AND deleted_at IS NULL`):
```sql
SELECT id, team_id FROM cycles
WHERE workspace_id=$1 AND completed_at IS NULL AND completion_undone_at IS NULL
  AND deleted_at IS NULL AND ends_at <= $2 FOR UPDATE SKIP LOCKED LIMIT 100;
```
Planning backlog pane (uses R-F11-8 `ix_issues_team_backlog`):
```sql
SELECT i.id, i.identifier, i.title, i.estimate_points, i.sort_key
FROM issues i
WHERE i.workspace_id=$1 AND i.team_id=$2 AND i.deleted_at IS NULL AND i.archived_at IS NULL
  AND i.cycle_id IS NULL AND i.status_category IN ('triage','backlog','unstarted')
  AND <visibility predicate> AND (i.sort_key,i.id) > ($3,$4)
ORDER BY i.sort_key, i.id LIMIT 100;
```
(The UI reads this from the local store; the query is the server fallback and the bootstrap path.)
Cycle live counters (rollups `Recompute(cycle:{id})`, one statement, uses `ix_issues_cycle`):
```sql
SELECT count(*) FILTER (WHERE true) scope_count,
       count(*) FILTER (WHERE status_category='started') started_count,
       count(*) FILTER (WHERE status_category='completed') completed_count,
       count(*) FILTER (WHERE status_category='canceled') canceled_count,
       coalesce(sum(est) FILTER (WHERE status_category <> 'canceled'),0) scope_estimate,
       coalesce(sum(est) FILTER (WHERE status_category='completed'),0) completed_estimate,
       count(*) FILTER (WHERE security_level_id IS NOT NULL) restricted_issue_count
FROM (SELECT status_category, security_level_id,
        CASE $unit WHEN 'points' THEN coalesce(estimate_points,0)
                   WHEN 'hours'  THEN coalesce(remaining_estimate_s,0)/3600.0 ELSE 1 END est
      FROM issues WHERE workspace_id=$1 AND cycle_id=$2 AND deleted_at IS NULL) s;
```
Capacity status:
```sql
SELECT mc.user_id, mc.capacity, mc.availability_pct, mc.time_off_days,
       coalesce(sum(est) FILTER (WHERE i.status_category NOT IN ('completed','canceled')),0) planned,
       coalesce(sum(est) FILTER (WHERE i.status_category = 'completed'),0) completed
FROM member_capacity mc
LEFT JOIN issue_assignees ia ON ia.workspace_id=mc.workspace_id AND ia.user_id=mc.user_id AND ia.is_primary
LEFT JOIN issues i ON i.id=ia.issue_id AND i.workspace_id=mc.workspace_id AND i.cycle_id=mc.cycle_id AND i.deleted_at IS NULL
WHERE mc.workspace_id=$1 AND mc.cycle_id=$2 GROUP BY mc.user_id, mc.capacity, mc.availability_pct, mc.time_off_days;
```
(Estimate expression as above; assignment join relies on 02's `issue_assignees(workspace_id, user_id, issue_id)` index.)
Version scope listing (R-F11-7 + 04 7.2 index):
```sql
SELECT i.id, i.identifier, i.title, i.status_id, i.status_category, i.priority
FROM issue_versions iv JOIN issues i ON i.workspace_id=iv.workspace_id AND i.id=iv.issue_id
WHERE iv.workspace_id=$1 AND iv.version_id=$2 AND iv.kind=$3 AND i.deleted_at IS NULL
  AND <visibility predicate> AND ($4::bool IS NULL OR ($4 = (i.status_category NOT IN ('completed','canceled'))))
  AND (i.sort_key, i.id) > ($5,$6) ORDER BY i.sort_key, i.id LIMIT $7;
```
Pipeline count:
```sql
SELECT count(*) FROM (
  SELECT DISTINCT v.scope_type, coalesce(v.team_id, v.project_id, v.workspace_id) AS scope_id
  FROM releases r JOIN versions v ON v.workspace_id=r.workspace_id AND v.id=r.version_id
  WHERE r.workspace_id=$1 AND v.deleted_at IS NULL AND v.archived_at IS NULL) p;
```
(`releases` at most a few hundred rows per workspace; the join is on PKs; no extra index.)

### 8.3 Transactions and outbox
- `Complete` (<= 200 unfinished): one transaction: `SELECT ... FROM cycles WHERE id=$1 FOR UPDATE` -> check -> insert `cycle_completions` + `cycle_completion_items` -> `issues.port.BatchSetCycle(tx, ...)` per action group (reason `rollover`) -> optional create target cycle -> set `completed_at`, `cooldown`-state events -> optional `documents.CreateInScope` (same tx, may be async fallback if it fails: completion still commits, `review_document_id` stays null and a retry job `planning.cycle_review_create` is not needed; the UI "Create review note" button calls `PATCH /review`) -> outbox: `cycle.completed`, `issue.cycle_changed` (by issue service), `cycle.created` (if target) -> `planning_events` rows. Rows in `outbox` and `workspace_sync` allocated in the same tx.
- Job path: transaction 1 inserts completion row (`summary` null) and marks cycle `completion_in_progress` (represented by `cycle_completions.summary = '{}'`); chunks commit independently; final tx sets `completed_at`, summary, emits `cycle.completed`.
- `SetState(released)`: tx: lock version; optional `MoveUnresolved` inline when <= 100; set state/`released_at`; outbox `release.state_changed`, `release.released`.

### 8.4 Algorithms (pseudocode)

Tick (hourly; job `planning.cycles_tick`, per workspace; idempotent):
```
for team in teams where setting(cycles.enabled):
    tz = setting(regional.timezone, team); now_l = now.In(tz)
    lock advisory(hash('cycles.tick:'+team))
    # 1 start events
    for c in cycles where starts_at<=now and started_marker absent: emit cycle.started (idempotency key cycle:id:started)
    # 2 end of cycle
    for c in cycles where ends_at<=now and completed_at null and completion_undone_at null:
        if cooldown_ends_at > ends_at: emit cycle.cooldown_started (key cycle:id:cooldown)
        Complete(c, mode=auto, default_action = auto_rollover ? rollover : keep)   # job when >200
    # 3 auto-create
    future = count(cycles where team and starts_at>now and completed_at null and deleted_at null)
    next_start = max(cooldown_ends_at of latest cycle) or firstStart(now_l, start_weekday)
    while future < ahead:
        start = localMidnight(next_start, tz); end = localMidnight(start + length_days, tz)
        cd_end = localMidnight(end + cooldown_days, tz)
        INSERT cycles ... ON CONFLICT DO NOTHING   # gist exclusion + unique(number)
        copyCapacity(prev, new); emit cycle.created(source=auto); next_start = cd_end; future++
```
`firstStart(now_l, wd)` = date of the next `wd` strictly after `now_l`'s date. DST safe: arithmetic on local dates then converted with `time.Date(y,m,d,0,0,0,0,tz)`.

Complete + rollover:
```
func Complete(id, in):
  tx: c = lockCycle(id); if c.completed_at != nil -> Conflict
  unfinished = select ids,status from issues where cycle_id=id and status_category not in (completed,canceled)
  target = in.target ?? nextCycle(team, after=c.cooldown_ends_at) ?? createNext(c)
  actions = map(issue -> overrides[issue] ?? in.default_action)
  if action==rollover && target==nil: action = backlog
  insert cycle_completions(mode, completed_by_id, undo_until=now+24h)
  for group in groupBy(actions): items insert; BatchSetCycle(group.ids, group.target, reason='rollover')
  summary = {completed: count completed, rolled_over, moved_to_backlog, kept, scope_added, scope_removed, velocity: completed_estimate}
  update cycles set completed_at=now() (min(now, ends_at) if auto), version=version+1
  emit events; return summary
```
Undo: lock cycle; find latest completion with `undone_at null and undo_until>now`; for items where `to_cycle_id` matches current `issues.cycle_id` (for backlog items `cycle_id IS NULL`) -> `BatchSetCycle(from_cycle_id, reason='manual')`; clear `completed_at`, set `completion_undone_at`; completion `undone_at`; emit `cycle.completion_undone`.

Snapshot nightly (`planning.snapshot_nightly`, from `tick-daily` when team-local hour matches `daily` hour; per cycle with `starts_at <= day < cooldown_ends_at` or finished yesterday):
```sql
INSERT INTO cycle_snapshots(workspace_id,cycle_id,snapshot_date,security_level_id,scope_count,unstarted_count,started_count,completed_count,canceled_count,scope_estimate,started_estimate,completed_estimate,scope_added_count,scope_removed_count,capacity_total,by_status,is_final)
SELECT $1,$2,$3,coalesce(i.security_level_id,'0000..0'),count(*),
       count(*) FILTER (WHERE status_category IN ('triage','backlog','unstarted')), ...
FROM issues_as_of($3) i  -- state at end of day, from issues + issue_events replay only when backfilling
GROUP BY 4
ON CONFLICT (cycle_id,snapshot_date,security_level_id) DO UPDATE SET ... WHERE NOT cycle_snapshots.is_final;
```
Normal nightly computes from current `issues` for the day just ended (job runs shortly after local midnight, state = end of day within seconds); backfill path replays `issue_events` of `status_changed|cycle_changed|estimate_changed|created|deleted`. `daily.Once(ws, 'planning.snapshot', day)` makes it idempotent. `scope_added_count`/`removed` cumulative copied from `cycles` counters at that moment.

Ideal line: `remaining_0 = scope at starts_at (first snapshot)`; linear over working days (calendar) to 0 at `ends_at`, flat on non-working days; computed in service, not stored.

Over-capacity warning in planning: server `CapacityStatus` for fallback; the UI computes live from the local store (RULE-17 formula in `capacity.ts`, same fixture tests as Go `capacity_test.go`).

Release notes generation SQL:
```sql
SELECT i.id,i.identifier,i.title,i.issue_type_id,i.priority,i.completed_at,i.number
FROM issue_versions iv JOIN issues i ON i.workspace_id=iv.workspace_id AND i.id=iv.issue_id
WHERE iv.workspace_id=$1 AND iv.version_id=$2 AND iv.kind='fix' AND i.deleted_at IS NULL
  AND i.security_level_id IS NULL
  AND ($3::bool = false OR i.visibility='customer_shared')     -- audience customers/link
  AND ($4 = 'all' OR i.status_category='completed')
  AND NOT EXISTS (SELECT 1 FROM issue_labels il WHERE il.issue_id=i.id AND il.label_id = ANY($5))
ORDER BY i.completed_at NULLS LAST, i.number LIMIT 2001;
```
Rendering builds ProseMirror JSON (schema ADR-007: `heading`, `bulletList`, `listItem`, `paragraph`, `issueRef` inline node) and derives `notes_text`.

### 8.5 Rollups consumer
`events-rollups` handler `OnIssueEvent(e)`: map event -> scope keys (`cycle:{id}` for `from_cycle_id`, `to_cycle_id`, issue's current cycle; `version:{id}` for `issue_versions` changes and status changes of issues having versions). Coalesce 25 events/60 s, call `Recompute(scopeKey)` which runs the counters SQL above (cycle) or the version counters SQL (`issue_count`, `fixed_count`, `done_count`, `unresolved_count`, `restricted_issue_count`), updates the row with `WHERE` guard to avoid no-op writes, and emits nothing (UI gets `cycle`/`version` SSE invalidations from the outbox sync entry written by the same statement through `workspace_sync`). Scope creep counters are incremented only through `cycle.scope_*` logic in `OnIssueCycleChanged` (idempotent by `consumer_inbox`), full recount in `planning.reconcile` (hourly) from `issue_events`.

### 8.6 Jobs and schedulers (this feature)

| Job kind / scheduler | Queue | Trigger | Idempotency | Notes |
|---|---|---|---|---|
| `tick-cycles` -> `planning.cycles_tick` | `jobs-maintenance` | hourly (catalogue), plus on `setting.updated` keys `cycles.*` and on team create | per team advisory lock; event idempotency keys | RULE-10, RULE-15 |
| `planning.cycle_rollover` (event kind `cycle_rollover`) | `jobs-bulk` | Complete with > 200 unfinished | `cycle-complete:{cycle_id}:{completion_id}` | chunks of 500, progress events |
| `planning.snapshot_nightly` | `events-rollups` | `tick-daily` | `daily_job_runs(ws, 'planning.snapshot', day)` | emits `cycle.snapshot_taken` |
| `planning.reconcile` (cycle + version counters) | `events-rollups` | hourly | recompute from state | fixes drift, emits `rollup.recomputed` when rows changed |
| `planning.release_move` (event kind `release_move`) | `jobs-bulk` | move-unresolved > 100 | `release-move:{from}:{to}` | per issue `issue.field_changed`, final `release.issues_moved` |
| `planning.release_announce` | `notify-slack` / `notify-teams` / `notify-email` via `jobs-bulk` coordinator | announce | `release:{id}:{channel}:{route}:{publish_seq}` | partial results in `jobs.result` |
| `planning.completion_items_purge` | `jobs-maintenance` | daily (retention key `planning.cycle_completion_items`, 30 d) | delete where `created_at < now()-30d` | summary kept |
| `public-site` render | `events-publish` | `release.notes_*`, `share_link.*` | `(resource_type, resource_id)` | pre-render page to S3, invalidate CDN |

Scheduler infra: AWS mode = EventBridge Scheduler rule hourly -> SQS `jobs-maintenance`; container mode = `cmd/worker` ticker. Both call `Tick` through the same `jobs.Handler`. Missed ticks self-heal (RULE-10 selects `ends_at <= now`).

## 9. UI design

Feature folders: `src/features/cycles/`, `src/features/releases/`. Routes (lazy, prefetch on hover/idle): `/teams/:key/cycles` (`G C`), `/teams/:key/cycles/:cycleId` (tabs `issues`, `charts`, `planning`, `review`, `activity`), `/teams/:key/cycles/planning`, `/releases`, `/releases/:versionId`, `/releases/:versionId/notes`, public pages are outside the SPA (pre-rendered, F-public-site).

### 9.1 Components

| Component | Props | States |
|---|---|---|
| `CyclesPage` | `teamKey` | loading (skeleton first load only), empty ("Cycles are off" + enable CTA if `team.settings.cycles.edit`, else info), error, forbidden (403 page), offline (reads local store) |
| `CycleListSection` | `cycles: Cycle[]`, `group: 'upcoming'|'current'|'cooldown'|'past'` | cooldown rows render as striped gap bars |
| `CycleHeader` | `cycle` | progress ring (completed/scope), dates, scope change chip (`+3 / -1`), capacity-vs-estimate bar, buttons Complete/Undo |
| `CycleIssues` | `cycleId` | reuses `IssueListBoard` with filter `cycle = id` (local worker query) |
| `CycleCharts` (lazy chunk) | `cycleId` | tabs Burndown, Velocity, Capacity, Scope creep, CFD; loading skeleton; "no snapshots yet" before first night |
| `BurndownChart` etc. | `series`, `basis` | SVG, no chart lib above 15 KB gzipped (use `visx`-style primitives or hand SVG); tooltips keyboard reachable; table view toggle for a11y |
| `PlanningView` | `teamKey` | two panes: `BacklogPane` (virtualised, filter bar from `ui/issue-list.md`) and `NextCyclePane` (+ `CapacityStrip`); over-capacity members get warning badge; empty next cycle ("No next cycle: create") |
| `CapacityStrip` / `CapacityEditor` | `cycleId`, `rows` | inline numeric edit, availability %, time off; `own_only` editors see other rows read-only |
| `CompleteCycleDialog` | `cycleId` | steps: 1 summary and per-issue table (default action select + per-row override, "apply to all"), 2 confirm (target cycle shown, "create review note" checkbox); loading preview, partial (more than one page, up to the workspace cap `cycles.list_page_cap`, default 100 rows -> paginated), submitting, job progress bar (>200), error with retry; focus trapped; result toast with **Undo** (24 h, also in header) |
| `UndoCompletionButton` | `cycle` | visible while `now < undo_until` (live countdown rounded to minutes) |
| `ReviewNoteTab` | `cycle` | if no doc: "Create from template" (`cycle.review.edit`); else embeds the doc editor (F-docs) read/edit per `doc.edit`; "Share link" via docs share (`doc.share_link.manage`) |
| `ReleasesPage` | `scope` | segmented by state, pipeline usage chip ("7 of 15 pipelines"), create button; entitlement upsell for Free/Pro (`releases=false`: list of versions only, release features show upsell) |
| `ReleasePage` | `versionId` | header (name, state picker, dates, progress), tabs Scope (fix issues; affects issues), Unresolved (with "Move to next release" bulk), Notes, Activity |
| `ReleaseNotesEditor` | `releaseId` | rich editor (ADR-007 schema) + generator sidebar (group by, include types, exclude labels, statuses, assignee), `Generate` (merge/replace), autosave draft locally, `Save` (expected_version conflict dialog) |
| `PublishDialog` | `release` | audience radio, link options (expiry, customer restriction, hide fields), warnings (`version_not_released`, `empty_scope`), result with copyable link (token shown once) |
| `AnnounceDialog` | `release` | channel route select, customer selection, recipients count, send; history list of `announce.sent` |
| `MoveUnresolvedDialog` | `versionId` | target version select (non-released), count preview, progress when job |
| `VersionPicker` (shared issue field) | `issue`, `kind` | multi-select from store `versions` filtered by RULE-23; "Create version" inline needs `version.manage` |

### 9.2 Sync store, local indexes, mutations
- Entities: `cycles` (indexes `byTeam`, `byTeamState`), `memberCapacity` (`byCycle`, `byUser`), `versions` (`byTeam`, `byProject`, `byState`), `releases` (meta). Open cycle issues come from the already-synced issues (`byCycle` index). Counters are derived locally first (instant) and replaced by server counters on delta.
- Mutations (optimistic with rollback): assign/unassign issue to cycle (via issue mutation; rollback toast), edit capacity (optimistic, rollback on `403`), create/edit cycle (optimistic temp id), edit version, set version state. **Not optimistic**: complete cycle, undo, publish, announce, generate (server authoritative; progress UI). Idempotency-Key per queued mutation; offline: planning and capacity edits queue; complete/publish require online (button disabled with tooltip `common.offline_required`).
- Server fallbacks (RTK Query): `getCycleSnapshots`, `previewCycleCompletion`, `getCycleCapacity`, `getReleaseNotes`, `listVersionIssues` (when version scope not in local store, e.g. > local window), `getPipelineUsage`.
- Over-capacity: computed in a selector from local issues; same formula as RULE-17 (shared fixtures).

### 9.3 Shortcuts (from `08-keyboard-shortcuts.md`)
`G C` open cycles; `Shift+C` set cycle for selected/hovered issue (opens cycle picker; planning view drags map to the same mutation); `Mod+K` command menu entries: "Complete cycle", "Undo cycle completion", "Open planning", "Create release", "Publish release notes", "Move unresolved to next release" (no new letter shortcuts, D-F11-5). In planning view: `J/K` move, `Enter` assign selected backlog issue to the next cycle, `Shift+Enter` unassign, `Mod+Z` undo last assignment (mutation stack). Dialogs: `Mod+Enter` confirm, `Esc` cancel.

### 9.4 i18n keys (`cycles.*`, `releases.*`, namespace files `cycles.json`, `releases.json`)
`cycles.title`, `cycles.state.{upcoming,current,cooldown,completed}`, `cycles.header.scope_change`, `cycles.header.capacity_bar`, `cycles.list.group.{upcoming,current,cooldown,past}`, `cycles.list.velocity`, `cycles.charts.{burndown,velocity,capacity,scope_creep,cfd,table_view,no_snapshots}`, `cycles.planning.{title,backlog,next_cycle,assign,unassign,over_capacity,unestimated,no_next_cycle}`, `cycles.capacity.{title,capacity,availability,time_off,note,total,planned,own_only_hint,disabled}`, `cycles.complete.{title,summary,default_action,action.rollover,action.backlog,action.keep,target,create_review,confirm,in_progress,done,undo,undo_countdown,undo_expired,skipped}`, `cycles.review.{title,create,empty,share}`, `cycles.error.{disabled,dates,overlap,started_start_locked,has_issues,completed,already_completed,undo_expired}`, `releases.title`, `releases.pipelines.usage`, `releases.pipelines.limit_reached`, `releases.upsell`, `releases.state.{planned,in_progress,released,archived}`, `releases.scope.{fix,affects,unresolved,hidden_count}`, `releases.move_unresolved.{title,target,confirm,progress}`, `releases.notes.{title,generate,regenerate,merge,replace,group_by,include_types,exclude_labels,statuses,show_assignee,empty,saved,conflict}`, `releases.publish.{title,audience.internal,audience.customers,audience.link,expires,restrict_customer,hide_fields,warning.version_not_released,warning.empty_scope,link_once,done}`, `releases.unpublish.confirm`, `releases.announce.{title,channel.slack,channel.teams,channel.email,route,customers,all_opted_in,sent,recipients}`, `releases.error.{name_taken,scope_mismatch,invalid_transition,slug_taken,release_exists,published_blocks_delete,notes_empty,not_published,synced_readonly}`, `common.offline_required`. Pseudo-locale passes (no hard-coded strings; dates/numbers via Intl with workspace locale).

### 9.5 a11y, responsive, smoothness, Shadow DOM
- a11y: charts have text-table alternative and `aria-describedby` summary; progress ring `role="progressbar"` with value text; drag-and-drop has keyboard alternative (`Enter`/`Shift+Enter`); dialogs are focus-trapped with restore; over-capacity warnings are not color-only (icon + text); countdown announced politely each minute.
- Responsive: planning view is two panes >= 1024 px, single pane with tab switch below; charts scroll horizontally on mobile; release editor sidebar becomes a bottom sheet; complete dialog is full-screen on mobile.
- Smoothness (ADR-012): local-first lists, virtualised backlog (fixed 36 px rows), drag with pointer capture, 150 ms ease-out popovers, transforms only, `prefers-reduced-motion` disables ring animation; chart chunk lazy and prefetched on cycle page idle; INP target < 100 ms on assign; no spinner for locally available cycles.
- Shadow DOM: all styles via adopted stylesheets/CSS vars from the shell; portals for popovers/dialogs mount inside the module's shadow root container; no global `document` listeners except via shell keymap service; drag pointer events captured on the shadow host element; focus utilities use `shadowRoot.activeElement`.

## 10. Work units

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F11-01 | Cycle model, state, repo | api | | `internal/cycles/{api,model,state,repo}.go`, `state_test.go` | 04 migrations (cycles), contract F2 | state table of RULE-6 passes 12 cases incl. DST and manual early complete; list keyset p95 target met on 10k cycles fixture | M | 03, 11 |
| F11-02 | Cycle CRUD handlers + overlap/number locking | api | | `internal/cycles/service_create.go`, `internal/cycles/handlers_cycles.go` | 01 | RULE-1..5 tests; 100 concurrent creates produce unique numbers, overlaps rejected `cycle_overlap` | M | 04 |
| F11-03 | Complete preview, complete, rollover | api | | `internal/cycles/service_complete.go`, `internal/cycles/service_rollover.go`, `internal/cycles/handlers_complete.go` | 01, 02 `BatchSetCycle` | RULE-9, 11, 13; 200 issues sync < 800 ms p95; double-click race returns one 409 | L | 11 |
| F11-04 | Undo completion | api | | `internal/cycles/service_undo.go` | 03 | RULE-12/14; touched issue skipped & listed; expired -> 409 | S | 05 |
| F11-05 | Rollover job (>200) | api | | `internal/cycles/jobs_rollover.go` | 03, 06 jobs | 5k issues complete, resumable after kill, progress events, single `cycle.completed` | M | 04 |
| F11-06 | Scheduler tick (auto-create/start/cooldown/auto-complete) | api | | `internal/cycles/scheduler.go`, `internal/cycles/scheduler_autocreate.go`, `internal/cycles/scheduler_autocomplete.go` and job registration inside these files | 01, 03 | RULE-10, 15, 16; two concurrent ticks identical result; DST week test; settings change triggers tick | L | 07 |
| F11-07 | Counters/rollups consumer and reconcile | api | | `internal/cycles/consumer_rollups.go`, `internal/cycles/jobs_reconcile.go` | 01 | counters match replay of `issue_events` on fixture; scope creep rules RULE-8; redelivery idempotent | M | 06, 08 |
| F11-08 | Snapshots, charts API, ideal line, team stats | api | | `internal/cycles/service_snapshots.go`, `internal/cycles/jobs_snapshot.go`, `internal/cycles/handlers_charts.go` | 01, 07 | nightly idempotent via `daily_job_runs`; viewer series excludes hidden levels; backfill matches live; velocity avg_last_3 | M | 09 |
| F11-09 | Capacity API and status | api | | `internal/cycles/service_capacity.go`, `internal/cycles/repo_planning.go`, `internal/cycles/handlers_capacity.go` | 01 | RULE-17/18; own_only 403 atomic; copy-forward by tick | M | 08 |
| F11-10 | Review note service | api | | `internal/cycles/service_review.go`, `internal/cycles/handlers_review.go` | 01, F-docs `CreateInScope` | RULE-13; one doc per cycle under race; template prefill | S | 08, 09 |
| F11-11 | Versions service and API | api | | `internal/releases/{api,model,repo,version_service,version_state,version_issues}.go`, `internal/releases/handlers_versions.go` | 04 migrations | RULE-22..24; scope mismatch; keyset scope listing; state machine table test | M | 01 |
| F11-12 | Version counters consumer | api | | `internal/releases/consumer_rollups.go` | 11, 07 pattern | counters = recompute; restricted_issue_count maintained; live count fallback | S | 13 |
| F11-13 | Move unresolved (sync + job) | api | | `internal/releases/jobs_move.go`, `internal/releases/handlers_move.go` | 11, 02 `SetVersions` | RULE-26; idempotent rerun; forbidden skipped counted; `release.issues_moved` once | M | 12 |
| F11-14 | Release artefact + pipeline limit | api | | `internal/releases/release_service.go`, `internal/releases/release_pipeline.go`, `internal/releases/handlers_releases.go` | 11, 06 entitlements | RULE-28, 31 (Plus 15th ok, 16th 402; slot freed on delete; downgrade keeps) | M | 15 |
| F11-15 | Notes generator + merge + render | api | | `internal/releases/notes_generate.go`, `internal/releases/notes_merge.go`, `internal/releases/notes_render.go`, `internal/releases/handlers_notes.go` | 11 | RULE-32/33; restricted/internal never leak (property test); deterministic output golden files | L | 14 |
| F11-16 | Publish, unpublish, share link, announce job | api | | `internal/releases/publish.go`, `internal/releases/announce.go`, `internal/releases/jobs_announce.go`, `internal/releases/handlers_publish.go` | 14, 15, share service, channels | RULE-34..36; link token once; unpublish revokes; announce idempotent; partial failure recorded | L | 17 |
| F11-17 | Public page pre-render hook | infra | | `internal/publish/release_notes_render.go` (consumer in `events-publish`) | 16 | published page in S3 + CDN invalidation < 120 s; unpublished -> 404 | S | 16 |
| F11-18 | Retention/purge jobs | api | | `internal/cycles/jobs_purge.go`, `internal/releases/jobs_purge.go` | 03 | completion items purged at 30 d, summary kept | S | any |
| F11-19 | Contract tests and mock server fixtures | api | | `contract/planning-cycles-releases.yaml`, `internal/cycles/contract_test.go`, `internal/releases/contract_test.go`, `testdata/f11/*.json` | all API units drafted | every path/status/schema validated against OpenAPI; mock returns examples for UI | M | UI units |
| F11-20 | Seed/fixtures | docs | | `testdata/f11/seed/f11_cycles_releases.sql`, `testdata/f11/seed/f11_issues_fixture.go` | 01, 11 | 3 teams, 40 cycles, 20k issues, 30 versions, 6 releases; generator golden inputs | S | any |
| F11-21 | UI: store entities, API client, capacity selector | ui | | `src/features/cycles/{store,api,capacity}.ts`, `src/features/releases/{store,api}.ts` | F11-19 mocks | selectors correct vs shared fixtures; optimistic rollback tests | M | 22 |
| F11-22 | UI: cycles list, header, issues tab | ui | | `src/features/cycles/{CyclesPage,CycleListSection,CycleHeader,CycleIssues}.tsx` | 21 | states loading/empty/error/forbidden/offline; keyboard `G C`; CLS 0 | M | 23 |
| F11-23 | UI: planning view and capacity | ui | | `src/features/cycles/{PlanningView,BacklogPane,NextCyclePane,CapacityStrip,CapacityEditor}.tsx` | 21 | drag + keyboard assign, Mod+Z; over-capacity badge; 5k backlog scrolls 60 fps | L | 22, 24 |
| F11-24 | UI: complete flow and undo | ui | | `src/features/cycles/{CompleteCycleDialog,UndoCompletionButton}.tsx` | 21 | per-row overrides, apply-all, > 200 job progress, undo countdown, a11y focus trap | M | 23 |
| F11-25 | UI: charts (lazy) and review tab | ui | | `src/features/cycles/charts/*.tsx`, `src/features/cycles/ReviewNoteTab.tsx` | 21 | chart chunk <= 25 KB gzip; table alternative; review create/embed | M | 23 |
| F11-26 | UI: releases list, release page, version picker | ui | | `src/features/releases/{ReleasesPage,ReleasePage,VersionPicker,MoveUnresolvedDialog}.tsx` | 21 | scope/unresolved tabs, move dialog, picker scope rule, upsell states | M | 27 |
| F11-27 | UI: notes editor, publish, announce | ui | | `src/features/releases/{ReleaseNotesEditor,GeneratorPanel,PublishDialog,AnnounceDialog}.tsx` | 21 | generate merge/replace, conflict dialog, token-once UI, announce history | L | 26 |
| F11-28 | i18n files and pseudo-locale checks | ui | | `src/locales/en/{cycles,releases}.json`, tests | 22-27 | no missing keys; pseudo-locale snapshot; no hard-coded strings lint | S | any |
| F11-29 | E2E and a11y suites | ui | | `e2e/f11-cycles.spec.ts`, `e2e/f11-releases.spec.ts` | 22-27, API | section 11 e2e scenarios green; axe 0 serious | M | after all |
| F11-30 | Admin docs and settings link-up | docs | | `docs-site/cycles.md`, `docs-site/releases.md`, `ui/planning.md` addendum request | all | docs list settings, limits, undo window | S | any |
| F11-31 | Sync providers for cycle and release | api | | `internal/cycles/syncprov/cycle.go`, `internal/releases/syncprov/release.go` | F11-01, F11-11, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Cycle and Release with `authz.SQL` / S1 projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F17-U14 |
| F11-32 | Release pipelines: table `release_pipelines`, `versions.pipeline_id`, continuous and scheduled kinds with stages (after first release, batch 27, proposal) | api | after | `internal/releases/pipelines/{service,repo,stages,handler_*}.go`, `db/migrations/planning/<ts>_release_pipelines.sql` | F11-14, 04 7.4 | entitlement `release_pipelines` off by default; continuous pipeline creates a release per deploy event of F20; scheduled pipeline stores stages, target dates and freeze flags; not the plan-limit `releases.max_pipelines` | M | F11-33 |
| F11-34 | API: cycle list `order` and `fields=picker` (next cycle lookup and the menu cycle picker) | api | | `internal/cycles/http/list_cycles.go`, `internal/cycles/repo/list_picker.go` | F11-02 | `order=starts_at_asc&state=upcoming&first=1` returns the next cycle of the team; `fields=picker` slim projection; keyset stable in both orders; viewer's predicate; contract test | S | F11-31 |
| F11-33 | UI: Settings > Features > Releases (pipeline list, create, stages editor) (after first release, batch 27, proposal) | ui | after | `src/features/releases/pipelines/{PipelinesPage,PipelineDialog,StagesEditor}.tsx` | F11-32, F26-U21 | hidden without the entitlement; keyboard and axe clean | M | F11-32 |

## 11. Test plan

**Unit**: state computation (DST spring/fall in `America/Sao_Paulo`, `Europe/London`, `Asia/Kolkata`); capacity formula (time off, availability, unit issues); ideal line with non-working days; generator golden files (grouping, merge keeping hand-written blocks); version state machine table; slug generation; pipeline counting; keyset cursors.
**Contract**: every operation in `contract/planning-cycles-releases.yaml` against the Go handlers (status codes, schemas, `problem+json` codes `conflict`, `entitlement_required`, `validation_failed`, `forbidden`); `Idempotency-Key` replay returns the stored response; `expected_version` mismatch 409 with current object; pagination `first` > workspace cap on `listCycles` (`cycles.list_page_cap`), `listVersions` and `listVersionIssues` (`releases.list_page_cap`), default 100 -> `validation_failed` (`out_of_range`); complete-preview `first` > `cycles.list_page_cap` -> `validation_failed` (`out_of_range`, once its handler lands).
**Integration (Floci/docker)**: tick creates/starts/completes with a fake clock across a week; 2 concurrent ticks; complete 5k issues via job and kill worker mid-way (resumes, one `cycle.completed`); undo with touched issue; release publish -> `events-publish` renders -> unpublish removes; announce with Slack stub partially failing; move 1k unresolved issues; entitlement downgrade Plus -> Pro keeps releases readable, blocks create.
**Security**: tenant isolation (ids of workspace B return 404 on every route; RLS GUC missing -> error); IDOR on `cycle_id`, `version_id`, `release_id`, `channel_route_id` of another workspace/team; private team cycles invisible to non-members; customer principal 403 on cycles; restricted issues never in generator output, share-link page, counts for link principal (S1 property test with random levels); link token not retrievable after creation; hide_fields respected; injection: issue titles with HTML/`<script>`/markdown in notes render escaped; `q` filter parameterised; rich text with unknown nodes rejected; `own_only` capacity cannot edit others; `cycle.complete` required for undo.
**Performance** (budget `15-performance-budget.md`, 1M issues, 5k per cycle): list cycles p95 < 150 ms; `GET cycles/{id}/snapshots` p95 < 150 ms (60 s cache of today); complete-preview page of up to the workspace cap (default 100) rows p95 < 200 ms; sync complete 200 issues p95 < 800 ms; version scope page p95 < 150 ms; generator 2000 issues < 1.5 s; tick for 5k teams < 60 s total across workers; nightly snapshots for 10k active cycles < 10 min; UI: planning drag response < 100 ms, backlog 5k rows 60 fps, chart chunk lazy load < 200 ms warm.
**Accessibility**: axe on all pages; keyboard-only planning, complete dialog, publish dialog; chart table alternative; screen reader order; reduced motion.
**i18n**: pseudo-locale (accented, +40% length) layout holds in header and dialogs; RTL (Arabic) mirrored planning panes; date/number formats by locale; no concatenated strings.
**Migration**: requested columns (R-F11-3..8) expand migration applies on a populated DB without lock > 1 s (`CREATE INDEX CONCURRENTLY`); gist exclusion present; backfill `restricted_issue_count`; down/forward compatibility with previous API version.
**E2E scenarios**: (1) enable cycles, auto-created 2 ahead, edit capacity, drag 10 issues, over-capacity badge; (2) complete with mixed actions, review note created, undo within 24 h, undo after 25 h blocked; (3) auto-complete at end with auto_rollover on/off; (4) create version, set fix versions, release with move-unresolved, generate notes, publish link, open public page anonymous, unpublish -> 404; (5) 16th pipeline on Plus -> upsell; (6) restricted issue absent for another user and on public page; (7) offline planning edits sync after reconnect.

## 12. Observability

- Logs (JSON): `module=cycles|releases`, `workspace_id`, `team_id`, `cycle_id`, `version_id`, `release_id`, `job_id`, `request_id`, `op`, `unfinished`, `rolled_over`, `duration_ms`, `result`; never log notes bodies, tokens, or issue titles.
- Metrics: `cycles_tick_duration_seconds`, `cycles_tick_teams_total`, `cycles_auto_created_total`, `cycles_completed_total{mode}`, `cycle_rollover_issues_total{action}`, `cycle_rollover_job_seconds`, `cycle_completion_undone_total`, `cycle_snapshot_rows_total`, `cycle_snapshot_lag_seconds`, `cycle_counter_drift_total` (reconcile found difference), `release_state_changes_total`, `release_move_issues_total`, `release_notes_generated_total`, `release_notes_published_total{audience}`, `release_announce_total{channel,result}`, `release_pipeline_limit_hits_total`, `capacity_over_total`.
- Traces: spans `cycles.complete`, `cycles.rollover.chunk`, `cycles.tick.team`, `releases.generate`, `releases.publish`, `releases.announce.recipient`; attributes `issue_count`.
- Alarms: tick not run in 2 h (page); `cycle_snapshot_lag_seconds > 6 h`; rollover job `failed/dead`; `cycle_counter_drift_total` > 100/h (warn); announce failure ratio > 20% over 1 h; `events-rollups` queue age > 5 min.
- Dashboard "Planning health": tick duration/lag, jobs by kind, drift, queue ages, pipeline usage per plan tier.

## 13. Rollout

- Entitlement keys: `core` (cycles, Free), `versions` (Pro: versions, pickers), `releases` + limit `releases.max_pipelines` (Plus 15, Enterprise unlimited), `share_links` (link audience). Server-side only; UI hides but API enforces.
- Feature flags: `f11.cycles_planning_view`, `f11.cycle_charts_cfd`, `f11.release_notes_generator`, `f11.release_announce`; default on after staging soak; kill switches: setting `cycles.enabled=false` per team stops tick; instance flag `planning.tick.enabled` (config) stops all auto-create/complete; `f11.release_announce=false` disables announce routes (503 `feature_disabled`).
- Migration order: (1) 04 cycles/versions/releases/documents migrations; (2) request columns/indexes R-F11-3..8 (expand); (3) job kinds registry (R-F11-10); (4) deploy API + worker + consumers; (5) enable tick per workspace (flag) after backfill of counters (`planning.reconcile` once); (6) UI.
- Backfills: counters (`planning.reconcile` full), `restricted_issue_count`, snapshots for imported in-flight cycles (replay).
- Docs to update: `ui/planning.md` (state `cooldown`, undo, pipeline definition, `Shift+C`), `catalogs/events.md` (`capacity.updated` unit enum `issues`, `job.started.kind` add `release_announce`), `data-model/04` (R-F11-3..8), `data-model/06` job kinds (R-F11-10), `16-editions-and-plans.md` (Releases row: Plus, definition of pipeline), user docs for cycles/releases.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used) | Impact if wrong |
|---|---|---|---|---|
| D-F11-1 | What is a release "pipeline" for the plan limit? | (a) distinct scope (team/project/workspace) with >= 1 release; (b) each version; (c) separate `release_pipelines` table users create | (a) | (b) would make the limit trivially hit; (c) needs a new table and UI; switching later changes counting query only |
| D-F11-2 | Does creating the `releases` artefact emit `release.created`? | (a) no, `release.updated` with changed `notes_artefact`; (b) emit `release.created` for the artefact and rename version events | (a) | webhook consumers may expect creation signal; additive to switch |
| D-F11-3 | Capacity "planned" for multi-assignee issues | (a) primary assignee only; (b) split equally; (c) full to each | (a) | over/under-capacity warnings differ; formula isolated in one function |
| D-F11-4 | Version delete with links | (a) hard-remove links, warn in UI; (b) block delete while linked; (c) soft-delete links | (a) | accidental loss of fix-version history; mitigated by archive as primary flow and 30-day trash of the version only |
| D-F11-5 | Letter shortcuts for release actions | (a) command menu only; (b) `G R` releases | (a) | `G R` absent in `08-keyboard-shortcuts.md`; adding later is trivial |
| D-F11-6 | Rollover action "backlog" | (a) clears `cycle_id`, status unchanged; (b) also moves started issues back to a backlog status | (a) | (b) would conflict with workflow transition rules/gates |
| D-F11-7 | Auto-complete when `auto_rollover=false` | (a) still completes, issues `keep`; (b) leave cycle open for manual complete | (a) | (b) leaves stuck cycles and breaks velocity data |
| D-F11-8 | Cycle review doc creation at complete | (a) default on (checkbox), created in same tx; (b) manual only | (a) | extra doc rows for teams that do not use it; checkbox mitigates |
| D-F11-9 | Team timezone source | (a) `regional.timezone` team setting falling back to workspace; (b) new `teams.timezone` column | (a) | DB column request otherwise; both resolve through the same helper |

## 15. Definition of done

- [ ] All work units F11-01..30 merged; no unit left partially.
- [ ] OpenAPI `contract/planning-cycles-releases.yaml` valid, conformance tests green, mock fixtures served to UI.
- [ ] RULE-1..40 each covered by at least one automated test (traceable by test name `TestRULE_n`).
- [ ] Requests R-F11-1..13 acknowledged by owners (02, 03, 04, 06) or resolved; requested columns migrated.
- [ ] Tenant isolation, IDOR, customer/guest, security-level property tests green.
- [ ] Performance numbers of section 11 met on the 1M-issue dataset; bundle budget (cycles route chunk, chart lazy chunk <= 25 KB gzip) enforced in CI.
- [ ] Accessibility (axe, keyboard-only flows) and pseudo-locale checks green.
- [ ] Observability: metrics, alarms and the "Planning health" dashboard deployed; runbook for tick failure and rollover job dead-letter.
- [ ] Entitlements verified for Free, Pro, Plus (15th/16th pipeline), Enterprise; downgrade behaviour tested.
- [ ] Feature flags and kill switches documented and exercised in staging.
- [ ] Docs updated (section 13) and DECISIONS-NEEDED reviewed by the product owner.

### Batch 27 note: release pipelines (Nov 24 2026, proposal awaiting owner)
Observed Linear has release pipelines of two kinds: **continuous** and **scheduled** (stages, target dates, freezes). Draqen's F11 "pipeline" so far is only a plan-limit term (a distinct release scope, `releases.max_pipelines`). The product concept is table `release_pipelines` (`data-model/04` 7.4, tier later), units F11-32 and F11-33 (`after`), entitlement `release_pipelines`, off by default. To avoid the name clash UI copy for the limit says "release scopes".

## Addenda (Dec 7 2026)
- `F34-resource-planning-l5.md`: leave records feed `member_capacity.time_off_days` (owner B50-5, Q-TT-9); RULE-17 is unchanged.
