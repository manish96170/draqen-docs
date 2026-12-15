# F04 Issues core: issue write model and the create flow

**F30 note (Nov 20, batch 13):** issues closed more than `archive.after_days` (default 365) can be tiered to cold storage (stub row kept, `issues.storage_tier`); writes to a stub return `409 issue_archived`; the user-level archive here (`archived_at`) is unchanged. See `F30-archive-tiering.md`.

Status: draft for review (conventions v2). Module `internal/issues` (backend) and `src/features/issue-create/` (UI). Owner of tables: `data-model/02-issues-core.md` (called "02" below). Sibling docs: S1 (`features/S1-issue-security-levels.md`), F06 (workflow and gates), the fields/config unit (03), the views/search unit, the comments unit, the service desk unit (05), the importer unit (06). Where a sibling feature ID is not fixed yet I name the module.

## 1. Summary and scope

**What this feature is.** The write model of an issue and everything needed to create one: issue CRUD, keys and counters, types and hierarchy rules, assignees, labels, components, relations, subscribers, sub-issues, drafts, templates, duplicate and merge, archive/delete/restore/undo, batch updates, team moves, estimates, due dates, origin tracking, the hand-off of the security level field, the `issue_events` writes, the in-transaction gate call, the list/filter field registry, similar issues, create-by-URL and the `IssueComposer` UI.

**In scope**
- `issues` row lifecycle: create, read, patch, archive, unarchive, delete (trash), restore, purge, move between teams, change type, set parent.
- `team_counters` allocation, key resolution (`DQ-123`, old keys, retired team keys).
- `issue_types` and `issue_type_rules` (read for everyone, write for admins, direct write without draft; D-F04-3).
- `issue_assignees` (multi, one primary), `labels`/`issue_labels`, `components`/`issue_components`, `issue_relations`, `issue_subscribers`.
- `issue_drafts`, `issue_templates` (including bug templates), `issue_undo_entries`, `issue_merges`, `issue_events` (writer), `external_refs` old-key aliases and origin rows (writer).
- Gate evaluation call into F06 inside the create/update transaction; the `422 gate_failed` contract.
- Batch update (`POST /v1/issues/batch-update`, max 250).
- `GET /v1/issues` entity contract and the **filter field registry** other units compile against.
- `GET /v1/issues/similar`, `GET /v1/teams/{id}/create-context`, create-by-URL (`/new?...`).
- UI: `IssueComposer` in four hosts (modal, inline quick add, sub-issue add, customer ticket page).

**Out of scope (owned elsewhere)**
- Comments, reactions, attachments storage, files, mentions parsing, worklogs, checklist CRUD (comments/files unit). F04 only links already-uploaded `file_id`s and writes template checklist items through the checklist service interface.
- Filter AST compiler, saved views, FTS ranking beyond the similar-issues query (views unit). F04 provides the field registry and the `IssueQuery` handler shell.
- Workflow, statuses, transitions, gate definitions and gate types (F06 and 03). Field configuration resolution and validation of required/visible/editable fields (03 `fields` module). Settings registry (03).
- SLA timers (05 `sla.Recompute`), customer/org tables, email intake (05). Triage UI actions (accept, decline, snooze) are the triage unit; F04 only creates issues in a triage status.
- Security level tables, membership, defaults and admin UI (S1). F04 hosts the field hand-off only (section 4.9).
- Issue detail UI (issue-detail unit), list/board UI (issue-list unit), importer engine (06; consumes the private interface in section 2.2).

**Launch scope (D-13, R2-X5).** F04 ships in two slices inside the same release train; each unit of section 10 carries a `Slice` tag (`core` or `ff`) and the work-unit tool refuses a `core` unit that depends on an `ff` unit.
- **Core slice (launch-critical):** F04-U01..U14, U17..U22, U25, U30..U33, U36, U19 (core operations). That is: create, get, patch, archive, delete, restore, purge, keys and counters, types and hierarchy, assignees, labels, components, subscribers, relations, duplicate-of, events and sync writer, gates call, the list/filter registry, chunked batch update, `BulkWriter` and the security hand-off (U18), the visibility backstop (U36), the sibling-module port, bulk writer completion and sync providers (U31..U33), and the `IssueComposer` modal host, inline quick add, title and description fields (U20..U23, U25, U26).
- **Fast-follow slice:** drafts and templates (U15, U24), similar issues and hints (U16, U39 contract pass), undo (U37), merge and merge undo (U38), duplicate hints and attachment drop (U40), sub-issue add host (U41), customer ticket page (U27), create-by-URL (U28), i18n and a11y polish beyond the core checklist (U29), delete dialog and its test (U34, U35).
- Nothing in the fast-follow slice is a dependency of another feature's launch path. Vector duplicate detection is Phase 4 (the `SimilarProvider` interface already allows it). The definition of done is split in section 15 (core DoD and fast-follow DoD; the union is the old DoD).

**Not in v1 (R2-O10, D-19; one table, each row is a non-goal unless marked deferred):**

| Item | Status |
|---|---|
| Per-issue custom workflows outside F06 | non-goal |
| Caller-chosen primary keys on the public API (D-07) | non-goal |
| Approval workflows on create, recurring issues, time-boxed auto-assignment rules | non-goal |
| Placeholders for an issue the viewer cannot see (D-08) | non-goal |
| Batch create, trash list endpoint | non-goal |
| Clone issue ("Make a copy") | **was a non-goal; proposal awaiting owner (batch 33, W1B7-M1): fast-follow slice `ff`, section 4.13, unit F04-U45** |
| Manual-order write for `order_by=manual` (`SetSortKeys` stays internal) | deferred, after v1 |
| Rollups (`rollup_*`), demand aggregates (`demand.*`), sortable or filterable aggregates | deferred to the fast-follow slice, after the S8 per-viewer cost measurement (R2-S3) |

Linear and Jira comparisons behind these choices are UNVERIFIED.

**Labels used in this document (AN-12).**

| Label | Meaning |
|---|---|
| `D-nn` | decision of `review/api-docs/DECISIONS-NEEDED.md`, answered in `features/DECISIONS-ANSWERED.md` batch 15 |
| `R2-xx` | decision of `review/api-docs-round2/DECISIONS-NEEDED.md`, answered in batch 18 |
| `D-F04-n` | decision of this feature (section 14) |
| `X1..X10` | open conflicts of `12-api-conventions.md` (decision log) |
| `R-F04-n` | request to another domain |
| `RULE-n` | business rule of section 7 |
| `F04-Unn`, `Unn` | a **work unit** of section 10, never a sibling module |
| unit, sibling module | "unit" is a work unit; "sibling module" is the other feature's module |

The file path of every external document is named where it first appears. Decisions are not restated here; they live in `features/DECISIONS-ANSWERED.md`.

**Links.** UI page `ui/issue-create.md`; ADR-007 (rich text), ADR-008 (authorization), ADR-010 (API), ADR-012 (sync store, smoothness); data model 02 sections 3.1-3.28, 4, 5, 6; `12-api-conventions.md` sections 2, 6, 14; catalogues `catalogs/events.md` 3.1, `catalogs/permissions.md` issue group and `catalogs/addenda/02-*`.

## 2. Dependencies

### 2.1 Interfaces consumed (assumed signatures; the owner may rename, F04 adapts in one file `internal/issues/ports.go`)

```go
// F3 core kit
authz.Can(ctx context.Context, actor Actor, atom string, scope Scope) (Decision, error) // Scope{WorkspaceID, TeamID, ProjectID, IssueTypeID, CustomerID, LabelIDs}
authz.SQL(plan Plan, alias string) (frag string, args []any)       // L1, L1b, L2, L3 fragments for an issue alias
authz.SQLChild(plan Plan, alias, fk string) (frag string, args []any)
db.WithTx(ctx, opts TxOptions, fn func(tx pgx.Tx) error) error     // sets app.workspace_id/user_id/member_type/actor_type GUCs (R22)
sync.Allocate(ctx, tx pgx.Tx, workspaceID uuid.UUID, n int) (firstSyncID int64, err error) // 06 workspace_sync
outbox.Append(ctx, tx pgx.Tx, ev Envelope) error                   // one row per event, same tx
entitlements.Has(ctx, workspaceID uuid.UUID, key string) bool
entitlements.Limit(ctx, workspaceID uuid.UUID, key string) (int64, bool)
settings.Get[T](ctx, workspaceID uuid.UUID, scope SettingScope, key string) (T, error)
richtext.Normalize(in []byte, o richtext.Options{Profile: ProfileIssueField, Visibility}) (richtext.Derived{Canonical, Text, Preview, MentionUserIDs, IssueLinkIDs, FileIDs, AnchorMarkIDs}, error) // F05 section 2 'Provided' (F05 wins), ADR-007
idempotency middleware (06): Idempotency-Key honoured 24 h on POST/PATCH
```

```go
// F06 workflow and gates (owner: F06, package workflow + gates; signatures copied from F06 section 2.2, F06 wins). THE gate contract for create, update, batch, move, duplicate.
package workflow
type Engine interface {
    ResolveWorkflow(ctx context.Context, q DBTX, teamID, issueTypeID uuid.UUID) (WorkflowRef, error)       // ErrTypeNotEnabled when disabled
    InitialStatus(ctx context.Context, q DBTX, wf WorkflowRef) (Status, error)
    // Pure read, called inside the write transaction after all writes of the request. Covers mode, edge, transition ACL, gates, field requirements.
    CheckChange(ctx context.Context, q DBTX, in ChangeInput) (*ChangeDecision, error)
    AllowedMoves(ctx context.Context, q DBTX, in MovesInput) ([]Move, error)
    ProposeStatusMapping(ctx context.Context, q DBTX, fromWF, toWF uuid.UUID) ([]StatusPair, error)       // type change / move: system_key, then category, then name
    HiddenStatusIDs(ctx context.Context, q DBTX, actor Actor, teamID uuid.UUID) (map[uuid.UUID]struct{}, error)
}
type ChangeInput struct {
    Create bool; TeamID, IssueTypeID, IssueID uuid.UUID; FromStatusID *uuid.UUID; ToStatusID uuid.UUID
    Before, After IssueState   // After = state with the whole request applied ("missing fields supplied in the same PATCH" pass)
    NewComment *CommentInput; Actor Actor
    Via string                 // ui,drag,api,bulk,rule,git,macro,import (F04 maps source -> via)
    Override *Override         // {Reason}; requires gate.override
    BypassGates bool           // BulkWriter only, default false, needs import.bypass_gates AND an active import bypass grant (F21 s17)
}
type ChangeDecision struct { Allowed bool; DenyReason string; Failures []gates.GateFailure; Overridden []uuid.UUID; TransitionID *uuid.UUID }
// DenyReason: "", status_not_in_workflow, transition_not_allowed, transition_acl.
```
`Allowed=false` with `Failures` -> rollback, `422 gate_failed` (section 4.5, F06 section 4.3 shape). `DenyReason` transition_acl -> `403 forbidden` (`extensions.reason`), the other two -> `422 validation_failed` (`fields[].code`). F06 emits `gate.failed` detached after rollback; `gate.bypassed` is the importer's. Unknown gate types fail closed (03 5.2).

```go
// F06 field configuration (package fieldcfg, F06 section 2.2). Per-actor visibility and edit rights come from authz.FieldMatrix (F02/01 request, via fieldcfg.ForActor).
package fieldcfg
type Resolver interface {
    Effective(ctx context.Context, q DBTX, teamID uuid.UUID, issueTypeID *uuid.UUID) (*Effective, error)           // cached by fields_epoch
    ForActor(ctx context.Context, e *Effective, a ActorView, issue *IssueView) ([]ResolvedField, error)
    Missing(ctx context.Context, q DBTX, in RequirementInput) ([]gates.Missing, error)                           // required always|on_create|on_transition
    Defaults(ctx context.Context, q DBTX, in DefaultsInput) (map[string]json.RawMessage, error)                  // static, current_user, team_default, role_default
}
```
F04 keeps type/option/custom-value structural validation (`validate.Structure`) itself and delegates only requirement checks (`Missing`) to F06; `ValidateCreate`/`ValidatePatch` in F04 are local wrappers in `internal/issues/validate`.

```go
// 05 service desk hooks (no-op implementation when entitlement service_desk is off)
sla.Engine.Recompute(ctx context.Context, tx pgx.Tx, in sla.RecomputeInput) error   // F15 section 2.2 (F15 wins): RecomputeInput{IssueID, Cause, At, Comment *CommentFacts}; called in create/update/move/merge tx; writes sla_next_due_at/sla_state; no-op when entitlement service_desk is off
// Cause: sla.CauseCreated|CauseStatus|CausePriority|CauseType|CauseTeam|CauseCustomer|CauseLabels|CauseComment|CauseDeleted|CauseRestored|CauseTriage. There is no sla.Stop: delete/purge/merge-source use CauseDeleted, restore uses CauseRestored.
type MergeHook interface {   // implemented by F16 (section 2.2 of F16, F16 wins); F04 calls it inside its merge/undo tx
    OnMerge(ctx context.Context, tx pgx.Tx, source, target uuid.UUID) (CrossDomain, error)                  // email_messages, issue_email_participants, customer_request_issues, csat_surveys
    OnUndo(ctx context.Context, tx pgx.Tx, source, target uuid.UUID, cd CrossDomain) error                  // cd = value returned by OnMerge, stored in issue_merges
}
customers.VisibilityFilter(ctx, tx, customerID uuid.UUID) (frag string, args []any, err error)
```

```go
// S1 security module (feature S1). F04 owns the issue write, S1 owns the level logic.
type SecurityService interface {
    // DefaultFor resolves 3.28.5 order: parent level, explicit level (needs security.level.assign), default rule (team scope in the first release; project>type>team after first release),
    // always applying (R3B-S3); the creator needs no membership. The warning return stays nil.
    DefaultFor(ctx context.Context, tx pgx.Tx, in LevelDefaultInput) (levelID *uuid.UUID, warn *Warning, err error)
    // Assign sets the level in the SAME tx (sets app.security_assign='on' for this statement), handles S-2 cascade (inline <=200 else job),
    // S-4 subscriber removal, S-7 rollups, writes issue.security_level_changed and audit_log.
    Assign(ctx context.Context, tx pgx.Tx, in AssignInput) (AssignResult, error) // {IssueID, LevelID *uuid.UUID, Cascade, Reason, Via}
    RowVisible(ctx context.Context, tx pgx.Tx, actor Actor, issueID uuid.UUID) (bool, error)
}
```

```go
// 01 identity: teams.lock_key(team_id) (SQL function), team_key_aliases lookup, workspace_members existence (composite FKs).
// 06 platform: external_refs is 02's table; jobs enqueue: jobs.Enqueue(ctx, tx, kind string, payload any) error
```

### 2.2 Interfaces provided

```go
package issues // internal/issues/service.go (the only entry other modules may call; repos are private)

type Service interface {
    Create(ctx context.Context, actor Actor, in CreateInput, opt WriteOptions) (*Issue, CreateResult, error)
    Get(ctx context.Context, actor Actor, ref string, inc Include) (*Issue, error)               // ref = UUID | DQ-123 | old key
    Patch(ctx context.Context, actor Actor, ref string, in PatchInput, opt WriteOptions) (*Issue, error)
    Archive(ctx, actor, ref string, opt WriteOptions) (*Issue, error)
    Unarchive(ctx, actor, ref string, opt WriteOptions) (*Issue, error)
    Delete(ctx, actor, ref string, d DeleteOptions) (*Issue, error)                              // trash; Purge flag needs issue.purge
    Restore(ctx, actor, ref string, opt WriteOptions) (*Issue, error)                            // archived or trashed
    Move(ctx, actor, ref string, m MoveInput, opt WriteOptions) (*Issue, MoveResult, error)
    MarkDuplicate(ctx, actor, ref string, originalRef string, opt WriteOptions) (*Issue, error)
    Merge(ctx, actor, sourceRef, targetRef string, opt WriteOptions) (*IssueMerge, error)
    UndoMerge(ctx, actor, sourceRef string) error
    Batch(ctx context.Context, actor Actor, in BatchInput) (BatchResult, error)
    Undo(ctx context.Context, actor Actor, changeGroupID uuid.UUID) (UndoResult, error)
    Similar(ctx context.Context, actor Actor, q SimilarQuery) ([]SimilarHit, error)
    CreateContext(ctx context.Context, actor Actor, team uuid.UUID, issueType *uuid.UUID, parent *uuid.UUID) (*CreateContext, error)
}
type WriteOptions struct { ExpectedVersion *int; Undoable bool; Source string; GateOverride *GateOverride; ClientID *uuid.UUID }

// Private bulk path for importers and sync (06). Needs import.bypass_gates plus an active import bypass grant for BypassGates; audited as gate.bypassed (job level) and gate.bypass_recorded (per gate, team, chunk).
type BulkWriter interface {
    ReserveNumbers(ctx context.Context, tx pgx.Tx, team uuid.UUID, n int) (first int64, err error)
    CreateBatch(ctx context.Context, tx pgx.Tx, actor Actor, items []ImportIssue, opt BulkOptions) ([]CreatedRef, error)
    // BulkOptions{ImportJobID, Origin: imported|synced, OriginSource, BypassGates bool, AttachMigratedLabel bool, ChunkSyncID}
}
// Events as the integration seam: issue_events + outbox; other modules never read issues repos directly.

// Filter field registry (views unit compiles against it)
package filterfields
func Registry(ctx context.Context, ws uuid.UUID, actor Actor) []FieldSpec  // section 4.10
// Type hierarchy
func (s *TypeService) AllowedChildTypes(ctx, tx, parentType uuid.UUID) ([]uuid.UUID, error)
func (s *TypeService) CanNest(parent, child IssueType, parentDepth int, maxDepth int) error
// Key resolution (shared by every module that takes an issue reference)
keys.Resolve(ctx context.Context, tx pgx.Tx, ref string) (IssueRef, error) // IssueRef{ID, TeamID, Identifier, CanonicalIdentifier, MovedTo *string}
```

Sibling-module port `issues.port` and `Tx` variants of `Create/Patch/Move/Get` (caller-transaction mirrors): defined by work unit F04-U31 (the exact signatures are in its acceptance text); F06, F08, F09, F10, F11, F12, F14, F16, F17, F25 and F02/F03 consume them.

Store entities (sync store, ADR-012) provided by this unit: `issue`, `issue_assignee`, `issue_label`, `issue_component`, `issue_relation`, `issue_subscriber`, `issue_type`, `issue_template`, `label`, `component`. Change packets contain only visible fields (server-side filtering).

## 3. Data

Tables used (owner file and section): `issues` (02 3.6), `team_counters` (02 3.1), `issue_types` (3.2), `issue_type_rules` (3.3), `team_issue_types` (03 3.6, read), `resolutions` (3.5), `issue_assignees` (3.7), `labels` (3.8), `issue_labels` (3.9), `components` (3.10), `issue_components` (3.11), `issue_relations` (3.12), `issue_subscribers` (3.13), `issue_shares` (01, read in predicates), `issue_drafts` (3.22), `issue_templates` (3.23), `issue_events` (3.24), `issue_text_versions` (3.25), `issue_undo_entries` (3.26), `issue_merges` (3.26a), `external_refs` (3.27), `checklist_items` (3.20, template checklist write), `attachments`/`files` (3.18-3.19, link on create), `security_levels` family (3.28, via S1), `team_key_aliases` (01 3.12.2), `workspace_sync`, `outbox`, `change_log`, `idempotency_keys` (06), `statuses`, `workflows`, `workflow_gates`, `effective_field_configs` (03).

### 3.1 New columns and indexes: one (`issues.content_version`)
F04 adds one column to 02 (R2-O1): `issues.content_version integer not null default 0`, owned and bumped by `issuecontent.Put` (trigger-owned, like `version`); `data-model/02-issues-core.md` 3.6 carries it. No new index. Further optional additions are filed as requests (not blocking):

| To | Request | Reason | Default if rejected |
|---|---|---|---|
| 02 (self) | `issue_drafts (workspace_id, user_id, updated_at DESC)` exists as `(user_id, updated_at DESC)`; accept | resume list | none |
| 03 settings | key `issues.create.max_sub_issue_rows` (int 1..50, default 20, scope W,T) | issue-create open question 1 | constant 20 in code |
| 03 `user_prefs` | `auto_assign_on_create` (already column in 03 3.x line ~901) and `remember_last_type_per_team` (bool, true) | composer defaults | read `auto_assign_on_create` only; last-used type kept client-side |
| 06 entitlements | numeric limit key `issues_max` (Free 250, others unlimited) and boolean `issue_types_custom` | Linear-aligned Free cap (16-editions) | no cap |
| 06 rate limit table | endpoint cost entries from section 4 `x-rate-limit-cost` | cost model | cost 1 each |
| 06 jobs | job kind `issues.delete_cascade` (descendant delete/archive above 500 rows, resumable) | big trees | refuse cascade above 500 with `validation_failed` |

### 3.2 Migration ordering note
F04 adds no migration to `db/migrations/issues/` beyond 02's plan (steps 001-014). Build order inside the module: `001` types -> `002` counters, labels, components -> `003` issues -> `004` children -> `007` drafts/templates/undo/merges/external_refs -> `006` events -> `008` indexes -> `009` cross-domain FKs -> `010` RLS. F04 code can start against `003`+`004`+`006`; units wait for the numbered migration, not the whole set. Seed functions (`011`) are called by 03 blueprint apply, F04 only owns the Go seed tests.

## 4. API contract

Shapes and rules below; the full machine-readable fragment is in 4.12 (`contract/issues.yaml`).

**Permission convention for the `x-permission` lines below (owner decisions A3 and A4, Dec 10 2026; tool support api #166; sweeps api #176, #177, #178):** `x-permissions` lists ALL atoms an operation needs or accepts, never only the first atom plus a comment. With two or more atoms set `x-permissions-mode: any|all` (canonical extension, default `all`; `any` where the doc says ANY-of or "own | broader"); the mode is invalid on a single atom and `dq gen` rejects any other value. Public operations use `[none]` (only with `x-auth: public` or `security: []`); operations any signed-in user may call use `[authenticated]` (only with `x-auth: bearer`; it is not an atom). Both must be the only entry of the list. Where the atom depends on a body value, record the stricter `all` and note the reading in `contract/PASTE-LOG/<fragment>.md`; `x-permissions-conditional` is not decided (OWNER). Detail: `docs/build/PARALLEL-LANES.md` section 10. The `x-permission:` lines in this section are prose (an atom, or an atom plus a condition); in the contract, list every atom and set the mode. The 8 operations of `contract/issues.yaml` that kept only the first atom (api #130, allowlisted in api #136) are swept by lane B (not started as of Dec 11 2026).

### 4.1 Issue object (response)
```json
{
  "id": "018f...", "identifier": "DQ-123", "number": 123, "url": "https://app/issues/DQ-123",
  "team_id": "...", "issue_type_id": "...", "title": "Login fails on Safari",
  "description": {"json": {"schema": 1, "doc": {}}, "text": "..."},
  "acceptance_criteria": null, "resolution_notes": null,
  "status_id": "...", "status_category": "started", "priority": 2,
  "assignee_ids": ["U1", "U2"], "primary_assignee_id": "U1",
  "reporter_id": "U3", "creator_id": "U3", "customer_id": null, "requester_contact_id": null,
  "parent_id": null, "depth": 0, "child_count": 0, "child_done_count": 0,
  "label_ids": [], "component_ids": [], "project_id": null, "milestone_id": null, "cycle_id": null,
  "estimate_points": 3, "original_estimate_s": null, "remaining_estimate_s": null, "time_spent_s": 0,
  "start_date": null, "due_date": "2026-12-01", "sort_key": "a0",
  "resolution_id": null, "visibility": "internal", "security_level_id": null,
  "custom": {"<field_id>": "<option_id>"},
  "origin": {"type": "imported", "source": "linear", "external_id": "lin-uuid", "url": null, "imported_at": "...", "import_job_id": "..."},
  "channel": "web", "version": 4, "content_version": 2,
  "created_at": "...", "updated_at": "...", "archived_at": null, "deleted_at": null,
  "canonical_identifier": "DQ-123", "moved_to": null
}
```
- `origin` is `{"type":"native"}` for native issues. SLA and counters are read-only extras returned under `include=sla,counts`.
- **Aggregates (R2-S3).** `child_count`, `child_done_count` and `comment_count` are computed through the **viewer's predicate in the same query**; a child the viewer cannot see is not counted. No aggregate is sortable or filterable at launch. `rollup_*` and `demand.*` are not part of the launch contract (fast-follow, after the S8 per-viewer cost measurement).
- `version` bumps on scalar changes only; `content_version` bumps on saves of the three rich-text fields (R2-O1, RULE-22, RULE-40).
- `?include=labels,components,assignees,parent,sub_issues,relations,subscribers,customer,type,status,attachments_summary` expands objects (cost: children bounded to 50 each; 12-api-conventions section 8).
- Customers and guests receive the projection of 02 6.2 / field config (`field.<key>.view` + `customer_visible`); assignee names per `service_desk.show_assignee_to_customers`; `security_level_id` only for members who can see the level, and never for customers or guests (the customer arm is not launched, R3B-S3; F19 omits the field in the same way); never `custom` keys the viewer cannot see.

### 4.2 Create: `POST /v1/issues`
Request body `IssueCreate`:
| Field | Rules |
|---|---|
| `id` | **not accepted** (D-07, batch 15): the server always generates the primary key; a request carrying `id` is `422 validation_failed` `field_not_writable`. Replaced by `client_id` below |
| `client_id` | optional UUID chosen by the client (offline replay, optimistic UI). **Only an idempotency token**, stored with workspace + actor (`issues.client_id`, unique per workspace and creator). The same `client_id` + same actor + same payload hash returns the existing issue `200`; same `client_id` + different payload, or a collision with a row the caller cannot read, answers a **generic `409 conflict` with no body fields, no `extensions.current` and no `fields[]`** (never tells whether the row exists). The lookup runs inside the workspace RLS transaction, after authentication and authorisation, so it cannot reveal another workspace's rows |
| `team_id` | required; a team UUID or a team key (`DQ`); one field name everywhere (there is no `team` alias); actor needs `issue.create` scope team; an invisible team answers like an unknown one |
| `issue_type_id` | optional; default = team default type (`team_issue_types` position 1 enabled, flagged default); must be enabled in the team |
| `title` | required, trimmed 1..500 |
| `description`, `acceptance_criteria`, `resolution_notes` | `{json}` (ADR-007) or `{markdown}` (server converts); only fields visible for the type; on PATCH also `expected_etag` per field (RULE-40, F05) |
| `status_id` | optional; must belong to the workflow of (team, type); default = workflow default status |
| `priority` | 0..4 (default 0) |
| `assignee_ids[]`, `primary_assignee_id` | internal members only (active members of the workspace, visible to the actor: an id that is not a visible member answers `unknown_reference`, never a membership hint); primary must be in the list; first element is primary if omitted |
| `label_ids[]`, `component_ids[]` | label scope team or workspace, not group, not archived; components of the team |
| `project_id`, `milestone_id`, `cycle_id` | milestone must belong to project; cycle to the team |
| `parent_id` | allowed by `issue_type_rules`, depth <= `issues.max_sub_issue_depth` |
| `estimate_points`, `original_estimate_s`, `remaining_estimate_s`, `start_date`, `due_date` | see section 7 rules |
| `custom` | `{<field_id>: value}` (3.6.2) |
| `customer_id`, `reporter_id`, `requester_contact_id`, `visibility` | staff may set; customers: forced (7.RULE-18; staff changes RULE-19) |
| `relations[]` | `{type, issue_id}` (blocks, blocked_by, relates, duplicate_of) |
| `subscriber_ids[]` | optional extra subscribers |
| `attachments[]` | `{file_id}` or `{url, title}` (link); files already uploaded by the presign flow. A `file_id` must belong to the **same workspace and be uploaded by the actor** (or be readable by the actor), else `unknown_reference`; link `url` schemes allowed: `https`, `http`, `mailto` only (`javascript:`, `data:`, `file:` and others are `validation_failed` `url_scheme_not_allowed`) |
| `checklist[]` | strings (from template) |
| `sub_issues[]` | max `issues.create.max_sub_issue_rows` (20): `{title, issue_type_id?, assignee_ids?, priority?, due_date?, estimate_points?}`; created atomically, same team, parent = new issue |
| `template_id` | applied server-side for omitted fields (one-time copy); `title_template` expanded (`{{date}}`, `{{user}}`) |
| `draft_id` | draft deleted on success (same tx); must be a draft of the calling actor, else the field is ignored with `warnings draft_not_found` (drafts are RLS user-private, so no other user's draft is ever observable) |
| `security_level_id`, `security_cascade` | needs `security.level.assign`; otherwise refused with `403 forbidden` (explicit, 4.9) |
| `source` | `ui` default; accepted from clients: `ui, api, portal, template`; server forces `email, slack, teams, git, rule, import, sync, convert, macro, system` from the actor type |
| `origin*` | not accepted on the public API (`422 validation_failed` code `field_not_writable`); set only by `BulkWriter` |

Response `201 {success:true, issue, sub_issues:[Issue], warnings:[{code, level_id?}], last_sync_id}`. Gate and field failures: section 4.5. Idempotency: `Idempotency-Key` header (24 h, 1..255, scope workspace + credential + method + route template, conventions section 6) plus optional `client_id`. **One idempotency key per logical mutation (batch 17 D2):** a network retry of the same request resends the **same** key; a changed body (for example the gate-failed retry that adds fields) is a new logical mutation and gets a **new** key; the key is never equal to the issue id. A replay stores `{status, issue id, last_sync_id, change_group_id, etag}` only and **re-reads** the issue under the caller's predicate (RULE-23).

### 4.3 Get, list, query
- `GET /v1/issues/{ref}`: `ref` = UUID, `DQ-123`, an old key, or a key of a retired team key. Moved or re-keyed issues return `200` with `canonical_identifier` and `moved_to` set when the requested key was an alias; web routes do 308. **Actor-aware (D-08):** the alias is resolved by `keys.Resolve(actor, ref)` and `moved_to` is set only when the **target** issue is visible to the viewer; if the issue or its new key is not visible the answer is `404`, byte-identical to an unknown key. Retired team keys are reserved forever (`team_key_aliases.reserved_only`, F03), so a reused key can never resolve to another team's issues. Restricted or invisible: `404` (no existence leak, 02 3.28.6 rule 3).
- `GET /v1/issues?filter=&order_by=&first=&after=&include=&include_archived=&count=` and `POST /v1/issues/query` (same body `{filter, order_by, first, after, include}`) use the unit-5 compiler: tenant RLS, `deleted_at`, L1 team, L1b security, L2 member type (customer predicate 02 6.2), L3, then user filter. `order_by` in `created_at|updated_at|priority|due_date|manual|sla_due` with implicit `id` tie-break; keyset cursor; max `first` 250. **Validation (D-08, A3):** filter keys, `order_by` fields, search terms and relation hops are validated against the **actor's** field registry (4.10) before compilation; a field the actor may not read answers `422 validation_failed` `unknown_filter_field` exactly like a nonexistent one, and a filter hop into a relation applies the viewer's predicate to the joined rows. Every count (`count=true`, group counts, `child_count`, `child_done_count`, `comment_count`, relation counts) is computed **per viewer** through the same predicate, in the same query (R2-S3). No aggregate is sortable or filterable at launch. List rows carry **previews** (title, status, assignees, labels, short description text up to 280 chars); full rich text comes only through `include=description` (D-12).
- `GET /v1/issues/filter-schema`: the registry (4.10) for the actor (hides `security_level`, `sla_*` etc. when not permitted).
- `GET /v1/issues/{ref}/sub-issues` (keyset on `sort_key,id`), `GET /v1/issues/{ref}/events` (History, `issue.history.read`, owned by the detail/history unit; F04 writes the rows).

### 4.4 Update, archive, delete, restore, move
- `PATCH /v1/issues/{ref}`: partial; omitted = unchanged, `null` = clear. Same field set as create plus: `status_id`, `issue_type_id` (+ `status_mapping`), `add_label_ids[]`, `remove_label_ids[]`, `add_assignee_ids[]`, `remove_assignee_ids[]`, `add_component_ids[]`, `remove_component_ids[]`, `security_level_id`, `security_cascade`, `security_reason`, `gate_override {reason}`, `resolution_id`. Replacement arrays `label_ids`, `assignee_ids`, `component_ids` also accepted (mutually exclusive with add/remove for the same field). Required header/body: `expected_version` (body) or `If-Match: "<version>"`; mismatch `409 conflict` with the current issue. `expected_version` is required on PATCH and may be omitted only when the body consists solely of `add_*` and `remove_*` arrays (commutative). It guards scalar fields only; rich-text fields use their own `expected_etag` and bump `content_version` (R2-O1). Query `?undoable=true` writes `issue_undo_entries` for status, priority, assignee changes.
- `POST /v1/issues/{ref}/archive`, `POST /v1/issues/{ref}/unarchive` (alias of restore for archived), `DELETE /v1/issues/{ref}?children=detach|cascade&purge=false`, `POST /v1/issues/{ref}/restore` (archived or trashed).
- `POST /v1/issues/{ref}/move`: `{team_id, issue_type_id?, status_id?, include_sub_issues?: true}` -> `{issue, from_identifier, to_identifier, cleared:{label_ids[],component_ids[],cycle_id,parent_id}, mapped_status_id}`.
- `POST /v1/undo`: `{change_group_id}`; only the actor (or admin) within `undo_until` (24 h, `issues.undo_window_hours`); `409 conflict` with a diff if the issue changed since. The diff contains only fields the actor can see.

### 4.5 Error contract (application/problem+json)
| Situation | Status / code | Notes |
|---|---|---|
| Body invalid, unknown field, bad enum, bad hierarchy | 400/422 `validation_failed` | `fields[] {path, message, code}`; codes: `required`, `too_long`, `not_enabled_in_team`, `status_not_in_workflow`, `parent_not_allowed`, `depth_exceeded`, `cycle_in_hierarchy`, `label_scope_mismatch`, `label_is_group`, `component_team_mismatch`, `milestone_project_mismatch`, `cycle_team_mismatch`, `estimate_not_allowed`, `date_order`, `custom_invalid`, `field_not_writable`, `too_many_sub_issues`, `file_not_found`, `assignee_not_internal`, `unknown_reference`, `unknown_filter_field`, `url_scheme_not_allowed`. The list is not an enum (`Problem.code` is an open string). **Reference errors (R2-S3):** every id is resolved through `visible.Resolve(actor, refs)` first; an id the actor cannot see answers `unknown_reference` with the same message, status and size as a nonexistent id. The specific mismatch codes (`label_scope_mismatch`, `component_team_mismatch`, `milestone_project_mismatch`, `cycle_team_mismatch`, `file_not_found`) are produced **only** for references that resolved |
| Codes by rule | 422/409 | `customer_mismatch` (RULE-30), `security_level_mismatch` (subcode of `conflict`), `relation_cycle` (RULE-32), `parent_container_gone` (RULE-28), `duplicate_disabled` (RULE-29), `issue_archived` (F30 note) |
| Graph or cascade refused because a descendant or linked row is invisible to the actor, or a graph limit is hit (RULE-7, 26, 32) | 409 `conflict` | **generic: no ids, no counts, no `extensions`** (R2-S3); only ids the actor can see may ever be listed |
| Required-on-create or on-transition fields missing, role/PR gate failed | **422 `gate_failed`** | body below |
| Stale `expected_version`, merge/undo race, `security_level_mismatch` | 409 `conflict` | `extensions.current` = current issue (or diff); `fields[0].code` = subcode |
| `client_id` collision with a different payload or an unreadable row (D-07) | 409 `conflict` | **generic: no `extensions`, no `fields`, no object**; identical for both cases |
| Replay of a stored response over 64 KB, or a reveal-once operation | 409 `replay_unavailable` | not retried |
| No permission / field not editable | 403 `forbidden` | `extensions.atom` for the denied atom (explain via `/v1/authz/explain`) |
| Invisible, restricted, deleted, unknown key | 404 `not_found` | identical body and path for all (the same holds for an invisible team in `getCreateContext`) |
| Free plan 250 issues reached | 402 `entitlement_required` | `extensions.feature = "issues_max"`, `limit`, `current` |
| Entitlement off (merge, components, security level) | 402 `entitlement_required` | `feature` key |
| Over rate/cost | 429 `ratelimited` / `cost_exceeded` | standard headers. `cost_exceeded` is also returned before execution when the computed cost (include multiplier applies per parent object) is over the 10,000 cap, e.g. `first=250` with a to-many include (12 section 8) |

`gate_failed` body (same shape for create, PATCH, batch item, move, duplicate; retry re-sends the same request including the missing fields):
```json
{
  "type": "https://docs.draqen.dev/errors/gate_failed", "code": "gate_failed", "status": 422,
  "message": "Resolution notes are required before moving to Done.",
  "request_id": "req_01...",
  "extensions": {
    "transition": {"from_status_id": "...", "to_status_id": "..."},
    "gate": {"gate_id": "018f-gate-uuid", "gate_type": "required_fields",
             "message": "Resolution notes are required before moving to Done.",
             "missing": [{"field": "builtin:resolution_notes", "reason": "required"}]},
    "gates": [ /* every failing gate, same element shape as "gate" */ ],
    "prompt": {"fields": [{"field": "builtin:resolution_notes", "type": "text"}], "comment": null, "can_override": false}
  }
}
```
Shape owned by F06 section 4.3 (F06 wins): `gate` is the first failing gate by position, `gates[]` lists all, `gate_id` is `workflow_gates.id` (supersedes `rule_id` of `12-api-conventions.md` section 6), `missing[].reason` in F06 vocabulary (`required, invalid, role_not_allowed, no_merged_pr, comment_missing, ...`). `prompt.can_override` is true when the actor holds `gate.override` (UI then offers the override with a reason; resend with `gate_override.reason`). On create, `transition.from_status_id` is null and `via = create`. For required-on-create fields (no gate row) the response is `422 validation_failed` with `fields[]` (ui/issue-create.md section 6 allows either; the rule: **fields requirements -> `validation_failed`; gate rows -> `gate_failed`**).

### 4.6 Sub-resources
| Method and path | Purpose | Atom |
|---|---|---|
| `PUT /v1/issues/{ref}/assignees` | replace set `{user_ids[], primary_user_id}` | `field.assignees.edit` + `issue.update` (`issue.assign.self` for self-claim) |
| `POST /v1/issues/{ref}/assignees/me` | claim (`I`), becomes primary if none | `issue.assign.self` |
| `GET/POST /v1/issues/{ref}/relations`, `DELETE /v1/issues/{ref}/relations/{relation_id}` | blocks, relates, duplicate | `issue.read` / `issue.relation.manage` |
| `POST /v1/issues/{ref}/mark-duplicate` (canonical, owner F05, operationId `markDuplicate`) | mark duplicate (behaviour per `workflow.duplicate_behavior`) | `issue.relation.manage` (+ `issue.transition` unless behaviour is link_only) |
| `POST /v1/issues/{ref}/duplicate-of` | **alias** of `mark-duplicate` (same handler; body `original_id` is an alias of `original_issue`); dropped from the public contract at the paste check (batch 33, W1B7-A1, proposal) | same |
| `POST /v1/issues/{ref}/clone` | Make a copy (4.13) | `issue.clone` + `issue.create` + `issue.read` |
| `POST /v1/issues/{ref}/merge`, `POST /v1/issues/{ref}/merge/undo` | support merge | `issue.merge` (entitlement `service_desk`) |
| `GET/POST /v1/issues/{ref}/subscribers`, `DELETE /v1/issues/{ref}/subscribers/{user_id}`, `PUT/DELETE /v1/issues/{ref}/subscribers/me` | watchers | `issue.subscriber.manage`, `issue.subscribe` |
| `POST /v1/issues/batch-update` | batch | `issue.bulk_update` |
| `GET /v1/issues/similar` | duplicate hints | `issue.read` + `issue.create` |
| `GET /v1/teams/{team_id}/create-context` | composer bootstrap | `issue.create`, `field.config.read` |
| `GET/PUT/DELETE /v1/drafts[/{id}]`, `GET /v1/drafts/counts` | server drafts; the Drafts page (`ui/issue-list-surfaces.md` 1.3) lists them with `kind`, `team_id` filters (batch 33, F04-U49) | `me.drafts.manage` |
| `GET/POST /v1/templates`, `PATCH/DELETE /v1/templates/{id}` | templates | `issue.template.read`, `issue.template.manage` |
| `GET/POST /v1/labels`, `PATCH/DELETE /v1/labels/{id}` | labels | `label.read/create/edit/delete` |
| `GET/POST /v1/components`, `PATCH/DELETE /v1/components/{id}` | components | `component.read/manage` (entitlement `versions`) |
| `GET/POST /v1/issue-types`, `PATCH/DELETE /v1/issue-types/{id}`, `PUT /v1/issue-types/{id}/rules` | type catalogue and hierarchy | `issue_type.read` / `issue_type.manage` |

### 4.7 Batch contract
`POST /v1/issues/batch-update` body `{operation, issue_ids[1..250], changes?, move?, security?, children?, continue_on_error: true}`; `operation` in `update | archive | unarchive | delete | restore | move_team | set_security_level`. Always `200` with per-item results unless the request itself is invalid (`400`). **Chunks (D-11, R2-X3).** A request of up to **250 ids** (aggregate cap) is processed in **chunks of 50**: one transaction per chunk, per-item savepoints inside a chunk, one `sync_id` per chunk (`NextSyncID` is the last statement of each chunk transaction, conventions section 10), one shared `change_group_id`. Authz, gates and field validation are re-checked **per item** (`issue.bulk_update` plus the atom of the operation); ids are locked in `ORDER BY id`; `issue.batch_applied` (outbox only) plus the normal per-issue events. A failed item never rolls back other items. `continue_on_error=false` stops after the **first failed chunk**: earlier chunks stay committed and the response lists the chunks not run. Response `{success, batch_id, requested, succeeded, failed, results:[{id, identifier, status:"ok"|"failed", error?}], chunks_not_run?, change_group_id, undo_until, last_sync_id}` (`success` is redundant with the HTTP status and kept for compatibility); results are **slim** (the full issue only on `?expand=issue` for at most 50 items) so a response stays under 64 KB.

**Idempotency (R2-X3).** `Idempotency-Key` is required for batch (one key per logical request; a retry after a timeout resends it). The claim covers the **whole request** and records the slim result of each committed chunk in the claim row: a retry replays committed chunks from the claim row and runs only the rest, so a timeout never re-runs a committed chunk. Access can change between attempts; the replayed results are ids and statuses only.

**Resume protocol (F00 `idempotency`, frozen by F00-U00 after the PR 1 reviews).** The claim is a lease, not a lock: `Begin` returns a `Claim{Key, Gen}` and, on a retry, `Handle.Checkpoints` (slim results of committed chunks, in order). Per chunk: `WithTx { lock ids ORDER BY id; apply items; Emit (stages); Checkpoint(claim, tx, i, slimResult); Seal }`, so the chunk result commits with the chunk and is written **before** `NextSyncID` (conventions section 10: after it only inserts). Long requests call `Extend`. If the owner dies, its lease (default 30 s) expires and the retry's `Begin` takes the claim over (`Gen+1`) and runs only the chunks after the checkpoints; a stale owner is fenced (`ErrClaimLost`, its chunk rolls back). **Checkpoints carry no `sync_id`:** the response `last_sync_id` is the max `sync_id` of the request's `change_log` rows (`change_group_id`) read at `Complete`. A 5xx releases the claim (kept resumable when checkpoints exist). Withheld or > 64 KB responses answer `409 replay_unavailable` from `Begin`.

### 4.8 Create-context and similar
`getCreateContext` for an invisible or unknown team answers `404 not_found` (R2-S3); `403` is returned only when the team is visible and the actor lacks `issue.create` for every team scope.

`GET /v1/teams/{id}/create-context?type=&parent=&template=` returns what the composer needs in one call (cached client-side by `fields_epoch` + `etag`):
```json
{
  "team": {"id": "...", "key": "DQ", "name": "Demo"},
  "types": [{"id": "...", "key": "bug", "name": "Bug", "icon": "bug", "level": 1, "allow_top_level": true, "is_default": false, "default_template_id": "...", "allowed_as_child_of": ["<type id>"]}],
  "selected_type_id": "...", "last_used_type_id": "...",
  "fields": {"etag": "sha256...", "items": [ /* ActorConfig: visible, required_mode, label, default, group, customer flags (03 shape) */ ]},
  "defaults": {"status_id": "...", "priority": 0, "assignee_ids": ["me"], "visibility": "internal", "customer": null, "security_level": {"id": null}},
  "statuses": [{"id": "...", "name": "Backlog", "category": "backlog"}],
  "templates": [{"id": "...", "name": "Bug report", "issue_type_id": "...", "is_default_for_type": true}],
  "limits": {"max_sub_issue_rows": 20, "max_title": 500, "max_upload_bytes": 10485760, "estimates_scale": "points", "estimate_options": [{"value": 1, "label": "1"}, {"value": 2, "label": "2"}]},
  "service_desk": {"enabled": true, "requester_required": false}
}
```
`GET /v1/issues/similar?title=&team_id=&type_id=&limit=5&include_closed=false&exclude_id=` -> `{nodes:[{id, identifier, title, status_category, status_id, assignee_ids, updated_at, score}], provider:"text"|"vector"}`. Requires >= 3 chars after trim, `limit` <= 10, cost 5, rate-limited per user 120/min. Visibility predicate is applied inside the query (section 8.5).

### 4.9 Security level hand-off (S1)
- Create and PATCH accept `security_level_id` (uuid or null), `security_cascade` (`none|children`, default `none` API, `children` UI), `security_reason` (required when null). Handling: F04 checks `authz.Can(security.level.assign)`; on `403` the request fails (never silently dropped). After the core write, F04 calls `SecurityService.Assign(...)` in the same transaction. On create without explicit level, F04 calls `SecurityService.DefaultFor(...)`; a default level **always applies** (R3B-S3: the system sets it, the creator needs no membership; the response carries the created key and the level name as a confirmation, and the creator may lose read access, which is the intended fail-closed outcome). The default rule exists at team scope in the first release; project and issue-type scope are after first release. A cascade above the cap of 200 descendants writes the `pending_restriction` marker in the level-change transaction (R3B-S2, S1 3.4).
- Field is hidden (absent) in responses and `filter-schema` for actors without `security.level.read`/membership. Create-context returns `defaults.security_level` only if the actor may see the level.
- F04 never changes `security_level_id` through any other path (batch `set_security_level` uses the same call per item). Sub-issues created via `sub_issues[]` inherit the parent's level (S-2) through `DefaultFor`. Moves/merges follow S-5 (`409 security_level_mismatch`).

### 4.10 Filter field registry (`GET /v1/issues/filter-schema`, Go `filterfields.Registry`)
One entry per filter AST field of 02 section 6.1: `{name, type, comparators[], sortable, to_many, requires_atom?, requires_entitlement?, enum?, custom?:fieldId}`. Content is generated from a static table `internal/issues/filterfields/fields.go` (one line per field) plus the workspace's `custom_field_defs` (name `custom_fields.<key>`). Fields: `id, identifier, number, team, title, search, description, acceptance_criteria, resolution_notes, status, state.type (status.category), priority, assignee (any), assignee.null, primary_assignee, reporter, creator, labels (any/every/none), components, type, type.level, project, milestone, cycle (current/next/previous), parent, has_sub_issues, relations.blocks, relations.blocked_by, relations.relates, relations.duplicate, estimate, original_estimate, remaining, time_spent, due_date, start_date, created_at, updated_at, completed_at, started_at, canceled_at, triaged_at, last_customer_reply_at, last_agent_reply_at, sla_due, sla_state, has_sla, customer, customer.tier, requester, channel, triage_state, resolution, visibility, origin, origin_source, import_job, security_level (internal members with level visibility), subscriber, mentioned, shared_with, has_attachments, custom_fields.<key>, archived, deleted`. Limits: <= 8 EXISTS, depth 4, 3 joins (02 6.1). `has_sub_issues` is an EXISTS evaluated under the viewer predicate. **No aggregate is sortable or filterable at launch (R2-S3):** `rollup_*`, `demand.*`, `sub_issue_progress` and `comment_count` are fast-follow, after the S8 per-viewer cost measurement. The registry also drives the saved-view editor, the MCP server and the query-language autocompletion.

### 4.11 Rate-limit costs, entitlements, permissions (summary; per-operation in YAML)
Create 5 (+1 per sub-issue row), PATCH 3, batch 2 per item (max 500), GET one 1, list `first` x 1, similar 5, create-context 2, undo 3. Entitlement keys: `core` (all), `service_desk` (merge, customer block, `visibility` toggle), `versions` (components), `issue_types_custom` (create/edit custom types beyond blueprint), `security_levels` (level field writes), `time_tracking` (original/remaining estimate fields), numeric `issues_max`.

### 4.12 `contract/issues.yaml`

**Normative status (R2-X4).** Until this fragment passes the paste check (F28-U39) and the drift check (F28-U37), this section is normative for it; the switch date is recorded in `contract/PASTE-LOG.md`. After the switch this section shows "generated from `contract/issues.yaml`" with a link and the embedded YAML is deleted. `x-slice` marks the slice of each operation (core or ff); `x-write-envelope` states whether a write returns the issue-family wrapper (`{success, issue, last_sync_id}`) or the bare object.

```yaml
openapi: 3.1.0
info:
  title: Draqen Issues API (F04)
  version: 1.0.0
servers:
  - url: /v1
security:
  - bearer: []
tags:
  - name: issues
  - name: issue-drafts
  - name: issue-templates
  - name: labels
  - name: components
  - name: issue-types
paths:
  /issues:
    post:
      tags: [issues]
      operationId: createIssue
      x-slice: core
      x-write-envelope: issue-family
      summary: Create an issue (optionally with sub-issues, attachments, draft)
      x-permission: issue.create
      x-entitlement: core
      x-rate-limit-cost: 5
      x-idempotent: true
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
        - $ref: '#/components/parameters/Include'
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/IssueCreate' }
      responses:
        '201':
          description: Created
          content:
            application/json:
              schema: { $ref: '#/components/schemas/IssueCreateResult' }
        '200':
          description: Same client_id and payload already created (idempotent replay)
          content:
            application/json:
              schema: { $ref: '#/components/schemas/IssueCreateResult' }
        '400': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/ProblemGate' }
        '429': { $ref: '#/components/responses/Problem' }
    get:
      tags: [issues]
      operationId: listIssues
      x-slice: core
      summary: List issues (keyset pagination, JSON filter)
      x-permission: issue.read
      x-rate-limit-cost: first
      parameters:
        - $ref: '#/components/parameters/Filter'
        - $ref: '#/components/parameters/OrderBy'
        - $ref: '#/components/parameters/First'
        - $ref: '#/components/parameters/After'
        - $ref: '#/components/parameters/Include'
        - $ref: '#/components/parameters/IncludeArchived'
        - $ref: '#/components/parameters/Count'
      responses:
        '200':
          description: Page of issues
          content:
            application/json:
              schema: { $ref: '#/components/schemas/IssuePage' }
        '400': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /issues/query:
    post:
      tags: [issues]
      operationId: queryIssues
      x-slice: core
      summary: Same as list with the filter in the body
      x-permission: issue.read
      x-rate-limit-cost: first
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                filter: { type: object, additionalProperties: true }
                order_by: { type: string, enum: [created_at, updated_at, priority, due_date, manual, sla_due] }
                first: { type: integer, minimum: 1, maximum: 250, default: 50 }
                after: { type: string }
                include: { type: array, items: { type: string } }
                include_archived: { type: boolean, default: false }
      responses:
        '200':
          description: Page of issues
          content:
            application/json:
              schema: { $ref: '#/components/schemas/IssuePage' }
        '400': { $ref: '#/components/responses/Problem' }
  /issues/filter-schema:
    get:
      tags: [issues]
      operationId: getIssueFilterSchema
      x-slice: core
      x-permission: issue.read
      x-rate-limit-cost: 2
      responses:
        '200':
          description: Filter field registry for the actor
          content:
            application/json:
              schema:
                type: object
                required: [fields]
                properties:
                  fields:
                    type: array
                    items: { $ref: '#/components/schemas/FilterField' }
  /issues/similar:
    get:
      tags: [issues]
      operationId: findSimilarIssues
      x-slice: ff
      summary: Duplicate hints while typing a title
      x-permission: issue.create
      x-rate-limit-cost: 5
      parameters:
        - { name: title, in: query, required: true, schema: { type: string, minLength: 3, maxLength: 500 } }
        - { name: team_id, in: query, schema: { type: string, format: uuid } }
        - { name: type_id, in: query, schema: { type: string, format: uuid } }
        - { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 10, default: 5 } }
        - { name: include_closed, in: query, schema: { type: boolean, default: false } }
        - { name: exclude_id, in: query, schema: { type: string, format: uuid } }
      responses:
        '200':
          description: Similar visible issues
          content:
            application/json:
              schema:
                type: object
                required: [nodes, provider]
                properties:
                  nodes:
                    type: array
                    items: { $ref: '#/components/schemas/SimilarHit' }
                  provider: { type: string, enum: [text, vector] }
        '400': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /issues/batch-update:
    post:
      tags: [issues]
      operationId: batchUpdateIssues
      x-slice: core
      x-write-envelope: issue-family
      x-permission: issue.bulk_update
      x-rate-limit-cost: 2 per item
      x-idempotent: true
      parameters:
        - { $ref: '#/components/parameters/IdempotencyKeyRequired' }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/BatchRequest' }
      responses:
        '200':
          description: Per-item results
          content:
            application/json:
              schema: { $ref: '#/components/schemas/BatchResult' }
        '400': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /undo:
    post:
      tags: [issues]
      operationId: undoChange
      x-slice: ff
      x-write-envelope: bare
      summary: Undo a change group within the undo window
      x-permission: original action's atom (re-checked)
      x-rate-limit-cost: 3
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [change_group_id]
              properties:
                change_group_id: { type: string, format: uuid }
      responses:
        '200':
          description: Undone
          content:
            application/json:
              schema:
                type: object
                properties:
                  success: { type: boolean }
                  restored_issue_ids: { type: array, items: { type: string, format: uuid } }
                  last_sync_id: { type: integer, format: int64 }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}:
    parameters:
      - $ref: '#/components/parameters/IssueRef'
    get:
      tags: [issues]
      operationId: getIssue
      x-slice: core
      x-permission: issue.read
      x-rate-limit-cost: 1
      parameters:
        - $ref: '#/components/parameters/Include'
      responses:
        '200':
          description: Issue
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Issue' }
        '404': { $ref: '#/components/responses/Problem' }
    patch:
      tags: [issues]
      operationId: updateIssue
      x-slice: core
      x-write-envelope: issue-family
      x-permission: issue.update + field.<key>.edit per changed field (+ issue.transition, issue.move_team, issue.type.change, security.level.assign, label.assign)
      x-rate-limit-cost: 3
      x-idempotent: true
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
        - $ref: '#/components/parameters/IfMatch'
        - { name: undoable, in: query, schema: { type: boolean, default: false } }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/IssuePatch' }
      responses:
        '200':
          description: Updated
          content:
            application/json:
              schema: { $ref: '#/components/schemas/IssueMutationResult' }
        '400': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/ProblemGate' }
    delete:
      tags: [issues]
      operationId: deleteIssue
      x-slice: core
      x-write-envelope: issue-family
      summary: Move to trash (or purge)
      x-permission: issue.delete (issue.purge when purge=true)
      x-rate-limit-cost: 3
      parameters:
        - { name: children, in: query, schema: { type: string, enum: [detach, cascade], default: detach } }
        - { name: purge, in: query, schema: { type: boolean, default: false } }
        - { name: undoable, in: query, schema: { type: boolean, default: true } }
      responses:
        '200':
          description: Deleted
          content:
            application/json:
              schema: { $ref: '#/components/schemas/IssueMutationResult' }
        '403': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/archive:
    post:
      tags: [issues]
      operationId: archiveIssue
      x-slice: core
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.archive
      x-rate-limit-cost: 3
      responses:
        '200': { description: Archived, content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } } }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/unarchive:
    post:
      tags: [issues]
      operationId: unarchiveIssue
      x-slice: core
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.restore
      x-rate-limit-cost: 3
      responses:
        '200': { description: Unarchived, content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } } }
        '404': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/restore:
    post:
      tags: [issues]
      operationId: restoreIssue
      x-slice: core
      x-write-envelope: issue-family
      summary: Restore from archive or trash
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.restore
      x-rate-limit-cost: 3
      responses:
        '200': { description: Restored, content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } } }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/move:
    post:
      tags: [issues]
      operationId: moveIssue
      x-slice: core
      x-write-envelope: issue-family
      summary: Move to another team (new key, old key redirects)
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/IdempotencyKey' }
      x-permission: issue.move_team (target team issue.create)
      x-rate-limit-cost: 5
      x-idempotent: true
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/MoveRequest' }
      responses:
        '200': { description: Moved, content: { application/json: { schema: { $ref: '#/components/schemas/MoveResult' } } } }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/ProblemGate' }
  /issues/{ref}/sub-issues:
    get:
      tags: [issues]
      operationId: listSubIssues
      x-slice: core
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      x-permission: issue.read
      x-rate-limit-cost: first
      responses:
        '200': { description: Page, content: { application/json: { schema: { $ref: '#/components/schemas/IssuePage' } } } }
        '404': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/assignees:
    put:
      tags: [issues]
      operationId: setIssueAssignees
      x-slice: core
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/IfMatch' }
      x-permission: field.assignees.edit + issue.update
      x-rate-limit-cost: 3
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [user_ids]
              properties:
                user_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }
                primary_user_id: { type: [string, 'null'], format: uuid }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } } }
        '422': { $ref: '#/components/responses/ProblemGate' }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/assignees/me:
    post:
      tags: [issues]
      operationId: claimIssue
      x-slice: core
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.assign.self
      x-rate-limit-cost: 2
      responses:
        '200': { description: Claimed, content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/relations:
    parameters:
      - $ref: '#/components/parameters/IssueRef'
    get:
      tags: [issues]
      operationId: listIssueRelations
      x-slice: core
      x-permission: issue.read
      x-rate-limit-cost: 2
      responses:
        '200':
          description: Relations including derived inverses; a counterpart the viewer cannot see is omitted (no placeholder, D-08)
          content:
            application/json:
              schema:
                type: object
                properties:
                  nodes: { type: array, items: { $ref: '#/components/schemas/Relation' } }
    post:
      tags: [issues]
      operationId: createIssueRelation
      x-slice: core
      x-write-envelope: bare
      x-permission: issue.relation.manage
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/RelationCreate' }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Relation' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/relations/{relation_id}:
    delete:
      tags: [issues]
      operationId: deleteIssueRelation
      x-slice: core
      x-write-envelope: bare
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: relation_id, in: path, required: true, schema: { type: string, format: uuid } }
      x-permission: issue.relation.manage
      x-rate-limit-cost: 2
      responses:
        '200': { description: Deleted, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '404': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/duplicate-of:
    post:
      tags: [issues]
      operationId: markIssueDuplicate
      x-slice: core
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/IfMatch' }
      x-permission: issue.relation.manage (+ issue.transition unless duplicate_behavior=link_only)
      x-rate-limit-cost: 4
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [original_id]
              properties:
                original_id: { type: string, description: UUID or identifier }
      responses:
        '200': { description: Marked, content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/ProblemGate' }
  /issues/{ref}/clone:
    post:
      tags: [issues]
      operationId: cloneIssue
      summary: Make a copy of an issue (batch 33 proposal, section 4.13)
      x-slice: ff
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/IdempotencyKey' }
      x-permission: issue.clone (+ issue.create on the target scope, issue.read on the source)
      x-rate-limit-cost: 8
      requestBody:
        required: false
        content:
          application/json:
            schema:
              type: object
              properties:
                title: { type: string, maxLength: 500, description: 'default "Copy of <title>"' }
                team_id: { type: string, description: 'default the source team; another team applies the move mapping of 4.13' }
                options:
                  type: object
                  properties:
                    labels: { type: boolean, default: true }
                    project: { type: boolean, default: true }
                    cycle: { type: boolean, default: false }
                    assignees: { type: boolean, default: false }
                    dates: { type: boolean, default: true }
                    custom_fields: { type: boolean, default: true }
                    sub_issues: { type: boolean, default: false }
                    attachments: { type: boolean, default: false, description: 'file references; link attachments are copied' }
                    comments: { type: boolean, default: false }
                    relation_to_original: { type: boolean, default: true }
      responses:
        '201':
          description: Created (body CloneResult = IssueMutationResult plus sub_issues, skipped, change_group_id)
          content: { application/json: { schema: { $ref: '#/components/schemas/IssueMutationResult' } } }
        '402': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/ProblemGate' }
  /issues/{ref}/merge:
    post:
      tags: [issues]
      operationId: mergeIssue
      x-slice: ff
      x-write-envelope: issue-family
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.merge
      x-entitlement: service_desk
      x-rate-limit-cost: 10
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [target_id]
              properties:
                target_id: { type: string }
      responses:
        '200': { description: Merged, content: { application/json: { schema: { $ref: '#/components/schemas/MergeResult' } } } }
        '402': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/merge/undo:
    post:
      tags: [issues]
      operationId: undoIssueMerge
      x-slice: ff
      x-write-envelope: bare
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.merge
      x-entitlement: service_desk
      x-rate-limit-cost: 10
      responses:
        '200': { description: Undone, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/subscribers:
    parameters:
      - $ref: '#/components/parameters/IssueRef'
    get:
      tags: [issues]
      operationId: listIssueSubscribers
      x-slice: core
      x-permission: issue.read
      x-rate-limit-cost: 2
      responses:
        '200':
          description: Subscribers
          content:
            application/json:
              schema:
                type: object
                properties:
                  nodes: { type: array, items: { $ref: '#/components/schemas/Subscriber' } }
    post:
      tags: [issues]
      operationId: addIssueSubscribers
      x-slice: core
      x-write-envelope: bare
      x-permission: issue.subscriber.manage
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [user_ids]
              properties:
                user_ids: { type: array, maxItems: 50, items: { type: string, format: uuid } }
      responses:
        '200': { description: Added, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '404': { $ref: '#/components/responses/Problem' }
  /issues/{ref}/subscribers/me:
    put:
      tags: [issues]
      operationId: subscribeMe
      x-slice: core
      x-write-envelope: bare
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.subscribe
      x-rate-limit-cost: 1
      responses:
        '200': { description: Subscribed, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
    delete:
      tags: [issues]
      operationId: unsubscribeMe
      x-slice: core
      x-write-envelope: bare
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
      x-permission: issue.subscribe
      x-rate-limit-cost: 1
      responses:
        '200': { description: Unsubscribed (state unsubscribed blocks auto-subscribe), content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
  /issues/{ref}/subscribers/{user_id}:
    delete:
      tags: [issues]
      operationId: removeIssueSubscriber
      x-slice: core
      x-write-envelope: bare
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: user_id, in: path, required: true, schema: { type: string, format: uuid } }
      x-permission: issue.subscriber.manage
      x-rate-limit-cost: 1
      responses:
        '200': { description: Removed, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
  /teams/{team_id}/create-context:
    get:
      tags: [issues]
      operationId: getCreateContext
      x-slice: core
      x-permission: issue.create
      x-rate-limit-cost: 2
      parameters:
        - { name: team_id, in: path, required: true, schema: { type: string } }
        - { name: type, in: query, schema: { type: string, format: uuid } }
        - { name: parent, in: query, schema: { type: string } }
        - { name: template, in: query, schema: { type: string, format: uuid } }
        - { name: If-None-Match, in: header, schema: { type: string } }
      responses:
        '200':
          description: Composer bootstrap (ETag = fields etag + epoch)
          content:
            application/json:
              schema: { $ref: '#/components/schemas/CreateContext' }
        '304': { description: Not modified }
        '403': { $ref: '#/components/responses/Problem' }
  /drafts:
    get:
      tags: [issue-drafts]
      operationId: listDrafts
      x-slice: ff
      x-permission: me.drafts.manage
      x-rate-limit-cost: 1
      responses:
        '200':
          description: My drafts (newest first)
          content:
            application/json:
              schema:
                type: object
                properties:
                  nodes: { type: array, items: { $ref: '#/components/schemas/Draft' } }
  /drafts/{draft_id}:
    parameters:
      - { name: draft_id, in: path, required: true, schema: { type: string, format: uuid } }
    put:
      tags: [issue-drafts]
      operationId: putDraft
      x-slice: ff
      x-write-envelope: bare
      summary: Upsert the draft of one composer instance (last write wins)
      x-permission: me.drafts.manage
      x-rate-limit-cost: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [instance_id, payload]
              properties:
                instance_id: { type: string, format: uuid }
                team_id: { type: [string, 'null'], format: uuid }
                payload: { type: object, additionalProperties: true, description: 'schema 1, max 256 KB (02 3.22)' }
      responses:
        '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/Draft' } } } }
        '413': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [issue-drafts]
      operationId: deleteDraft
      x-slice: ff
      x-write-envelope: bare
      x-permission: me.drafts.manage
      x-rate-limit-cost: 1
      responses:
        '200': { description: Deleted, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
  /templates:
    get:
      tags: [issue-templates]
      operationId: listTemplates
      x-slice: ff
      x-permission: issue.template.read
      x-rate-limit-cost: 2
      parameters:
        - { name: team, in: query, schema: { type: string, format: uuid } }
        - { name: type, in: query, schema: { type: string, format: uuid } }
        - { name: include_archived, in: query, schema: { type: boolean, default: false } }
      responses:
        '200':
          description: Templates visible to the actor (shared and personal)
          content:
            application/json:
              schema:
                type: object
                properties:
                  nodes: { type: array, items: { $ref: '#/components/schemas/Template' } }
    post:
      tags: [issue-templates]
      operationId: createTemplate
      x-slice: ff
      x-write-envelope: bare
      x-permission: issue.template.manage (personal templates need only issue.template.read)
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/TemplateWrite' }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Template' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
  /templates/{template_id}:
    parameters:
      - { name: template_id, in: path, required: true, schema: { type: string, format: uuid } }
    patch:
      tags: [issue-templates]
      operationId: updateTemplate
      x-slice: ff
      x-write-envelope: bare
      x-permission: issue.template.manage
      x-rate-limit-cost: 2
      parameters:
        - $ref: '#/components/parameters/IfMatch'
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/TemplateWrite' }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/Template' } } } }
        '409': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [issue-templates]
      operationId: deleteTemplate
      x-slice: ff
      x-write-envelope: bare
      summary: Archive the template (row kept)
      x-permission: issue.template.manage
      x-rate-limit-cost: 2
      responses:
        '200': { description: Archived, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
  /labels:
    get:
      tags: [labels]
      operationId: listLabels
      x-slice: core
      x-permission: label.read
      x-rate-limit-cost: 2
      parameters:
        - { name: team, in: query, schema: { type: string, format: uuid } }
        - { name: query, in: query, schema: { type: string } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses:
        '200': { description: Labels, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Label' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } } } } }
    post:
      tags: [labels]
      operationId: createLabel
      x-slice: core
      x-write-envelope: bare
      x-permission: label.create
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/LabelWrite' }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Label' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /labels/{label_id}:
    parameters:
      - { name: label_id, in: path, required: true, schema: { type: string, format: uuid } }
    patch:
      tags: [labels]
      operationId: updateLabel
      x-slice: core
      x-write-envelope: bare
      x-permission: label.edit (label.system.manage for system labels)
      x-rate-limit-cost: 2
      parameters:
        - $ref: '#/components/parameters/IfMatch'
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/LabelWrite' }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/Label' } } } }
        '409': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [labels]
      operationId: deleteLabel
      x-slice: core
      x-write-envelope: bare
      x-permission: label.delete
      x-rate-limit-cost: 3
      parameters:
        - { name: merge_into, in: query, description: Re-point issues to this label before deleting, schema: { type: string, format: uuid } }
      responses:
        '200': { description: Deleted or merged, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /components:
    get:
      tags: [components]
      operationId: listComponents
      x-slice: core
      x-permission: component.read
      x-entitlement: versions
      x-rate-limit-cost: 2
      parameters:
        - { name: team, in: query, schema: { type: string, format: uuid } }
      responses:
        '200': { description: Components, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Component' } } } } } } }
    post:
      tags: [components]
      operationId: createComponent
      x-slice: core
      x-write-envelope: bare
      x-permission: component.manage
      x-entitlement: versions
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/ComponentWrite' }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Component' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /components/{component_id}:
    parameters:
      - { name: component_id, in: path, required: true, schema: { type: string, format: uuid } }
    patch:
      tags: [components]
      operationId: updateComponent
      x-slice: core
      x-write-envelope: bare
      x-permission: component.manage
      x-entitlement: versions
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/ComponentWrite' }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/Component' } } } }
    delete:
      tags: [components]
      operationId: deleteComponent
      x-slice: core
      x-write-envelope: bare
      x-permission: component.manage
      x-entitlement: versions
      x-rate-limit-cost: 2
      responses:
        '200': { description: Archived or deleted, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
  /issue-types:
    get:
      tags: [issue-types]
      operationId: listIssueTypes
      x-slice: core
      x-permission: issue_type.read
      x-rate-limit-cost: 1
      parameters:
        - { name: include_archived, in: query, schema: { type: boolean, default: false } }
      responses:
        '200': { description: Types with allowed parent and child ids, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/IssueType' } } } } } } }
    post:
      tags: [issue-types]
      operationId: createIssueType
      x-slice: core
      x-write-envelope: bare
      x-permission: issue_type.manage
      x-entitlement: issue_types_custom
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/IssueTypeWrite' }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/IssueType' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /issue-types/{type_id}:
    parameters:
      - { name: type_id, in: path, required: true, schema: { type: string, format: uuid } }
    patch:
      tags: [issue-types]
      operationId: updateIssueType
      x-slice: core
      x-write-envelope: bare
      x-permission: issue_type.manage
      x-rate-limit-cost: 2
      parameters:
        - $ref: '#/components/parameters/IfMatch'
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/IssueTypeWrite' }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/IssueType' } } } }
        '409': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [issue-types]
      operationId: archiveIssueType
      x-slice: core
      x-write-envelope: bare
      summary: Archive (never hard-deleted while issues reference it)
      x-permission: issue_type.manage
      x-rate-limit-cost: 2
      responses:
        '200': { description: Archived, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
  /issue-types/{type_id}/rules:
    put:
      tags: [issue-types]
      operationId: setIssueTypeRules
      x-slice: core
      x-write-envelope: bare
      summary: Replace allowed child types of a type
      parameters:
        - { name: type_id, in: path, required: true, schema: { type: string, format: uuid } }
      x-permission: issue_type.manage
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [child_type_ids]
              properties:
                child_type_ids: { type: array, items: { type: string, format: uuid } }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/IssueType' } } } }
        '422': { $ref: '#/components/responses/Problem' }
components:
  securitySchemes:
    bearer: { type: http, scheme: bearer }
  parameters:
    IssueRef:
      name: ref
      in: path
      required: true
      description: UUID, identifier (DQ-123) or an old key
      schema: { type: string }
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      schema: { $ref: 'common.yaml#/components/parameters/IdempotencyKey/schema' }   # shared, 1..255 (D-01, D-14)
    IdempotencyKeyRequired:
      name: Idempotency-Key
      in: header
      required: true
      schema: { $ref: 'common.yaml#/components/parameters/IdempotencyKey/schema' }
    IfMatch:
      name: If-Match
      in: header
      description: Quoted issue version; the body field expected_version is equivalent
      schema: { type: string }
    Include:
      name: include
      in: query
      style: form
      explode: false
      schema:
        type: array
        items: { type: string, enum: [labels, components, assignees, parent, sub_issues, relations, subscribers, customer, type, status, attachments_summary, sla, counts] }
    Filter:
      name: filter
      in: query
      description: URL-encoded JSON filter AST (12-api-conventions section 5)
      schema: { type: string }
    OrderBy:
      name: order_by
      in: query
      schema: { type: string, enum: [created_at, updated_at, priority, due_date, manual, sla_due], default: created_at }
    First:
      name: first
      in: query
      schema: { type: integer, minimum: 1, maximum: 250, default: 50 }
    After:
      name: after
      in: query
      schema: { type: string }
    IncludeArchived:
      name: include_archived
      in: query
      schema: { type: boolean, default: false }
    Count:
      name: count
      in: query
      schema: { type: boolean, default: false }
  responses:
    Problem:
      description: Error
      content:
        application/problem+json:
          schema: { $ref: '#/components/schemas/Problem' }
    ProblemGate:
      description: Validation or gate failure (code validation_failed or gate_failed)
      content:
        application/problem+json:
          schema: { $ref: '#/components/schemas/Problem' }
  schemas:
    Success:
      type: object
      required: [success]
      properties:
        success: { type: boolean }
        last_sync_id: { type: integer, format: int64 }
    PageInfo:
      type: object
      properties:
        has_next_page: { type: boolean }
        has_previous_page: { type: boolean }
        start_cursor: { type: [string, 'null'] }
        end_cursor: { type: [string, 'null'] }
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string, description: Open string; clients tolerate unknown values (12-api-conventions section 7) }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields:
          type: array
          items:
            type: object
            required: [path, message, code]
            properties:
              path: { type: string }
              message: { type: string }
              code: { type: string }
        extensions:
          type: object
          additionalProperties: true
          properties:
            gate: { $ref: '#/components/schemas/GateFailure' }
            gates: { type: array, items: { $ref: '#/components/schemas/GateFailure' } }
            transition: { type: object, properties: { from_status_id: { type: [string, 'null'], format: uuid }, to_status_id: { type: string, format: uuid } } }
            prompt: { type: object, additionalProperties: true }
            current: { type: object, additionalProperties: true }
            feature: { type: string }
            atom: { type: string }
    GateFailure:
      type: object
      required: [gate_id, gate_type, message, missing]
      properties:
        gate_id: { type: string, format: uuid }
        gate_type: { type: string }
        message: { type: string }
        missing:
          type: array
          items:
            type: object
            required: [field, reason]
            properties:
              field: { type: string }
              reason: { type: string }
              detail: { type: object, additionalProperties: true }
    RichText:
      type: object
      properties:
        json: { type: object, additionalProperties: true }
        text: { type: string }
        markdown: { type: string }
        expected_etag: { type: [string, 'null'], description: "Required on PATCH of an existing field (RULE-40); null when the field was empty; ignored on create" }
    Origin:
      type: object
      required: [type]
      properties:
        type: { type: string, enum: [native, imported, synced] }
        source: { type: [string, 'null'] }
        external_id: { type: [string, 'null'] }
        url: { type: [string, 'null'] }
        imported_at: { type: [string, 'null'], format: date-time }
        import_job_id: { type: [string, 'null'], format: uuid }
    Issue:
      type: object
      required: [id, identifier, number, team_id, issue_type_id, title, status_id, status_category, priority, version, created_at, updated_at]
      properties:
        id: { type: string, format: uuid }
        identifier: { type: string, examples: [DQ-123] }
        canonical_identifier: { type: string }
        moved_to: { type: [string, 'null'], description: Set only when the target issue is visible to the viewer; otherwise the whole lookup is 404 (D-08) }
        number: { type: integer, format: int64 }
        url: { type: string }
        team_id: { type: string, format: uuid }
        issue_type_id: { type: string, format: uuid }
        title: { type: string, minLength: 1, maxLength: 500 }
        description: { oneOf: [ { $ref: '#/components/schemas/RichText' }, { type: 'null' } ] }
        acceptance_criteria: { oneOf: [ { $ref: '#/components/schemas/RichText' }, { type: 'null' } ] }
        resolution_notes: { oneOf: [ { $ref: '#/components/schemas/RichText' }, { type: 'null' } ] }
        status_id: { type: string, format: uuid }
        status_category: { type: string, enum: [triage, backlog, unstarted, started, completed, canceled] }
        priority: { type: integer, minimum: 0, maximum: 4 }
        assignee_ids: { type: array, items: { type: string, format: uuid } }
        primary_assignee_id: { type: [string, 'null'], format: uuid }
        reporter_id: { type: [string, 'null'], format: uuid }
        creator_id: { type: [string, 'null'], format: uuid }
        customer_id: { type: [string, 'null'], format: uuid }
        requester_contact_id: { type: [string, 'null'], format: uuid }
        parent_id: { type: [string, 'null'], format: uuid }
        depth: { type: integer }
        child_count: { type: integer, description: Counted through the viewer predicate }
        child_done_count: { type: integer, description: Counted through the viewer predicate }
        label_ids: { type: array, items: { type: string, format: uuid } }
        component_ids: { type: array, items: { type: string, format: uuid } }
        project_id: { type: [string, 'null'], format: uuid }
        milestone_id: { type: [string, 'null'], format: uuid }
        cycle_id: { type: [string, 'null'], format: uuid }
        estimate_points: { type: [number, 'null'] }
        original_estimate_s: { type: [integer, 'null'] }
        remaining_estimate_s: { type: [integer, 'null'] }
        time_spent_s: { type: integer }
        start_date: { type: [string, 'null'], format: date }
        due_date: { type: [string, 'null'], format: date }
        sort_key: { type: string }
        resolution_id: { type: [string, 'null'], format: uuid }
        visibility: { type: string, enum: [internal, customer_shared] }
        security_level_id: { type: [string, 'null'], format: uuid }
        custom: { type: object, additionalProperties: true }
        origin: { $ref: '#/components/schemas/Origin' }
        channel: { type: [string, 'null'], enum: [email, form, slack, api, web, import, null] }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
        archived_at: { type: [string, 'null'], format: date-time }
        deleted_at: { type: [string, 'null'], format: date-time }
    IssueCreate:
      type: object
      required: [team_id, title]
      additionalProperties: false
      properties:
        client_id: { type: string, format: uuid, description: Optional idempotency token for offline replay and optimistic UI; never the primary key (D-07). The server generates id }
        team_id: { type: string, description: Team UUID or team key }
        issue_type_id: { type: string, format: uuid }
        title: { type: string, minLength: 1, maxLength: 500 }
        description: { $ref: '#/components/schemas/RichText' }
        acceptance_criteria: { $ref: '#/components/schemas/RichText' }
        resolution_notes: { $ref: '#/components/schemas/RichText' }
        status_id: { type: string, format: uuid }
        priority: { type: integer, minimum: 0, maximum: 4 }
        assignee_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }
        primary_assignee_id: { type: string, format: uuid }
        label_ids: { type: array, maxItems: 50, items: { type: string, format: uuid } }
        component_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }
        project_id: { type: string, format: uuid }
        milestone_id: { type: string, format: uuid }
        cycle_id: { type: string, format: uuid }
        parent_id: { type: string, description: UUID or identifier }
        estimate_points: { type: number, minimum: 0 }
        original_estimate_s: { type: integer, minimum: 0 }
        remaining_estimate_s: { type: integer, minimum: 0 }
        start_date: { type: string, format: date }
        due_date: { type: string, format: date }
        custom: { type: object, additionalProperties: true }
        customer_id: { type: string, format: uuid }
        reporter_id: { type: string, format: uuid }
        requester_contact_id: { type: string, format: uuid }
        visibility: { type: string, enum: [internal, customer_shared] }
        relations:
          type: array
          maxItems: 20
          items: { $ref: '#/components/schemas/RelationCreate' }
        subscriber_ids: { type: array, maxItems: 50, items: { type: string, format: uuid } }
        attachments:
          type: array
          maxItems: 50
          items:
            type: object
            properties:
              file_id: { type: string, format: uuid }
              url: { type: string, format: uri }
              title: { type: string }
        checklist: { type: array, maxItems: 50, items: { type: string, maxLength: 1000 } }
        sub_issues:
          type: array
          maxItems: 20
          items: { $ref: '#/components/schemas/SubIssueCreate' }
        template_id: { type: string, format: uuid }
        draft_id: { type: string, format: uuid }
        security_level_id: { type: [string, 'null'], format: uuid }
        security_cascade: { type: string, enum: [none, children], default: none }
        source: { type: string, enum: [ui, api, portal, template] }
    SubIssueCreate:
      type: object
      required: [title]
      additionalProperties: false
      properties:
        title: { type: string, minLength: 1, maxLength: 500 }
        issue_type_id: { type: string, format: uuid }
        assignee_ids: { type: array, items: { type: string, format: uuid } }
        priority: { type: integer, minimum: 0, maximum: 4 }
        due_date: { type: string, format: date }
        estimate_points: { type: number, minimum: 0 }
    IssueCreateResult:
      type: object
      required: [success, issue]
      properties:
        success: { type: boolean }
        issue: { $ref: '#/components/schemas/Issue' }
        sub_issues: { type: array, items: { $ref: '#/components/schemas/Issue' } }
        warnings:
          type: array
          items:
            type: object
            properties:
              code: { type: string, enum: [template_field_ignored, default_assignee_skipped] }   # security_default_skipped removed (R3B-S3: a default level always applies)
              level_id: { type: [string, 'null'], format: uuid }
              field: { type: string }
        last_sync_id: { type: integer, format: int64 }
    IssuePatch:
      type: object
      additionalProperties: false
      required: [expected_version]
      properties:
        expected_version: { type: integer, minimum: 1, description: Required unless the body has only add_* and remove_* arrays (4.4) }
        comment: { type: string, maxLength: 20000, description: Optional comment created in the same request (needed by the gate comment_required, F06) }
        team_id: { type: string, description: Moves the issue; same as POST /move without options }
        issue_type_id: { type: string, format: uuid }
        status_mapping: { type: object, properties: { status_id: { type: string, format: uuid } } }
        title: { type: string, minLength: 1, maxLength: 500 }
        description: { oneOf: [ { $ref: '#/components/schemas/RichText' }, { type: 'null' } ] }
        acceptance_criteria: { oneOf: [ { $ref: '#/components/schemas/RichText' }, { type: 'null' } ] }
        resolution_notes: { oneOf: [ { $ref: '#/components/schemas/RichText' }, { type: 'null' } ] }
        status_id: { type: string, format: uuid }
        priority: { type: integer, minimum: 0, maximum: 4 }
        resolution_id: { type: [string, 'null'], format: uuid }
        assignee_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }
        primary_assignee_id: { type: [string, 'null'], format: uuid }
        add_assignee_ids: { type: array, items: { type: string, format: uuid } }
        remove_assignee_ids: { type: array, items: { type: string, format: uuid } }
        label_ids: { type: array, maxItems: 50, items: { type: string, format: uuid } }
        add_label_ids: { type: array, items: { type: string, format: uuid } }
        remove_label_ids: { type: array, items: { type: string, format: uuid } }
        component_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }
        add_component_ids: { type: array, items: { type: string, format: uuid } }
        remove_component_ids: { type: array, items: { type: string, format: uuid } }
        project_id: { type: [string, 'null'], format: uuid }
        milestone_id: { type: [string, 'null'], format: uuid }
        cycle_id: { type: [string, 'null'], format: uuid }
        parent_id: { type: [string, 'null'] }
        estimate_points: { type: [number, 'null'] }
        original_estimate_s: { type: [integer, 'null'] }
        remaining_estimate_s: { type: [integer, 'null'] }
        start_date: { type: [string, 'null'], format: date }
        due_date: { type: [string, 'null'], format: date }
        reporter_id: { type: [string, 'null'], format: uuid }
        customer_id: { type: [string, 'null'], format: uuid }
        requester_contact_id: { type: [string, 'null'], format: uuid }
        visibility: { type: string, enum: [internal, customer_shared] }
        custom: { type: object, additionalProperties: true, description: 'Merge by key; null value clears a key' }
        security_level_id: { type: [string, 'null'], format: uuid }
        security_cascade: { type: string, enum: [none, children] }
        security_reason: { type: string, maxLength: 500 }
        gate_override:
          type: object
          required: [reason]
          properties:
            reason: { type: string, minLength: 3, maxLength: 500 }
    IssueMutationResult:
      type: object
      required: [success, issue]
      properties:
        success: { type: boolean }
        issue: { $ref: '#/components/schemas/Issue' }
        change_group_id: { type: string, format: uuid }
        undo_until: { type: [string, 'null'], format: date-time }
        last_sync_id: { type: integer, format: int64 }
    IssuePage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/Issue' } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
        total_count: { type: integer }
        count_capped: { type: boolean }
    MoveRequest:
      type: object
      required: [team_id]
      additionalProperties: false
      properties:
        team_id: { type: string }
        issue_type_id: { type: string, format: uuid }
        status_id: { type: string, format: uuid }
        include_sub_issues: { type: boolean, default: true }
        expected_version: { type: integer }
    MoveResult:
      type: object
      properties:
        success: { type: boolean }
        issue: { $ref: '#/components/schemas/Issue' }
        from_identifier: { type: string }
        to_identifier: { type: string }
        mapped_status_id: { type: string, format: uuid }
        cleared:
          type: object
          properties:
            label_ids: { type: array, items: { type: string, format: uuid } }
            component_ids: { type: array, items: { type: string, format: uuid } }
            cycle_id: { type: [string, 'null'], format: uuid }
        change_group_id: { type: string, format: uuid }
        undo_until: { type: string, format: date-time }
        last_sync_id: { type: integer, format: int64 }
    BatchRequest:
      type: object
      required: [operation, issue_ids]
      additionalProperties: false
      properties:
        operation: { type: string, enum: [update, archive, unarchive, delete, restore, move_team, set_security_level] }
        issue_ids: { type: array, minItems: 1, maxItems: 250, items: { type: string } }
        changes: { $ref: '#/components/schemas/IssuePatch' }
        move: { $ref: '#/components/schemas/MoveRequest' }
        security:
          type: object
          properties:
            security_level_id: { type: [string, 'null'], format: uuid }
            cascade: { type: string, enum: [none, children] }
            reason: { type: string }
        children: { type: string, enum: [detach, cascade], default: detach }
        continue_on_error: { type: boolean, default: true }
    BatchResult:
      type: object
      required: [success, batch_id, requested, succeeded, failed, results]
      properties:
        success: { type: boolean }
        batch_id: { type: string, format: uuid }
        requested: { type: integer }
        succeeded: { type: integer }
        failed: { type: integer }
        change_group_id: { type: string, format: uuid }
        undo_until: { type: [string, 'null'], format: date-time }
        last_sync_id: { type: integer, format: int64 }
        results:
          type: array
          items:
            type: object
            required: [id, status]
            properties:
              id: { type: string }
              identifier: { type: string }
              status: { type: string, enum: [ok, failed] }
              issue: { $ref: '#/components/schemas/Issue' }
              error: { $ref: '#/components/schemas/Problem' }
    RelationCreate:
      type: object
      required: [type, issue_id]
      additionalProperties: false
      properties:
        type: { type: string, enum: [blocks, blocked_by, relates, duplicate_of, duplicates] }
        issue_id: { type: string, description: UUID or identifier of the other issue }
    Relation:
      type: object
      properties:
        id: { type: string, format: uuid }
        type: { type: string, enum: [blocks, blocked_by, relates, duplicate_of, duplicates] }
        issue: { $ref: '#/components/schemas/Issue' }
        created_at: { type: string, format: date-time }
    Subscriber:
      type: object
      properties:
        user_id: { type: string, format: uuid }
        state: { type: string, enum: [subscribed, unsubscribed] }
        source: { type: string, enum: [manual, creator, assignee, mention, commenter, duplicate_merge, rule, api] }
    MergeResult:
      type: object
      properties:
        success: { type: boolean }
        merge_id: { type: string, format: uuid }
        target: { $ref: '#/components/schemas/Issue' }
        source: { $ref: '#/components/schemas/Issue' }
        moved:
          type: object
          properties:
            comments: { type: integer }
            attachments: { type: integer }
            subscribers: { type: integer }
            worklogs: { type: integer }
            checklist_items: { type: integer }
        undo_until: { type: string, format: date-time }
        last_sync_id: { type: integer, format: int64 }
    SimilarHit:
      type: object
      required: [id, identifier, title, score]
      properties:
        id: { type: string, format: uuid }
        identifier: { type: string }
        title: { type: string }
        status_id: { type: string, format: uuid }
        status_category: { type: string }
        assignee_ids: { type: array, items: { type: string, format: uuid } }
        updated_at: { type: string, format: date-time }
        score: { type: number }
    CreateContext:
      type: object
      required: [team, types, fields, defaults, limits]
      properties:
        team:
          type: object
          properties:
            id: { type: string, format: uuid }
            key: { type: string }
            name: { type: string }
        types:
          type: array
          items:
            type: object
            properties:
              id: { type: string, format: uuid }
              key: { type: string }
              name: { type: string }
              icon: { type: string }
              level: { type: integer }
              allow_top_level: { type: boolean }
              is_default: { type: boolean }
              default_template_id: { type: [string, 'null'], format: uuid }
              allowed_as_child_of: { type: array, items: { type: string, format: uuid } }
        selected_type_id: { type: string, format: uuid }
        last_used_type_id: { type: [string, 'null'], format: uuid }
        fields:
          type: object
          properties:
            etag: { type: string }
            items: { type: array, items: { type: object, additionalProperties: true } }
        defaults: { type: object, additionalProperties: true }
        statuses: { type: array, items: { type: object, additionalProperties: true } }
        templates: { type: array, items: { $ref: '#/components/schemas/Template' } }
        limits: { type: object, additionalProperties: true }
        service_desk: { type: object, additionalProperties: true }
    Draft:
      type: object
      properties:
        id: { type: string, format: uuid }
        instance_id: { type: string, format: uuid }
        team_id: { type: [string, 'null'], format: uuid }
        payload: { type: object, additionalProperties: true }
        updated_at: { type: string, format: date-time }
        expires_at: { type: string, format: date-time }
    Template:
      type: object
      properties:
        id: { type: string, format: uuid }
        team_id: { type: [string, 'null'], format: uuid }
        issue_type_id: { type: [string, 'null'], format: uuid }
        owner_id: { type: [string, 'null'], format: uuid }
        name: { type: string }
        description: { type: [string, 'null'] }
        is_default_for_type: { type: boolean }
        payload: { type: object, additionalProperties: true }
        sort_key: { type: string }
        version: { type: integer }
        archived_at: { type: [string, 'null'], format: date-time }
    TemplateWrite:
      type: object
      properties:
        team_id: { type: [string, 'null'], format: uuid }
        issue_type_id: { type: [string, 'null'], format: uuid }
        personal: { type: boolean, default: false }
        name: { type: string, minLength: 1, maxLength: 120 }
        description: { type: [string, 'null'] }
        is_default_for_type: { type: boolean }
        payload:
          type: object
          description: 'schema 1: draft payload keys (no per-instance ids) plus title_template and checklist[]. D-08: on read, ids the viewer cannot read (labels, components, assignees, projects outside their scope) are omitted; on apply they are ignored with warning template_field_ignored. No placeholders.'
          additionalProperties: true
    Label:
      type: object
      properties:
        id: { type: string, format: uuid }
        team_id: { type: [string, 'null'], format: uuid }
        parent_label_id: { type: [string, 'null'], format: uuid }
        is_group: { type: boolean }
        name: { type: string }
        name_i18n: { type: [object, 'null'], additionalProperties: { type: string } }
        color: { type: string }
        description: { type: [string, 'null'] }
        is_system: { type: boolean }
        system_key: { type: [string, 'null'] }
        is_customer_visible: { type: boolean }
        archived_at: { type: [string, 'null'], format: date-time }
        version: { type: integer }
    LabelWrite:
      type: object
      properties:
        team_id: { type: [string, 'null'], format: uuid }
        parent_label_id: { type: [string, 'null'], format: uuid }
        is_group: { type: boolean }
        name: { type: string, minLength: 1, maxLength: 80 }
        color: { type: string, pattern: '^#[0-9a-fA-F]{6}$' }
        description: { type: [string, 'null'] }
        expected_version: { type: integer }
    Component:
      type: object
      properties:
        id: { type: string, format: uuid }
        team_id: { type: string, format: uuid }
        name: { type: string }
        description: { type: [string, 'null'] }
        lead_id: { type: [string, 'null'], format: uuid }
        default_assignee_id: { type: [string, 'null'], format: uuid }
        archived_at: { type: [string, 'null'], format: date-time }
        version: { type: integer }
    ComponentWrite:
      type: object
      properties:
        team_id: { type: string, format: uuid }
        name: { type: string, minLength: 1, maxLength: 120 }
        description: { type: [string, 'null'] }
        lead_id: { type: [string, 'null'], format: uuid }
        default_assignee_id: { type: [string, 'null'], format: uuid }
        archived: { type: boolean }
    IssueType:
      type: object
      properties:
        id: { type: string, format: uuid }
        key: { type: string, pattern: '^[a-z][a-z0-9_]{1,31}$' }
        name: { type: object, additionalProperties: { type: string } }
        plural_name: { type: object, additionalProperties: { type: string } }
        description: { type: [string, 'null'] }
        icon: { type: string }
        color: { type: string }
        level: { type: integer, minimum: 0, maximum: 9 }
        allow_top_level: { type: boolean }
        default_customer_visible: { type: boolean }
        is_system: { type: boolean }
        position: { type: integer }
        allowed_child_type_ids: { type: array, items: { type: string, format: uuid } }
        allowed_parent_type_ids: { type: array, items: { type: string, format: uuid } }
        archived_at: { type: [string, 'null'], format: date-time }
        version: { type: integer }
    IssueTypeWrite:
      type: object
      properties:
        key: { type: string, pattern: '^[a-z][a-z0-9_]{1,31}$' }
        name: { type: object, additionalProperties: { type: string } }
        plural_name: { type: object, additionalProperties: { type: string } }
        description: { type: [string, 'null'] }
        icon: { type: string }
        color: { type: string, pattern: '^#[0-9a-fA-F]{6}$' }
        level: { type: integer, minimum: 0, maximum: 9 }
        allow_top_level: { type: boolean }
        default_customer_visible: { type: boolean }
        position: { type: integer }
        expected_version: { type: integer }
    FilterField:
      type: object
      required: [name, type, comparators]
      properties:
        name: { type: string }
        type: { type: string, enum: [id, string, number, date, datetime, boolean, enum, relation, custom] }
        comparators: { type: array, items: { type: string } }
        sortable: { type: boolean }
        to_many: { type: boolean }
        enum: { type: array, items: { type: string } }
        custom_field_id: { type: [string, 'null'], format: uuid }
        requires_atom: { type: [string, 'null'] }
        requires_entitlement: { type: [string, 'null'] }
```

### 4.13 `issues.port` (F04-U31): signatures consumed by sibling modules
Moved out of the F04-U31 table cell (it was about 2,400 characters and unreadable in review, finding F8). Sibling modules call only these functions; they never read or write `issues` tables directly. Notes in the third column are the Nov 20 review findings, applied here.
| Function | Signature | Rule (review finding) |
|---|---|---|
| `GetHeader` | `GetHeader(ctx, actor, id) (IssueHeader{ID, Identifier, TeamID, CustomerID, Visibility, SecurityLevelID}, error)` | **takes the actor** (an unauthenticated id lookup would be a visibility oracle); a system variant `GetHeaderSystem(ctx, id)` is allowed only for jobs and consumers listed in the allow-list |
| `Lookup` | `Lookup(ctx, actor, ids) ([]IssueChip, error)` | actor-aware; invisible ids are omitted, order preserved, no placeholders (D-08) |
| `Query` | `Query(ctx, actor, q IssueQuery) (Page[IssueRow], error)` | filter, sort and search validated against the actor's registry (4.3) |
| `GetForUpdate` | `GetForUpdate(ctx, tx, actor, ref) (*Issue, error)` | actor-aware resolver |
| `CountOpenAssignedTo`, `CountByTeam` | `(ctx, ws, userID or teamID) (int64, error)` | system counts for admin screens (reassign, team delete); not for end users; `CountActive` returns `int64` too (the earlier `int` was inconsistent) |
| `CountActive` | `CountActive(ctx, tx, ws, limit int64) (int64, error)` | plan limit check, `LIMIT limit+1` |
| `ReassignOpen` | `ReassignOpen(tx, ws, from, to) (int64, error)` | system, audited with the instigating admin; emits per-issue `issue.assignee_changed` |
| `MoveAllToTeam`, `SetTeamReadonly` | `MoveAllToTeam(ctx, tx, ws, from, to) (jobID, error)`; `SetTeamReadonly(ctx, tx, ws, team) error` | system; authz at the caller's entry (F03); gates bypassed only with an audited grant |
| `SetSortKeys` | `SetSortKeys(ctx, tx, []KeyAssign) error` | no `version` or `updated_at` bump, writes `change_log` and `issue.reordered`; `KeyAssign{IssueID, SortKey}` |
| `SystemMoveStatus`, `SystemPatchCustom` | `SystemMoveStatus(ctx, tx, issueIDs, toStatusID, via ViaKind) (moved int, err error)`; `SystemPatchCustom(ctx, tx, jobID, issueIDs, fieldID, fn) (changed int, err error)` | actor `system`; bypass gates; `via` is an **enum** `ViaKind` (rule, import, sync, job), not a free string; bulk-optimised |
| `BatchSetCycle` | `BatchSetCycle(ctx, tx, ids, cycleID *uuid.UUID, reason CycleReason, changeGroup) (BatchResult, error)` | `CycleReason` enum (`manual`, `rollover`, `auto_assign`) and `BatchResult{Updated, Skipped}` defined in `port/cycles_versions.go` (they were undefined) |
| `SetVersions` | `SetVersions(ctx, tx, issueID, kind VersionKind, versionIDs) error` | `VersionKind` enum (`affects`, `fix`) |
| `PublishDenormalised` | `PublishDenormalised(ctx, tx, ws, issueIDs, fields) error` | `change_log` without version bump; `fields` from an allow-list |
| `RepointCustomer`, `SetCustomerForIDs` | `RepointCustomer(ctx, tx, ws, from, to, batch, afterID) (moved, next, err)`; `SetCustomerForIDs(ctx, tx, ws, ids, to) error` | **changes visibility** (customer predicate): emits `issue.customer_changed` and `issue.visibility_changed`, runs the narrowing rule of section 6 |
| `Unsubscribe` | `Unsubscribe(ctx, tx, issueID, userID, reason SubscribeReason) error` | `reason` is an enum, not a string; emits `subscriber.removed` |
| `BumpVersion` | **removed from the port** | version is bumped by trigger on user-facing columns only (data-model 02 3.6.4); a public bump would let a module defeat optimistic locking |
| `UpdateContentColumns` | `UpdateContentColumns(tx, id, field ContentField, doc RichText) error` | `field` is the enum `description|acceptance_criteria|resolution_notes`; takes a `RichText` and always runs `richtext.Normalize` (the earlier `(doc json.RawMessage, text string)` bypassed sanitisation and the etag); etag recomputed |
| `CreateTx`, `PatchTx`, `MoveTx`, `GetTx` | `(ctx, tx, actor, ...)` mirrors of `Create/Patch/Move/Get` | join the caller's transaction, never commit, same gate and event behaviour; **never call `NextSyncID`** (the caller's `events.Unit` allocates it last, conventions section 10); the HTTP idempotency middleware is not involved |
| `WriteOptions` | gains `Origin, ChainID, Depth, ChainRules, IdempotencyKey, RespectGates, DryRun` | `RespectGates` defaults to **true** (fail closed); `Origin` and `ChainID` are accepted only from trusted in-process callers, never from HTTP bodies (RULE-20); `DryRun` = validate and gate without writing, returns the plan; `IdempotencyKey` uses the internal scope (credential `system`) |
Every function runs in the caller's transaction and writes `issue_events` plus outbox rows exactly like the HTTP path.

### 4.13 Make a copy, duplicate alias, estimate options, create-with-relation (batch 33, proposals awaiting owner)
Source: `ui/issue-context-menu.md` 4.5 to 4.9 (menu behaviour). The OpenAPI path of `clone` is in 4.12.

**Make a copy (`POST /v1/issues/{ref}/clone`, slice `ff`, unit F04-U45).**
- Atoms: `issue.clone` (new, internal members, default Owner to Salesperson-level roles, see `catalogs/addenda/M01-permissions.md`) + `issue.read` on the source + `issue.create` on the target (workspace, team, project, issue_type scopes) + the per-field atoms create uses for every copied field. Entitlement `core`; plan limit `issues_max` applies (`402`, RULE-24); feature flag `issues.clone.enabled` (default on). Rate cost 8 (+1 per copied sub-issue). `Idempotency-Key` required (24 h); replays return the stored `201` body (re-read under the caller's predicate).
- Defaults (W1B7-M1): copied: title (default `Copy of <title>`), description, acceptance criteria, priority, estimate, type, labels, project, dates, custom fields the actor may edit; **not copied by default**: cycle, assignees, sub-issues, attachments, comments, subscribers, status (the copy starts in the team default status), resolution, SLA, security cascade (the level is copied only when the actor holds `security.level.assign`, otherwise the team default level applies and the response lists it in `skipped`). `options.relation_to_original` (default true) adds a `relates` relation from the copy to the original.
- Cross-team copy: status by the move mapping of 4.4 (`mapped_status_id`), labels by workspace scope or same name in the target team (others counted in `skipped.labels`), components and cycle dropped, custom fields not configured in the target are dropped (`skipped.fields`).
- Sub-issues (`options.sub_issues=true`): copies the subtree breadth-first in the same transaction up to `issues.clone.max_sub_issues` (default 50; over it `422 validation_failed` code `clone_too_large`); each child copy follows the same option set and the same-team rule.
- Attachments: file references (`file_id` shared, the files service keeps a reference count; deleting the original does not remove the copy's reference); link attachments are copied. Comments (`options.comments=true`): copied as comments authored by the actor with a quoted header "Copied from DQ-123 (author, date)"; internal comments need `comment.read.internal`; external comments need `comment.read.external`; the copy never impersonates the original author.
- Response `201 {success, issue, sub_issues[], skipped{labels, fields, attachments, comments}, change_group_id, last_sync_id}`; `source` of the new issue is `clone` (server forced; added to the `source` enum with `convert`, `macro`, ...). Undo: `POST /v1/undo {change_group_id}` trashes the copy and its copied children (24 h).
- Events: `issue.created` for each new issue (source `clone`), then one `issue.cloned {source_issue_id, new_issue_id, options, skipped}`; history row "Created as a copy of DQ-123". Audit level `log`. Webhook model `Issue/create`.
- Gates: required-on-create fields follow create (`422 gate_failed` with the create prompt); a copy never bypasses security-level or customer visibility rules (S1, RULE-18/19).

**`mark-duplicate` and `duplicate-of` (F04-U46).** One canonical endpoint, `POST /v1/issues/{ref}/mark-duplicate` (contract owner F05, section 4 of F05; operationId `markDuplicate`; body `{original_issue, expected_version, comment?}`); `POST /v1/issues/{ref}/duplicate-of` is an alias of the same handler for early consumers (body `original_id` accepted as an alias of `original_issue`; `x-deprecated: true` in the fragment; removed at the paste check F28-U39). Behaviour, atoms, events (`issue.duplicate_marked`, `issue_relation.created`) are those of F05 RULE-61 and F04 RULE-29. The relation row stores `duplicate`; `duplicate_of` and `duplicates` are the viewer-relative directions in API responses.

**Create with relations (documented, no new endpoint; F04-U47 adds tests).** `POST /v1/issues` already accepts `relations[]` (`{type, issue_id}` with `type` in `blocks, blocked_by, relates, duplicate_of`, written from the point of view of the **new** issue). All relations are written in the create transaction, checked for cycles (`relation_cycle`, RULE-32) and need `issue.relation.manage`; any failure rolls back the whole create. The Create related menu uses it: Issue... = `relates`, Blocked issue... = `blocked_by` with the current issue, Blocking issue... = `blocks` with the current issue (`ui/issue-context-menu.md` 4.5). A **parent** is created first and the child's `parent_id` is set in the same change group by the client; there is no server-side "adopt existing child" parameter.

**Estimate options (F04-U48).** `limits.estimate_options` is added to `getCreateContext` and to the issue capabilities response (F05 U08): an ordered list `{value, label}` computed from `estimates.scale` of the team (RULE-12): `none` returns an empty list and `estimates_scale: "none"`; `fibonacci` the F04 set; `tshirt` the five sizes (labels XS..XL, values 1..5); `points` the default rows 1, 2, 3, 5, 8 (the typed number stays allowed); `hours` 0.25, 0.5, 1, 2, 4, 8. The menu never invents scale values.

**Drafts list (F04-U49).** `GET /v1/drafts?kind=issue&team_id=&first=&after=` (keyset on `updated_at desc, id`, RLS own rows) and `GET /v1/drafts/counts` (`{issue: n}`), atom `me.drafts.manage`, for the Drafts page (`ui/issue-list-surfaces.md` 1.3).

**Contract fragment note (F28).** `contract/issues.yaml` stays a placeholder in `draqen-api` until the paste check (F28-U39). At the paste, section 4.12 gains the `cloneIssue` operation above, the `duplicate-of` alias flag, `limits.estimate_options` and the drafts operations; `x-slice` follows the unit slices.

## 5. Events, notifications, webhooks, realtime

All names exist in `catalogs/events.md` 3.1/3.2/3.5 or `catalogs/addenda/02-events.md`. **F04 adds two event names in batch 33 (proposal): `issue.cloned` and `issue.converted`** (addendum `catalogs/addenda/M01-events.md`); everything else is a payload clarification below.

### 5.1 Emitted (all written to `issue_events` + outbox in the request transaction; one row per logical change sharing `change_group_id`)
| Operation | Events (in `seq` order) |
|---|---|
| Create | `issue.created` (payload `issue IssueSnap`, `source`, `template_id?`, `sub_issue_ids[]`, `from_checklist_item_id?`; `ctx.security_default_applied_level_id?` (R3B-S3: a default level always applies)); then, for each child created in the same request, its own `issue.created` (source of the parent request, `ctx` of the child) (parent set at insert is not a change, so no `issue.parent_changed`). Then `issue.assignee_added` per assignee (`source` = `manual|default_component|default_team|self_assign|template`), `issue.label_added`, `issue.component_added`, `subscriber.added` (reason `creator|assignee|rule|manual`), `issue_relation.created`, `attachment.created` (comments unit schema), `issue.triage_entered` when the status category is triage, `issue.security_level_changed` only for explicit level set via Assign |
| Patch | one fine-grained event per changed field (names in catalogue 3.1), `issue.status_changed` then derived `issue.completed|issue.canceled|issue.reopened`, `issue.updated` rollup (outbox only, built at commit, `changed[]`, `updated_from{}`) |
| Archive/unarchive | `issue.archived` (reason `manual|bulk`), `issue.unarchived` |
| Delete/restore/purge | `issue.deleted` (`purge_after`, `mode=trash`), `issue.restored`; purge job emits `issue.purged` (06 tick) |
| Move | `issue.moved` (+ `issue.label_removed`, `issue.component_removed`, `issue.cycle_changed reason=move` for cleared items; `issue.status_changed via=...` only if mapped status differs and is not already described by `mapped_status_id`: **not emitted**, `issue.moved.mapped_status_id` covers it) |
| Type change | `issue.type_changed` (`workflow_changed`, `status_mapping`) |
| Clone | `issue.created` (with `source=clone`) for the copy and for each copied sub-issue, then `issue.cloned {source_issue_id, new_issue_id, options, skipped}` (one per request; `issue.converted` is emitted by F10-U45; the operation `convertIssueToProject`, `POST /v1/issues/{ref}/convert-to-project`, is owned by `issues.yaml` and returns `{project, moved_issue_ids[], closed_issue, change_group_id}`, owner answer Dec 15 2026) |
| Duplicate | `issue_relation.created`, `issue.duplicate_marked`, `issue.status_changed via=duplicate`, `issue.canceled reason=duplicate`, `issue.resolution_changed`, `subscriber.added reason=duplicate_merge` |
| Merge | `issue.merged` (target and source rows share group), `subscriber.added`/`removed` as needed; undo: `issue.merge_undone` |
| Undo | inverse events with `origin = {type: "undo", ref_id: change_group_id}`, `origin_tag='undo'`, new chain; `issue.undo_applied` |
| Batch | `issue.batch_applied` (payload per catalogue: `batch_id, op, requested, succeeded, failed, results_ref`) + all per-issue events |
| Templates | `issue_template.created|updated|deleted` (`audit_log`) |
| Labels/components/types | `label.created|updated|archived|deleted`, `component.*`, `issue_type.created|updated|archived` (`audit_log`) |
| Security | via S1: `issue.security_level_changed`, `subscriber.removed reason=access_lost` |

`issue_events` columns: `type`, `payload` (extras top level + `ctx` + `snapshot` for created/moved/deleted), `updated_from`, `actor_type`, `actor_id`, `on_behalf_of_user_id`, `origin`, `origin_tag`, `chain_id`, `chain_depth`, `source`, `change_group_id`, `request_id`, `seq`, `sync_id`, `team_id`, `visibility` (customer subset per catalogue Vis), `subject_type/subject_id` for relation/label/component/subscriber events. The `ctx` block (02 3.24) is always filled with the **post-change** state except `issue.deleted`/`issue.moved` which carry both through `updated_from`.

### 5.2 Consumed
None synchronously. F04 consumes `config_version.published` (invalidate type/template caches), `team.key_changed` (alias cache), `status.deleted` plan completion (re-run `issues.recompute_status_category`, owned by 02 job), `customer.visibility_changed` (visibility recompute is the `visibility` consumer, not F04), `issue.completed`-driven cascade is a rule (06).

### 5.3 Notifications, webhooks, realtime
- Notifications derive from events (catalogue 4.2): `assignment` (assignee_added/removed), `mention` (from description via `added_mention_user_ids`, the comments unit supplies the diff; F04 passes it in `issue.created`/`issue.content_changed`), `status_change` (subscribers), `ticket_status` (customer audience). F04 writes no notification rows.
- Webhooks: `Issue/create` (created, restored), `Issue/update` (rollup), `Issue/remove` (deleted). Events whose `ctx.security_level_id` is non-null follow S1 S-11 (suppressed without `include_restricted`); every event that embeds or references an issue carries the strictest level of the referenced issues in `ctx` (reference closure, F19 RULE-13).
- Realtime: `change_log` row per changed entity (`issue`, plus `issue_assignee`, `issue_label`, `issue_relation`, `issue_subscriber` as packets) with the transaction's `sync_id`; deleting or restricting an issue emits `access_revoked` tombstones so clients purge local copies (ADR-012).

## 6. Permissions and visibility

Only existing atoms are used except `issue.clone` (batch 33 proposal, `catalogs/addenda/M01-permissions.md`). Verified against `catalogs/permissions.md`.

| Operation | Atoms (all must pass) | Scope notes |
|---|---|---|
| Create | `issue.create` (workspace/team/project/issue_type scopes); `field.<key>.edit` for each non-default field supplied (builtin field keys: `title`, `description`, `priority`, `assignees`, `labels`, `components`, `project`, `cycle`, `milestone`, `estimate`, `due_date`, `start_date`, custom ids); `label.assign` per label; `security.level.assign` if level given; `issue.visibility.customer.set` if `visibility` differs from the type default; `issue.template.read` for template use; `issue.relation.manage` for `relations[]`; `issue.subscriber.manage` for `subscriber_ids` other than self | customers: `issue.create` plus `customer_editable` fields only |
| Read | `issue.read` + predicates L1, L1b, L2 (customer predicate), L3 | 404 when invisible |
| Patch | `issue.update`; status: `issue.transition` + dynamic `workflow.transition.<from>.<to>` (F06) or `issue.reopen` (customer path); type: `issue.type.change`; team: `issue.move_team` (+ `issue.create` on target team); assignees: `field.assignees.edit`, self claim `issue.assign.self`; labels: `label.assign` (+ label-scope); parent: `issue.update` + `field.parent.edit`; level: `security.level.assign` | each field also needs `field.<key>.edit` (03) |
| Archive / Delete / Restore / Purge | `issue.archive` / `issue.delete` / `issue.restore` / `issue.purge` | defaults per 02 invariant 34: archive for all editors, delete Dev lead+Admin+Owner, purge Admin+Owner |
| Relations | `issue.relation.manage` (+ read on both sides, 404 otherwise) | |
| Clone (Make a copy) | `issue.clone` + `issue.read` (source) + `issue.create` (target scope) + the per-field atoms of create for each copied field; `comment.read.internal` to copy internal comments; `attachment.read` to reference files (batch 33 proposal) | catalogue addendum `M01-permissions.md` |
| Subscribers | `issue.subscribe`, `issue.subscriber.manage` | customers only on visible issues |
| Merge | `issue.merge` (entitlement `service_desk`); cross-level needs `security.level.assign` | |
| Batch | `issue.bulk_update` + the atom of each per-item change, re-checked per item | |
| Drafts | `me.drafts.manage`; promote needs `issue.create` | RLS adds `user_id = app.user_id` |
| Templates | `issue.template.read` (use, incl. personal), `issue.template.manage` (shared); personal templates managed by owner without atom | |
| Labels / components / types | `label.*`, `component.*`, `issue_type.read|manage` | system labels `label.system.manage` |
| Similar, create-context | `issue.create`; `field.config.read` | similar results pass the full read predicate |

**Derived-values rule (D-08, A2/A3/A5/A8/A17; binding for every F04 response and every consumer of F04):** any value derived from other rows (relation lists, `moved_to`, counts, group counts, sub-issue totals, search suggestions, ambiguity candidates, template `payload` ids, undo diffs, event `changed[]`, resolver hints) is computed **with the viewer's predicate or omitted**; there are no placeholders (`restricted: true` and similar are removed), no "N hidden" counters, and no response differs in shape, size class or latency between "hidden" and "does not exist". Filters, sorts and search hops are validated against the viewer's field registry and join only visible rows. **Narrowing** (a change that makes an issue less visible: security level, customer visibility, hide label, team privacy) completes in the **originating transaction** up to the cascade cap (200 descendants or links); above the cap the issue is **hidden from everyone but its owners until the job `issues.narrow_cascade` completes** (fail closed), never visible-while-pending. **Owners** here means the owners of the issue's security level (S1 `security_level_owners`) for security-level narrowing, and workspace and team admins for customer-visibility and hide-label narrowing (see `features/S1-issue-security-levels.md`).

**One visibility rule (R2-X1, also in conventions section 12 and ADR-008):** every derived value, join, filter hop, count, placeholder and replayed body uses the viewer's predicate, or it is not returned. A reference the viewer cannot resolve answers exactly like one that does not exist. Checks may read all rows; responses carry only what the viewer may see. Consequences in F04: aggregates are viewer-computed and not filterable (4.1), cascades and graph checks answer a generic `409` (RULE-26, 32), every reference passes `visible.Resolve` first (4.5), a replay re-reads under the caller's predicate (RULE-23), and the database backstop (F04-U36) fails closed on an unset context.

Visibility rules enforced in F04 code (not only SQL): (1) every read path passes through `authz.SQL`/`SQLChild` (no raw `FROM issues` outside `internal/issues/repo` helpers; a lint rule `no-bare-issues-select` greps for it); (2) customers never see internal assignees/labels/components/estimates/custom keys not `customer_visible`; (3) the `internal` projection of events never leaves to customers; (4) restricted issues return 404 on every endpoint including `relations`, `similar`, `batch` (item error `not_found`) and are omitted, never shown as placeholders, in relation lists and counts; (5) writes to children of an invisible issue return 404.

Audit level: `log` for create/update/archive/delete/restore/move/merge/relation/bulk; `security` for purge, gate override (F06 writes), level changes (S1); `none` for reads and subscribe.

## 7. Business rules and edge cases

Each rule is testable; test IDs `ISS-n`. i18n keys are in 9.8.

**Keys and counters**
- RULE-1: Key = `teams.key || '-' || number`. `number` is allocated from `team_counters` in the create transaction, as late as possible (just before the insert, after validation and the gate dry-run, R2-O2). **Numbers are unique and increasing; a rolled-back create may leave a gap.** Numbers are never reused, including after delete/purge/move. Test: 50 concurrent creates in one team produce 50 distinct numbers.
- RULE-2: First issue of a team calls `teams.lock_key(team_id)` in the same tx; later key changes write `team_key_aliases` (01) and keep resolving. **D-08:** retired keys, including the live key of a purged team, stay **reserved forever** (F03, `team_key_aliases.reserved_only`); no team can take them.
- RULE-3: Resolution order for `ref`: UUID, then `^[A-Za-z][A-Za-z0-9]*-\d+$` parsed case-insensitively: (1) `teams.key` + `unique(team_id, number)`; (2) `external_refs(kind='old_key')` (moves); (3) `team_key_aliases` (renamed team key) -> team -> number. Response carries `canonical_identifier` and `moved_to`. **The resolver is actor-aware (`keys.Resolve(ctx, tx, actor, ref)`, D-08):** a resolved issue the actor cannot see answers like an unknown key, and `moved_to` is returned only when the target is visible. Case-insensitive; `enc12` also matches in quick search (views unit), not in the API.
- RULE-4: Moving to another team allocates a new number from the target counter, writes `external_refs(kind='old_key', external_id='DQ-5', entity_id=issue)` (newest alias wins on a reused key), and the old key resolves forever.

**Types and hierarchy**
- RULE-5: Type must be enabled in the team (`team_issue_types`) and not archived; else `validation_failed not_enabled_in_team`. Default type = the team's first enabled type flagged default; for customer create the type must be customer-creatable (02 `default_customer_visible`/service desk config).
- RULE-6: Parent allowed iff `(parent.type, child.type)` in `issue_type_rules` and `child.level <= parent.level`; no cycle (ancestor walk, limit 10); `depth = parent.depth+1 <= issues.max_sub_issue_depth` (5); top-level requires `allow_top_level`. **Same team (batch 27, ADR-015 R7): `parent.team_id = child.team_id`; violation `parent_cross_team`.** Violations: `parent_not_allowed`, `cycle_in_hierarchy`, `depth_exceeded`, `parent_cross_team`. Same-type nesting allowed within depth. An issue has at most one epic (its `parent_id` of type epic) and one project; when it gets an epic parent and has no project the epic's project is copied once (R3). Epic type is off per team by default (R4). Unit F04-U42.
- RULE-7: Changing type requires a mapped status when the workflow differs (`status_mapping.status_id` or `ProposeStatusMapping` default: same `system_key`, else same category default); children whose rule pair becomes illegal block the change (`parent_not_allowed` listing only the child ids the actor can see; if a blocking child is invisible the answer is a generic `409 conflict`).
- RULE-8: Type archive is allowed only when no enabled `team_issue_types` row references it and no `issue_type_rules` need it; existing issues keep the type. Hard delete forbidden while referenced.
- RULE-9: Rule edits (`PUT /issue-types/{id}/rules`) that would orphan existing parent-child pairs are accepted (existing links stay) but flagged `warnings[]`; new links obey the new rules.

**Status, resolution, dates, estimates**
- RULE-10: Initial status = given `status_id` (must belong to the (team,type) workflow) else workflow default (`is_default`). If its category is `triage`, set `triage_state='pending'`, `triage_entered_at=now()` and emit `issue.triage_entered(reason=created|intake)`. Customer/portal/email creates use the team's intake default (05 passes `status_id` explicitly).
- RULE-11: `due_date >= start_date` when both set (`date_order`). Dates are plain dates; "overdue" is computed in the workspace timezone (03 regional). Past due dates are allowed. Sub-issue due dates after the parent's are allowed (no rule).
- RULE-12: Estimates by `estimates.scale` (W,T setting): `none` = estimate fields rejected (`estimate_not_allowed`); `points` any `>=0`, step 0.5, max 1000; `fibonacci` in {0,1,2,3,5,8,13,21}; `tshirt` in {1,2,3,4,5} (XS..XL); `hours` `>=0` step 0.25 max 9999 stored in `estimate_points`. `original_estimate_s`/`remaining_estimate_s` need entitlement `time_tracking`; `remaining_estimate_s` defaults to `original_estimate_s` on create unless given.
- RULE-13: Entering `completed` sets `completed_at`, clears it on reopen; same for canceled; `started_at` set on first `started` entry (DB trigger `issues_status_guard`); F04 does not set them by hand.

**Assignees, labels, components, subscribers**
- RULE-14: Assignees must be active internal members (`assignee_not_internal` otherwise); max 20; exactly one primary when any assignee exists (first is primary; removing the primary promotes the oldest); `issues.assignee_id` is written only by trigger. Default assignee (when none supplied): component default (first component with a default, by position), else team/project role default from 03 `Defaults`, else the user's `auto_assign_on_create` preference (assign to creator). Gate-safe: a default is dropped (`warnings default_assignee_skipped`) if the default user lacks `issue.read` on the issue. **D-08/A7 (batch 15):** every id in `assignee_ids` is validated through the actor's visibility of members (an id that is not a visible active member answers `unknown_reference` with the same message as a nonexistent id); a customer actor cannot set assignees at all (RULE-18).
- RULE-15: Labels: team-scoped label must equal issue team; group labels not assignable; archived labels rejected (importer path may reuse); applying the hide-from-customers label needs `label.assign` with label scope and triggers visibility recompute (event payload `is_hide_label`). Components must belong to the issue team.
- RULE-16: Subscribers auto-added: creator (`creator`), assignees (`assignee`), mentioned users from description (`mention`); a user with state `unsubscribed` is never re-added automatically. Customer subscribers only if the issue passes their predicate; users failing L1/L1b are rejected 404. **A7 (batch 15):** `subscriber_ids` supplied by a client are checked like assignees (visible members only); a mention in the description subscribes only users who can see the issue, and never leaks, through an error, that a mentioned user cannot see it (the mention is simply not subscribed).

**Customer and service desk**
- RULE-17: Staff-created issue visibility default = `issue_types.default_customer_visible` (`customer_shared`/`internal`); `service_desk.default_visibility` setting overrides only when the type has no explicit true; toggling later needs `issue.visibility.customer.set`.
- RULE-18: Customer actor: `reporter_id = actor`, `created_by_id = actor`, `created_by_type='user'`, `visibility='customer_shared'`, `customer_id = membership.customer_id` (stub with NULL org allowed, S8), `channel='web'`, `source='portal'`; any internal field supplied is rejected `field_not_writable` (not silently dropped); invariant 26 (reporter org must equal `customer_id` when both set). **A7 (batch 15):** attachment `file_id`s must belong to the actor's workspace and to the actor (or be readable by them); links use the scheme allow-list of 4.2.
- RULE-19: Staff may set `customer_id`/`reporter_id`/`requester_contact_id`; changing `customer_id` emits `issue.customer_changed` and may flip visibility (`issue.visibility_changed cause=customer_changed`).

**Origin and import**
- RULE-20: Public API and UI always create `origin='native'`; `origin`, `origin_source`, `imported_at`, `import_job_id` are writable only through `BulkWriter` (actor types `import`, `sync`). Imported issues get `external_refs(kind='origin')` and, when the workspace "Migrated" label is on (label not archived), the system label `migrated` (`issue_labels.created_by_type='import'`); native issues never get it; synced issues keep it while linked. Imports/sync create no customer-visibility events and send no notifications (invariant 20: `source in (import, sync)`).

**Gates, concurrency, idempotency**
- RULE-21: Gates and field requirements run **inside** the transaction, after all writes of the request and before event/outbox writes; failure rolls back everything (including the allocated number) and returns 422. A PATCH that supplies the missing fields and the status change together passes (`GateInput.Patch`). `gate.override` holders may pass `gate_override.reason`; the override is audited by F06.
- RULE-22: Every user edit sends `expected_version`; mismatch `409` with the current object. `version` bumps on scalar changes only; a rich-text save bumps `content_version` (R2-O1) and never invalidates a scalar edit. `expected_version` is required on PATCH and may be omitted only when the body consists solely of `add_*` and `remove_*` arrays (commutative); it is ignored for those arrays unless also present.
- RULE-23: **Idempotency.**
  - `Idempotency-Key` (length 1..255) is honoured 24 h on POST/PATCH/batch; scope = workspace + credential + method + route template (D-01); the same key with a different request hash returns `409 idempotency_key_reuse`.
  - **One idempotency key per logical mutation (batch 17 D2).** A network retry resends the same key; a changed body (for example a gate-failed retry that adds fields) is a new mutation and gets a new key.
  - The request hash is sha256 over method, route template, path parameters and the RFC 8785 JCS form of the JSON body; headers are excluded; absent and `null` differ. JCS applicability to rich-text `json` fields is UNVERIFIED; the fallback is the raw body bytes after the size cap (documented cost: whitespace changes defeat the replay).
  - A replay stores only `{status, issue id, last_sync_id, change_group_id, etag}`. The server **re-reads the issue through the current read path under the caller's predicate**: an issue deleted or narrowed since answers `404`, never the old body. Reveal-once responses are never stored (D-01).
  - `client_id` on create is a second, independent token (4.2, D-07). The header is optional for single writes and **required for batch** (conventions section 6, F04-U14).
- RULE-24: Plan limit: Free plan stops creation at `issues_max` (250 live + archived, excluding trash) with 402; sub-issue rows count; the importer private path is exempt only when the plan allows import (06).

**Archive / delete / restore / undo**
- RULE-25: Archive hides from default queries (`include_archived=true` shows), keeps relations; archived issues are read-only except unarchive/delete. Auto-archive of closed issues is a 06 scheduler job calling `Archive` with `reason=auto_closed`.
- RULE-26: Delete moves to trash (`deleted_at`); **sub-issues are kept by default** (D-F04-7 answered): `children` defaults to `detach` on every client (API, UI, bulk, rules) and cascade is strictly opt-in (`children=cascade`, requires `issue.delete` on every descendant: if a **visible** descendant lacks it the answer is `403` listing only those visible ids; if **any** descendant is invisible to the actor the answer is a generic `409 conflict` with no ids and no counts (R2-S3); a user who must delete such a tree asks a holder of `security.override`; a parent delete never silently removes children). With `children=detach` each child gets `parent_id` set to null (`issue.parent_changed` per child); with `children=cascade` the descendants are deleted too (inline up to 500, else job `issues.delete_cascade`). Relations stay in storage, and a deleted counterpart is **omitted** from relation lists (no placeholder, D-08); SLA `Stop`; subscribers kept. Trash retention `issues.trash_retention_days` (30); `issue.restore` restores the issue and (if `children=cascade` was used) its cascade set recorded in the undo entry or marker `deleted_with_group_id` in the event payload (restore within retention restores the whole change group). Purge (`purge=true` or job) is irreversible and needs `issue.purge`.
- RULE-27: Undo toast: operations with `undoable` create `issue_undo_entries` (24 h, `issues.undo_window_hours`); only the actor (or an admin) may undo; the actor must still hold the atom; if `issues.version` differs from the version right after the original write, answer 409 with a diff. Undo of a move restores `(team_id, number)` (number reserved because never reused) and removes the new alias; undo of delete restores in place.
- RULE-28: Restore of an issue whose team was archived/deleted, or whose type was archived, fails `409 conflict code=parent_container_gone` with a hint to choose a team (`move` flow).

**Duplicate, merge, move, relations**
- RULE-29: `workflow.duplicate_behavior`: `move_and_link` creates the `duplicate` relation, sets status to the workflow's duplicate target (`statuses.is_duplicate_target`), sets resolution `system_key='duplicate'`, copies subscribers to the original (source `duplicate_merge`, setting-controlled); `link_only` only the relation; `off` hides the action (API returns `409 conflict code=duplicate_disabled`). One `duplicate` row per issue; original must not itself be a duplicate (chain depth 1: marking A as duplicate of B where B is a duplicate of C re-points to C and says so in the response `warnings`). Relation to an invisible issue is 404.
- RULE-30: Merge (service desk): atomic with 05 `MergeHook`; refuse self, refuse already merged-from (`partial unique undone_at is null`), refuse across security levels unless `security.level.assign` (`409 security_level_mismatch`); `undo_until` 24 h; merged source stays readable with `merged_into_issue_id` redirect banner; undo 409 if source or target changed after the merge. **D-17 (batch 15):** additionally refuse a merge across **customers** (`customer_id` differs) unless the actor also holds the **existing** atom `customer.merge` (no new atom is invented; atoms stay 438) with `409 customer_mismatch`, and refuse when the actor cannot see both issues (404); the 05 `MergeHook` receives the same check as a precondition.
- RULE-31: Move: target team must enable the issue type (else `issue_type_id` required, else `not_enabled_in_team`); status mapped by `workflow.ProposeStatusMapping` (system_key, then category); team-scoped labels and components removed (recorded in undo entry and event), `cycle_id` cleared, project kept if the project is workspace-wide (04), milestone kept iff project kept; assignees who are not members of the target team (private team) are kept (membership is not required to be assigned) unless the target team is private and the assignee cannot see it, then removed with `issue.assignee_removed reason=member_removed` (D-F04-6); **sub-issues move with the issue (batch 27, ADR-015 R8: `include_sub_issues` defaults to true; above 250 descendants a job); a moved issue whose parent stays behind has `parent_id` cleared (`cleared.parent_id`)** (the older rule that sub-issues stay behind and keep a cross-team parent link is replaced); customer visibility unchanged; SLA recomputed against the target team's policy (`sla.Recompute`).
- RULE-32: Relations: `blocks` cycles refused (`validation_failed code=relation_cycle`, graph walk limit 200 nodes, then a generic `409 conflict` with no detail; the checks may read all rows, the response carries only what the viewer may see, R2-S3); `relates` stored once with `issue_id < related_issue_id`; API accepts either direction and normalises; inverse types derived (`blocked_by`, `duplicates`). Max 100 relations per issue.

**Drafts and templates**
- RULE-33: One active draft per `(user_id, instance_id)`; `PUT` is last-write-wins; payload max 256 KB; expires 30 days after last update; deleted in the create tx when `draft_id` is sent; restricted fields (`security_level_id`) stored only if the user has the atom; no attachment bytes (only `file_id`s of already-uploaded files, orphan reaper handles abandoned uploads).
- RULE-34: Template application is a one-time copy on the client and on the server (`template_id` fills only fields that are **absent** in the request); a template containing a value the actor may not set (`security_level_id`, internal fields for customers) is skipped for that field with `warnings template_field_ignored`; `title_template` placeholders `{{date}}` (workspace timezone, `YYYY-MM-DD`) and `{{user}}` (display name) only. Default template for (team, type) is preselected when the type changes and the title/description are still empty (never overwrites typed text). Bug templates are ordinary templates with the Bug type; their custom-field presets use field ids and are validated against current field config at save and apply time (stale ids skipped with warning).
- RULE-35: Archiving a template that is `team_issue_types.default_template_id` is allowed (reported); unique default per (team,type,owner null).

**Isolation and misc**
- RULE-36: All reads and writes carry `app.workspace_id`; cross-tenant ids in any field are indistinguishable from non-existent (`validation_failed ... not_found` per field code `unknown_reference`), never "belongs to another workspace". **D-07:** the primary key is never client-supplied, so there is no `id_in_use`; `client_id` collisions answer a generic 409 (4.2); every lookup of a client token runs inside the RLS transaction. `issues.id` is the table primary key and is globally unique.
- RULE-37: Title is trimmed, internal whitespace preserved, control characters stripped, `title_text` generated by DB; titles are plain text (no HTML interpretation; UI escapes). Rich text goes only through `richtext.Normalize` (whitelisted nodes, size <= 1 MiB text).
- RULE-38: Rows per request: max 50 labels, 20 components, 20 assignees, 20 sub-issue rows (setting), 50 attachments, 20 relations, 50 checklist rows; `custom` < 64 KB.
- RULE-39: Sub-issue creation inside create is all-or-nothing; a failing child (hierarchy, gate for its initial status) fails the whole request and reports `fields[].path = "sub_issues[2].title"`.
- RULE-40: Rich-text fields (`description`, `acceptance_criteria`, `resolution_notes`) have two conflict keys by design (F05 D-F05-1): scalar fields use `expected_version`, each rich-text field uses its own `expected_etag` (hex(sha256(canonical))[:16], F05 section 2.2). PATCH accepts `description: {json, expected_etag}` (etag required on update, ignored on create) and delegates to F05 `issuecontent.Put` inside the same transaction; `version` is bumped once per request only if scalar fields changed, and `content_version` once if rich text changed (R2-O1). A content-only save (F05 `PUT /v1/issues/{ref}/content`) neither sends nor checks `expected_version`, bumps `content_version` only, and therefore never invalidates a concurrent scalar edit; the F05 response carries both versions.
- RULE-41: Batch ordering and result order equal request order; duplicates in `issue_ids` collapse; each result is independent for 403/404/409/422; atomicity is per chunk of 50 and the idempotency claim records committed chunks (4.7); the aggregate cap is 250 ids.

## 8. Backend design

### 8.1 Package layout (`internal/issues/`, one handler per file <= ~80 lines; services <= ~200 lines; repos only SQL)
```
internal/issues/
  module.go                 wiring: routes, ports, jobs registration
  ports.go                  interfaces consumed (section 2.1) + mocks in ports_mock.go
  service.go                Service interface (2.2)
  keys/resolve.go           ref -> IssueRef (UUID, key, old_key, alias)
  keys/counter.go           team_counters allocation, lock_key
  handlers/
    issue_create.go  issue_get.go  issue_list.go  issue_query.go  issue_patch.go
    issue_archive.go issue_unarchive.go issue_delete.go issue_restore.go issue_move.go
    issue_subissues.go  issue_assignees_put.go  issue_claim.go
    relation_list.go relation_create.go relation_delete.go
    duplicate_of.go  merge.go  merge_undo.go
    subscribers_list.go subscribers_add.go subscribers_me.go subscribers_remove.go
    batch_update.go  undo.go  similar.go  create_context.go  filter_schema.go
    drafts_list.go drafts_put.go drafts_delete.go
    templates_list.go templates_create.go templates_update.go templates_delete.go
    labels_*.go  components_*.go  issue_types_*.go
  create/
    plan.go            builds CreatePlan from request (defaults, template, resolution of refs)
    validate.go        hierarchy, scope, estimates (non-field-config rules)
    write.go           inserts issue + children in one tx
    subissues.go       block-allocated children
    gates.go           gate call + failure mapping
  update/
    diff.go            Patch -> []FieldChange (typed)
    apply_*.go         one file per field group (status, assignees, labels, dates, estimates, parent, type, custom)
    events.go          FieldChange -> issue_events rows
  lifecycle/ archive.go delete.go restore.go purge.go move.go undo.go duplicate.go merge.go
  relations/ service.go cycle.go
  subscribers/ service.go autosub.go
  drafts/ service.go  templates/ service.go apply.go
  similar/ provider.go text_provider.go  (vector_provider.go Phase 4)
  events/ writer.go envelope.go ctx.go snapshot.go
  types/ service.go rules.go
  labels/ components/ service.go
  filterfields/ fields.go registry.go
  repo/ issues.go assignees.go labels.go ... (pgx, sqlc-style)
  jobs/ purge_trash.go expire_drafts.go expire_undo.go delete_cascade.go
  testdata/ fixtures.sql, golden/*.json
```

### 8.2 Create algorithm (pseudocode)
```text
Create(actor, in, opt):
  idem := idempotency.Begin(cred, key)                       // scope workspace+credential+route; replay -> ids only, re-read under the caller's predicate (RULE-23)
  tx := db.WithTx(workspace, actor)                          // GUCs, RLS
  if in.client_id != nil: if existing := repo.byClientID(tx, actor, in.client_id) { return sameOrGeneric409(existing, in) }   // inside the RLS tx (D-07)
  refs := visible.Resolve(actor, in.Refs())                  // R2-S3: any id the actor cannot see => unknown_reference (same message, status, size)
  team := keys.TeamByRef(in.team_id)                         // 404-equivalent if invisible
  authz.Can(actor, issue.create, Scope{team, type, project})
  entitlements.check(issues_max)                             // 402
  type := types.resolve(team, in.type) ; require enabled
  wf := workflow.ResolveWorkflow(team, type)
  cfg := fieldcfg.Effective(team, type); ac := fieldcfg.ForActor(cfg, actor, issue=nil)
  in = templates.Apply(in, ac)                               // fills only absent fields
  def := fieldcfg.Defaults(ac, in)                             // status, priority, assignees, visibility, role defaults
  plan := create.BuildPlan(in, def, wf, actor)               // pure; resolves components default assignee
  errs := validate.Structure(plan) ++ fieldcfg.Missing(create, plan)   // requirement checks; mismatch codes only for resolved refs
  if errs != nil { return 422 validation_failed }
  dry := workflow.CheckChange(tx, ChangeInput{Create: true, DryRun: true, After: plan.State()})   // gate dry-run before the number is taken
  if !dry.Allowed { return 422 gate_failed }
  first := keys.Allocate(team, 1 + len(subIssues))           // R2-O2: as late as possible; team_counters row lock; a failed later step may leave a gap
  level, warn := security.DefaultFor(plan) | explicit(authz security.level.assign)
  issue := repo.insertIssue(plan, number=first, security_level_id=level)   // triggers: status guard, parent guard, counters
  repo.insertAssignees/labels/components/relations/subscribers/attachments/checklist
  for each sub in plan.SubIssues: repo.insertIssue(child, parent=issue)    // inherits level via DefaultFor
  dec := workflow.CheckChange(tx, ChangeInput{Create: true, After: state(issue), ToStatusID: issue.status_id, Via: "ui|api|..."})
     for each child as well (its own initial status)
  if !dec.Allowed { return 422 gate_failed (Failures) | 403 transition_acl | 422 validation_failed }                  // rollback
  sla.Recompute(issue) ; (children)
  security.Assign(...) if explicit level (cascade)
  drafts.Delete(in.draft_id)
  sync := platform.NextSyncID(ctx, tx, ws, 1)                // LAST statement before commit (conventions section 10, D-11)
  events.Write(tx, sync, changeGroup, [...])                 // issue_events + outbox + change_log use the id allocated above
  commit
  return issue, warnings, last_sync_id
```
Transaction boundaries: one transaction per request; two cross-request locks are held to commit, the team counter row and (taken last) the workspace `workspace_sync` row; lock order is always **team counter first, `NextSyncID` last** (`data-model/02` 3.1: config publish, status `FOR KEY SHARE`, `team_counters`, issue rows, other rows, epochs, `NextSyncID`; `audit.write` before it; user-private changes use the per-user cursor and take no workspace counter; the audit chain is sealed by the async sealer, never on the request path). **Counter-only updates** (`issue_stats` and `issue_support` writes such as comment counts, SLA state, demand figures, `last_*_reply_at`) allocate **no `sync_id`**; `sla_*`, `demand_*` and the counters live on the side tables `issue_support` and `issue_stats` (`data-model/02` 3.6a, 3.6b), API field names unchanged. The counter row is locked only from the allocation to commit, after validation and the gate dry-run, so a failed gate wastes a number instead of serialising writers. S8 R2 numbers apply to the sync row (conventions section 10). Batch chunks of 50 follow the same order per chunk. Outbox relay kicks after commit; a scheduled drain (every minute) sends rows still pending, so a frozen Lambda loses only the kick, never the row. No external calls inside the tx.

### 8.3 Update algorithm
```text
Patch(ref, in):
  issue := repo.lockForUpdate(ref)                           // SELECT ... FOR UPDATE with L1/L1b/L2 fragments => 404
  if in.expected_version == nil && !in.OnlyAddRemoveArrays() { 422 validation_failed required }   // 4.4, RULE-22
  if in.expected_version != nil && issue.version != *in.expected_version { 409 with current }
  changes := update.Diff(issue, in)                          // typed FieldChange list; empty => 200 no-op, no event
  for ch in changes: authz.Can(atom(ch)) ; validate.Structure(ch)
  apply field groups in fixed order: type -> team(move) -> parent -> status -> assignees -> labels -> components -> project/milestone/cycle -> dates -> estimates -> text -> custom -> security level (S1 Assign)
  if status changed: dec := workflow.CheckChange(Before, After=patched, NewComment=in.comment, Override=in.gate_override) ; !Allowed => 422/403
  sla.Recompute if priority/status/customer/type changed
  events.Write(one row per FieldChange) + rollup issue.updated(changed[], updated_from)
  if opt.Undoable: undo.Record(change_group)
```
Rich-text fields write `issue_text_versions` (coalescing rule 3.25) and `issue.content_changed`, and bump `content_version` (not `version`) via `issuecontent.Put`.

### 8.4 Hot SQL
```sql
-- key resolution (indexes: unique(team_id, number), teams unique(workspace_id,key), external_refs old_key unique, team_key_aliases unique)
SELECT i.id FROM teams t JOIN issues i ON i.team_id = t.id AND i.number = $2
WHERE t.workspace_id = $1 AND t.key = $3 AND <L1,L1b,L2 fragments for i>;
-- fallback 1: external_refs kind='old_key' AND external_id = upper($3)||'-'||$2
-- fallback 2: team_key_aliases(workspace_id,key) -> team_id, then as above

-- number allocation (single statement, row lock)
INSERT INTO team_counters(workspace_id, team_id) VALUES ($1,$2) ON CONFLICT DO NOTHING;
UPDATE team_counters SET next_number = next_number + $3, updated_at = now()
 WHERE team_id = $2 RETURNING next_number - $3 AS first;

-- primary assignee consistency is trigger-maintained; sub-issues list (index ix_issues_parent)
SELECT ... FROM issues i WHERE i.parent_id = $1 AND i.deleted_at IS NULL AND <L1,L1b,L2>
  AND (i.sort_key, i.id) > ($cursor_sort, $cursor_id) ORDER BY i.sort_key, i.id LIMIT $first;

-- similar issues (indexes ix_issues_title_trgm, ix_issues_search; threshold via SET LOCAL pg_trgm.similarity_threshold = 0.25)
WITH q AS (SELECT lower(btrim(regexp_replace($title,'\s+',' ','g'))) AS t,
                  websearch_to_tsquery('simple', $title) AS tsq)
SELECT i.id, i.team_id, i.number, i.title, i.status_id, i.status_category, i.updated_at,
       (0.6*similarity(i.title_text, q.t) + 0.4*least(ts_rank_cd(i.search, q.tsq), 1)) AS score
FROM issues i, q
WHERE i.workspace_id = $ws AND i.deleted_at IS NULL AND i.archived_at IS NULL
  AND ($include_closed OR i.status_category NOT IN ('completed','canceled'))
  AND i.id <> $exclude
  AND <L1,L1b,L2,L3 fragments for i>                       -- before ranking, never after
  AND (i.title_text % q.t OR i.search @@ q.tsq)
ORDER BY score DESC, i.updated_at DESC LIMIT $limit;
-- team_id boost: +0.1 when i.team_id = $team applied in the SELECT expression, not in WHERE.

-- batch lock (deadlock-free)
SELECT id, version FROM issues WHERE id = ANY($ids) AND <fragments> ORDER BY id FOR UPDATE;

-- trash purge job (index ix_issues_trash), 500 per statement
SELECT id FROM issues WHERE deleted_at < now() - ($days || ' days')::interval AND workspace_id = $ws ORDER BY deleted_at LIMIT 500;
```
Candidate cap: similar query adds `LIMIT 200` inside a CTE before scoring for workspaces over 1M issues (guards trigram on huge needles); verified by the performance test.

### 8.5 Events, sync and outbox writer (`events/writer.go`)
`Writer.Begin(tx, ws, actor, origin)` allocates one `change_group_id`, a `chain_id` (fresh for human/API; inherited from `Actor.Chain` for machine actors with `chain_depth+1`) and returns a collector; `Add(type, issueRef, payload, updatedFrom, vis, subject)` appends rows with increasing `seq`; `Flush` bulk-inserts `issue_events` (COPY for >20 rows), inserts `outbox` rows and `change_log` rows, builds the `issue.updated` rollup per issue (outbox only). Customer-visible subset flagged per catalogue Vis profile at write time. **`sync_id` (D-11, conventions section 10):** `Flush` calls `platform.NextSyncID(ctx, tx, ws, 1)` as the **last statement** before commit, once per request or per batch chunk, and stamps the collected rows with it, so the counter row lock is held for the shortest time. **Relay:** the outbox relay is kicked after commit; a scheduled drain (every minute) sends rows still pending.

### 8.6 Jobs (registered here, kinds are 02's)
`issues.purge_trash` (daily), `issues.expire_undo` (hourly, also closes merge windows), `issues.expire_drafts` (daily), `issues.delete_cascade` (on demand; request in 3.1), `issues.reconcile_rollups` (02), `issues.recompute_status_category` (02), `issues.narrow_cascade` (on demand; resumes a narrowing above the 200 cap, section 6). Each job sets `app.actor_type='system'`, `app.security_override='on'` explicitly (D-issues-14).

### 8.7 Similar-issues provider
`SimilarProvider` interface: `Search(ctx, tx, q) ([]Hit, error)`; `text_provider` (above SQL) is the launch implementation; `vector_provider` (Phase 4) queries `embeddings` joined to `issues` with the same predicate and is selected by workspace setting `ai.duplicate_detection`. The endpoint returns `provider` so the UI can label hits.

## 9. UI design

Feature folder `src/features/issue-create/`. One `IssueComposer` core, four hosts. Page spec: `ui/issue-create.md` (all behaviours there stay binding; this section adds contracts).

### 9.1 Structure
```
src/features/issue-create/
  index.ts                         lazy entry (registers commands, routes, shortcuts)
  IssueComposer/
    IssueComposer.tsx              container (mode: 'modal'|'inline'|'subissue'|'customer')
    ComposerModal.tsx  ComposerInline.tsx  ComposerSubIssue.tsx  CustomerTicketPage.tsx
    TeamTypeBar.tsx  TemplatePicker.tsx  TitleField.tsx  DuplicateHints.tsx
    DescriptionField.tsx  TypeFields.tsx  PropertyChips.tsx  CustomerBlock.tsx
    AttachmentsDrop.tsx  SubIssueRows.tsx  RequiredBar.tsx  ComposerFooter.tsx
    DraftResume.tsx  GateDialog.tsx
  model/
    composerReducer.ts  (local form state, dirty flag, errors)   selectors.ts
    createConfigCache.ts  context key = teamId|typeId|fieldsEpoch
    draftSync.ts  similarQuery.ts  createMutation.ts  urlParams.ts  contextFromGroup.ts
  hooks/ useCreateContext.ts useDraft.ts useSimilar.ts useCreateIssue.ts useComposerKeys.ts
  i18n/en.json  (keys 9.8)
  __tests__/ __fixtures__/ (mock server handlers)
```

### 9.2 Hosts and props
```ts
type ComposerMode = 'modal' | 'inline' | 'subissue' | 'customer';
interface IssueComposerProps {
  mode: ComposerMode;
  instanceId: string;                       // UUIDv7, draft key
  initial?: Partial<IssueCreate>;           // from URL, template, group context, parent, selection
  context?: { groupBy?: 'status'|'assignee'|'project'|'cycle'|'priority'|'label'|'component';
              groupValue?: string; teamId?: string; parentId?: string; fromSelection?: ChecklistItem[] };
  onCreated(issue: Issue, opts: { createMore: boolean }): void;
  onClose(reason: 'created'|'cancel'|'esc'): void;
}
```
- **Modal** (`C`, `Alt+C`, New issue button, command menu): full layout from `ui/issue-create.md` section 2; sticky footer.
- **Inline quick add** (list group header, board column): single-row: type icon, title input, chips for context fields (status/assignee/project inherited from group per `contextFromGroup`), `Enter` creates, `Mod+Enter` opens the full modal pre-filled, `Esc` cancels; no draft; `Shift+Enter` creates and keeps adding.
- **Sub-issue add** (`Shift+O`, section button): inline rows under the Sub-issues section; each row title + optional assignee; Enter adds next row; parent context fixes team and allowed child types (`allowed_as_child_of`); creates via `POST /v1/issues` with `parent_id` per row (one request per Enter, optimistic); selection-to-sub-issues uses `sub_issues[]` atomically.
- **Customer ticket page** (`/new-ticket`, customer shell): simplified; fields limited to `customer_editable` for the chosen ticket type from create-context (server already filtered); attachments; no chips, no templates, no sub-issues, no security/estimate; success page shows `DQ-123` and link to My tickets.

### 9.3 States
| State | Behaviour |
|---|---|
| loading | modal opens instantly with local shell (team/type from last used); context from `createConfigCache` (IndexedDB, key by team+type+fields_epoch) so no spinner; first-ever load shows skeleton of fields only |
| empty | n/a; empty form is the normal state; empty teams list -> message "You have no team to create issues in" with link to request access |
| error (config) | context fetch fails: fall back to cached config if any; else minimal form (title, description, team) + banner "Some fields unavailable. Retry" |
| error (submit) | `validation_failed`: map `fields[].path` to inputs, focus first, form not cleared; `gate_failed`: `GateDialog` listing `missing[]` with inputs for the missing fields; confirm retries the same request atomically; a generic `409` on create: regenerate `client_id` once and retry as a new attempt; 402: upgrade message; 403: toast with explain link |
| forbidden | no `issue.create` for any team: New issue button hidden, `C` does nothing, direct URL shows forbidden state |
| offline | submit enqueues in the persisted mutation queue (ADR-012) with `Idempotency-Key` and `client_id` (the id map is persisted with the queue, F26 U52); the issue appears in lists with pending marker (`DQ-…` badge "queued"); similar hints disabled with tooltip; drafts local only; on reconnect replay; failure from replay shows actionable toast and re-opens the composer with the draft |
| submitting | footer button disabled with progress; modal stays open until the optimistic issue is inserted (< 1 frame), then closes (or resets when create-more) |

### 9.4 Sync store, local indexes, mutations
- Reads (entity slices): `issueTypes`, `teams`, `statuses`, `labels`, `components`, `users`, `templates`, `fieldConfigs` (effective, keyed by team+type), `drafts` (IndexedDB only), `recentTypeByTeam`.
- Local indexes used: labels by team, components by team, templates by (team,type), users by team membership (assignee picker), issues by team (similar hints fast path over the local copy, see 9.6).
- Create mutation (`useCreateIssue`) (D-07, batch 15): generate a UUID `client_id` (the key of the optimistic row in the local store); build the optimistic issue with `identifier = "<TEAMKEY>-…"`, `pending: true` and a **local temporary id = `client_id`**; insert into the `issues` slice and all matching local list indexes; enqueue the request with `client_id` in the body and an `Idempotency-Key` (a UUIDv7 per logical mutation, **never equal to the issue id**; a network retry resends the same key, a changed body gets a new key, batch 17 D2); on `201` the sync engine **re-keys the row through the client-id to server-id map** (ADR-012, F26 8.2.6: `idMap.set(client_id, issue.id)`, list indexes and open routes switch to the server id in one store transaction, so lists do not flicker), replaces `number/identifier/version/sort_key/status_category` from the server, clears `pending`, deletes the draft locally and on server; dependent queued mutations that name the temporary id are rewritten from the map before they are sent; on failure remove the optimistic row, restore the composer form from the draft, show the error mapping. Rollback never leaves a ghost row.
- Create-more: after success keep team, type, project, labels, assignees, cycle, priority; clear title, description, sub-issue rows, attachments; focus title.
- Draft sync: local write every change (debounced 150 ms, IndexedDB); server `PUT /v1/drafts/{id}` debounced 5 s after first edit and on blur/Esc; one draft per `instanceId`; closing with `Esc` or click-outside keeps it (toast "Draft saved. Resume with C or the command menu"); `DraftResume` lists drafts (title, team, age) ordered by `updated_at`; submit deletes both copies; 30-day expiry shown.
- Server fallbacks: create-context via RTK Query when not cached; similar via server (not synced) when the local fast path yields < 3 hits or the team is outside the local scope; labels/users picker search falls back to server for large workspaces.

### 9.5 Keyboard and commands (08-keyboard-shortcuts.md)
`C` open modal; `Alt+C` template picker first; `Mod+Enter` create; `Mod+Shift+Enter` create and keep going; `Esc` close (keeps draft; second `Esc` in a dirty form shows no extra confirm because the draft is kept); `Shift+O` sub-issue add (on issue) / sub-issues from selection; inside the modal single-key chips only when focus is not in a text field: `S` status, `A` assignee, `I` assign to me, `P` priority, `L` labels, `Shift+P` project, `Shift+C` cycle, `Shift+D` due, `Shift+E` estimate; `Shift+A` attach file; `Tab` order: team, type, template, title, description, type fields, chips, customer, attachments, sub-issues, footer. Command menu entries: "Create issue", "Create issue from template", "Create sub-issue", "Resume draft". Chords follow the global KeymapProvider and ignore keys from inputs unless marked.

### 9.6 Duplicate hints
Debounce 300 ms, title >= 3 chars (trimmed), aborts in-flight request on new input (AbortController), results cached by normalised title for 60 s; local fast path searches the in-memory team issues by trigram score in the worker first (instant), server result replaces/merges when it arrives; shows up to 5 with identifier, title, status chip; click opens peek on the right (does not close the composer); actions "Same issue" (links `relates` on create via `relations[]` or aborts creation after confirm of "Discard draft and open DQ-9?") and dismiss (hides hints for this title, remembered per draft). Never blocks creation (no confirmation, resolved question 2). `aria-live="polite"` region announces "N similar issues found". Hints respect server visibility (restricted issues never appear).

### 9.7 Create-by-URL
Route `/new?title=&team=&description=&assignee=&labels=&links=&type=&priority=&project=&due=&template=&parent=&source=`: parsed by `urlParams.ts` with a strict whitelist; `team` = key or id; `assignee` = `me` | email | id (resolved from local users, unknown ignored with note); `labels` comma names or ids (unknown names ignored, listed in a dismissible note); `links` comma-separated `https?://` URLs added as link attachments (max 10, scheme whitelist, never `javascript:`); `description` plain text/markdown (max 10 KB, converted by the editor, no raw HTML); `title` max 500. Opens the **modal** pre-filled (draft not saved until edited), never auto-submits (CSRF/phishing safe). Unknown or forbidden team shows team picker. Used by dashboard/commerce-api deep links. Rate: pure client route; no server round trip until create.

### 9.8 i18n keys (`issue_create.*`, namespace `issues`)
`issue_create.title`, `.new_issue`, `.new_ticket`, `.team`, `.type`, `.template`, `.template_none`, `.title_placeholder`, `.description_placeholder`, `.chips.status|priority|assignees|labels|project|cycle|milestone|due_date|start_date|estimate|components|parent|customer|requester|visibility|security_level`, `.more_fields`, `.required_marker`, `.required_list`, `.create`, `.create_more`, `.cancel`, `.creating`, `.created_toast` (with `{identifier}`), `.view_issue`, `.undo`, `.draft_saved`, `.draft_resume`, `.draft_expired`, `.draft_discard`, `.similar_found` (ICU plural), `.similar_same_issue`, `.similar_dismiss`, `.sub_issues_add`, `.sub_issue_placeholder`, `.sub_issues_limit` (`{max}`), `.attachments_drop`, `.attachment_too_large`, `.offline_queued`, `.gate.title`, `.gate.missing`, `.gate.retry`, `.gate.override_reason`, `.error.validation`, `.error.forbidden`, `.error.limit_reached`, `.error.not_enabled_in_team`, `.error.parent_not_allowed`, `.error.depth_exceeded`, `.error.status_not_in_workflow`, `.error.date_order`, `.error.estimate_not_allowed`, `.error.generic`, `.url.ignored_labels`, `.url.unknown_assignee`, `.customer.success`, `.customer.view_tickets`, `.warning.security_default_skipped`, `.warning.default_assignee_skipped`, `.empty_no_team`. Server error `message` fields are i18n-resolved with keys `issues.error.<code>` in the actor's language (`Accept-Language` or user pref).

### 9.9 Accessibility
Modal is a dialog (`role="dialog" aria-modal="true" aria-labelledby=title`), focus trapped inside the Shadow DOM root (trap uses `composedPath`, not `document.activeElement`), initial focus on title, focus returns to the invoking element or list row on close; Required fields `aria-required="true"` plus visible `*` and the `RequiredBar` list is a labelled `<ul>`; errors are `aria-describedby` linked and announced via `aria-live="assertive"` once per submit; chips are buttons with `aria-haspopup="listbox"`; pickers keyboard operable (arrow, type-ahead, Enter, Esc); similar hints list `role="list"` with polite live count; colour is never the only signal (priority/status icons with text); targets >= 44 px on touch; reduced motion respected; high contrast tokens from the design system.

### 9.9a Delete issue dialog (parent with sub-issues; D-F04-7 answered)
The descendant count in the dialog counts only descendants the actor can see; a cascade is refused with a generic `409` when any descendant is invisible (RULE-26, R2-S3), and the dialog then shows "cannot delete the whole tree; ask an administrator" with no count.

`DeleteIssueDialog` opens from the issue menu, `Mod+Backspace`, and bulk delete. Without children it is a simple confirm (moves to trash, Undo toast, 24 h (`issues.undo_window_hours`)). When the issue has live sub-issues (count from the local `children_count`, re-verified by the server) it shows a radio group: **"Keep N sub-issues" (default, selected; they become top-level issues, parent link removed)** and **"Also delete N sub-issues (M levels)"** (cascade, opt-in, never pre-selected; shows the count of descendants, disabled with a tooltip when the actor lacks `issue.delete` on any descendant; above 500 descendants shows "this will run in the background" and the delete runs as job `issues.delete_cascade`). The primary button repeats the choice ("Delete and keep sub-issues" / "Delete all 13 issues") and is destructive-styled only for cascade. Bulk delete of several parents shows one dialog with the aggregate counts and the same default. Result toast: "Deleted PRJ-12. 3 sub-issues kept." with Undo (restores parent and re-attaches the kept children via the change group; cascade restore uses `deleted_with_group_id`). The choice is sent as `children=detach|cascade` and is not remembered between deletes. Keyboard: arrow keys change option, `Enter` confirms, `Esc` cancels; focus starts on the default option; announced to screen readers with counts. i18n keys `issues.delete.*`.

### 9.10 Responsive, smoothness (ADR-012), Shadow DOM
- < 640 px: composer becomes a full-screen sheet; chips wrap in a horizontally scrollable row; footer sticky above the keyboard (visualViewport); inline add replaced by a "+" row opening the sheet. 640-1024: centered 640 px modal. >= 1024: 720 px modal with side-by-side peek for hints.
- Modal opens < 50 ms: component preloaded on hover/idle of the New button, editor chunk prefetched on hover, last context cached; animations 120-180 ms ease-out (transform/opacity only); no layout thrash (fields rendered once from the config array, memoised per field with `React.memo` + selector subscriptions; typing in title re-renders only `TitleField` and `DuplicateHints`); the optimistic insert must not re-render unrelated list rows (id stable, selector per row); long-task budget 50 ms; bundle: composer chunk <= 40 KB gzip excluding the editor.
- Shadow DOM: popovers/menus/portals mount into the shadow root container (not `document.body`); `<dialog>` top-layer is avoided (uses our own overlay stack to stay inside the shadow tree and respect the host's z-index option); keymap listens on the shadow host; IndexedDB name `draqen:<workspace>:<user>`; no host storage keys; paste of images handled by the editor using `ClipboardEvent` from the shadow root; global `/new` URL params read from the module's router, not `window.location` directly when embedded.

## 10. Work units

Sides: api/ui/infra/docs. All paths are under the repo roots `draqen-api/` (api) and `draqen-ui/` (ui). "||" = can run in parallel with.

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F04-U01 | Contract merge and generated stubs | api | core | `contract/issues.yaml`, `internal/issues/api/gen.go` | F2 conventions | `redocly lint` clean; stubs compile; mock server serves examples for every operation | S | all |
| F04-U02 | Fixtures, seeds and mock data | infra | core | `internal/issues/testdata/fixtures.sql`, `testdata/issues/golden/*.json`, `draqen-ui/mocks/issues/handlers.ts` | U01, 02 migrations 001-004 | blueprint seed (types, rules, resolutions, labels, templates) loads; 3 teams, 2 customers, 1k issues generator; mock handlers return 422 gate_failed and validation examples | M | U03.. |
| F04-U03 | Ports and mocks | api | core | `internal/issues/ports.go`, `ports_mock.go`, `module.go` | F3 kit | compiles with mocks for authz, gates, fields, sla, security, richtext | S | U01, U02 |
| F04-U04 | Key counter and key resolver | api | core | `internal/issues/keys/counter.go`, `keys/resolve.go`, tests | 02 mig 002-003, 01 team_key_aliases | RULE-1..4 tests: 50 concurrent allocs give 50 distinct numbers (gaps allowed, R2-O2); old key, alias, case-insensitive resolve; `Resolve(actor, ref)` is actor-aware (404 for invisible, `moved_to` only when the target is visible); reserved retired keys never reusable (D-08) | M | U05, U06 |
| F04-U05 | Event writer (issue_events, outbox, change_log, sync_id) | api | core | `internal/issues/events/*.go` | 02 mig 006, 06 workspace_sync | one sync_id per tx; seq ordering; chain fields; ctx block; customer vis flag; rollup built once | M | U04, U06 |
| F04-U06 | Issue types and hierarchy service + endpoints | api | core | `internal/issues/types/*.go`, `handlers/issue_types_*.go` | U03 | RULE-5..9; CRUD with version check; rules PUT; archive guard; events issue_type.* | M | U04, U05 |
| F04-U07 | Create path (single issue; `client_id` token, no client `id`) | api | core | `internal/issues/create/{plan,validate,write,gates}.go`, `handlers/issue_create.go` | U03-U05, U06 | creates with all fields; defaults; template apply; customer mode rules; gate dry-run before `keys.Allocate` (R2-O2); `visible.Resolve` before `validate.Structure` (R2-S3); idempotent replay stores ids only and re-reads under the caller's predicate; `client_id` token (D-07): server-generated id, generic 409 on collision, lookup inside the RLS tx; `NextSyncID` last | L | U08 |
| F04-U08 | Sub-issues at create + relations at create | api | core | `create/subissues.go`, `relations/service.go`, `relations/cycle.go`, `handlers/relation_*.go` | U07 | atomic children, path-indexed errors, RULE-32 cycle test, hidden counterparts omitted (no placeholder, D-08) | M | U09 |
| F04-U09 | Patch path and field diff | api | core | `internal/issues/update/*.go`, `handlers/issue_patch.go`, `issue_assignees_put.go`, `issue_claim.go` | U05, U07 shape | per-field atoms; expected_version 409 (scalar only; content saves bump `content_version`, R2-O1); gate on status; add/remove arrays; type change mapping; estimates and date rules; events per field + rollup | L | U08 |
| F04-U10 | Assignees, labels, components, subscribers services | api | core | `subscribers/*.go`, `labels/*.go`, `components/*.go`, handlers | U05 | RULE-14..16; primary invariants; auto-subscribe with unsubscribed respected; label/component CRUD with merge | M | U09 |
| F04-U11 | Archive, delete, restore, purge, jobs (core half of the former U11; undo is U37) | api | core | `lifecycle/{archive,delete,restore,purge}.go`, handlers, `jobs/purge_trash.go`, `jobs/delete_cascade.go` | U09 | RULE-25..28; children detach/cascade (generic 409 when a descendant is invisible, R2-S3); purge job batches | L | U12 |
| F04-U12 | Move between teams | api | core | `lifecycle/move.go`, `handlers/issue_move.go` | U04, U09 | RULE-31; new number, old_key alias, status mapped, labels cleared, undo restores; gate on target | M | U11 |
| F04-U13 | Duplicate-of (merge is U38) | api | core | `lifecycle/duplicate.go`, handlers | U09 | RULE-29; behaviours three modes | M | U14 |
| F04-U14 | Batch update | api | core | `handlers/batch_update.go`, `internal/issues/batch/*.go` | U09, U11, U12 | 250 items (aggregate cap) in chunks of 50, atomic per chunk; the idempotency claim records committed chunks and a retry runs only the rest (R2-X3); `continue_on_error=false` stops after the first failed chunk; per-item savepoint; deterministic lock order (`ORDER BY id`, team counter before `NextSyncID`); per-item gate and authz; one sync_id per chunk; `Checkpoint` then `Seal` (`NextSyncID`) last, one `events.Unit` per chunk transaction; resume by lease takeover with a fenced claim, no `sync_id` in checkpoints (4.7); crash test: owner dies after each chunk, every chunk effect runs exactly once; `Idempotency-Key` required (1..255, one per logical request; a retry resends it, batch 17 D2); slim results, response < 64 KB (D-11) | M | U13 |
| F04-U15 | Drafts and templates | api | ff | `drafts/*.go`, `templates/*.go`, handlers, `jobs/expire_drafts.go` | U03 | RULE-33..35; RLS user-private; expiry job; template apply golden tests incl. bug template | M | U16 |
| F04-U16 | Similar issues + create-context | api | ff | `similar/*.go`, `handlers/similar.go`, `create_context.go` | U03, fields mock | visibility predicate before ranking; p95 targets; ETag/304; context matches fields etag | M | U15 |
| F04-U17 | Filter field registry and list handlers | api | core | `filterfields/*.go`, `handlers/issue_list.go`, `issue_query.go`, `filter_schema.go`, `issue_get.go`, `issue_subissues.go` | U04, views compiler interface | registry covers every 02 6.1 field except the fast-follow aggregates (`rollup_*`, `demand.*`, `comment_count`, `sub_issue_progress`: not sortable or filterable at launch, R2-S3); `child_count` and `child_done_count` use the viewer predicate; hidden-versus-absent oracle tests (byte-identical status and body, same size class); schema hides gated fields; keyset cursors; include expansion bounded | M | U07.. |
| F04-U18 | Security level hand-off and private BulkWriter | api | core | `create/security.go`, `update/apply_security.go`, `bulk/writer.go` | U07, U09, S1 interface | explicit level needs atom (403); defaults and warning; BulkWriter bypass gates audited, Migrated label, no notifications for import | M | U19 |
| F04-U19 | Contract tests (OpenAPI conformance) | api | core | `internal/issues/contract_test/core_*.go` | U01, U07-U14, U17 | every operation tagged `x-slice: core` validated by schema-driven tests incl. error shapes; the `x-slice: ff` operations are covered by U39 | M | U18 |
| F04-U20 | Composer core, state and create-context cache | ui | core | `src/features/issue-create/IssueComposer/IssueComposer.tsx`, `src/features/issue-create/IssueComposer/RequiredBar.tsx`, `src/features/issue-create/model/composerReducer.ts`, `src/features/issue-create/model/selectors.ts`, `src/features/issue-create/model/createConfigCache.ts`, `src/features/issue-create/hooks/useCreateContext.ts`, `src/features/issue-create/index.ts` | U01 mocks | renders config-driven fields; required markers; type switch reflows < 16 ms | L | U21 |
| F04-U21 | Modal host, footer, create-more, shortcuts | ui | core | `src/features/issue-create/IssueComposer/ComposerModal.tsx`, `src/features/issue-create/IssueComposer/ComposerFooter.tsx`, `src/features/issue-create/hooks/useComposerKeys.ts`, command registrations | U20 | C, Alt+C, Mod+Enter, Mod+Shift+Enter, Esc keep draft; focus trap in shadow DOM | M | U22 |
| F04-U22 | Property chips and pickers wiring | ui | core | `src/features/issue-create/IssueComposer/PropertyChips.tsx`, `src/features/issue-create/IssueComposer/TypeFields.tsx`, `src/features/issue-create/IssueComposer/CustomerBlock.tsx`, `src/features/issue-create/IssueComposer/TeamTypeBar.tsx` | U20 | chips reuse shared pickers; single-key shortcuts; customer block only with service desk | M | U21 |
| F04-U23 | Title and description fields | ui | core | `src/features/issue-create/IssueComposer/TitleField.tsx`, `src/features/issue-create/IssueComposer/DescriptionField.tsx` | U20 | title 1..500 with counter, description editor in the modal, no blocking on missing hints | S | U22 |
| F04-U24 | Drafts and templates UI | ui | ff | `src/features/issue-create/IssueComposer/DraftResume.tsx`, `src/features/issue-create/IssueComposer/TemplatePicker.tsx`, `src/features/issue-create/model/draftSync.ts`, `src/features/issue-create/hooks/useDraft.ts` | U20, U15 mocks | local + server draft; resume list; template default preselect never overwrites typed text | M | U25 |
| F04-U25 | Create mutation, optimistic insert, gate dialog, offline | ui | core | `src/features/issue-create/hooks/useCreateIssue.ts`, `src/features/issue-create/model/createMutation.ts`, `src/features/issue-create/IssueComposer/GateDialog.tsx` | U20, store (F26 interface) | optimistic row with pending key; rollback; gate retry atomic; offline queue replay idempotent | L | U24 |
| F04-U26 | Inline quick add | ui | core | `src/features/issue-create/IssueComposer/ComposerInline.tsx`, `src/features/issue-create/model/contextFromGroup.ts` | U20, U25 | group context inheritance; Enter chain | S | U27 |
| F04-U27 | Customer ticket page | ui | ff | `src/features/issue-create/IssueComposer/CustomerTicketPage.tsx`, `src/features/issue-create/routes/customerTicketRoute.ts` (route registered through the feature entry, no shared route file) | U20 | only customer-editable fields; success page; no internal chips in DOM | S | U26 |
| F04-U28 | Create-by-URL | ui | ff | `src/features/issue-create/model/urlParams.ts`, `src/features/issue-create/routes/newRoute.ts` (route `/new`) | U21 | whitelist parser; no auto-submit; fuzz tests for XSS/open redirect/javascript: links | S | U26 |
| F04-U29 | i18n, a11y, responsive polish | ui | ff | `src/features/issue-create/i18n/en.json`, pseudo-locale test, axe suites | U21-U27 | pseudo-locale no truncation; axe zero serious; sheet layout at 375 px | M | - |
| F04-U30 | E2E and performance suites | infra | core | `e2e/issue-create/*.spec.ts`, `perf/issues-create.k6.js`, `perf/similar.k6.js` | U19, U21, U22, U25, U33, U36 | core scenarios of section 11 pass on Floci (ff scenarios run in the ff slice); p95 within budget at 1M issues | M | - |
| F04-U31 | Sibling-module port `issues.port` + `Tx` variants of the service | api | core | `internal/issues/port/{header,counts,team_ops,sort_keys,system_ops,cycles_versions,customers,lookup,subscribers,txvariants}.go`, `internal/issues/service_tx.go` | U07, U09, U11, U12, U14 | Exposes exactly the signatures listed in **section 4.13** (moved out of this cell, Nov 20 review): read functions take the actor and use the visibility facade; system functions are listed in the system-ops allow-list and audited; `Tx` variants never allocate `sync_id` and never commit; contract test per function incl. security-level and tenant isolation, and a test that no function bypasses RichText normalisation | L | U31 after U14; parallel with U19 |
| F04-U32 | Bulk writer completion | api | core | `internal/issues/bulk/{update,relations,parents,purge}.go` | F04-U31, F04-U18 | Adds to `BulkWriter`: `UpdateBatch(ctx, tx, actor, []ImportIssueUpdate, BulkOptions) ([]UpdatedRef, error)` (only unedited fields, F21 RULE-21), `InsertRelations(ctx, tx, []RelationIn) (skipped int, err error)`, `SetParents(ctx, tx, []ParentPair) (rejected []ParentPair, err error)` (depth <= 9, no cycles), `PurgeForRollback(ctx, tx, kind string, ids []uuid.UUID) (deleted int, err error)`; `BulkOptions` gains `Suppress []string`, `PreserveTimestamps`, `SecurityOverride`. Test: update skips edited fields, parents reject cycles and depth > 9, purge removes only listed ids | M | F21-U10 |
| F04-U33 | Sync providers for issue and issue satellites | api | core | `internal/issues/syncprov/{issue,assignee,label_link,component_link,relation,subscriber,issue_type,issue_template,label,component}.go` | F04-U07, F04-U10, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap(ctx, a, sc, cur, limit) (Page, error), Hydrate(ctx, a, ids) (Hydrated, error), Coarse(a, alias) (frag, args)}` for Issue, IssueAssignee, IssueLabel, IssueComponent, IssueRelation, IssueSubscriber, IssueType, IssueTemplate, Label, Component with `authz.SQL` / S1 / customer projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | L | F17-U14 |
| F04-U34 | UI: delete dialog with keep/cascade choice | ui | ff | `src/features/issue-lifecycle/DeleteIssueDialog.tsx`, `src/features/issue-lifecycle/useDeleteIssue.ts`, `src/features/issue-lifecycle/deleteSummary.ts`, `src/features/issue-lifecycle/i18n/en.json` | F04-U11, F04-U25, F04-U37 | section 9.9a: default radio "Keep N sub-issues"; cascade opt-in with descendant count and permission-disabled state; > 500 shows background notice; bulk aggregate; Undo toast restores parent and children link; the descendant count counts visible descendants only and a tree with an invisible descendant shows the generic refusal (R2-S3); focus, keyboard, axe clean; API default `children=detach` asserted | M | F04-U35 |
| F04-U35 | Tests: delete parent keeps sub-issues | api | ff | `internal/issues/lifecycle/delete_children_test.go`, `e2e/issue-lifecycle/delete_parent.spec.ts` | F04-U11, F04-U34 | RULE-26: DELETE with no param keeps and detaches children (`issue.parent_changed` per child); cascade blocked when a visible descendant lacks `issue.delete` (403 listing only visible ids) and when any descendant is invisible (generic 409, no ids, no counts, R2-S3); > 500 job path; restore of cascade group; bulk delete default | S | F04-U34 |
| F04-U36 | Visibility backstop (D-09, AN-14) | api | core | `internal/visibility/{visible_issues,backstop}.go`, `db/migrations/02/012_issues_restrictive_policy.sql`, `internal/issues/repo/backstop_test.go` | F04-U04, 02 migrations | (1) a hand-written `SELECT ... FROM issues` as `draqen_app` without the composed predicate returns no restricted row; (2) with `app.workspace_id` or the actor GUC **unset** the query returns no row (fail closed); (3) two consecutive requests on one pooled connection (transaction pooling, ADR-011) never see each other's context because GUCs are set with `set_config(..., true)` inside the transaction; (4) the jobs of 8.6 that need `app.security_override='on'` are listed by name and no other code sets it (lint); (5) a query-plan check records the cost of the restrictive policy on the list path (number UNVERIFIED until the S8 re-run); (6) the hidden-versus-absent oracle suite of F00-U57 is wired to F04 endpoints | M | U19 |
| F04-U37 | Undo entries and `POST /v1/undo` (ff half of the former U11) | api | ff | `lifecycle/undo.go`, `jobs/expire_undo.go`, `handlers/undo.go` | F04-U11 | RULE-27; undo within 24 h; 409 diff limited to visible fields; `expire_undo` closes merge windows; undo after 24 h + 1 min answers 404 | M | U38 |
| F04-U38 | Merge and merge undo (ff half of the former U13) | api | ff | `lifecycle/merge.go`, `handlers/merge.go` | F04-U13, F04-U37, 05 hook mock | RULE-30; merge undo; security mismatch 409; `customer_mismatch` | M | U37 |
| F04-U39 | Contract tests, fast-follow operations (second pass of U19; after first release, owner decision Dec 5 2026 (B10), was slice ff) | api | after | `internal/issues/contract_test/ff_*.go` | F04-U19, F04-U15, F04-U16, F04-U37, F04-U38 | every operation tagged `x-slice: ff` validated by schema-driven tests incl. error shapes | S | U40 |
| F04-U40 | Duplicate hints, attachments drop, similar query (ff half of the former U23) | ui | ff | `src/features/issue-create/IssueComposer/DuplicateHints.tsx`, `src/features/issue-create/IssueComposer/AttachmentsDrop.tsx`, `src/features/issue-create/model/similarQuery.ts`, `src/features/issue-create/hooks/useSimilar.ts` | F04-U23, F04-U16 | 300 ms debounce, local fast path, abort, never blocks create; presign upload before create | M | U39 |
| F04-U41 | Sub-issue add host (ff half of the former U26) | ui | ff | `src/features/issue-create/IssueComposer/ComposerSubIssue.tsx`, `src/features/issue-create/IssueComposer/SubIssueRows.tsx` | F04-U26 | sub-issue row limit 20; selection to sub-issues; inherits parent context | S | U40 |
| F04-U42 | Hierarchy rules: same-team parent guard, move carries children and clears parent, default project from epic, `epic` filter key and group-by (ADR-015 R3, R7, R8, R15) | api | core | `internal/issues/hierarchy/{guard,move_children,default_project}.go`, `db/migrations/issues/<ts>_parent_same_team.sql`, `internal/issues/filterfields/epic.go` | F04-U06, F04-U12, F04-U17 | RULE-6 rejects `parent_cross_team`; move default `include_sub_issues=true`, descendants above 250 run as a job, `cleared` lists `parent_id` when the parent stays; epic parent copies `project_id` once and never again; filter `epic` and group-by `epic` only where the team enables the epic type; software blueprint ships epic disabled; bulk import detaches cross-team parents with warning `parent_cross_team` | M | F04-U43 |
| F04-U43 | UI: Templates manager (Settings > Issues > Templates, team Defaults tab list) with scope column, default per type, archive, duplicate | ui | ff | `src/features/admin-templates/{IssueTemplatesPage,TemplateRow,TemplateScopeFilter,TemplateEditorDialog}.tsx`, `src/features/admin-templates/api/templates.ts` | F04-U15, F04-U24, F26-U21 | spec `ui/admin-workspace.md` 3b; workspace and team scope in one table; `team_issue_types.default_template_id` and `is_default_for_type` set from the row menu; permission `issue.template.manage`; hidden rows for personal templates; axe 0 serious; empty state | M | F04-U42 |
| F04-U44 | Tests: hierarchy matrix (same team, move with children, epic default project, depth cap, epics off by default) | infra | core | `internal/issues/hierarchy/hierarchy_test.go`, `e2e/issues-hierarchy.spec.ts` | F04-U42 | table-driven cases from ADR-015 R2 to R11; moving an epic moves its children; archived epic keeps children; deleting an epic detaches children (RULE-26) | S | none |
| F04-U45 | API: Make a copy (`POST /v1/issues/{ref}/clone`, options, change group, undo, `issue.cloned`, source `clone`) | api | ff | `internal/issues/clone/{clone.go,options.go,subtree.go,skipped.go}`, `handlers/issue_clone.go` | F04-U07, F04-U08, F04-U09, F04-U10, F04-U12, F04-U37 | OpenAPI conformance for `cloneIssue`; defaults of 4.13 (no assignees, cycle, comments, attachments, sub-issues unless asked); cross-team mapping and `skipped` counts; subtree up to 50 then `clone_too_large`; attachments by reference (ref count), comments authored by the actor; atoms `issue.clone` + create atoms re-checked; idempotent replay; 402 at `issues_max`; undo trashes the copy and children; events `issue.created` (source clone) then `issue.cloned` | M | F04-U46 |
| F04-U46 | API: `mark-duplicate` canonical, `duplicate-of` alias, relation direction table | api | core | `handlers/issue_mark_duplicate.go` (alias route), `contract` notes | F04-U13 | Both routes hit one handler; body alias `original_id`; same events and gates; contract lists `duplicate-of` as deprecated; direction table of `ui/issue-context-menu.md` 4.5 covered by a table test | S | F04-U45 |
| F04-U47 | Tests: create with `relations[]` atomicity (Create related) | infra | ff | `internal/issues/create/relations_atomic_test.go` | F04-U08 | blocked_by, blocks, relates written in the create transaction; cycle and missing atom roll back the whole create; no orphan issue; parent plus relation combination; replay idempotent | S | F04-U45 |
| F04-U48 | API: `limits.estimate_options` (create-context, capabilities) | api | ff | `internal/issues/createctx/estimate_options.go` | F04-U16 | Option list per scale (none, points, fibonacci, tshirt, hours) equals RULE-12 validation; mixed-team lookup test | S | F04-U47 |
| F04-U49 | API: drafts list and counts for the Drafts page | api | ff | `internal/issues/drafts/{list.go,counts.go}`, `handlers/drafts_list.go` | F04-U15 | `GET /v1/drafts` filters and keyset; counts; RLS own rows only; customers get 404 | S | F04-U48 |
| F04-U50 | Issues base migrations: data-model 02 section 11 steps 001 to 014 (33 tables of domain 02, `rich_text_file_refs` stays F05-U03; size L is the largest class) | api | core | `db/migrations/issues/<ts>_{issue_types,team_counters_labels_components,security_levels,issues,issue_children,files_comments,issue_events,text_versions_undo_drafts_templates,issue_indexes_concurrently,cross_domain_fks,rls_policies,seed_system_rows,reassign_user,security_predicate,files_importance}.sql` (names from 02 section 11 steps 001 to 014 and 002a; timestamps: Missing specification) | F00-U06, F00-U58, F00-U80 | creates the issue tables as 02 section 3 defines them (31 launch and 3 GA tables of domain 02 less `rich_text_file_refs`), the three `issues_*` count and guard triggers, partitioned `issue_events` with the first three monthly partitions and UPDATE and DELETE revoked, the security schema functions of step 013 (`actor_context`, `row_visible`, `level_member_users`, `viewer_scope`), RLS policies of step 010, indexes of 3.6.1 created `CONCURRENTLY` in a non-transactional file; name clash to resolve: F04-U36 names `db/migrations/02/012_issues_restrictive_policy.sql` while 02 step 012 is `reassign_user` (Missing specification which numbering wins); cross-domain FKs of step 009 are added once the 03, 04, 05 and 06 files exist | L | U02 |

## 11. Test plan

**Unit.** Hierarchy validator (all rule pairs, depth 5 boundary, cycles); estimate scales; date order; diff builder (null vs omitted); title normalisation; URL param parser; template apply (absent-only fill, placeholder expansion); optimistic reducer rollback; draft payload size guard; gate failure mapping to problem+json.

**Contract (OpenAPI conformance).** Every operation in 4.12: request/response validated against schema; negative cases for each `fields[].code`; `422 gate_failed` shape (create, patch, batch item, move); 409 bodies carry `extensions.current`; `Idempotency-Key` replay returns identical body; pagination `first` 250 cap; `include` bounds; examples exist.

**Integration (Floci/docker, real Postgres with RLS).**
1. 50 concurrent creates in one team: 50 distinct, increasing numbers; a killed transaction may leave a gap (R2-O2).
2. Create with 20 sub-issues where child #7 violates hierarchy: nothing persisted, error path `sub_issues[6]`; a number may be skipped.
3. Gate: team workflow requires `resolution_notes` for Done. PATCH status->Done without notes -> 422 `gate_failed`; same PATCH with notes -> 200 (one request); override with reason by Admin -> 200 and F06 audit row.
4. Required-on-create custom field missing -> 422 `validation_failed`, nothing created.
5. Move DQ-5 to WEB: new key WEB-12, `GET /issues/DQ-5` returns canonical WEB-12; team key change DQ->ENX still resolves DQ-5 via alias; undo restores DQ-5.
6. Duplicate in three behaviours; merge + undo within window; undo after edit -> 409.
7. Delete with `children=detach`/`cascade`; restore in trash; purge job honours retention; undo after 24 h + 1 min -> 404.
8. Batch: 250 items, 10 invalid (3 gate, 3 forbidden, 4 not_found), per-item results correct, others committed, one `sync_id` per chunk of 50; replay with the same key replays the committed chunks and runs only the rest; with `continue_on_error=false` a failed chunk stops the run and earlier chunks stay committed.
9. Customer create: forced fields; attempt to set `assignee_ids` -> 422 `field_not_writable`; customer cannot GET another org's issue (404); hide label wins.
10. Import via `BulkWriter`: origin and `Migrated` label set, no notifications/customer events, gates bypassed with audit; public API cannot set origin.
11. Idempotent `client_id` (D-07): duplicate POST with the same `client_id` and payload returns 200 existing; different payload 409 **generic (no body fields)**; a `client_id` colliding with an issue of another user (unreadable) returns the **same** generic 409 byte for byte; a request carrying `id` is `422 field_not_writable`; the created row has a server-generated id.
11b. Idempotency (batch 17 D2, R2-X3): a network retry with the same key and body replays ids and re-reads under the caller's predicate (an issue deleted or narrowed in between answers `404`); a changed body with the same key answers `409 idempotency_key_reuse`; the gate-failed retry that adds fields uses a new key and succeeds.
11c. Reference and cascade oracles (R2-S3): for each endpoint a hidden id and a nonexistent id give byte-identical status and body and the same size class (latency is the same class, not a hard gate); a cascade delete over a tree with an invisible descendant answers the generic `409` with no ids; `getCreateContext` for an invisible team answers `404`; `child_count` equals the count of visible children.
11a. Visibility oracles (D-08): a restricted related issue is absent from `relations`, counts, group counts and sort order do not change when a hidden issue is added; a filter on a field the actor cannot read answers like an unknown field; `moved_to` absent and 404 when the target is invisible; a purged team's key stays unusable; narrowing over the cap hides the issue until the job ends.
12. Events: every operation writes expected event list in order with `ctx`, `chain_id`, `change_group_id`; outbox rows count equals events; `issue.updated` rollup has `changed[]`.
13. Free plan: 251st create -> 402 `entitlement_required` feature `issues_max`.

**Security.**
- Tenant isolation: for every endpoint, ids from workspace B in workspace A context return 404/`unknown_reference` and RLS blocks direct SQL with wrong GUC; fuzz all id-bearing fields (assignee, label, project, parent, relation, customer).
- Visibility: restricted issue (S1) invisible on GET, list, `similar`, relations, batch, sub-issues; 404 body and latency indistinguishable from nonexistent (timing test, 1000 samples, no significant difference); customer predicate on every read; internal assignee/label leakage in customer projections; hide label cases.
- IDOR: guessing UUIDs of other teams' private issues; draft of another user (`GET/PUT /drafts/{id}`) -> 404; templates personal of another user not listed.
- Injection: title/description with SQL metacharacters and 1 MB payload; filter JSON injection through `/issues` (all values bound); `links=` URL schemes (`javascript:`, `data:`); rich-text script nodes stripped; XSS in titles rendered escaped in every host.
- Visibility backstop and oracle suite: F04-U36 and the shared suite F00-U57 (hidden equals absent: bytes, status, size class).
- Authorization completeness test: a table-driven test iterates all routes and asserts an `authz.Can` call with the documented atom (spy).
- Fuzz test enumerating every compiled issue read path contains the L1b fragment (S1 section 8).

**Performance (volumes and budgets, 15-performance-budget.md).** Dataset 1M issues, 20% restricted, 10k users, 500 creates/min sustained: create p95 < 300 ms (server), PATCH p95 < 300 ms, batch of 250 p95 < 3 s, GET by key p95 < 40 ms, sub-issues page p95 < 100 ms, list endpoints p95 < 150 ms (views unit), similar p95 < 200 ms server side, create-context p95 < 60 ms (cached 10 ms), key resolution p95 < 10 ms. UI: composer open < 50 ms, optimistic insert visible < 100 ms, no long task > 50 ms while typing in title with hints active (Playwright trace).

**Accessibility.** axe suites on all four hosts; keyboard-only create flow; screen reader script (NVDA/VoiceOver) announcing required errors and hints; focus return; 200% zoom; reduced-motion.

**i18n.** Pseudo-locale (+40% length, accents) for all `issue_create.*` keys; RTL smoke (Arabic) for modal layout; server errors localised; ICU plurals for hints count; date/number formats from workspace regional.

**Migration tests.** F04 adds none; run the 02 migration suite plus an upgrade rehearsal with existing issues (types, counters continue after restore from backup: `next_number` >= max(number)+1 check job `issues.reconcile_counters` assertion in test).

## 12. Observability

- Log fields on every request: `workspace_id, user_id, member_type, actor_type, request_id, route, issue_id, identifier, team_id, op (create|patch|archive|...), change_group_id, sync_id, gate_result (none|passed|failed|overridden), gate_id, duration_ms, db_ms, statements, idempotent_replay`. Never log titles/descriptions (PII); log lengths.
- Metrics (Prometheus/CloudWatch EMF): `issues_created_total{source,mode}`, `issues_write_duration_seconds{op}` histograms, `issues_gate_failed_total{gate_type,via}`, `issues_validation_failed_total{code}`, `issues_conflict_total{reason}`, `issues_team_counter_wait_seconds`, `issues_batch_items{result}`, `issues_similar_duration_seconds`, `issues_similar_hits`, `issues_undo_total{op,result}`, `issues_events_written_total{type}`, `issues_outbox_lag_seconds` (relay), `issues_draft_saves_total`, `issues_trash_purged_total`, `issues_plan_limit_hit_total`, UI RUM: `composer_open_ms`, `composer_create_roundtrip_ms`, `composer_hint_latency_ms`, `composer_abandoned_total`.
- Traces: span per request with child spans `authz`, `fields.resolve`, `counter.allocate`, `insert`, `gates.evaluate`, `sla.recompute`, `events.flush`; attribute `rows_written`.
- Retention of `issue_events`, `outbox` and `change_log` is owned by data-model 06 (retention tables; not verified in this pass; request R-F04-1 if `change_log` has no row). No retention numbers are invented here. Metric `issues_narrow_pending` (count and oldest age).
- Alarms: oldest pending narrowing older than 5 minutes warn, older than 15 minutes page (proposed thresholds, UNVERIFIED); create p95 > 500 ms 10 min; counter wait p99 > 200 ms; gate evaluation error rate > 1% (unknown gate type fails closed: page); outbox lag > 60 s; 5xx > 0.5%; cross-tenant RLS violation count > 0 (security); batch p95 > 6 s; purge job failures.
- Dashboards: "Issues write path" (rates, latency, errors by op), "Create funnel" (open -> submit -> success, validation and gate failures by field), "Duplicate hints" (hit rate, click-through to same-issue), "Trash and undo".

## 13. Rollout

- Entitlements: `core` (all), `issues_max` (Free 250), `issue_types_custom`, `versions` (components), `service_desk` (merge, customer block), `time_tracking`, `security_levels` (fields only).
- Feature flags (instance/workspace flags in 06): `issues.similar` (default on), `issues.create_by_url` (on), `issues.vector_similar` (off until Phase 4), `issues.batch_update` (on). Kill switches: each flag off returns `404` for the endpoint and hides UI.
- Migration order: 02 migrations 001-010 before any F04 code is deployed; seeds `011` called by blueprint apply; contract merged (U01) before UI units start; UI composer ships dark behind `issues.composer_v2` only if an older composer exists (none: greenfield, so no flag).
- Backfills: none. Settings and entitlement keys requested in 3.1 must be seeded by 03/06 before enabling; fallback constants make absence safe.
- Docs to update at DoD: API reference (generated), `ui/issue-create.md` status to implemented (open questions resolved: max sub-issue rows 20, create allowed with unresolved hints), admin guide for types/templates, SDK regeneration, `08-keyboard-shortcuts.md` verification of M-marked rows used here (`S`, `Shift+C`).

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F04-1 | Feature IDs of the fields/config and views units are not fixed | name by module vs by number | module names; only F06 numbered per brief | doc cross-references need renaming only |
| D-F04-2 | Who owns `GET /v1/issues` and `/issues/query` handlers | F04 (entity shape) with views unit owning the compiler vs views unit owning both | F04 owns handlers and registry; compiler behind `filter.Compiler` interface | duplicate route definitions in `contract/` if views also declares them (CI merge tool rejects duplicates) |
| D-F04-3 | Issue types and rules written directly or through config drafts (03 `config_drafts`) | direct with `version`; or draft/publish for domain `workflow` | direct (types do not break existing issues; archive instead of delete) | admins on Plus+ may expect draft/publish; add later by routing writes into the workflow draft |
| D-F04-4 | Gate override transport | `gate_override` in PATCH body vs only `POST /issues/{id}/gate-override` (permissions catalogue) | body field on PATCH/batch/move, F06 route is a thin wrapper that calls the same service | one extra endpoint if body field rejected |
| D-F04-5 | Where "hours" estimates live | `estimate_points` numeric vs `original_estimate_s` | `estimate_points` holds hours when scale = `hours`; seconds fields remain time-tracking | reports mixing scales need `estimates.scale` at read time |
| D-F04-6 | Assignees of a moved issue who cannot see a private target team | keep vs remove | keep unless the target team is private and the assignee cannot see it, then remove with event | stale assignees on private teams if wrong |
| D-F04-7 (ANSWERED Nov 17: keep children, dialog offers cascade) | Delete with sub-issues default | detach children (default) vs cascade vs block | detach, cascade opt-in | users may expect cascade; UI dialog asks when children exist |
| D-F04-8 | Default status for creation when team has triage enabled | workflow default (`is_default`) vs always triage for non-staff | workflow default; intake channels pass triage status explicitly | staff-created issues skip triage queue as in Linear |
| D-F04-9 | Public API may create with client `id` | allow UUIDv7 client ids vs server-only | **REVERSED by D-07 (batch 15, owner "take your picks"):** the server generates the id; the client sends `client_id` as an idempotency token only | an offline client needs the client-id to server-id map (ADR-012, F26) |
| D-F04-10 | Similar issues include closed by default | open only vs all | open only; `include_closed` opt-in | hints may miss recently closed duplicates |
| D-07 | Client-supplied issue id | (a) `client_id` idempotency token, server generates the key, generic 409; (b) client ids only for the first-party UI; (c) keep with an offline exemption | **ANSWERED batch 15: (a)** | tenant existence oracle |
| D-08 | One visibility rule (404 for invisible) | (a) strict omit, per-viewer counts, registry validation, synchronous narrowing, reserved keys; (b) opaque counts only; (c) placeholders behind an atom | **ANSWERED batch 15: (a)** | leaks through derived values |
| D-09 | Database backstop | (a) `VisibleIssues` typed query plus restrictive RLS or security-barrier view and `WorkspaceTx`; (b) type only; (c) lint and fuzz | **ANSWERED batch 15: (a)** (ADR-008 addendum) | one missed predicate leaks |
| D-11 | Serverless profile | (a) design for Lambda: batching behind interfaces, persisted counters, `NextSyncID` last, chunks of 50 | **ANSWERED batch 15: (a)** | in-memory batching lost on freeze |
| D-12 | Rich-text vs scalar conflict keys, list payload | keep per-field etag; scalar PATCH never needs the content etag; list returns previews | **ANSWERED batch 15: as recommended** | none |
| D-13 | Scope split | (a) core slice then fast-follow (section 1) | **ANSWERED batch 15: (a)** | slower first release |
| D-17 | Merge across customers | (a) refuse unless same customer or elevated atom | **ANSWERED batch 15: (a)** | cross-customer data mix |

### 14.1 Alternatives considered (short)
| Topic | Chosen | Rejected | Cost of the choice |
|---|---|---|---|
| Client ids | `client_id` token, server key (D-07 a) | client ids for the first-party UI only (b); keep with offline exemption (c) | sync engine needs an id map; one more column |
| Invisible things | omit, no placeholder (D-08 a) | opaque counts (b), atom-gated placeholders (c) | the UI cannot say "N hidden" |
| Visibility backstop | typed query plus RLS (D-09 a) | type only (b), lint and fuzz only (c) | restrictive RLS has a query cost (to be measured in S8) |
| Narrowing | synchronous up to a cap, else hide until done (D-08) | asynchronous with a window | large cascades are invisible for a while |
| Batch | chunks of 50, gaps allowed (D-11) | one transaction of 250 | more `sync_id` values per batch |

### 14.2 Risks and limits
| Risk or limit | State | Mitigation / owner |
|---|---|---|
| Restrictive RLS or security-barrier views may slow list queries | unmeasured; S8 re-run proposed | S8 re-run measures the restrictive policy on the list path; owner F04-U36 |
| Narrowing over the 200 cap hides the issue from non-owners for the job duration | accepted, fail closed | job `issues.narrow_cascade` with alarm (section 12); owner F04 |
| `client_id` map is client state; a lost map after a crash leaves a duplicate id risk | queue replay carries `client_id`, so the server answers 200 existing; covered by the offline tests | offline tests; owner F26 |
| The cell and doc size of this file (2,300 lines) hampers review | embedded OpenAPI becomes non-normative after paste (D-14) | embedded OpenAPI is deleted after the paste check (R2-X4); owner F28-U39 |
| Gate retry doubles round trips | accepted (conventions section 16) | accepted; SDKs and UI handle `gate_failed` in one retry; owner F06 |

### 14.3 Non-goals
See section 1: caller-chosen primary keys, per-issue workflows, approval on create, recurring issues, placeholders for invisible issues.

## 15. Definition of done

Two lists, one per slice; the union is the old definition of done.

### 15.1 Core DoD (units F04-U01..U14, U17..U23, U25, U26, U30..U33, U36)
- [ ] `contract/issues.yaml` merged, lint clean, SDKs regenerated, mock server serves every operation.
- [ ] All migrations of 02 present; F04 code uses no raw `issues` SELECT outside repo helpers (lint passes).
- [ ] RULE-1..41 each have at least one automated test; test IDs ISS-n referenced in test names.
- [ ] Every operation checks its atoms (spy test) and applies L1, L1b, L2, L3; fuzz test for L1b green.
- [ ] Gate call in create, patch, batch, move, duplicate; 422 `gate_failed` contract test green; unknown gate type fails closed.
- [ ] Events: every operation emits the catalogue events with `ctx`, `change_group_id`, `chain_id`, `sync_id`; outbox and change_log rows verified; no new event names.
- [ ] Idempotency (one key per logical mutation: a network retry resends the key, a changed body gets a new key; and `client_id`), `expected_version` conflicts, undo window, trash retention, purge job verified.
- [ ] Customer create path and customer projection tests green; hide label and share precedence verified.
- [ ] Importer `BulkWriter` interface implemented with origin, Migrated label, bypass audit, no notifications.
- [ ] a11y (axe, keyboard, SR), i18n (pseudo-locale, ICU), responsive (375 px sheet), smoothness (open < 50 ms, no long tasks) CI checks green for the core hosts (U29 core checklist; the fast-follow checklist is in 15.2).
- [ ] Performance suite at 1M issues (20% restricted) within p95 budgets; dashboards and alarms deployed.
- [ ] Requests in 3.1 filed with 03/06 (settings, prefs, entitlement, rate-limit, job kind) or fallbacks verified.
- [ ] Docs updated (13) and decisions D-F04-1..10 reviewed.
- [ ] UI (core): modal host and inline quick add, title and description fields, optimistic create with rollback, gate dialog, offline queue; keyboard map verified against `08-keyboard-shortcuts.md`.
- [ ] Visibility backstop present and tested (F04-U36); hidden-versus-absent oracle suite green (F00-U57); no aggregate sortable or filterable at launch; cascades and graph checks answer the generic `409`.
- [ ] Idempotency per batch 17 D2 (one key per logical mutation) and replay re-read under the caller's predicate.

### 15.2 Fast-follow DoD (units F04-U15, U16, U24, U27..U29, U34, U35, U37..U41, U45, U47..U49)
- [ ] Drafts (local and server), templates, similar hints, create-by-URL whitelist, undo, merge and merge undo, sub-issue add host, customer ticket page, delete dialog (U34, U35), contract tests for `x-slice: ff` operations (U39).
- [ ] a11y, i18n and responsive checks for the fast-follow hosts (U29).
