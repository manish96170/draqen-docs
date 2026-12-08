# F18 Rules engine (automation rules, Layer 1) and rule builder UI

Status: draft (v2 conventions)
Phase: 2 (engine core and builder in Phase 1 for seeded blueprint rules)     Priority: P0     Stream: S2 (backend) + U4 (admin UI)
Depends on: events/outbox platform (06 section 5, `catalogs/events.md` 1), authz (01), issues service (02), config drafts/versions (03), filter AST (F12), entitlements/usage (06), SLA events (05), git events (F-git), chat adapters (F20)     Blocks: F20 (channel routes compile to rules), Loops (Phase 4), blueprint seeders (03), git status mappings (06)

## 1. Summary and scope

**What:** the deterministic automation engine: rules are JSON step graphs `WHEN trigger -> IF conditions -> THEN actions / ELSE actions -> DELAY`, run **after commit** from the outbox (`events-rules` consumer, D-evt-4, ADR-004), with loop guard, run-as and permission ceiling, scoping and ordering, delay steps, schedules, incoming webhooks, exact evaluation metering with plan quotas, run history with a "why did it not run" explainer, test/dry run, templates, draft/publish with versions, failure alerts and auto-disable, and the rule builder UI (form first). It also owns the evaluator used by **channel routes** (F20 owns their page, CRUD and Slack/Teams adapters; F18 owns the compile step and text-condition matching).

**In scope (launch):** everything above; ten triggers; action registry v1 (`issue.set_fields`, `issue.comment.add`, `notify`, `webhook.call`, `issue.create`, `issue.cascade`, `issue.label.add`, `issue.label.remove`, `run_macro`); smart values; schedules (cron, interval, relative-to-field); incoming webhook per rule; templates (8) with import/export JSON; usage meter; lead delegation setting; rule list, editor, run history, templates, limits/usage, incoming webhook panel pages.

**Out of scope:** gates/validators (03 `workflow_gates`, run in the issue transaction; F18 only lists them in the admin page as links); AI Loops (Phase 4; hook points in section 8.12); canvas editor (the stored JSON is already graph-compatible, `layout` reserved); channel route CRUD/UI and chat posting (F20); outbound webhooks (S8); notification delivery (H1; F18 calls `notify.Send`).

**Links:** `ui/admin-automation.md`, `09-automation-rules-and-loops.md`, `data-model/06` sections 3 (rules), 4.4-4.5 (incoming webhooks), 7 (channel routes), 13.5 (limit overrides), 18 (I1-I24), `catalogs/events.md` 1.6, 3.17, 4.3, ADR-004 (outbox/queues), ADR-008 (visibility), ADR-012 (UI sync), `16-editions-and-plans.md`.

## 2. Dependencies

### 2.1 Consumed

| Module | Interface (assumed signature) | Used for |
|---|---|---|
| events (06) | consumer `events-rules`: `Handle(ctx, tx, ev events.Envelope) error`; envelope fields `id, type, ws, subject{type,id}, actor{type,id}, origin{type,ref_id}, chain_id, depth, chain_rules []uuid, security_level_id, data, updated_from, occurred_at` (events.md 1.2, 1.6); `events.Emit(tx, ...)` | trigger input, loop guard |
| filter AST (F12) | `filterast.Parse(raw json.RawMessage, schema FieldSchema) (AST, error)`; `filterast.Eval(ast AST, subj Subject, opts EvalOpts) (ok bool, trace []Node, err error)`; `filterast.ToSQL(ast AST, vis VisibilityPlan) (sql string, args []any, err error)` | conditions, trigger filters, schedule scans. F18 registers extensions: `changed`, `changed_from`, `changed_to`, `age`, `$text` (section 8.3) |
| F04 issues | `issues.Service.Patch(ctx, actor Actor, ref string, in PatchInput, opt WriteOptions) (*Issue, error)`; `Create(ctx, actor, in CreateInput, opt WriteOptions) (*Issue, CreateResult, error)`; `Get(ctx, actor, ref string, inc Include) (*Issue, error)`; comments via F05 `comments.Service.Create`. F04 `WriteOptions{ExpectedVersion, Undoable, Source, GateOverride, ClientID}` is **extended by F04-U31** with `Origin`, `ChainID`, `Depth`, `ChainRules`, `IdempotencyKey`, `RespectGates`, `DryRun` (rule engine loop guard, section 8) | all issue actions; writes carry origin `rule` |
| authz (01) | `authz.Can(actor, atom, res)`; **request:** `authz.CanAs(p Principal, atom string, res Resource) Decision` with `Principal{Kind: "user"\|"role", ID uuid}`; `authz.SnapshotAtoms(p Principal) AtomSet` | permission ceiling (section 6.3) |
| config (03) | `config.Drafts.Get/Put/Discard(domain="rules", subject)`; `config.Versions.Publish(tx, domain, subject, snapshot)`, `List`, `Get`, `Restore` | draft/publish/versions |
| settings (03) | `rules.default_max_chain_depth` (5), `rules.max_delay_days` (30), `rules.leads_can_manage` (team, false) | engine/limits |
| entitlements/usage (06) | `entitlements.Get(ws, key) Value`; `usage.Add(ws, metric, dim, n)`; `usage.IncrTx(tx, ws, "rule_evaluations", dim, n) (newValue int64)`; period boundaries | quotas |
| notifications (H1) | `notify.Send(ctx, n NotificationIn)`; types `rule_notice`, `system_notice` | `notify` action, owner alerts |
| chat (F20) | `chat.Poster.Post(ctx, ChatPost) (messageID string, error)`; `chat.Targets.Resolve(ctx, ws, ref) (Target, error)` (honours `bound_security_level_ids`, `audience`) | `notify` channels slack/teams, channel routes |
| macros (05) | `macros.Run(ctx, actor, macroID, issueID, o WriteOpts)` | `run_macro` |
| outbound HTTP (06) | `egress.Client` (SSRF guard, no private ranges, 5 s timeout, 256 KB response cap) | `webhook.call` |
| platform jobs/scheduler (06) | `jobs.Enqueue`, sweeps `tick-rule-delays`, `tick-rule-schedules` (events.md 6), `partition_registry` | delays, schedules, purge |
| idempotency (06) | `idempotency.Claim(ctx, scope, key, ttl) (first bool)` | incoming webhook, action replay |

### 2.2 Provided

```go
// internal/rules/api.go: the module's public surface (other modules import only this file)
package rules

type Engine interface {
    // Called by consumer events-rules. One call per event; evaluates every eligible rule (section 8.2).
    Evaluate(ctx context.Context, tx pgx.Tx, ev events.Envelope) error
    // Called by sweep tick-rule-delays for one claimed delay row.
    ResumeDelay(ctx context.Context, delayID uuid.UUID) error
    // Called by sweep tick-rule-schedules for one claimed schedule row.
    FireSchedule(ctx context.Context, ruleID uuid.UUID, fireAt time.Time) error
}

type Service interface { // used by HTTP handlers, templates, blueprint seeders
    Create(ctx, actor Actor, in RuleCreate) (Rule, error)
    SaveDraft(ctx, actor Actor, id uuid.UUID, doc Definition, expectedVersion int) (Draft, ValidationResult, error)
    Validate(ctx, actor Actor, id uuid.UUID) (ValidationResult, error)
    Publish(ctx, actor Actor, id uuid.UUID, comment string, expectedVersion int) (Rule, error)
    Enable(ctx, actor Actor, id uuid.UUID, on bool) (Rule, error)
    Test(ctx, actor Actor, id uuid.UUID, in TestRequest) (TestResult, error)
    Explain(ctx, actor Actor, in ExplainRequest) (ExplainResult, error)
    Instantiate(ctx, actor Actor, templateKey string, params map[string]any) (Rule, error)
}

// For other domains
func MarkBroken(ctx context.Context, tx pgx.Tx, ref Ref) error          // field/status/label/... deleted -> pause_reason='broken_reference' (called by 02/03/05)
func SeedBlueprintRules(ctx context.Context, tx pgx.Tx, ws uuid.UUID, presets []string, vars map[string]uuid.UUID) error // AutomationSeeder hook (03)
func CompileChannelRoute(r ChannelRoute) (Definition, []ScopeItem, error) // F20 saves the result into the generated rules row
func MatchText(items []TextCondition, combine string, title, description string) (bool, []TextTrace) // shared by editor preview and engine
func RenderSmart(tpl string, sv SmartContext, sink Sink) (string, []Warning, error) // used by F20 message_template, notify, webhooks
```

Registries (code-level, versioned, see 8.4): `TriggerRegistry`, `ActionRegistry`, `NamespaceRegistry` (smart values). Loops (Phase 4) register extra triggers/actions into the same registries.

## 3. Data

All tables are owned by `data-model/06`; F18 defines none. Used:

| Table | 06 section | Use |
|---|---|---|
| `rules`, `rule_scope_items`, `rule_references`, `rule_schedules` | 3.1-3.4 | CRUD, dispatch, scope, broken-ref detection, schedules |
| `rule_runs`, `rule_run_actions` (PART-M) | 3.5, 3.6 | history, explainer, trace |
| `rule_delays`, `rule_chain_visits`, `rule_stats_daily`, `rule_templates` | 3.7-3.10 | delay steps, loop guard, counters, template library |
| `incoming_webhook_endpoints`, `incoming_webhook_receipts` | 4.4, 4.5 | incoming webhook trigger |
| `channel_routes`, `channel_route_targets`, `channel_route_posts` | 7 | read by compile step (F20 writes) |
| `usage_counters` (`rule_evaluations`), `workspace_entitlement_overrides`, `plan_entitlements` | 13 | quotas, raised limits |
| `config_drafts`, `config_versions` (domain `rules`) | 03 3.32, 3.33 | draft/publish/restore |
| `outbox`, `consumer_inbox`, `jobs`, `idempotency_keys` | 5 | consumption, retries |
| `issue_events`, `issues`, `external_refs` | 02 | explainer source events, subject lookup |

### 3.1 Requests to other domains (new columns / indexes / checks)

| To | Item | Change | Reason |
|---|---|---|---|
| 06 | `rule_runs.status` check | add `running` (non-terminal, set at insert, replaced at finish; sweeper marks runs `running` for > 15 min as `error` code `run_abandoned`) | child rows (`rule_run_actions`) FK to the run, so the run row must exist before the first action |
| 06 | `rule_runs` index | `(workspace_id, subject_type, subject_id, created_at desc)` | "automations that touched this issue", explainer lookup |
| 06 | `rule_runs` index | `(workspace_id, rule_id, created_at desc, id desc) WHERE status IN ('error','partial','blocked_loop','blocked_limit')` | per-rule failures filter |
| 06 | `definition` schema | additive in `v:1`: filter leaf `{"$text": {...}}` (section 8.3) and `ConditionNode.label` (string, UI display) | channel routes and readable explainer |
| 06 | `rule_runs.is_dry_run` retention | dry-run rows deleted after 30 d by job `rules.purge_dry_runs` (catalog says 30 d; partitions keep 90) | retention mismatch |
| 01 | `authz.CanAs(Principal...)` | see 2.1 | run-as ceiling |
| 02 | event envelope | `chain_rules` and `chain_id/depth` copied by `issues.Service` from `WriteOpts` into `issue_events` and outbox | loop guard (06 request already open; restated) |

### 3.2 Migration ordering
F18 needs 06 migrations `0007` rules tables, `0011` webhooks (incoming endpoints), plus the requests above in a new 06 migration `0030_rules_f18_requests` (module-tagged `db/migrations/rules/`). Backend order: schema requests -> registries/validator -> evaluator -> consumers -> HTTP -> UI.

## 4. API contract

Base `/v1`. Conventions per `12-api-conventions.md`: keyset pagination (`first` default 50, max 250, `after`), `application/problem+json` errors, `X-Request-Id`, `Idempotency-Key` honoured 24 h on POST, `expected_version` on mutating PATCH/PUT/POST publish (mismatch `409 conflict` with current object). Rate-limit cost: list 1/object, GET single 5, validate 10, publish 20, test 50 (dry) / 100 (live), explain 20, preview 10.

Divergence from `ui/admin-automation.md` section 7: definition edits go to the **draft** resource (`PUT /rules/{id}/draft`); `PATCH /rules/{id}` edits only metadata (immediate, emits `rule.updated`). Rationale: drafts live in `config_drafts` (03).

Error codes specific to this module (all `422 validation_failed` unless stated; `extensions.code`):
`rules.limit_actions` (actions > `rules.actions_per_rule`), `rules.limit_rules` (409-style `402 entitlement_required` when `rules.per_workspace` reached, feature `rules.per_workspace`), `rules.delay_too_long`, `rules.unknown_namespace`, `rules.unknown_field`, `rules.reference_missing`, `rules.runas_exceeds_owner`, `rules.smart_value_internal_to_external`, `rules.trigger_filter_invalid`, `rules.depth_exceeded` (nested > 8), `rules.not_published` (enable without publish), `rules.paused` (enable while `plan_limit` pause), `rules.managed_read_only` (edit of generated kinds), `rules.test_requires_sample`, `rules.live_not_confirmed`, `rules.import_unresolved`. `gate_failed` can appear inside run results (action error), never as a response to rule endpoints.

Permission atoms per operation are in `x-permission`; entitlement `rules` on every path (`402 entitlement_required` otherwise); `x-entitlement` lists extra keys.

```yaml
# contract/rules.yaml
openapi: 3.1.0
info: { title: Draqen rules engine, version: 1.0.0 }
servers: [ { url: /v1 } ]
paths:
  /rules:
    get:
      operationId: listRules
      summary: List rules
      x-permission: rule.read
      x-entitlement: [rules]
      parameters:
        - { $ref: 'common.yaml#/components/parameters/First' }
        - { $ref: 'common.yaml#/components/parameters/After' }
        - { name: q, in: query, schema: { type: string, maxLength: 100 } }
        - { name: trigger_type, in: query, schema: { $ref: '#/components/schemas/TriggerType' } }
        - { name: owner_id, in: query, schema: { type: string, format: uuid } }
        - { name: status, in: query, description: enabled | disabled | paused | draft, schema: { type: string, enum: [enabled, disabled, paused, draft] } }
        - { name: kind, in: query, schema: { type: string, enum: [automation, channel_route, git_mapping, system] } }
        - { name: scope_type, in: query, schema: { type: string, enum: [workspace, team, project, issue_type] } }
        - { name: scope_id, in: query, schema: { type: string, format: uuid } }
        - { name: last_run_status, in: query, schema: { $ref: '#/components/schemas/RunStatus' } }
        - { name: order_by, in: query, schema: { type: string, enum: [sort_key, name, last_run_at, updated_at], default: sort_key } }
        - { name: is_template, in: query, schema: { type: boolean, default: false } }
      responses:
        '200': { description: Page, content: { application/json: { schema: { $ref: '#/components/schemas/RulePage' } } } }
        '402': { $ref: 'common.yaml#/components/responses/EntitlementRequired' }
        '403': { $ref: 'common.yaml#/components/responses/Forbidden' }
    post:
      operationId: createRule
      summary: Create a rule (disabled, unpublished, with a draft)
      x-permission: rule.create (or rule.manage.team for team/project scope)
      x-idempotent: true
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/RuleCreate' } } }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '402': { $ref: 'common.yaml#/components/responses/EntitlementRequired' }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
  /rules/{id}:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: getRule
      x-permission: rule.read
      responses:
        '200': { description: Rule with published definition, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '404': { $ref: 'common.yaml#/components/responses/NotFound' }
    patch:
      operationId: updateRuleMetadata
      summary: Metadata only (name, description, owner, scope, run-as, limits, stop flag). Emits rule.updated.
      x-permission: rule.edit (own_only when conditional) or rule.manage.team; run_as=system needs rule.runas.system; run_as owner/role needs rule.runas.restricted
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/RuleMetadataPatch' } } }
      responses:
        '200': { description: Updated, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '409': { $ref: 'common.yaml#/components/responses/Conflict' }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
    delete:
      operationId: deleteRule
      summary: Soft delete (purged after 30 days); cancels pending delays
      x-permission: rule.delete
      responses:
        '204': { description: Deleted }
  /rules/{id}/draft:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: getRuleDraft
      x-permission: rule.edit
      responses:
        '200': { description: Draft (created from published on first read), content: { application/json: { schema: { $ref: '#/components/schemas/DraftEnvelope' } } } }
    put:
      operationId: saveRuleDraft
      summary: Replace the draft definition; returns validation result (never fails on validation errors, only on shape)
      x-permission: rule.edit
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/DraftPut' } } }
      responses:
        '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/DraftEnvelope' } } } }
        '409': { $ref: 'common.yaml#/components/responses/Conflict' }
    delete:
      operationId: discardRuleDraft
      x-permission: rule.edit
      responses:
        '204': { description: Discarded }
  /rules/{id}/validate:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    post:
      operationId: validateRuleDraft
      x-permission: rule.edit
      responses:
        '200': { description: Result, content: { application/json: { schema: { $ref: '#/components/schemas/ValidationResult' } } } }
  /rules/{id}/publish:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    post:
      operationId: publishRule
      x-permission: rule.publish
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [expected_version], properties: { expected_version: { type: integer }, comment: { type: string, maxLength: 500 }, enable: { type: boolean, default: false } } } } }
      responses:
        '200': { description: Published, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '409': { $ref: 'common.yaml#/components/responses/Conflict' }
        '422': { description: Validation errors (publish blocked), content: { application/problem+json: { schema: { $ref: '#/components/schemas/ValidationProblem' } } } }
  /rules/{id}/enable:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    post:
      operationId: enableRule
      x-permission: rule.enable
      responses:
        '200': { description: Enabled; clears pause_reason consecutive_failures/owner_lost/broken_reference/admin after re-validation, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
  /rules/{id}/disable:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    post:
      operationId: disableRule
      x-permission: rule.enable
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { cancel_pending_delays: { type: boolean, default: true } } } } } }
      responses:
        '200': { description: Disabled, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
  /rules/{id}/versions:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: listRuleVersions
      x-permission: rule.read
      parameters: [ { $ref: 'common.yaml#/components/parameters/First' }, { $ref: 'common.yaml#/components/parameters/After' } ]
      responses:
        '200': { description: Versions (newest first) with diff summary, content: { application/json: { schema: { $ref: '#/components/schemas/VersionPage' } } } }
  /rules/{id}/versions/{version}/restore:
    parameters: [ { $ref: '#/components/parameters/RuleId' }, { name: version, in: path, required: true, schema: { type: integer, minimum: 1 } } ]
    post:
      operationId: restoreRuleVersion
      summary: Copies the version into a new published version (source=restore) and cancels delays whose step changed
      x-permission: rule.publish
      responses:
        '200': { description: Restored, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
  /rules/{id}/test:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    post:
      operationId: testRule
      summary: Dry run of the DRAFT (or published when no draft) against a sample issue or the last N matching events; live=true runs the PUBLISHED definition once for real
      x-permission: rule.test; live=true needs rule.test.live
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/TestRequest' } } }
      responses:
        '200': { description: Result, content: { application/json: { schema: { $ref: '#/components/schemas/TestResult' } } } }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
  /rules/{id}/runs:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: listRuleRuns
      x-permission: rule.run.read
      parameters:
        - { $ref: 'common.yaml#/components/parameters/First' }
        - { $ref: 'common.yaml#/components/parameters/After' }
        - { name: status, in: query, schema: { $ref: '#/components/schemas/RunStatus' } }
        - { name: subject_id, in: query, schema: { type: string, format: uuid } }
        - { name: from, in: query, schema: { type: string, format: date-time } }
        - { name: to, in: query, schema: { type: string, format: date-time } }
        - { name: include_dry_runs, in: query, schema: { type: boolean, default: false } }
      responses:
        '200': { description: Page, content: { application/json: { schema: { $ref: '#/components/schemas/RunPage' } } } }
  /rule-runs:
    get:
      operationId: listAllRuleRuns
      summary: Global history; from/to REQUIRED, window <= 31 days (partition pruning)
      x-permission: rule.run.read
      parameters:
        - { $ref: 'common.yaml#/components/parameters/First' }
        - { $ref: 'common.yaml#/components/parameters/After' }
        - { name: from, in: query, required: true, schema: { type: string, format: date-time } }
        - { name: to, in: query, required: true, schema: { type: string, format: date-time } }
        - { name: status, in: query, schema: { $ref: '#/components/schemas/RunStatus' } }
        - { name: rule_id, in: query, schema: { type: string, format: uuid } }
        - { name: subject_id, in: query, schema: { type: string, format: uuid } }
        - { name: trigger_event_id, in: query, schema: { type: string, format: uuid } }
        - { name: chain_id, in: query, schema: { type: string, format: uuid } }
      responses:
        '200': { description: Page, content: { application/json: { schema: { $ref: '#/components/schemas/RunPage' } } } }
  /rule-runs/{run_id}:
    parameters: [ { name: run_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    get:
      operationId: getRuleRun
      summary: Run with conditions trace and actions (before/after redacted for issues the viewer cannot read)
      x-permission: rule.run.read
      responses:
        '200': { description: Run, content: { application/json: { schema: { $ref: '#/components/schemas/RunDetail' } } } }
        '404': { $ref: 'common.yaml#/components/responses/NotFound' }
  /rule-runs/explain:
    post:
      operationId: explainRule
      summary: Why did / did not this rule run for this issue (free, not metered)
      x-permission: rule.run.read
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ExplainRequest' } } }
      responses:
        '200': { description: Verdict and ordered checks, content: { application/json: { schema: { $ref: '#/components/schemas/ExplainResult' } } } }
  /rules/{id}/delays:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: listRuleDelays
      x-permission: rule.run.read
      parameters: [ { $ref: 'common.yaml#/components/parameters/First' }, { $ref: 'common.yaml#/components/parameters/After' }, { name: state, in: query, schema: { type: string, enum: [pending, claimed, fired, canceled, expired, error] } } ]
      responses:
        '200': { description: Pending and recent delays, content: { application/json: { schema: { $ref: '#/components/schemas/DelayPage' } } } }
  /rule-delays/{delay_id}/cancel:
    parameters: [ { name: delay_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    post:
      operationId: cancelRuleDelay
      x-permission: rule.enable
      responses:
        '200': { description: Canceled (reason manual), content: { application/json: { schema: { $ref: '#/components/schemas/Delay' } } } }
  /rules/order:
    put:
      operationId: reorderRules
      summary: Set order and stop flags for all rules of one trigger_type
      x-permission: rule.order.manage
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [trigger_type, items], properties: { trigger_type: { $ref: '#/components/schemas/TriggerType' }, items: { type: array, maxItems: 500, items: { type: object, required: [id], properties: { id: { type: string, format: uuid }, stop_processing: { type: boolean } } } } } } } }
      responses:
        '200': { description: Order saved (emits rule.reordered), content: { application/json: { schema: { type: object, properties: { order: { type: array, items: { type: string, format: uuid } } } } } } }
  /rules/overlaps:
    get:
      operationId: ruleOverlaps
      summary: Overlap checker - rules with same trigger and intersecting scope that write the same field
      x-permission: rule.order.manage
      parameters: [ { name: trigger_type, in: query, schema: { $ref: '#/components/schemas/TriggerType' } }, { name: rule_id, in: query, schema: { type: string, format: uuid } } ]
      responses:
        '200': { description: Overlaps, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Overlap' } } } } } } }
  /rules/usage:
    get:
      operationId: ruleUsage
      x-permission: rule.usage.read
      responses:
        '200': { description: Meter, content: { application/json: { schema: { $ref: '#/components/schemas/Usage' } } } }
  /workspace/rule-limits:
    get:
      operationId: getRuleLimits
      x-permission: rule.usage.read
      responses:
        '200': { description: Effective limits, content: { application/json: { schema: { $ref: '#/components/schemas/RuleLimits' } } } }
    put:
      operationId: raiseRuleLimits
      summary: Raise actions-per-rule or rules-per-workspace above default; requires cost_ack=true; audited; entitlement rules.limits_raisable
      x-permission: rule.limit.raise
      x-entitlement: [rules.limits_raisable]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [cost_ack], properties: { actions_per_rule: { type: integer, minimum: 20, maximum: 200 }, rules_per_workspace: { type: integer, minimum: 500, maximum: 10000 }, cost_ack: { type: boolean, const: true } } } } }
      responses:
        '200': { description: Saved (emits plan_limit.override_set), content: { application/json: { schema: { $ref: '#/components/schemas/RuleLimits' } } } }
        '402': { $ref: 'common.yaml#/components/responses/EntitlementRequired' }
  /rule-templates:
    get:
      operationId: listRuleTemplates
      x-permission: rule.template.use
      parameters: [ { name: category, in: query, schema: { type: string, enum: [support, dev, hygiene, sla] } } ]
      responses:
        '200': { description: Instance templates plus workspace templates, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Template' } } } } } } }
  /rule-templates/{key}/instantiate:
    parameters: [ { name: key, in: path, required: true, schema: { type: string } } ]
    post:
      operationId: instantiateRuleTemplate
      x-permission: rule.template.use + rule.create
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, properties: { name: { type: string }, params: { type: object, additionalProperties: true }, scope: { $ref: '#/components/schemas/Scope' } } } } }
      responses:
        '201': { description: Rule created disabled with draft, content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
  /rules/{id}/export:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: exportRule
      x-permission: rule.template.use
      responses:
        '200': { description: Portable JSON (ids replaced by symbolic refs), content: { application/json: { schema: { $ref: '#/components/schemas/RuleExport' } } } }
  /rules/import:
    post:
      operationId: importRule
      summary: Creates a disabled rule with draft; unresolved symbolic refs returned (422 rules.import_unresolved with candidates) unless mapping supplied
      x-permission: rule.template.use + rule.create
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [export], properties: { export: { $ref: '#/components/schemas/RuleExport' }, mapping: { type: object, additionalProperties: { type: string, format: uuid } } } } } }
      responses:
        '201': { description: Imported (emits rule.imported), content: { application/json: { schema: { $ref: '#/components/schemas/RuleEnvelope' } } } }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
  /rules/registry:
    get:
      operationId: ruleRegistry
      summary: Triggers, actions and smart-value namespaces with JSON Schemas, labels i18n keys, entitlement flags (drives the builder)
      x-permission: rule.read
      responses:
        '200': { description: Registry, content: { application/json: { schema: { $ref: '#/components/schemas/Registry' } } } }
  /rules/smart-values/preview:
    post:
      operationId: previewSmartValues
      summary: Render a template against a sample issue/event; sink-aware escaping; no side effects
      x-permission: rule.test
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [template], properties: { template: { type: string, maxLength: 8192 }, issue_id: { type: string }, trigger_type: { $ref: '#/components/schemas/TriggerType' }, sample_trigger: { type: object, additionalProperties: true }, sink: { type: string, enum: [text, slack, html, json], default: text } } } } }
      responses:
        '200': { description: Rendered, content: { application/json: { schema: { type: object, properties: { output: { type: string }, warnings: { type: array, items: { $ref: '#/components/schemas/Warning' } } } } } } }
  /rules/{id}/incoming-webhook:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: getIncomingWebhook
      summary: Endpoint config (never the secret); url, secret_prefix, allow-list, mapping, last_received_at
      x-permission: rule.webhook_in.manage
      responses:
        '200': { description: Config, content: { application/json: { schema: { $ref: '#/components/schemas/IncomingWebhook' } } } }
        '404': { $ref: 'common.yaml#/components/responses/NotFound' }
    put:
      operationId: putIncomingWebhook
      summary: Create or update; on create returns the secret once
      x-permission: rule.webhook_in.manage
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/IncomingWebhookPut' } } }
      responses:
        '200': { description: Saved, content: { application/json: { schema: { $ref: '#/components/schemas/IncomingWebhook' } } } }
    delete:
      operationId: deleteIncomingWebhook
      x-permission: rule.webhook_in.manage
      responses:
        '204': { description: Deleted }
  /rules/{id}/incoming-webhook/rotate:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    post:
      operationId: rotateIncomingWebhookSecret
      summary: New secret returned once; previous secret valid for 24 h
      x-permission: rule.webhook_in.manage
      responses:
        '200': { description: Rotated, content: { application/json: { schema: { type: object, properties: { secret: { type: string }, previous_valid_until: { type: string, format: date-time } } } } } }
  /rules/{id}/incoming-webhook/receipts:
    parameters: [ { $ref: '#/components/parameters/RuleId' } ]
    get:
      operationId: listIncomingReceipts
      x-permission: rule.webhook_in.manage
      parameters: [ { $ref: 'common.yaml#/components/parameters/First' }, { $ref: 'common.yaml#/components/parameters/After' }, { name: status, in: query, schema: { type: string } } ]
      responses:
        '200': { description: Delivery log, content: { application/json: { schema: { $ref: '#/components/schemas/ReceiptPage' } } } }
  /webhooks/in/{rule_id}:
    parameters: [ { name: rule_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    post:
      operationId: receiveIncomingWebhook
      summary: Edge endpoint. Bearer secret (constant-time), optional IP allow-list, `Webhook-Id` idempotency (24 h), body <= max_body_bytes (default 256 KB), JSON only. Always 202 when accepted or duplicate.
      security: [ { incomingSecret: [] } ]
      x-permission: none (secret)
      x-rate-limit: per endpoint rate_limit_per_min (default 60)
      parameters: [ { name: Webhook-Id, in: header, schema: { type: string, maxLength: 128 } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, additionalProperties: true } } } }
      responses:
        '202': { description: Accepted or duplicate, content: { application/json: { schema: { type: object, properties: { accepted: { type: boolean }, duplicate: { type: boolean }, receipt_id: { type: string, format: uuid } } } } } }
        '401': { $ref: 'common.yaml#/components/responses/Unauthenticated' }
        '403': { description: IP not allowed, content: { application/problem+json: { schema: { $ref: 'common.yaml#/components/schemas/Problem' } } } }
        '413': { description: Body too large }
        '422': { $ref: 'common.yaml#/components/responses/ValidationFailed' }
        '429': { $ref: 'common.yaml#/components/responses/RateLimited' }
components:
  securitySchemes:
    incomingSecret: { type: http, scheme: bearer }
  parameters:
    RuleId: { name: id, in: path, required: true, schema: { type: string, format: uuid } }
  schemas:
    TriggerType: { type: string, enum: [issue_created, issue_updated, issue_status_changed, issue_field_changed, comment_added, schedule, sla_warning, sla_breached, git_pr_event, incoming_webhook] }
    RunStatus: { type: string, enum: [running, applied, partial, error, blocked_loop, blocked_limit, waiting, canceled, dry_run, skipped_no_match] }
    Scope:
      type: object
      properties:
        team_ids: { type: array, items: { type: string, format: uuid } }
        project_ids: { type: array, items: { type: string, format: uuid } }
        issue_type_ids: { type: array, items: { type: string, format: uuid } }
        actor_group_ids: { type: array, items: { type: string, format: uuid } }
    RunAs:
      type: object
      required: [type]
      properties:
        type: { type: string, enum: [system, owner, role] }
        role_id: { type: [string, 'null'], format: uuid }
    Definition:
      type: object
      required: [v, trigger, steps]
      properties:
        v: { type: integer, const: 1 }
        trigger: { $ref: '#/components/schemas/TriggerDef' }
        steps: { type: array, maxItems: 100, items: { $ref: '#/components/schemas/Node' } }
        layout: { type: [object, 'null'] }
    TriggerDef:
      type: object
      required: [type]
      properties:
        type: { $ref: '#/components/schemas/TriggerType' }
        filters: { type: object, description: filter AST over the trigger payload, additionalProperties: true }
        schedule: { $ref: '#/components/schemas/Schedule' }
    Schedule:
      type: object
      required: [kind]
      properties:
        kind: { type: string, enum: [cron, interval, relative_to_field] }
        cron: { type: string }
        timezone: { type: string, default: UTC }
        interval_s: { type: integer, minimum: 300 }
        relative: { type: object, properties: { field: { type: string }, offset: { type: string }, at: { type: string, pattern: '^[0-2][0-9]:[0-5][0-9]$' }, filter: { type: object, additionalProperties: true } } }
    Node:
      type: object
      required: [id, kind]
      properties:
        id: { type: string, pattern: '^[a-z][a-z0-9_]{0,31}$' }
        kind: { type: string, enum: [condition, if, action, delay] }
        label: { type: string, maxLength: 120 }
        filter: { type: object, additionalProperties: true }
        on_false: { type: string, enum: [stop, else] }
        then: { type: array, items: { $ref: '#/components/schemas/Node' } }
        else: { type: array, items: { $ref: '#/components/schemas/Node' } }
        type: { type: string, description: action registry key }
        params: { type: object, additionalProperties: true }
        on_error: { type: string, enum: [stop, continue], default: stop }
        run_as: { type: string, enum: [system, owner, role] }
        duration: { type: string, description: ISO-8601 duration, example: PT2H }
        recheck: { type: boolean, default: true }
    Rule:
      type: object
      required: [id, name, kind, trigger_type, is_enabled, owner_id, run_as, scope, version, has_draft, published_version_no, sort_key, created_at, updated_at]
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        description: { type: [string, 'null'] }
        kind: { type: string, enum: [automation, channel_route, git_mapping, system] }
        managed_by: { type: [object, 'null'], properties: { type: { type: string }, id: { type: string, format: uuid } } }
        trigger_type: { $ref: '#/components/schemas/TriggerType' }
        is_enabled: { type: boolean }
        pause_reason: { type: [string, 'null'], enum: [plan_limit, consecutive_failures, owner_lost, broken_reference, admin, null] }
        owner_id: { type: string, format: uuid }
        run_as: { $ref: '#/components/schemas/RunAs' }
        scope: { $ref: '#/components/schemas/Scope' }
        stop_processing: { type: boolean }
        max_chain_depth: { type: [integer, 'null'], minimum: 1, maximum: 10 }
        allow_rule_origin_events: { type: boolean }
        auto_disable_after: { type: integer, minimum: 1, maximum: 100 }
        consecutive_failures: { type: integer }
        debug_until: { type: [string, 'null'], format: date-time }
        step_count: { type: integer }
        action_count: { type: integer }
        has_draft: { type: boolean }
        published_version_no: { type: integer }
        last_run_at: { type: [string, 'null'], format: date-time }
        last_run_status: { type: [string, 'null'], $ref: '#/components/schemas/RunStatus' }
        stats_30d: { type: object, properties: { runs: { type: integer }, errors: { type: integer }, blocked: { type: integer } } }
        sort_key: { type: string }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
        archived_at: { type: [string, 'null'], format: date-time }
    RuleEnvelope:
      type: object
      required: [rule]
      properties:
        rule: { $ref: '#/components/schemas/Rule' }
        definition: { $ref: '#/components/schemas/Definition' }
        last_sync_id: { type: integer }
    RulePage:
      type: object
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/Rule' } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
        banner: { type: [object, 'null'], description: plan-limit banner, properties: { reason: { type: string }, since: { type: string, format: date-time }, events_not_evaluated: { type: integer } } }
    RuleCreate:
      type: object
      required: [name, definition]
      properties:
        name: { type: string, minLength: 1, maxLength: 120 }
        description: { type: string }
        definition: { $ref: '#/components/schemas/Definition' }
        scope: { $ref: '#/components/schemas/Scope' }
        run_as: { $ref: '#/components/schemas/RunAs' }
        owner_id: { type: string, format: uuid, description: default the caller }
        template_key: { type: string }
    RuleMetadataPatch:
      type: object
      properties:
        expected_version: { type: integer }
        name: { type: string }
        description: { type: [string, 'null'] }
        owner_id: { type: string, format: uuid }
        scope: { $ref: '#/components/schemas/Scope' }
        run_as: { $ref: '#/components/schemas/RunAs' }
        stop_processing: { type: boolean }
        max_chain_depth: { type: [integer, 'null'] }
        allow_rule_origin_events: { type: boolean }
        auto_disable_after: { type: integer }
        debug_until: { type: [string, 'null'], format: date-time }
      required: [expected_version]
    DraftPut:
      type: object
      required: [definition, expected_version]
      properties:
        definition: { $ref: '#/components/schemas/Definition' }
        expected_version: { type: integer, description: draft version }
    DraftEnvelope:
      type: object
      properties:
        definition: { $ref: '#/components/schemas/Definition' }
        version: { type: integer }
        base_version: { type: integer }
        validation: { $ref: '#/components/schemas/ValidationResult' }
        updated_at: { type: string, format: date-time }
    ValidationResult:
      type: object
      required: [ok, errors, warnings]
      properties:
        ok: { type: boolean }
        errors: { type: array, items: { $ref: '#/components/schemas/ValidationIssue' } }
        warnings: { type: array, items: { $ref: '#/components/schemas/ValidationIssue' } }
        stats: { type: object, properties: { actions: { type: integer }, steps: { type: integer }, max_delay_s: { type: integer } } }
    ValidationIssue:
      type: object
      required: [code, path]
      properties:
        code: { type: string }
        path: { type: string, description: JSON pointer into definition }
        message_key: { type: string }
        params: { type: object, additionalProperties: true }
    ValidationProblem:
      allOf:
        - { $ref: 'common.yaml#/components/schemas/Problem' }
        - { type: object, properties: { validation: { $ref: '#/components/schemas/ValidationResult' } } }
    TestRequest:
      type: object
      properties:
        mode: { type: string, enum: [sample_issue, last_events], default: sample_issue }
        issue_id: { type: string }
        trigger_sample: { type: object, additionalProperties: true, description: synthetic trigger payload when no real event fits }
        last_n: { type: integer, minimum: 1, maximum: 20, default: 10 }
        live: { type: boolean, default: false }
        confirm: { type: boolean, description: must be true when live }
    TestResult:
      type: object
      properties:
        results: { type: array, items: { $ref: '#/components/schemas/RunDetail' } }
        live: { type: boolean }
        counted: { type: boolean }
    RunSummary:
      type: object
      required: [id, rule_id, status, created_at]
      properties:
        id: { type: string, format: uuid }
        rule_id: { type: string, format: uuid }
        rule_name: { type: string }
        rule_version_no: { type: integer }
        trigger_type: { $ref: '#/components/schemas/TriggerType' }
        trigger_event_id: { type: [string, 'null'], format: uuid }
        subject: { type: [object, 'null'], properties: { type: { type: string }, id: { type: string }, key: { type: string }, title: { type: string } } }
        chain_id: { type: string, format: uuid }
        chain_depth: { type: integer }
        status: { $ref: '#/components/schemas/RunStatus' }
        skip_reason: { type: [string, 'null'] }
        is_dry_run: { type: boolean }
        duration_ms: { type: [integer, 'null'] }
        error_code: { type: [string, 'null'] }
        error_message: { type: [string, 'null'] }
        created_at: { type: string, format: date-time }
        finished_at: { type: [string, 'null'], format: date-time }
    RunDetail:
      allOf:
        - { $ref: '#/components/schemas/RunSummary' }
        - type: object
          properties:
            conditions_trace: { type: object, properties: { v: { type: integer }, nodes: { type: array, items: { type: object, properties: { id: { type: string }, kind: { type: string }, result: { type: boolean }, reason: { type: string } } } } } }
            actions: { type: array, items: { $ref: '#/components/schemas/RunAction' } }
            caused_by: { type: [object, 'null'], properties: { type: { type: string }, id: { type: string } } }
            parent_run_id: { type: [string, 'null'], format: uuid }
    RunAction:
      type: object
      properties:
        seq: { type: integer }
        step_id: { type: string }
        action_type: { type: string }
        target: { type: [object, 'null'], properties: { type: { type: string }, id: { type: string } } }
        status: { type: string, enum: [applied, skipped, error, simulated] }
        before: { type: [object, 'null'], additionalProperties: true }
        after: { type: [object, 'null'], additionalProperties: true }
        result: { type: [object, 'null'], additionalProperties: true }
        error_code: { type: [string, 'null'] }
        error_message: { type: [string, 'null'] }
        redacted: { type: boolean, description: true when viewer cannot read the target issue }
        duration_ms: { type: [integer, 'null'] }
    RunPage:
      type: object
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/RunSummary' } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
    ExplainRequest:
      type: object
      required: [rule_id]
      properties:
        rule_id: { type: string, format: uuid }
        issue_id: { type: string, description: uuid or identifier }
        event_id: { type: string, format: uuid }
        at: { type: string, format: date-time, description: with issue_id picks the nearest retained event of the rule's trigger type }
    ExplainResult:
      type: object
      required: [verdict, checks]
      properties:
        verdict: { type: string, enum: [ran, did_not_match, blocked, not_eligible, no_event_found] }
        run_id: { type: [string, 'null'], format: uuid }
        approximated: { type: boolean, description: re-evaluated against current state because no run row exists }
        checks:
          type: array
          items:
            type: object
            required: [code, ok]
            properties:
              code: { type: string, enum: [rule_exists, rule_enabled, rule_not_paused, plan_quota, trigger_type, scope_team, scope_project, scope_issue_type, scope_actor_group, trigger_filter, origin_guard, depth_guard, reentry_guard, condition, security_visibility, delay_pending, action_result] }
              ok: { type: boolean }
              step_id: { type: [string, 'null'] }
              message_key: { type: string }
              params: { type: object, additionalProperties: true }
    DelayPage:
      type: object
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/Delay' } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
    Delay:
      type: object
      properties:
        id: { type: string, format: uuid }
        rule_id: { type: string, format: uuid }
        run_id: { type: string, format: uuid }
        step_id: { type: string }
        subject: { type: object, properties: { type: { type: string }, id: { type: string }, key: { type: string } } }
        resume_at: { type: string, format: date-time }
        state: { type: string }
        cancel_reason: { type: [string, 'null'] }
    Overlap:
      type: object
      properties:
        rule_ids: { type: array, items: { type: string, format: uuid } }
        trigger_type: { $ref: '#/components/schemas/TriggerType' }
        fields: { type: array, items: { type: string } }
        severity: { type: string, enum: [info, conflict] }
    Usage:
      type: object
      required: [period_start, period_end, used, limit]
      properties:
        period_start: { type: string, format: date }
        period_end: { type: string, format: date }
        used: { type: integer }
        limit: { type: [integer, 'null'], description: null = unlimited }
        pct: { type: [number, 'null'] }
        state: { type: string, enum: [ok, warning_80, warning_95, paused] }
        projected_exhaustion: { type: [string, 'null'], format: date }
        top_rules: { type: array, items: { type: object, properties: { rule_id: { type: string, format: uuid }, name: { type: string }, evaluations: { type: integer } } } }
        blocked_since: { type: [string, 'null'], format: date-time }
        events_not_evaluated: { type: integer }
    RuleLimits:
      type: object
      properties:
        actions_per_rule: { type: object, properties: { default: { type: integer }, effective: { type: integer } } }
        rules_per_workspace: { type: object, properties: { default: { type: integer }, effective: { type: integer }, used: { type: integer } } }
        max_delay_days: { type: object, properties: { plan_cap: { type: integer }, workspace: { type: integer } } }
        limits_raisable: { type: boolean }
    Template:
      type: object
      properties:
        key: { type: string }
        name: { type: string }
        description: { type: string }
        category: { type: string }
        min_plan: { type: string }
        params_schema: { type: [object, 'null'], additionalProperties: true }
        source: { type: string, enum: [instance, workspace] }
        definition: { $ref: '#/components/schemas/Definition' }
    RuleExport:
      type: object
      required: [format, v, name, definition]
      properties:
        format: { type: string, const: draqen.rule }
        v: { type: integer, const: 1 }
        name: { type: string }
        description: { type: string }
        definition: { $ref: '#/components/schemas/Definition' }
        refs: { type: array, items: { type: object, properties: { token: { type: string }, type: { type: string }, name: { type: string } } } }
    Warning:
      type: object
      properties:
        code: { type: string }
        path: { type: string }
    Registry:
      type: object
      properties:
        triggers: { type: array, items: { type: object, additionalProperties: true } }
        actions: { type: array, items: { type: object, additionalProperties: true } }
        namespaces: { type: array, items: { type: object, additionalProperties: true } }
        filters: { type: array, items: { type: string }, description: smart-value filter names }
    IncomingWebhook:
      type: object
      properties:
        url: { type: string }
        secret_prefix: { type: string }
        secret: { type: [string, 'null'], description: only on first create }
        ip_allowlist: { type: array, items: { type: string } }
        payload_mapping: { type: object, additionalProperties: true }
        is_enabled: { type: boolean }
        rate_limit_per_min: { type: integer }
        max_body_bytes: { type: integer }
        last_received_at: { type: [string, 'null'], format: date-time }
    IncomingWebhookPut:
      type: object
      properties:
        ip_allowlist: { type: array, maxItems: 50, items: { type: string } }
        payload_mapping: { type: object, additionalProperties: true }
        is_enabled: { type: boolean }
        rate_limit_per_min: { type: integer, minimum: 1, maximum: 600 }
        max_body_bytes: { type: integer, maximum: 1048576 }
    ReceiptPage:
      type: object
      properties:
        nodes: { type: array, items: { type: object, properties: { id: { type: string, format: uuid }, webhook_id: { type: [string, 'null'] }, status: { type: string }, http_status: { type: integer }, source_ip: { type: [string, 'null'] }, run_id: { type: [string, 'null'], format: uuid }, created_at: { type: string, format: date-time } } } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
    VersionPage:
      type: object
      properties:
        nodes: { type: array, items: { type: object, properties: { version: { type: integer }, source: { type: string }, comment: { type: [string, 'null'] }, diff_summary: { type: object, properties: { steps_added: { type: integer }, steps_removed: { type: integer }, steps_changed: { type: integer } } }, published_by_id: { type: object, additionalProperties: true }, published_at: { type: string, format: date-time } } } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
```

## 5. Events, notifications, webhooks, realtime

All names exist in `catalogs/events.md`; no additions (no addendum files needed).

**Consumed (feed triggers, 4.3 of the catalogue):** `issue.created`; `issue.updated`, `issue.moved`, `issue_relation.created`, `attachment.created`, `git_link.created`, `issue.triage_accepted`; `issue.status_changed`, `issue.completed`, `issue.canceled`, `issue.reopened`, `issue.triage_declined`, `issue.duplicate_marked`; the field-change family (`issue.priority_changed`, `issue.assignee_added/removed`, `issue.label_added/removed`, ... `issue.reporter_changed`, `worklog.created`); `comment.created`; `rule_schedule.fired`, `rule_delay.fired`; `issue_sla.at_risk`, `issue_sla.escalation_triggered`, `issue_sla.breached`; `git_pr.opened|ready_for_review|review_submitted|checks_changed|merged|closed|reopened`; `webhook_in.received` (status accepted). Never consumed: `rule*`, `notification.*`, `webhook*`, `email_message.*`, `export_*` (catalogue 1.6).

**Emitted by F18:** `rule.created`, `rule.updated`, `rule.published`, `rule.version_restored`, `rule.enabled`, `rule.disabled`, `rule.auto_disabled`, `rule.invalidated`, `rule.reordered`, `rule.deleted`, `rule.imported`, `rule_run.completed`, `rule_run.failed`, `rule_run.skipped`, `rule_run.dry_run_completed`, `rule_schedule.fired`, `rule_delay.scheduled`, `rule_delay.fired`, `rule_delay.canceled`, `rule_endpoint.created`, `rule_endpoint.secret_rotated`, `rule_endpoint.deleted`, `webhook_in.received` (edge), `usage.limit_warning` (80 % and 95 %), `usage.limit_reached`, `usage.limit_cleared`, `plan_limit.override_set`. Writes by actions emit the normal domain events (`issue.updated`, `comment.created`, ...) with `origin = {type: rule, ref_id: rule_id}`, `chain_id`, `depth+1`, `chain_rules + [rule_id]`.

**Payload deltas:** none. `rule_run.completed.matched=false` is emitted only for persisted no-match runs (`debug_until` or dry run, D-auto-3).

**Notifications:** `rule_notice` to owner on `rule_run.failed`, `rule.auto_disabled`, `rule.invalidated`, `rule.updated` by another actor, `chat_message.failed` (F20), and for the `notify` action; `system_notice` to Owners/Admins on `usage.limit_*`.

**Webhooks (outbound):** resource `RuleRun/create` from `rule_run.completed|failed` (never dry runs, never restricted-level subjects without `include_restricted`).

**Realtime (SSE, admin only, ws channel):** `Rule`, `RuleRun` invalidations `{type,id,sync_id}`; `usage.*` triggers refetch of the usage meter.

## 6. Permissions and visibility

### 6.1 Atoms (existing)
`rule.read`, `rule.create`, `rule.edit`, `rule.delete`, `rule.publish`, `rule.enable`, `rule.test`, `rule.test.live`, `rule.run.read`, `rule.usage.read`, `rule.template.use`, `rule.order.manage`, `rule.runas.system`, `rule.runas.restricted`, `rule.limit.raise`, `rule.webhook_in.manage`, `rule.manage.team` (06 addendum; effective only while team setting `rules.leads_can_manage` is true), `channel_route.manage`, `integration.chat.use`. Entitlements: `rules`, `rules.runs_per_month`, `rules.actions_per_rule`, `rules.per_workspace`, `rules.max_delay_days`, `rules.limits_raisable`, `chat_integrations`, `integrations_git` (git triggers). **No new atoms.** Internal members only; customers/guests never see rules or runs. Audit: create/edit/delete/publish/enable `log`; run-as system, limit raise, incoming webhook `security`.

### 6.2 Scope of the atoms
Admin/Owner: workspace scope. Leads with `rule.manage.team`: only rules whose every `rule_scope_items` entry is a team they lead (or its projects) and never `run_as=system`, never workspace scope. `own_only` conditions on edit/delete/publish/enable/test: owner or admin. `rule.read` lists only rules the actor may read: team-scoped rules are visible to team members' leads/admins; workspace rules to anyone with the atom.

### 6.3 Run-as and permission ceiling
| `run_as` | Principal for authz | Ceiling |
|---|---|---|
| `system` (default) | actor `{type: rule, id}`; no user ceiling | tenant boundary and engine guards only; requires `rule.runas.system` to set; leads can never |
| `owner` | `Principal{user, owner_id}` | `Can(owner, atom, res)` evaluated **per action at run time**; atoms must also be held by the owner at publish |
| `role` | `Principal{role, run_as_role_id}` | atoms of that role, intersected with the owner's atoms at publish; per action at run time |

Each action declares `RequiredAtoms(params) []Atom` (e.g. `issue.set_fields` -> `issue.update`, `field.<key>.edit` per field, `issue.transition` + `workflow.transition.<from>.<to>` for status, `label.assign`; `issue.comment.add` -> `comment.create.internal|external`; `issue.create` -> `issue.create`; `run_macro` -> `macro.run`; `notify`/`webhook.call` -> none, but `webhook.call` needs `rule.runas.system` when `run_as=system` is not set and the URL host is not on the workspace egress allow-list when one exists). At publish: for `owner`/`role`, every required atom must be allowed for the principal at the scope of the rule (`rules.runas_exceeds_owner` listing atoms). At run time a denied atom fails the action with `permission_lost`; the second consecutive `permission_lost` pauses the rule (`owner_lost`) and emits `rule.invalidated reason=permission_lost`. The history always attributes writes to the rule (`actor_type=rule`), with `on_behalf_of` = principal in `origin.meta` for audit.

### 6.4 Visibility and security levels
- Run history rows are visible with `rule.run.read`. `before/after` and subject title are **redacted** (`redacted:true`) for issues the viewer cannot read (visibility predicate incl. security levels, team privacy).
- **Issues with a `security_level_id`** are processed (rules run as system), but: `notify` recipients and chat targets are filtered by level membership (chat only to targets whose `bound_security_level_ids` contains the level and `audience=internal`); `webhook.call` payload for a restricted issue is blocked unless the rule's `webhook.call` has `allow_restricted: true` set by someone with `security.level.read` for that level (audited); smart values never render restricted-issue fields into an action whose subject differs from the trigger issue (cascade targets are re-checked).
- **Customer visibility:** `comment.create.external`, emails to customers and `audience=external` channels may only contain smart values whose taint is `customer_safe` (publish check, 8.5). Internal comments are never exposed through `trigger.comment.body` into external sinks.
- Cross-tenant: every query runs in `draqen_app` with `app.workspace_id`; the sweeps use `draqen_system` and re-enter tenant context per claimed row.

## 7. Business rules and edge cases

| # | Rule (testable) |
|---|---|
| RULE-1 | Rules run only after commit from the outbox consumer `events-rules`, serial per issue (`scope.issue_id`), re-reading **current** issue state under the per-issue lock before evaluating conditions. They never run inside the originating transaction. |
| RULE-2 | One evaluation per rule per event; an event mapped to several triggers (e.g. `issue.status_changed` -> `issue_status_changed` only; `issue.updated` -> `issue_updated`) is dispatched per trigger type the rule declares, once. Several events of one transaction (`issue.updated` + `issue.priority_changed`) feed different trigger types; a rule with trigger `issue_updated` evaluates **once per issue per transaction** (dedupe by `(rule_id, issue_id, tx_id)`). |
| RULE-3 | A rule is dispatched only if `is_enabled AND pause_reason IS NULL AND deleted_at IS NULL AND NOT is_template` and `published_version_no > 0`. |
| RULE-4 | Order: rules of one workspace and trigger run by `sort_key`. If a rule **applied** (reached its first action: statuses `applied`, `partial`, `waiting`) and `stop_processing=true`, the remaining rules for that event/trigger are not evaluated and **not counted**. Intended behaviour, so no `rule_run.skipped` row; the explainer reports check `rule_enabled` failed with param `stopped_by`. |
| RULE-5 | Scope: no `rule_scope_items` = workspace. Different `scope_type`s AND; ids of one type OR. `team`/`project`/`issue_type` are evaluated on the subject issue as of the event; `actor_group` on the actor who caused the event (humans/api keys; rule actors have no group). Non-issue subjects (schedule without subject, incoming webhook without subject) ignore issue-based scopes except `team`, `project` of the endpoint-resolved issue. |
| RULE-6 | Trigger filters and conditions are filter ASTs. Extended leaves: `changed: true`, `changed_from: v`, `changed_to: v` (read `updated_from` of the event), `age: {gt: "P7D"}` (relative to `now`, from `created_at` or `{field}`), `$text` (text conditions). Unknown field/operator = publish error `rules.unknown_field`; a field deleted later = `broken_reference`. |
| RULE-7 | `condition` node: false and `on_false=stop` ends the run as `skipped_no_match` (not persisted unless `debug_until`/dry run). `on_false=else` jumps to the nearest enclosing `if.else`, otherwise stops. `if` node evaluates `then` or `else`; nesting depth <= 8. |
| RULE-8 | Action errors: `on_error=stop` (default) ends the run `error` (previous actions stay applied; no rollback; run status `partial` when >= 1 action applied before the failure, else `error`); `continue` records the failed action and proceeds, final status `partial`. |
| RULE-9 | Limits (effective entitlements, raisable): actions per rule <= 20 (nodes of kind `action` incl. nested), rules per workspace <= 500 (templates and soft-deleted not counted), definition JSON <= 256 KB, smart-value template <= 8 KB, `webhook.call` <= 20 per run, `issue.create` <= 20 per run. Over limit: `rules.limit_actions` / `402 rules.limit_rules` with the raise hint when `rules.limits_raisable`. |
| RULE-10 | **Loop guard**: a rule evaluation is blocked (`blocked_loop`, `rule_run.skipped`, **not counted**) when `ev.depth >= coalesce(rule.max_chain_depth, setting rules.default_max_chain_depth)` (instance cap 10) -> `depth`; `rule_id ∈ ev.chain_rules` -> `reentry`; `ev.origin.type='rule' AND ev.origin.ref_id=rule_id` -> `origin`; `ev.actor.type='rule'` and `allow_rule_origin_events=false` -> `origin`; entity+changed-field-set already visited in the chain -> `cascade_cycle`. Blocked rows are persisted (status `blocked_loop`) but rate-limited to 1 row per `(rule_id, chain_id, reason)`. |
| RULE-11 | Writes by actions carry `chain_id`, `depth = trigger.depth + 1`, `chain_rules ∪ {rule_id}` and `origin={rule}`. Events with `actor.type = rule` never feed rules whose `allow_rule_origin_events=false`. Webhook delivery, notifications, run bookkeeping never retrigger. |
| RULE-12 | **Metering**: every evaluation of an enabled, published, non-paused rule whose `trigger_type` matches an event / schedule fire / incoming webhook counts exactly once in `usage_counters(metric='rule_evaluations')` (workspace dimension `''` and `rule:{id}`), matched or not, **in the same transaction as the `consumer_inbox` rows of the batch**. Free: dry runs/tests, gate checks, `blocked_loop`, delay resume re-checks, explainer, paused rules. A live test counts once. |
| RULE-13 | Quota (`rules.runs_per_month`, null = unlimited): the counter increment returns the new value; evaluations whose ordinal exceeds the limit are **not run** (`blocked_limit`, `skip_reason=limit_throttled`, counted in `rule_stats_daily.blocked_limit_count`, no per-event rows). The batch that crosses the limit enqueues job `rules.pause_for_limit` (pauses all automation rules with `pause_reason='plan_limit'`, emits `usage.limit_reached`, `rule.disabled by=system` per rule). 80 % and 95 % emit `usage.limit_warning` once per period. Roll-over or plan raise runs `rules.clear_limit_pause` (`usage.limit_cleared`, `rule.enabled by=system`). Gates never pause. Banner "N events not evaluated since T" is always shown. Nothing is silent. |
| RULE-14 | **Run-as**: see 6.3. A rule with `run_as=owner` whose owner is removed/suspended/loses `rule.publish` -> `owner_lost` pause + `rule.invalidated reason=owner_removed` + notification to admins (owner can't be notified). Re-assign owner (PATCH `owner_id`) re-validates and allows enable. |
| RULE-15 | **Publish** validates: schema (v1), registry keys, params JSON Schema, ids exist and are in scope (`rule_references`), smart values (namespace, field, taint), delay <= `min(workspace setting, entitlement rules.max_delay_days)`, actions <= limit, run-as ceiling, trigger/entitlement (git trigger needs `integrations_git`; `notify` slack/teams needs `chat_integrations`), no action targets a field the trigger-subject type cannot have. Publish is atomic: updates `rules.definition` (+hash, counts, `trigger_type`, `step_count`, `action_count`), rebuilds `rule_references` and `rule_schedules`, writes `config_versions`, clears the draft, emits `rule.published`, cancels pending delays whose step id/duration changed (`rule_delay.canceled reason=rule_changed`). A publish with equal `definition_hash` is a no-op (200, no event). |
| RULE-16 | Concurrency: draft saves use `expected_version` (409 with current draft); publish fails 409 if `base_version` != live version (rebase in UI); metadata PATCH uses `rules.version`. Two simultaneous enables are idempotent. |
| RULE-17 | Soft delete: sets `deleted_at`, disables, cancels pending delays (`rule_disabled`), keeps runs (logical ref). No undelete in v1 (D-F18-8); the UI shows a confirm dialog. Hard purge after 30 d. |
| RULE-18 | Generated kinds (`channel_route`, `git_mapping`, `system` with `managed_by_*`) are read-only in the editor (`rules.managed_read_only`); their toggle goes through the generator. Seeded blueprint rules (`kind=system`, no `managed_by`) are editable copies. |
| RULE-19 | **Delay**: reaching a `delay` node inserts `rule_delays` (state `pending`, `resume_at = now + duration`, context snapshot <= 16 KB, `resume_path`), sets the run `waiting`, emits `rule_delay.scheduled`. Duration must be <= effective max at schedule time, else the run fails `rules.delay_too_long`. Resume (sweep, 1-min granularity): if `recheck`, the ancestors' filters (all `condition` nodes before it and the `if` branch guards on its path) are re-evaluated on **current** state; false -> `canceled(condition_false)`; subject deleted/archived -> `canceled(issue_deleted)`; rule disabled/paused/deleted -> `canceled(rule_disabled)`; older than max -> `expired`. Resume uses the **published version that created it** unless `rule.published` canceled it. Resumed actions record into the original run (seq continues), final run status set at the end, `finished_at` updated. |
| RULE-20 | Delays do not count against the quota on resume; disabling a rule cancels pending delays by default (`cancel_pending_delays=true`); re-enabling does not resurrect them. Pending delays per rule <= 50,000 (guard: new delay refused with `delay_backlog_full` run error). |
| RULE-21 | **Schedule** triggers: `rule_schedules` row kept in sync on publish/enable/disable (`next_fire_at` null when not runnable). Min granularity 5 min; cron evaluated in rule `timezone` (DST: skipped hour fires at next valid minute, repeated hour fires once). A fire counts **one** evaluation; subject selection: `trigger.filters`/scope compiled to SQL with the owner-independent visibility plan of `system`; up to `schedule.max_subjects` (default 500, setting) issues per fire, ordered by `(updated_at, id)`, resumable by cursor in `rule_schedules.last_tick_at` + job cursor; remaining subjects processed by follow-up jobs (`rule_schedule.fired` with `window`); each subject creates its own run (idempotent run id from `(rule_id, fire_epoch_s, issue_id)`). A subject-less schedule (only `notify`/`webhook.call`) runs once. Relative triggers (`due_date -P1D at 09:00`) fire when `now` crossed `field + offset` in `(last_tick_at, now]` (window query, no per-issue rows). Missed fires (downtime) catch up at most 24 h of windows. |
| RULE-22 | **Incoming webhook**: endpoint per rule with `trigger_type=incoming_webhook`; Bearer secret (sha256 constant-time; previous secret valid 24 h after rotate), IP allow-list, `Webhook-Id` idempotency (`idempotency_keys` scope `inwh:<endpoint_id>`, duplicate -> 202 `duplicate:true`, no second run), body <= `max_body_bytes`, rate limit per endpoint; receipts logged; mapping JSONPath extracts `vars.*`; `subject.lookup` resolves an issue (by `external_ref`, key, id) or `on_missing: ignore|create_run_without_subject|fail`. Secret shown once; never in logs. |
| RULE-23 | **Smart values**: only whitelisted namespaces; unknown = publish error; missing value at runtime renders empty and adds a trace warning (never an exception) unless `| required` filter (then action error `smart_value_missing`). Typed passthrough for single-expression params. Output sink escaping is mandatory (8.5). Max 100 expressions per param, evaluation budget 50 ms per rule run in total, output <= 64 KB. No loops, no code execution, no network, no recursion (`{{` in resolved values is never re-evaluated). |
| RULE-24 | **Failures**: `rule_runs.status=error` increments `consecutive_failures`; `applied` resets to 0; `partial`, `skipped_no_match`, `blocked_*`, `waiting` leave it. At `auto_disable_after` (default 10) -> `pause_reason=consecutive_failures`, `rule.auto_disabled`, `rule_notice` to owner (and to admins if owner lost), badge in list. Enabling clears the counter and requires successful validation. Referenced entity deleted/archived -> `MarkBroken` -> pause `broken_reference` + `rule.invalidated`; list shows badge with the broken reference. |
| RULE-25 | **Test/dry run**: runs the **draft** (or published when no draft), loads real current data, executes `Simulate` of every action (computes `after`, renders smart values, resolves recipients, validates permissions and gates by dry-run `issues.Service.Patch(..., WriteOptions{DryRun:true})`), never writes domain data, never sends notifications/webhooks, **not counted**, status `dry_run`, rows kept 30 d. `last_events` replays the last N (<= 20) retained events of the trigger type matching scope against **current** issue state (flag `as_of_now`). Live (`live=true`, `confirm=true`, `rule.test.live`): runs the **published** definition once on one issue, counted once, `origin.meta.live_test=true`. |
| RULE-26 | **Explainer** is read-only and free. Given `(rule, issue|event)` it returns ordered checks (section 8.9). If a persisted run exists it returns that run's trace (`approximated=false`); otherwise it re-evaluates the retained event and the **published version at the event time** against the current state (`approximated=true`). Events older than retention (90 d) -> `no_event_found`. |
| RULE-27 | Channel routes (F20): `CompileChannelRoute` produces one rule `kind=channel_route` per route: if both events are selected the rule uses trigger `issue_updated` with trigger filter `{"$event":{"in":["created","updated"]}}`; `issue_created` alone otherwise). Steps: condition (`$text` combine ALL/ANY across items; values combined per `values_combine`; filter AST ANDed) -> `notify` action (channels slack/teams, targets from `channel_route_targets`, dedupe by ledger `channel_route_posts` per `dedupe_mode`, per-route `rate_limit_per_hour`, drops count as `blocked_limit` rows). Text matching runs on `title_text`/`description_text` of the current issue state; case-insensitive by default, Unicode NFKC-normalised, `whole_word` uses Unicode word boundaries. |
| RULE-28 | Rule `webhook.call`: HTTPS only (HTTP only with instance flag), SSRF guard at publish and at send, single attempt, 5 s timeout, 2xx = success, response status and first 2 KB stored in `rule_run_actions.result`; redirects not followed; headers: user-defined (names validated, no `Host`, no `Authorization` literal secrets beyond what the admin typed - stored as `*_enc` via `managed_secrets` reference `{{secret.NAME}}`; plain literals are allowed but flagged by a warning). |
| RULE-29 | Idempotency: run id = `uuidv5(rule_id, trigger_event_id)` (+ subject for schedule); redelivery re-enters the run, skips actions already recorded `applied`, and each action passes `IdempotencyKey = "rule:{run_id}:{step_id}"` to the domain service (`issue.create` returns the same issue on replay). |
| RULE-30 | Rule storage cap per workspace: pending delays, `rule_run_actions.before/after` 8 KB each (truncated flag), run `error_message` 2 KB. Run history retention 90 d (partition drop), dry runs 30 d, `rule_stats_daily` 400 d. |
| RULE-31 | Lead delegation: with `rules.leads_can_manage=true` a team lead can create/edit/publish/enable rules scoped **only** to their team (and its projects) via `rule.manage.team`, never system run-as, never workspace scope, never limit raise. Turning the setting off keeps rules; leads lose edit (admins keep). The toggle is shown per team on the automation page (audited by 03 `setting.updated`). |
| RULE-32 | Events with `origin.type in (import, sync)` never trigger rules (private bulk path emits with `suppress_rules=true`; the dispatcher also drops these origins, D-F18-10). The validator warns `sync_owned_field` when an action writes a field owned by a sync connector field set. |
| RULE-33 | Time-zone and `now`: `{{now}}` = ISO-8601 UTC of evaluation time; `| date:"...":tz` formats in workspace regional tz by default. |
| RULE-34 | i18n: rule names/descriptions are user text (not translated); template names/descriptions use `*_i18n`; all validation, explainer and error messages are i18n keys with params, never English strings from the server. |
| RULE-35 | Mass-event protection: a bulk operation (batch-update of 250 issues, import) produces events with `bulk_id`; the consumer evaluates each (counted) but batches action execution per rule in groups of 50 and obeys a per-workspace concurrency of 4 rule jobs; p95 queue lag target in 15. |


## 8. Backend design

### 8.1 Package layout (`internal/rules/`, files <= ~80 lines each)

```
internal/rules/
  api.go                    // public interfaces (section 2.2)
  model.go                  // Rule, Definition, Node structs, enums
  definition/
    schema.go               // JSON Schema v1 + decode
    node.go                 // Node types, walk, path helpers
    hash.go                 // canonical JSON + sha256
  registry/
    registry.go             // Register/Lookup for triggers, actions, namespaces
    triggers.go             // 10 trigger specs (events fed, filter schema, subject extractor)
    actions.go              // action registry bootstrap
  actions/
    setfields.go comment.go notify.go webhookcall.go issuecreate.go cascade.go labels.go macro.go
    action.go               // Action interface, ActionCtx, Result
  smart/
    lexer.go parser.go eval.go filters.go namespaces.go sink.go taint.go
  validate/
    validate.go refs.go runas.go limits.go smartvalues.go delays.go
  engine/
    consumer.go             // events-rules handler: Evaluate
    dispatch.go             // rule cache, trigger mapping, ordering
    guard.go                // loop guard
    quota.go                // metering + limit pause
    scope.go                // scope matching
    run.go                  // executor: walk nodes
    record.go               // rule_runs / rule_run_actions writers
    outcome.go              // failure counters, auto-disable, stats
    delays.go resume.go     // delay create/resume/cancel
    schedule.go             // FireSchedule, relative windows
    incoming.go             // incoming webhook -> event
    dryrun.go explain.go
  service/
    create.go draft.go publish.go enable.go order.go restore.go templates.go importexport.go usage.go limits.go overlaps.go
  http/
    rules_list.go rules_create.go rule_get.go rule_patch.go draft.go publish.go enable.go test.go runs.go explain.go delays.go order.go usage.go limits.go templates.go registry.go preview.go incoming.go inbound_edge.go
  store/
    rules.go runs.go delays.go schedules.go templates.go usage.go
  channelroute/compile.go textmatch.go
  seed/blueprint.go
  jobs/sweeps.go purge.go pause.go
```

### 8.2 Evaluate (consumer entry)

```go
func (e *engine) Evaluate(ctx, tx, ev Envelope) error {
  if ev.Type in neverFeedRules { return nil }                         // table-driven from catalogue 1.6
  if originDropped(ev.Origin.Type) { return nil }                     // import|sync (RULE-32)
  triggers := registry.TriggersForEvent(ev.Type)                      // 1..n trigger types
  subject := e.loadSubject(ctx, tx, ev)                               // issue under per-issue lock, current state
  cands := e.cache.Rules(ev.WS, triggers)                            // sorted by sort_key; 30 s cache + invalidation on rule.* events
  batch := newMeter()                                                 // per-batch counts: map[ruleID]int
  for _, r := range cands {
    if !eligible(r) { continue }                                      // RULE-3
    if gr := guard(r, ev); gr != nil { e.rec.Blocked(r, ev, gr); continue }   // free (RULE-10)
    allowed := e.quota.Reserve(tx, ev.WS, r.ID, batch)                // exact counter, same tx as consumer_inbox
    if !allowed { e.rec.BlockedLimit(r, ev); continue }
    res := e.runOne(ctx, r, ev, subject)                              // scope, trigger filters, steps
    if res.Applied && r.StopProcessing { break }                      // RULE-4
  }
  return e.quota.Flush(tx, batch)                                     // UPSERT usage_counters + rule_stats_daily
}
```

`quota.Reserve`: counters are accumulated in the batch map and flushed once per batch inside the transaction; to enforce the limit exactly, `Reserve` reads `used` (cached at batch start from `usage_counters` `FOR UPDATE` on the workspace row, so concurrent consumers serialise per workspace) plus the batch's pending count; `allowed = limit == nil || used + pending < limit`.

```sql
-- batch start (one row lock per workspace per batch; contention only across consumers of the same workspace)
SELECT value FROM usage_counters
 WHERE workspace_id=$1 AND metric='rule_evaluations' AND period_start=$2 AND dimension=''
 FOR UPDATE;
-- flush
INSERT INTO usage_counters(workspace_id, metric, period_start, dimension, value)
VALUES ($1,'rule_evaluations',$2,'',$3), ($1,'rule_evaluations',$2,'rule:'||$4,$5) ...
ON CONFLICT (workspace_id, metric, period_start, dimension)
DO UPDATE SET value = usage_counters.value + EXCLUDED.value;
```

`runOne`: build `ExecCtx{rule, version, ev, subject, chain, principal}`; `scope.Match`; `filterast.Eval(trigger.filters)`; insert `rule_runs` (`running`) and `rule_chain_visits (chain_id, rule_id) ON CONFLICT DO NOTHING` (no row returned -> `blocked_loop reentry`); walk steps (8.6); finish run.

Hot query (rule dispatch, cached):
```sql
SELECT id, definition, run_as_type, run_as_role_id, owner_id, max_chain_depth, allow_rule_origin_events,
       stop_processing, published_version_no, sort_key
FROM rules
WHERE workspace_id=$1 AND trigger_type = ANY($2) AND is_enabled AND pause_reason IS NULL
  AND deleted_at IS NULL AND NOT is_template
ORDER BY trigger_type, sort_key, id;          -- index idx_rules_dispatch (06 3.1); definition parsed once, cached per (rule_id, definition_hash)
```
Cache: in-process map `(ws) -> {rules by trigger, maxUpdatedAt}`; refreshed when the 30 s TTL expires or when a `rule.*` event for the ws arrives on the instance pub/sub (SSE fan-out bus); stale up to 30 s on other instances (documented; kill switch below bypasses cache).

### 8.3 Filter AST extensions (`engine/filterext`, registered into F12 evaluator)

| Leaf | Meaning | Source |
|---|---|---|
| `{"status":{"changed":true}}` | field appears in `updated_from` | event |
| `{"status":{"changed_from":{"category":{"eq":"started"}}}}` / `changed_to` | previous / new value matches nested filter | event + subject |
| `{"created_at":{"age":{"gt":"P7D"}}}` | `now - value > duration` | subject |
| `{"$text":{"combine":"all|any","items":[...]}}` | channel-route text conditions (`MatchText`) | subject `title_text`, `description_text` |
| `{"$event":{"in":["created","updated"]}}` | which event kind fed a combined trigger | event |

Pre-existing AST features (nested relations, `custom_fields.<key>`, relative dates) come from F12 unchanged.

### 8.4 Registries

```go
type TriggerSpec struct {
  Type        string          // issue_created ...
  Events      []string        // catalogue 4.3
  FilterSchema FieldSchema    // trigger payload fields (to/from status, comment.visibility, pr_event ...)
  SubjectType string
  Namespaces  []string        // extra smart-value namespaces ("trigger.comment", "trigger.git", "trigger.webhook", "trigger.sla")
  Entitlement string          // "" or "integrations_git"
}
type Action interface {
  Type() string
  ParamsSchema() jsonschema.Schema
  RequiredAtoms(p Params, ctx ValidateCtx) []Atom
  Refs(p Params) []Ref                     // for rule_references
  Validate(p Params, ctx ValidateCtx) []Issue
  Simulate(ctx ActionCtx, p Params) (Result, error)   // no side effects
  Execute(ctx ActionCtx, p Params) (Result, error)    // side effects through domain services only
}
type ActionCtx struct {
  Run RunCtx; Principal Principal; Actor Actor; Opts issues.WriteOpts; Smart smart.Context; StepID string
}
```
Triggers (ten, exact ids): `issue_created`, `issue_updated`, `issue_status_changed`, `issue_field_changed`, `comment_added`, `schedule`, `sla_warning`, `sla_breached`, `git_pr_event`, `incoming_webhook`. Trigger filters (from catalogue 4.3): team, type, source, project, `changed` field key, from/to status|category, `via`, field key + from/to, comment `visibility`/`author_member_type`/`source`, SLA `kind` + `pct_step`, git `pr_event`/repo/base branch, incoming endpoint.

Action params (JSON Schema summarised; all strings accept smart values):

| Action | Params |
|---|---|
| `issue.set_fields` | `status {id\|name\|category}`, `priority int 0-4 \| {lte_to: n}`, `assignee {id\|"unassigned"\|"{{...}}"\|{group_round_robin: group_id}}`, `labels {add:[],remove:[]}`, `fields {<key>: value}` (system + custom), `respect_gates bool=true`, `never_backwards bool=false`, `target: "trigger"\|"parent"\|"children"\|{issue: "{{...}}"}` default trigger |
| `issue.comment.add` | `visibility internal\|external`, `body` (markdown with smart values, converted to ADR-007 JSON), `author: "rule"\|"owner"` |
| `notify` | `to []` (user id, `role:<key>`, `group:<id>`, smart value, `team_lead`), `channels [inbox,email,slack,teams]`, `message`, `subject?`, `chat_targets [target ids]` (slack/teams), `link bool` |
| `webhook.call` | `url`, `method POST\|PUT\|PATCH\|GET`, `headers {}`, `body` (JSON template), `timeout_ms<=5000`, `allow_restricted bool` |
| `issue.create` | `kind issue\|sub_issue\|linked`, `team`, `type`, `title`, `description`, `fields`, `link_type`, `inherit [labels,project,customer]` |
| `issue.cascade` | `target parent\|children`, `set {...}` as `set_fields`, `when children_all: {category in [...]}` (e.g. `parent_done_when_children_done`) |
| `issue.label.add` / `.remove` | `labels [ids\|names]`, `create_if_missing false` |
| `run_macro` | `macro_id` |

### 8.5 Smart values

Grammar (EBNF):
```
template  = { text | escaped | expr } ;
escaped   = "\{{" ;                                  (* literal "{{" *)
expr      = "{{" ws path { ws "|" ws filter } ws "}}" ;
path      = ident { "." ident | "[" digits "]" } ;
filter    = ident [ ":" arg { ":" arg } ] ;
arg       = string | number | "true" | "false" ;
ident     = letter { letter | digit | "_" } ;
string    = '"' { char } '"' ;
```
Namespaces (`NamespaceRegistry`; each leaf has a type and a **taint**: `customer_safe` | `internal`):

| Namespace | Leaves |
|---|---|
| `issue.*` | `id key number title description_text status.{id,name,category} priority priority_name assignee.{id,name,email} assignees[] reporter.{id,name} team.{id,key,name} project.name labels[] labels_text type.name url created_at updated_at due_date estimate parent.{key,title} customer.{name,tier} custom.<field_key> roles.<role_field_key>.{id,name} sla.<kind>.{due_at,state}` (internal-tainted: `description_text` when comments internal, custom fields flagged hidden from customers, `roles.*`, `customer.tier`) |
| `trigger.*` | `event.type`, `comment.{body,visibility,author.name}` (body is internal-tainted unless trigger filter pins `visibility=external`), `from.*`/`to.*` for status/field changes, `git.pr.{url,title,number,repo,branch,base,state,author}`, `sla.{kind,pct,due_at}`, `webhook.body.<jsonpath>`, `schedule.{fired_at,window}` |
| `actor.*` | `name id type` (who caused the event) |
| `rule.*` | `name id owner.name run_id chain.depth` |
| `workspace.*` | `name url` |
| `now` | ISO-8601 UTC |
| `vars.*` | incoming-webhook mapped variables |
| `step.<id>.result.*` | prior action results (`issue.create` -> `issue.key`, `issue.id`, `url`; `webhook.call` -> `status`, `body`) |
| `param.*` | only in templates, replaced at instantiate |

Filters: `default:"x"`, `required`, `upper`, `lower`, `truncate:N`, `trim`, `join:"sep"`, `first`, `last`, `size`, `date:"fmt":"tz"` (Go layout names mapped from `YYYY-MM-DD HH:mm`), `plus_duration:"PT2H"`, `urlencode`, `json`, `slack_escape`, `html_escape`, `markdown_escape`.

Evaluation: `parse(template) -> []Part` cached by hash; `Eval(parts, ctx, sink)`: resolve each `path` against lazily loaded providers (`issue` provider loads relations only when referenced, one query each, memoised per run); apply filters; apply **sink escaping** (`text`, `slack` mrkdwn, `html`, `json` string, `markdown`) as the last step; the sink is declared by the action param (`notify` channel, `webhook.call.body` -> `json`, comment -> `markdown`). Typed passthrough: a param value that is exactly one `{{expr}}` without text or filters that change type keeps the native type (uuid, int, bool). Taint check at publish: for every param whose sink audience is external (external comment, email to a customer contact, `audience=external` channel), every referenced leaf must be `customer_safe`; else `rules.smart_value_internal_to_external`.

### 8.6 Executor

```go
func (x *executor) walk(nodes []Node, path string) (stop bool) {
  for i, n := range nodes {
    p := fmt.Sprintf("%s/%d", path, i)
    switch n.Kind {
    case Condition: ok, tr := x.eval(n.Filter); x.trace(n, ok, tr)
                    if !ok { if n.OnFalse == "else" && x.enclosingElse != nil { return x.walk(x.enclosingElse...) } ; return true }
    case If:        ok, tr := x.eval(n.Filter); x.trace(n, ok, tr)
                    branch := ifelse(ok, n.Then, n.Else); if x.walk(branch, p+"/"+branchName) { return true }
    case Action:    r := x.exec(n)         // authz ceiling, simulate vs execute, record row in same tx as effect
                    if r.Err != nil && n.OnError == "stop" { return true }
    case Delay:     x.scheduleDelay(n, p); return true       // run -> waiting
    }
  }
  return false
}
```
`exec`: render params (smart) -> `Principal` ceiling check against `RequiredAtoms` -> `Action.Execute` (calls domain service in its own transaction with `WriteOpts{Origin: rule, ChainID, Depth+1, ChainRules+rule, IdempotencyKey}`) -> insert `rule_run_actions` row in the same tx where the action is a local DB write. Gate failures (`gate_failed`) from `issues.Service` become action error `gate_failed` with the gate message in `error_message` (and visible in history).

Run finalisation: status from action results (RULE-8), `duration_ms`, `rule_stats_daily` increment (batched), `rules.last_run_*` update (coalesced: at most 1 update per rule per 5 s), failure counters (`outcome.go`), `rule_run.completed|failed` emitted via outbox in the same tx.

### 8.7 Delays

```sql
INSERT INTO rule_delays(id, workspace_id, rule_id, rule_version_no, run_id, run_created_at, step_id, resume_path,
  subject_type, subject_id, trigger_event_id, context, chain_id, chain_depth, recheck, resume_at, state)
VALUES (...,'pending') ON CONFLICT (run_id, step_id) DO NOTHING;      -- idempotent on retries

-- sweep tick-rule-delays (SYS), every minute, batch 200, lease 5 min
UPDATE rule_delays SET state='claimed', claimed_by=$1, claimed_until=now()+interval '5 minutes'
WHERE id IN (SELECT id FROM rule_delays WHERE state='pending' AND resume_at <= now()
             OR (state='claimed' AND claimed_until < now())
             ORDER BY resume_at LIMIT 200 FOR UPDATE SKIP LOCKED) RETURNING id, workspace_id;
```
Each claimed id becomes a job `rules.resume_delay` -> `Engine.ResumeDelay` (per-issue serial queue). Resume steps: reload rule version (`config_versions`), load subject, re-run ancestor guards (path from `resume_path`), `rule_delay.fired{condition_still_true}`, continue `walk` from `resume_path`, append actions to the original run. Cancel hooks: `issue.deleted|archived` events cancel by `(subject_id) WHERE state='pending'`; `rule.disabled|deleted|published` cancel by rule.

### 8.8 Schedules

`tick-rule-schedules` claims `rule_schedules` rows with `next_fire_at <= now()` (`FOR UPDATE SKIP LOCKED`, lease), computes the next fire (`robfig/cron/v3` parser with the stored tz; `interval`: `next = fire + interval`; `relative`: next tick = now + 5 min with window `(last_tick_at, now]`), emits `rule_schedule.fired` (IK `rule_schedule.fired:{rule_id}:{fire_epoch_s}`) and jobs `rules.fire_schedule`. Relative window query example (due soon):
```sql
SELECT i.id FROM issues i
WHERE i.workspace_id=$1 AND i.deleted_at IS NULL
  AND (i.due_date + $offset::interval + $at::time) AT TIME ZONE $tz > $from
  AND (i.due_date + $offset::interval + $at::time) AT TIME ZONE $tz <= $to
  AND <compiled filter AST + scope + visibility(system)>
ORDER BY i.due_date, i.id LIMIT $max;       -- relies on index issues(workspace_id, due_date) WHERE due_date IS NOT NULL (02)
```
Stale-style filters (`updated_at age > P7D`) use `(workspace_id, updated_at, id)` keyset; the 500-subject cap + cursor keeps each tick bounded; scans report `window_truncated` to the run.

### 8.9 Explainer (`explain.go`)

```
explain(rule, issue|event, at):
  r = rules.get(rule); if deleted -> check rule_exists=false
  ev = event_id ? load : nearestEvent(issue, r.trigger_types, at)    // issue_events / outbox (90 d)
  if ev == nil -> verdict no_event_found
  run = rule_runs by (rule_id, trigger_event_id)                     // index (workspace_id, trigger_event_id)
  if run != nil -> return run.trace + status/skip_reason mapped to checks (approximated=false)
  version = config_versions at ev.occurred_at; evaluate in dry-run mode in this order, stopping at first failure:
   rule_exists, rule_enabled (as of event time: derived from rule.enabled/disabled events), rule_not_paused (pause history from audit), plan_quota
   (usage state at ev time from `usage.limit_reached` events), trigger_type, scope_* (team/project/type/actor group), trigger_filter,
   origin_guard, depth_guard, reentry_guard, security_visibility, condition[each node], delay_pending, action_result(simulated)
  return verdict, checks (message_key + params; e.g. condition: field status "In Review" != "Done")
```

### 8.10 HTTP, errors, authz
Handlers one per file (<= 80 lines): decode -> authz (`authz.Can` with scope resolved from the rule's scope items) -> service -> encode. `rule.read` lists apply a visibility plan: team-scoped rules limited to teams the actor can administrate unless `rule.read` at workspace scope. Admin pages use `GET /rules?...` keyset on `(sort_key, id)` for default order (`order_by=sort_key`), other orders use the indexes of 06 3.1.

### 8.11 Jobs and sweeps

| Job | Schedule | Action |
|---|---|---|
| `tick-rule-delays` | 1 min | claim due delays (8.7) |
| `tick-rule-schedules` | 1 min | claim due schedules (8.8) |
| `rules.pause_for_limit` / `rules.clear_limit_pause` | on demand + period roll-over (`tick-daily`) | quota pause/clear |
| `rules.reap_stuck_runs` | 5 min | `running` > 15 min -> `error run_abandoned` |
| `rules.purge_dry_runs` | daily | delete dry-run rows > 30 d (batch 5k) |
| `rules.purge_chain_visits` | 10 min | `rule_chain_visits` > 1 h |
| `rules.expire_delays` | hourly | pending past max -> `expired`, `rule_delay.canceled reason=expired` |
| `rules.flush_stats` | 5 s in-process | `rule_stats_daily` and `rules.last_run_*` batched upserts |
| partitions | platform `partition_registry` | monthly `rule_runs`, `rule_run_actions`, `incoming_webhook_receipts`; drop > 90 d |

### 8.12 Hook points for Loops (Phase 4, not built here)
Trigger registry accepts `Phase4` types (`project.*`, `cycle.*`, `release.*`, chat messages) behind entitlement `loops`; `Action` registry accepts `agent.run` (kind `loop`); `rule_runs.actor_type='loop'`; `rule_chain_visits` and `chain_rules` already carry loop ids; `definition.v` stays 1 (loops store their own `loops` table, 06 domain, and reuse `engine.guard`, `engine.quota` (metered separately by AI tokens), `RunRecorder`, `smart`, `validate`). Interfaces `Guard`, `Meter`, `RunRecorder` in `internal/rules/engine` are therefore exported and free of rule-specific types.

### 8.13 Transaction boundaries
Consumer tx = {read subject + per-issue lock, counters flush, `consumer_inbox`, run rows, `rule_chain_visits`, outbox events of run results}. Each action's domain write is its **own** transaction through the domain service (outbox written inside it). Run row insert (`running`) commits before actions so crashes leave a traceable run; completion update commits last. Publish tx = {`rules` update, `rule_references`, `rule_schedules`, `config_versions`, draft cleanup, delay cancellations, outbox `rule.published`}.

## 9. UI design

Feature folder `src/features/automation/` (Shadow DOM safe: no global CSS, portals mounted in the Draqen root; ADR-003/012).

```
src/features/automation/
  routes.tsx
  pages/RulesListPage.tsx RuleEditorPage.tsx RunHistoryPage.tsx TemplatesPage.tsx UsagePage.tsx IncomingWebhookPanel.tsx
  components/
    RulesTable.tsx RuleRow.tsx RuleStatusBadge.tsx RuleFilters.tsx LimitBanner.tsx OrderList.tsx OverlapPanel.tsx
    editor/ EditorHeader.tsx ScopePicker.tsx RunAsPicker.tsx TriggerBlock.tsx TriggerFilters.tsx ConditionBlock.tsx
            StepList.tsx StepCard.tsx ActionForm.tsx(+ actions/*.tsx per type) IfBlock.tsx DelayBlock.tsx
            SmartValueInput.tsx SmartValuePicker.tsx PreviewPane.tsx TestRunPanel.tsx PublishDialog.tsx VersionsDrawer.tsx ValidationList.tsx
    runs/ RunTable.tsx RunDetail.tsx TraceTree.tsx ExplainerDrawer.tsx DelayList.tsx
    usage/ UsageMeter.tsx TopRules.tsx RaiseLimitsDialog.tsx
    templates/ TemplateCard.tsx InstantiateDialog.tsx ImportDialog.tsx
  state/ ruleQueries.ts draftStore.ts registryQuery.ts
  i18n/keys.ts
```

### 9.1 Pages and components
| Component | Props | States |
|---|---|---|
| `RulesListPage` | route `/admin/automation/rules?trigger=&owner=&status=&scope=&q=` | loading skeleton rows; empty ("No rules yet" + 3 template CTAs + Import); error with retry; forbidden (no `rule.read`, entitlement `rules`) -> upgrade panel; offline -> read-only cached list banner |
| `RulesTable` | `rows: RuleRow[]`, `onToggle`, `onReorder`, `groupBy: 'trigger'` | virtualised (>100 rows); columns: drag handle, name, trigger icon, scope chips, owner avatar, last run (status icon + relative time), 30-day runs/errors sparkline, enabled switch, badges: `Draft`, `Paused (reason)`, `Broken reference`, `Managed (channel route / git)` |
| `LimitBanner` | `usage`, `banner` | shown when `state != ok`; text "N events not evaluated since T" and link to usage; role-aware CTA (upgrade for Owner, ask admin otherwise) |
| `RuleEditorPage` | `ruleId \| 'new'`, `?template=` | loading, error, forbidden, **managed read-only**, conflict (draft changed elsewhere: rebase dialog), offline (editing disabled, draft kept locally) |
| `EditorHeader` | name, description, owner picker, enabled switch (disabled until published), status chips, Save draft / Test / Publish / Versions / More (export JSON, duplicate, save as template, delete) | |
| `ScopePicker` | `Scope` | segmented: Workspace / Teams / Projects / Issue types (+ "only actions by members of group") with overlap hint |
| `RunAsPicker` | `RunAs` | System (needs `rule.runas.system`), Rule owner, Role (role dropdown); shows the permission ceiling summary and lists atoms that would fail |
| `TriggerBlock` + `TriggerFilters` | `TriggerDef` | trigger type select (registry-driven), filters rendered by registry `FilterSchema`; schedule editor (cron with human preview of next 5 fires in tz, interval, relative to field) ; incoming webhook mini-panel |
| `ConditionBlock` | `filter AST`, `on_false` | reuses `src/features/filters/FilterBuilder` (F12) with extra "changed / changed from / to", "age" and "text contains" operators |
| `StepList` / `StepCard` | `Node[]` | ordered list; add action menu grouped; drag reorder (keyboard: `Alt+↑/↓`); `If / Else` nesting up to 8 (indented card with ELSE section); collapse; per-card inline validation chips; `on_error` toggle; delete with undo (`Mod+Z` within editor) |
| `ActionForm` | `type`, `params`, `onChange` | per-type forms: SetFields (field picker + value editors identical to issue sidebar editors, status/gate warning), Comment (rich editor + visibility switch with customer-visible warning), Notify (recipient multi-picker incl. role/group tokens, channel checkboxes gated by integrations, message with SmartValueInput), Webhook (method/url/headers/body + SSRF/https hints), CreateIssue, Cascade (parent/children presets), Label, Macro |
| `SmartValueInput` | `value`, `sink`, `onChange`, `triggerType` | text input with `{{` autocomplete (popover list by namespace from `/rules/registry`, arrow keys + Enter, filters after `|`), inline chips for resolved tokens, red underline for unknown/tainted, preview line using debounced `/smart-values/preview` (300 ms) against the sample issue picked in the Test panel |
| `DelayBlock` | `duration`, `recheck` | number + unit (min/hours/days) -> ISO-8601; hint shows effective max; checkbox "Cancel if conditions are no longer true" (default on) |
| `TestRunPanel` (right drawer) | `ruleId`, draft | sample issue picker (recent/search) or "last 10 matching events"; result: condition trace (green/red with the reason text), planned actions with before/after diff, resolved smart values, recipients; button "Run once for real" (needs `rule.test.live`, confirm dialog stating real side effects and that it counts once) |
| `PublishDialog` | validation result, diff summary, comment | blocks on errors (click jumps to the node); shows warnings; option "Enable now"; shows cost notice if above default limits |
| `VersionsDrawer` | versions | list with diff (JSON patch rendered as step changes), restore |
| `RunHistoryPage` | filters rule, status, issue key, date range (required, default last 7 days) | keyset infinite list; row: time, rule, subject chip, status, duration, error; detail panel `RunDetail`: trigger event link, chain/depth badge, `TraceTree` (conditions with results) and actions with before/after, "Ask why" button |
| `ExplainerDrawer` | rule + issue picker | renders `ExplainResult.checks` as a checklist with plain-language reason (i18n key + params) and a "Fix" link where applicable (open rule, open usage, open scope) |
| `UsagePage` | | meter (used / limit, % ring), period dates, projected exhaustion, top rules table, banner states ok/80 %/95 %/paused; "Raise limits" (Enterprise/Internal with cost notice + confirm, `rule.limit.raise`); per-team toggle "Leads can manage rules" (03 setting); max delay and default chain depth settings |
| `TemplatesPage` | | cards by category, "Use template" -> `InstantiateDialog` (params form from `params_schema`, scope), workspace templates, Import JSON dialog with unresolved-ref mapping step |
| `IncomingWebhookPanel` | | URL (copy), secret reveal-once with copy, rotate (confirm), IP allow-list editor, payload mapping editor with JSONPath tester against the last receipt, receipts table (status chips), `Webhook-Id` docs snippet |
| `OverlapPanel` | `trigger_type` | lists rule pairs writing the same field; "conflict" vs "info" |

### 9.2 Data access (server state; rules are admin config, not part of the offline issue sync set, ADR-012)
- Entities read: `rules`, `rule definition/draft`, `runs`, `registry` (cached 10 min), `usage`, `templates`, `rule delays`. Cache keys `['rules', filters]`, `['rule', id]`, `['rule-draft', id]`; SSE `Rule`/`RuleRun`/`usage.*` invalidations refetch (admin channel).
- **Local state:** editor holds the draft in memory and mirrors to `localStorage`/IndexedDB (`rule-draft:{id}`) on each change (offline safety, restored on reload with "Unsaved local changes" prompt).
- **Mutations:** toggle enable (optimistic switch, rollback + toast on 4xx/422 `rules.paused`), reorder (optimistic order, rollback on error), draft save (debounced 800 ms autosave `PUT /draft` with `expected_version`, validation result updates the inline chips; 409 -> rebase dialog), publish/restore/delete (pessimistic, spinner), test (pessimistic).
- Local indexes: none for issues; the sample-issue picker uses the issue quick-search index (F12/ADR-012) with server fallback.

### 9.3 Keyboard (reference `08-keyboard-shortcuts.md`; additions proposed for an Admin/Editor scope there)
`Mod+S` save draft; `Mod+Shift+Enter` publish (opens the publish confirmation; replaces `Mod+Shift+P`, which Firefox and Safari reserve); `T` open Test run panel (single key, only when focus is not in an input; the panel header also has a visible "Test" button with the hint, and `Mod+K` has "Test rule" and "Publish rule" entries); `Mod+Enter` in a test panel = run; `Alt+↑/↓` move step; `Delete` on a focused step with confirm-less undo (`Mod+Z`); `/` focus rule search; `N` new rule on the list (scope: automation list); `Esc` closes drawers/popovers. Global `Mod+K` actions: "New rule", "Go to rules", "Open rule {name}" (register command entries `automation.*`).

### 9.4 i18n keys (prefix `automation.`)
`title`, `rules.list.empty.title|body|cta`, `rules.status.enabled|disabled|draft|paused.plan_limit|paused.consecutive_failures|paused.owner_lost|paused.broken_reference|paused.admin|managed`, `rules.kind.automation|channel_route|git_mapping|system`, `editor.when|if|then|else|delay`, `editor.trigger.<type>`, `editor.action.<type>`, `editor.runas.system|owner|role|ceiling`, `editor.scope.workspace|teams|projects|issue_types|actor_group`, `editor.stop_processing`, `editor.on_error.stop|continue`, `editor.delay.recheck|max_hint`, `editor.smart.unknown|internal_to_external|preview`, `editor.save|publish|test|test_live.confirm|versions|restore|conflict`, `editor.validation.<code>` (one per code in section 4 and the publish checks), `runs.status.<status>`, `runs.skip.<reason>`, `explain.check.<code>.ok|fail`, `explain.verdict.<verdict>`, `usage.meter|warning_80|warning_95|paused|events_not_evaluated|raise.title|raise.cost_notice`, `templates.<key>.name|description` (instance, from `*_i18n`), `webhook_in.*`, `leads.toggle`, `errors.*`. Pseudo-locale must render every key without truncation of controls.

### 9.5 Accessibility, responsive, smoothness
- Editor is a labelled form with landmark regions per block (`role="group"` with `aria-labelledby` = WHEN/IF/THEN/ELSE/DELAY headings); reordering has a keyboard alternative and live-region announcements ("Moved step 2 to position 3"); drag handles `aria-roledescription="sortable"`; status badges have text, not color only; autocomplete follows ARIA combobox pattern; diffs and traces are text-first; focus returns to the trigger element when drawers close.
- Responsive: list collapses to cards < 768 px; editor is single column (blocks stack, test panel becomes full-screen sheet); builder is usable on tablet; phone shows read-only list + enable toggle + run history (editing prompts "use a larger screen").
- ADR-012 smoothness: no layout shift when validation chips appear (reserved height), list virtualisation > 100 rows, `StepList` memoised per step id, autocomplete opens < 100 ms from the cached registry, inputs never wait on the network, validation debounced 400 ms, optimistic toggles < 100 ms, page transitions skeletons within 200 ms.
- Shadow DOM: popovers/menus use the Draqen portal root inside the shadow tree; `Mod+S` handler is scoped to the editor root and calls `preventDefault` only when focus is inside it (host page shortcuts untouched).

### 9.6 AI & agents settings and Loops (Layer 2; after first release; proposal awaiting owner, batch 26)
Source: `09-automation-rules-and-loops.md` Layer 2, catalogs C11 to C14 and K1 to K4, `review/linear-settings-parity.md` rows 15 and 17. Everything here is off by default, behind entitlements `ai`, `ai_byo_key` and `loops` (`16-editions-and-plans.md`), and not counted in the first release (units F18-30 to F18-36, tagged `after`).

**AI & agents page (`/admin/ai`, Settings > Features).** Sections: Features (switches `ai.enabled`, `ai.triage_suggest`, `ai.reply_draft`, `ai.duplicate_detection`), Provider (Bedrock or bring-your-own key, secret reference only, `ai.provider.manage`), Budget (monthly token budget, stop at 100 percent, `ai.usage.read` chart), Consent (per repository for F29 AI guided review, `reviews_ai`), Agents (`agent.assign`, which agent users exist). A locked state uses `EntitlementLock`. Personal instructions live in Preferences (`F26-U55`). The AI features themselves (K1 to K4, N1) are separate feature work with no units yet; this page is only their settings surface.

**Boundary with F29.** Reviews yes (code review, AI guided review behind `reviews_ai`), a cloud coding agent no: Linear Code's coding agent is a non-goal for now (catalog N1 agents is P3). F29 and this section state the same line.

**Loops.** An agent-driven automation: prompt, trigger (schedule hourly to yearly, or an event of the F18 trigger list), tool list (Draqen API plus MCP connectors, F28-U48 to U50), run-as and its ceiling, credit and token budget. Rules stay deterministic Layer 1; a Loop never edits a rule. Versions and templates reuse the F18 draft-publish model. Run history shows tool calls with redaction. Write tools need approval unless an admin marks the loop trusted (F18-35). Settings entry: tab "Loops" next to Rules, plan lock `loops`. Safety: the F18 loop guard, per-run tool-call cap, kill switch setting, prompt-injection test corpus.

**MCP connectors (outbound).** Specified in `features/F28-sdks-cli-mcp-explorer.md` 9.5: allow-listed servers, secrets in the vault, per-loop tool scope. Estimates: AI & agents settings 3 units (F18-30 to F18-32), Loops 4 units (F18-33 to F18-36), connectors 3 units (F28-U48 to U50); the AI features K1 to K4 add about 20 more units later (parity estimate 25 to 35 in total).

## 10. Work units

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F18-01 | 06 schema requests migration | infra | | `db/migrations/rules/*_rules_f18_requests.sql` | 06 `0007`,`0011` | adds `running` status, 2 indexes; migration test up/down; RLS lint passes | S | 02,03 |
| F18-02 | Definition model + JSON Schema v1 + hash | api | | `internal/rules/types.go`, `internal/rules/definition/{errors,module_schema,module_node,module_limits,module_hash,module_number,module_codec,module_encode,module_strict}.go`, `internal/rules/definition/schema_v1.json` | - | decode/encode round-trip for 8 seed JSONs; canonical hash stable; depth/size limits enforced | S | 01,03 |
| F18-03 | Smart value lexer/parser/evaluator/filters/sinks/taint | api | | `internal/rules/smart/*` | 02 | grammar table tests (>=60 cases), escaping per sink, `\{{`, typed passthrough, 50 ms budget, no re-evaluation; fuzz test no panic | M | 02,04 |
| F18-04 | Registries (triggers, actions skeleton, namespaces) + `/rules/registry` | api | | `internal/rules/registry/*`, `internal/rules/http/registry.go` | 02, 03 | ten trigger ids exactly; registry JSON matches schema; stable ordering | S | 03 |
| F18-05 | Filter AST extensions (`changed*`, `age`, `$text`, `$event`) | api | | `internal/rules/engine/filterext/*`, `internal/rules/channelroute/textmatch.go` | F12 `filterast` | unit tests incl. NFKC, whole word, ANY/ALL matrices; AST->SQL for `age`/relative | M | 03 |
| F18-06 | Validator (schema, refs, limits, run-as ceiling, delays, taint) | api | | `internal/rules/validate/*` | 02,03,04,05 | one test per validation code; `rule_references` rows match | M | 07 |
| F18-07 | Store layer (rules, runs, delays, schedules, usage) + sqlc queries | api | | `internal/rules/store/{rules,runs,delays,templates,usage}.go` | 01 | queries use listed indexes (EXPLAIN tests); RLS tests | M | 06 |
| F18-08 | Rule service: create/draft/publish/enable/restore/order/delete/metadata | api | | `internal/rules/service/{create,draft,publish,enable,order,restore}.go` | 06,07, 03 config | publish atomic, no-op on same hash, delays canceled on step change, events emitted, 409s | L | 09 |
| F18-09 | Engine core: consumer, dispatch cache, guard, scope, executor, recorder | api | | `internal/rules/engine/{consumer,dispatch,guard,scope,run,record,outcome}.go` | 04,05,07 | RULE-1..11,24,29 scenarios; replay idempotent; loop chains blocked | L | 08 |
| F18-10 | Quota meter + limit pause/clear + banner data | api | | `internal/rules/engine/quota.go`, `internal/rules/jobs/pause.go`, `internal/rules/service/usage.go` | 07,09 | exact counts under concurrent consumers; 80/95/100 events once; pause/clear; free paths not counted | M | 11 |
| F18-11 | Actions: set_fields, label.*, comment, cascade | api | | `internal/rules/actions/{setfields,labels,comment,cascade}.go` | 04, issues svc | per-action simulate/execute tests; gate failures surfaced; ceiling denies; idempotent replay | L | 12,13 |
| F18-12 | Actions: notify, webhook.call, issue.create, run_macro | api | | `internal/rules/actions/{notify,webhookcall,issuecreate,macro}.go` | 04, notify/chat/egress | SSRF blocked, level filtering on recipients/targets, 20-per-run cap, create idempotent | L | 11 |
| F18-13 | Delay steps + sweep + resume + cancel hooks | api | | `internal/rules/engine/{delays,resume}.go`, `internal/rules/jobs/sweeps.go` | 09 | RULE-19/20 scenarios incl. recheck false, expire, rule changed, issue deleted | M | 11,12,14 |
| F18-14 | Schedules (cron/interval/relative) + sweep | api | | `internal/rules/engine/schedule.go`, `internal/rules/store/schedules.go` | 09 | DST cases, window catch-up 24 h, cap 500 + cursor, subject-less run | M | 13 |
| F18-15 | Incoming webhook endpoint + receipts + edge handler | api | | `internal/rules/engine/incoming.go`, `internal/rules/http/{incoming,inbound_edge}.go` | 07,09 | auth, allow-list, `Webhook-Id` dedupe, 413/429, mapping JSONPath, secret rotation grace | M | 14 |
| F18-16 | Dry run, test endpoint, live test, smart-value preview | api | | `internal/rules/engine/dryrun.go`, `internal/rules/http/{test,preview}.go` | 09,11,12 | zero side-effect proof (DB diff + no outbox), not counted, live counted once, 30-day purge | M | 17 |
| F18-17 | Explainer + run history APIs + redaction | api | | `internal/rules/engine/explain.go`, `internal/rules/http/{runs,explain}.go` | 09 | every check code reachable in tests; redaction for unreadable issues; date-window enforcement | M | 16 |
| F18-18 | Templates (8), import/export, instantiate, blueprint seeder, channel route compile | api | | `internal/rules/service/{templates,importexport}.go`, `internal/rules/seed/blueprint.go`, `internal/rules/channelroute/compile.go`, `db/seeds/rule_templates.sql` | 08 | 8 templates validate and run in e2e; import maps refs; compile matches 06 7.1 example | M | 16,17 |
| F18-19 | HTTP handlers + OpenAPI file + authz wiring | api | | `internal/rules/http/{rules_list,rules_create,rule_get,rule_patch,draft,publish,enable,order,usage,delays,limits,templates}.go`, `contract/rules.yaml` | 08,10,16,17,18 | every operation conforms; atoms per op verified; entitlement 402 | M | 20 |
| F18-20 | Jobs/sweeps/purge/reaper, observability | infra | | `internal/rules/jobs/{purge,reaper}.go`, `deploy/dashboards/rules.json` | 09,13,14 | dashboards load; alarms defined; reaper test | S | 19 |
| F18-21 | UI shell: routes, list page, filters, status badges, order list, limit banner | ui | | `src/features/automation/routes.tsx`, `src/features/automation/pages/RulesListPage.tsx`, `src/features/automation/components/list/*` | 19 mocks | list/empty/error/forbidden/offline states; reorder optimistic + rollback; a11y audit | M | 22 |
| F18-22 | UI editor: header, scope, run-as, trigger, conditions, step list, action forms | ui | | `src/features/automation/components/editor/*`, `src/features/automation/state/draftStore.ts` | 19 mocks | all 9 actions editable; autosave + 409 rebase; keyboard reorder; validation chips | L | 21,23 |
| F18-23 | UI smart value input + preview + test run panel + publish dialog + versions | ui | | `src/features/automation/components/smart/{SmartValueInput,TestRunPanel,PublishDialog,VersionsDrawer}.tsx` | 22 | autocomplete < 100 ms, taint errors, dry-run result rendering, live-run confirm | L | 22 |
| F18-24 | UI run history, run detail, explainer drawer, delays list | ui | | `src/features/automation/pages/RunHistoryPage.tsx`, `src/features/automation/components/runs/*` | 19 mocks | keyset infinite scroll, redaction display, explain checklist | M | 21 |
| F18-25 | UI usage page, raise limits, templates, import dialog, incoming webhook panel, overlap panel | ui | | `src/features/automation/pages/{UsagePage,TemplatesPage}.tsx`, `src/features/automation/components/{usage,templates}/*`, `src/features/automation/components/IncomingWebhookPanel.tsx`, `src/features/automation/components/OverlapPanel.tsx` | 19 mocks | meter states, secret reveal-once, template params, unresolved-ref mapping | M | 24 |
| F18-26 | Fixtures, MSW mocks, seed data | docs | | `src/features/automation/__mocks__/*`, `testdata/rules/*.json`, `internal/rules/testdata/*` | 02 | mocks cover all error codes and states; 30+ fixture rules (every trigger/action) | S | all |
| F18-27 | Contract tests (OpenAPI conformance) | api | | `tests/contract/rules_contract_test.go` | 19 | all paths/status codes validated against `contract/rules.yaml`; problem+json shapes | S | 28 |
| F18-28 | E2E suite | infra | | `e2e/automation/*.spec.ts` | 19,25 | scenarios in section 11.3 pass on Floci/docker | M | 27 |
| F18-29 | i18n catalogue + pseudo-locale checks + docs | docs | | `src/features/automation/i18n/*`, `docs/help/automation.md` | 21-25 | no missing keys; pseudo-locale visual test; help page | S | 28 |
| F18-30 | AI & agents: settings registry, entitlement wiring, usage read API (after first release, proposal) | api | after | `internal/ai/settings/*.go`, `internal/settings/registry/ai.json`, `contract/ai.yaml` | F18-19 | keys behind entitlement `ai` (`ai.enabled`, `ai.triage_suggest`, `ai.reply_draft`, `ai.duplicate_detection`), all default off; atoms `ai.use`, `ai.provider.manage`, `ai.usage.read`; `GET /v1/ai/usage`; no model call in this unit | M | 31 |
| F18-31 | AI providers, token budget and per-repo consent (after first release, proposal) | api | after | `internal/ai/providers/{store,budget,consent}.go`, `db/migrations/ai/*_providers.sql` | F18-30 | provider kinds Bedrock and BYO key (entitlement `ai_byo_key`, Enterprise); key stored as a secret reference; monthly token budget stops calls at 100 percent; consent per repository for F29 AI guided review (`reviews_ai`); audit events | M | 32 |
| F18-32 | UI: Settings > Features > AI & agents (`/admin/ai`) (after first release, proposal) | ui | after | `src/features/automation/ai/*` | F18-30, F18-31, F26-U21 | provider, budget, usage chart, consent list, feature switches; locked state with `EntitlementLock`; states and axe 0 serious; no feature on by default | M | 33 |
| F18-33 | Loops: definition model, store, versions, templates (after first release, proposal) | api | after | `internal/loops/{model,store,versions,templates}.go`, `db/migrations/loops/*_loops.sql` | F18-02, F18-07 | Layer 2 of `09-automation-rules-and-loops.md`: prompt, schedule or event trigger, tool list (Draqen API plus MCP connectors), run-as, credit budget; draft and publish with versions; entitlement `loops`; off by default | M | 32 |
| F18-34 | Loops: runner, schedule and event triggers, credit meter, run history (after first release, proposal) | api | after | `internal/loops/engine/*.go`, `internal/loops/jobs/*.go` | F18-33, F18-09, F18-14 | runs honour the run-as ceiling and the F18 loop guard; per-loop and workspace credit budgets stop a run at 100 percent; run record with tool calls (redacted); replay-safe; kill switch setting | L | 35 |
| F18-35 | Loops: approvals and safety checks (after first release, proposal) | api | after | `internal/loops/approvals/*.go` | F18-34 | write tools need approval unless the loop is marked trusted by an admin; approval inbox event; test for prompt-injection corpus on issue text (no tool call outside the allow-list) | M | 36 |
| F18-36 | UI: Settings > Features > Loops (list, editor, run history, versions, templates) (after first release, proposal) | ui | after | `src/features/automation/loops/*` | F18-33, F18-34, F18-35, F18-21 | tab next to Rules in `/admin/rules`; plan lock; states and axe 0 serious; budget and approval views | L | none |

**As built (batch 9, F18-02, `draqen-api` PR #69, merge `5ccdc8cb`; two review rounds):** pure library, requirements unchanged. **File-name deviation:** the row names `model.go`, `schema.go`, `node.go`, `hash.go`; `make lint-platform` rejects those names, so the files are `internal/rules/types.go` and `internal/rules/definition/{errors,module_schema,module_node,module_limits,module_hash,module_number,module_codec,module_encode,module_strict}.go` plus `schema_v1.json`. Owner-approved Dec 5 2026 (batch 44, B44-18, B9-8): the lint rule stays and the unit row was corrected to these names; the 8.1 layout still shows the old names (Not verified for later units). The canonical form behind the hash is **not RFC 8785**: compact JSON, keys sorted bytewise, numbers canonicalised by value (`1`, `1.0`, `1e0` hash alike); the hash is comparable only with hashes this function produced. Decode is lossless: properties the model cannot hold are kept in a per-struct `Extra` map and hashed, so `Hash(raw) == HashOf(Decode(raw))`. The schema and the model agree on integers by accepting integral spellings (`1.0`, `3e2`). The "8 seed JSONs" are test data of this unit, not the F18-18 templates. **Open owner questions:** `Extra` against a closed contract (should unknown or oversize properties be refused); a maximum for `interval_s` in the schema (an integer above int64 stays in `Extra` and `IntervalS` is 0); the exponent bound of 100,000 for opaque numbers; the reading of the nesting depth (top-level step is depth 1, depth 9 refused) and of 256 KB as 262,144 bytes (UNVERIFIED readings). Evidence: `review/wave1-batch9/F18-02.md`, `F18-02-R2.md`, `F18-02-RESOLUTION.md`.

**As built (batch 14 part 3, F18-03, `draqen-api` PR #100):** `internal/rules/smart` with `Provider.Lookup(ctx, path)` and `MaxInflightLookups` 32 process-wide (F18-08 must keep its concurrency below it). `SinkHTML` allows text and quoted attribute values only; any expression in a template whose literal text contains `script`, `style`, `svg`, `math`, `noscript`, `template`, `iframe`, `object`, `embed`, `applet`, `frame`, `frameset`, `noembed`, `noframes`, `xmp`, `plaintext`, `base`, `meta`, `link`, `<!` or `<?` is refused. URL attributes need `urlencode` last and a safe static prefix, or the expression must start the value followed by `/`, `?`, `#` or the end; `Eval` checks the scheme of the final value. F18-06 must call `SinkErrors` for HTML params. Follow-ups: strict test model against static hosts containing `:` or `@`; a template ending inside an open URL value is accepted at publish and fails at every evaluation; `srcset` is refused wholesale.

**As built (batch 14 part 4, F18-04, `draqen-api` PR #107):** registries (triggers, actions skeleton, namespaces) are read from `contract/rules.yaml`, served by `GET /v1/rules/registry`. Taints are static and fail closed. The route sends no cache header. Owner confirmation is needed for the git fields and the `rule.name` taints. Follow-ups: pin the 402 and 403 statuses in a test; add a customer and guest actor test when the real authorizer is wired.

## 11. Test plan

### 11.1 Unit
- Smart values: grammar table (nesting, escapes, pipes, unknown filter, deep paths, arrays, missing leaf, `required`), sink escaping (Slack `<`/`&`/mentions, HTML, JSON quotes, Markdown), taint propagation, budget/limits, fuzz for panics.
- Filter extensions (`changed_from/to`, `age`, `$text`: NFKC, case, whole word, ALL/ANY across items and values, 8-item and 100-char limits).
- Validator: one case per error code; delay ceiling `min(setting, plan)`; `run_as` ceiling; actions count 20/21 and raised limit.
- Guard matrix: depth 4/5/6, reentry, same-rule origin, rule-actor event with/without `allow_rule_origin_events`, cascade_cycle.
- Quota math: counts match evaluations over randomised sequences (matched, no match, blocked) and batch boundaries; limit exactly reached.
- Scheduler: cron next-fire with DST in `America/New_York`, `Europe/Berlin`; relative window; catch-up.

### 11.2 Integration (Floci/docker, Postgres)
1. Issue created -> rule `reopen_on_customer_reply` runs once; replaying the same outbox event produces no second run and no duplicate comment (RULE-29).
2. Chain: rule A sets status, rule B on status change sets priority, rule B sets status back -> stops at depth 5 or reentry, `rule_run.skipped` recorded once per `(rule, chain, reason)`.
3. Delay: rule with 2 min delay (clock injected), issue changes so condition false before resume -> `rule_delay.canceled condition_false`, no action; positive path executes; publish changing duration cancels pending (`rule_changed`); issue deleted -> `issue_deleted`.
4. Quota: Free workspace limit 100: 100 evaluations (50 no-match) counted exactly with 4 concurrent consumers; evaluation 101 blocked; all rules paused with `plan_limit`; admin notifications at 80/100; roll-over clears; dry runs/tests never move the counter.
5. Run-as: `owner` loses `issue.transition` after publish -> action `permission_lost`; second occurrence pauses rule `owner_lost`.
6. Failure: webhook.call to a 500 endpoint 10 times -> `rule.auto_disabled`, owner notification, re-enable resets counter.
7. Broken reference: delete a status referenced by a rule -> `rule.invalidated`, paused, badge.
8. Incoming webhook: valid/invalid secret, wrong IP, duplicate `Webhook-Id`, oversize body, rate limit, mapping subject lookup missing.
9. Schedule: relative `due_date -P1D 09:00` fires once per issue; capping at 500 continues on next job; disabled rule not fired.
10. Gate: `issue.set_fields` status change blocked by a `required_fields` gate -> action error `gate_failed` with message; rule status `error`/`partial`.
11. Channel route compile: the 06 7.1.1 example evaluates ALL/ANY correctly, once per issue, thread reply.
12. Dry run on a rule with all 9 actions: DB snapshot + outbox unchanged; result lists `after` values.
13. Stop flag: rule 1 `stop_processing` applied -> rule 2 not evaluated, not counted; rule 1 no-match -> rule 2 evaluated.

### 11.3 E2E (browser)
Create rule from template -> edit action -> test on sample issue -> publish -> enable -> trigger via UI issue change -> see run in history -> open explainer for a non-matching issue -> reorder rules -> hit plan limit banner (seeded workspace at 99/100) -> raise limits (Enterprise) -> import/export JSON round-trip -> incoming webhook with curl.

### 11.4 Security
- Tenant isolation: rule ids of workspace B return 404 in A for every path; RLS tests on all F18 tables; sweeps re-enter tenant context; explainer/run detail never leak other tenants.
- IDOR: `run_id`, `delay_id`, `rule_id`, `issue_id` in explain/test; team-scoped lead cannot read/edit rules of other teams.
- Visibility: run `before/after` redacted for restricted issues; notify to a restricted issue never reaches non-members; chat targets without `bound_security_level_ids` suppressed; external comment with internal-tainted smart value rejected at publish and at runtime (defence in depth: runtime re-checks taint).
- Injection: smart values cannot execute code or read outside namespaces; SQL via filter AST parameterised; `webhook.call` SSRF (private IPs, DNS rebinding re-resolve at send, redirects), header injection (CRLF), response size cap; incoming webhook secret constant-time compare, no secret in logs/errors; JSONPath limits (depth, ops).
- Privilege: lead cannot set `run_as=system`, cannot raise limits; role run-as cannot exceed owner atoms.

### 11.5 Performance (budget `15-performance-budget.md`)
- Dispatch: 1,000 enabled rules per workspace x 200 events/s: p95 evaluate-per-event overhead (cache hit, no matching scope) < 5 ms; p95 end-to-end event -> first action < 2 s at queue depth < 1,000 (queue lag p95 < 5 s).
- Rule list endpoint p95 < 150 ms at 500 rules; global runs list with 31-day window p95 < 150 ms at 10M `rule_runs` rows (partition pruning, keyset); explain p95 < 400 ms; publish p95 < 500 ms.
- Counter flush: 10k evaluations/s across workspaces without single-row hot spot beyond per-workspace lock (benchmark with 50 consumers for one workspace: no deadlock, throughput >= 500 evaluations/s).
- Delay sweep: 100k pending delays, claim batch 200 in < 50 ms with the partial index.

### 11.6 Accessibility, i18n, migrations
axe on all pages; keyboard-only completion of "create rule, add action, publish"; screen reader announces drag moves; pseudo-locale (`en-XA`) with +40 % length and RTL (`ar`) smoke; i18n key coverage test (every `message_key` returned by the API exists). Migrations: `F18-01` up/down with data; check adding `running` status does not break existing rows/partitions; seed templates idempotent.

## 12. Observability

- **Logs** (structured, no secrets/smart-value outputs of internal text): `ws, rule_id, run_id, chain_id, depth, trigger_type, event_id, status, skip_reason, duration_ms, step_id, action_type, error_code`.
- **Metrics:** `rules_evaluations_total{trigger,result}`, `rules_runs_total{status}`, `rules_run_duration_seconds{trigger}` (histogram), `rules_action_duration_seconds{type}`, `rules_action_errors_total{type,code}`, `rules_loop_blocked_total{reason}`, `rules_quota_blocked_total`, `rules_paused{reason}` (gauge), `rules_delay_pending` (gauge) and `rules_delay_resume_lag_seconds`, `rules_schedule_lag_seconds`, `rules_consumer_lag_seconds`, `rules_cache_hit_ratio`, `rules_incoming_webhook_total{status}`, `rules_dryrun_total`.
- **Traces:** span per event (`rules.evaluate`) with child spans per rule (`rule_id` attribute, sampled 100 % for errors, 5 % otherwise) and per action; propagate `chain_id` as baggage.
- **Alarms:** consumer lag p95 > 30 s for 10 min; `rules_runs_total{status=error}` ratio > 20 % over 15 min per instance; delay resume lag > 5 min; schedule lag > 3 min; any workspace with `rules_paused{reason=plan_limit}` > 0 (informational ticket); stuck `running` runs > 0 after reaper; incoming 5xx rate > 1 %.
- **Dashboards:** "Rules engine" (throughput, lag, errors by action, loop blocks), "Rules quota" (top workspaces by usage %, pauses), "Schedules and delays".

## 13. Rollout

- Entitlements: `rules` (all plans), `rules.*` limits as in 06 section 25 (Free 100 / Pro 5,000 / Plus 50,000 / Enterprise 500,000 / internal unlimited evaluations; actions 20; rules 500; delay days 30/30/30/365/365; `limits_raisable` Enterprise+internal). `integrations_git` for git triggers, `chat_integrations` for slack/teams.
- Feature flags: `rules.engine.enabled` (instance, kill switch: consumer ack-and-skip, nothing evaluated, banner "Automation temporarily paused by operator"; not metered), `rules.builder.ui` (UI dark launch), `rules.schedules.enabled`, `rules.incoming_webhooks.enabled`, `rules.delays.enabled` (each stops only that capability).
- Migration order: F18-01 -> store/validator -> engine in shadow mode (evaluates and records `dry_run` rows only, `rules.shadow=true`) for blueprint rules -> enable real execution per workspace flag -> UI.
- Backfills: none. Blueprint seeds already in 06 19.1 are created through `SeedBlueprintRules` (disabled where integrations are missing).
- Docs to update: `ui/admin-automation.md` (draft endpoint divergence, section 4), `data-model/06` (requests in 3.1 here), `08-keyboard-shortcuts.md` (editor shortcuts), help article "Automation rules", API reference from `contract/rules.yaml`.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used) | Impact if wrong |
|---|---|---|---|---|
| D-F18-1 | Does a rule whose **scope** does not match the event still count as an evaluation (06 3.5.1 says "evaluates scope and conditions, whatever the result")? | (a) yes, every dispatched enabled rule counts; (b) count only after scope matches | (a), as 06 states; the 100/5,000 plans may drain fast, limits are data | (b) would be fairer and cut counts by an order of magnitude; switch is a one-line change in `quota.Reserve` call site |
| D-F18-2 | Schedule counting | (a) one evaluation per fire; (b) one per matched subject | (a) | (b) makes bulk scheduled rules exhaust the quota; (a) lets one fire act on 500 issues for one count |
| D-F18-3 | Stop-processing semantics | (a) applies only when the rule reached an action; (b) whenever conditions passed or not | (a) | (b) would silently starve lower rules |
| D-F18-4 | Add status `running` to `rule_runs` | (a) request to 06; (b) insert run at end and drop FK | (a) | (b) loses action rows on crash |
| D-F18-5 | Delay re-check scope | (a) ancestor conditions/if-guards on the path only; (b) full trigger filters too | (a): trigger event is a past fact | (b) would cancel valid delays when the triggering change is later superseded |
| D-F18-6 | `webhook.call` retries | (a) single attempt, owner alert on failure; (b) 3 retries | (a) (no duplicate external effects; outbound webhooks keep their own retry) | (b) better delivery but duplicates side effects |
| D-F18-7 | `$text` as filter-AST leaf vs separate node kind | (a) AST leaf; (b) `text_match` node | (a): works inside `if` and conditions | (b) simpler UI but another node type to migrate |
| D-F18-8 | Undelete of rules | (a) none in v1 (confirm dialog); (b) 30-day restore endpoint | (a) (soft delete kept for support) | (b) small extra endpoint + UI |
| D-F18-9 | Draft endpoint vs `PATCH /rules/{id}` for definition edits | (a) separate `/draft`; (b) PATCH carries definition | (a) | (b) matches UI doc literally but mixes immediate and draft semantics |
| D-F18-10 | Import/sync-origin events trigger rules? | (a) never; (b) opt-in per rule | (a) | (b) needed if customers want rules during Jira sync; add `allow_import_origin` later |

## 15. Definition of done

- [ ] All work units F18-01..F18-29 merged; every RULE-n has at least one automated test referencing its id.
- [ ] `contract/rules.yaml` valid OpenAPI 3.1, conformance tests green, SDK regenerated.
- [ ] Evaluation counts exact in concurrency test; 80 %/100 % notifications, pause, banner, and roll-over verified end to end.
- [ ] Loop guard proven on cyclic rule sets (depth, reentry, origin, cascade cycle) with no unbounded growth.
- [ ] Dry run proven side-effect free; live run counted once; explainer covers every check code.
- [ ] Security tests (tenant isolation, IDOR, security levels, SSRF, taint) green; no secrets in logs or API responses.
- [ ] Performance targets in 11.5 met on the 1M-issue dataset; indexes confirmed with EXPLAIN.
- [ ] Axe clean, keyboard-only flows pass, pseudo-locale and RTL smoke pass; ADR-012 smoothness checks (no layout shift, optimistic toggles) pass.
- [ ] Seeded blueprint rules and 8 templates validate, publish and run in e2e.
- [ ] Kill switch and per-capability flags tested; shadow mode compared with real execution on staging.
- [ ] Docs and requests (section 3.1, shortcuts, UI doc divergence) filed with owners; DECISIONS-NEEDED reviewed.
