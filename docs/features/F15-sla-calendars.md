# F15 SLA policies, calendars and the clock engine (feature doc v2)

Status: draft for review. Conventions: `features/_CONVENTIONS-v2.md`. Owners of data: `data-model/05-service-desk.md` section 4 (all `sla_*`, `calendars`, `holidays`, `issue_sla*`), `data-model/04-planning-views-content.md` 12.5 (`sla_stats_daily`). Event addendum: `catalogs/addenda/F15-events.md`. No new permission atoms.

Boundary note (Owner-approved, Dec 4 2026, CAP-ITSM-1): SLA policies, calendars and escalations here serve **external customer support tickets**. SLA escalations (notify, set priority, reassign, run a rule) are not an on-call or paging platform; an enterprise on-call or alerting platform is an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026). Whether internal workplace and IT requests (the Linear Asks equivalent) use SLA is not specified: Missing specification (owner question).

## 1. Summary and scope

F15 delivers the SLA subsystem end to end: admin configuration (policies, targets, applicability, pause rules, escalations, calendars, holidays), the **clock engine** (event-driven recompute into `issue_sla`, scheduler tick, business-hours arithmetic with DST), ticket-level display and overrides, triage SLA, reports, webhooks, and the customer-facing due-time setting.

| In scope (launch) | Out of scope |
|---|---|
| Policies with immutable versions, targets per priority and optional issue-type override, three metrics (`triage`, `first_response`, `resolution`), business or calendar time per target | SLA for non-issue entities (projects, tasks) |
| Applicability rules (ordered, first match), customer/tier pins, `team_issue_types.sla_policy_id`, default fallback | Per-user working hours / out-of-office awareness |
| Calendars: weekly intervals, time zone, holidays (manual, ICS, bundled presets), 24x7, per-team assignment, customer/tier override | Holiday auto-refresh from ICS URL (D-sd-7: manual re-import) |
| Pause rules (workspace-scope status toggle, policy-version status/filter rules), pause log | Pausing by arbitrary SQL/automation (only rules) |
| Escalation steps (percent, after breach), implicit breach step, actions `notify`, `set_field priority`, `reassign`, `run_rule` | Escalation actions on fields other than `priority` (use `run_rule`) |
| Clock engine, `tick-sla`, `issue_sla`, `issue_support.sla_state`/`sla_next_due_at`, catch-up after outages | Backfilling SLA for imported open issues (D-F15-9: none) |
| Overrides (`extend`, `reduce`, `stop`, `reset`, `resume_stopped`) with reason; reopen `resume`/`restart` | Customer-visible breach state, SLA notifications to customers |
| Reports on `sla_stats_daily` (+ live at-risk panel), CSV export, dashboard widget feed | The dashboard widget UI itself (F-dashboards owns it; F15 supplies the data) |
| Webhook `IssueSLA` (`set`, `high_risk`, `breached`) | Slack/Teams card formatting (06) |
| Customer-facing SLA due display (`customers.show_sla_due`, off by default) via `P-SLA` | Customer portal shell (consumes the field) |
| "Recalculate open tickets" with preview, calendar recalculation with preview | |
| Admin UI (policies, calendars, applicability, escalations, reports), issue SLA block, override dialog, list column and filters | |

**Release boundary (Stage 1 review).** F15 owns SLA policies, calendars, holidays and the clock engine (module `sla`); customers and tiers are F14 and the agent desk is F16, which calls `sla.Engine.Recompute`. In `04-phases.md`, SLA with pause and escalation (G4) is Phase 1 and business-hours calendars (G7) are Phase 2; the "In scope (launch)" column above lists both because Phases are build waves of one launch. SLA is part of the owner-confirmed long-term capability "full customer service desk" (owner brief of Stage 1, Dec 4 2026). Not specified: SLA effect of a ticket merge (F16 RULE-25 refers to it; Missing specification) and ITSM practices (incident, problem, change, CMDB or asset management, service catalogue; Missing specification).

Links: `ui/admin-sla.md`, `ui/customers-support.md` (queue), `ui/issue-detail.md` section 6 (SLA block), `ui/issue-list.md` (columns), `ui/views-search-home.md` (triage SLA), ADR-004 (jobs), ADR-008 (authorization), ADR-010 (API), ADR-011 (serverless scheduler), ADR-012 (UI sync), `data-model/99-reconciliation.md` (R3, R5, R10, R11, S1), `98-decisions-register.md` (D-sd-3, 5, 7, 8, 12, 14).

## 2. Dependencies

### 2.1 Consumed (assumed interfaces; owner in parentheses)

| Interface | Used for | Assumption |
|---|---|---|
| `issues.Hooks.OnChange(fn func(ctx context.Context, tx pgx.Tx, ch issues.Change) error)` (02) | in-transaction recompute on create/status/priority/type/team/customer/label changes (D-sd-5, R11) | `ch` carries `Issue` before/after snapshots, `Events []issuedomain.Event` (fine-grained names of `catalogs/events.md` 3.1) and `At time.Time` |
| `comments.Hooks.OnCreated(fn func(ctx, tx, c comments.Created) error)` (02) | first-response met, customer reply, lazy first-response start | `Created{Comment, IsFirstStaffReply, IsCustomerReply, AuthorKind, Visibility, Source}` |
| `filterast.Eval(ast json.RawMessage, snap issues.Snapshot) (bool, error)` (04/02 filter package) | applicability and filter pause rules, in memory | same AST as saved views; field set limited per 05 4.9 |
| `outbox.Write(tx pgx.Tx, ev events.Envelope) error`, `events.Envelope` (06) | every `issue_sla.*`, `sla_*` event | `Envelope.Idempotency` honoured by consumers |
| `jobs.Enqueue(ctx, tx, kind string, params any, opts jobs.Opts) (jobID uuid.UUID, error)` (06) | recalc/reevaluate jobs, delayed checks | `opts.DelaySeconds`, `opts.Queue` (`events-sla`, `jobs-bulk`) |
| `rules.RunActions(ctx, b rules.ActionBatch) error` (06) | escalation actions, `actor_type=system`, `origin_tag=sla`, no `bypass_gates` | `ActionBatch{IssueID, Items []rules.Action, IdempotencyKey, ChainID}` executed after commit |
| `authz.Can(ctx, atom string, scope authz.Scope) (bool, error)`, `authz.Scopes(ctx, atom) []authz.Scope` (01) | all handlers; report team intersection | |
| `entitlement.Require(ctx, key string) error`, `entitlement.Limit(ctx, key string) (max int, unlimited bool)` (06) | `sla`, `sla.policies.max`, `sla.calendars.max` | error maps to `entitlement_required` 402 with `extensions.feature` |
| `settings.Get(ctx, key string, scope settings.Scope) (any, error)` (03) | `customers.show_sla_due`, `service_desk.reopen_*`, workspace timezone | |
| `analytics.Query(ctx, spec analytics.Spec) (analytics.Result, error)` (04) | reports (source `sla`) | spec supports `Source:"sla"`, `Measures`, `GroupBy`, `Filter`, `Range`; result includes `restricted_hidden` (S1) and `as_of` |
| `security.VisibleLevels(ctx) (ids []uuid.UUID, dynamic bool)` (02/S1) | report restricted-count split via 04 planner (not re-implemented here) | |
| `notify.Emit` via the event catalogue only (06) | `sla_warning`, `sla_breach`, `system_notice` | F15 never calls notify directly |
| `statuses` (03), `team_issue_types.sla_policy_id` (03), `workspace_regional.timezone` (03), `customers`/`customer_tiers` (05 sections 3.1-3.2) | resolution inputs | |

### 2.2 Provided

Go (package `internal/sla`, imports allowed from other modules):

```go
package sla

type Metric string // "triage" | "first_response" | "resolution"

// Called by the issues hook; same transaction as the issue change.
type Engine interface {
    Recompute(ctx context.Context, tx pgx.Tx, in RecomputeInput) error
    // Fires due steps of one timer (tick worker and tests). Idempotent.
    CheckTimer(ctx context.Context, timerID uuid.UUID, now time.Time) (fired int, err error)
    Override(ctx context.Context, tx pgx.Tx, in OverrideInput) (OverrideResult, error)
}

type RecomputeInput struct {
    IssueID uuid.UUID
    Cause   Cause        // CauseCreated, CauseStatus, CausePriority, CauseType, CauseTeam, CauseCustomer, CauseLabels, CauseComment, CauseDeleted, CauseRestored, CauseTriage
    At      time.Time    // event time, never time.Now() inside the engine
    Comment *CommentFacts // set for comment causes
}

// Pure, testable clock (package sla/clock).
type Clock interface {
    Work(t1, t2 time.Time) (seconds int64, err error)            // W
    Advance(t time.Time, seconds int64) (time.Time, error)       // Adv
}
func clock.ForMode(cal *clock.Calendar, mode TimeMode) Clock

// Registry/blueprint contracts requested by 05 Q-8 and 03.
func SeedCalendars(ctx context.Context, tx pgx.Tx, workspaceID uuid.UUID, tz string) error
func ApplyPreset(ctx context.Context, tx pgx.Tx, workspaceID uuid.UUID, preset PresetParams) error
func SetStatusPause(ctx context.Context, tx pgx.Tx, statusID uuid.UUID, appliesTo string, reasonKey string, enabled bool, source string) (affectedOpen int, err error)
func PauseRulesReferencing(ctx context.Context, tx pgx.Tx, statusID uuid.UUID) ([]PauseRuleRef, error)
func ResolvePolicy(ctx context.Context, q Querier, snap issues.Snapshot) (Resolution, error) // with Trace
func CustomerProjection(ctx context.Context, q Querier, issueID uuid.UUID) (*CustomerSLA, error) // P-SLA
```

REST: section 4 (`contract/sla.yaml`). Store entities consumed by other UIs: `Issue.sla_state`, `Issue.sla_due_at` (sync store, section 9). Webhook resource `IssueSLA`. Realtime channels: `issue:<id>`, `queue:<team_id>`, `sys` (config). Events: section 5.

## 3. Data

All tables are owned elsewhere; F15 never redefines them.

| Table | Owner | F15 use |
|---|---|---|
| `calendars`, `calendar_hours`, `holidays`, `sla_calendar_assignments` | 05 4.2-4.5 | CRUD, clock input |
| `sla_policies`, `sla_policy_versions`, `sla_targets`, `sla_pause_rules`, `sla_escalation_steps`, `sla_applicability_rules` | 05 4.6-4.11 | CRUD, resolution |
| `issue_sla`, `issue_sla_pauses`, `sla_overrides` | 05 4.12-4.14 | engine, overrides, display |
| `issue_support.sla_state`, `issue_support.sla_next_due_at` (generated `has_sla`) | 02 (R5); F15 writes the first two only | list column/filter |
| `customers.sla_policy_id/sla_calendar_id`, `customer_tiers.*`, `team_issue_types.sla_policy_id` | 05 / 03 | resolution (read) |
| `sla_stats_daily`, `analytics_watermarks` | 04 12.5 / 12.7 | reports (read), feed (events/sources, section 8.9) |
| `issue_events` | 02 | `issue_sla.*` stored with store `IE` |

### 3.1 Requests to other domains (column/index additions, not redefinitions)

| # | Target (owner) | Request | Reason |
|---|---|---|---|
| Q-F15-1 | `issue_sla` (05) | `version int not null default 1`, bumped by every engine write | guard for override `expected_version` and events.md "recompute guarded by `issue_sla.version`" |
| Q-F15-2 | `sla_policies` (05) | `version int not null default 1` (optimistic concurrency of the header; bumped on header edit and on publish) | `expected_version` on PATCH (API field `version`; the content number is `content_version`) |
| Q-F15-3 | `issue_sla` (05) | `stop_reason text null` check in (`first_reply`,`completed`,`triage_accepted`,`triage_left`,`canceled`,`deleted`,`override`,`policy_detached`,`triage_declined`) | UI label, reports, resume-from-stop logic |
| Q-F15-4 | `issue_sla` (05) | indexes `(workspace_id, started_at)` and `(workspace_id, stopped_at) where stopped_at is not null` | 04's per-date recompute windows (12.5 refresh step 2) |
| Q-F15-5 | `issue_sla_pauses` (05) | allow `reason_key in (..., 'resolved','detached')` for gap rows written on reopen-resume and re-attach, plus column `counted boolean not null default true` (false = pause that began after breach, RULE-23) | exact re-derivation of `paused_total_s` when calendars change (RULE-31) |
| Q-F15-6 | `issues` (02) | confirm filter fields `sla_state`, `sla_due` (= `sla_next_due_at`), `has_sla`, sort `sla_due`, index `(workspace_id, team_id, sla_next_due_at, id) where deleted_at is null and sla_state in ('ok','at_risk','breached')` and `(workspace_id, sla_state) where sla_state <> 'none' and deleted_at is null` | list column/filters |
| Q-F15-7 | `settings` registry (03) | one new key `sla.cancelled_in_compliance` (bool, scope workspace and team, inheritance X1, default `false`; D-F15-1 answered); `customers.show_sla_due` exists; F15 reads both | compliance definition |
| Q-F15-8 | `sla_stats_daily` (04 12.5) | column `canceled_count int not null default 0` (timers with `state='stopped'` and `stop_reason='canceled'` on `stopped_at` date; subset of `stopped_count`, resolution metric only) | cancelled tickets must be countable in or out of compliance without scanning `issue_sla` |
| Q-F15-8 | `catalogs/events.md` section 7 (06 integrator) | register profile `P-SLA` (addendum F15 section C) | customer display |

### 3.2 Migration ordering

F15 adds no tables. Its migration `db/migrations/sla/<ts>_f15_columns_indexes.sql` runs **after** 05 migrations 8 (SLA tables) and 11 (system functions) and **before** 04's `sla_stats_daily` refresh job is enabled: (1) Q-F15-1..5 columns (nullable or defaulted, expand only), (2) Q-F15-4 indexes `CONCURRENTLY` in a non-transactional step, (3) replace `claim_due_sla` (section 8.4) with the F15 signature, (4) data backfill `stop_reason` from `state`/events for any pre-existing rows (none at launch).

## 4. API contract

Base `/v1`, bearer auth, `application/problem+json` errors (12-api-conventions section 7). Pagination `first` (default 50, max 250) / `after`. All SLA endpoints require entitlement `sla` (`402 entitlement_required`, `extensions.feature="sla"`), internal member types only (customers/guests get `403 forbidden`), and enforce limits `sla.policies.max`, `sla.calendars.max` (`402 entitlement_required` with `extensions.limit`). Rate-limit cost: reads 1 per object returned, preview/dry-run 25, publish/PUT 10, report endpoints 50, override 5, recalculate (non-dry-run) 100. Idempotency: `Idempotency-Key` accepted (24 h) on every POST/PUT; `expected_version` (or `expected_list_version`, `expected_content_version`) mismatch returns `409 conflict` with the current object in `extensions.current`. `gate_failed` is never returned by SLA endpoints (no workflow gates apply); an override does not run gates.

Error codes added (all `application/problem+json`, `code`): `sla_policy_in_use` 409, `sla_default_required` 409, `calendar_in_use` 409, `calendar_default_required` 409, `sla_target_inconsistent` 422, `sla_calendar_no_capacity` 422, `sla_horizon_exceeded` 422 (preview only), `sla_override_reason_required` 422, `sla_timer_not_overridable` 409, `forbidden_section` 403 (publish touched a section the caller may not edit), `ics_invalid` 422, `ics_too_large` 413.

```yaml
# contract/sla.yaml
openapi: 3.1.0
info: {title: Draqen SLA API, version: 1.0.0}
security: [{bearerAuth: []}]
paths:
  /v1/sla/policies:
    get:
      operationId: listSlaPolicies
      summary: List SLA policies
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 1 per object
      parameters:
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
        - {name: team_id, in: query, schema: {type: string, format: uuid}, description: "team policies plus workspace policies when include_workspace=true"}
        - {name: include_workspace, in: query, schema: {type: boolean, default: true}}
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/PolicyPage'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
    post:
      operationId: createSlaPolicy
      summary: Create a policy with its first content version
      description: Needs sla.policy.manage; a non-empty escalation_steps list additionally needs sla.escalation.manage (403 forbidden_section otherwise).
      x-permission: sla.policy.manage
      x-entitlement: sla
      x-limit: sla.policies.max
      x-rate-cost: 10
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/PolicyCreate'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/Policy'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/policies/{policy_id}:
    parameters: [{$ref: '#/components/parameters/PolicyId'}]
    get:
      operationId: getSlaPolicy
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 2
      parameters:
        - {name: include, in: query, schema: {type: string, enum: [open_counts]}, description: "adds open_timer_count and by_metric"}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Policy'}}}}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      operationId: updateSlaPolicyHeader
      summary: Rename, enable/disable, set default (no new content version)
      x-permission: sla.policy.manage
      x-entitlement: sla
      x-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/PolicyPatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Policy'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/policies/{policy_id}/archive:
    parameters: [{$ref: '#/components/parameters/PolicyId'}]
    post:
      operationId: archiveSlaPolicy
      description: 409 sla_policy_in_use when a customer pin, tier pin, applicability rule or team_issue_types row references it, 409 sla_default_required for the default policy. Running timers keep their version.
      x-permission: sla.policy.manage
      x-entitlement: sla
      x-rate-cost: 5
      responses:
        '200': {description: Archived, content: {application/json: {schema: {$ref: '#/components/schemas/Policy'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/sla/policies/{policy_id}/versions:
    parameters: [{$ref: '#/components/parameters/PolicyId'}]
    get:
      operationId: listSlaPolicyVersions
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 1 per object
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/PolicyVersionPage'}}}}
    post:
      operationId: publishSlaPolicyVersion
      summary: Publish a new immutable content version (the only way to change targets, pause rules, flags, escalations)
      description: |
        Needs sla.policy.manage for targets/flags/pause_rules changes and sla.escalation.manage for escalation_steps changes
        (server diffs against the current version; a changed section the caller may not edit returns 403 forbidden_section).
        recalculate_open=true needs sla.recalculate and queues job sla.rebase_policy after commit.
      x-permission: sla.policy.manage
      x-entitlement: sla
      x-rate-cost: 10
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/PublishVersion'}}}}
      responses:
        '201': {description: Published, content: {application/json: {schema: {$ref: '#/components/schemas/PublishResult'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/policies/{policy_id}/versions/{content_version}:
    parameters: [{$ref: '#/components/parameters/PolicyId'}, {name: content_version, in: path, required: true, schema: {type: integer, minimum: 1}}]
    get:
      operationId: getSlaPolicyVersion
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 3
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/PolicyVersion'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/sla/policies/{policy_id}/escalations:
    parameters: [{$ref: '#/components/parameters/PolicyId'}]
    get:
      operationId: getSlaEscalations
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 2
      responses:
        '200': {description: Steps of the current version, content: {application/json: {schema: {type: object, required: [content_version, steps], properties: {content_version: {type: integer}, steps: {type: array, items: {$ref: '#/components/schemas/EscalationStep'}}}}}}}
    put:
      operationId: replaceSlaEscalations
      summary: Replace the escalation ladder (publishes a new version copying everything else)
      x-permission: sla.escalation.manage
      x-entitlement: sla
      x-rate-cost: 10
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_content_version, steps]
              properties:
                expected_content_version: {type: integer}
                recalculate_open: {type: boolean, default: false}
                change_note: {type: string, maxLength: 500}
                steps: {type: array, maxItems: 48, items: {$ref: '#/components/schemas/EscalationStep'}}
      responses:
        '201': {description: Published, content: {application/json: {schema: {$ref: '#/components/schemas/PublishResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/policies/{policy_id}/recalculate:
    parameters: [{$ref: '#/components/parameters/PolicyId'}]
    post:
      operationId: recalculateSlaPolicy
      summary: Repoint open timers of this policy to its current version (dry_run returns the preview)
      x-permission: sla.recalculate
      x-entitlement: sla
      x-rate-cost: 25 (dry_run) / 100
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RecalcRequest'}}}}
      responses:
        '200': {description: Preview (dry_run=true), content: {application/json: {schema: {$ref: '#/components/schemas/RecalcPreview'}}}}
        '202': {description: Job queued, content: {application/json: {schema: {$ref: '#/components/schemas/RecalcJob'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/sla/applicability:
    get:
      operationId: getSlaApplicability
      summary: Ordered applicability rules of one scope (workspace list when team_id omitted)
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 2
      parameters: [{name: team_id, in: query, schema: {type: string, format: uuid}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ApplicabilityList'}}}}
    put:
      operationId: replaceSlaApplicability
      summary: Replace the whole ordered list of one scope (add, reorder, enable, edit in one call)
      x-permission: sla.policy.manage
      x-entitlement: sla
      x-rate-cost: 10
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ApplicabilityReplace'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ApplicabilityList'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/resolve-preview:
    post:
      operationId: previewSlaResolution
      summary: Which policy, calendar and targets would apply to a ticket (existing or synthetic) and why
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 25
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ResolvePreviewRequest'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ResolvePreview'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/sla/pause-rules:
    get:
      operationId: listSlaWorkspacePauseRules
      summary: Workspace-scope pause rules (status toggles)
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/PauseRule'}}}}}}}
    put:
      operationId: replaceSlaWorkspacePauseRules
      summary: Replace workspace-scope rules; queues sla.reevaluate_pause per changed status
      description: Same writer as the workflow editor toggle (sla.SetStatusPause). Needs sla.policy.manage.
      x-permission: sla.policy.manage
      x-entitlement: sla
      x-rate-cost: 10
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [rules]
              properties:
                rules: {type: array, maxItems: 100, items: {$ref: '#/components/schemas/PauseRule'}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/PauseRule'}}, affected_open_count: {type: integer}}}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars:
    get:
      operationId: listSlaCalendars
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 1 per object
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}, {name: include_archived, in: query, schema: {type: boolean, default: false}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CalendarPage'}}}}
    post:
      operationId: createSlaCalendar
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-limit: sla.calendars.max (24x7 calendars do not count)
      x-rate-cost: 10
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/CalendarCreate'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/Calendar'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars/{calendar_id}:
    parameters: [{$ref: '#/components/parameters/CalendarId'}]
    get:
      operationId: getSlaCalendar
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 3
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Calendar'}}}}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      operationId: updateSlaCalendar
      summary: Name, description, time zone, is_24x7, is_default (swap default atomically)
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/CalendarPatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Calendar'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteSlaCalendar
      description: Archives when open timers exist is NOT allowed; 409 calendar_in_use while referenced by tier, customer, assignment or open issue_sla; 409 calendar_default_required for the default.
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 5
      responses:
        '204': {description: Deleted (archived and event sla_calendar.deleted)}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars/{calendar_id}/hours:
    parameters: [{$ref: '#/components/parameters/CalendarId'}]
    put:
      operationId: replaceSlaCalendarHours
      summary: Replace the weekly pattern (bumps calendar version)
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 10
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version, intervals]
              properties:
                expected_version: {type: integer}
                intervals: {type: array, maxItems: 56, items: {$ref: '#/components/schemas/HoursInterval'}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Calendar'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars/{calendar_id}/holidays:
    parameters: [{$ref: '#/components/parameters/CalendarId'}]
    get:
      operationId: listSlaHolidays
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 2
      parameters:
        - {name: from, in: query, schema: {type: string, format: date}}
        - {name: to, in: query, schema: {type: string, format: date}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Holiday'}}}}}}}
    post:
      operationId: upsertSlaHolidays
      summary: Add or replace holidays by date (max 500 per call)
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 10
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version, holidays]
              properties:
                expected_version: {type: integer}
                holidays: {type: array, maxItems: 500, items: {$ref: '#/components/schemas/Holiday'}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Calendar'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars/{calendar_id}/holidays/{holiday_date}:
    parameters: [{$ref: '#/components/parameters/CalendarId'}, {name: holiday_date, in: path, required: true, schema: {type: string, format: date}}]
    delete:
      operationId: deleteSlaHoliday
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 3
      responses:
        '204': {description: Removed}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars/{calendar_id}/holidays/import:
    parameters: [{$ref: '#/components/parameters/CalendarId'}]
    post:
      operationId: importSlaHolidays
      summary: Import from ICS text, an uploaded file (files/presign flow), or a bundled preset
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 25
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [source]
              properties:
                source: {type: string, enum: [ics_text, ics_file, preset]}
                ics_text: {type: string, maxLength: 1048576}
                file_id: {type: string, format: uuid}
                preset_key: {type: string}
                years_ahead: {type: integer, minimum: 1, maximum: 3, default: 3}
                on_conflict: {type: string, enum: [skip, replace], default: skip}
                dry_run: {type: boolean, default: false}
      responses:
        '200': {description: Result, content: {application/json: {schema: {type: object, required: [added, skipped, replaced], properties: {added: {type: integer}, skipped: {type: integer}, replaced: {type: integer}, sample: {type: array, maxItems: 20, items: {$ref: '#/components/schemas/Holiday'}}, calendar_version: {type: integer}}}}}}
        '413': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/holiday-presets:
    get:
      operationId: listSlaHolidayPresets
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {type: object, required: [key, name, years], properties: {key: {type: string}, name: {type: string}, years: {type: array, items: {type: integer}}}}}}}}}}
  /v1/sla/calendars/{calendar_id}/preview:
    parameters: [{$ref: '#/components/parameters/CalendarId'}]
    post:
      operationId: previewSlaCalendar
      summary: Compute the breach instant for a start and duration with a per-day breakdown (does not touch tickets)
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 25
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [start_at, duration_s]
              properties:
                start_at: {type: string, format: date-time}
                duration_s: {type: integer, minimum: 1, maximum: 31536000}
                mode: {$ref: '#/components/schemas/TimeMode'}
                draft: {$ref: '#/components/schemas/CalendarDraft'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CalendarPreview'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/calendars/{calendar_id}/recalculate:
    parameters: [{$ref: '#/components/parameters/CalendarId'}]
    post:
      operationId: recalculateSlaCalendar
      summary: Re-derive due times of open timers that use this calendar (dry_run returns counts and samples)
      x-permission: sla.recalculate
      x-entitlement: sla
      x-rate-cost: 25 (dry_run) / 100
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [dry_run], properties: {dry_run: {type: boolean}}}}}
      responses:
        '200': {description: Preview, content: {application/json: {schema: {$ref: '#/components/schemas/RecalcPreview'}}}}
        '202': {description: Job queued, content: {application/json: {schema: {$ref: '#/components/schemas/RecalcJob'}}}}
  /v1/sla/calendar-assignments:
    get:
      operationId: listSlaCalendarAssignments
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/CalendarAssignment'}}}}}}}
    put:
      operationId: replaceSlaCalendarAssignments
      description: Needs sla.calendar.manage or team.settings.servicedesk.edit on every team touched.
      x-permission: sla.calendar.manage
      x-entitlement: sla
      x-rate-cost: 10
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/CalendarAssignment'}}}}}}
      responses:
        '200': {description: OK}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/sla/reports/summary:
    get:
      operationId: getSlaReportSummary
      summary: Compliance, breaches, averages and percentiles grouped by a dimension
      x-permission: sla.report.read
      x-entitlement: sla
      x-rate-cost: 50
      parameters:
        - {$ref: '#/components/parameters/ReportFrom'}
        - {$ref: '#/components/parameters/ReportTo'}
        - {$ref: '#/components/parameters/ReportMetric'}
        - {name: group_by, in: query, schema: {type: string, enum: [none, team, policy, priority, customer, tier, assignee]}, description: tier is resolved from the customer's current tier at read time}
        - {name: team_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: policy_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: priority, in: query, style: form, explode: false, schema: {type: array, items: {type: integer, minimum: 0, maximum: 4}}}
        - {name: customer_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: tier_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: assignee_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ReportSummary'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /v1/sla/reports/trend:
    get:
      operationId: getSlaReportTrend
      x-permission: sla.report.read
      x-entitlement: sla
      x-rate-cost: 50
      parameters:
        - {$ref: '#/components/parameters/ReportFrom'}
        - {$ref: '#/components/parameters/ReportTo'}
        - {$ref: '#/components/parameters/ReportMetric'}
        - {name: granularity, in: query, schema: {type: string, enum: [day, week, month], default: day}}
        - {name: team_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: policy_id, in: query, style: form, explode: false, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: priority, in: query, style: form, explode: false, schema: {type: array, items: {type: integer}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ReportTrend'}}}}
  /v1/sla/reports/at-risk:
    get:
      operationId: getSlaReportAtRisk
      summary: Live open tickets at risk or breached (reads issue_support.sla_state, never the rollup)
      x-permission: sla.report.read
      x-entitlement: sla
      x-rate-cost: 1 per object
      parameters:
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: state, in: query, style: form, explode: false, schema: {type: array, items: {type: string, enum: [at_risk, breached]}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/AtRiskPage'}}}}
  /v1/sla/reports/export:
    post:
      operationId: exportSlaReport
      summary: CSV export job of the summary or trend (06 export_jobs)
      x-permission: sla.report.read
      x-entitlement: sla
      x-rate-cost: 100
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [report]
              properties:
                report: {type: string, enum: [summary, trend, overrides]}
                params: {type: object, additionalProperties: true, description: same query parameters as the matching GET}
      responses:
        '202': {description: Export job, content: {application/json: {schema: {type: object, required: [export_id], properties: {export_id: {type: string, format: uuid}}}}}}
  /v1/sla/overrides:
    get:
      operationId: listSlaOverrides
      summary: Override audit report (needs sla.report.read and sla.override scope)
      x-permission: sla.report.read
      x-entitlement: sla
      x-rate-cost: 1 per object
      parameters:
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
        - {$ref: '#/components/parameters/ReportFrom'}
        - {$ref: '#/components/parameters/ReportTo'}
        - {name: actor_id, in: query, schema: {type: string, format: uuid}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/SlaOverride'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}}}}}
  /v1/issues/{issue_id}/sla:
    parameters: [{$ref: '#/components/parameters/IssueId'}]
    get:
      operationId: getIssueSla
      summary: Timers, pauses and overrides of one ticket (also available as include=sla on GET /v1/issues/{id})
      description: Internal members need sla.read. Customers and guests get 403 here; they receive only the P-SLA projection on the issue object when customers.show_sla_due is true.
      x-permission: sla.read
      x-entitlement: sla
      x-rate-cost: 3
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/IssueSlaDetail'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/issues/{issue_id}/sla/override:
    parameters: [{$ref: '#/components/parameters/IssueId'}]
    post:
      operationId: overrideIssueSla
      summary: Extend, reduce, stop, reset or resume a timer with a required reason (audited, level security)
      x-permission: sla.override
      x-entitlement: sla
      x-rate-cost: 5
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/OverrideRequest'}}}}
      responses:
        '200': {description: Updated timer, content: {application/json: {schema: {$ref: '#/components/schemas/OverrideResult'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  parameters:
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
    IdempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 128}}
    PolicyId: {name: policy_id, in: path, required: true, schema: {type: string, format: uuid}}
    CalendarId: {name: calendar_id, in: path, required: true, schema: {type: string, format: uuid}}
    IssueId: {name: issue_id, in: path, required: true, description: UUID or identifier (DQ-123), schema: {type: string}}
    ReportFrom: {name: from, in: query, required: true, schema: {type: string, format: date}, description: inclusive workspace-timezone date}
    ReportTo: {name: to, in: query, required: true, schema: {type: string, format: date}, description: inclusive; max range 800 days}
    ReportMetric: {name: metric, in: query, schema: {$ref: '#/components/schemas/Metric'}, description: default first_response}
  responses:
    Problem:
      description: Error
      content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, required: [path, message, code], properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object, additionalProperties: true}
    PageInfo:
      type: object
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    Metric: {type: string, enum: [triage, first_response, resolution]}
    TimeMode: {type: string, enum: [business, calendar]}
    FilterWrapper:
      type: object
      required: [schema_version, filter]
      properties: {schema_version: {const: 1}, filter: {type: object, additionalProperties: true}}
    Target:
      type: object
      required: [priority]
      properties:
        priority: {type: integer, minimum: 0, maximum: 4}
        issue_type_id: {type: [string, 'null'], format: uuid}
        triage_s: {type: [integer, 'null'], minimum: 1}
        triage_mode: {$ref: '#/components/schemas/TimeMode'}
        first_response_s: {type: [integer, 'null'], minimum: 1}
        first_response_mode: {$ref: '#/components/schemas/TimeMode'}
        resolution_s: {type: [integer, 'null'], minimum: 1}
        resolution_mode: {$ref: '#/components/schemas/TimeMode'}
    PauseRule:
      type: object
      required: [kind, applies_to, reason_key]
      properties:
        id: {type: string, format: uuid}
        scope: {type: string, enum: [workspace, policy_version], readOnly: true}
        kind: {type: string, enum: [status, filter]}
        status_id: {type: [string, 'null'], format: uuid}
        filter: {oneOf: [{$ref: '#/components/schemas/FilterWrapper'}, {type: 'null'}]}
        applies_to: {type: string, enum: [all, first_response, resolution, triage], default: resolution}
        reason_key: {type: string, enum: [waiting_on_customer, waiting_on_third_party, custom]}
        reason_label: {type: [string, 'null'], maxLength: 120}
        position: {type: integer}
        is_enabled: {type: boolean, default: true}
        source: {type: string, enum: [workflow_editor, blueprint, policy], readOnly: true}
    EscalationAction:
      type: object
      required: [type]
      properties:
        type: {type: string, enum: [notify, set_field, reassign, run_rule]}
        targets: {type: array, items: {oneOf: [{type: string, enum: [assignee, team_lead]}, {type: object, properties: {group_id: {type: string, format: uuid}}}, {type: object, properties: {channel_route_id: {type: string, format: uuid}}}]}}
        template: {type: string, default: sla_warning}
        field: {type: string, enum: [priority]}
        value: {oneOf: [{type: integer, minimum: 0, maximum: 4}, {type: object, required: [relative], properties: {relative: {type: integer, minimum: -4, maximum: 4}}}]}
        to: {type: object, properties: {role_field: {type: string, enum: [team_lead]}, user_id: {type: string, format: uuid}}}
        rule_id: {type: string, format: uuid}
    EscalationStep:
      type: object
      required: [metric, trigger_kind, actions]
      properties:
        id: {type: string, format: uuid}
        metric: {$ref: '#/components/schemas/Metric'}
        trigger_kind: {type: string, enum: [percent, after_breach]}
        percent: {type: [integer, 'null'], minimum: 1, maximum: 100}
        offset_s: {type: [integer, 'null'], minimum: 1}
        webhook_event: {type: [string, 'null'], enum: [high_risk, null]}
        position: {type: integer}
        actions:
          type: object
          required: [schema_version, items]
          properties: {schema_version: {const: 1}, items: {type: array, maxItems: 8, items: {$ref: '#/components/schemas/EscalationAction'}}}
    PolicyContent:
      type: object
      required: [targets]
      properties:
        reopen_behavior: {type: string, enum: [resume, restart], default: resume}
        skip_first_response_if_staff_created: {type: boolean, default: true}
        count_automated_replies: {type: boolean, default: false}
        change_note: {type: [string, 'null'], maxLength: 500}
        targets: {type: array, minItems: 1, maxItems: 300, items: {$ref: '#/components/schemas/Target'}}
        pause_rules: {type: array, maxItems: 50, items: {$ref: '#/components/schemas/PauseRule'}}
        escalation_steps: {type: array, maxItems: 48, items: {$ref: '#/components/schemas/EscalationStep'}}
    PolicyVersion:
      allOf:
        - {$ref: '#/components/schemas/PolicyContent'}
        - type: object
          required: [id, policy_id, content_version, created_by_id, created_at]
          properties:
            id: {type: string, format: uuid}
            policy_id: {type: string, format: uuid}
            content_version: {type: integer}
            created_by_id: {type: string, format: uuid}
            created_at: {type: string, format: date-time}
    PolicyVersionPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/PolicyVersion'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    Policy:
      type: object
      required: [id, name, is_enabled, is_default, version, current_version, created_at, updated_at]
      properties:
        id: {type: string, format: uuid}
        team_id: {type: [string, 'null'], format: uuid}
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: [string, 'null'], maxLength: 1000}
        is_enabled: {type: boolean}
        is_default: {type: boolean}
        version: {type: integer, description: header concurrency version}
        current_version: {$ref: '#/components/schemas/PolicyVersion'}
        open_timer_count: {type: integer}
        open_timer_by_metric: {type: object, additionalProperties: {type: integer}}
        archived_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    PolicyPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Policy'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    PolicyCreate:
      type: object
      required: [name, content]
      properties:
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: string, maxLength: 1000}
        team_id: {type: [string, 'null'], format: uuid}
        is_enabled: {type: boolean, default: true}
        is_default: {type: boolean, default: false}
        content: {$ref: '#/components/schemas/PolicyContent'}
    PolicyPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: [string, 'null'], maxLength: 1000}
        is_enabled: {type: boolean}
        is_default: {type: boolean}
    PublishVersion:
      type: object
      required: [expected_content_version, content]
      properties:
        expected_content_version: {type: integer}
        recalculate_open: {type: boolean, default: false}
        content: {$ref: '#/components/schemas/PolicyContent'}
    PublishResult:
      type: object
      required: [policy]
      properties:
        policy: {$ref: '#/components/schemas/Policy'}
        recalculation: {oneOf: [{$ref: '#/components/schemas/RecalcJob'}, {type: 'null'}]}
    RecalcRequest:
      type: object
      required: [dry_run]
      properties:
        dry_run: {type: boolean}
        target_content_version: {type: integer, description: default current}
    RecalcSample:
      type: object
      required: [issue_id, identifier, metric, old_due_at, new_due_at]
      properties:
        issue_id: {type: string, format: uuid}
        identifier: {type: string}
        metric: {$ref: '#/components/schemas/Metric'}
        old_due_at: {type: [string, 'null'], format: date-time}
        new_due_at: {type: [string, 'null'], format: date-time}
        becomes_breached: {type: boolean}
    RecalcPreview:
      type: object
      required: [open_count, by_metric, samples]
      properties:
        open_count: {type: integer}
        by_metric: {type: object, additionalProperties: {type: integer}}
        would_breach_now: {type: integer, description: computed on the sample only, extrapolated flag below}
        extrapolated: {type: boolean}
        samples: {type: array, maxItems: 20, items: {$ref: '#/components/schemas/RecalcSample'}}
    RecalcJob:
      type: object
      required: [job_id, open_count]
      properties: {job_id: {type: string, format: uuid}, open_count: {type: integer}}
    ApplicabilityRule:
      type: object
      required: [name, filter, policy_id]
      properties:
        id: {type: string, format: uuid}
        name: {type: string, minLength: 1, maxLength: 120}
        filter: {$ref: '#/components/schemas/FilterWrapper'}
        policy_id: {type: string, format: uuid}
        is_enabled: {type: boolean, default: true}
    ApplicabilityList:
      type: object
      required: [list_version, rules]
      properties:
        team_id: {type: [string, 'null'], format: uuid}
        list_version: {type: string, description: opaque etag of ids + updated_at}
        rules: {type: array, items: {$ref: '#/components/schemas/ApplicabilityRule'}}
        default_policy_id: {type: [string, 'null'], format: uuid}
    ApplicabilityReplace:
      type: object
      required: [expected_list_version, rules]
      properties:
        team_id: {type: [string, 'null'], format: uuid}
        expected_list_version: {type: string}
        rules: {type: array, maxItems: 100, description: order = position, items: {$ref: '#/components/schemas/ApplicabilityRule'}}
    ResolvePreviewRequest:
      type: object
      properties:
        issue_id: {type: string}
        snapshot:
          type: object
          properties:
            team_id: {type: string, format: uuid}
            issue_type_id: {type: string, format: uuid}
            priority: {type: integer, minimum: 0, maximum: 4}
            customer_id: {type: [string, 'null'], format: uuid}
            label_ids: {type: array, items: {type: string, format: uuid}}
            channel: {type: string}
    ResolvePreview:
      type: object
      required: [trace]
      properties:
        policy: {oneOf: [{$ref: '#/components/schemas/Policy'}, {type: 'null'}]}
        calendar_id: {type: [string, 'null'], format: uuid}
        targets: {type: object, additionalProperties: true, description: per metric target_s and mode}
        trace:
          type: array
          items:
            type: object
            required: [step, matched]
            properties: {step: {type: string, enum: [customer_pin, tier_pin, applicability_team, applicability_workspace, team_issue_type, team_default, workspace_default, calendar_customer, calendar_tier, calendar_team, calendar_default]}, matched: {type: boolean}, ref_id: {type: [string, 'null'], format: uuid}, note: {type: string}}
    Calendar:
      type: object
      required: [id, name, time_zone, is_24x7, is_default, version, intervals]
      properties:
        id: {type: string, format: uuid}
        name: {type: string}
        description: {type: [string, 'null']}
        time_zone: {type: string, description: IANA}
        is_24x7: {type: boolean}
        is_default: {type: boolean}
        version: {type: integer}
        intervals: {type: array, items: {$ref: '#/components/schemas/HoursInterval'}}
        holiday_count: {type: integer}
        open_timer_count: {type: integer}
        archived_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    CalendarPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Calendar'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    CalendarCreate:
      type: object
      required: [name, time_zone]
      properties:
        name: {type: string, minLength: 1, maxLength: 80}
        description: {type: string, maxLength: 500}
        time_zone: {type: string}
        is_24x7: {type: boolean, default: false}
        is_default: {type: boolean, default: false}
        intervals: {type: array, maxItems: 56, items: {$ref: '#/components/schemas/HoursInterval'}}
    CalendarPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        name: {type: string, minLength: 1, maxLength: 80}
        description: {type: [string, 'null']}
        time_zone: {type: string}
        is_24x7: {type: boolean}
        is_default: {type: boolean}
    CalendarDraft:
      type: object
      description: unsaved edits used by the editor preview
      properties:
        time_zone: {type: string}
        is_24x7: {type: boolean}
        intervals: {type: array, items: {$ref: '#/components/schemas/HoursInterval'}}
        holidays: {type: array, items: {$ref: '#/components/schemas/Holiday'}}
    HoursInterval:
      type: object
      required: [weekday, start_minute, end_minute]
      properties:
        weekday: {type: integer, minimum: 1, maximum: 7, description: ISO 1=Mon}
        start_minute: {type: integer, minimum: 0, maximum: 1439}
        end_minute: {type: integer, minimum: 1, maximum: 1440}
    Holiday:
      type: object
      required: [holiday_date, name]
      properties:
        holiday_date: {type: string, format: date}
        name: {type: string, maxLength: 120}
        kind: {type: string, enum: [closed, reduced], default: closed}
        intervals: {type: array, items: {type: object, required: [start_minute, end_minute], properties: {start_minute: {type: integer}, end_minute: {type: integer}}}, description: required when reduced}
        source: {type: string, enum: [manual, ics, preset], readOnly: true}
    CalendarAssignment:
      type: object
      required: [team_id, calendar_id]
      properties: {team_id: {type: string, format: uuid}, calendar_id: {type: [string, 'null'], format: uuid, description: null removes the assignment}}
    CalendarPreview:
      type: object
      required: [due_at, working_seconds, segments]
      properties:
        due_at: {type: string, format: date-time}
        working_seconds: {type: integer}
        segments:
          type: array
          items:
            type: object
            required: [date, start, end, seconds]
            properties: {date: {type: string, format: date}, start: {type: string, format: date-time}, end: {type: string, format: date-time}, seconds: {type: integer}, note: {type: string, enum: [holiday_reduced, dst_gap, dst_overlap]}}
        skipped_days: {type: array, items: {type: object, properties: {date: {type: string, format: date}, reason: {type: string, enum: [weekend, holiday, closed]}}}}
        warnings: {type: array, items: {type: string, enum: [horizon_close, dst_transition_in_range]}}
    SlaPause:
      type: object
      properties: {id: {type: string, format: uuid}, paused_at: {type: string, format: date-time}, resumed_at: {type: [string, 'null'], format: date-time}, reason_key: {type: string}, reason_label: {type: [string, 'null']}, status_id: {type: [string, 'null'], format: uuid}, work_s: {type: [integer, 'null']}}
    SlaOverride:
      type: object
      required: [id, issue_id, metric, action, reason, actor_id, created_at]
      properties:
        id: {type: string, format: uuid}
        issue_id: {type: string, format: uuid}
        issue_identifier: {type: string}
        metric: {$ref: '#/components/schemas/Metric'}
        action: {type: string, enum: [extend, reduce, stop, reset, resume_stopped]}
        delta_s: {type: [integer, 'null']}
        reason: {type: string}
        actor_id: {type: string, format: uuid}
        before: {type: object, additionalProperties: true}
        after: {type: object, additionalProperties: true}
        created_at: {type: string, format: date-time}
    IssueSlaTimer:
      type: object
      required: [id, metric, state, policy_id, content_version, calendar_id, time_mode, target_s, extension_s, started_at, version]
      properties:
        id: {type: string, format: uuid}
        metric: {$ref: '#/components/schemas/Metric'}
        state: {type: string, enum: [running, paused, met, stopped]}
        stop_reason: {type: [string, 'null']}
        policy_id: {type: string, format: uuid}
        policy_name: {type: string}
        content_version: {type: integer}
        calendar_id: {type: string, format: uuid}
        calendar_name: {type: string}
        time_mode: {$ref: '#/components/schemas/TimeMode'}
        target_s: {type: integer}
        extension_s: {type: integer}
        started_at: {type: string, format: date-time}
        due_at: {type: [string, 'null'], format: date-time, description: stale while paused; clients must not count down}
        paused_since: {type: [string, 'null'], format: date-time}
        paused_total_s: {type: integer}
        breached_at: {type: [string, 'null'], format: date-time}
        stopped_at: {type: [string, 'null'], format: date-time}
        elapsed_s: {type: [integer, 'null']}
        percent_used: {type: [integer, 'null'], description: server estimate at generated_at, running timers only}
        next_step: {type: [object, 'null'], properties: {pct: {type: [integer, 'null']}, at: {type: string, format: date-time}, kind: {type: string, enum: [percent, breach, after_breach]}}}
        epoch: {type: integer}
        version: {type: integer}
    IssueSlaDetail:
      type: object
      required: [issue_id, sla_state, timers, generated_at]
      properties:
        issue_id: {type: string, format: uuid}
        sla_state: {type: string, enum: [none, ok, at_risk, breached, paused]}
        sla_due_at: {type: [string, 'null'], format: date-time}
        generated_at: {type: string, format: date-time}
        timers: {type: array, items: {$ref: '#/components/schemas/IssueSlaTimer'}}
        pauses: {type: array, items: {$ref: '#/components/schemas/SlaPause'}}
        overrides: {type: array, items: {$ref: '#/components/schemas/SlaOverride'}}
        can_override: {type: boolean}
    OverrideRequest:
      type: object
      required: [metric, action, reason, expected_version]
      properties:
        metric: {$ref: '#/components/schemas/Metric'}
        action: {type: string, enum: [extend, reduce, stop, reset, resume_stopped]}
        delta_s: {type: integer, minimum: 60, maximum: 2592000, description: required for extend and reduce}
        reason: {type: string, minLength: 5, maxLength: 1000}
        expected_version: {type: integer, description: issue_sla.version of the timer}
    OverrideResult:
      type: object
      required: [timer, override]
      properties: {timer: {$ref: '#/components/schemas/IssueSlaTimer'}, override: {$ref: '#/components/schemas/SlaOverride'}, sla_state: {type: string}, last_sync_id: {type: integer}}
    ReportRow:
      type: object
      required: [key, started_count, met_count, met_late_count, breached_count, stopped_count, canceled_count, at_risk_count, compliance]
      properties:
        key: {type: object, description: dimension values (team_id, policy_id, priority, customer_id, tier_id, assignee_id) present per group_by, additionalProperties: true}
        label: {type: string}
        started_count: {type: integer}
        met_count: {type: integer}
        met_late_count: {type: integer}
        breached_count: {type: integer}
        stopped_count: {type: integer}
        canceled_count: {type: integer, description: stopped timers with stop_reason canceled (subset of stopped_count)}
        at_risk_count: {type: integer}
        compliance: {type: [number, 'null'], description: "(met - met_late) / ((met - met_late) + breached); when setting sla.cancelled_in_compliance is true (met - met_late + canceled) / ((met - met_late + canceled) + breached); null when the denominator is 0"}
        avg_elapsed_s: {type: [number, 'null']}
        p50_s: {type: [number, 'null']}
        p85_s: {type: [number, 'null']}
        p95_s: {type: [number, 'null']}
    ReportSummary:
      type: object
      required: [metric, totals, rows, as_of]
      properties:
        metric: {$ref: '#/components/schemas/Metric'}
        totals: {$ref: '#/components/schemas/ReportRow'}
        previous_period: {oneOf: [{$ref: '#/components/schemas/ReportRow'}, {type: 'null'}]}
        rows: {type: array, items: {$ref: '#/components/schemas/ReportRow'}}
        page_info: {$ref: '#/components/schemas/PageInfo'}
        restricted_hidden: {type: [object, 'null'], description: counts of timers on security-level issues the viewer cannot see (S1), properties: {met_count: {type: integer}, breached_count: {type: integer}}}
        as_of: {type: string, format: date-time}
    ReportTrend:
      type: object
      required: [metric, granularity, points, as_of]
      properties:
        metric: {$ref: '#/components/schemas/Metric'}
        granularity: {type: string}
        points: {type: array, items: {allOf: [{$ref: '#/components/schemas/ReportRow'}, {type: object, required: [period_start], properties: {period_start: {type: string, format: date}}}]}}
        as_of: {type: string, format: date-time}
    AtRiskPage:
      type: object
      properties:
        nodes:
          type: array
          items:
            type: object
            required: [issue_id, identifier, title, sla_state, sla_due_at]
            properties: {issue_id: {type: string, format: uuid}, identifier: {type: string}, title: {type: string}, team_id: {type: string, format: uuid}, priority: {type: integer}, assignee_id: {type: [string, 'null'], format: uuid}, customer_id: {type: [string, 'null'], format: uuid}, sla_state: {type: string, enum: [at_risk, breached]}, sla_due_at: {type: [string, 'null'], format: date-time}}
        page_info: {$ref: '#/components/schemas/PageInfo'}
```

Issue object additions (owned by 02's contract, specified here for the implementer): internal members get `sla_state` (`none|ok|at_risk|breached|paused`) and `sla_due_at` (= `issue_support.sla_next_due_at`, null when paused or none); `include=sla` adds `IssueSlaDetail`; customers/guests receive `customer_sla {first_response_due_at, resolution_due_at}` only when `customers.show_sla_due` is true (P-SLA). Filter fields: `sla_state` (`eq neq in nin`), `sla_due` (`lt lte gt gte null`, ISO-8601 relative durations resolved from now: `{"sla_due":{"lte":"PT2H"}}`), `has_sla` (`eq`). Sort: `order_by=sla_due` (asc = soonest first, nulls last, `id` tie-break). Group by: `sla_state`.

## 5. Events, notifications, webhooks, realtime

### 5.1 Emitted (catalogue names; amendments in `addenda/F15-events.md`)

| Event | Emitted by | When (F15 rule) |
|---|---|---|
| `issue_sla.set` | engine start/rebase/reset/restart | every new timer row, rebase, `reset`, `reopen_restart`, `reattached`; webhook `IssueSLA/set` |
| `issue_sla.paused`, `issue_sla.resumed` | pause evaluator | pause starts/ends; reopen-resume emits `resumed` with `cause=reopen` |
| `issue_sla.due_changed` | retarget, override, rederive, pause-rule recalculation | whenever `due_at` changes without a `set` (payload `cause`) |
| `issue_sla.met` | lifecycle | first-response reply, completed category, triage accepted/left |
| `issue_sla.at_risk` | tick | high-risk step (explicit `webhook_event='high_risk'` or implicit 75 %); webhook `IssueSLA/high_risk` |
| `issue_sla.escalation_triggered` | tick | every other percent/after-breach step |
| `issue_sla.breached` | tick | implicit 100 % step; webhook `IssueSLA/breached` |
| `issue_sla.stopped` | lifecycle, override | canceled/deleted/completed (non-met timers)/override stop/policy detached |
| `issue_sla.overridden` | override service | every override (with `issue_sla.due_changed` or `issue_sla.stopped`) |
| `sla_policy.created/updated/archived` | policy service | create / publish or header edit / archive |
| `sla_policy.recalculation_requested` | recalc service | non-dry-run recalculation (payload `policy_id, open_count, job_id`) |
| `sla_calendar.created/updated/deleted`, `sla_calendar.assigned` | calendar service | `updated` payload has `affected_open_sla_count` |
| `sla_calendar.recalculation_requested` (new) | recalc service | non-dry-run calendar recalculation |
| `sla_holiday.added/removed` | holiday service | ICS import emits one `added` with all dates |
| `sla_applicability.updated`, `sla_pause_rule.updated` | applicability/pause services | per replace call |
| `rollup.recomputed` | 04 | feed consumer (not F15) |

Idempotency keys (`Envelope.Idempotency`): `sla:{issue_sla_id}:{epoch}:set:{started_at_ms}`, `...:paused:{paused_since_ms}`, `...:resumed:{paused_since_ms}`, `...:met:{stopped_at_ms}`, `...:step:{step_id_or_RISK75_or_BREACH}`, `...:stopped:{stopped_at_ms}`, `...:overridden:{override_id}`, `...:due:{recomputed_at_ms}`. Ordering scope: issue. Store: `IE` (`issue_events`), channels `issue:<id>` and `queue:<team_id>`.

Webhook `IssueSLA` `data` = `IssueSlaSnap` of `catalogs/events.md` section 3.14 (`id, issue_id, issue_identifier, kind, policy_id, started_at, due_at, paused bool, breached_at?`), plus `pct, remaining_s` on `high_risk` and `overdue_s` on `breached` (addendum B). Example:

```json
{ "action": "high_risk", "type": "IssueSLA", "created_at": "2026-11-17T12:00:00Z",
  "data": { "id": "0192b7c4-5a10-7d2e-9c3a-1f2e3d4c5b6a", "issue_id": "0192b7c0-1111-7000-8000-000000000001",
            "issue_identifier": "SUP-412", "kind": "resolution", "policy_id": "0192b7aa-2222-7000-8000-000000000002",
            "started_at": "2026-11-17T09:00:00Z", "due_at": "2026-11-17T13:00:00Z", "paused": false,
            "breached_at": null, "pct": 75, "remaining_s": 3600 },
  "url": "https://acme.draqen.app/issues/SUP-412", "organization_id": "0192b7aa-0000-7000-8000-00000000aaaa" }
```

### 5.2 Consumed

Queue `events-sla` (worker `sla.Apply`, concurrency per `scope.issue_id`): `issue.created/status_changed/priority_changed/type_changed/customer_changed/completed/canceled/reopened/deleted/restored/moved`, `issue.label_added/label_removed`, `issue.triage_accepted/triage_declined`, `comment.created`, `comment.visibility_changed`, `status.updated`, `sla_policy.*`, `sla_calendar.*`, `sla_holiday.*`, `sla_pause_rule.updated`, `customer.tier_changed`, `customer.sla_binding_changed`, `issue_sla.overridden`. In-transaction hook (RULE-1) covers the issue/comment events for the same change; the queue handles them again only as an idempotent safety net (state-based recompute: running twice yields the same result) and for the cross-entity events (tier, binding, calendar, status.updated, policy), which always run async in batches of 200 issues.

### 5.3 Notifications and rules
Notification types consumed from the catalogue: `sla_warning` (`issue_sla.at_risk`, `issue_sla.escalation_triggered`), `sla_breach` (`issue_sla.breached`, admin-lockable), `system_notice` (`issue_sla.overridden`). Rule triggers `sla_warning` and `sla_breached` (catalogue section 6) fire from the same events. A step's `notify` action adds recipients beyond the catalogue defaults; recipient resolution dedupes per `(user, issue, type, chain_id)`. Notifications for a step whose instant is more than 15 minutes in the past (catch-up) are suppressed except `sla_breach`.

### 5.4 Realtime
Writers touch `issue_support.sla_state`/`sla_next_due_at` (DEC-4: `sla.Recompute` writes `issue_support`, not `issues`; counter-only writes allocate no `sync_id`), so 02's rollup `issue.updated` (with `changed[]` including `sla_state`, `sla_due_at`) reaches list clients; `issue_sla.*` reaches open issue detail via `issue:<id>`; admin config changes via `sys` (`Config`: `sla_policy.*`, `sla_calendar.*` already in the catalogue invalidation table).

## 6. Permissions and visibility

| Operation | Atom | Scope | Audit |
|---|---|---|---|
| View timers/SLA block, list column, filters, policies, calendars (read) | `sla.read` | workspace, team, issue_type | none |
| Policy, targets, applicability, pause rules, policy flags | `sla.policy.manage` | workspace, team, issue_type | log |
| Escalation steps | `sla.escalation.manage` | workspace, team | log |
| Calendars, holidays, ICS import, calendar assignment | `sla.calendar.manage` (assignment also `team.settings.servicedesk.edit`) | workspace, team, customer | log |
| Override a ticket's timer | `sla.override` | workspace, team, customer (scope of the issue's team/customer) | **security** |
| Recalculate open tickets (policy, calendar) | `sla.recalculate` | workspace, team | **security** |
| Reports, at-risk panel, export, overrides audit | `sla.report.read` (+ `export.view` for export download) | workspace, team | none |
| Customer-facing due display setting | settings atoms of 03 / `team.settings.servicedesk.edit`; registered key `customers.show_sla_due` | workspace, team | log |
| Workflow-editor "pauses SLA" toggle | `workflow.edit` **and** `sla.policy.manage` (03 addendum) | workspace | log |

Dependencies from `requires`: `sla.override` and `sla.policy.manage` require `sla.read`. Default grants (catalogue): `sla.read` all internal roles; policy/calendar/escalation/recalculate: Owner, Admin, Support lead; `sla.override`: Owner, Admin, Developer lead, Support agent, Support lead; `sla.report.read`: Owner, Admin, Developer lead, Product manager, Support lead, Viewer.

Visibility rules:
- Customers and guests never receive `issue_sla.*`, `/v1/issues/{id}/sla`, policy names, targets or reports (events.md R9). Only `P-SLA` (addendum C), only when `customers.show_sla_due` is true for the ticket's team (team value beats workspace value), only `due_at` of running first-response/resolution timers.
- Issues in a security level: timers, events, webhooks and report rows follow the issue's level (S1): the SLA block is hidden for non-members (the issue is 404), webhooks suppressed without `include_restricted`, reports return those timers in `restricted_hidden` counts only (04 planner).
- Team-scoped managers see only their teams' timers in the at-risk panel and reports (team dimension intersected with scopes of `sla.report.read`).
- Override with `sla.override` scoped to a team works only on issues of that team; a customer-scoped grant works on issues whose `customer_id` is within the scope.
- Audit: policy/calendar changes `log` rows in `audit_log`; override and recalculation `security`, rows carry `before/after`, reason, job id.

## 7. Business rules and edge cases

Rule IDs are test IDs (`RULE-n` appears in test names).

**Engine and resolution**
- RULE-1 SLA recompute runs in the same transaction as the triggering issue/comment change (D-sd-5, R11). It never runs from a rule. Maximum added latency to a status change: 15 ms p95.
- RULE-2 Policy resolution order (D-sd-8), first hit wins: customer pin, tier pin, team applicability list (by `sort_key`), workspace applicability list, `team_issue_types.sla_policy_id`, team default, workspace default, none. A candidate is skipped when disabled, archived, or `policy.team_id` is not null and differs from the issue team. Calendar order: customer, tier, team assignment, `calendars.is_default`.
- RULE-3 A metric has a timer only if the matched target row has a non-null duration for it. Target lookup: exact `(priority, issue_type_id)` else `(priority, null)`; none = no timer (never infinite).
- RULE-4 `started_at` of `first_response`/`resolution` = `issues.created_at`; `triage` = the instant the issue entered a triage-category status. Timers carry frozen `policy_version_id`, `calendar_id`, `calendar_version`, `time_mode`.
- RULE-5 `first_response` is not created when the policy flag `skip_first_response_if_staff_created` is true, the creator is an internal member and no external customer message exists at creation (RULE-14 covers the later start).
- RULE-6 No timers are created for issues created in a completed/canceled category, for deleted issues, and for workspaces without entitlement `sla` (engine no-ops; existing rows keep their state).
- RULE-7 Priority/type change with the same policy and the same time mode: swap `target_s` only; `started_at`, `paused_total_s`, `extension_s`, `breached_at` and `fired_step_ids` stay; `due_at` and `next_check_at` are recomputed; already fired steps stay fired.
- RULE-8 Policy or calendar identity change (team move, customer/tier change, label, applicability edit) triggers **rebase** (section 8.6): consumed time carries over, `started_at=now`. If no policy matches any more, live timers stop with reason `policy_detached`; when a policy matches again the timer resumes with the detached gap logged as a `detached` pause row (`issue_sla.set` cause `reattached`).
- RULE-9 A mode change (business to calendar) inside the same policy is a rebase, never a plain retarget.
- RULE-10 `issue_support.sla_state` and `issue_support.sla_next_due_at` are written in the same transaction as every `issue_sla` write (values in 8.7). `issue_support.has_sla` is never written.

**Lifecycle**
- RULE-11 `resolution` becomes `met` when the issue enters category `completed`; `canceled` stops it with reason `canceled` (D-F15-1). `first_response` and `triage` still running at completion or cancel become `stopped` (`completed`/`canceled`), never breached after the fact.
- RULE-12 `first_response` becomes `met` on the first **external** comment authored by an internal member with `actor_type=user` (or any internal author when `count_automated_replies`), source in web/email/api/slack; internal notes never count; the issue's own customer reply never counts. `met_at` = comment `created_at`.
- RULE-13 `triage` becomes `met` on `issue.triage_accepted` or when the issue leaves the triage category by any other transition (`triage_left`), `stopped` (`triage_declined`) on decline or cancel. Re-entering triage after `met` starts a fresh epoch (cause `triage_reentered`).
- RULE-14 If `first_response` was skipped by RULE-5, it starts lazily at the first external customer comment (`started_at` = comment time, cause `first_customer_message`) while the issue is open.
- RULE-15 Reopen (completed to a non-completed category) with `reopen_behavior=resume` (default, D-sd-3): `resolution` goes back to `running`, the gap from `stopped_at` to now is added to `paused_total_s` in the timer's mode and a pause row with `reason_key='resolved'` records it; `breached_at` is kept if it was set. With `restart`: new epoch, `started_at=now`, `paused_total_s=0`, `extension_s=0`, `breached_at=null`, `fired_step_ids='{}'`. `first_response` and `triage` are never reopened. A `canceled`-stopped timer reopened follows the same rule.
- RULE-16 Deleting an issue stops live timers (`deleted`); restoring resumes them like RULE-15 `resume` (gap logged as `detached`).
- RULE-17 Moving an issue between teams re-resolves (RULE-8). Moving to a team without service desk or SLA entitlement detaches.

**Pause**
- RULE-18 A timer is paused when any enabled pause rule that applies to its metric matches: workspace-scope status rules for the issue's status, plus policy-version rules (status or filter AST on the issue snapshot). `applies_to` default is `resolution` (first response keeps running while waiting on the customer).
- RULE-19 Pause start: `paused_since=now`, `state='paused'`, `next_check_at=null`, row in `issue_sla_pauses` with `reason_key`, `status_id`, `rule_id`. Resume: `paused_total_s += W(cal, paused_since, now)` as in 8.5 (only for a counted pause), due recomputed, `work_s` set on the pause row. At most one open pause row per timer.
- RULE-20 While paused nothing fires. After resume, steps whose instant is already in the past fire at the next tick in order (no step is skipped).
- RULE-21 Changing a workspace-scope rule (status toggle, `PUT /pause-rules`) queues `sla.reevaluate_pause(status_id)`: open issues in that status pause/resume in batches of 500; it never fires escalations for elapsed time and emits `issue_sla.paused/resumed` with cause `pause_rule`.
- RULE-22 Deleting a status that a current policy version references is refused by 03 (`PauseRulesReferencing`); the SLA admin shows the blocking policies.
- RULE-23 After `breached_at` is set (D-F15-2): a pause that **starts** after breach is logged (`counted=false`) but does not add to `paused_total_s`, does not move `due_at`, and after-breach steps stay anchored at `breached_at`; steps are held while paused and fire after resume if their instant passed.

**Steps and tick**
- RULE-24 Step instants for effective target `T = target_s + extension_s`: percent `p` at `Adv(started_at, floor(T*p/100) + paused_total_s)`; breach at `due_at`; `after_breach` at `Adv(breached_at, offset_s)` (breach instant, timer's mode). `next_check_at` = earliest unfired instant.
- RULE-25 The implicit 100 % step always exists: sets `breached_at = due_at` (the true instant, not detection time), emits `issue_sla.breached`, then runs an explicit 100 % step's actions. A policy with no `high_risk` step gets an implicit 75 % high-risk step without actions (D-F15-3).
- RULE-26 Catch-up after an outage fires every missed step in ascending instant order, each once; `catch_up=true` in payloads; `breached_at` stays the real instant.
- RULE-27 Step execution is idempotent through `fired_step_ids` plus the outbox key `sla:{id}:{epoch}:step:{step}`; two concurrent workers produce one emission (row lock re-read, RULE-28).
- RULE-28 Each check locks the `issue_sla` row `FOR UPDATE` and re-reads `state`, `next_check_at`; if the row changed (paused, stopped, rescheduled) the check is a no-op.
- RULE-29 Escalation actions run after commit through the rules engine with `actor_type=system`, `origin_tag=sla`, never `bypass_gates`; a failing action does not roll back the breach and is recorded as a `rule_run` failure; `set_field` supports only `priority`; priority is clamped to 1..4 for `relative` values.
- RULE-30 Escalation `reassign` to `team_lead` with no lead configured logs a skipped action and continues.

**Calendars**
- RULE-31 A calendar edit never changes running timers (frozen `calendar_version`, D-sd-7). "Recalculate affected tickets" re-derives: `paused_total_s = Σ W(newCal, pause_i)` over pause rows with `counted=true` (open pause up to now), `due_at = Adv(newCal, started_at, T + paused_total_s)`, `calendar_version` updated, `issue_sla.due_changed` cause `calendar`.
- RULE-32 Exactly one default calendar; changing it swaps atomically. The default and any referenced calendar cannot be archived/deleted. A non-24x7 calendar must have weekly capacity > 0 (`sla_calendar_no_capacity`), at most 8 intervals per weekday, no overlap, 1-minute resolution.
- RULE-33 Holidays match the **local** date in the calendar zone. `reduced` holidays replace the day's intervals. Holiday rows older than 5 years are pruned; ICS import expands RRULEs 3 years ahead; ICS max 1 MB and 2000 events; `on_conflict=skip` keeps manual rows.
- RULE-34 Calendar-mode timers ignore time zones and holidays (UTC seconds). Business mode with a 24x7 calendar behaves as calendar mode.
- RULE-35 DST: interval start in a gap begins at the first instant after the gap; end inside a gap ends at the gap start; overlap start = first occurrence, end = last occurrence (05 4.12). Section 8.2 vectors are normative.
- RULE-36 `Adv` beyond 400 local days returns `sla_horizon_exceeded`; the engine falls back to calendar-mode arithmetic for that timer, sets `time_mode` unchanged but flags the audit log `sla.horizon_fallback`, and raises metric `sla_horizon_exceeded_total`. The preview endpoint returns 422.
- RULE-37 Limits: `sla.calendars.max` counts non-archived non-24x7 calendars; `sla.policies.max` counts non-archived policies; exceeding returns `402 entitlement_required` with `extensions.limit`. **Catalogue keys registered (owner decision A5, Dec 10 2026; docs #97, snapshot api #168):** `sla.policies.max` (Pro 3, Plus 20, Enterprise unlimited) and `sla.calendars.max` (Pro 1, Plus and Enterprise unlimited) are limit keys of the entitlement catalogue (`docs/catalogs/addenda/F15-permissions.md`); the feature key `sla` must also be present. Handlers and the contract (`x-limit`) use these exact names.

**Overrides**
- RULE-38 Reason is required, trimmed length 5..1000 (`sla_override_reason_required`). `extend`/`reduce` need `delta_s` 60..2,592,000; effective target (`target_s + extension_s`) never drops below 60 s.
- RULE-39 `stop`: timer `stopped` (`override`), no breach afterwards. `reset`: `started_at=now`, `paused_total_s=0`, `extension_s=0`, `breached_at=null`, `fired_step_ids='{}'`, `epoch+1`, state re-evaluated against pause rules. `resume_stopped`: only for `stopped` timers (not `met`), behaves like reset (cause `override_reset`). Overriding a `met` timer is refused (`sla_timer_not_overridable`).
- RULE-40 `extend` on a breached timer moves `due_at` later but does not clear `breached_at` and does not re-fire the breach step.
- RULE-41 Optimistic: `expected_version` must equal `issue_sla.version`; mismatch returns `409 conflict` with the current timer. Same `Idempotency-Key` returns the original response.
- RULE-42 Every override writes `sla_overrides` (append-only), emits `issue_sla.overridden` plus `due_changed` or `stopped`, audit level `security`, notifies assignee and lead (`system_notice`).

**Policies, publish, recalculation**
- RULE-43 Versions are immutable. Publish validates: targets unique per `(priority, issue_type_id)`, at least one duration per target row, durations positive, `first_response_s <= resolution_s` when both set in the same mode (`sla_target_inconsistent`), escalation steps unique per `(metric, trigger_kind, percent, offset_s)`, max 12 steps per metric, `percent` 1..100, referenced groups/routes/rules exist and `run_rule` rules are enabled, filter ASTs valid (same limits as customer filters: 20 leaves, depth 4), pause status ids exist.
- RULE-44 Publishing never touches running timers unless `recalculate_open=true` (needs `sla.recalculate`). Recalculation of the **same policy** to a new version retargets (RULE-7/9: same-mode swap) and never restarts; rows of other policies are untouched.
- RULE-45 Dry run returns `open_count` from `issue_sla (workspace_id, policy_version_id) where state in ('running','paused')` and up to 20 sampled timers with computed `new_due_at`; large sets are flagged `extrapolated`. The confirm dialog shows these before enqueue.
- RULE-46 Exactly one default policy per scope (`team_id` null or set); archiving or disabling the default is refused (`sla_default_required`); archiving a pinned/applicability-referenced policy is refused (`sla_policy_in_use`, details list the referrers).
- RULE-47 Applicability `policy_id` must be enabled with matching team (null or the rule's team). Replace-list is atomic; stale `expected_list_version` returns 409.
- RULE-48 Tier/customer pin changes (`customer.tier_changed`, `customer.sla_binding_changed`) re-resolve open tickets of that customer via job `sla.rebase_customer` (rebase, RULE-8), batches of 200.

**Customer-facing display**
- RULE-49 With `customers.show_sla_due=false` (default) customer responses contain no SLA key at all (not even null). With true: `customer_sla.first_response_due_at` and `resolution_due_at` are the `due_at` of **running** timers, else null; paused, met, stopped or absent timers yield null (D-F15-8). Toggling the setting needs no data migration.
- RULE-50 The setting is read per issue team (team override beats workspace). Customer reads never join `issue_sla` for other metrics.

**Tenant, plan, import**
- RULE-51 Tenant isolation: every query runs under `app.workspace_id` except `claim_due_sla` (security definer returning ids only); workers re-enter tenant context before touching rows.
- RULE-56 **Cancelled tickets and compliance (D-F15-1 answered).** A timer stopped with `stop_reason='canceled'` stays `stopped` (not `met`, never `breached`; RULE-11 unchanged) and is **excluded from compliance** by default. Setting `sla.cancelled_in_compliance` (default `false`, team overrides workspace, edit needs `sla.policy.manage`) switches the report definition: compliance = `(met - met_late + canceled) / ((met - met_late + canceled) + breached)` i.e. cancelled timers count as on-time hits and enter the denominator; `stopped_count` still includes them and the report shows `canceled_count` as its own tile/column. The setting changes **reporting only**: timer state, escalations and webhooks are unaffected; it applies to all dates in the range at read time (no recomputation job; the daily rollup always stores `canceled_count`). Every report response carries `compliance_includes_canceled: boolean` so exports and charts are labelled. Change is audited `log`.
- RULE-52 Downgrade below `sla`: engine stops creating/advancing timers (no-op hook, tick skips the workspace), data kept; upgrade triggers `sla.reconcile` to rebase stale timers (due recomputed, no escalation for elapsed time except breach detection).
- RULE-53 Importer/sync events carry `suppress: ["sla"]`; imported open issues get no timers (D-F15-9).
- RULE-54 Undo of a status change that triggered pause/met reverts the timer via the same recompute from current state (state-based, not event-sourced).
- RULE-55 Error messages are i18n keys (section 9.9); API `message` is English, `code` is stable.

## 8. Backend design

### 8.1 Package layout (`internal/sla/`, every file <= ~80 lines for handlers; engine files <= 200 lines)

```
internal/sla/
  clock/        calendar.go (compiled Calendar, cache) spans.go (local date -> UTC spans, DST) wall.go (wall->instant)
                adv.go (Advance) work.go (Work) mode.go (ForMode) errors.go cache.go testdata/vectors.json *_test.go prop_test.go
  model/        timer.go policy.go calendar.go state.go (rollup state fn) steps.go (step instants)
  store/        timers.go pauses.go overrides.go policies.go versions.go targets.go steps.go pause_rules.go applicability.go calendars.go holidays.go issues_rollup.go counts.go
  resolve/      policy.go calendar.go target.go trace.go cache.go
  engine/       engine.go hook.go snapshot.go recompute.go start.go retarget.go rebase.go rederive.go lifecycle.go pause.go resume.go steps.go schedule.go rollup.go events.go
  tick/         claim.go fanout.go check.go fire.go actions.go lambda.go worker.go
  override/      service.go extend.go stop.go reset.go resume.go validate.go
  recalc/       policy_job.go calendar_job.go customer_job.go pause_job.go reconcile.go preview.go
  reports/      summary.go trend.go atrisk.go export.go percentile.go tier_join.go
  presets/      seed.go apply_preset.go holidays.go ics.go data/holidays_<key>.json
  projection/   customer.go
  api/          policies_list.go policies_create.go policies_get.go policies_patch.go policies_archive.go versions_list.go versions_get.go versions_publish.go
                escalations_get.go escalations_put.go recalc_policy.go applicability_get.go applicability_put.go resolve_preview.go
                pause_rules_get.go pause_rules_put.go calendars_list.go calendars_create.go calendars_get.go calendars_patch.go calendars_delete.go calendars_hours.go
                holidays_list.go holidays_upsert.go holidays_delete.go holidays_import.go holiday_presets.go calendar_preview.go calendar_recalc.go assignments.go
                reports_summary.go reports_trend.go reports_at_risk.go reports_export.go overrides_list.go issue_sla_get.go issue_sla_override.go routes.go
  events/       emit.go payloads.go keys.go
cmd/scheduler/sla_tick.go   (registers tick-sla)
```

### 8.2 Business-hours arithmetic (`sla/clock`)

Representation: instants are `time.Time` truncated to whole seconds; durations `int64` seconds. A calendar is compiled once per `(calendar_id, version)` and cached (LRU 256, invalidated on `sla_calendar.*` via `sys`; a stale version is detected because every timer carries `calendar_version`, and the loader re-reads when `calendars.version` differs).

```go
type Interval struct{ StartMin, EndMin int }          // local minutes, 0..1440
type Calendar struct {
    Loc       *time.Location
    Is24x7    bool
    Week      [8][]Interval                           // index 1..7 (ISO), sorted, non-overlapping
    Holidays  map[civil.Date]Holiday                  // kind closed|reduced (+Intervals)
    NominalWeekSeconds int64                          // sum of Week lengths in wall-clock seconds (DST-free)
    Version   int
}
type Span struct{ Start, End time.Time }              // real instants, End > Start

const HorizonDays = 400

// dayIntervals returns the open spans of one local date as real instants.
func (c *Calendar) daySpans(d civil.Date) []Span {
    if h, ok := c.Holidays[d]; ok {
        if h.Kind == Closed { return nil }
        return c.resolve(d, h.Intervals)
    }
    return c.resolve(d, c.Week[isoWeekday(d)])
}

func (c *Calendar) resolve(d civil.Date, ivs []Interval) []Span {
    out := make([]Span, 0, len(ivs))
    for _, iv := range ivs {
        s := c.startInstant(d, iv.StartMin) // first occurrence; inside a gap -> gap end
        e := c.endInstant(d, iv.EndMin)     // last occurrence; inside a gap -> gap start
        if e.After(s) { out = append(out, Span{s, e}) }
    }
    return out
}

// wall -> instants: all instants whose local wall clock equals (d, minute).
func (c *Calendar) instants(d civil.Date, minute int) (first, last time.Time, inGap bool, gapStart, gapEnd time.Time) {
    // minute 1440 means 00:00 of d+1.
    wall := wallNaive(d, minute)                  // time in UTC "as if" wall time
    offA := c.offsetAt(wall.Add(-26 * time.Hour)) // offsets bracketing the day
    offB := c.offsetAt(wall.Add(+26 * time.Hour))
    var cands []time.Time
    for _, off := range uniq(offA, offB) {
        t := wall.Add(-time.Duration(off) * time.Second)
        if c.offsetAt(t) == off { cands = append(cands, t) } // consistent candidate
    }
    switch len(cands) {
    case 0:                                       // gap: no instant has this wall time
        gapStart, gapEnd = c.transitionAround(wall) // the instant offset changes, and the instant after
        return gapEnd, gapEnd, true, gapStart, gapEnd
    case 1:  return cands[0], cands[0], false, ...
    default: sort(cands); return cands[0], cands[1], false, ... // overlap
    }
}
// startInstant = first (or gapEnd if inGap); endInstant = last (or gapStart if inGap).

// Advance returns x such that Work(t, x) == s (the inverse); s == 0 returns t unchanged.
func (c *Calendar) Advance(t time.Time, s int64) (time.Time, error) {
    if s < 0 { return t, ErrNegative }
    if s == 0 { return t, nil }
    if c.Is24x7 { return t.Add(time.Duration(s) * time.Second), nil }
    d := civil.DateOf(t.In(c.Loc))
    startDate := d
    limit := d.AddDays(HorizonDays)
    rem := s
    for ; d.Before(limit); d = d.AddDays(1) {
        // whole-week fast forward: only from a Monday after the start date, no holiday in the week, no offset change in the week
        if d.After(startDate) && isMonday(d) && rem >= 2*c.NominalWeekSeconds && c.weekIsPlain(d) && !d.AddDays(7).After(limit) {
            weeks := (rem - 1) / c.NominalWeekSeconds        // keep >= 1 s for the exact walk
            weeks = min(weeks, int64(c.plainWeeksFrom(d, limit))) // consecutive plain weeks only
            if weeks > 0 { rem -= weeks * c.NominalWeekSeconds; d = d.AddDays(int(7*weeks) - 1); continue }
        }
        for _, sp := range c.daySpans(d) {
            from := maxT(sp.Start, t)
            if !sp.End.After(from) { continue }            // span ends before the cursor
            avail := int64(sp.End.Sub(from) / time.Second)
            if rem <= avail { return from.Add(time.Duration(rem) * time.Second), nil } // exact end returns End
            rem -= avail
        }
    }
    return time.Time{}, ErrHorizon
}

// Work: working seconds in [t1, t2).
func (c *Calendar) Work(t1, t2 time.Time) (int64, error) {
    if !t2.After(t1) { return 0, nil }
    if c.Is24x7 { return int64(t2.Sub(t1) / time.Second), nil }
    var total int64
    d, last := civil.DateOf(t1.In(c.Loc)), civil.DateOf(t2.In(c.Loc))
    if last.DaysSince(d) > 2*HorizonDays { return 0, ErrHorizon }
    for ; !d.After(last); d = d.AddDays(1) {
        for _, sp := range c.daySpans(d) {
            a, b := maxT(sp.Start, t1), minT(sp.End, t2)
            if b.After(a) { total += int64(b.Sub(a) / time.Second) }
        }
    }
    return total, nil
}
```

(`weekIsPlain(d)`: no holiday on `d..d+6` and `offsetAt(Monday 00:00 d) == offsetAt(Monday 00:00 d+7)`; `NominalWeekSeconds` is computed with fixed offsets. `Work` bound: at most `2*HorizonDays` local days per call, else `ErrHorizon`; reopen gaps across years are the only realistic long ranges and use the fast path in `WorkLong` which sums plain weeks the same way.)

`ForMode(cal, calendar)` returns a clock whose `Advance`/`Work` are plain seconds. Implementation contract: `Advance`/`Work` never allocate per second, are pure, and hold no locks.

**Normative test vectors** (`internal/sla/clock/testdata/vectors.json`; all instants UTC; 2026-11-16 is a Monday).

Calendars: `UTC-OFFICE` = UTC, Mon-Fri 09:00-17:00 (540-1020). `BERLIN-NIGHT` = Europe/Berlin, every weekday 00:00-06:00. `BERLIN-SHORT` = Europe/Berlin, every weekday 02:30-04:00. `BERLIN-OVERLAP` = Europe/Berlin, every weekday 02:30-03:30. `KOLKATA` = Asia/Kolkata, Mon-Fri 09:00-17:00. `LUNCH` = UTC, Mon-Fri 09:00-12:30 and 13:30-17:30 (the Support seed).

| # | Calendar | Call | Expected |
|---|---|---|---|
| V1 | UTC-OFFICE | Advance(Mon 2026-11-16T10:00Z, 4h) | 2026-11-16T14:00Z |
| V2 | UTC-OFFICE | Advance(Mon 15:00Z, 4h) | Tue 2026-11-17T11:00Z |
| V3 | UTC-OFFICE | Advance(Fri 2026-11-20T16:00Z, 3h) | Mon 2026-11-23T11:00Z |
| V4 | UTC-OFFICE | Advance(Sat 2026-11-21T12:00Z, 1h) | Mon 2026-11-23T10:00Z |
| V5 | UTC-OFFICE | Advance(Mon 09:00Z, 8h) | Mon 17:00Z (exact end, not next day) |
| V6 | UTC-OFFICE | Advance(Mon 09:00Z, 8h+1s) | Tue 2026-11-17T09:00:01Z |
| V7 | UTC-OFFICE | Advance(t, 0) | t (no snapping, even outside hours) |
| V8 | UTC-OFFICE + holiday closed Tue 2026-11-24 | Advance(Mon 2026-11-23T16:00Z, 2h) | Wed 2026-11-25T10:00Z |
| V9 | UTC-OFFICE + holiday reduced Thu 2026-12-24 09:00-12:00 | Advance(Wed 2026-12-23T16:00Z, 3h) | Thu 2026-12-24T11:00Z |
| V10 | UTC-OFFICE | Advance(Mon 2026-11-16T09:00Z, 40h) | Fri 2026-11-20T17:00Z |
| V11 | UTC-OFFICE | Advance(Mon 2026-11-16T09:00Z, 41h) | Mon 2026-11-23T10:00Z |
| V12 | UTC-OFFICE | Advance(Mon 2026-11-16T09:00Z, 400h) (10 plain weeks) | Fri 2027-01-22T17:00Z |
| V13 | UTC-OFFICE | Work(Fri 2026-11-20T16:00Z, Mon 2026-11-23T10:00Z) | 7200 |
| V14 | UTC-OFFICE | Work(Sat 00:00Z, Sun 23:59Z) | 0 |
| V15 | KOLKATA | Advance(Mon 2026-11-16T10:00Z, 1h) (15:30 IST) | 2026-11-16T11:00Z |
| V16 | KOLKATA | Advance(Mon 2026-11-16T10:00Z, 2h) | Tue 2026-11-17T04:00Z (Tue 09:30 IST) |
| V17 | BERLIN-NIGHT | Work(2027-03-27T23:00Z, 2027-03-28T04:00Z) (spring forward, 00:00 CET to 06:00 CEST) | 18000 (5 h) |
| V18 | BERLIN-NIGHT | Work(2026-10-24T22:00Z, 2026-10-25T05:00Z) (fall back day) | 25200 (7 h) |
| V19 | BERLIN-NIGHT | Advance(2026-10-24T22:00Z, 7h) | 2026-10-25T05:00Z |
| V20 | BERLIN-SHORT | Work over 2027-03-28 (interval starts inside the gap 02:00-03:00) | 3600 (03:00 CEST to 04:00 CEST) |
| V21 | BERLIN-OVERLAP | Work over 2026-10-25 (02:30 first occurrence to last 03:30) | 7200 (00:30Z to 02:30Z) |
| V22 | any | calendar-mode Advance(2027-03-27T12:00Z, 86400) | 2027-03-28T12:00Z (UTC seconds, no DST) |
| V23 | UTC-OFFICE | Advance(Mon 09:00Z, 400 days of capacity exceeded: s = 20_000_000) | ErrHorizon |
| V24 | LUNCH | Advance(Mon 12:00Z, 1h) | Mon 13:30Z + 30 min = 14:00Z (12:00-12:30 is 30 min, remaining 30 min from 13:30) |

Property tests (`prop_test.go`, 10k cases each, zones `Europe/Berlin`, `America/New_York`, `Australia/Lord_Howe`, `Asia/Kolkata`, random holidays and 1-3 intervals per day): (P1) `Work(t, Advance(t, s)) == s` for `s > 0` and any `t`; (P2) monotonic: `s1 < s2` implies `Advance(t,s1) <= Advance(t,s2)`; (P3) additivity: `Work(a,c) == Work(a,b) + Work(b,c)` for `a<=b<=c`; (P4) fast-forward equals plain walk (run with fast-forward disabled); (P5) `Advance` result is never inside a closed holiday except at its start boundary; (P6) 24x7 equals UTC seconds.

### 8.3 Engine: recompute, lifecycle, pause

State machine per timer:

```
(absent) --start--> running <--> paused
running|paused --met--> met --reopen(resume)--> running (gap logged)
running|paused --stop(reason)--> stopped --reattach/resume_stopped--> running
met/stopped --restart(epoch+1)--> running
```

```go
func (e *Engine) Recompute(ctx context.Context, tx pgx.Tx, in RecomputeInput) error {
    if !e.enabled(ctx) { return nil }                         // entitlement + kill switch (13)
    snap, err := e.snapshot(ctx, tx, in.IssueID)              // issue + customer + tier + team + labels + status (locked by caller)
    if err != nil { return err }
    timers := e.store.LockTimers(ctx, tx, in.IssueID)         // SELECT ... FOR UPDATE, after the issue row (lock order: issues -> issue_sla)

    res, _ := resolve.Policy(ctx, tx, snap)                    // Resolution{Policy, Version, CalendarID, Trace}
    if snap.Deleted() || snap.Terminal() && in.Cause != CauseStatus { return e.stopAll(ctx, tx, timers, snap, in) }

    for _, m := range []Metric{Triage, FirstResponse, Resolution} {
        t := timers[m]
        tgt := res.TargetFor(m, snap.Priority, snap.IssueTypeID)   // nil when no policy or no duration
        switch {
        case t == nil && tgt != nil && e.shouldStart(m, snap, in):  t = e.start(ctx, tx, snap, res, m, tgt, in)
        case t != nil && (res.Policy == nil || tgt == nil):         e.stop(ctx, tx, t, ReasonPolicyDetached, in.At)
        case t != nil && t.Stopped() && t.StopReason == ReasonPolicyDetached && tgt != nil:
                                                                   e.reattach(ctx, tx, t, res, tgt, in)   // gap logged as pause row 'detached'
        case t != nil && t.Live() && (t.PolicyID != res.Policy.ID || t.CalendarID != res.CalendarID):
                                                                   e.rebase(ctx, tx, t, res, tgt, in)     // 8.6
        case t != nil && t.Live() && t.PolicyVersionID != res.Version.ID && in.Cause != CauseCreated:
                                                                   // version bump only through recalc jobs (RULE-44), not here
        case t != nil && t.Live() && (t.TargetS != tgt.Seconds || t.TimeMode != tgt.Mode):
                                                                   e.retarget(ctx, tx, t, tgt, in)       // swap or rebase on mode change
        }
        if t == nil { continue }
        e.lifecycle(ctx, tx, t, snap, in)       // met / stop / reopen per tables below
        e.evalPause(ctx, tx, t, snap, in.At)    // pause or resume
        e.schedule(ctx, tx, t)                  // due_at, next_check_at
        e.store.Save(ctx, tx, t)                // version++ , recomputed_at
    }
    return e.rollup(ctx, tx, in.IssueID)        // issue_support.sla_state, issue_support.sla_next_due_at (8.7)
}
```

Lifecycle table (`lifecycle`):

| Metric | Condition (from snapshot/event) | Effect |
|---|---|---|
| resolution | status category now `completed`, timer live | `met`, `stopped_at=At`, `elapsed_s = max(0, Work(started,At) - paused_total_s_effective)`, `stop_reason=completed`, event `met` (`met_late = breached_at != nil`) |
| resolution | category `canceled`, timer live | `stopped` (`canceled`) |
| resolution | timer `met`/`stopped(canceled)` and category non-terminal (reopen) | by `reopen_behavior`: `resume` -> `resumeFromStop(reopen)`; `restart` -> `restart` |
| first_response | `comment.created` qualifies (RULE-12) and timer live | `met` (`first_reply`) |
| first_response | issue terminal while live | `stopped` (`completed` or `canceled`) |
| first_response | absent, skipped earlier, customer external comment, issue open | `start` cause `first_customer_message` (RULE-14) |
| triage | issue left triage category (accepted/other) | `met` (`triage_accepted` or `triage_left`) |
| triage | declined or canceled | `stopped` (`triage_declined`/`canceled`) |
| triage | issue enters a triage-category status and no live timer | `start` (or restart if previous epoch ended, `triage_reentered`) |

`elapsed_s` uses the effective paused total at stop: `paused_total_s` plus, if the timer is paused at that instant, `Work(paused_since, At)` is **not** subtracted twice: the paused interval is added to `paused_total_s` first, then `elapsed_s = max(0, Work(started_at, stopped_at) - paused_total_s)`.

Pause evaluation:

```go
func (e *Engine) evalPause(ctx, tx, t *Timer, snap Snapshot, at time.Time) {
    if !t.Live() { return }
    rule := e.pauseRules.Match(ctx, tx, t.PolicyVersionID, t.Metric, snap) // workspace-scope status rules + version-scope status/filter rules; nil if none
    switch {
    case rule != nil && t.State == Running:
        t.PausedSince, t.State, t.NextCheckAt = &at, Paused, nil
        e.store.OpenPause(ctx, tx, t, rule, snap.StatusID, at, counted: t.BreachedAt == nil)    // RULE-23
        emit(Paused)
    case rule == nil && t.State == Paused:
        w := int64(0)
        if p := e.store.ClosePause(ctx, tx, t, at); p.Counted {
            w, _ = e.clock(t).Work(*t.PausedSince, at)                     // timer's own calendar/mode
            t.PausedTotalS += int32(w)
        }
        t.PausedSince, t.State = nil, Running
        emit(Resumed, due_changed)
    }
}
```

Schedule:

```go
func (e *Engine) schedule(ctx, tx, t *Timer) {
    if t.State != Running { t.NextCheckAt = nil; return }               // paused/met/stopped
    clk := e.clock(t)
    T := int64(t.TargetS + t.ExtensionS)
    var err error
    t.DueAt, err = clk.Advance(t.StartedAt, T+int64(t.PausedTotalS))
    if errors.Is(err, clock.ErrHorizon) { t.DueAt = t.StartedAt.Add(time.Duration(T+int64(t.PausedTotalS)) * time.Second); audit("sla.horizon_fallback") }
    steps := e.steps.For(ctx, tx, t.PolicyVersionID, t.Metric)           // explicit + implicit RISK75 + implicit BREACH (cached per version)
    next := time.Time{}
    for _, s := range steps {
        if t.Fired(s.ID) { continue }
        at := e.stepInstant(clk, t, s, T)                                 // 8.4 formulas
        if next.IsZero() || at.Before(next) { next = at }
    }
    t.NextCheckAt = nilIfZero(next)
}

func (e *Engine) stepInstant(clk Clock, t *Timer, s Step, T int64) time.Time {
    switch s.Kind {
    case Percent:    at, _ := clk.Advance(t.StartedAt, T*int64(s.Percent)/100 + int64(t.PausedTotalS)); return at
    case Breach:     return t.DueAt
    case AfterBreach:
        anchor := t.DueAt
        if t.BreachedAt != nil { anchor = *t.BreachedAt }                   // RULE-24: breach instant if set, else due_at
        at, _ := clk.Advance(anchor, int64(s.OffsetS)); return at
    }
}
```

Reference example for steps (UTC-OFFICE, started Mon 09:00, T=4h, no pauses, steps 50 %, 75 %(high_risk), 100 %, after_breach 1h): 11:00, 12:00, 13:00 (breach), 14:00 (after breach, Adv(13:00, 1h)).

Engine scenario vectors (`engine_scenarios_test.go`; UTC-OFFICE; policy target 4 business hours unless stated):

| # | Scenario | Expected |
|---|---|---|
| S1 | created Mon 10:00; paused 11:00; resumed 12:30 | `paused_total_s=5400`, `due_at=Mon 15:30` |
| S2 | created Fri 15:00; paused Fri 16:00; resumed Mon 10:00 | `paused_total_s=7200`, `due_at=Mon 13:00` |
| S3 | started Mon 09:00, steps 50/75/100/+1h | instants 11:00, 12:00, 13:00, 14:00; `next_check_at` after each fire = next instant, null after the last |
| S4 | S3 then `extend` 2h at Mon 12:30 | `due_at=Mon 15:00`, unfired steps recomputed (100 % at 15:00, +1h at 16:00) |
| S5 | resolution started Mon 09:00, resolved Mon 10:00 (`met`, `elapsed_s=3600`), reopened Tue 12:00, resume | gap `paused_total_s=36000`, `due_at=Tue 15:00` (3 h left), pause row `reason_key=resolved` |
| S6 | priority change 8 h to 4 h target at Mon 12:00 (started 09:00) | `due_at=Mon 13:00`, no rebase |
| S7 | rebase at Mon 12:00 (consumed 3 h) to a 10 h policy | `started_at=Mon 12:00`, `target_s=7h`, `due_at=Tue 11:00` |
| S8 | tick runs Mon 13:07 for a breach at 13:00 | `breached_at=13:00`, event `overdue_s=420`, `catch_up=false` (within 15 min of instant) |
| S9 | outage: tick runs Mon 16:00 for S3 | fires 50, 75, breach, +1h in this order, all `catch_up=true`, notifications suppressed except `sla_breach` |
| S10 | breach at 13:00, pause starts 13:30 (waiting), resume 15:00 | pause row `counted=false`, `paused_total_s` unchanged, due unchanged, +1h step (14:00) fired at the first tick after resume if still unfired |
| S11 | `restart` reopen at Tue 12:00 for S5 | `epoch=2`, `started_at=Tue 12:00`, `due_at=Tue 16:00`, `breached_at=null` |
| S12 | calendar rederive: holiday added on a day inside a running window | `paused_total_s` recomputed from pause rows, `due_at` moves by the removed capacity |

### 8.4 Scheduler tick

Trigger: EventBridge Scheduler rule `tick-sla` every minute -> `scheduler` Lambda -> `tick.Run`; container mode: `cmd/worker` loop every 30 s. Imminent timers (instant within the next 30 s) additionally get an SQS delayed message (`DelaySeconds` = remaining seconds, max 900) written when `schedule` sets `next_check_at` inside that window, so precision is <= 60 s in Lambda mode and <= 5 s in worker mode.

```sql
-- migration 11 (replaces 05's claim): SECURITY DEFINER, owner = locked-down definer role, search_path pinned,
-- EXECUTE granted to draqen_system only. Returns ids only; takes no lock (workers lock per timer).
CREATE FUNCTION sla.claim_due_sla(p_limit int, p_horizon interval)
RETURNS TABLE (id uuid, workspace_id uuid, next_check_at timestamptz)
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT s.id, s.workspace_id, s.next_check_at
  FROM issue_sla s
  WHERE s.next_check_at IS NOT NULL AND s.next_check_at <= now() + p_horizon
  ORDER BY s.next_check_at
  LIMIT p_limit
$$;
-- served by: (next_check_at) WHERE next_check_at IS NOT NULL   (05 index 1; only running timers, small)
```

```go
func (t *Ticker) Run(ctx context.Context) error {                       // role draqen_system
    for batch := 0; batch < 20; batch++ {                               // <= 10k timers per tick
        rows := t.sys.ClaimDue(ctx, 500, 30*time.Second)
        if len(rows) == 0 { return nil }
        msgs := make([]Msg, 0, len(rows))
        for _, r := range rows {
            if t.skipWorkspace(r.WorkspaceID) { continue }              // kill switch / no entitlement
            msgs = append(msgs, Msg{Queue: "events-sla", Type: "sla.check", WorkspaceID: r.WorkspaceID, TimerID: r.ID,
                                    DedupeKey: fmt.Sprintf("%s:%d", r.ID, r.NextCheckAt.Unix()), DelaySeconds: delay(r.NextCheckAt)})
        }
        t.queue.SendBatch(ctx, msgs)                                    // 10 per SQS call
        if len(rows) < 500 { return nil }
        // rows are not locked: a second tick may enqueue duplicates; CheckTimer is idempotent (RULE-27, 28)
    }
    metrics.TickBacklog.Set(len(...))
    return nil
}

func (e *Engine) CheckTimer(ctx context.Context, id uuid.UUID, now time.Time) (int, error) { // role draqen_app, workspace set from message
    return e.tx(ctx, func(tx pgx.Tx) (int, error) {
        t := e.store.LockTimerByID(ctx, tx, id)                          // FOR UPDATE; nil when deleted
        if t == nil || t.State != Running || t.NextCheckAt == nil || t.NextCheckAt.After(now.Add(time.Second)) { return 0, nil }
        steps := e.steps.For(ctx, tx, t.PolicyVersionID, t.Metric)
        clk, T := e.clock(t), int64(t.TargetS+t.ExtensionS)
        type due struct{ s Step; at time.Time }
        var list []due
        for _, s := range steps { if !t.Fired(s.ID) { if at := e.stepInstant(clk, t, s, T); !at.After(now) { list = append(list, due{s, at}) } } }
        sort.Slice(list, func(i, j int) bool { return list[i].at.Before(list[j].at) })
        for _, d := range list { e.fire(ctx, tx, t, d.s, d.at, now) }   // may set BreachedAt (then after_breach anchors change)
        e.schedule(ctx, tx, t)                                           // fresh next_check_at (after_breach steps need BreachedAt)
        e.store.Save(ctx, tx, t); return len(list), e.rollup(ctx, tx, t.IssueID)
    })
}

func (e *Engine) fire(ctx, tx, t *Timer, s Step, at, now time.Time) {
    t.MarkFired(s.ID)
    late := now.Sub(at) > 15*time.Minute
    switch s.Kind {
    case Breach:
        t.BreachedAt = &at                                              // the true instant (RULE-25)
        emit(Breached{Overdue: workSeconds(clk, at, now), CatchUp: late})
    default:
        if s.WebhookEvent == "high_risk" || s.Implicit { emit(AtRisk{Pct: s.Percent, Remaining: ..., StepID: s.ID, Implicit: s.Implicit, CatchUp: late}) }
        else { emit(EscalationTriggered{StepID: s.ID, Pct: s.Percent, Actions: s.Actions, CatchUp: late}) }
    }
    if len(s.Actions.Items) > 0 {                                       // after commit through the outbox
        outbox.Write(tx, ActionBatch{IssueID: t.IssueID, Items: s.Actions.Items, IdempotencyKey: key(t, s), OriginTag: "sla", Actor: System})
    }
}
```

Performance targets: tick selection p95 < 20 ms at 3M `issue_sla` rows (partial index only holds running timers); `CheckTimer` p95 < 25 ms; a 10k-timer backlog drains in < 3 min with concurrency 10; `Recompute` p95 < 15 ms with warm caches (policy, calendar, steps, pause rules cached by version).

### 8.5 Pause accounting and elapsed time (formulas)

`paused_total_s` is in SLA-seconds of the timer's mode and calendar: for a pause `[a,b)`: `W(cal, a, b)` (business) or `b-a` (calendar). Invariant for a running timer: `due_at = Adv(cal, started_at, target_s + extension_s + paused_total_s)`. Resume-from-stop gap uses the same formula between `stopped_at` and now. At stop: `elapsed_s = max(0, W(cal, started_at, stopped_at) - paused_total_s)`.

### 8.6 Rebase, retarget, rederive

```go
// Retarget: same policy, same calendar, same mode. started_at/pauses stay.
func (e *Engine) retarget(t *Timer, tgt Target) { t.TargetS = tgt.Seconds; /* schedule() recomputes due and next_check_at */ emitDueChanged(cause) }

// Rebase: policy or calendar identity changed, or mode changed (05 4.12).
func (e *Engine) rebase(ctx, tx, t *Timer, res Resolution, tgt *Target, in RecomputeInput) {
    oldClk := e.clock(t)                                              // old calendar+mode, still loadable
    upto := in.At; if t.State == Paused { upto = *t.PausedSince }
    w, _ := oldClk.Work(t.StartedAt, upto)
    consumed := max(0, w - int64(t.PausedTotalS))                      // SLA-seconds already used
    t.StartedAt, t.PausedTotalS, t.ExtensionS = in.At, 0, 0
    t.PolicyID, t.PolicyVersionID, t.CalendarID, t.CalendarVersion = res.Policy.ID, res.Version.ID, res.CalendarID, res.CalendarVersion
    t.TimeMode, t.TargetS = tgt.Mode, int32(max(1, int64(tgt.Seconds)-consumed))
    t.ResetFiredStepsInFuture(e.steps, e.clock(t))                     // keep steps whose percent already passed
    if t.State == Paused { t.PausedSince = &in.At }                    // pause continues under the new clock; open pause row re-anchored
    audit("sla.rebased", old, new); emit(Set{Cause: "rebase"})
}

// Rederive: same calendar id, new calendar version (RULE-31); uses pause rows, never the old calendar.
func (e *Engine) rederive(ctx, tx, t *Timer, now time.Time) {
    clk := e.clockAtLatest(t)
    var total int64
    for _, p := range e.store.CountedPauses(ctx, tx, t.ID) {             // includes 'resolved' and 'detached' gap rows
        end := now; if p.ResumedAt != nil { end = *p.ResumedAt }
        w, _ := clk.Work(p.PausedAt, end); total += w
    }
    t.PausedTotalS, t.CalendarVersion = int32(total), clk.Version()
    // due_at and next_check_at by schedule(); emit due_changed cause=calendar
}
```

Policy-version recalculation (`sla.rebase_policy`): for each open timer of the policy with `policy_version_id <> target`, if the new target has the same mode: set `policy_version_id`, `target_s` (retarget); if the mode differs: rebase; if the new version has no target for this `(priority, type, metric)`: stop (`policy_detached`). Batches of 500 ordered by `id`, resumable through a cursor in the job row, one transaction per timer batch with `issue` rows locked in id order.

### 8.7 Issue rollup (`issue_support.sla_state`, `issue_support.sla_next_due_at`)

```go
func RollupState(timers []Timer, riskThreshold map[uuid.UUID]bool) (state string, nextDue *time.Time) {
    if len(timers) == 0 { return "none", nil }
    live, paused, running := 0, 0, 0
    anyBreached, anyAtRisk := false, false
    for _, t := range timers {
        if t.BreachedAt != nil { anyBreached = true }
        if t.State == Running || t.State == Paused { live++ }
        if t.State == Paused  { paused++ }
        if t.State == Running { running++; if t.RiskFired() { anyAtRisk = true }
                                 if nextDue == nil || t.DueAt.Before(*nextDue) { nextDue = t.DueAt } }
    }
    switch {
    case anyBreached:                  return "breached", nextDue
    case live > 0 && paused == live:   return "paused", nil
    case anyAtRisk:                    return "at_risk", nextDue
    default:                           return "ok", nextDue
    }
}
```

`RiskFired` = timer's `fired_step_ids` contains a `high_risk` step or the implicit RISK75 id. Written with `UPDATE issue_support SET sla_state=$2, sla_next_due_at=$3 WHERE issue_id=$1 AND (sla_state, sla_next_due_at) IS DISTINCT FROM ($2,$3)` (no-op writes avoid noisy `issue.updated`).

### 8.8 Policy resolution and caching

```go
func (r *Resolver) Policy(ctx, q Querier, s Snapshot) (Resolution, error) {
    tr := trace{}
    if c := s.Customer; c != nil {
        if p := r.ok(c.SLAPolicyID, s); p != nil { return r.done(p, "customer_pin", &tr) }
        if c.Tier != nil { if p := r.ok(c.Tier.SLAPolicyID, s); p != nil { return r.done(p, "tier_pin", &tr) } }
    }
    for _, rule := range r.rules(s.TeamID) {                      // team list, then workspace list; cached by max(updated_at)
        if rule.Enabled && filterast.Eval(rule.Filter, s) && r.okPolicy(rule.PolicyID, s) { return r.done(rule.Policy, scopeStep(rule), &tr) }
    }
    if p := r.ok(r.teamIssueTypePolicy(s.TeamID, s.IssueTypeID), s); p != nil { return r.done(p, "team_issue_type", &tr) }
    if p := r.defaultFor(s.TeamID); p != nil { return r.done(p, "team_default", &tr) }
    if p := r.defaultFor(uuid.Nil); p != nil { return r.done(p, "workspace_default", &tr) }
    return Resolution{Trace: tr}, nil
}
```

Caches (in-process, per Lambda/worker): policies+current version+targets+steps keyed by `(policy_id, version)`, applicability lists keyed by `(workspace_id, team_id, max(updated_at))`, calendars as in 8.2, pause rules keyed by `(workspace_id, max(updated_at))`. All invalidated by `sys` `Config` messages; correctness never depends on invalidation (every cached entry is validated by a one-row version probe per transaction: `SELECT updated_at, version FROM ...` batched into one query, p95 < 1 ms).

### 8.9 Reports and the 04 feed

F15 owns no rollup table. Feed contract (what F15 guarantees to 04 12.5): `issue_sla` columns `id, issue_id, metric, policy_id, started_at, state, stop_reason, stopped_at, breached_at, elapsed_s, target_s, extension_s, paused_total_s`; event payloads `issue_sla.set|met|breached|at_risk|stopped|due_changed` with `sla_id, kind, policy_id, policy_version, calendar_id` and envelope `scope {team_id, customer_id, issue_id}`; `met` and `breached` additionally `priority, elapsed_s, paused_s, target_s`; `issue_events` rows of `issue_sla.at_risk` with `payload->>'sla_id'`. Q-F15-4 indexes serve its date-window scans.

Report SQL executed by 04's adapter for `GET /v1/sla/reports/summary` (shown so the contract is testable; F15 calls `analytics.Query`, planner rules of 04 apply):

```sql
SELECT team_id, -- or policy_id / priority / customer_id / assignee_id per group_by
       sum(started_count) started_count, sum(met_count) met_count, sum(met_late_count) met_late_count,
       sum(breached_count) breached_count, sum(stopped_count) stopped_count, sum(canceled_count) canceled_count, sum(at_risk_count) at_risk_count,
       sum(elapsed_sum_s) elapsed_sum_s,
       array_agg_sum(elapsed_hist) elapsed_hist            -- element-wise sum helper
FROM sla_stats_daily
WHERE workspace_id = $1 AND metric = $2 AND stat_date BETWEEN $3 AND $4
  AND team_id = ANY($5)                                    -- intersection with sla.report.read scopes
  AND ($6::uuid[] IS NULL OR policy_id = ANY($6))
GROUP BY 1
ORDER BY breached_count DESC, 1
LIMIT $7;
-- indexes: (workspace_id, team_id, stat_date), (workspace_id, policy_id, stat_date), (workspace_id, customer_id, stat_date) where customer_id <> NIL
```

Derived fields (done in Go): `compliance = (met - met_late [+ canceled when sla.cancelled_in_compliance]) / ((met - met_late [+ canceled]) + breached)` (null when 0 denominator; `compliance_includes_canceled` in the response); `avg_elapsed_s = elapsed_sum_s / met_count`; percentiles from the summed histogram:

```go
// hist[0] = [0, 60 s); hist[i], i in 1..30 = [60*2^((i-1)/2), 60*2^(i/2)) s; hist[31] = [60*2^15, +inf) -> clamp upper to 2*lower
func Percentile(hist []int64, p float64) float64 {
    total := sum(hist); if total == 0 { return NaN }
    target := p * float64(total); var cum float64
    for i, c := range hist {
        if cum+float64(c) >= target {
            lo, hi := bucketBounds(i)
            return lo + (hi-lo)*((target-cum)/float64(c))      // linear interpolation
        }
        cum += float64(c)
    }
}
```
Test vector: `hist[5]=100`, others 0 -> bucket 5 is `[60*2^2, 60*2^2.5) = [240 s, 339.4 s)`; `Percentile(p=0.5) = 289.7 s`, `p=0.95 = 334.8 s`.

`group_by=tier`: query by `customer_id`, then map `customers.tier_id` at read time and re-aggregate in Go (documented as "current tier"). Previous period: same query over the preceding equal-length window (`previous_period` totals). Comparison across `as_of`: freshness from `analytics_watermarks` (SLO <= 90 s). At-risk live panel:

```sql
SELECT i.id, i.identifier, i.title, i.team_id, i.priority, i.assignee_id, i.customer_id, s.sla_state, s.sla_next_due_at
FROM issues i JOIN issue_support s ON s.issue_id = i.id          -- DEC-4: SLA columns live on issue_support (data-model/02 3.6a)
WHERE i.workspace_id = $1 AND i.deleted_at IS NULL AND s.sla_state = ANY($2) AND i.team_id = ANY($3)
  AND ($4::timestamptz IS NULL OR (s.sla_next_due_at, i.id) > ($4, $5))     -- keyset on (sla_next_due_at, id)
  AND <visibility predicate from 01 section 4.4, incl. security levels>
ORDER BY s.sla_next_due_at NULLS LAST, i.id
LIMIT $6;
-- index on issue_support: (workspace_id, team_id, sla_next_due_at, id) WHERE sla_state IN ('ok','at_risk','breached')  (moved with the columns: 02 indexes 14, 16, 20, 41)
```

CSV export: `export_jobs` kind `sla_report` (06), columns = ReportRow keys + labels (user locale), UTF-8 BOM, streamed to S3, max 1M rows, delivered through `GET /v1/exports/{id}`.

### 8.10 Overrides

```go
func (s *OverrideSvc) Apply(ctx, tx pgx.Tx, in OverrideInput) (OverrideResult, error) {
    if utf8.RuneCountInString(strings.TrimSpace(in.Reason)) < 5 { return fail("sla_override_reason_required") }
    issue := lockIssue(ctx, tx, in.IssueID)                         // issues first, then issue_sla (lock order)
    if !authz.Can(ctx, "sla.override", scopeOf(issue)) { return forbidden }
    t := s.store.LockTimer(ctx, tx, issue.ID, in.Metric)
    if t == nil || t.State == Met { return fail("sla_timer_not_overridable") }
    if t.Version != in.ExpectedVersion { return conflict(t) }
    before := snapshot(t)
    switch in.Action {
    case Extend: t.ExtensionS += in.DeltaS
    case Reduce: if t.TargetS+t.ExtensionS-in.DeltaS < 60 { return fail("validation_failed") }; t.ExtensionS -= in.DeltaS
    case Stop:   s.engine.Stop(t, ReasonOverride, now)
    case Reset, ResumeStopped:
        if in.Action == ResumeStopped && t.State != Stopped { return fail("sla_timer_not_overridable") }
        t.StartedAt, t.PausedTotalS, t.ExtensionS, t.BreachedAt = now, 0, 0, nil
        t.FiredStepIDs, t.Epoch, t.State, t.StoppedAt, t.StopReason = nil, t.Epoch+1, Running, nil, nil
    }
    s.engine.EvalPause(t, snapshotOf(issue), now); s.engine.Schedule(t); t.Version++
    ov := s.store.InsertOverride(ctx, tx, t, in, before, snapshot(t))       // append-only
    emit(Overridden, DueChanged|Stopped); audit(security, before, after)
    return OverrideResult{t, ov, s.engine.Rollup(ctx, tx, issue.ID)}, nil
}
```

## 9. UI design

Feature folders: `src/features/sla/` (shared: used by issue detail, lists, customer portal) and `src/features/sla-admin/` (admin pages). Pages are lazy chunks (admin budget: < 60 KB gz each, shared chunk < 15 KB). Admin data is **not** in the sync store (RTK Query, `Config` realtime invalidation); issue-level fields are.

### 9.1 Routes and navigation

| Route | Page | Needs |
|---|---|---|
| `/admin/sla/policies`, `/admin/sla/policies/:policyId` | list, editor (tabs: Targets, Settings, Pause rules, Escalations, History) | `sla.read` (edit controls need `sla.policy.manage` / `sla.escalation.manage`) |
| `/admin/sla/escalations` | policy picker + ladder editor (same editor tab, focused) | `sla.escalation.manage` |
| `/admin/sla/applicability` | per-scope ordered rules + "Test a ticket" | `sla.policy.manage` |
| `/admin/sla/calendars`, `/admin/sla/calendars/:calendarId` | list, editor (hours, holidays, preview, assignment) | `sla.calendar.manage` |
| `/admin/sla/reports` | summary, trend, at-risk, overrides | `sla.report.read` |
| Teams > Service desk tab (03 page) | embeds `<TeamSlaPicker teamId>` (policy default, calendar) | `team.settings.servicedesk.edit` |

Command menu entries (Mod+K, no new chords; `08-keyboard-shortcuts.md` unchanged): "SLA: Open policies", "SLA: Open calendars", "SLA: Open reports", and on an issue "SLA: Adjust this ticket's SLA..." (needs `sla.override`). Within dialogs `Mod+Enter` confirms, `Esc` closes (global bindings).

### 9.2 Shared components (`src/features/sla/`)

| Component | Props | States |
|---|---|---|
| `SlaCountdown` | `{dueAt: string \| null, state: SlaState, compact?: boolean}` | `none` renders nothing; `paused` renders "Paused"; `ok` "3h 05m"; `at_risk` amber; `breached` red "-2h 10m"; never animates; label via `Intl.RelativeTimeFormat`-free formatter `formatRemaining(ms)`; `aria-label` "SLA due in 3 hours 5 minutes" |
| `SlaStatePill` | `{state}` | icon + text (color never the only signal) |
| `SlaCell` (list column renderer) | `{issueId}` | selects `sla_state`, `sla_due_at` from the store; one subscription per row; renders `SlaCountdown compact` |
| `SlaBlock` (issue detail sidebar) | `{issueId}` | loading skeleton, empty ("No SLA applies"), error with retry, forbidden (hidden), offline (shows last cached timers with "offline" tag), data: per timer card (metric, policy, target, progress bar, due, paused reason, breach time), pause history disclosure, override history disclosure, "Adjust SLA" button (if `can_override`) |
| `OverrideDialog` | `{issueId, timer, onClose}` | action select (Extend, Reduce, Stop, Reset, Resume), delta (hours/minutes inputs) for extend/reduce, required reason textarea (counter 5..1000), preview text "New due: ..." (client estimate from `Calendar preview` is skipped; server returns the new due after submit), submit disabled until valid; 409 conflict -> reload timer and keep the reason |
| `CustomerSlaDue` | `{customerSla}` | renders "Expected by <date>" when present; nothing otherwise |
| `useIssueSla(issueId)` | hook | RTK Query `getIssueSla`, refetch on realtime `issue:<id>` `IssueSLA` invalidation |
| `useNowTicker()` | hook | one shared `setInterval` (30 s when the nearest visible due is > 1 h away, else 15 s), pauses when the tab is hidden; rows re-render only if their formatted text changes (memoised selector) |

Countdown is plain `due_at - now` (no business-hours math in the client: `due_at` already is the real breach instant). For `paused` rows the client never subtracts.

### 9.3 List column, filters, grouping (support queue and any issue list)

- Column id `sla` ("SLA"), default-on in the Support queue views, default-off elsewhere; width 96 px; sortable by `sla_due` (asc: soonest first, nulls last, breached first because past dues sort lowest); group by `sla_state`.
- Filter chips (filter bar, local AST): `SLA state` (multi: none, ok, at risk, breached, paused), `SLA due` presets (Overdue `{"sla_due":{"lt":"PT0S"}}` where relative durations resolve against client clock corrected by server offset, Next 2h, Today, Next 24h, custom), `Has SLA`. Same JSON is accepted by the API.
- Sync store: `Issue.sla_state`, `Issue.sla_due_at`. Local indexes: `(team_id, sla_due_at)` sorted array and `sla_state` bucket map in the query worker, for the queue sort without a server round trip. Relative `sla_due` filters re-evaluate on the shared ticker (minute resolution), not per row.
- Server fallback: for issues outside the local scope (older than the bootstrap window) the list uses `GET /v1/issues?filter=...&order_by=sla_due` (keyset). Visibility predicates and security levels apply server-side.

### 9.4 Issue SLA block and override

Mutation `overrideIssueSla`: **not optimistic** (money-adjacent audit action): button shows pending, on success the response timer replaces the cached timer, `issue_support.sla_*` arrive via sync; failure toasts the problem `message`, 409 reloads. Realtime `issue:<id>` updates the block without remount. Keyboard: block header focusable, `Enter` expands pause/override history, "Adjust SLA" is also in the issue context menu.

### 9.5 Admin pages

**Policies list** (`PoliciesPage`): virtualised table (columns: name, scope badge workspace/team, default star, enabled switch (optimistic with rollback), summary of urgent targets, open timers, version `vN`, updated). Actions: "New policy" (dialog: name, scope, copy-from), row menu (archive, set default, open). Empty state explains and offers "Create from Support preset". Limit banner when `sla.policies.max` is reached (upgrade CTA). Forbidden state: read-only table without actions.

**Policy editor** (`PolicyEditorPage`): local draft in a Redux slice (`slaDraft`), mirrored to `sessionStorage` (warn on leave). Tabs:
- *Targets*: matrix rows = priorities 0..4, column groups Triage / First response / Resolution, each cell = duration input (value + unit h/d/m, "business" or "calendar" toggle per column group per row) ; "Add issue-type override" adds a block that inherits and overrides cells; inline validation (`first <= resolution` warning/err); sticky header; keyboard: arrows move between cells, `Delete` clears.
- *Settings*: reopen behaviour (resume/restart), skip first response for staff-created, count automated replies.
- *Pause rules*: workspace-scope status rules list (toggle per status, shows source; writes immediately through `PUT /pause-rules`, with job progress toast) and policy-version rules (status or filter via `FilterBuilder` reused from views, reason, applies-to).
- *Escalations*: `EscalationEditor` (9.6).
- *History*: versions list, diff view (targets table with changed cells highlighted), who/when/note.
- **Publish bar** (sticky footer): "Publish version N+1", change-note field, checkbox "Recalculate N open tickets" with count (`dry_run`), "Preview changes" opens `RecalcPreviewDialog` (open_count, by metric, 20 samples old -> new due, "would breach now" count, extrapolation notice). Publish is one request (`PublishVersion`); on `403 forbidden_section` the offending tab is marked.

**Escalation editor** (`EscalationEditor`): per metric (tabs), a horizontal ladder with markers at percents and a breach line, "After breach" lane in hours. Step row: trigger (percent or after breach + duration), "High risk (webhook IssueSLA/high_risk)" toggle (one per metric recommended; warning if more than one), actions builder (add notify with target picker: assignee, team lead, group, channel route; set priority up/down/absolute; reassign to team lead; run rule picker). Seeds "Reset to defaults (50/75/100/+4h)". Order is derived from trigger. Save = `PUT /escalations` (needs `sla.escalation.manage`; otherwise read-only).

**Calendars** (`CalendarsPage`, `CalendarEditorPage`): list with name, zone, default badge, capacity per week, holidays count, open timers. Editor: time zone combobox (`Intl.supportedValuesOf('timeZone')`, searchable), "24x7" switch (hides grid), weekly grid (7 rows, interval chips with start/end time pickers, "Copy to weekdays", validation inline), holidays panel (table + year calendar view toggle, add single, import ICS dropzone, presets dropdown, delete), assignment panel (teams using this calendar), **Preview**: pick start date/time and duration + mode -> `POST /preview` -> due instant plus per-day segment list ("Mon 16 Nov 09:00-12:30 3.5 h", skipped days with reason, DST badges). Preview uses unsaved draft (`draft` field). Saving bumps version; when `open_timer_count > 0` a banner offers "Recalculate N affected tickets" (dry-run dialog, then confirm).

**Applicability** (`ApplicabilityPage`): scope selector (Workspace, each team), ordered rule list (drag handle with keyboard reordering `Alt+Up/Down`), rule drawer (name, `FilterBuilder` limited to issue type, tier, labels, team, channel, priority, customer, custom fields; policy select), fallback row showing the default policy, "Test a ticket" box (issue key or synthetic fields) -> `POST /resolve-preview` -> shows the winning step and the full trace. Save = `PUT /applicability` with `expected_list_version`.

**Reports** (`ReportsPage`): filter bar (date range with presets 7/30/90 days, metric segmented control, team, policy, priority, customer, tier, assignee), KPI tiles (Compliance %, Breaches, Avg first response, Avg resolution, P85) with previous-period delta, trend chart (SVG, line for compliance + bars for breaches, tooltips, table toggle for a11y), breakdown table (group-by switch, sortable columns, keyset "Load more"), "At risk now" panel (live, polls `issue:<id>`-free: refetch every 60 s while visible and on `queue:<team>` realtime), "Overrides" tab (audit list), Export CSV button, "Data as of hh:mm" freshness chip (`as_of`), hidden-count annotation ("+N restricted not visible to you") when `restricted_hidden` is present.

### 9.6 Cross-cutting UI rules

- Loading: skeleton rows (no spinners over content); empty states with next-action; error: inline problem message + retry + request id copy; forbidden: page-level "You need sla.policy.manage" with owner contact; offline: admin pages read-only with banner, SlaBlock shows cached data.
- Smoothness (ADR-012): lists virtualised (> 100 rows), no layout shift on countdown changes (fixed width tabular numerals), animation 120-180 ms transform/opacity, reduced-motion respected, focus preserved across refetch, editors never block typing (debounced validation 150 ms), calendar preview debounced 300 ms and cancelled on newer input.
- Shadow DOM: dialogs, popovers and comboboxes render into the shadow root portal container; focus trap uses `event.composedPath()`; time-zone combobox does not rely on `document.activeElement`; drag-and-drop uses pointer events on the shadow host; `Intl` and fonts are inherited from the host via CSS variables.
- Responsive: tables collapse to cards below 720 px; the weekly grid becomes a day picker + interval list; the ladder becomes a vertical list; SlaCell compact shows only the countdown.
- A11y: countdown text has `aria-label` full phrase and `role="timer"` is **not** used (no live announcements every tick); state changes (breached) announce once via `aria-live="polite"` on the SlaBlock; color is paired with icon/text; drag reordering has a keyboard alternative and announcements; chart has a data table equivalent; all forms have labels, errors linked with `aria-describedby`.
- i18n keys (namespace `sla`): `sla.title`, `sla.metric.triage`, `sla.metric.first_response`, `sla.metric.resolution`, `sla.state.none|ok|at_risk|breached|paused`, `sla.state.met`, `sla.state.stopped`, `sla.countdown.in`, `sla.countdown.overdue`, `sla.countdown.paused`, `sla.block.empty`, `sla.block.policy`, `sla.block.target`, `sla.block.pauses`, `sla.block.overrides`, `sla.block.adjust`, `sla.override.title`, `sla.override.action.extend|reduce|stop|reset|resume_stopped`, `sla.override.delta`, `sla.override.reason`, `sla.override.reason_hint`, `sla.override.submit`, `sla.override.conflict`, `sla.policies.title`, `sla.policies.new`, `sla.policies.empty`, `sla.policies.limit_reached`, `sla.policies.default`, `sla.targets.title`, `sla.targets.priority.0..4`, `sla.targets.mode.business|calendar`, `sla.targets.type_override`, `sla.targets.warn_fr_gt_res`, `sla.settings.reopen.resume|restart`, `sla.settings.skip_staff_created`, `sla.settings.count_automated`, `sla.pause.title`, `sla.pause.reason.waiting_on_customer|waiting_on_third_party|custom`, `sla.pause.applies_to.*`, `sla.escalations.title`, `sla.escalations.step.percent`, `sla.escalations.step.after_breach`, `sla.escalations.high_risk`, `sla.escalations.action.notify|set_priority|reassign|run_rule`, `sla.escalations.reset_defaults`, `sla.publish.button`, `sla.publish.note`, `sla.publish.recalculate`, `sla.publish.preview`, `sla.publish.would_breach`, `sla.history.title`, `sla.applicability.title`, `sla.applicability.fallback`, `sla.applicability.test`, `sla.applicability.trace.*`, `sla.calendars.title`, `sla.calendars.tz`, `sla.calendars.24x7`, `sla.calendars.hours`, `sla.calendars.copy_weekdays`, `sla.calendars.holidays`, `sla.calendars.import_ics`, `sla.calendars.preset`, `sla.calendars.preview`, `sla.calendars.dst_gap`, `sla.calendars.dst_overlap`, `sla.calendars.recalculate`, `sla.calendars.in_use`, `sla.reports.title`, `sla.reports.compliance`, `sla.reports.breaches`, `sla.reports.avg_first_response`, `sla.reports.avg_resolution`, `sla.reports.p85`, `sla.reports.at_risk_now`, `sla.reports.overrides`, `sla.reports.export`, `sla.reports.as_of`, `sla.reports.restricted_hidden`, `sla.filter.state`, `sla.filter.due`, `sla.filter.has_sla`, `sla.column.title`, `sla.customer.expected_by`, `sla.error.<code>` for each error code of section 4.
- Pseudo-locale test (`en-XA`): longest strings expand 40 %; the ladder, matrix headers and KPI tiles must not clip.

## 10. Work units

Sizes: S <= 0.5 day, M ~1-2 days, L ~3-4 days. "Parallel" lists unit IDs that touch disjoint files.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| U01 | Migration: columns, indexes, `claim_due_sla` | infra | `db/migrations/sla/20261120_f15_columns_indexes.sql`, `db/migrations/sla/20261120_f15_claim_due_sla.sql` | 05 migrations 8, 11 | up/down apply on empty and populated DB; indexes created `CONCURRENTLY`; `claim_due_sla` only executable by `draqen_system`; RLS unchanged | S | U02, U18 |
| U02 | Clock: calendar compile, wall/DST spans | api | `internal/sla/clock/{calendar,spans,wall,errors,cache}.go` + tests | none | V17-V21 pass; gap/overlap rules; cache evicts on version change | M | U01, U03* |
| U03 | Clock: Advance/Work + vectors + property tests | api | `internal/sla/clock/{adv,work,mode}.go`, `internal/sla/clock/testdata/vectors.json`, `internal/sla/clock/prop_test.go` | U02 | V1-V24 and P1-P6 pass; Advance p99 < 50 us typical (benchmark) | M | U04 |
| U04 | Model and store (timers, pauses, overrides, policies, calendars) | api | `internal/sla/model/*.go`, `internal/sla/store/*.go` | U01 | CRUD with RLS tests; composite FK errors mapped; keyset lists | M | U03, U05 |
| U05 | Resolver (policy, calendar, target, trace) | api | `internal/sla/resolve/*.go` | U04 | precedence table tests incl. disabled/team mismatch; trace complete; cache probe | M | U03 |
| U06 | Engine core: start, retarget, lifecycle, pause, rollup | api | `internal/sla/engine/{engine,snapshot,recompute,start,retarget,lifecycle,pause,schedule,rollup}.go` | U03, U04, U05 | S1, S2, S6; RULE-1..20; `issue_support.sla_*` written per 8.7; no-op writes skipped | L | U10, U14 |
| U07 | Engine: rebase, rederive, resume, reattach, steps | api | `internal/sla/engine/{rebase,rederive,resume,steps}.go`, `model/steps.go` | U06 | S3, S4, S5, S7, S11, S12; RULE-8, 15, 16, 31 | M | U09 |
| U08 | Hook wiring and `events-sla` consumer, event emission | api | `internal/sla/engine/hook.go`, `internal/sla/events/*.go`, `cmd/worker/sla_apply.go` | U06 | in-tx hook invoked by issues/comments; async consumer idempotent (double delivery test); payloads match addendum | M | U09, U10 |
| U09 | Tick: claim, fanout, check, fire, Lambda entry | api | `internal/sla/tick/*.go`, `cmd/scheduler/sla_tick.go` | U07, U08 | S8, S9, S10; duplicate messages fire once; catch-up; imminent delayed messages | M | U10 |
| U10 | Override service + endpoints | api | `internal/sla/override/*.go`, `internal/sla/api/{issue_sla_override,issue_sla_get,overrides_list}.go` | U06 | RULE-38..42; 409/422 paths; audit security row; idempotency | M | U11, U14 |
| U11 | Policies, versions, escalations API | api | `internal/sla/api/{policies_*,versions_*,escalations_*}.go`, `internal/sla/policystore/versions.go` | U04 | RULE-43, 46; section diff permissions; limits; contract tests | L | U12, U13 |
| U12 | Applicability + resolve-preview API | api | `internal/sla/api/{applicability_get,applicability_put,resolve_preview}.go` | U05 | RULE-47; etag conflicts; trace output | S | U11, U13 |
| U13 | Pause rules API + `SetStatusPause`, `PauseRulesReferencing`, reevaluate job | api | `internal/sla/api/{pause_rules_get,pause_rules_put}.go`, `internal/sla/recalc/pause_job.go`, `internal/sla/recalc/pause_preset.go` | U06 | RULE-18..22; 03 publish tx integration test; job resumable | M | U11, U12 |
| U14 | Calendars, holidays, ICS, presets, SeedCalendars/ApplyPreset, preview | api | `internal/sla/api/{calendars_*,holidays_*,holiday_presets,calendar_preview,assignments}.go`, `internal/sla/presets/*`, `data/holidays_*.json` | U03, U04 | RULE-32..37; ICS fixtures (RRULE, all-day, invalid); preview segments match vectors; limits | L | U10, U11 |
| U15 | Recalculation jobs + previews | api | `internal/sla/recalc/{policy_job,calendar_job,customer_job,reconcile,preview}.go`, `internal/sla/api/{recalc_policy,calendar_recalc}.go` | U07, U11, U14 | RULE-44, 45, 48, 52; resumable batches; dry-run equals job outcome on fixture | M | U16 |
| U16 | Reports API + percentile + export | api | `internal/sla/reports/*.go`, `internal/sla/api/{reports_*}.go` | U04, 04 `sla_stats_daily` | compliance/percentile vectors; team scope intersection; restricted_hidden; CSV export | M | U15, U17 |
| U17 | Customer projection P-SLA + `include=sla` | api | `internal/sla/projection/customer.go` (consumed by the `issue_sla_get` handler owned by U10 through the `projection.Customer` interface) | U04 | RULE-49, 50; no key when setting off; customers get 403 on `/sla` | S | U16 |
| U18 | Contract file, generated types, contract tests | docs | `contract/sla.yaml`, `internal/sla/api/contract_test.go` | none (from section 4) | spec lints; every handler response validates against schema; problem codes covered | M | U01 |
| U19 | Seed, fixtures, mocks, scenario harness | api | `internal/sla/testkit/{fixtures,clockctl}.go`, `src/features/sla/mocks/handlers.ts` | U18 | fixtures for 3 calendars, 2 policies, 20 issues; MSW handlers for every path; fake clock helper | M | U20 |
| U20 | UI shared: countdown, pill, cell, ticker, filters | ui | `src/features/sla/{SlaCountdown,SlaStatePill,SlaCell,useNowTicker,formatRemaining}.tsx`, `src/features/sla/filters.ts`, `src/features/sla/columns.ts` | U18 | countdown text vectors; one shared interval; sort/filter local evaluation; a11y labels | M | U19 |
| U21 | UI: SlaBlock + OverrideDialog | ui | `src/features/sla/{SlaBlock,OverrideDialog,useIssueSla,api}.ts(x)` | U20, U10 | states loading/empty/error/forbidden/offline; 409 flow keeps reason; focus management | M | U22 |
| U22 | UI: policies list + editor (targets, settings, history) | ui | `src/features/sla-admin/policies/*` | U20, U11 | matrix keyboard nav; validation; draft persistence; publish request body matches contract | L | U23, U24 |
| U23 | UI: pause rules + escalation editor | ui | `src/features/sla-admin/escalations/*`, `src/features/sla-admin/pause/*` | U22 | ladder interactions; one high-risk warning; 403 forbidden_section handling | M | U24, U25 |
| U24 | UI: calendars, holidays, preview, assignment | ui | `src/features/sla-admin/calendars/*` | U20, U14 | weekly grid edit; ICS dropzone; preview debounce/cancel; recalculation banner | L | U23, U25 |
| U25 | UI: applicability + test box | ui | `src/features/sla-admin/applicability/*` | U20, U12 | drag + keyboard reorder; trace render; etag conflict dialog | M | U23, U24 |
| U26 | UI: reports page | ui | `src/features/sla-admin/reports/*` | U20, U16 | KPI/trend/table/at-risk/overrides; table alternative for chart; export flow; freshness chip | L | U25 |
| U27 | UI: publish bar + recalculation preview dialog | ui | `src/features/sla-admin/publish/*` | U22, U15 | dry-run counts, samples, extrapolation notice; confirm enqueues once | M | U26 |
| U28 | E2E (Playwright + Floci) | docs | `e2e/sla/*.spec.ts` | U09, U21, U22, U24 | scenarios in section 11.5 green | M | none |
| U29 | Observability, dashboards, runbook | infra | `ops/dashboards/sla.json`, `ops/alarms/sla.yaml`, `docs-site/runbooks/sla.md` | U09 | metrics exist, alarms test-fire, runbook covers tick lag and horizon fallback | S | U28 |
| U30 | Attach policy on triage accept | api | `internal/sla/attach.go` | U05 | `sla.Service.AttachPolicy(ctx, tx, issueID, policyID uuid.UUID) error` writes an explicit applicability override for the issue (`sla_overrides` action `change_policy`, audited), rejects with `sla_policy_not_allowed` when the actor lacks `sla.policy.manage`, then `Recompute(CauseTriage)`. Test: allowed and forbidden actor paths, audit row written | S | F09 |
| U31 | Compliance definition with cancelled setting | api | `internal/sla/compliance/{formula,setting,labels}.go`, `internal/sla/compliance/formula_test.go` | U16, Q-F15-7, Q-F15-8 | RULE-56: default excludes cancelled; setting true includes them as on-time hits; `compliance_includes_canceled` in response and CSV header; team override beats workspace; vectors with zero denominator; timers/escalations unchanged by toggling | S | U32 |
| U32 | UI: compliance setting and cancelled column | ui | `src/features/sla-admin/compliance/{CancelledInComplianceToggle,CanceledColumn}.tsx` | U31, U24 | toggle with explanation and before/after hint; report KPI tile shows the label "includes cancelled tickets" when on; a11y; en + de strings | S | U31 |

## 11. Test plan

### 11.1 Unit
- Clock V1-V24 and P1-P6 (section 8.2) over the zones named; benchmark gates (`go test -bench`: `Advance` for 8 h target < 20 us, for 400 h < 200 us).
- Engine scenarios S1-S12; table tests for `lifecycle` (RULE-11..16), `RollupState` (all 5 outputs incl. breached+paused mix = `breached`), `stepInstant`, resolver precedence (each of the 7 resolution steps plus disabled/team-mismatch/archived skips), target lookup (exact vs null type, no row), validation (RULE-43 table), override validation, percentile vectors (Percentile(hist[5]=100, 0.5)=289.7 s), `compliance` null on 0 denominator, `customer_sla` serializer with setting on/off.
- ICS parser: all-day, multi-day, `RRULE:FREQ=YEARLY`, timezone-qualified events, >2000 events, malformed.

### 11.2 Contract (OpenAPI conformance)
`contract/sla.yaml` lints; every endpoint in section 4 has a recorded response test validated by `kin-openapi`; negative cases return documented `code`s (`sla_policy_in_use`, `calendar_in_use`, `forbidden_section`, `sla_override_reason_required`, `entitlement_required` with `limit`); pagination cursors opaque; `expected_*` mismatches return 409 with `extensions.current`.

### 11.3 Integration (Floci/docker, Postgres 16, RLS on)
- Full lifecycle: create issue -> timers -> status to Waiting (pause) -> customer reply -> resume -> agent reply (met) -> resolve (met) -> reopen (resume) -> breach via tick with fake clock -> `IssueSLA` webhooks `set`, `high_risk`, `breached` delivered once each (signature checked).
- Tick: 10k due timers drained, no duplicates with two concurrent tickers; kill worker mid-fire -> retry fires once; outage simulation (clock +3 h) catch-up order and `catch_up` flags.
- Policy publish with `recalculate_open`: dry-run counts equal job results; resumable after crash; other policies untouched.
- Calendar edit + recalc; holiday import; status toggle from 03 publish transaction writes workspace-scope rule and queues reevaluate; status delete refused when referenced.
- Async consumers: `customer.tier_changed` rebases open tickets only of that customer.
- Reports: compare `sla_stats_daily` aggregates with a brute-force query over `issue_sla` for 3 workspaces (random data, 30 days) equal for counts; percentile error < 20 % worst case.
- Downgrade/upgrade entitlement (RULE-52) and kill switch.

### 11.4 Security
- Tenant isolation: workspace A token cannot read/override timers, policies, calendars or reports of B (IDOR by UUID and by `DQ-123` identifier); `claim_due_sla` returns ids across tenants but workers re-enter tenant context, and a forged message for another workspace id fails RLS (zero rows).
- Visibility: customer/guest token gets 403 on `/sla`, policies, reports; `P-SLA` present only when `customers.show_sla_due` true and never leaks paused state, breach, triage, policy name; team override of the setting respected; internal member without `sla.read` gets no `sla_*` fields; security-level issue timers invisible (404) and counted in `restricted_hidden` only; webhooks for restricted issues suppressed.
- Authorization matrix: each atom of section 6 tested allowed/denied per scope (team A manager cannot publish team B policy or override team B issue); `forbidden_section` split between `sla.policy.manage` and `sla.escalation.manage`.
- Injection: filter ASTs (applicability, pause rules) validated (depth, leaves, field whitelist) and compiled to parameters only; ICS text cannot cause entity expansion or SSRF (no URL fetch); `reason` and names stored as text, escaped on render; report parameters validated as uuids/ints.
- Abuse: override rate limited (cost 5) and `Idempotency-Key` replay returns the original; delta bounds; recalculation limited to one running job per policy/calendar (`409 conflict`).

### 11.5 End to end (Playwright)
1. Admin creates calendar (Mon-Fri 09-17, Europe/Berlin), adds a holiday, previews 3 h from Friday 16:00 and sees the Monday result.
2. Admin creates policy with targets and a 50/75/100 ladder, publishes, creates applicability rule, tests a ticket and sees the trace.
3. Agent opens a ticket: SLA block shows timers; moves to "Waiting on customer": state Paused; customer reply resumes; override extend 2 h with reason; list column and `sla_state` filter react live.
4. Admin edits targets, ticks "Recalculate 12 open tickets", sees preview samples, confirms, due times change.
5. Reports page: shows compliance and at-risk panel; export CSV downloads.
6. Customer portal with `show_sla_due` off (no SLA text) then on ("Expected by ...").

### 11.6 Performance
- Seed 1M issues, 2.5M `issue_sla` rows (8 % running with future `next_check_at`): `claim_due_sla` p95 < 20 ms; queue list `order_by=sla_due` first page p95 < 150 ms (index-only on `(workspace_id, team_id, sla_next_due_at, id)`); `GET /issues/{id}/sla` p95 < 40 ms; status change with SLA hook p95 added <= 15 ms; policy publish dry-run on 100k open timers < 800 ms; recalc job throughput >= 50k timers/min; reports summary over 90 days p95 < 100 ms at 5M rollup rows (04 budget); at-risk panel p95 < 150 ms.
- UI: queue scroll with 50k local issues at 60 fps with the SLA column on; shared ticker costs < 2 ms per tick for 200 visible rows; admin chunks within budgets.

### 11.7 Accessibility, i18n, migration
- Accessibility: axe on every page and dialog (zero serious/critical), keyboard-only completion of "create policy -> publish", reorder with keyboard in applicability, focus return after dialogs, screen-reader text for countdown, chart table alternative, `prefers-reduced-motion`, contrast of amber/red states in both themes.
- i18n: pseudo-locale `en-XA` and RTL (`ar`) for the ladder, matrix and calendar grid; duration formatting in locale; time zone names localised; no string concatenation (ICU messages for countdown).
- Migration tests: up/down; backfill of `stop_reason`; running timers survive column adds; `claim_due_sla` replacement is atomic; rollback leaves engine functional with `version` defaulted.

## 12. Observability

- Log fields (structured): `workspace_id, issue_id, issue_sla_id, metric, epoch, cause, policy_id, policy_version, calendar_id, calendar_version, step_id, state_from, state_to, clock_ms, request_id, job_id`.
- Metrics: `sla_recompute_duration_ms` (hist, label cause), `sla_tick_selected_total`, `sla_tick_lag_seconds` (now - oldest due `next_check_at`, gauge; alarm > 120 s for 3 min Lambda, > 30 s worker mode), `sla_check_fired_total{kind=at_risk|escalation|breached}`, `sla_check_noop_total`, `sla_catch_up_total`, `sla_horizon_exceeded_total`, `sla_override_total{action}`, `sla_recalc_timers_total{job}`, `sla_rollup_writes_total`, `sla_cache_hit_ratio{cache}`, `sla_queue_depth` (`events-sla`), `sla_dlq_depth`.
- Traces: span `sla.recompute` (child of issue write), `sla.tick`, `sla.check`, attributes above; report endpoints trace through 04.
- Alarms: tick lag, DLQ depth > 0 for 10 min, `sla_horizon_exceeded_total` > 0, breach-event/due-timer ratio anomaly (breached count in a day > 3x trailing average per workspace, advisory), recalc job stuck > 30 min, 04 freshness lag for `sla_stats_daily` > 5 min.
- Dashboards: "SLA engine" (tick lag, fired per minute, recompute p95, queue depth, DLQ, cache ratio), "SLA tenants" (top workspaces by open timers and breaches).
- Audit: `sla.rebased`, `sla.horizon_fallback`, override, recalculation, policy/calendar CRUD in `audit_log`.

## 13. Rollout

- Entitlement key `sla` (Pro basic, Plus/Enterprise full); limits `sla.policies.max` (Pro 3, Plus 20, Enterprise unlimited) and `sla.calendars.max` (Pro 1, Plus+ unlimited), proposals from 05 (D-F15-6 for what "basic" excludes).
- Kill switch: platform feature flag `sla_engine` (06 flags), instance-wide and per workspace: off = hook no-ops, tick skips, admin pages read-only with banner; timers stay; re-enable runs `sla.reconcile`.
- Registry contributions (R18): job kinds `sla.tick` (scheduler), `sla.rebase_policy`, `sla.rebase_calendar` (new), `sla.rebase_customer`, `sla.reevaluate_pause`, `sla.reconcile` (new, nightly 02:30 workspace TZ and on re-enable: finds running timers with `next_check_at is null`, stale `calendar_version`, or issues that should have timers but have none and repairs them); retention key: `issue_sla`/`sla_overrides` per 05 (overrides 2 years); notification types none new; settings keys none new (`customers.show_sla_due` exists); entitlement/limit keys above; metrics namespace `sla_*`.
- Migrations ordering: 05 tables (8) -> 05 functions (11) -> F15 U01 -> blueprint seeds (05 migration 12) -> enable `tick-sla` -> enable 04 `sla.rollup`. Backfill: workspaces created before F15 get `sla.SeedCalendars` (05 migration 12) and conversion of `statuses.pauses_sla` (03).
- Order of enablement per environment: schema, engine hook (flag on for internal workspace), tick, admin UI, reports, customer display (setting stays off by default).
- Docs to update: `ui/admin-sla.md` (links to this doc), `catalogs/events.md` (merge addendum F15 + P-SLA), `12-api-conventions.md` (no change), user docs "SLA", runbook `runbooks/sla.md`, `features/README.md` index row for F15.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F15-1 (ANSWERED Nov 17: (a) default; setting `sla.cancelled_in_compliance` can include them) | Is a canceled issue's resolution timer `met` or `stopped`? | (a) completed = `met`, canceled = `stopped` (excluded from compliance) with reporting switch | (a), `sla.cancelled_in_compliance=false` | switch true inflates compliance with cancelled tickets; reports shift by the cancelled share |
| D-F15-2 | Do pauses after breach move `due_at` and the after-breach anchor? | (a) no, anchored at `breached_at`, pauses logged `counted=false`; (b) yes, pauses extend everything | (a) | (b) makes `breached_at` unstable and lets "waiting" hide overdue time |
| D-F15-3 | Policy without a `high_risk` step | (a) implicit 75 % at-risk (no actions); (b) never at risk | (a) | (b) leaves `issue_support.sla_state='at_risk'` and `IssueSLA/high_risk` unused unless admins configure it |
| D-F15-4 | Tick implementation | (a) id-only claim (no locks) + SQS fan-out + per-timer lock; (b) claim `FOR UPDATE SKIP LOCKED` and process inline | (a) | (b) holds locks across the whole batch and scales worse in Lambda; (a) may enqueue duplicates (handled) |
| D-F15-5 | Holiday presets | (a) bundled static lists for 12 countries (US, GB, DE, FR, ES, IT, NL, IN, AU, CA, BR, JP) refreshed each release plus ICS import; (b) live holiday API | (a) | (b) adds an external dependency and offline-install gaps; (a) can go stale between releases |
| D-F15-6 | What "basic" SLA on Pro excludes | (a) Pro: 3 policies, 1 business calendar, escalations yes, reports summary only (no trend by customer, no CSV export); (b) Pro: no escalations | (a) | (b) weakens the Pro offer; confirm with `16-editions-and-plans.md` |
| D-F15-7 | Lazy first-response start for staff-created tickets when a customer later replies | (a) start at that comment; (b) never | (a) | (b) tickets opened by agents on behalf of customers would never have a first-response target |
| D-F15-8 | Customer due display when the timer is paused | (a) hide (null); (b) show last value | (a) | (b) shows a stale promise and leaks pause behaviour |
| D-F15-9 | SLA for imported/synced open issues | (a) none, imports suppress `sla`; (b) offer "start SLA from now" in the importer | (a) | (b) needs importer UI and a backfill job; open imported tickets look "SLA-less" |
| D-F15-10 | Overrides: maximum single extension | (a) 30 days (2,592,000 s); (b) unlimited | (a) | (b) allows effectively disabling SLAs through repeated extends without extra approval |
| D-F15-11 | Concurrency columns (`issue_sla.version`, `sla_policies.version`) | (a) request both from 05 (Q-F15-1, Q-F15-2); (b) use `recomputed_at`/`updated_at` as ETag | (a) | (b) loses sub-millisecond conflicts and makes the `recomputed_at` ETag fragile |
| D-F15-12 | Escalation `set_field` scope | (a) priority only (plus `run_rule` for anything else); (b) any field | (a) | (b) bypasses gate-aware rule engine semantics and complicates loop protection |

## 15. Definition of done

- [ ] `contract/sla.yaml` merged; contract tests green for all endpoints and error codes.
- [ ] Clock vectors V1-V24 and properties P1-P6 pass in CI (all four zones); engine scenarios S1-S12 pass.
- [ ] `issue_sla` writes always update `issue_support.sla_state` / `sla_next_due_at` in the same transaction; no other issue column is written.
- [ ] `tick-sla` deployed (Lambda and worker modes), tick lag < 60 s p95 in load test, no duplicate step emissions under concurrent ticks, catch-up verified.
- [ ] Webhooks `IssueSLA/set|high_risk|breached` delivered with the documented `data`; restricted issues suppressed.
- [ ] Overrides audited at `security` level with required reason; recalculation preview equals job outcome on fixtures.
- [ ] Reports match brute-force aggregates; percentile and compliance formulas verified; export works.
- [ ] Customer display off by default, `P-SLA` leaks nothing else; setting toggle works per team.
- [ ] Admin pages, SlaBlock, override dialog, list column/filters shipped with loading/empty/error/forbidden/offline states, keyboard paths, axe clean, pseudo-locale clean.
- [ ] Security tests (tenant isolation, IDOR, authorization matrix, injection) green; performance targets met at 1M issues / 2.5M timers.
- [ ] Observability (metrics, alarms, dashboards, runbook) live; kill switch tested.
- [ ] Requests Q-F15-1..8 acknowledged by owners, `addenda/F15-events.md` folded into the catalogue, D-F15 items reviewed.
