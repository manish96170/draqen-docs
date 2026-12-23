# F06a Workflows, statuses and gates (custom fields moved to F06b)

Status: draft for review. Conventions: `features/_CONVENTIONS-v2.md`. Data model owner: `data-model/03-workflow-fields-config.md` (sections 3.1-3.18, 4.1-4.4, 5.4). Rulings applied: R2, R3, R4, R11, R15, R23, R24, S10 (`99-reconciliation.md`). Addenda: `catalogs/addenda/F06-events.md`, `catalogs/addenda/F06-permissions.md`.

## 0. Problem, goals, non-goals, alternatives, risks (round 3, DEC-4)

**Split.** F06 is two features. **F06a** (this file, name kept for links) owns workflows, statuses, transitions and their ACL, gates, issue types, status deletion and rebind. **F06b** (`F06b-fields-and-field-config.md`) owns custom fields and field configuration. Unit ids stay numeric and stable (`F06-01` to `F06-40`; the new unit is `F06-41`); nothing is renamed. The OpenAPI fragments of section 4.5 stay in this file until the contract files are split at the next version bump.

- **Problem.** Admins need to say what states an issue can be in, who may move it, what must be true to move it, and which fields exist and are required, per team and type, without a developer. Without it, every customer asks for a custom branch of the workflow code, and a wrong status write corrupts counters and SLA clocks.
- **Goals.** One workflow engine called by 02 on every status change (`CheckChange`, p95 < 8 ms warm); a gate registry with a stable `gate_failed` wire contract and atomic retry; safe status deletion and rebind (resumable job, no orphaned issue); draft and publish for Plus and above, auto-publish below.
- **Non-goals.** No graph workflow editor (Wave 3); no scripting in gates; no gate types that duplicate the transition ACL or field requirements; no per-issue workflows; no blueprint authoring (separate feature).
- **Alternatives and one-line rejections.** Status as free text on issue (rejected: no categories, no SLA pause rule); workflow per team only (rejected: types with different lifecycles); gates as rule-engine rules (rejected: gate failure must be synchronous and part of the write); a gate type per condition (rejected: `role_in` and `required_fields` duplicate transition ACL and field config, trimmed); SQL-side fold of field configs (deferred: Go fold is enough at launch); eventual consistency for status deletion (rejected: the final transaction takes `FOR UPDATE`).
- **Risks.** Status deletion racing a write into the status (mitigated: `FOR KEY SHARE` and DB guard, 8.2); a 100k-issue rebind blocking admin edits (`rebind_in_progress`); gate prompt UX on non-interactive callers (Q10: fail with no partial write); the `f06.gates_enforce` kill switch left on (Q6: 24 h expiry).
- **Glossary of codes used in this file.** R2, R3, R4, R11, R15, R23, R24: rulings of `99-reconciliation.md`. S10: reconciliation item on config drafts. R18: registry contributions (jobs, retention keys). S1: issue security levels. D-sd-12: service-desk decision on status categories. D-wfc-1: workflow-config decision on draft scope. D-F21-15: importer gate bypass decision. R-F-codes: the request ids of the F docs. The full glossary is `docs/glossary.md`.

**Trim list applied (owner Nov 22).** Requirements apply to new writes only and publish shows a violation count as a warning; `field_requirement_exemptions`, `block_publish`, `waiting_backfill` and the continuation job are dropped (F06b); `role_in` and `required_fields` are no longer gate types (use the transition ACL and the field-config `on_transition` effect); launch gate types are `comment_required` and `pr_merged`; the four always-true entitlement keys and `x-entitlement` marks are dropped and F06-40 stays only as the Free-plan test; `fields.index_build` and the SQL fold are deferred.

## 1. Summary and scope

**What it is.** The configuration engine behind "what states can an issue be in, who may move it, what must be true to move it, and which fields exist, are visible and required, per team and issue type".

**In scope (launch)**
- Workflows, statuses (categories, colours, customer label, default, duplicate target), transitions, per-transition ACL, free/strict mode enforcement, allowed-moves API.
- Issue types admin (workspace-level CRUD, hierarchy rules, archive) over 02's `issue_types` / `issue_type_rules`; `team_issue_types` binding (enable per team, workflow per type, template, SLA policy, position).
- Status visibility per team/role/group/member type.
- Status deletion with replacement plan and batch job; workflow rebind with status mapping job.
- Gate registry code and evaluator (launch types `comment_required` and `pr_merged`; field requirements are a field-config effect, F06b), the `422 gate_failed` payload with `extensions.failures[]`, atomic retry, override and importer bypass hooks.
- Custom fields, field config layers, resolver, lifecycle: **moved to F06b** (launch: text, number, date, select, user, checkbox; workspace and team layers; Go fold only).
- Draft/publish integration for domains `workflow` and `fields` (Plus+; auto-publish below Plus), versions, diff, restore.
- SLA pause toggle write-through to 05 (`sla_pause_rules`).
- Admin UIs: workflow list + editor + transition matrix + gate editor (`ui/admin-workflow.md`), team workflow settings, status visibility, issue types page, field catalogue + editor + configuration matrix with live preview (`ui/admin-fields.md`), shared gate prompt dialog for retries.

**Out of scope (owned elsewhere)**
- The generic draft/publish framework tables, `config_versions` writer, rebase engine, epochs helper: Wave 0 F3 (`internal/config`). F06 supplies the domain plug-ins (`Snapshot`, `Validate`, `Apply`).
- Issue write path, `issues_status_guard` trigger, issue create/PATCH handlers (02). F06 supplies `workflow.Engine` and `gates.Evaluator` that 02 calls.
- Roles/permission matrix and atom evaluation (01); F06 supplies `AclReader` that 01's authz step 10 uses.
- SLA policies and pause rule storage (05); rules engine and `gate_types` table + seed (06); blueprint apply (separate feature, uses F06's `Apply` functions); terminology/branding/settings framework (other features).
- Graph workflow editor (Wave 3).

**Links.** UI: `ui/admin-workflow.md`, `ui/admin-fields.md`, `ui/issue-create.md`, `ui/issue-detail.md` (gate dialog). ADR-008 (authorization), ADR-010 (API style), ADR-012 (sync engine). Data model: 03 tables `workflows, statuses, workflow_transitions, workflow_transition_acl, workflow_gates, team_issue_types, status_visibility, status_deletion_plans, custom_field_defs, custom_field_options, field_configs, effective_field_configs, field_change_jobs, field_change_backups, field_requirement_exemptions, config_references, team_role_defaults, project_role_defaults`.

## 2. Dependencies

### 2.1 Consumed

| From | Interface | Assumption |
|---|---|---|
| F2 contract | `contract/common.yaml` components: schemas `Problem`, `PageInfo`; parameters `First`, `After`, `IfNoneMatch`, `IdempotencyKey`; responses `Unauthenticated`, `Forbidden`, `NotFound`, `Conflict`, `ValidationFailed`, `RateLimited`, `EntitlementRequired` | names as in `12-api-conventions.md` section 7; F06 contract refs them as `./common.yaml#/components/...` |
| F00 core | `config.Engine` (F00 2.2: `Open(ctx, tx, Subject, by)`, `Save(ctx, tx, id, doc, expectedVersion, by)`, `Validate`, `Publish(ctx, tx, id, comment, by)`, `Discard`, `Restore`, `Rebase`, `DirectPublish(ctx, tx, Subject, doc, by)` for plans without `draft_publish`), `config.Bump(ctx, tx, ws, kind)`, the `config.Domain` plug-in interface of F00 (F06 implements it for `workflow` and `fields`; see 2.2), generic rebase | F3 implements steps 1,2,6 of 03 section 4.4; F06 implements 3-5 per domain |
| F00 core | `events.Begin(ctx, tx, UnitOpts).Emit(ctx, Event)` (alias `events.Emit(tx, evt)` accepted by F00 2.3), `events.EmitDetached(ctx, db.DB, Event) error` (own short transaction, best effort; **request to F00, work unit F00-U40 in INTEGRATION-REPORT**, needed for `gate.failed`), `jobs.Enqueue(ctx, tx, kind, payload, opts)`, `entitlements.Service`: `Check(ctx, ws, key) error`, `Limit(ctx, ws, key) (n int64, limited bool)`, `settings.Get`/`GetAt` (F00 2.3), `Event.Audit` / `Unit.AuditOnly` instead of `audit.Log` | signatures per F00 (canonical) |
| F00 / F02 | `authz.Authorizer.Can(ctx, actor, atom, scope) (Decision, error)` (use `.Allow`; `Require` for 403/404 mapping); **request**: `authz.FieldMatrix(ctx, actor Actor, scope Scope, keys []string) (map[string]FieldAccess, error)` with `FieldAccess{View, Edit bool}` (one indexed query per request, handles open-by-default and closure per `permissions.md` 1.6); `authz.EvaluateForRole(ctx, roleID uuid, scope, keys) map[string]FieldAccess` (matrix preview); `roles.Holds(ctx, userID, roleID, teamID) bool`; `groups.IsMember(ctx, userID, groupID) bool`; hooks on role/group deletion | |
| 02 | `issues.port.SystemMoveStatus(ctx, tx, issueIDs []uuid, toStatusID uuid, via string) (moved int, err error)` (normal write path, emits `issue.status_changed` actor `system`, bypass gates, bulk-optimised); `issues.port.SystemPatchCustom(ctx, tx, jobID, issueIDs, fieldID, fn func(old json.RawMessage) (new json.RawMessage, ok bool))`; table `issues(status_id)` index (confirmed by 05 section 4.10); GIN on `issues.custom`; filter evaluator `filter.Match(ast, IssueSnapshot) bool` and `filter.ToSQL`; job `issues.recompute_status_category`; `issue_types`, `issue_type_rules`, `issue_templates` tables; PATCH body accepts optional `gate_override {reason}` and `comment {body_json, visibility}` (**request**: needed for atomic retry of `comment_required`) | |
| 04 | `projects(workspace_id,id)`; `ProjectService.Exists` | |
| 05 | `sla.SetStatusPause(ctx, tx, statusID uuid.UUID, appliesTo, reasonKey string, enabled bool, source string) (affectedOpen int, err error)` (F15 2.2; F06 passes `source="workflow_publish"` or `"status_deletion_plan"`); `GET /v1/sla/pause-rules?status_id=`; `sla.PauseRulesForStatus(ctx, statusID) []PauseRule`; refusal on delete when a current policy version references the status (`sla.StatusReferenced(ctx, statusID) bool`) | workspace-scope rules (D-sd-12) |
| 06 | table `gate_types` (seed: `required_fields`, `role_in`, `pr_merged`, `comment_required`), F20 `git.GitLinkReader.MergedPRs(ctx, ws, issueID, providers []string) ([]GitLinkRef, error)` and `OpenPRCount(ctx, ws, issueID) (int, error)` (F20 2.2) for the `pr_merged` gate instead of querying `git_links` directly (the SQL at 8.x remains the implementation reference; table read allowed read-only), `jobs`, `import.bypass_gates` atom | `gate_types.params_schema` is authoritative for `workflow_gates.config` |
| Each config referrer (rules, saved views, widgets, webhooks, templates, SLA, macros, channel routes) | `refs.Replace(...)` (03 3.16) and **request** `refs.Remapper` registration: `Remap(ctx, tx, targetType, oldID, newID uuid) (changed int, err error)` for auto-remap on status deletion | |

### 2.2 Provided (Go, exact signatures)

```go
package workflow // internal/workflow/engine

type WorkflowRef struct {
    WorkflowID uuid.UUID
    Epoch      int64 // config_epochs.workflow_epoch at load
}

type Engine interface {
    // team_issue_types lookup; ErrTypeNotEnabled when disabled/missing.
    ResolveWorkflow(ctx context.Context, q DBTX, teamID, issueTypeID uuid.UUID) (WorkflowRef, error)
    InitialStatus(ctx context.Context, q DBTX, wf WorkflowRef) (Status, error)
    // Mode + edge + ACL + gates + field requirements for one status change or create.
    // Pure read; never writes. Called by 02 inside the write transaction (R11).
    CheckChange(ctx context.Context, q DBTX, in ChangeInput) (*ChangeDecision, error)
    // Allowed target statuses for the actor, for UI pickers and GET /v1/teams/{id}/transitions.
    AllowedMoves(ctx context.Context, q DBTX, in MovesInput) ([]Move, error)
    // Proposal for the type-change / rebind mapping dialog (by category, then by name).
    ProposeStatusMapping(ctx context.Context, q DBTX, fromWF, toWF uuid.UUID) ([]StatusPair, error)
    // Hidden statuses for the actor within a team (pickers, columns, filters).
    HiddenStatusIDs(ctx context.Context, q DBTX, actor Actor, teamID uuid.UUID) (map[uuid.UUID]struct{}, error)
}

type ChangeInput struct {
    Create      bool
    TeamID, IssueTypeID uuid.UUID
    IssueID     uuid.UUID          // zero on create
    FromStatusID *uuid.UUID        // nil on create
    ToStatusID  uuid.UUID
    Before, After IssueState       // After = proposed state with the whole PATCH applied (atomic retry)
    NewComment  *CommentInput      // from request body, may be nil
    Actor       Actor
    Via         string             // ui,drag,api,bulk,rule,git,macro,import
    Override    *Override          // {Reason string}; requires gate.override
    BypassGates bool               // default false; importer private path with import.bypass_gates AND an active import bypass grant (F21 s17); audited as gate.bypassed + gate.bypass_recorded
}

type ChangeDecision struct {
    Allowed    bool
    DenyReason string        // "", "status_not_in_workflow", "transition_not_allowed", "transition_acl"
    Failures   []GateFailure // empty when Allowed
    Overridden []uuid.UUID   // gate ids bypassed by Override
    TransitionID *uuid.UUID
}

// AclReader is called by 01 authz (step 10) for atom workflow.transition.<from>.<to>.
type AclReader interface {
    TransitionAllowed(ctx context.Context, q DBTX, actor Actor, teamID, workflowID uuid.UUID, from *uuid.UUID, to uuid.UUID) (bool, error)
}
```

```go
package gates // internal/gates (registry + evaluator; gate_types table seeded by 06)

type Type interface {
    Key() string
    SchemaVersion() int
    Validate(cfg json.RawMessage) error                 // JSON-schema + semantic (field exists, role exists)
    RequiresEntitlement() string                        // "" or "integrations_git"
    ApplicableOn() []string                             // "transition","create"
    Evaluate(ctx context.Context, q DBTX, ch *Change, g Gate) (Result, error)
}
type Result struct { Passed bool; Missing []Missing; Message string }
type Missing struct { Field string `json:"field"`; Reason string `json:"reason"`; Detail map[string]any `json:"detail,omitempty"` }
type GateFailure struct { GateID uuid.UUID; GateType, Message string; Missing []Missing } // the `gates[]` shape wins over F00 `GateInfo` (additive; owner-approved Dec 5 2026, batch 44, B44-14)

func Register(t Type)                                   // called from init() of each file
type Evaluator interface {
    Evaluate(ctx context.Context, q DBTX, ch *Change) (*Outcome, error) // evaluates ALL applicable gates, no short-circuit
}
type Outcome struct { Failures []GateFailure; Overridden []uuid.UUID; Bypassed []uuid.UUID }
```

```go
package fieldcfg // internal/fieldcfg

type Resolver interface {
    // Cached, per (team, type); no per-user data.
    Effective(ctx context.Context, q DBTX, teamID uuid.UUID, issueTypeID *uuid.UUID) (*Effective, error)
    // Per-user view of Effective (visibility, edit rights, customer flags, labels in lang).
    ForActor(ctx context.Context, e *Effective, a ActorView, issue *IssueView) ([]ResolvedField, error)
    // Server validation used by 02 on create/update/transition and by imports.
    Missing(ctx context.Context, q DBTX, in RequirementInput) ([]gates.Missing, error)
    // Defaults for create: static, current_user, team_default, role_default.
    Defaults(ctx context.Context, q DBTX, in DefaultsInput) (map[string]json.RawMessage, error)
}

package fieldplug // implements F00 config.Domain (exact F00 signatures) for domains 'workflow' and 'fields'
// F00 2.2 (canonical; F06 does not define its own Domain):
//   Name() string                                   // "workflow" | "fields"
//   Snapshot(ctx, q db.Querier, ws uuid.UUID, s config.Subject) (json.RawMessage, error)
//   Validate(ctx, q db.Querier, ws uuid.UUID, s config.Subject, doc json.RawMessage) (config.Validation, error)
//   Apply(ctx, tx db.Tx, u *events.Unit, ws uuid.UUID, s config.Subject, live, draft json.RawMessage) (config.Applied, error) // same tx as version insert; Applied{Diff, DiffSummary, Epochs}
//   EntitlementKey() string                         // "draft_publish"
// config.Subject{Domain string; ID uuid.UUID} (ID nil for fields). Documents stay json.RawMessage; the typed Doc of F06 is decoded inside the package.
```

Events emitted and REST: sections 4-5. Sync-store entities provided to the UI: section 9.

## 3. Data

Tables are owned by 03 (see header). F06 creates **no new tables**. Requests (never redefinitions):

| To | Request | Reason |
|---|---|---|
| 03 (migration file) | none structural; F06 uses migrations 0002-0007 and 0010 as written (module folder `db/migrations/wfc/`) | |
| 03 `statuses` | confirm partial unique `(workflow_id) WHERE is_default AND deleted_at IS NULL` is `DEFERRABLE INITIALLY DEFERRED` so a default swap works in one transaction | publish applier swaps defaults |
| 03 `workflow_transitions` | same: unique `(workflow_id, from_status_id, to_status_id)` `DEFERRABLE INITIALLY DEFERRED` | edge replacement in one publish |
| 03 `workflow_gates` | add index `(workspace_id, workflow_id, is_enabled)` for the `gates.max` entitlement count | limits |
| 02 `issues` | index `(workspace_id, status_id) INCLUDE (issue_type_id)` (for status deletion batches grouped per type) | section 8.5 |
| 02 `issues` | PATCH `custom.<key>` returns `409 field_locked` while a `field_change_jobs` row for that field is `queued/running` (F06 exposes `fields.IsLocked(ctx, fieldID) bool`, cached 5 s) | convert consistency |
| 06 `jobs` | kinds in section 8.9 | registry (R18) |

Migration ordering: F06 code needs 03 migrations `0002`..`0007`, `0010` and 06 `gate_types` (migration `0009_rules_core`) before `0003_transitions_acl_gates`. Seed loader for blueprint workflows/fields is in the blueprint feature; F06 unit 18 provides test fixtures only.

**Deviations from 03 (decided here, see D-F06-2 and D-F06-4):**
1. Custom field **definitions and options are not part of the `fields` draft document**; they apply immediately (they are inert until configured, defaults `is_visible=false`). The `fields` draft carries `field_configs` and `backfills` only. The `config_versions.snapshot` of domain `fields` additionally stores `defs_digest` (sha256 of defs+options) for the diff viewer.
2. `team_issue_types` and `status_visibility` are edited by their own endpoints (immediate), not carried in the workflow draft. The workflow draft carries workflow, statuses, transitions, ACL, gates, `sla_pause_status_ids`, `deletions`.

## 4. API contract

All endpoints are under `/v1`, JSON, snake_case, `application/problem+json` errors (`12-api-conventions.md` section 7). Auth: Bearer. Workspace from token or `X-Draqen-Workspace`. Mutations honour `Idempotency-Key` (24 h). Cost: `x-cost` is rate-limit points (1 per returned object by default).

### 4.1 Endpoint catalogue

| Method path | Atoms (all) | Entitlement | Cost | Notes |
|---|---|---|---|---|
| `GET /v1/issue-types` | `issue_type.read` | | 1/obj | `include_archived` |
| `POST /v1/issue-types` | `issue_type.manage` | `issue_types_custom` | 5 | immediate; `issue_type.created` |
| `PATCH /v1/issue-types/{id}` | `issue_type.manage` | `issue_types_custom` | 5 | `expected_version`; hierarchy via `allowed_parent_ids`,`allowed_child_ids` |
| `POST /v1/issue-types/{id}/archive` / `restore` | `issue_type.manage` | | 5 | blocked by `issue_type.in_use_default` when it is the only enabled type of a team |
| `GET /v1/workflows` | `workflow.read` | | 1/obj | usage counts (teams, types, issues) |
| `POST /v1/workflows` | `workflow.edit` | `workflow_custom` + limit `workflows.max` | 10 | `clone_from_workflow_id` copies statuses (new ids) |
| `GET /v1/workflows/{id}` | `workflow.read` | | 5 | live + `draft` summary; `?include=draft` returns full draft |
| `PATCH /v1/workflows/{id}` | `workflow.edit`; ops `transition.*`,`acl.*` also `workflow.transitions.edit`; `gate.*` also `gate.manage`; `status.set_sla_pause` also `sla.policy.manage` | `workflow_custom`; gates: `gates` | 10 | applies typed ops to the open draft (creates it); Plus+: returns draft; below Plus: auto-publishes |
| `POST /v1/workflows/{id}/validate` | `workflow.edit` | | 20 | full validation, updates `config_drafts.validation` |
| `POST /v1/workflows/{id}/publish` | `workflow.publish` | `draft_publish` | 50 | `expected_draft_version`, `comment`; `200` or `409 conflict` (generic code; `extensions.current` is `{draft_id, status: "conflicted"}`; owner RULE 3, Dec 20 2026) |
| `DELETE /v1/workflows/{id}/draft` | `workflow.edit` | | 5 | emits `config_draft.discarded` |
| `POST /v1/workflows/{id}/archive` / `restore` | `workflow.edit` | | 5 | archive blocked while bound |
| `GET /v1/workflows/{id}/versions` | `config.version.read` | | 1/obj | keyset |
| `POST /v1/workflows/{id}/versions/{number}/restore` | `config.version.restore` + `workflow.publish` | `draft_publish` | 50 | opens draft from snapshot; Plus+ publishes on separate call |
| `GET /v1/workflows/{id}/status-mapping?to={wf}` | `workflow.read` | | 5 | `ProposeStatusMapping` |
| `GET /v1/gate-types` | `gate.read` | `gates` | 1 | metadata + JSON schemas for the editor |
| `GET /v1/teams/{id}/issue-types` | `workflow.read` | | 5 | enabled types with workflow id, template, SLA policy |
| `PUT /v1/teams/{id}/issue-types` | `issue_type.enable` (+`team.settings.workflow.edit` for default workflow) | `issue_types_custom` | 20 | replace-set; rebind with existing issues needs `status_mapping` |
| `GET /v1/teams/{id}/transitions?type=&from_status_id=` | `workflow.read` | | 2 | allowed moves for caller; customers get own subset |
| `GET /v1/statuses/{id}/visibility` / `PUT` | `workflow.read` / `workflow.status.visibility.manage` | `workflow_custom` | 5 | team-scoped body |
| `POST /v1/statuses/{id}/delete-plan` | `workflow.status.delete` | `workflow_custom` | 20 | `dry_run` returns impact only |
| `GET /v1/status-deletion-plans/{id}` | `workflow.status.delete` | | 1 | progress |
| `POST /v1/status-deletion-plans/{id}/execute` / `cancel` | `workflow.status.delete` | | 5 | `202` + `job_id` |
| `GET /v1/fields` | `field.definition.read` | | 1/obj | built-in registry + custom + role; `kind`, `include_archived` |
| `POST /v1/fields` | `field.definition.manage` (+`role_field.manage` if role) | `custom_fields` + limit `custom_fields.max` | 5 | immediate |
| `GET /v1/fields/{id}` | `field.definition.read` | | 1 | |
| `PATCH /v1/fields/{id}` | `field.definition.manage` | | 5 | `expected_version`; type immutable here; `is_indexed` toggles job |
| `PUT /v1/fields/{id}/options` | `field.definition.manage` | | 10 | replace list keeping ids; omitted ids are archived |
| `POST /v1/fields/{id}/archive` / `restore` | `field.definition.manage` | | 5 | |
| `POST /v1/fields/{id}/convert-preview` | `field.convert` | `custom_fields` | 100 | `200` or `202 {job_id}` above 20k values |
| `POST /v1/fields/{id}/convert` | `field.convert` | | 100 | `job_id` of a previewed job |
| `POST /v1/fields/{id}/backfill` | `field.backfill` | | 100 | `dry_run` returns counts |
| `GET /v1/fields/{id}/usage` | `field.usage.read` | | 20 | |
| `GET /v1/field-change-jobs/{id}` / `POST .../rollback` / `POST .../cancel` | `field.convert` or `field.backfill` | | 1/5 | |
| `GET /v1/field-configs?scope=&team_id=&issue_type_id=` | `field.config.read` + `field.definition.read` | | 20 | matrix rows with effective value + source + draft overlay |
| `PUT /v1/field-configs` | `field.config.edit` | `custom_fields` | 10 | draft cells at one scope; below Plus auto-publishes |
| `POST /v1/field-configs/validate` | `field.config.edit` | | 20 | |
| `POST /v1/field-configs/publish` | `field.config.publish` | `draft_publish` | 50 | `202` when backfills pending |
| `DELETE /v1/field-configs/draft` | `field.config.edit` | | 5 | |
| `GET /v1/field-configs/versions`, `POST /v1/field-configs/versions/{number}/restore` | `config.version.read`, `config.version.restore` | `draft_publish` | | |
| `GET /v1/field-configs/role-access?role_id=\|member_type=` | `field.config.read` + `role.read` | | 5 | feeds the preview role selector |
| `GET /v1/teams/{id}/create-config?type=` | `field.config.read` | | 5 | ETag, `If-None-Match` -> `304` |
| `GET /v1/issues/{id}/field-config` | `field.config.read` | | 5 | ETag; includes `editable` per field; **batch 33 proposal:** `?for=menu` returns the "More properties" projection (fields that are not top-level menu items, editable for the actor, with `label`, `type`, `required`, `value_summary`; no hidden field is ever listed), unit F06-42 |
| `GET/PUT /v1/teams/{id}/role-defaults`, `GET/PUT /v1/projects/{id}/role-defaults` | `role_field.defaults.manage` (read: `field.config.read`) | | 5 | |

Gate override and retry use the issue endpoints of 02 (`PATCH /v1/issues/{id}` with `gate_override`, `comment`); the `gate.override` atom is checked by F06's evaluator, not by a separate endpoint (the catalogue guard `POST /v1/issues/{id}/gate-override` is therefore **not built**; D-F06-7).

### 4.2 Workflow draft ops (body of `PATCH /v1/workflows/{id}`)

```json
{"expected_draft_version": 7, "ops": [ {"op": "status.add", "args": {...}} ], "validate": true}
```
Client may supply UUIDv7 `id`s for new objects (optimistic UI); the server rejects ids already used.

| `op` | `args` | Notes |
|---|---|---|
| `workflow.update_meta` | `{name_i18n?, description_i18n?}` | |
| `status.add` | `{id?, name_i18n, category, color?, customer_label?, description_i18n?, after_status_id?}` | max 30 live |
| `status.update` | `{id, name_i18n?, category?, color?, customer_label?, description_i18n?, is_default?, system_key?}` | `is_default` true clears the previous default |
| `status.reorder` | `{id, after_status_id: uuid\|null}` | fractional `sort_key` computed server side |
| `status.remove` | `{id, plan_id?}` | never-published status: removed from the doc; published status: needs `plan_id` of a `completed` plan |
| `status.set_sla_pause` | `{id, enabled, applies_to?: "resolution", reason_key?: "waiting_on_customer"}` | stored in `sla_pause_status_ids`; applied at publish (R3) |
| `transition.upsert` | `{id?, from_status_id: uuid\|null, to_status_id, name_i18n?, is_enabled?, access_mode?}` | |
| `transition.bulk_set` | `{cells: [{from_status_id, to_status_id, enabled}], mode?: "allow_all"\|"linear"\|"clear"}` | matrix toggles; `linear` = each status to its category successors |
| `transition.remove` | `{id}` | cascades ACL + gates in the doc |
| `acl.set` | `{transition_id, access_mode, entries: [{subject_type, role_id?, group_id?, member_type?, effect}]}` | replaces entries |
| `gate.upsert` | `{id?, transition_id, gate_type, config, when_filter?, message_i18n?, position?, is_enabled?}` | validated against `gate_types.params_schema` |
| `gate.remove` | `{id}` | |

#### 4.2.1 Op errors

Approved code table: lane C DECISIONS, entry of Dec 15 2026 (approved Dec 20 2026, B88-CODETABLE1). Op errors answer `validation_failed` with HTTP 422 (api #251): rejected ops (including `ops` not 1..200 and an op without `op` or `args`), publish blocked by validation, `workflow.status_remove_needs_plan`, `workflow.archived` and `workflow.restore_deleted_status`. Malformed shape stays HTTP 400: invalid JSON, unknown fields, unknown or undecodable op keys, bad uuid, missing `expected_draft_version`, publish `comment` over 500 characters. Platform errors such as `config.document_invalid` also stay 400. The code is in `fields[].code`. The i18n key of each code is `errors.<code>.message` (RULE-61); `params` are shown in brackets.

| Code | Raised when | Op |
|---|---|---|
| `workflow.op_unknown` | `op` is not one of the 12 ops | any |
| `workflow.op_args_invalid` | args missing, wrong shape or wrong value; also `ops` not 1 to 200 items (catch-all) | any |
| `workflow.id_in_use` | a client-supplied id is already used by a status, transition or gate (also by a deleted status of this draft) | `status.add`, `transition.upsert`, `gate.upsert` |
| `workflow.status_not_found` | an op names a status that is not in the draft (`id`, `after_status_id`, `from_status_id`, `to_status_id`) | status and transition ops |
| `workflow.transition_not_found` | the op names a transition that is not in the draft | `acl.set`, `gate.upsert` |
| `workflow.status_name_in_use` | the name (case-insensitive) is used by another status of the draft; an identical replayed `status.add` is a no-op | `status.add`, `status.update` (rename) |
| `workflow.remove_default_status` | the status is the default (swap the default first, in the same draft; RULE-32) | `status.remove` |
| `workflow.status_remove_needs_plan` | a published status without a `completed` deletion plan; also reported at publish as a `fields[]` entry | `status.remove` |
| `workflow.transition_invalid` | the same status on both ends of the edge | `transition.upsert` |
| `workflow.transition_duplicate` | the `(from, to)` edge already exists under another id | `transition.upsert` |
| `workflow.system_key_taken` | the `system_key` is held by another status | `status.update` |
| `workflow.too_many_statuses` | more than 30 live statuses (RULE-1); also a validation code (03 3.32) | `status.add` |

Rules for this list:

- `status.update` checks name uniqueness: renaming a status to a name that another live status of the draft has (case-insensitive) answers `workflow.status_name_in_use`, like `status.add`. This replaces the earlier behaviour where a rename to a used name passed until the unique index (03 3.2) rejected it at publish. This is a code change (finding of note 4 of the table); the api follows in its own unit.
- Not public codes (RULE 1 of the table): a gate whose `transition_id` differs from the transition that holds it (A5), a missing validation fact (`teams`, `role_exists`, `group_exists`, removed-status counts; A6, A7), exhausted fractional `sort_key` space (B11) and a corrupt STORED draft document (C2, stored part). Each answers the generic internal error with no code and no i18n key; the server logs the detail and fails closed. For B11 the server also rebalances the sort keys and logs it. A bad SUBMITTED draft document stays a public validation error (`workflow.document_invalid`).
- `workflow.archived` (publish of an archived workflow), `workflow.one_rebind_per_request` (a PUT of issue types asks for more than one rebind, RULE-29) and `workflow.restore_deleted_status` (RULE-58) are public codes of the neighbouring publish and team-type endpoints.
- Publish on a conflicted draft answers the generic `conflict` (409) with `extensions.current {draft_id, status: "conflicted"}`; there is no `draft_conflicted` code.
- `GET` of cycle settings that cannot be read answers the generic `service_unavailable` (503); there is no `cycles_policy_unavailable` code.
- Generic field codes (`fields[].code` of `validation_failed`, keys `errors.field.<code>`): `invalid`, `invalid_uuid`, `invalid_json`, `too_large`, `too_many_items`, `invalid_enum`, `invalid_type`, `invalid_date`; plus the documented `required`, `duplicate`, `unknown_reference` and `too_long`. An unseen `team_id` answers `unknown_reference`; an over-length name, description or `q` answers `too_long`; there is no `length`, `workflow.comment_too_long` or `workflow.page_invalid` code (use `too_long` and `invalid`).
- Feature-prefixed field codes owned by other modules: `workflow.invalid_subject` (visibility subject of the issue-type PUT, module `teamtypes`), `releases.not_supported`, `releases.scope_ids_unexpected`, `releases.unexpected` (module `releases`, F11).
- Constants that were never used (`workflow.not_found`, `issue_type.not_found`) are removed; handlers use the generic `not_found`.

### 4.3 `gate_failed` payload (HTTP 422, `application/problem+json`)

`code=gate_failed`. `extensions.gate` is the primary (first by gate `position`, equal positions by the lowest gate id: X8, owner-approved Dec 5 2026, batch 44) failure and is what 12-api-conventions calls `gate`; its `rule_id` key is superseded by `gate_id`/`gate_type` (03 3.5). `extensions.gates` lists every failing gate so one retry fixes all. **Wire contract (round 3, W-M2):** `extensions.failures[]` is the new list; each element is `{kind: gate | requirement | acl | workflow, ...}` (a gate failure keeps the `gate_id`, `gate_type`, `message`, `missing[]` keys; a requirement failure replaces the zero-UUID pseudo gate; `acl` and `workflow` carry `reason`). `gate` and `gates` stay one release as aliases of the first and of all `kind=gate` elements.

```json
{
  "type": "https://docs.draqen.dev/errors/gate_failed",
  "code": "gate_failed", "status": 422, "request_id": "01JF...",
  "message": "Resolve needs a resolution and a customer comment.",
  "extensions": {
    "transition": {"from_status_id": "0194...a1", "to_status_id": "0194...c7"},
    "gate": {"gate_id": "0194...e2", "gate_type": "required_fields",
             "message": "Choose a resolution before resolving.",
             "missing": [{"field": "builtin:resolution", "reason": "required"}]},
    "gates": [
      {"gate_id": "0194...e2", "gate_type": "required_fields", "message": "Choose a resolution before resolving.",
       "missing": [{"field": "builtin:resolution", "reason": "required"}]},
      {"gate_id": "0194...e3", "gate_type": "comment_required", "message": "Tell the customer what you need.",
       "missing": [{"field": "comment", "reason": "comment_missing", "detail": {"visibility": "external", "min_length": 5}}]}
    ],
    "prompt": {
      "fields": [{"field": "builtin:resolution", "type": "select", "options_ref": "resolutions"}],
      "comment": {"visibility": "external", "min_length": 5},
      "can_override": false
    },
    "retry": "Resend the same PATCH with status_id, the listed fields and comment; it is applied atomically."
  }
}
```
Field naming in `missing[].field`: `builtin:<key>`, `custom:<key>`, `comment`, `role`, `pr`. Reasons: `required, invalid, not_exempt, role_not_allowed, no_merged_pr, comment_missing, comment_too_short, comment_not_new, unknown_gate_type`.
Other business errors: `403 forbidden` with `extensions.reason="transition_acl"`; `422 validation_failed` with `fields[].code` in (`transition_not_allowed`, `status_not_in_workflow`, `not_enabled_in_team`); `409 field_locked` is a conflict, not a validation code. A type that is not enabled for the team is `422 validation_failed` with code `not_enabled_in_team` (RULE-5 spelling; the earlier `type_not_enabled` is dropped, RULE-28 and RULE-53 read the same).

### 4.4 Resolved field element (create-config / field-config)

`GET /v1/teams/{id}/create-config?type=<issue_type_id|key>` -> `{team_id, issue_type_id, fields_epoch, etag, items: [ResolvedField], defaults: {"<field>": value}, groups: ["people","classification","planning","effort_dates","versions_env","custom","customer"]}`. `ResolvedField` = the `effective_field_configs.fields.items[]` shape (03 3.12) plus per-user: `label` (string in caller's language chain), `help`, `visible`, `editable` (bool), `required_on_create`, `required_always`, `required_on_transition: {status_ids, status_categories}`, `exempt` (issue endpoint only), `options` (select types, non-archived unless the issue already holds the value), `archived`. `GET /v1/issues/{id}/field-config` returns the same list for that issue's team/type and caller, plus `transitions_requirements: [{to_status_id, fields: ["builtin:resolution_notes"], gates: [{gate_id, gate_type, summary_key}]}]` for pre-prompting. Caching (amended Dec 23 2026, api PR 247): `ETag: W/"<hash>"` where `<hash>` is a hash of the canonical response body as this caller sees it, excluding `fields_epoch` and `etag`. It therefore changes only when what the caller sees changes (never for a hidden field or an unrelated workspace epoch bump) and differs between roles, member types and languages. Reason: a change to a field hidden from the caller must not change their ETag, or conditional requests would leak it. `Cache-Control: private, max-age=0, must-revalidate`; `304` supported. The `etag` body property carries the same value.

### 4.5 OpenAPI 3.1 fragments

`contract/workflow.yaml`:

```yaml
openapi: 3.1.0
info: {title: Draqen workflow API (F06), version: 1.0.0}
servers: [{url: /v1}]
tags: [{name: issue-types}, {name: workflows}, {name: statuses}, {name: team-workflow}, {name: gates}]
paths:
  /issue-types:
    get:
      tags: [issue-types]
      operationId: listIssueTypes
      x-permissions: [issue_type.read]
      x-cost: 1/obj
      parameters:
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
        - {$ref: './common.yaml#/components/parameters/First'}
        - {$ref: './common.yaml#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/IssueTypePage'}}}}
        '401': {$ref: './common.yaml#/components/responses/Unauthenticated'}
        '403': {$ref: './common.yaml#/components/responses/Forbidden'}
    post:
      tags: [issue-types]
      operationId: createIssueType
      x-permissions: [issue_type.manage]
      x-entitlement: issue_types_custom
      x-cost: 5
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/IssueTypeInput'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/IssueType'}}}}
        '400': {$ref: './common.yaml#/components/responses/ValidationFailed'}
        '402': {$ref: './common.yaml#/components/responses/EntitlementRequired'}
        '403': {$ref: './common.yaml#/components/responses/Forbidden'}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /issue-types/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    patch:
      tags: [issue-types]
      operationId: updateIssueType
      x-permissions: [issue_type.manage]
      x-entitlement: issue_types_custom
      x-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/IssueTypePatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/IssueType'}}}}
        '404': {$ref: './common.yaml#/components/responses/NotFound'}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /issue-types/{id}/archive:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [issue-types]
      operationId: archiveIssueType
      x-permissions: [issue_type.manage]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/IssueType'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /issue-types/{id}/restore:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [issue-types]
      operationId: restoreIssueType
      x-permissions: [issue_type.manage]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/IssueType'}}}}
  /workflows:
    get:
      tags: [workflows]
      operationId: listWorkflows
      x-permissions: [workflow.read]
      x-cost: 1/obj
      parameters:
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
        - {$ref: './common.yaml#/components/parameters/First'}
        - {$ref: './common.yaml#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/WorkflowPage'}}}}
    post:
      tags: [workflows]
      operationId: createWorkflow
      x-permissions: [workflow.edit]
      x-entitlement: workflow_custom
      x-cost: 10
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name_i18n]
              properties:
                name_i18n: {$ref: '#/components/schemas/I18n'}
                description_i18n: {$ref: '#/components/schemas/I18n'}
                clone_from_workflow_id: {type: string, format: uuid}
                seed: {type: string, enum: [software, support, blank]}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/Workflow'}}}}
        '402': {$ref: './common.yaml#/components/responses/EntitlementRequired'}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /workflows/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [workflows]
      operationId: getWorkflow
      x-permissions: [workflow.read]
      x-cost: 5
      parameters: [{name: include, in: query, schema: {type: string, enum: [draft]}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Workflow'}}}}
        '404': {$ref: './common.yaml#/components/responses/NotFound'}
    patch:
      tags: [workflows]
      operationId: patchWorkflowDraft
      description: Applies typed ops to the open draft (created if absent). Below the draft_publish plan the draft is validated and published in the same transaction and `published` is true.
      x-permissions: [workflow.edit]
      x-permissions-by-op: {'transition.*': [workflow.transitions.edit], 'acl.*': [workflow.transitions.edit], 'gate.*': [gate.manage], 'status.set_sla_pause': [sla.policy.manage]}
      x-entitlement: workflow_custom
      x-cost: 10
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/DraftPatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DraftResult'}}}}
        '403': {$ref: './common.yaml#/components/responses/Forbidden'}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /workflows/{id}/validate:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [workflows]
      operationId: validateWorkflowDraft
      x-permissions: [workflow.edit]
      x-cost: 20
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Validation'}}}}
  /workflows/{id}/publish:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [workflows]
      operationId: publishWorkflowDraft
      x-permissions: [workflow.publish]
      x-entitlement: draft_publish
      x-cost: 50
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_draft_version]
              properties:
                expected_draft_version: {type: integer}
                comment: {type: string, maxLength: 500}
      responses:
        '200': {description: Published, content: {application/json: {schema: {$ref: '#/components/schemas/PublishResult'}}}}
        '409': {description: Draft conflicted or base version changed, content: {application/problem+json: {schema: {$ref: '#/components/schemas/DraftConflict'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /workflows/{id}/draft:
    parameters: [{$ref: '#/components/parameters/Id'}]
    delete:
      tags: [workflows]
      operationId: discardWorkflowDraft
      x-permissions: [workflow.edit]
      x-cost: 5
      responses:
        '204': {description: Discarded}
  /workflows/{id}/archive:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [workflows]
      operationId: archiveWorkflow
      x-permissions: [workflow.edit]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Workflow'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /workflows/{id}/restore:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [workflows]
      operationId: restoreWorkflow
      x-permissions: [workflow.edit]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Workflow'}}}}
  /workflows/{id}/versions:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [workflows]
      operationId: listWorkflowVersions
      x-permissions: [config.version.read]
      x-cost: 1/obj
      parameters:
        - {$ref: './common.yaml#/components/parameters/First'}
        - {$ref: './common.yaml#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/VersionPage'}}}}
  /workflows/{id}/versions/{number}/restore:
    parameters:
      - {$ref: '#/components/parameters/Id'}
      - {name: number, in: path, required: true, schema: {type: integer, minimum: 1}}
    post:
      tags: [workflows]
      operationId: restoreWorkflowVersion
      x-permissions: [config.version.restore, workflow.publish]
      x-entitlement: draft_publish
      x-cost: 50
      responses:
        '200': {description: Draft opened from snapshot, content: {application/json: {schema: {$ref: '#/components/schemas/DraftResult'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /workflows/{id}/status-mapping:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [workflows]
      operationId: proposeStatusMapping
      x-permissions: [workflow.read]
      x-cost: 5
      parameters: [{name: to, in: query, required: true, schema: {type: string, format: uuid}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [pairs], properties: {pairs: {type: array, items: {$ref: '#/components/schemas/StatusPair'}}}}}}}
  /gate-types:
    get:
      tags: [gates]
      operationId: listGateTypes
      x-permissions: [gate.read]
      x-entitlement: gates
      x-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/GateType'}}}}}}}
  /teams/{id}/issue-types:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [team-workflow]
      operationId: getTeamIssueTypes
      x-permissions: [workflow.read]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/TeamIssueTypes'}}}}
    put:
      tags: [team-workflow]
      operationId: putTeamIssueTypes
      x-permissions: [issue_type.enable]
      x-entitlement: issue_types_custom
      x-cost: 20
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/TeamIssueTypesInput'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/TeamIssueTypes'}}}}
        '202': {description: Rebind accepted, mapping job queued, content: {application/json: {schema: {$ref: '#/components/schemas/JobRef'}}}}
        '409': {description: version conflict or workflow.unmapped_issues (body lists required_mapping), content: {application/problem+json: {schema: {$ref: '#/components/schemas/UnmappedProblem'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /teams/{id}/transitions:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [team-workflow]
      operationId: getAllowedTransitions
      x-permissions: [workflow.read]
      x-cost: 2
      parameters:
        - {name: type, in: query, required: true, schema: {type: string}, description: issue type id or key}
        - {name: from_status_id, in: query, schema: {type: string, format: uuid}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [workflow_id, mode, moves], properties: {workflow_id: {type: string, format: uuid}, mode: {type: string, enum: [free, strict]}, moves: {type: array, items: {$ref: '#/components/schemas/Move'}}}}}}}
  /statuses/{id}/visibility:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [statuses]
      operationId: getStatusVisibility
      x-permissions: [workflow.read]
      x-cost: 5
      parameters: [{name: team_id, in: query, required: true, schema: {type: string, format: uuid}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/StatusVisibility'}}}}
    put:
      tags: [statuses]
      operationId: putStatusVisibility
      x-permissions: [workflow.status.visibility.manage]
      x-entitlement: workflow_custom
      x-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/StatusVisibility'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/StatusVisibility'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /statuses/{id}/delete-plan:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [statuses]
      operationId: createStatusDeletionPlan
      x-permissions: [workflow.status.delete]
      x-entitlement: workflow_custom
      x-cost: 20
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [replacements]
              properties:
                replacements: {type: array, minItems: 1, items: {$ref: '#/components/schemas/Replacement'}}
                confirm_category_change: {type: boolean, default: false}
                dry_run: {type: boolean, default: false}
      responses:
        '200': {description: Dry-run impact, content: {application/json: {schema: {$ref: '#/components/schemas/StatusDeletionPlan'}}}}
        '201': {description: Plan created, content: {application/json: {schema: {$ref: '#/components/schemas/StatusDeletionPlan'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /status-deletion-plans/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [statuses]
      operationId: getStatusDeletionPlan
      x-permissions: [workflow.status.delete]
      x-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/StatusDeletionPlan'}}}}
  /status-deletion-plans/{id}/execute:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [statuses]
      operationId: executeStatusDeletionPlan
      x-permissions: [workflow.status.delete]
      x-cost: 5
      x-idempotent: true
      responses:
        '202': {description: Queued, content: {application/json: {schema: {$ref: '#/components/schemas/JobRef'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /status-deletion-plans/{id}/cancel:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [statuses]
      operationId: cancelStatusDeletionPlan
      x-permissions: [workflow.status.delete]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/StatusDeletionPlan'}}}}
components:
  parameters:
    Id: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
  responses:
    GateFailed:
      description: A gate blocked the status change (returned by the issue endpoints of F02 using this payload)
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/GateFailedProblem'}
  schemas:
    I18n: {type: object, additionalProperties: {type: string, minLength: 1, maxLength: 200}, minProperties: 1}
    JobRef: {type: object, required: [job_id], properties: {job_id: {type: string, format: uuid}, plan_id: {type: string, format: uuid}}}
    IssueType:
      type: object
      required: [id, key, name, plural_name, level, icon, color, position, version, created_at, updated_at, archived_at]
      properties:
        id: {type: string, format: uuid}
        key: {type: string, pattern: '^[a-z][a-z0-9_]{1,31}$'}
        name: {$ref: '#/components/schemas/I18n'}
        plural_name: {$ref: '#/components/schemas/I18n'}
        description: {type: [string, 'null']}
        icon: {type: string}
        color: {type: string, pattern: '^#[0-9a-fA-F]{6}$'}
        level: {type: integer, minimum: 0, maximum: 9}
        allow_top_level: {type: boolean}
        default_customer_visible: {type: boolean}
        is_system: {type: boolean}
        position: {type: integer}
        allowed_parent_ids: {type: array, items: {type: string, format: uuid}}
        allowed_child_ids: {type: array, items: {type: string, format: uuid}}
        usage: {type: object, properties: {teams: {type: integer}, issues: {type: integer}}}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
    IssueTypeInput:
      type: object
      required: [key, name, plural_name, level]
      properties:
        key: {type: string, pattern: '^[a-z][a-z0-9_]{1,31}$'}
        name: {$ref: '#/components/schemas/I18n'}
        plural_name: {$ref: '#/components/schemas/I18n'}
        description: {type: string}
        icon: {type: string}
        color: {type: string, pattern: '^#[0-9a-fA-F]{6}$'}
        level: {type: integer, minimum: 0, maximum: 9}
        allow_top_level: {type: boolean}
        default_customer_visible: {type: boolean}
        allowed_parent_ids: {type: array, items: {type: string, format: uuid}}
        allowed_child_ids: {type: array, items: {type: string, format: uuid}}
    IssueTypePatch:
      allOf:
        - {$ref: '#/components/schemas/IssueTypeInput'}
        - {type: object, required: [expected_version], properties: {expected_version: {type: integer}, position: {type: integer}}}
      required: [expected_version]
    IssueTypePage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: '#/components/schemas/IssueType'}}
        page_info: {$ref: './common.yaml#/components/schemas/PageInfo'}
    Status:
      type: object
      required: [id, workflow_id, name_i18n, name_default, category, color, is_default, sort_key]
      properties:
        id: {type: string, format: uuid}
        workflow_id: {type: string, format: uuid}
        name_i18n: {$ref: '#/components/schemas/I18n'}
        name_default: {type: string}
        description_i18n: {$ref: '#/components/schemas/I18n'}
        category: {type: string, enum: [triage, backlog, unstarted, started, completed, canceled]}
        color: {type: string, pattern: '^#[0-9A-Fa-f]{6}$'}
        customer_label: {$ref: '#/components/schemas/I18n'}
        system_key: {type: [string, 'null'], enum: [duplicate, reopen_target, null]}
        is_default: {type: boolean}
        sla_pause: {type: object, properties: {enabled: {type: boolean}, applies_to: {type: string}, reason_key: {type: string}}}
        sort_key: {type: string}
        deleted_at: {type: [string, 'null'], format: date-time}
    Subject:
      type: object
      required: [subject_type, effect]
      properties:
        subject_type: {type: string, enum: [role, group, member_type]}
        role_id: {type: string, format: uuid}
        group_id: {type: string, format: uuid}
        member_type: {type: string, enum: [internal, customer, guest]}
        effect: {type: string, enum: [allow, deny]}
    Gate:
      type: object
      required: [id, transition_id, gate_type, config, position, is_enabled]
      properties:
        id: {type: string, format: uuid}
        transition_id: {type: string, format: uuid}
        gate_type: {type: string, enum: [required_fields, role_in, pr_merged, comment_required]}
        config: {type: object}
        config_schema_version: {type: integer}
        when_filter: {type: [object, 'null']}
        message_i18n: {$ref: '#/components/schemas/I18n'}
        position: {type: integer}
        is_enabled: {type: boolean}
    Transition:
      type: object
      required: [id, from_status_id, to_status_id, is_enabled, access_mode]
      properties:
        id: {type: string, format: uuid}
        from_status_id: {type: [string, 'null'], format: uuid}
        to_status_id: {type: string, format: uuid}
        name_i18n: {$ref: '#/components/schemas/I18n'}
        is_enabled: {type: boolean}
        access_mode: {type: string, enum: [everyone, restricted]}
        acl: {type: array, items: {$ref: '#/components/schemas/Subject'}}
        gates: {type: array, items: {$ref: '#/components/schemas/Gate'}}
    WorkflowDoc:
      type: object
      required: [statuses, transitions]
      properties:
        statuses: {type: array, items: {$ref: '#/components/schemas/Status'}}
        transitions: {type: array, items: {$ref: '#/components/schemas/Transition'}}
        sla_pause_status_ids: {type: array, items: {type: string, format: uuid}}
        deletions: {type: array, items: {type: object, properties: {status_id: {type: string, format: uuid}, plan_id: {type: string, format: uuid}}}}
    Workflow:
      type: object
      required: [id, name_i18n, name_default, version, published_version, usage, created_at, updated_at, archived_at]
      properties:
        id: {type: string, format: uuid}
        name_i18n: {$ref: '#/components/schemas/I18n'}
        name_default: {type: string}
        description_i18n: {$ref: '#/components/schemas/I18n'}
        seed_key: {type: [string, 'null']}
        version: {type: integer}
        published_version: {type: integer}
        usage: {type: object, properties: {teams: {type: integer}, issue_types: {type: integer}, issues: {type: integer}}}
        live: {$ref: '#/components/schemas/WorkflowDoc'}
        draft: {$ref: '#/components/schemas/Draft'}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
    WorkflowPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: '#/components/schemas/Workflow'}}
        page_info: {$ref: './common.yaml#/components/schemas/PageInfo'}
    Draft:
      type: object
      required: [id, version, base_version, status, document]
      properties:
        id: {type: string, format: uuid}
        version: {type: integer}
        base_version: {type: integer}
        status: {type: string, enum: [open, publishing, conflicted]}
        document: {$ref: '#/components/schemas/WorkflowDoc'}
        validation: {$ref: '#/components/schemas/Validation'}
        updated_by_id: {type: string, format: uuid}
        updated_at: {type: string, format: date-time}
    DraftOp:
      type: object
      required: [op, args]
      properties:
        op:
          type: string
          enum: [workflow.update_meta, status.add, status.update, status.reorder, status.remove, status.set_sla_pause, transition.upsert, transition.bulk_set, transition.remove, acl.set, gate.upsert, gate.remove]
        args: {type: object}
    DraftPatch:
      type: object
      required: [ops]
      properties:
        expected_draft_version: {type: integer}
        validate: {type: boolean, default: true}
        ops: {type: array, minItems: 1, maxItems: 200, items: {$ref: '#/components/schemas/DraftOp'}}
    DraftResult:
      type: object
      required: [draft, published]
      properties:
        draft: {oneOf: [{$ref: '#/components/schemas/Draft'}, {type: 'null'}]}
        published: {type: boolean}
        version: {type: integer}
        validation: {$ref: '#/components/schemas/Validation'}
    Validation:
      type: object
      required: [v, ok, errors, warnings]
      properties:
        v: {type: integer}
        ok: {type: boolean}
        validated_at: {type: string, format: date-time}
        stats: {type: object}
        errors: {type: array, items: {$ref: '#/components/schemas/ValidationItem'}}
        warnings: {type: array, items: {$ref: '#/components/schemas/ValidationItem'}}
        resolutions: {type: array, items: {type: object}}
    ValidationItem:
      type: object
      required: [code, path]
      properties:
        code: {type: string}
        path: {type: string}
        message_key: {type: string}
        params: {type: object}
    PublishResult:
      type: object
      required: [version, published_version_id]
      properties:
        version: {type: integer}
        published_version_id: {type: string, format: uuid}
        diff_summary: {type: object, properties: {added: {type: integer}, changed: {type: integer}, removed: {type: integer}}}
        last_sync_id: {type: integer}
    DraftConflict:
      allOf:
        - {$ref: './common.yaml#/components/schemas/Problem'}
        - type: object
          properties:
            extensions:
              type: object
              properties:
                conflicts: {type: array, items: {type: object, properties: {path: {type: string}, live: {}, draft: {}}}}
                live_version: {type: integer}
    VersionPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes:
          type: array
          items:
            type: object
            required: [version, source, published_at]
            properties:
              version: {type: integer}
              source: {type: string, enum: [publish, restore, blueprint, import, system, autopublish]}
              comment: {type: [string, 'null']}
              diff_summary: {type: object}
              published_by_id: {type: [string, 'null'], format: uuid}
              published_at: {type: string, format: date-time}
        page_info: {$ref: './common.yaml#/components/schemas/PageInfo'}
    StatusPair:
      type: object
      required: [from_status_id, to_status_id, basis]
      properties:
        from_status_id: {type: string, format: uuid}
        to_status_id: {type: string, format: uuid}
        basis: {type: string, enum: [same_name, same_category, default_fallback, manual]}
    GateType:
      type: object
      required: [key, schema_version, params_schema, applicable_on]
      properties:
        key: {type: string}
        schema_version: {type: integer}
        params_schema: {type: object}
        requires_entitlement: {type: [string, 'null']}
        applicable_on: {type: array, items: {type: string, enum: [transition, create]}}
        available: {type: boolean}
    TeamIssueType:
      type: object
      required: [issue_type_id, workflow_id, enabled, position]
      properties:
        issue_type_id: {type: string, format: uuid}
        workflow_id: {type: string, format: uuid}
        enabled: {type: boolean}
        position: {type: integer}
        default_template_id: {type: [string, 'null'], format: uuid}
        sla_policy_id: {type: [string, 'null'], format: uuid}
        issue_count: {type: integer}
    TeamIssueTypes:
      type: object
      required: [team_id, default_workflow_id, transition_mode, version, items]
      properties:
        team_id: {type: string, format: uuid}
        default_workflow_id: {type: [string, 'null'], format: uuid}
        transition_mode: {type: string, enum: [free, strict]}
        version: {type: integer}
        items: {type: array, items: {$ref: '#/components/schemas/TeamIssueType'}}
    TeamIssueTypesInput:
      type: object
      required: [expected_version, items]
      properties:
        expected_version: {type: integer}
        default_workflow_id: {type: string, format: uuid}
        items:
          type: array
          items:
            allOf:
              - {$ref: '#/components/schemas/TeamIssueType'}
              - type: object
                properties:
                  status_mapping: {type: array, items: {$ref: '#/components/schemas/StatusPair'}}
    UnmappedProblem:
      allOf:
        - {$ref: './common.yaml#/components/schemas/Problem'}
        - type: object
          properties:
            extensions:
              type: object
              properties:
                required_mapping:
                  type: array
                  items: {type: object, properties: {issue_type_id: {type: string, format: uuid}, from_status_id: {type: string, format: uuid}, issue_count: {type: integer}}}
    Move:
      type: object
      required: [to_status_id, allowed]
      properties:
        to_status_id: {type: string, format: uuid}
        transition_id: {type: [string, 'null'], format: uuid}
        allowed: {type: boolean}
        reason: {type: [string, 'null'], enum: [transition_not_allowed, transition_acl, null]}
        requires:
          type: object
          properties:
            fields: {type: array, items: {type: string}}
            comment: {type: [object, 'null']}
            gates: {type: array, items: {type: object, properties: {gate_id: {type: string, format: uuid}, gate_type: {type: string}}}}
    StatusVisibility:
      type: object
      required: [team_id, hidden_for]
      properties:
        team_id: {type: string, format: uuid}
        hidden_for:
          type: array
          items:
            type: object
            required: [subject_type]
            properties:
              subject_type: {type: string, enum: [everyone, role, group, member_type]}
              role_id: {type: string, format: uuid}
              group_id: {type: string, format: uuid}
              member_type: {type: string, enum: [internal, customer, guest]}
    Replacement:
      type: object
      required: [to_status_id]
      properties:
        issue_type_id: {type: [string, 'null'], format: uuid}
        to_status_id: {type: string, format: uuid}
    StatusDeletionPlan:
      type: object
      required: [id, status_id, workflow_id, status, issue_count, replacements, impact]
      properties:
        id: {type: string, format: uuid}
        status_id: {type: string, format: uuid}
        workflow_id: {type: string, format: uuid}
        status: {type: string, enum: [planned, queued, running, completed, failed, cancelled]}
        issue_count: {type: integer}
        replacements: {type: array, items: {$ref: '#/components/schemas/Replacement'}}
        impact:
          type: object
          properties:
            confirm_category_change: {type: boolean}
            items: {type: array, items: {type: object, properties: {referrer_type: {type: string}, referrer_id: {type: string, format: uuid}, name: {type: string}, ref_path: {type: string}, auto_remap: {type: boolean}}}}
            blockers: {type: array, items: {type: string}}
        moved_count: {type: integer}
        failed_count: {type: integer}
        job_id: {type: [string, 'null'], format: uuid}
        error: {type: [string, 'null']}
    GateFailedProblem:
      allOf:
        - {$ref: './common.yaml#/components/schemas/Problem'}
        - type: object
          required: [extensions]
          properties:
            code: {const: gate_failed}
            extensions:
              type: object
              required: [transition, gate, gates]
              properties:
                transition: {type: object, properties: {from_status_id: {type: [string, 'null'], format: uuid}, to_status_id: {type: string, format: uuid}}}
                gate: {$ref: '#/components/schemas/GateFailure'}
                gates: {type: array, items: {$ref: '#/components/schemas/GateFailure'}}
                prompt:
                  type: object
                  properties:
                    fields: {type: array, items: {type: object}}
                    comment: {type: [object, 'null']}
                    can_override: {type: boolean}
                retry: {type: string}
    GateFailure:
      type: object
      required: [gate_id, gate_type, message, missing]
      properties:
        gate_id: {type: string, format: uuid}
        gate_type: {type: string}
        message: {type: string}
        missing:
          type: array
          items:
            type: object
            required: [field, reason]
            properties:
              field: {type: string}
              reason: {type: string, enum: [required, invalid, not_exempt, role_not_allowed, no_merged_pr, comment_missing, comment_too_short, comment_not_new, unknown_gate_type]}
              detail: {type: object}
```

`contract/fields.yaml`:

```yaml
openapi: 3.1.0
info: {title: Draqen fields API (F06), version: 1.0.0}
servers: [{url: /v1}]
tags: [{name: fields}, {name: field-configs}, {name: field-jobs}, {name: field-resolution}, {name: role-defaults}]
paths:
  /fields:
    get:
      tags: [fields]
      operationId: listFields
      x-permissions: [field.definition.read]
      x-cost: 1/obj
      parameters:
        - {name: kind, in: query, schema: {type: string, enum: [builtin, custom, role]}}
        - {name: entity_type, in: query, schema: {type: string, enum: [issue, project], default: issue}}
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
        - {$ref: './common.yaml#/components/parameters/First'}
        - {$ref: './common.yaml#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldPage'}}}}
    post:
      tags: [fields]
      operationId: createField
      x-permissions: [field.definition.manage]
      x-permissions-by-input: {is_role_field: [role_field.manage]}
      x-entitlement: custom_fields
      x-cost: 5
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/FieldInput'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/FieldDef'}}}}
        '402': {$ref: './common.yaml#/components/responses/EntitlementRequired'}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /fields/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [fields]
      operationId: getField
      x-permissions: [field.definition.read]
      x-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldDef'}}}}
        '404': {$ref: './common.yaml#/components/responses/NotFound'}
    patch:
      tags: [fields]
      operationId: updateField
      x-permissions: [field.definition.manage]
      x-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/FieldPatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldDef'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /fields/{id}/options:
    parameters: [{$ref: '#/components/parameters/Id'}]
    put:
      tags: [fields]
      operationId: putFieldOptions
      x-permissions: [field.definition.manage]
      x-cost: 10
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version, options]
              properties:
                expected_version: {type: integer}
                options: {type: array, maxItems: 200, items: {$ref: '#/components/schemas/OptionInput'}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldDef'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /fields/{id}/archive:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [fields]
      operationId: archiveField
      x-permissions: [field.definition.manage]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldDef'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /fields/{id}/restore:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [fields]
      operationId: restoreField
      x-permissions: [field.definition.manage]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldDef'}}}}
  /fields/{id}/convert-preview:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [field-jobs]
      operationId: convertFieldPreview
      x-permissions: [field.convert]
      x-cost: 100
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ConvertParams'}}}}
      responses:
        '200': {description: Preview ready, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
        '202': {description: Preview computing, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /fields/{id}/convert:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [field-jobs]
      operationId: convertField
      x-permissions: [field.convert]
      x-cost: 100
      x-idempotent: true
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [job_id]
              properties:
                job_id: {type: string, format: uuid}
      responses:
        '202': {description: Queued, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '410': {description: Preview expired (30 min) or field changed since preview}
  /fields/{id}/backfill:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [field-jobs]
      operationId: backfillField
      x-permissions: [field.backfill]
      x-cost: 100
      x-idempotent: true
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/BackfillParams'}}}}
      responses:
        '200': {description: Dry run counts, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
        '202': {description: Queued, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
  /fields/{id}/usage:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [fields]
      operationId: getFieldUsage
      x-permissions: [field.usage.read]
      x-cost: 20
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldUsage'}}}}
  /field-change-jobs/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [field-jobs]
      operationId: getFieldChangeJob
      x-permissions: [field.convert]
      x-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
  /field-change-jobs/{id}/rollback:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [field-jobs]
      operationId: rollbackFieldChangeJob
      x-permissions: [field.convert]
      x-cost: 100
      responses:
        '202': {description: Rollback queued, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '410': {description: Rollback window ended}
  /field-change-jobs/{id}/cancel:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [field-jobs]
      operationId: cancelFieldChangeJob
      x-permissions: [field.convert]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldChangeJob'}}}}
  /field-configs:
    get:
      tags: [field-configs]
      operationId: getFieldConfigMatrix
      x-permissions: [field.config.read, field.definition.read]
      x-cost: 20
      parameters:
        - {name: scope, in: query, required: true, schema: {type: string, enum: [workspace, team, issue_type, team_type]}}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: issue_type_id, in: query, schema: {type: string, format: uuid}}
        - {name: group_key, in: query, schema: {type: string}}
        - {name: q, in: query, schema: {type: string, maxLength: 100}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Matrix'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
    put:
      tags: [field-configs]
      operationId: putFieldConfigCells
      description: Edits cells of the open draft at one scope. Below the draft_publish plan the draft is published in the same transaction.
      x-permissions: [field.config.edit]
      x-cost: 10
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/CellsPatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/MatrixDraftResult'}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /field-configs/validate:
    post:
      tags: [field-configs]
      operationId: validateFieldConfigDraft
      x-permissions: [field.config.edit]
      x-cost: 20
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/FieldValidation'}}}}
  /field-configs/publish:
    post:
      tags: [field-configs]
      operationId: publishFieldConfigDraft
      x-permissions: [field.config.publish]
      x-entitlement: draft_publish
      x-cost: 50
      x-idempotent: true
      parameters: [{$ref: './common.yaml#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_draft_version]
              properties:
                expected_draft_version: {type: integer}
                comment: {type: string, maxLength: 500}
                backfills:
                  type: array
                  items: {$ref: '#/components/schemas/BackfillChoice'}
      responses:
        '200': {description: Published, content: {application/json: {schema: {type: object, required: [version], properties: {version: {type: integer}, diff_summary: {type: object}}}}}}
        '202': {description: Backfill jobs running; publish continues automatically, content: {application/json: {schema: {type: object, required: [status, job_ids], properties: {status: {type: string, enum: [waiting_backfill]}, job_ids: {type: array, items: {type: string, format: uuid}}}}}}}
        '409': {$ref: './common.yaml#/components/responses/Conflict'}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /field-configs/draft:
    delete:
      tags: [field-configs]
      operationId: discardFieldConfigDraft
      x-permissions: [field.config.edit]
      x-cost: 5
      responses:
        '204': {description: Discarded}
  /field-configs/versions:
    get:
      tags: [field-configs]
      operationId: listFieldConfigVersions
      x-permissions: [config.version.read]
      x-cost: 1/obj
      parameters:
        - {$ref: './common.yaml#/components/parameters/First'}
        - {$ref: './common.yaml#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes, page_info], properties: {nodes: {type: array, items: {type: object}}, page_info: {$ref: './common.yaml#/components/schemas/PageInfo'}}}}}}
  /field-configs/versions/{number}/restore:
    parameters: [{name: number, in: path, required: true, schema: {type: integer, minimum: 1}}]
    post:
      tags: [field-configs]
      operationId: restoreFieldConfigVersion
      x-permissions: [config.version.restore, field.config.publish]
      x-entitlement: draft_publish
      x-cost: 50
      responses:
        '200': {description: Draft opened from snapshot, content: {application/json: {schema: {$ref: '#/components/schemas/MatrixDraftResult'}}}}
  /field-configs/role-access:
    get:
      tags: [field-configs]
      operationId: getRoleFieldAccess
      x-permissions: [field.config.read, role.read]
      x-cost: 5
      parameters:
        - {name: role_id, in: query, schema: {type: string, format: uuid}}
        - {name: member_type, in: query, schema: {type: string, enum: [internal, customer, guest]}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [fields], properties: {fields: {type: object, additionalProperties: {type: object, properties: {view: {type: boolean}, edit: {type: boolean}}}}}}}}}
  /teams/{id}/create-config:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [field-resolution]
      operationId: getCreateConfig
      x-permissions: [field.config.read]
      x-cost: 5
      parameters:
        - {name: type, in: query, required: true, schema: {type: string}, description: issue type id or key}
        - {$ref: './common.yaml#/components/parameters/IfNoneMatch'}
      responses:
        '200':
          description: OK
          headers: {ETag: {schema: {type: string}}}
          content: {application/json: {schema: {$ref: '#/components/schemas/ResolvedConfig'}}}
        '304': {description: Not modified}
        '404': {$ref: './common.yaml#/components/responses/NotFound'}
        '422': {description: Type not enabled in team (validation_failed not_enabled_in_team), content: {application/problem+json: {schema: {$ref: './common.yaml#/components/schemas/Problem'}}}}
  /issues/{id}/field-config:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [field-resolution]
      operationId: getIssueFieldConfig
      x-permissions: [field.config.read]
      x-cost: 5
      parameters: [{$ref: './common.yaml#/components/parameters/IfNoneMatch'}]
      responses:
        '200':
          description: OK
          headers: {ETag: {schema: {type: string}}}
          content: {application/json: {schema: {$ref: '#/components/schemas/ResolvedConfig'}}}
        '304': {description: Not modified}
        '404': {$ref: './common.yaml#/components/responses/NotFound'}
  /teams/{id}/role-defaults:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [role-defaults]
      operationId: getTeamRoleDefaults
      x-permissions: [field.config.read]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}
    put:
      tags: [role-defaults]
      operationId: putTeamRoleDefaults
      x-permissions: [role_field.defaults.manage]
      x-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaultsInput'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}
        '422': {$ref: './common.yaml#/components/responses/ValidationFailed'}
  /projects/{id}/role-defaults:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [role-defaults]
      operationId: getProjectRoleDefaults
      x-permissions: [field.config.read]
      x-cost: 5
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}
    put:
      tags: [role-defaults]
      operationId: putProjectRoleDefaults
      x-permissions: [role_field.defaults.manage]
      x-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaultsInput'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}
components:
  parameters:
    Id: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
  schemas:
    I18n: {type: object, additionalProperties: {type: string, minLength: 1, maxLength: 2000}, minProperties: 1}
    FieldType: {type: string, enum: [text, number, date, checkbox, url, select, multiselect, user, multiuser, issue_ref, project_ref, file]}
    FieldKey: {type: string, description: 'builtin:<key> or custom:<key>', pattern: '^(builtin|custom):[a-z][a-z0-9_]{0,62}$'}
    Option:
      type: object
      required: [id, key, label_i18n, sort_key]
      properties:
        id: {type: string, format: uuid}
        key: {type: string, pattern: '^[a-z][a-z0-9_]{0,39}$'}
        label_i18n: {$ref: '#/components/schemas/I18n'}
        color: {type: [string, 'null'], pattern: '^#[0-9A-Fa-f]{6}$'}
        sort_key: {type: string}
        archived_at: {type: [string, 'null'], format: date-time}
    OptionInput:
      type: object
      required: [key, label_i18n]
      properties:
        id: {type: string, format: uuid}
        key: {type: string}
        label_i18n: {$ref: '#/components/schemas/I18n'}
        color: {type: string}
    FieldDef:
      type: object
      required: [id, field, kind, key, type, name_i18n, version, archived]
      properties:
        id: {type: [string, 'null'], format: uuid}
        field: {$ref: '#/components/schemas/FieldKey'}
        kind: {type: string, enum: [builtin, custom, role]}
        key: {type: string}
        type: {type: string}
        entity_type: {type: string, enum: [issue, project]}
        name_i18n: {$ref: '#/components/schemas/I18n'}
        description_i18n: {$ref: '#/components/schemas/I18n'}
        is_role_field: {type: boolean}
        type_config: {type: object}
        options: {type: array, items: {$ref: '#/components/schemas/Option'}}
        is_indexed: {type: boolean}
        index_suggested_at: {type: [string, 'null'], format: date-time}
        schema_version: {type: integer}
        archived: {type: boolean}
        locked_by_job_id: {type: [string, 'null'], format: uuid}
        sort_key: {type: string}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    FieldPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: '#/components/schemas/FieldDef'}}
        page_info: {$ref: './common.yaml#/components/schemas/PageInfo'}
    FieldInput:
      type: object
      required: [key, type, name_i18n]
      properties:
        key: {type: string, pattern: '^[a-z][a-z0-9_]{1,39}$'}
        type: {$ref: '#/components/schemas/FieldType'}
        entity_type: {type: string, enum: [issue, project], default: issue}
        name_i18n: {$ref: '#/components/schemas/I18n'}
        description_i18n: {$ref: '#/components/schemas/I18n'}
        is_role_field: {type: boolean, default: false}
        type_config: {type: object}
        options: {type: array, items: {$ref: '#/components/schemas/OptionInput'}}
    FieldPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        name_i18n: {$ref: '#/components/schemas/I18n'}
        description_i18n: {$ref: '#/components/schemas/I18n'}
        type_config: {type: object}
        is_indexed: {type: boolean}
        sort_key: {type: string}
    ConvertParams:
      type: object
      required: [to_type]
      properties:
        to_type: {$ref: '#/components/schemas/FieldType'}
        on_fail: {type: string, enum: [clear, abort], default: abort}
        create_options: {type: boolean, default: false}
        option_map: {type: object, additionalProperties: {type: string, format: uuid}}
        type_config: {type: object}
    BackfillParams:
      type: object
      required: [strategy]
      properties:
        strategy: {type: string, enum: [set_value, exempt]}
        filter: {type: object}
        value: {}
        scope: {type: object, properties: {team_id: {type: [string, 'null'], format: uuid}, issue_type_id: {type: [string, 'null'], format: uuid}}}
        dry_run: {type: boolean, default: false}
    BackfillChoice:
      type: object
      required: [field, strategy]
      properties:
        field: {$ref: '#/components/schemas/FieldKey'}
        strategy: {type: string, enum: [set_value, exempt, block_publish]}
        filter: {type: object}
        value: {}
    FieldChangeJob:
      type: object
      required: [id, field_id, kind, status, processed, failed]
      properties:
        id: {type: string, format: uuid}
        field_id: {type: string, format: uuid}
        kind: {type: string, enum: [convert, backfill]}
        status: {type: string, enum: [previewed, queued, running, completed, failed, rolled_back, expired, cancelled]}
        params: {type: object}
        preview: {type: [object, 'null'], properties: {total: {type: integer}, convertible: {type: integer}, failing: {type: integer}, samples: {type: array, items: {type: object}}}}
        processed: {type: integer}
        failed: {type: integer}
        job_id: {type: [string, 'null'], format: uuid}
        rollback_until: {type: [string, 'null'], format: date-time}
        error: {type: [string, 'null']}
    FieldUsage:
      type: object
      required: [issues_with_value, references]
      properties:
        issues_with_value: {type: object, required: [count, estimated], properties: {count: {type: integer}, estimated: {type: boolean}}}
        references:
          type: array
          items: {type: object, required: [referrer_type, referrer_id], properties: {referrer_type: {type: string}, referrer_id: {type: string, format: uuid}, name: {type: string}, ref_path: {type: string}, url: {type: string}}}
        layers: {type: array, items: {type: object, properties: {scope: {type: string}, team_id: {type: [string, 'null']}, issue_type_id: {type: [string, 'null']}}}}
    Cell:
      type: object
      required: [value, source]
      properties:
        value: {}
        source: {type: string, enum: [default, workspace, team, issue_type, team_type]}
        own: {type: boolean, description: row exists at the selected scope with this attribute set}
        dirty: {type: boolean, description: differs from live (draft change)}
    MatrixRow:
      type: object
      required: [field, kind, type, archived, cells]
      properties:
        field: {$ref: '#/components/schemas/FieldKey'}
        kind: {type: string, enum: [builtin, custom, role]}
        type: {type: string}
        name: {type: string}
        archived: {type: boolean}
        group_key: {type: string}
        flags: {type: object, properties: {fixed_required: {type: boolean}, can_hide: {type: boolean}, customer_capable: {type: boolean}}}
        cells:
          type: object
          description: attribute name -> Cell; attributes are is_visible, required, customer_visible, customer_editable, edit, label, help, default, group, placement
          additionalProperties: {$ref: '#/components/schemas/Cell'}
    Matrix:
      type: object
      required: [scope, rows, fields_epoch]
      properties:
        scope: {type: object, properties: {scope: {type: string}, team_id: {type: [string, 'null']}, issue_type_id: {type: [string, 'null']}}}
        draft: {type: [object, 'null'], properties: {id: {type: string, format: uuid}, version: {type: integer}, changed_cells: {type: integer}}}
        fields_epoch: {type: integer}
        rows: {type: array, items: {$ref: '#/components/schemas/MatrixRow'}}
    CellsPatch:
      type: object
      required: [scope, cells]
      properties:
        expected_draft_version: {type: integer}
        scope: {type: object, required: [scope], properties: {scope: {type: string, enum: [workspace, team, issue_type, team_type]}, team_id: {type: string, format: uuid}, issue_type_id: {type: string, format: uuid}}}
        cells:
          type: array
          maxItems: 500
          items:
            type: object
            required: [field]
            properties:
              field: {$ref: '#/components/schemas/FieldKey'}
              set: {type: object, description: attribute columns of field_configs, additionalProperties: true}
              unset: {type: array, items: {type: string}}
              reset: {type: boolean, description: delete the row at this scope (all attributes inherit)}
    MatrixDraftResult:
      type: object
      required: [draft, published]
      properties:
        draft: {type: [object, 'null'], properties: {id: {type: string, format: uuid}, version: {type: integer}, changed_cells: {type: integer}}}
        published: {type: boolean}
        validation: {$ref: '#/components/schemas/FieldValidation'}
    FieldValidation:
      type: object
      required: [ok, errors, warnings]
      properties:
        ok: {type: boolean}
        errors: {type: array, items: {type: object, required: [code, path], properties: {code: {type: string}, path: {type: string}, params: {type: object}}}}
        warnings: {type: array, items: {type: object, required: [code, path], properties: {code: {type: string}, path: {type: string}, params: {type: object}}}}
        resolutions: {type: array, items: {type: object, properties: {code: {type: string}, field: {type: string}, options: {type: array, items: {type: string}}, violating_issues: {type: integer}}}}
    ResolvedField:
      type: object
      required: [field, kind, key, type, visible, editable, required_always, required_on_create]
      properties:
        field: {$ref: '#/components/schemas/FieldKey'}
        kind: {type: string}
        key: {type: string}
        type: {type: string}
        label: {type: string}
        help: {type: string}
        visible: {type: boolean}
        editable: {type: boolean}
        required_always: {type: boolean}
        required_on_create: {type: boolean}
        required_on_transition: {type: object, properties: {status_ids: {type: array, items: {type: string, format: uuid}}, status_categories: {type: array, items: {type: string}}}}
        exempt: {type: boolean}
        group_key: {type: string}
        sort_key: {type: string}
        placement: {type: object, additionalProperties: {type: boolean}}
        default_kind: {type: string, enum: [none, static, current_user, team_default, role_default]}
        options: {type: array, items: {$ref: '#/components/schemas/Option'}}
        type_config: {type: object}
        archived: {type: boolean}
    ResolvedConfig:
      type: object
      required: [team_id, fields_epoch, etag, items]
      properties:
        team_id: {type: string, format: uuid}
        issue_type_id: {type: [string, 'null'], format: uuid}
        fields_epoch: {type: integer}
        etag: {type: string}
        groups: {type: array, items: {type: string}}
        items: {type: array, items: {$ref: '#/components/schemas/ResolvedField'}}
        defaults: {type: object, additionalProperties: true}
        transitions_requirements: {type: array, items: {type: object, properties: {to_status_id: {type: string, format: uuid}, fields: {type: array, items: {type: string}}, gates: {type: array, items: {type: object}}}}}
    RoleDefaults:
      type: object
      required: [version, items]
      properties:
        version: {type: integer}
        items:
          type: array
          items:
            type: object
            required: [field_id, user_ids]
            properties:
              field_id: {type: string, format: uuid}
              issue_type_id: {type: [string, 'null'], format: uuid}
              user_ids: {type: array, items: {type: string, format: uuid}}
              explicit_none: {type: boolean}
    RoleDefaultsInput:
      type: object
      required: [expected_version, items]
      properties:
        expected_version: {type: integer}
        items: {$ref: '#/components/schemas/RoleDefaults/properties/items'}
```

## 5. Events, notifications, webhooks, realtime

**Emitted (names exactly as in `catalogs/events.md` and addenda).**

| Event | When | Notes |
|---|---|---|
| `issue_type.created/updated/archived` | issue types admin | `updated` carries `allowed_parent_ids/allowed_child_ids` |
| `issue_type.team_enabled/team_disabled/team_updated` | `PUT /v1/teams/{id}/issue-types` | `team_updated` for workflow/template/SLA/position |
| `workflow.created/updated/archived/restored/deleted` | create or clone; publish; archive; restore; hard delete of never-published unused | `deleted` only for never-published |
| `status.created/updated/reordered/deleted` | publish diff (origin `publish`); `status.deleted` at plan completion | `updated.changed` includes `sla_pause` for toggle |
| `status.visibility_changed` | visibility PUT | |
| `status_deletion.planned/failed` | plan create / job failure | addenda 03 |
| `gate.created/updated/deleted` | publish diff | |
| `gate.failed` | **detached** after rollback of the issue transaction | addenda F06 note |
| `gate.overridden` | override accepted | addenda F06 (new) |
| `gate.bypassed` | importer path (06 aggregates per job; F06 supplies ids) | |
| `field.created/updated/archived/restored/indexed` | defs API; `indexed` from index job | |
| `field.type_converted/backfill_completed/change_failed` | job end | |
| `field_config.updated` | one per applied cell at publish | |
| `team_role_default.updated`, `project_role_default.updated` | defaults PUT | |
| `config_version.published/restored`, `config_draft.discarded` | publish, restore, discard | emitted by F3 publisher; F06 supplies `diff_summary` |
| `sla_pause_rule.updated` | toggle (emitted by 05 inside the publish tx) | |

**Consumed.** `role.deleted`, `group.deleted` (validation: restricted transitions or `editable_by` or `role_in` configs referencing them become `workflow.acl_empty_allow_list` / warnings; rows referencing deleted role/group are removed by 01's cascade hook calling `workflow.OnRoleDeleted(ctx, tx, roleID)`), `team.created` (initialises `team_issue_types` from blueprint `team_template` or workspace default; implemented by blueprint feature, F06 provides `workflow.EnableDefaults(ctx, tx, teamID, workflowID)`), `team.archived`, `member.removed` (01 calls `fields.OnMemberRemoved` to delete `team_role_defaults`/`project_role_defaults`; `reassign_user` per 03 section 15), `sla_pause_rule.updated` (display refresh only), `job.completed` (UI refresh), `git_link.created|updated|removed` (no action; `pr_merged` reads `git_links` live).

**Notifications.** `system_notice` to the requester on: status deletion finished/failed, convert/backfill finished/failed/rolled back, draft publish waiting on backfill finished. No new notification types.

**Webhooks.** None of these events are delivered unless `include_internal` (`webhook.internal.enable`); all `Vis=I`.

**Realtime.** Publish/immediate config writes call `config.Bump(kind)` (`workflow_epoch`, `fields_epoch`) in the same transaction; the outbox then emits `workspace.config_changed {kinds:["workflow"|"fields"], epochs}`. Clients refetch changed metadata via sync (section 9.3). Job progress uses ephemeral `job.progress`. Draft editing is **not** broadcast; other editors see the "draft by X" banner on next fetch (shared draft, D-wfc-1) and a `409` on stale `expected_draft_version`.

## 6. Permissions and visibility

Atoms per operation: section 4.1 and `addenda/F06-permissions.md` (no new atoms). Scopes: workspace by default; `team` scope for `issue_type.enable`, `workflow.status.visibility.manage`, `role_field.defaults.manage`, `field.backfill`.

- **Dynamic atoms.** `workflow.transition.<from>.<to>` evaluated by 01 with `AclReader` (S10). Open by default; no rows needed. `field.<key>.view/edit` are generated from `custom_field_defs.key`; role fields included. F06 never writes `role_permissions`.
- **Customers/guests.** May call only `GET /v1/teams/{id}/transitions`, `create-config`, `field-config`. They see statuses by `customer_label` (fallback `name_i18n`), never see gate details or ACL, and only fields with `customer_visible` effective (and the matching `customers.show_*` setting, 03 4.1). Hidden statuses (`status_visibility`) are removed server-side; issues already in a hidden status show the label `status hidden for your role` read-only (API: `status.hidden:true`, name present only if the caller may see the issue).
- **Issue security levels (S1).** `usage` counts and impact counts of issues are computed with the caller's visibility **plus** an explicit "includes restricted issues: N" figure only for callers with `security.level.override`; deletion/convert jobs run as `system` over all issues (they must, to be correct) but the plan response shows restricted counts only as a number, never titles.
- **Audit levels.** `workflow.status.delete`, `workflow.publish`, `field.convert`, `field.config.publish`, `gate.override` = security; others = log (per catalogue). Every immediate write writes `audit_log` with before/after JSON; publish writes the version diff.
- **Entitlements.** `workflow_custom`, `issue_types_custom`, `gates`, `custom_fields`, `draft_publish`, `integrations_git` (publish-time check for `pr_merged`), `sla` (toggle hidden/ignored without it). Limits: `custom_fields.max`, `gates.max`, `workflows.max`, `statuses.per_workflow.max` are technical safety ceilings only; **no extra Free-plan caps** (D-F06-6: Free = Linear's Free limits, so custom workflows, gates and custom fields are available on Free up to the safety ceilings, which are identical on all plans). Enforced server side; UI only mirrors.
- **Tenant isolation.** All tables RLS by `app.workspace_id`; all FKs composite. Every handler resolves ids through `WHERE workspace_id=$ws AND id=$1`; foreign ids in bodies (role, group, user, status, field, issue type, template, SLA policy, project) are validated to belong to the workspace; mismatch yields `422 validation_failed` with `fields[].code=unknown_reference` (never 404/403 to avoid leaking existence across tenants cannot happen under RLS, but cross-team references inside the same tenant are checked against team visibility).

## 7. Business rules and edge cases

Each rule is testable; `RULE-n` is referenced by tests (`F06-RULE-n`).

**Workflows and statuses**
1. RULE-1: a workflow has 1..30 live statuses; adding the 31st returns `422 validation_failed` code `workflow.too_many_statuses` (also DB trigger).
2. RULE-2: publish requires exactly one default status (category triage/backlog/unstarted), >=1 completed, >=1 canceled, and if a `duplicate` status exists it is canceled. Violations map to validation codes in 03 3.32.
3. RULE-3: cloning a workflow copies statuses with new ids, transitions, ACL and gates with new ids; `seed_key` is not copied; `cloned_from_workflow_id` set.
4. RULE-4: changing a status category enqueues `issues.recompute_status_category` and does **not** touch `started_at/completed_at` of existing issues; emits `status.updated` with `changed:["category"]`.
5. RULE-5: statuses are never hard-deleted (no DELETE grant); deletion = completed plan sets `deleted_at`.
6. RULE-6: `customer_label` is returned instead of the name for customer/guest callers and in customer-facing events; per-language map with `en` fallback chain.
7. RULE-7: the SLA toggle is stored only in the draft (`sla_pause_status_ids`) and written through `sla.SetStatusPause` inside the publish transaction; a failed publish leaves 05 untouched; callers without `sla.policy.manage` get `403` on the op; without entitlement `sla` the op returns `402`.

**Transitions and ACL**
8. RULE-8: mode `workflow.transition_mode` (settings, per team): `strict` allows a move iff an enabled edge `(from,to)` or `(NULL,to)` exists in the workflow of the issue's (team,type); `free` allows any move (edges optional).
9. RULE-9: ACL resolution: if an enabled exact edge `(from,to)` exists and `access_mode='restricted'` it is used alone; otherwise the enabled `(NULL,to)` edge applies; if neither is restricted the move is open. Effective = NOT(any matching deny) AND (`everyone` OR any matching allow). A disabled edge: not allowed in strict mode; its ACL and gates are ignored in free mode.
10. RULE-10: ACL denial returns `403 forbidden` reason `transition_acl`; it is **not** overridable by `gate.override`.
11. RULE-11: `restricted` with zero allow rows is a validation error `workflow.acl_empty_allow_list`.
12. RULE-12: strict mode reachability: every non-default live status must be reachable from the default status through enabled edges (`(NULL,to)` edges make `to` reachable from anywhere); computed per team that uses the workflow in strict mode; failure is `workflow.status_unreachable` (error). A strict team whose workflow has no edges: `workflow.strict_without_transitions`.
13. RULE-13: the actor's coarse atom `issue.transition` and the dynamic atom (01) are checked **before** F06; F06 never grants.
14. RULE-14: allowed-moves for a caller: all live, non-hidden statuses of the workflow except the current one, each flagged allowed/denied with reason; hidden statuses are omitted; customers get only moves permitted by `issue.reopen` semantics (01) and `customer_label`.

**Gates and requirements**
15. RULE-15: gates evaluate inside the issue write transaction (R11) against `After` (the PATCH applied in memory); all applicable gates are evaluated, none short-circuits; failures returned together.
16. RULE-16: gate selection for a change into status T from F: enabled gates of the exact edge `(F,T)` plus gates of the wildcard edge `(NULL,T)`, ordered by `position` then id; a gate with `when_filter` applies only if `filter.Match(when_filter, After)`; edges that are disabled contribute none.
17. RULE-17: `required_fields` missing = value null/empty (empty string, empty array, `false` is a value for checkbox). Exemptions are removed (trim list, batch 20): requirements apply to new writes only; `allow_exempt` in a gate config is ignored.
18. RULE-18: `role_in` passes if the actor holds a listed role (any scope covering the issue's team), is in a listed group, or has a listed member type; `via` rule/git/macro actors are evaluated as the `run_as` user; system actors (status deletion plan) bypass gates with audit. Dec 15 2026 (owner, Option A, board item 53, B67-PLATFORM1): in a strict workflow a platform job may also move an issue across a gap, that is a move with no enabled edge `(from,to)` or `(NULL,to)` and no ACL pass (RULE-8 to RULE-10). This covers only the platform moves of the status deletion job (`status_deletion.run`, 8.5) and the rebind job (`workflow.rebind_run`, RULE-29), both through `SystemMoveStatus`. Users, API clients and automation rules stay bound by strict workflows. Every such move is audited through the existing issue event and audit mechanism (the exact event or audit class is for Simon to propose and Michael to confirm).
19. RULE-19: `pr_merged` requires entitlement `integrations_git` at publish; evaluates `git_links` of the issue: count of links with `kind in link_kinds`, `provider in providers`, `state='merged'` >= `min_merged_links`; when `all_must_be_merged`, no open link of those kinds may remain. Else `no_merged_pr`.
20. RULE-20: `comment_required`: needs a comment in the same request (`NewComment`) with the configured `visibility` (`external`|`internal`|`any`) and `len(plain text) >= min_length`; with `must_be_new_in_this_change=false` a pre-existing comment of that visibility by the actor within the last 10 minutes also passes. Reasons `comment_missing`, `comment_too_short`, `comment_not_new`.
21. RULE-21: field-config requirements `on_transition` are unioned with gate `missing[]` (dedupe by field); `always` fields cannot be cleared (`validation_failed`, `fields[].code=required`); `on_create` and `always` are evaluated on create; `on_transition` is also evaluated on create when the created status matches (entering counts).
22. RULE-22: unknown `gate_type` at runtime fails closed: failure reason `unknown_gate_type`; `can_override` is true only for actors with `gate.override`.
23. RULE-23: override: actor with `gate.override` and a `gate_override.reason` (1..500 chars) passes all gate and field-requirement failures (not ACL, not workflow membership); the response succeeds, `gate.overridden` is emitted in the transaction, audit `security`.
24. RULE-24: importer bypass: `BypassGates` defaults to false and is honoured only when the importer holds `import.bypass_gates` AND an active import bypass grant covering the issue's team (D-F21-15, F21 section 17); evaluation is skipped, ids recorded for `gate.bypassed` and one `gate.bypass_recorded` per gate, team and chunk. Without a valid grant the evaluator runs in check mode and failures are job errors.
25. RULE-25: `gate.failed` is emitted detached after the rollback; it is rate-limited to 1 per (issue, gate, actor) per 10 s to avoid retry storms in drag-and-drop.
26. RULE-26: atomic retry: the client resends the same PATCH with `status_id` plus the listed fields and optional `comment`; there is no server-side pending state; idempotency key may be reused only when the body is identical.
27. RULE-27: publish validation: unknown gate type -> `workflow.gate_unknown_type`; config schema fail -> `workflow.gate_config_invalid` (path `/transitions/<i>/gates/<j>/config`); missing entitlement -> `workflow.gate_entitlement_missing`; `required_fields` refs to archived/nonexistent field -> `workflow.gate_config_invalid`.

**Team/type binding, deletion**
28. RULE-28: a type is usable in a team only with an enabled `team_issue_types` row; creation of an issue of a disabled type returns `422 validation_failed` (`not_enabled_in_team`); existing issues keep their type.
29. RULE-29: rebinding `workflow_id` of an (team,type) with N>0 issues requires `status_mapping` covering every live status used by those issues; otherwise `409` `workflow.unmapped_issues` with `required_mapping`. With mapping: job `workflow.rebind_run` moves issues in batches through `SystemMoveStatus` (gates bypassed, audited, `via='workflow_rebind'`), then the binding switches **atomically with the last batch**; meanwhile the binding stays old and the `(team,type)` is locked for edits of its binding (`409 rebind_in_progress`).
30. RULE-30: archiving a workflow is blocked while any `team_issue_types` row or `teams.default_workflow_id` uses it (`409 workflow.in_use`).
31. RULE-31: status deletion: replacement must be a live status of the same workflow other than the deleted one; per-type replacements override the default (`issue_type_id=null`); different category requires `confirm_category_change=true`; if the status is the only one of its category and the category is required (completed/canceled/default constraint) the replacement must keep the invariants (validated on the post-delete state) else `422 workflow.no_completed_status` etc.
32. RULE-32: deletion is refused (`409` with `blockers`) when 05 reports a current SLA policy version referencing the status, or the status is `is_default` (swap default first, in the same draft), or `system_key` in (`duplicate`) while duplicate behaviour is on and no other duplicate target exists.
33. RULE-33: plan impact lists referrers from `config_references` with `auto_remap`; execution first calls each registered `Remapper` (rules, views, widgets, webhooks, templates, gates, field configs `required_status_ids`, `team_issue_types`...) then moves issues; referrers without a remapper block the plan with `blockers`.
34. RULE-34: issues of the status include archived and trashed issues; batch 500 ordered by id; progress and resumability: a re-run continues from remaining `status_id = deleted` rows; cancellation stops after the current batch; partial progress is kept, status stays live, plan `cancelled`.
35. RULE-35: while a plan is `queued/running` the status is read-only in the editor (`409 status_deletion_in_progress` on ops touching it) and cannot be chosen in pickers for new transitions (hidden for everyone except the job).
36. RULE-36: at completion (same transaction as the last batch): `statuses.deleted_at` set, edges and ACL and gates referencing the status removed, workspace pause rule removed through 05, epochs bumped, `status.deleted` emitted; open drafts are rebased (`status.remove` already applied).

**Issue types**
37. RULE-37: `key` immutable; `level` change is blocked while violating `issue_type_rules` or existing parent/child pairs (`422 issue_type.level_conflict`); archived type cannot be chosen but existing issues keep it; archive blocked if it is the only enabled type of some team (`409 issue_type.in_use_default`).
38. RULE-38: `is_system` types (seeded) cannot be archived or have their key changed.

**Fields**
39. RULE-39: `custom_field_defs.key` is a slug, never reused (including archived), not equal to a built-in key; max 200 non-archived per workspace (the same safety ceiling on every plan including Free; no plan-specific cap); `entity_type='project'` fields do not appear in matrix/create-config.
40. RULE-40: role fields are `user`/`multiuser` with `is_role_field=true`, need `role_field.manage`; `allowed_role_ids/allowed_group_ids/allow_customers` constrain values on write.
41. RULE-41: options: ids stable; removing an option from `PUT options` archives it; archived options cannot be newly chosen but render for old values; a default pointing to an archived option is `fields.option_archived_default` (error).
42. RULE-42: value validation per `type_config` (text max_length/regex, number min/max/precision, date min/max/with_time, url scheme, select option id exists and not archived, user in allowed roles/groups, issue_ref filter, file mime/count) on create/update/import; failing value -> `422 validation_failed` path `custom_fields.<key>`.
43. RULE-43: resolver is attribute-level: NULL inherits; layers workspace(0) < team(1) < type(2) < team+type(3); unit attributes (`required_*`, `default_*`, `edit_mode+editable_by`, `group_key+sort_key`) are set together; `label_i18n`, `help_i18n`, `placement` merge per key. Code defaults from 03 4.1 are the base.
44. RULE-44: fixed fields (`title`, `status`, `issue_type`) cannot be hidden or have `required_mode` lowered below `always`; fields flagged `req:no` cannot be required; fields flagged `cust:no` ignore customer attributes (validation warns).
45. RULE-45: archived field: not returned by create-config/edit, excluded from forms, filters, columns; still returned on read APIs with `archived:true`; requirements ignored; restorable. Archive blocked (`409 field_locked`) while a convert job is active.
46. RULE-46: convert: compatibility matrix per 03 3.13; preview required before run; the job locks writes to that field (`409 field_locked` on issue PATCH `custom.<key>`) until done; values are backed up in `field_change_backups` batch-wise in the same transaction as each batch; `on_fail=abort` stops the job and restores converted batches; `clear` removes the value; on completion `type`, `type_config`, `schema_version+1` switch in the final transaction; rollback possible until `rollback_until` (default 14 days): restores values and the old type, fails with `410` after expiry; issues edited after conversion keep their new value only if the old value equals the converted one (else conflict list in job error summary).
47. RULE-47: making a field required (`on_create`/`on_transition`/`always`) at publish needs a backfill choice when `count(issues missing value in scope) > 0`: `set_value`, `exempt` or `block_publish` (default). Publish with `block_publish` stays `422 fields.required_backfill` until zero violations or another strategy chosen.
48. RULE-48: publish with backfill jobs returns `202 waiting_backfill`; the draft stays `open` with a lock (`status=publishing` is **not** used to avoid a stuck txn); when all jobs complete, job `config.publish_continue` revalidates and publishes atomically; if validation fails then, the draft is reopened and the requester gets a `system_notice`.
49. RULE-49: usage report: `issues_with_value` exact up to 100,000 then `estimated:true`; references from `config_references` (rules, views, widgets, webhooks, templates, gates, SLA, macros) plus the layer rows.
50. RULE-50: `is_indexed=true` runs job `fields.index_build` (`CREATE INDEX CONCURRENTLY` partial per workspace); a failed build leaves `is_indexed=false`; nightly job suggests indexes via `index_suggested_at`.
51. RULE-51: role defaults resolution on create: first level with **any** row wins as the whole list: project -> team+type -> team -> workspace static `field_configs` default; a row with `user_id NULL` means explicit empty; users not active members are skipped at resolution; `user` fields use the first user only.
52. RULE-52: effective-config cache: miss or stale epoch recomputes inline with a single-flight advisory lock; a never-computed key under load is computed once; ETag changes only when the folded content changes.
53. RULE-53: `create-config` for a type not enabled in the team returns `422 validation_failed` (`not_enabled_in_team`); for a team without `team_issue_types` (type omitted) returns the team-level context (`issue_type_id=null`).
54. RULE-54: customer fields: `customer_editable=until_triaged` means editable while `issues.status_category IN ('triage','backlog','unstarted')` (D-F06-5); customer attributes are effective only if `customer_visible` is true (validation error `fields.customer_editable_not_visible`).

**Drafts and versions**
55. RULE-55: one shared open draft per (domain, subject) (D-wfc-1); ops carry `expected_draft_version`; stale => `409` with current draft; two admins editing different parts get a `409` but the client rebases ops automatically when ops are commutative (different object ids) by refetch+replay (UI rule).
56. RULE-56: publish: `FOR UPDATE` draft, base-version check (conflict => `conflicted` with per-path conflicts), re-validate, apply, insert version, bump epochs, enqueue recompute; all in one transaction; any failure rolls back and leaves the draft open.
57. RULE-57: below Plus (`draft_publish` missing) every PATCH/PUT validates and publishes in the same request; a validation error leaves nothing changed (no draft kept); response `published:true`.
58. RULE-58: restore creates a draft from an old snapshot subject to current validation (deleted statuses are not resurrected unless `deleted_at` can be cleared: allowed only when the status was soft-deleted and its id is not referenced by a newer plan; else the restore op returns `422 workflow.restore_deleted_status` listing them); it never touches issues.
59. RULE-59: soft delete/undo: undoing a status deletion is not supported after completion (issues were moved); archive/restore of workflows, fields, issue types is the undo path. Toast "Undo" in the UI only for draft ops (client-side op stack), never after publish.
60. RULE-60: import/sync origin: importer private path calls `fields.ValidateImportValue` and `workflow.Engine.CheckChange` with `BypassGates`; public API path goes through the same checks without bypass.
61. RULE-61: i18n error messages are keys `errors.<code>.message`, taken literally from the stable code (for example `errors.workflow_in_use.message`); validation items (`ValidationItem`) carry `message_key` set to the `errors.` key of their code (for example `errors.workflow.multiple_default_status.message`) plus `params`; generic field codes use `errors.field.<code>` (spelling decided Dec 21 2026 by Michael, see `docs/i18n-keys.md`); the spellings `error.<code>` and `validation.<code>` are dropped; gate messages use `message_i18n` of the gate else `gate.<type>.default`.

## 8. Backend design

### 8.1 Package layout (one handler per file, <= ~80 lines)

```
internal/workflow/
  engine/        engine.go resolve.go checkchange.go allowedmoves.go acl.go mapping.go visibility.go cache.go
  draft/         ops.go ops_status.go ops_transition.go ops_acl.go ops_gate.go ops_sla.go document.go
  validate/      validate.go statuses.go reach.go gates.go refs.go
  publish/       domain.go apply_statuses.go apply_transitions.go apply_gates.go apply_sla.go events.go restore.go
  deletion/      plan.go impact.go remap.go job.go
  rebind/        plan.go job.go
  issuetypes/    service.go repo.go hierarchy.go
  teamtypes/     service.go repo.go
  repo/          workflows.go statuses.go transitions.go acl.go gates.go visibility.go plans.go
  http/          list_workflows.go create_workflow.go get_workflow.go patch_workflow.go validate_workflow.go
                 publish_workflow.go discard_draft.go archive_workflow.go versions.go restore_version.go
                 status_mapping.go gate_types.go team_issue_types_get.go team_issue_types_put.go allowed_transitions.go
                 status_visibility.go delete_plan_create.go delete_plan_get.go delete_plan_execute.go delete_plan_cancel.go
                 issue_types_list.go issue_types_create.go issue_types_patch.go issue_types_archive.go routes.go
internal/gates/  registry.go evaluator.go select.go required_fields.go role_in.go pr_merged.go comment_required.go
                 override.go detached_event.go
internal/fieldcfg/ fold.go units.go resolver.go effective_cache.go recompute_job.go for_actor.go missing.go defaults.go
                 roledefaults.go matrix.go cells.go validate.go publish_apply.go backfill_gate.go
internal/fields/ defs.go options.go typeconfig.go valuecheck.go archive.go usage.go index_job.go
                 convert/ compat.go preview.go job.go rollback.go   backfill/ plan.go job.go exempt.go
                 http/ list_fields.go create_field.go get_field.go patch_field.go put_options.go archive_field.go restore_field.go
                      convert_preview.go convert.go backfill.go usage.go job_get.go job_rollback.go job_cancel.go
                      matrix_get.go matrix_put.go matrix_validate.go matrix_publish.go matrix_discard.go versions.go restore_version.go
                      role_access.go create_config.go issue_field_config.go role_defaults_get.go role_defaults_put.go routes.go
```

### 8.2 `CheckChange` (hot path, called by 02 on every status change and create)

```
func CheckChange(ctx, q, in):
  wf  := cache.Workflow(in.TeamID, in.IssueTypeID)            // team_issue_types lookup, process LRU by workflow_epoch
  // in the write transaction, before this check: SELECT 1 FROM statuses WHERE id = $to AND deleted_at IS NULL FOR KEY SHARE (lock order step 2, 02 3.1)
  to  := wf.Status(in.ToStatusID); if to == nil || to.WorkflowID != wf.ID: deny "status_not_in_workflow"
  mode := settings.Get("workflow.transition_mode", team)
  edges := wf.EdgesInto(to.ID)                                 // exact(from) and wildcard; disabled edges excluded
  if !in.Create:
     exact := edges.Exact(from); wild := edges.Wildcard()
     if mode == strict && exact == nil && wild == nil: deny "transition_not_allowed"
     edge := pick(exact if exact != nil && exact.Restricted else wild if wild != nil && wild.Restricted else exact ?? wild)
     if edge != nil && !acl.Allowed(actor, edge, team): deny "transition_acl"          // not overridable
  gs := gates.Select(wf, exact, wild, create=in.Create)         // enabled, applicable_on, when_filter via filter.Match(After)
  outcome := Evaluator.Evaluate(ctx,q,change)                   // all gates
  reqMissing := fieldcfg.Missing(ctx,q, RequirementInput{Team, Type, Create, ToStatus: to, After, IssueID})
  failures := union(outcome.Failures, requirementFailure(reqMissing))   // a synthetic GateFailure{gate_type:"field_requirement"} with gate_id = zero UUID
  if len(failures) > 0:
     if in.BypassGates: record; return allowed
     if in.Override != nil && authz.Can(actor,"gate.override"): return allowed, Overridden=ids, emit gate.overridden (tx)
     return !allowed, Failures
  return allowed
```
Edge pick uses unique index `(workflow_id, from_status_id, to_status_id)`; the cache holds per workflow: statuses, edges (+ACL subjects), gates ordered. Epoch = `config_epochs.workflow_epoch`; the cache validates with one cheap `SELECT workflow_epoch` per request (shared with the request's other epoch reads; cached 1 s in-process, bumps arrive via `workspace.config_changed` for instant invalidation).

**Status race (DEC-2).** `CheckChange` runs inside the issue transaction and takes `FOR KEY SHARE` on the target status row; the deletion and rebind jobs take `FOR UPDATE` on it only in their final transaction, and `issues_status_guard` (03) rejects a soft-deleted status, so a write into a status that is being deleted either commits first (the deletion plan sees the issue) or fails with `status_not_in_workflow`; during a rebind both workflows are valid for the type until the final transaction. RULE-56 note: the publish transaction is lock-order step 1 and never holds issue locks. Failures are reported as `extensions.failures[]` elements of `kind=requirement` (the zero-UUID pseudo gate stays in the `gate`/`gates` aliases for one release): `gate_id = 00000000-0000-0000-0000-000000000000`, `gate_type="field_requirement"` (documented value, UI renders as field prompt). Handler mapping (02 calls F06 helper `workflow.ToProblem(decision) *problem.Error`) builds the 422 body of section 4.3 and, after the transaction rollback, calls `gates.EmitFailedDetached(...)`.

Allowed moves SQL (cache miss path):
```sql
SELECT s.id, s.category, e.id AS edge_id, e.access_mode, e.is_enabled
FROM statuses s
LEFT JOIN workflow_transitions e
  ON e.workflow_id = s.workflow_id AND e.to_status_id = s.id
 AND (e.from_status_id = $2 OR e.from_status_id IS NULL)
WHERE s.workspace_id = $1 AND s.workflow_id = $3 AND s.deleted_at IS NULL AND s.id <> $2
ORDER BY s.sort_key;
-- indexes: statuses (workflow_id, sort_key) WHERE deleted_at IS NULL; workflow_transitions unique (workflow_id, from_status_id, to_status_id)
```
Gates fetch: `SELECT * FROM workflow_gates WHERE transition_id = ANY($1) AND is_enabled ORDER BY position` uses `(transition_id, position) WHERE is_enabled`.

### 8.3 Gate types (internal/gates)

```go
// Round 3 trim: `required_fields` and `role_in` are no longer gate types. Requirements come from the field-config `on_transition` effect (F06b); who may move is the transition ACL. The sketch below is kept for the field-requirement evaluator (no gate row, no exemptions).
func (requiredFields) Evaluate(ctx, q, ch, g) (Result, error) {
  var cfg RFConfig; json.Unmarshal(g.Config, &cfg)
  var miss []Missing
  for _, f := range cfg.Fields {
     if isEmpty(ch.After.Value(f.Field)) {
        reason := "required"
        miss = append(miss, Missing{Field: f.Field, Reason: reason})
     }
  }
  return Result{Passed: len(miss)==0, Missing: miss}, nil
}
// pr_merged: SELECT state, kind, provider FROM git_links WHERE issue_id=$1 AND kind = ANY($2) AND provider = ANY($3)   -- idx (issue_id)
// comment_required: ch.NewComment != nil && vis ok && utf8 length(plain) >= min_length, else recent comment check
```
`Evaluate` never writes. `Validate(cfg)` checks fields exist/not archived, roles/groups exist in workspace. Registry self-check on boot: every registered `Type.Key()` exists in `gate_types` and schema versions match, else the process refuses to start (CI test too).

### 8.4 Draft and publish (domain plug-in `workflow`)

Draft doc schema = 03 5.4 `workflow` v1 **without** `team_issue_types` and `status_visibility` (deviation, section 3). Ops are applied by pure functions `Apply(doc, op) (doc, error)` (unit-testable, deterministic; ids from args or UUIDv7 generator), then `Validate`. Validation on every save is synchronous for docs < 100 statuses/transitions (typically < 10 ms); async job `config.validate_draft` only above that.

Validation algorithm (`validate.Run(live, draft, teams)`): structural checks (RULE-1/2), transition endpoints in workflow, ACL rows exist (role/group ids exist via 01), gates (type registry, schema, entitlement, field refs via `fields.Exists`), strict reachability per team using this workflow (BFS), `deleted_status_referenced` via `config_references` for removed statuses, `unmapped_issues` for removed statuses lacking completed plan: `SELECT count(*) FROM issues WHERE status_id = ANY($removed)` (index `issues(status_id)`).

Apply (`publish.Apply(tx, live, draft, p)`) in order, all deferred-constraint tolerant:
1. statuses: delete-flag no-ops (plan did it); insert new (`sort_key` from doc); update changed columns; default swap (unset old, set new; deferrable unique); category changes -> collect ids.
2. transitions: diff by id; delete removed (cascade ACL, gates); upsert; ACL rows replaced per transition; gates diff (insert/update/delete) with `config_references` refresh (`workflow_gate` -> fields, statuses, roles).
3. SLA: for each status where `sla_pause` differs from `sla.PauseRulesForStatus`: `sla.SetStatusPause(ctx, tx, id, applies_to, reason_key, enabled, "workflow_publish")`.
4. workflow row: name/description/version++, `published_version = new`.
5. events: `workflow.updated`, `status.created|updated|reordered` (one `reordered` per publish with order array), `gate.*`, all with `origin.type='publish'`; `status.updated.changed` has `sla_pause`.
6. `config.Bump(tx, ws, "workflow")`; enqueue `issues.recompute_status_category` for changed categories; if any status colour/name changed nothing else needed (sync handles).
Diff for the viewer: RFC 6902 patch computed by F3 from snapshots; F06 supplies `Snapshot()` that is deterministic (sorted by id).

### 8.5 Status deletion job (`status_deletion.run`)

```
plan(ctx, statusID, replacements, confirm):
  validate RULE-31/32; impact := config_references WHERE target_type='status' AND target_id=$1
                          + sla.StatusReferenced + count issues by type:
    SELECT issue_type_id, count(*) FROM issues WHERE workspace_id=$1 AND status_id=$2 GROUP BY 1;  -- idx (workspace_id,status_id) INCLUDE (issue_type_id)
  insert status_deletion_plans(status='planned', issue_count, impact, replacements)
run(plan):                                  -- queue jobs-bulk, visibility timeout > batch time, idempotent by plan_id
  mark running; for each referrer with Remapper: Remap(tx, 'status', old, replacementFor(referrer)) in its own tx
  loop:
    tx; ids := SELECT id, issue_type_id FROM issues WHERE workspace_id=$1 AND status_id=$2 ORDER BY id LIMIT 500 FOR UPDATE SKIP LOCKED
    group ids by to_status (per-type map, else default)
    for each group: issues.port.SystemMoveStatus(ctx, tx, ids, to, via="status_deletion_plan")   -- emits issue.status_changed actor system
    update plan.moved_count; commit; emit job.progress (ephemeral)
    if len(ids)==0: break
  final tx: re-check count==0 (else loop); statuses.deleted_at=now(); delete edges/ACL/gates of status;
            sla.SetStatusPause(false); status_visibility rows deleted; plan completed; config.Bump; emit status.deleted
failure: plan failed, emit status_deletion.failed; status stays live (idempotent restart continues).
```
Throughput target: >= 2,000 issues/s (batch of 500 in <= 250 ms) => 1M issues in ~8-9 min.

### 8.6 Resolver and cache (`internal/fieldcfg`)

Units (attribute groups that are set together): `visible{is_visible}`, `required{required_mode, required_status_ids, required_status_categories}`, `customer_visible`, `customer_editable`, `edit{edit_mode, editable_by}`, `default{default_kind, default_value}`, `group{group_key, sort_key}`; mergeable maps: `label_i18n`, `help_i18n`, `placement`.

```go
func Fold(base FieldDefault, rows []Row /* ascending level */) (Resolved, SourceMap) {
  r := base
  for _, row := range rows {                       // level 0..3, later wins
     if row.IsVisible != nil          { r.Visible = *row.IsVisible;         src["is_visible"] = row.Scope() }
     if row.RequiredMode != nil       { r.Required = Required{*row.RequiredMode, row.StatusIDs, row.Categories}; src["required"] = row.Scope() }
     if row.CustomerVisible != nil    { ... }  if row.CustomerEditable != nil { ... }
     if row.EditMode != nil           { r.Edit = Edit{*row.EditMode, row.EditableBy}; ... }
     if row.DefaultKind != nil        { r.Default = Default{*row.DefaultKind, row.DefaultValue}; ... }
     if row.GroupKey != nil || row.SortKey != nil { r.Group = coalesce per field... }   // group+sort are one unit: set when either non-null, other keeps previous if null
     for lang, v := range row.LabelI18n { r.Label[lang] = v }  ... help ...  for k, v := range row.Placement { r.Placement[k] = v }
  }
  return r, src
}
```
Recompute for (team, type): load all `field_configs` rows of the workspace whose `(team_id IS NULL OR team_id=$team) AND (issue_type_id IS NULL OR issue_type_id=$type)` in one query (SQL in 03 4.2 or the simpler Go fold above, both must give identical results: a CI property test compares them), join non-archived `custom_field_defs` (+ options) and the built-in registry, then fold per field.

```sql
SELECT * FROM field_configs
WHERE workspace_id = $1 AND (team_id IS NULL OR team_id = $2) AND (issue_type_id IS NULL OR issue_type_id = $3)
ORDER BY COALESCE(builtin_key, custom_field_id::text), level;
-- unique (workspace_id, builtin_key, custom_field_id, team_id, issue_type_id) NULLS NOT DISTINCT + (workspace_id, team_id), (workspace_id, issue_type_id) partial indexes
```
Cache lookup (hot):
```sql
SELECT fields, source_map, fields_epoch, etag FROM effective_field_configs
WHERE workspace_id=$1 AND team_id=$2 AND issue_type_id IS NOT DISTINCT FROM $3;   -- unique index NULLS NOT DISTINCT
```
Stale/missing -> `pg_try_advisory_xact_lock(hashtext($ws||$team||$type))`; loser waits on lock then re-reads; winner upserts `ON CONFLICT (workspace_id, team_id, issue_type_id) DO UPDATE`. Job `fields.recompute(ws)` rebuilds all enabled combos, one tx per team, after each publish and each immediate field-def change affecting resolution (archive/restore/option change/type convert). Sweeper `config.sweep_effective_cache` deletes rows of removed combos. Process LRU keyed `(ws,team,type,epoch)`, 2,000 entries.

`ForActor`: filter by `authz.FieldMatrix` (one call), member type/customer flags, `editable_by` membership, `customer_editable` vs issue status category, compute `required_on_create`, `required_always`, language chain labels; deterministic ordering group rank then `sort_key`.

`Missing(in)` (server validation): for each field with requirement active (create: `on_create|always` and `on_transition` if status matches; update: `always` if the PATCH clears it, and `on_transition` when status changes to a matching status/category) where `After` value is empty and no exemption (`field_requirement_exemptions` lookup by `(workspace_id, issue_id, field_id|builtin_key)` unique index) -> `Missing{Field, Reason:"required"}`.

### 8.7 Matrix, cells, publish for `fields`

`PUT /v1/field-configs` applies `CellsPatch` to `document.field_configs` (draft doc: map key `"<field>|<team|->|<type|->"` -> row JSON; `reset` deletes the key; `unset` nulls attributes; a row with all attributes null is dropped at publish). Server-side attribute validation at save (types, enums, unit completeness e.g. `required_mode='on_transition'` needs targets, ids belong to the workflow(s) of the scope, `editable_by` role/group ids exist). GET matrix returns for the chosen scope the folded values with `source` and `own`, overlaying the draft doc (`dirty`).

Publish applier: diff doc rows vs `field_configs`; INSERT/UPDATE/DELETE; `field_config.updated` per changed cell (`changes` json); `config_references` refresh (`field_config` -> status ids of `required_status_ids`, role/group ids in `editable_by`); backfills per RULE-47/48; `config.Bump("fields")`; enqueue `fields.recompute`.

Validation (all codes from 03 3.32): `fields.required_without_default_on_create` (required on create, not customer-prompted, no default, in a flow with customer create), `fields.hidden_but_required` (warning), `fields.customer_editable_not_visible`, `fields.status_unknown`, `fields.option_archived_default`, `fields.limit_exceeded`, `fields.required_backfill` (resolution), `fields.role_field_not_user_type`. Backfill violation count query:
```sql
SELECT count(*) FROM issues i
WHERE i.workspace_id=$1 AND i.deleted_at IS NULL AND (i.custom->>$field IS NULL OR i.custom->>$field = '')
  AND (i.team_id = $team OR $team IS NULL) AND (i.issue_type_id = $type OR $type IS NULL)
  ;
-- bounded: LIMIT 100001 subselect; exact below 100k, estimated above
```

### 8.8 Fields lifecycle jobs

- `fields.convert` (phases): *preview* scans `issues.custom ? $field` in id keyset chunks of 5,000, applies `Converter.Convert(old) (new, ok, reason)`, aggregates `total/convertible/failing` + 20 samples; synchronous when estimated values <= 20k else job. *Run*: per batch of 500 in one tx: select ids with value `FOR UPDATE SKIP LOCKED`, insert backups `(job_id, issue_id, old_value)`, call `issues.port.SystemPatchCustom` (emits `issue.updated` actor system, `via='field_convert'`), increment counters; final tx swaps `type`, `type_config`, `schema_version+1`, emits `field.type_converted`. Rollback job restores from `field_change_backups` in batches and the old type; sweeper `fields.rollback_expire` deletes backups after `rollback_until` and marks `expired`.
- `fields.backfill`: `set_value`: batch `SystemPatchCustom` with a constant; no `exempt` or `block_publish` strategy exists (removed, batch 20). Emits `field.backfill_completed`.
- `fields.index_build`: `CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_icf_<ws8>_<field12> ON issues ((custom->>'<field uuid>')) WHERE workspace_id='<ws>'`; drop on `is_indexed=false`; emits `field.indexed`.
- `fields.suggest_index` nightly from query telemetry; `fields.rollback_expire` hourly.
- All jobs: idempotent per `(job_id, batch cursor)`, resumable, heartbeat, cancel flag checked each batch, `job.started/progress/completed/failed` events (kind mapping in addenda).

### 8.9 Registry contributions (job kinds, metrics owned here)

Job kinds (06 consolidates): `status_deletion.run` (event kind `status_replace`), `workflow.rebind_run` (`workflow_rebind`), `fields.recompute` (`field_recompute`), `fields.convert` (`field_convert`), `fields.backfill` (`field_backfill`), `fields.index_build` (`field_index_build`), `fields.suggest_index`, `fields.rollback_expire`, `config.publish_continue`, `config.sweep_effective_cache`. Queue: `jobs-bulk` except `fields.recompute` and `config.publish_continue` on `jobs-interactive`. Retention keys as 03 section 14.

### 8.10 Transactions and outbox

- Immediate writes (issue types, field defs/options, team types, visibility, role defaults): one transaction = row changes + `config.Bump` + `audit_log` + outbox events; handlers 202/200 after commit.
- Publish: single transaction (F3 publisher) wrapping `Domain.Apply`; enqueue jobs via outbox in the same tx.
- `gate.failed`: detached outbox write after rollback (own tx, best effort, failure only logged).
- Locks: draft row `FOR UPDATE`; `config_epochs` row update serialises publishes per workspace (negligible).

## 9. UI design

Feature folders: `src/features/admin-workflow/`, `src/features/admin-fields/`, `src/features/admin-issue-types/`, `src/features/gates/` (shared retry dialog), `src/features/fields/widgets/` (field editors shared with create/detail; owned by the issue UI features, F06 consumes `FieldWidget`). Admin pages are server-driven (RTK Query) with a local **draft store**; they read config entities from the sync store when available (ADR-012).

### 9.1 Components

| Component | Props (main) | States |
|---|---|---|
| `WorkflowListPage` | none | loading skeleton (first load only), empty ("No workflows" + create), error (retry), forbidden (no `workflow.read`), offline (read from cache, create disabled) |
| `WorkflowCard` | `workflow`, `usage` | |
| `WorkflowEditorPage` | `workflowId` | all four + `draftConflict` banner, `strict-mode` hint, `readonly` below permission, `publishing` |
| `DraftBar` | `draft`, `validation`, `canPublish`, `plan` | no draft hidden; `open` shows "N changes", Validate, Discard, Publish; Free/Pro (no `draft_publish`): shows "Save" only and "Changes apply immediately" |
| `StatusList` | `statuses`, `onOp` | groups by category in rank order (triage, backlog, unstarted, started, completed, canceled), virtualised above 50, drag reorder (pointer capture) + `Alt+Up/Down`; per row inline rename, colour, category menu, default radio, customer label popover (per language), SLA pause switch (hidden without `sla`), delete (opens `StatusDeleteDialog`) |
| `StatusDeleteDialog` | `status` | steps: impact (counts, referrers with auto-remap checkbox, blockers) -> replacement per type (default + overrides, category warning needing confirm) -> progress (job channel) |
| `TransitionMatrix` | `statuses`, `transitions`, `mode` | grid `role="grid"`, rows=from (plus "Any status"), cols=to; cell states: none/allowed/restricted/has-gates; arrows move, `Space` toggles, `Enter` opens panel, `Delete` clears; row/column header actions (allow all/none); strict-mode banner explains meaning; free mode shows only restriction/gate markers |
| `TransitionPanel` | `transition` | tabs Access (mode, subjects list with role/group/member-type pickers, allow/deny), Gates (list + add), Label |
| `GateEditor` | `gate`, `gateTypes` | schema-driven form per gate type (field pickers, role pickers, comment visibility/min length, PR options), `when_filter` filter builder (shared with views), message per language, entitlement lock badge |
| `TeamWorkflowSettings` | `teamId` | default workflow select, transition-mode switch (settings key, `team.settings.workflow.edit`), per type rows: enable switch, workflow select, template, SLA policy, order drag; rebind opens `StatusMappingDialog` |
| `StatusMappingDialog` | `fromWf`,`toWf`,`counts` | prefilled proposal (basis chips), manual override, confirm; used for rebind and by issue type-change flow |
| `StatusVisibilityPanel` | `teamId` | matrix statuses x (everyone, roles, groups, member types) |
| `IssueTypesPage` / `IssueTypeDrawer` | | list, create/edit (names per language, icon, colour, level, hierarchy chips), archive/restore, usage counts |
| `FieldCataloguePage` | | tabs Built-in/Role/Custom/Archived, search, "New field" (key slug live validation, type picker, options editor, type_config form, role-field toggle), row actions archive, change type, usage, duplicate config to scope |
| `FieldConfigMatrixPage` | `scope` | scope selector (Workspace default, Team, Issue type, Team + type) with team/type pickers; table virtualised (<= 250 rows); columns Visible, Required, Customer visible, Customer editable, Edit permission, Label/help, Default, Group/position, Placement; each cell shows effective value + source badge (`default/workspace/team/type/team+type`), inherited values muted; editing sets the value at selected scope; "Reset to inherited" per cell/row; dirty cells highlighted |
| `RequiredModePopover` | | never/on create/on transition (status+category multiselect from the scope's workflows)/always |
| `LivePreviewPane` | `scope`, `doc`, `as` | renders create form and issue sidebar for the draft config and chosen role (select incl. customer); uses client `fold.ts` + `GET /field-configs/role-access` cache; shows required stars, hidden/locked fields, label language switch |
| `FieldLifecycleDialogs` | | `ConvertDialog` (compat table, preview counts, failing samples, option mapping, on_fail), `BackfillDialog` (set value / exempt / block, filter builder, count), `UsageDrawer`, `ArchiveConfirm`, `JobProgressToast` |
| `RoleDefaultsEditor` | `teamId|projectId` | per role field user pickers, "no default" explicit toggle |
| `GatePromptDialog` (`src/features/gates`) | `failure: GateFailed`, `onRetry(patchExtras)` | renders `prompt.fields` with `FieldWidget`, comment composer when `prompt.comment`, override section (reason textarea) when `can_override`; Retry builds the extras merged into the original PATCH |

Keyboard: reorder `Alt+Up/Down` (08); Esc closes panels; matrix/grid navigation arrows, Home/End, `Space`, `Enter` (component scope, documented in-page); command-menu entries (08 `Mod+K`): "Go to Workflows", "Go to Fields", "Publish workflow draft", "Discard draft". No new global chords.

### 9.2 State, mutations, optimistic behaviour

- **Draft store** (`workflowDraftSlice`, `fieldDraftSlice`): ops are applied locally immediately by the same pure op functions as the server (shared TS port with golden vectors `testdata/draft_ops_vectors.json`), queued, debounced 400 ms into `PATCH` with the last known `expected_draft_version`; on `409` refetch draft, replay unsent ops if commutative else show conflict banner. Reorder and toggles are optimistic; rollback on non-409 failure with toast.
- **Live preview**: `src/features/admin-fields/preview/fold.ts` is a TS port of `fieldcfg.Fold`; verified against `testdata/resolver_vectors.json` run by both Go and Vitest (identical output required). Role access map comes from `GET /v1/field-configs/role-access` (cached per role, ETag); recomputation is local, < 16 ms for 250 fields (worker not needed).
- **Publish**: not optimistic. Disabled until `validation.ok`; shows diff (from versions API + local doc diff), warnings checklist, backfill choices, then `POST publish`; `202 waiting_backfill` shows progress via job channel.
- **Immediate edits** (issue types, field defs, team types, visibility, role defaults): optimistic with rollback; success updates RTK cache + sync entity.
- **Gate retry** (`withGateRetry(mutate)`): wraps any status/create mutation; on `422 gate_failed` opens `GatePromptDialog`, on submit re-runs the original mutation with extras (`custom_fields`, `comment`, `gate_override`) and a **new** `Idempotency-Key`; on cancel rolls back the optimistic status move (card snaps back) and shows no error toast.

### 9.3 Sync-store entities, indexes, fallbacks (ADR-012)

Read (bootstrap + delta, server-filtered): `workflow`, `status` (customer label for customers; hidden statuses removed per caller), `workflow_transition` (id, from, to, `allowed_for_me`, `restricted`, `has_gates`; no ACL subjects or gate config for non-admins), `team_issue_type`, `issue_type`, `custom_field_def` (+options), `effective_field_config` (per (team,type), caller-filtered, ETag), `settings` key `workflow.transition_mode`. Local indexes: statuses by `workflow_id` ordered by category rank + `sort_key`; transitions by `(workflow_id, from)`; `team_issue_type` by `team_id`; field configs by `(team_id, issue_type_id)`. Pickers/boards/create forms read these locally with zero network; `GET /transitions` and `create-config` are the server fallbacks (cold cache, epoch mismatch via `workspace.config_changed`). Drafts, versions, usage, matrix, jobs are server-driven (RTK Query), not synced. Written entities: none are written through the sync mutation queue (admin config requires online; offline shows read-only banner).

### 9.4 i18n keys (`src/i18n/en/admin-workflow.json`, `admin-fields.json`, `gates.json`)

`admin.workflow.title`, `.list.empty`, `.list.usage`, `.new`, `.clone`, `.archive`, `.restore`, `.editor.statuses`, `.editor.transitions`, `.editor.draftBy`, `.editor.noChanges`, `.status.add`, `.status.category.<category>`, `.status.default`, `.status.customerLabel`, `.status.slaPause`, `.status.slaPause.noEntitlement`, `.status.delete`, `.delete.impact`, `.delete.replacement`, `.delete.confirmCategory`, `.delete.blockers`, `.delete.progress`, `.matrix.title`, `.matrix.free`, `.matrix.strict`, `.matrix.cell.allowed|restricted|gates|none`, `.matrix.anyStatus`, `.acl.everyone|restricted|allow|deny|subject.<type>`, `.gate.add`, `.gate.type.<key>`, `.gate.message`, `.gate.entitlement`, `.team.defaultWorkflow`, `.team.transitionMode`, `.team.rebind.mapping`, `.visibility.title`, `.draft.save|validate|publish|discard|published|conflict|backfillWaiting`, `.versions.title|restore`; `admin.fields.title`, `.tab.builtin|role|custom|archived`, `.new`, `.key.hint`, `.type.<type>`, `.options.*`, `.matrix.scope.<scope>`, `.matrix.col.<attr>`, `.matrix.source.<source>`, `.matrix.reset`, `.required.<mode>`, `.preview.title|as`, `.archive.confirm`, `.convert.*`, `.backfill.*`, `.usage.*`, `.index.suggest`, `.roleDefaults.*`; `errors.<code>.message` for every code in 03 3.32 and every op error code of 4.2 (the code already carries its `workflow.` or `fields.` prefix, for example `errors.workflow.multiple_default_status.message`); `errors.field.<code>` for the generic field codes of 4.2 (`invalid`, `invalid_uuid`, `invalid_json`, `too_large`, `too_many_items`, `invalid_enum`, `invalid_type`, `invalid_date`, plus the documented `required`, `duplicate`, `unknown_reference`, `too_long`); `errors.gate_failed.message`, `errors.transition_not_allowed.message`, `errors.status_not_in_workflow.message`, `errors.not_enabled_in_team.message` (replaces the dropped `error.type_not_enabled`), `errors.transition_acl.message`, `errors.field_locked.message`, `errors.workflow_in_use.message`, `errors.rebind_in_progress.message`, `errors.workflow_unmapped_issues.message`; `gate.required_fields.default`, `gate.role_in.default`, `gate.pr_merged.default`, `gate.comment_required.default`, `gate.prompt.title`, `gate.prompt.override.reason`, `gate.prompt.retry`. Default-language names of seeds are data, not catalogue keys. Pseudo-locale test must pass (no hard-coded strings, ICU plurals for counts).

### 9.5 A11y, responsive, smoothness, Shadow DOM

- Matrix and field table use `role="grid"` with roving tabindex; every cell has `aria-label` like "Resolved to Done: restricted, 2 gates"; effect (allow/deny) conveyed by text and icon, not colour only; drag reorder has a keyboard path and `aria-live` announcements ("Moved In Review above Done"); dialogs trap focus and restore it; validation lists are `role="alert"`; contrast >= 4.5:1 for status colours via a computed text colour; `prefers-reduced-motion` disables row move animation.
- Responsive: >= 1024 px full editor (two panes); 768-1023 px single pane with side panel as drawer; < 768 px read-only lists plus notice "Open on a larger screen to edit" (matrix editing is not offered on phones).
- Smoothness: no spinner for locally available metadata; first paint of lists from the sync store < 100 ms; matrix virtualised with fixed row height 40 px; op application < 16 ms; panel animations 120-180 ms transform/opacity only; no layout thrash (measure once); bundle: admin-workflow and admin-fields are lazy chunks, each < 60 KB gzip excluding shared widgets; drag uses pointer capture and snap.
- Shadow DOM: popovers/menus/dialogs portal into the module's shadow root container (`getRootNode()` based), no `document.querySelector`; styles via adopted stylesheets; focus management uses `ShadowRoot.activeElement`; keyboard events registered on the module root, not `window`, except the keymap service.

## 10. Work units

Fields and field-config units (F06-10 to F06-15, F06-24 to F06-26) are in `F06b-fields-and-field-config.md`; this table lists the F06a units. Launch tier: all units below are launch (23 units plus F06-41). Sizes: S <= 0.5 day, M ~ 1-2 days, L ~ 3-4 days. "Mock" = mock server fixtures from unit F06-17.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F06-01 | Migrations for F06 tables | infra | `db/migrations/wfc/0002_workflows_statuses.sql` ... `0007_role_defaults.sql` (as in 03 section 12; plus the deferrable-unique and index requests of section 3) | 01/02/05/06 migrations present (stubs ok) | migrations apply and roll forward on empty and populated DB; RLS forced; composite FK tests; max-30 trigger; one default status; `check_transition_workflow` | M | 17 |
| F06-02 | Gate registry and evaluator (launch types `comment_required`, `pr_merged`) | api | `internal/gates/{registry,evaluator,select,override,detached_event}.go` + 2 type files | F06-01 interfaces, F00-U40 (`events.EmitDetached`), 06 `gate_types` seed | all RULE-15..27 unit tests; fails closed on unknown type; boot self-check against `gate_types`; non-interactive callers (rules, git, macros) that fail a gate fail without partial write and surface on the run log (Q10) | M | 03, 10 |
| F06-03 | Workflow engine (resolve, CheckChange, ACL, allowed moves) | api | `internal/workflow/engine/*.go` | 01, 02 interfaces, F06-02 | RULE-8..14, 28; p95 < 5 ms warm (benchmark); `AclReader` contract test with 01 | L | 02, 10 |
| F06-04 | Draft ops and validation | api | `internal/workflow/draft/*.go`, `internal/workflow/validate/*.go` | F06-01 | every op pure and idempotent; validation codes of 03 3.32 (workflow) each have a failing test; strict reachability | L | 05 |
| F06-05 | Workflow publish applier, versions, restore | api | `internal/workflow/publish/*.go` | F06-04, F3 publisher | single-tx publish; events with `origin=publish`; SLA write-through rolled back on failure; RULE-56..58 | L | 07 |
| F06-06 | Workflow HTTP handlers | api | `internal/workflow/http/{list_workflows,create_workflow,get_workflow,patch_workflow,validate_workflow,publish_workflow,discard_draft,archive_workflow,versions,restore_version,status_mapping,gate_types,routes}.go` | F06-04/05, 17 | contract tests green for those operations; below-Plus auto-publish path; idempotency replay | M | 08, 09 |
| F06-07 | Status deletion plan + job + remap | api | `internal/workflow/deletion/*.go`, `internal/workflow/http/delete_plan_*.go` | F06-05, 02 `SystemMoveStatus`, F03-33 (referrer remappers) | RULE-31..36; 100k-issue integration moves with progress, resumable after kill -9 | L | 06, 08 |
| F06-08 | Team issue types, rebind job, status visibility | api | `internal/workflow/{teamtypes,rebind}/*.go`, `internal/workflow/http/{team_issue_types_get,team_issue_types_put,allowed_transitions,status_visibility}.go` | F06-03 | RULE-28..30; `409 workflow.unmapped_issues` body; hidden statuses omitted per caller | M | 06, 07 |
| F06-09 | Issue types admin API | api | `internal/workflow/issuetypes/*.go`, `internal/workflow/http/issue_types_*.go` | 02 tables | RULE-37/38; hierarchy cycles rejected; events | M | 06 |
| F06-16 | SLA pause write-through | api | `internal/workflow/slaadapter/apply_sla.go`, `internal/workflow/slaadapter/adapter.go` (invoked from the publish applier via the `SlaApplier` interface owned by F06-05) | F06-05, 05 `SetStatusPause` | RULE-7; publish failure leaves 05 rows unchanged; entitlement `sla` gating | S | 14 |
| F06-17 | Contracts and contract tests | api | `contract/workflow.yaml`, `contract/fields.yaml`, `internal/workflow/contract_test.go`, `internal/fields/contract_test.go` | F2 common.yaml | spec lints (valid OpenAPI 3.1); every operation has a conformance test hitting a real handler; generated SDK builds | M | all api |
| F06-18 | Seeds, fixtures and mocks | infra | `testdata/f06/{workflows,fields,field_configs}.json`, `testdata/draft_ops_vectors.json`, `mocks/f06/*.ts` | none | mock server serves every endpoint with Software/Support/Blank data; used by UI units | M | 01 |
| F06-19 | UI foundations (api hooks, draft stores, sync entities, `fold.ts`, op port) | ui | `src/features/admin-workflow/{api.ts,draftSlice.ts,ops.ts}`, `src/features/admin-fields/{api.ts,draftSlice.ts,preview/fold.ts}`, `src/sync/entities/{workflow,status,transition,teamIssueType,fieldConfig}.ts` | F06-18 | Vitest runs both vector files identical to Go; draft store replay/conflict tests | M | 20.. |
| F06-20 | Workflow list and status editor | ui | `src/features/admin-workflow/{WorkflowListPage,WorkflowCard,WorkflowEditorPage,StatusList,DraftBar}.tsx` | F06-19 | drag + `Alt+Up/Down` reorder; SLA toggle hidden without entitlement; draft bar states; pseudo-locale clean | L | 21, 24 |
| F06-21 | Transition matrix, panel, gate editor | ui | `src/features/admin-workflow/{TransitionMatrix,TransitionPanel,GateEditor,AclEditor}.tsx` | F06-19 | grid a11y (axe), keyboard navigation, schema-driven gate forms from `/gate-types`, strict banner | L | 20 |
| F06-22 | Team workflow settings, mapping dialog, status visibility, delete dialog | ui | `src/features/admin-workflow/{TeamWorkflowSettings,StatusMappingDialog,StatusVisibilityPanel,StatusDeleteDialog}.tsx` | F06-19 | deletion wizard drives plan->execute->progress against mock; rebind mapping prefilled | M | 20, 21 |
| F06-23 | Issue types page | ui | `src/features/admin-issue-types/{IssueTypesPage,IssueTypeDrawer,HierarchyEditor}.tsx` | F06-19 | create/edit/archive/restore; hierarchy chips validation | M | 20 |
| F06-27 | Gate prompt library | ui | `src/features/gates/{GatePromptDialog,withGateRetry,buildRetryPatch}.ts(x)` | F06-18 | atomic retry replays PATCH with new idempotency key; card snaps back on cancel; override reason flow | M | 20-26 |
| F06-28 | Draft/version UI (diff, history, restore) | ui | `src/features/admin-workflow/{DiffView,VersionsDrawer}.tsx`, `src/features/admin-fields/{FieldsDiffView,FieldVersionsDrawer}.tsx` | F06-19 | diff renders JSON-patch semantically; restore opens draft; conflict banner | M | 25 |
| F06-29 | End-to-end tests | infra | `e2e/f06/{workflow-publish,gate-retry,status-delete,fields-matrix,convert-rollback,customer-view}.spec.ts` | F06-06..28 | all scenarios in section 11 pass on Floci stack | L | none |
| F06-30 | Observability, docs, i18n catalogue | docs | `internal/{workflow,fields,gates}/metrics.go`, `docs/runbooks/f06-config.md`, `src/i18n/en/{admin-workflow,admin-fields,gates}.json` | all | dashboards render; every i18n key in section 9.4 exists; runbook covers stuck jobs | M | 29 |
| F06-31 | Sync providers for status, workflow, field def, field config | api | `internal/workflow/syncprov/{status,workflow,transition}.go`, `internal/fieldcfg/syncprov/{field_def,field_config}.go` | F06-05, F06-10, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Status, Workflow, FieldDef, FieldConfig and gate-less transitions with `authz.SQL` / S1 / customer projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F17-U14 |
| F06-40 | Free-plan parity test (no plan caps on workflows, gates, custom fields; the four always-true entitlement keys and `x-entitlement` marks are dropped) | api | `internal/entitlements/f06_limits.go`, `internal/entitlements/f06_limits_test.go` | F06-03, F06-02 | Free workspace creates a 2nd workflow, 20 gates and 30 custom fields without 402; only the plan-independent safety ceilings (200 fields) reject; table test across all four plans shows identical limits | S | |
| F06-41 | Status guard: `FOR KEY SHARE`, soft-deleted status rejection, dual-workflow validity during rebind | api | `internal/workflow/statuslock/{lock,guard}.go`, `db/migrations/wfc/0008_status_guard.sql` (extends `issues_status_guard`, 03), `internal/workflow/statuslock/lock_test.go` | F06-01, F06-03, F06-07 | write into a status while its deletion final transaction commits returns `status_not_in_workflow` or lands before the plan and is moved, never orphaned; role deletion is blocked while a transition references the role (Q7); lock-order test of 02 3.1 passes with the publish shape | M | 08 |

## 11. Test plan

**Unit.** Pure draft ops (each op idempotent, id generation, 30-status cap); validation codes (each of the 17 workflow and 8 fields codes has one failing and one passing fixture); `Fold` golden vectors (unit sets, per-key merges, `default_kind='none'` clearing, group/sort unit); gate evaluators (empty-value matrix, exemptions, role/group/member-type, PR states, comment length with unicode and emoji); edge selection (exact restricted over wildcard, disabled edges); config requirement matrix create vs update vs transition; compat matrix and converters; type_config value validation.

**Contract.** Every operation in `workflow.yaml`/`fields.yaml` has a request/response conformance test (happy, 400/422, 403 per atom, 402 per entitlement, 409 stale version); `gate_failed` body validated against `GateFailedProblem`; ETag/304 behaviour; pagination keyset stability; idempotent replay returns identical response.

**Integration (Floci/docker, Postgres 16).**
1. Publish a Software workflow draft edit (rename, new status, edge, gate, SLA toggle) -> one version, events present with `origin=publish`, `sla_pause_rules` row exists, sync delta received; force a failure in the SLA adapter -> nothing changed.
2. Strict mode with restricted edge `in_review->done` (dev lead allow, support agent deny): allowed/denied/gate paths via 02 PATCH; `Alt` drag equivalent via bulk path.
3. `gate_failed` atomic retry: Support `resolved` needs resolution + external comment: first PATCH 422 with both gates in `gates[]`; second PATCH with fields + comment succeeds in one request; issue never half-updated; `gate.failed` detached event recorded once.
4. Status deletion with 100k issues across 3 types (per-type replacements), kill worker mid-way, resume, final state exact; 05 refusal path; rules remapped; webhook/view refs listed.
5. Rebind workflow with mapping on 20k issues; concurrent edit rejected `rebind_in_progress`.
6. Field matrix: layered resolution across 4 scopes (golden), draft diff, publish with `required` + backfill `exempt` on 200k issues -> `202`, continuation publishes, exempt issue editable until it gets a value; `block_publish` keeps 422.
7. Convert text->select with option map on 50k values, 2% failing, `on_fail=clear`; rollback restores; after window `410`; concurrent PATCH to the field returns `409 field_locked`.
8. Effective cache: epoch bump invalidates, 50 concurrent cold requests compute once (advisory lock), ETag stable when unrelated field changes.
9. Below-Plus plan: PATCH auto-publishes; invalid PATCH changes nothing.

**Security.** Tenant isolation: two workspaces, every id-taking endpoint with foreign ids returns 404/422 and RLS blocks direct SQL; IDOR on plans, jobs, drafts, versions; atoms matrix: each endpoint called by roles lacking one of its atoms -> 403 (including combined atoms such as `sla.policy.manage` for the pause op, `gate.manage` for gate ops); customer/guest see `customer_label`, no hidden statuses, no gate config, no internal field values in create-config; security-level restricted counts not leaked in impact/usage; SQL injection and JSON-injection in `type_config.regex` (ReDoS guard: RE2 only, 200 chars cap, 50 ms match timeout), `when_filter` AST depth cap 8, sanitized i18n text (no HTML); override requires `gate.override` and reason; ACL deny not overridable; unknown gate type fails closed; size limits (draft doc 5 MB, 200 ops per PATCH).

**Performance (volumes from `15-performance-budget.md`, 1M issues, 100 teams x 10 types x 150 fields).**
- `CheckChange` incremental server time p95 < 8 ms warm, < 30 ms cold (excludes the issue write itself); status change confirm total p95 < 300 ms.
- `GET create-config` p95 < 20 ms warm, < 80 ms cold recompute; `field-config` p95 < 25 ms.
- `GET /field-configs` matrix (250 rows) p95 < 120 ms; `PUT /field-configs` (100 cells) p95 < 150 ms.
- Workflow publish (30 statuses, 900 edges, 50 gates) p95 < 1 s; validation < 50 ms.
- Recompute job all combos < 30 s; status deletion >= 2,000 issues/s; convert/backfill >= 2,000 issues/s with API p95 unaffected (> 150 ms alarm).
- UI: matrix scroll 60 fps with 250 rows; op-to-pixel < 100 ms; draft op application < 16 ms; lazy chunks < 60 KB gzip.

**Accessibility.** axe on both admin pages and dialogs; keyboard-only run of reorder, matrix toggle, gate add, publish; screen-reader names for cells; focus restore after dialogs; reduced motion; high-contrast mode.

**i18n.** Pseudo-locale (+30% length, RTL `ar`) renders without truncation breaking controls; all keys of 9.4 exist; ICU plurals for counts; per-language label/help editing falls back `user -> workspace default -> en`.

**Migration.** Apply `wfc/0002-0007` forward on a DB with seed data; re-run idempotent seeds; deferrable constraints verified (default swap, edge replace); down-path not supported (expand/contract) but contract migrations tested on snapshot.

## 12. Observability

- **Log fields** (structured): `workspace_id, user_id, request_id, actor_type, team_id, issue_type_id, workflow_id, from_status_id, to_status_id, via, gate_ids, gate_types, decision(allowed|acl|not_allowed|gate_failed|overridden|bypassed), draft_id, draft_version, config_version, plan_id, job_id, field_id, epoch`.
- **Metrics:** `workflow_check_change_duration_seconds{result}`; `gate_eval_total{type,result}`, `gate_eval_duration_seconds{type}`; `gate_failed_total{type,via}`; `gate_override_total`; `workflow_cache_hit_ratio`; `fieldcfg_effective_lookup_total{hit|stale|miss}`, `fieldcfg_recompute_duration_seconds`, `fieldcfg_recompute_singleflight_waits_total`; `config_publish_duration_seconds{domain}`, `config_publish_conflict_total{domain}`, `config_validation_errors_total{code}`; `status_deletion_moved_total`, `status_deletion_batch_duration_seconds`; `field_job_processed_total{kind}`, `field_job_failed_total{kind}`; `field_locked_rejections_total`.
- **Traces:** spans `workflow.check_change` (children: `acl`, `gates.evaluate`, `fieldcfg.missing`), `config.publish` (children per applier step), `fieldcfg.recompute`, `jobs.status_deletion.batch`; attributes carry ids above, never user content.
- **Alarms:** gate evaluation alone (own budget, `gate_eval_duration_seconds` p95 > 25 ms; `CheckChange` as a whole keeps its 8 ms budget) for 10 min; effective cache `stale+miss` ratio > 5% for 10 min after steady state; recompute job > 120 s; any job `failed` or no heartbeat 5 min; publish conflict rate > 20% (UX); `unknown_gate_type` failures > 0 (downgrade drift); status deletion throughput < 500 issues/s.
- **Dashboard** "Config engine": gate outcomes by type, top failing gates (admin insight), cache health, publish rate and latency, job queue depth and durations, field lock rejections.

## 13. Rollout

- **Flags/entitlements:** `workflow_custom`, `issue_types_custom`, `gates`, `custom_fields`, `draft_publish`, `integrations_git`, `sla` (existing keys); platform flag `f06.gate_prompt_ui` (default on) and kill switch `f06.gates_enforce` (default on; off = gates and field requirements log-only, ACL still enforced; instance-admin only; **expires after 24 h by default and writes one audit row per use**, Q6); `f06.matrix_preview` (default on).
- **Order:** migrations `wfc/0002-0007` -> deploy API behind routes -> seed blueprints (blueprint feature) -> enable UI chunks. Backfill: on first deploy run `fields.recompute` for all workspaces and `config_references` rebuild job for gates/field configs (owners' nightly self-healing job covers the rest).
- **Back-compat:** additive routes only; `gate_failed` body superset of 12-api-conventions (`gate.rule_id` -> `gate_id`); announced in API changelog.
- **Kill switch / rollback:** feature flags above; draft/published content is versioned so a bad publish is undone by restore; convert has the 14-day rollback; status deletion has no undo (documented in the confirm dialog).
- **Docs to update:** `ui/admin-workflow.md` and `ui/admin-fields.md` (endpoint list, rebind and visibility immediate), `12-api-conventions.md` section 6 (`gate_id`, `gates[]`), `03` section 5.4 (draft document deviations), `catalogs/*` via addenda merge, runbook `docs/runbooks/f06-config.md`.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F06-1 | Where does the gate evaluator code live (03 says "owned by 06")? | F06 `internal/gates` / 06 | **F06 owns code and evaluator; 06 owns `gate_types` table, seeds, entitlement registry, `gate.failed` consumers** | Moving it later is a package rename; interfaces unchanged |
| D-F06-2 | Are field definitions part of the `fields` draft? | in draft (03 5.4) / immediate | **Immediate** (inert until configured); draft carries configs + backfills | If drafts must include defs, add `custom_fields` to the doc and apply in the same tx; moderate |
| D-F06-3 | Issue type edits through draft/publish? | draft / immediate | **Immediate** (02 3.2 says "go through draft" but 03 has no `issue_types` domain) | Adding a domain needs new `config_drafts.domain` value (R23) |
| D-F06-4 | `team_issue_types` and `status_visibility`: in the workflow draft or immediate endpoints? | draft (03 5.4) / immediate | **Immediate** with rebind mapping job | Draft-carried would let admins stage team rollout; larger apply step |
| D-F06-5 | Meaning of `customer_editable='until_triaged'` | status category in (triage, backlog, unstarted) / not yet assigned / dedicated `triaged_at` | **category in (triage, backlog, unstarted)** | Customers may edit longer/shorter than intended; one-line change |
| D-F06-6 | Free-plan meaning of "basic" workflows/gates | caps / looser | **ANSWERED (batch 6): no extra Free limits (Linear's only); `workflow_custom`, `gates`, `custom_fields` entitlements granted on Free with plan-independent safety ceilings; addenda B Free caps superseded (addendum to be aligned by its owner)** | none |
| D-F06-7 | Build `POST /v1/issues/{id}/gate-override` from the catalogue? | separate endpoint / `gate_override` field on PATCH | **PATCH field** (atomic with the change; no half state) | Endpoint can be added later as sugar |
| D-F06-8 | Publish with backfill: wait for jobs (202 + continuation) or publish first and backfill after | wait / publish-first | **wait** (no window where existing issues violate the new rule) | Slower publish for big workspaces; publish-first risks failing edits |
| D-F06-9 | Live preview resolver: server round trip or TS port | server / TS port with golden vectors | **TS port + vectors** (instant preview, ADR-012) | Two implementations to keep equal; vectors guard it |
| D-F06-10 | Requirement failures reported as a pseudo gate (`gate_id` zero, `gate_type=field_requirement`) | pseudo gate / separate `extensions.requirements` | **pseudo gate** (one prompt flow in UI) | Clients must special-case zero id; documented |
| D-F06-11 | Does `on_transition` apply on create when the created status matches? | yes / no | **yes** (entering counts) | Importer/API creating directly into Done must pass or bypass; documented |

## 15. Definition of done

- [ ] All F06a work units merged (F06b has its own); every RULE-n has a passing automated test referencing its id.
- [ ] `contract/workflow.yaml` and `contract/fields.yaml` lint, merged into `openapi.yaml`, SDKs regenerated, conformance tests green.
- [ ] 02 calls `workflow.Engine.CheckChange` on every status change and create, and `gates.EmitFailedDetached` after rollback; 01 uses `AclReader`; 05 write-through verified in an integration test.
- [ ] Draft/publish for `workflow` and `fields` works with F3 framework; below-Plus auto-publish verified; versions list, diff and restore work.
- [ ] Events and atoms used exist in catalogues or addenda (`F06-events.md`, `F06-permissions.md`); entitlement keys and limits registered with 06.
- [ ] Security tests pass (tenant isolation, IDOR, atom matrix, customer view, ReDoS guard); no gate bypass except audited paths and the `f06.gates_enforce` kill switch (24 h expiry, one audit row per use).
- [ ] Performance targets in section 11 met on the 1M-issue dataset; recompute and deletion throughput verified.
- [ ] UI: both admin areas, dialogs and gate prompt complete with all states (loading/empty/error/forbidden/offline); axe clean; keyboard paths work; pseudo-locale and RTL pass; Shadow DOM verified in the embedded host; bundle budgets met.
- [ ] Metrics, logs, traces, alarms and dashboard live; runbook written; kill switches tested.
- [ ] Docs updated (section 13) and DECISIONS-NEEDED reviewed with owner.
