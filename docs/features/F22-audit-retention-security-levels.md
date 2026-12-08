# F22 Audit log, retention, importance cleanup and issue security levels (feature doc v1)

**F30 note (Nov 20, batch 13):** retention, legal hold and erasure requests also reach archived issues (stubs and archive objects): `archive_tombstones`, job `archive.rewrite_object`, erasure completes within 30 days (Stage 1 review, unresolved tension, nothing here is changed: F30 RULE-13 says a pending erasure under a workspace legal hold is `blocked_legal_hold` and applied when the hold is lifted, while B13-A2 and this note commit to 30 days; whether a legal hold may delay erasure is a Missing specification and an owner/legal question, Q-08 in `review/stage1/REVIEW-FIXES.md`; neither F22 nor F30 assigns the owner of the user-facing erasure request API or who may file it: Missing specification, owner question). Extended Nov 20 for D-F30-3: an erasure request also deletes the stub's `issue_archive_search.excerpt` (the only archived body text kept hot) in the same transaction as the tombstone; `issue_external_ids` rows are identifiers, not content and go with the stub purge. See `F30-archive-tiering.md` RULE-13 and F30-U09.

Status: ready to build. Conventions: `features/_CONVENTIONS-v2.md`. Sources: `data-model/06` 12 (audit), 14 (retention), `data-model/02` 3.28 (security levels), `data-model/01` 4.4 (L1b), `data-model/03` 3.29 (settings), `features/S1-issue-security-levels.md`, `ui/admin-data.md` 4-5, `catalogs/addenda/02-permissions.md`, `06-permissions.md`, `02-events.md`, `06-events.md`, `F22-events.md` (this feature). Related units: F23 (dashboards/analytics hidden counts), F17 and F26 (sync/offline), F12 (query language `security_level` field).

## 1. Summary and scope

Three parts that share one admin area and one guarantee (nothing leaks, nothing is silently lost):

- **A. Audit log**: write path with per-workspace hash chain (06 12.1-12.2), hourly anchors to S3 Object Lock (12.3), verify tool (12.4), search/filter/export UI, SIEM sinks `s3` and `webhook` at launch (12.5); `splunk_hec` and `syslog` follow right after launch (D-F22-2 answered: S3 and webhook first).
- **B. Retention**: single-source settings, daily purge jobs, partition detach, preview/estimate, importance marking (`normal|not_important|keep`) and job `retention.purge_not_important` with bytes-freed preview (06 14).
- **C. Issue security levels (S1)** end to end: levels CRUD, owners, members and dynamic subjects, default rules, predicate L1b integration checklist for every module, override and `security.admins_see_all`, hidden counts contract with F23, sync tombstones (F17/F26), admin page spec (section 9.6), leakage tests.

In scope at launch: everything above except the `splunk_hec` and `syslog` sinks (built right after launch, unit U-34, flag `audit.siem.splunk_enabled` off), legal hold UI (only the `legal_hold` skip flag is honoured if present, D-F22-3), customers/guests managing anything (never; internal only).
Out of scope: the data in other modules' tables (owners keep their DDL; this doc requests columns only), SAML/identity (F-identity), billing entitlements model (06 13).

Links: `ui/admin-data.md` (audit, retention), `ui/admin-security-levels.md` (spec embedded in 9.6; file to be created from it by the docs unit U-27), ADR-008 (authorization), ADR-004 (queue/jobs), ADR-011 (serverless), ADR-012 (sync engine), `15-performance-budget.md`, `16-editions-and-plans.md`.

## 2. Dependencies

### 2.1 Consumed
| From | Interface | Assumption |
|---|---|---|
| 06 | SQL function `audit.write(ws uuid, row audit_row) returns bigint` (SECURITY DEFINER; owns `audit_chain_heads` update) | every domain calls it inside its own tx; F22 owns **implementation** of `audit.write` and the Go wrapper `internal/audit.Writer` |
| 06 | `jobs` + queue `jobs-maintenance`, `events-audit-siem` (FIFO, group = workspace id), `tick-audit-anchor`, `tick-retention`, `system.partitions` | schedulers fire the job kinds below |
| 06 | `retention_targets`, `retention_policies`, `purge_runs`, `partition_registry` | read/write as specified in 14 |
| 06 | `outbox` | events written in the same tx |
| 03 | `settings.Get(ctx, ws, key, scope) (Value, error)`; keys `security.admins_see_all`, `security.show_hidden_counts`, `security.log_probes`, `issues.trash_retention_days`, `retention.notification_days`, `retention.email_raw_days` | edited only through 03's settings API; F22 pages call it |
| 01 | `authz.Can(ctx, atom, scope) bool`, `authz.SQL(plan, alias)`, `authz.SQLChild(plan, alias, fk)`, per-request snapshot `Actor.Security SecurityScope`, `authz_version` bump trigger | L1b fragment is emitted by 01 from 02's function |
| 02 | `security.actor_context`, `security.row_visible`, `security.level_member_users`, `security.sql_fragment(alias)`; tables `security_levels`, `security_level_owners`, `security_level_members`, `security_default_rules`; `issues.security_level_id`; `issue_undo_entries.op='security_level'` | 02 owns DDL; F22 owns **service, API and UI** |
| 02 | `files.importance`, `marked_by_id`, `marked_at`; 05 `email_messages.importance`; 06 `notifications.importance` | purge functions `purge_fn(ws, mode, batch_limit) -> (rows, bytes)` per target |
| 04 | `Analytics` interface `Viewer.Security`, result `{VisibleCount, HiddenCount, Hidden}` | F23 renders; F22 only fixes the contract in 6.4 |
| 06 | `webhooks.include_restricted`, delivery filter | F22 supplies the filter function `security.EventRestricted(evt) bool` (8.3) |
| F17/F26 | sync protocol: `GET /v1/sync?since=`, tombstone records | F22 supplies the tombstone producer (6.5) |

### 2.2 Provided (Go, exact)
```go
package audit // internal/audit

type Row struct {
  Action, Level, Category, Outcome string // level: log|security; outcome: success|denied|failure
  ActorType string; ActorID *uuid.UUID; ActorLabel string
  OnBehalfOf, SessionID, ElevationID *uuid.UUID
  TargetType string; TargetID *uuid.UUID; TargetLabel string
  IP netip.Addr; UserAgent, RequestID string
  Before, After json.RawMessage // redacted by Redactor
  Meta map[string]any            // {v:1, via, reason, ...}
}
type Writer interface {
  Write(ctx context.Context, tx pgx.Tx, ws uuid.UUID, r Row) (seq int64, err error) // in the caller's tx
}
type Verifier interface {
  Verify(ctx context.Context, ws uuid.UUID, from, to *int64, requestedBy uuid.UUID) (verificationID uuid.UUID, err error)
}
type Searcher interface {
  Search(ctx context.Context, a authz.Actor, q Query, page Page) (Rows []Event, next Cursor, err error)
}
```
```go
package security // internal/security (service layer over 02 tables)

type Service interface {
  ListLevels(ctx, a authz.Actor, includeArchived bool) ([]Level, error)
  CreateLevel(ctx, a authz.Actor, in LevelInput) (Level, error)
  UpdateLevel(ctx, a authz.Actor, id uuid.UUID, in LevelPatch, expectedVersion int) (Level, error)
  ArchiveLevel(ctx, a authz.Actor, id uuid.UUID) error
  DeleteUnusedLevel(ctx, a authz.Actor, id uuid.UUID) error
  SetOwners(ctx, a authz.Actor, id uuid.UUID, owners []Owner) error
  AddMembers(ctx, a authz.Actor, id uuid.UUID, subs []Subject) (changeGroupID uuid.UUID, err error)
  RemoveMember(ctx, a authz.Actor, id, memberID uuid.UUID) error
  Preview(ctx, a authz.Actor, id uuid.UUID, page Page) ([]PreviewUser, Cursor, error)
  SetDefault(ctx, a authz.Actor, r DefaultRule) error; RemoveDefault(ctx, a authz.Actor, id uuid.UUID) error
  AssignIssue(ctx, tx pgx.Tx, a authz.Actor, issueID uuid.UUID, levelID *uuid.UUID, cascade Cascade, reason string) (AssignResult, error)
  ResolveOnCreate(ctx, tx pgx.Tx, a authz.Actor, in CreateCtx) (levelID *uuid.UUID, warn *Warning, err error)
  TestIssue(ctx, a authz.Actor, issueKey string, userID uuid.UUID) (TestResult, error) // admin "can user X see issue Y"
}
type Filter interface { // consumed by webhooks, notifications, chat, embeddings, export
  EventRestricted(evt outbox.Event) bool // ctx.security_level_id != nil || updated_from.security_level_id != nil
  CanReceive(ctx, ws, userID uuid.UUID, issueID uuid.UUID) (bool, error)  // batch variant CanReceiveMany
  LevelUsers(ctx, ws, levelID uuid.UUID) iter.Seq2[uuid.UUID, error]
}
```
```go
package retention // internal/retention
type Service interface {
  ListPolicies(ctx, a) ([]PolicyView, error)           // incl. read-through settings (source: setting|policy|plan|system)
  PutPolicy(ctx, a, p PolicyInput, expectedVersion int) (PolicyView, error)
  Estimate(ctx, a, target string, days int, teamID *uuid.UUID) (Estimate, error)
  MarkImportance(ctx, a, req MarkRequest) (MarkResult, error)
  EstimateCleanup(ctx, a, targets []string, filter Filter) (CleanupEstimate, error)
  ExecuteCleanup(ctx, a, estimateID uuid.UUID, ack bool) (runID uuid.UUID, err error)
}
```
Events emitted/consumed: section 5. REST: section 4.

## 3. Data

Owners keep DDL. Tables used: `audit_log`, `audit_chain_heads`, `audit_anchors`, `audit_verifications`, `audit_sinks` (06 12.1-12.5); `retention_targets`, `retention_policies`, `purge_runs`, `partition_registry` (06 14); `security_levels`, `security_level_owners`, `security_level_members`, `security_default_rules`, `issues.security_level_id`, `issue_undo_entries`, `files.importance` (02 3.28, 3.6, files); `email_messages.importance` (05); `notifications.importance` (06 8.2); `settings` (03); `export_jobs` (06 11.5); `jobs` (06 9.1).

### 3.1 Requests (new columns/indexes/functions, to 06 / 02 owners)
| # | Owner | Request |
|---|---|---|
| R-1 | 06 | `audit_log.security_level_id uuid NULL` is **not** added (audit rows about restricted issues keep `target_label` only; see rule RULE-30). Instead: `audit_log.metadata.restricted=true` + `metadata.level_id` set by `Writer` when the target is an issue with a level; search/export hides such rows from actors who fail the predicate (SQL in 8.2). Index request: `(workspace_id, ((metadata->>'level_id')::uuid), created_at desc) WHERE metadata ? 'level_id'` |
| R-2 | 06 | `audit_sinks.filter_restricted text not null default 'drop'` (`drop`\|`redact`\|`include`): what the SIEM stream does with `metadata.restricted` rows (default `drop`; `redact` keeps action+target_id, nulls label/before/after). Stream is an operator-trusted sink, so `include` is allowed by `audit.siem.manage` with a warning |
| R-3 | 06 | `purge_runs.estimate_ack_at timestamptz`, `purge_runs.filter jsonb`, `purge_runs.estimate_of uuid` (execute refers to the estimate run) |
| R-4 | 06 | `retention_targets` seed rows: `audit_log`, `notifications`, `files`, `email_messages` with `supports_importance` and `purge_fn`; plus `legal_hold` read from `workspaces.legal_hold boolean` (D-F22-3) |
| R-5 | 02 | `security.viewer_scope(ws, uid) -> {override bool, full_levels uuid[], mixed_levels uuid[]}` (F23 contract) |
| R-6 | 02 | `security_levels.member_count_cache int` is **not** needed: preview computes on demand |
| R-7 | 02 | tombstone table `sync_tombstones(workspace_id, entity_type, entity_id, level_id uuid null, sync_id bigint, reason text, created_at)` partition monthly, retention 35 days (owner decision R8, batch 55; provisional until counsel review) (6.5). If F17 already owns tombstones, F22 only calls its API (D-F22-4) |
| R-8 | 06 | role `draqen_retention` EXECUTE grant on `audit.delete_prefix(ws, up_to_seq)` (SECURITY DEFINER; refuses unless an anchor with `status='written'` covers `up_to_seq`) |

### 3.2 Migration order
After 06 `0007_audit` (tables) and 02 `013_security` (functions). F22 migration `F22_001_audit_functions` (audit.write, delete_prefix, search indexes), `F22_002_security_support` (R-5, R-7), `F22_003_retention_seed`. Fixtures in 10, U-23.

## 4. API contract

Base `/v1`. Pagination `first/after` (12-api-conventions 4). Errors: `application/problem+json`. Rate-limit cost: list 1/object, exports 50 per request (async), verify 100. Idempotency-Key on all POST/PUT/PATCH.

Behaviour notes:
- Non-members of a level get **404 `not_found`** on `/security-levels/{id}` (a level a user may not see does not exist for them); listing returns only visible levels (`security.level.read` or override: all; owners: their own).
- `PATCH /v1/issues/{id}` with `security_level_id` is specified here for the level semantics (owner of the route is 02): needs `security.level.assign` + `issue.update`; clearing needs `reason` (RULE-12); response includes `removed_subscribers[]` count only (no names to non-admins) and `orphaned_shares[]` for admins.
- `gate_failed`: not applicable to F22 endpoints except `PATCH /issues` (passes through 03 gates; unchanged).
- Entitlements: `audit_log` (audit pages), `audit_siem` (sinks), `retention`, `security_levels` (management only; enforcement never lapses).

```yaml
# contract/audit-retention-security.yaml
openapi: 3.1.0
info: {title: Draqen F22 audit, retention, security levels, version: 1.0.0}
paths:
  /v1/audit-events:
    get:
      operationId: listAuditEvents
      summary: Search the audit log (keyset). format=csv streams an export
      x-permission: audit.read
      x-entitlement: audit_log
      x-rate-limit-cost: 1
      parameters:
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
        - {name: after, in: query, schema: {type: string}}
        - {name: q, in: query, description: full text on action, actor_label, target_label, schema: {type: string, maxLength: 200}}
        - {name: actor_id, in: query, schema: {type: string, format: uuid}}
        - {name: action, in: query, schema: {type: array, items: {type: string}}, style: form, explode: false}
        - {name: category, in: query, schema: {type: array, items: {type: string, enum: [config, security, access, data, integration, billing]}}, style: form, explode: false}
        - {name: level, in: query, schema: {type: string, enum: [log, security]}}
        - {name: outcome, in: query, schema: {type: string, enum: [success, denied, failure]}}
        - {name: target_type, in: query, schema: {type: string}}
        - {name: target, in: query, description: "target_id for the entity trail (needs audit.entity.read)", schema: {type: string, format: uuid}}
        - {name: ip, in: query, schema: {type: string}}
        - {name: from, in: query, schema: {type: string, format: date-time}}
        - {name: to, in: query, schema: {type: string, format: date-time}}
        - {name: format, in: query, description: "csv|json; csv needs audit.export, creates an export job and returns 202", schema: {type: string, enum: [json, csv], default: json}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditEventPage"}}}}
        "202": {description: export job accepted, content: {application/json: {schema: {$ref: "#/components/schemas/ExportJobRef"}}}}
        "400": {$ref: "#/components/responses/Problem"}
        "403": {$ref: "#/components/responses/Problem"}
  /v1/audit-events/{id}:
    get:
      operationId: getAuditEvent
      x-permission: audit.read
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditEvent"}}}}
        "404": {$ref: "#/components/responses/Problem"}
  /v1/audit-events/verify:
    post:
      operationId: verifyAuditChain
      x-permission: audit.verify
      x-rate-limit-cost: 100
      requestBody:
        content: {application/json: {schema: {type: object, properties: {seq_from: {type: integer, format: int64}, seq_to: {type: integer, format: int64}}}}}
      responses:
        "202": {description: queued, content: {application/json: {schema: {$ref: "#/components/schemas/AuditVerification"}}}}
        "409": {description: a verification is already running, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  /v1/audit-events/verifications:
    get:
      operationId: listAuditVerifications
      x-permission: audit.verify
      parameters: [{name: first, in: query, schema: {type: integer, default: 20, maximum: 100}}, {name: after, in: query, schema: {type: string}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditVerificationPage"}}}}
  /v1/audit-events/verifications/{id}:
    get:
      operationId: getAuditVerification
      x-permission: audit.verify
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditVerification"}}}}
  /v1/audit-anchors:
    get:
      operationId: listAuditAnchors
      x-permission: audit.verify
      parameters: [{name: first, in: query, schema: {type: integer, default: 50, maximum: 250}}, {name: after, in: query, schema: {type: string}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditAnchorPage"}}}}
  /v1/audit-sinks:
    get:
      operationId: listAuditSinks
      x-permission: audit.siem.manage
      x-entitlement: audit_siem
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: "#/components/schemas/AuditSink"}}}}}}}
    post:
      operationId: createAuditSink
      x-permission: audit.siem.manage
      x-entitlement: audit_siem
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/AuditSinkInput"}}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: "#/components/schemas/AuditSink"}}}}
        "402": {$ref: "#/components/responses/Problem"}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/audit-sinks/{id}:
    parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      operationId: updateAuditSink
      x-permission: audit.siem.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/AuditSinkPatch"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditSink"}}}}
        "409": {$ref: "#/components/responses/Problem"}
    delete:
      operationId: deleteAuditSink
      x-permission: audit.siem.manage
      responses: {"204": {description: deleted}}
  /v1/audit-sinks/{id}/test:
    post:
      operationId: testAuditSink
      x-permission: audit.siem.manage
      responses:
        "200": {description: result, content: {application/json: {schema: {type: object, properties: {ok: {type: boolean}, status_code: {type: integer}, latency_ms: {type: integer}, error: {type: string}}}}}}
  /v1/retention-policies:
    get:
      operationId: listRetentionPolicies
      x-permission: retention.read
      x-entitlement: retention
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: "#/components/schemas/RetentionPolicyView"}}}}}}}
    put:
      operationId: putRetentionPolicy
      x-permission: retention.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/RetentionPolicyInput"}}}}
      responses:
        "200": {description: saved, content: {application/json: {schema: {$ref: "#/components/schemas/RetentionPolicyView"}}}}
        "409": {$ref: "#/components/responses/Problem"}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/retention-policies/estimate:
    post:
      operationId: estimateRetention
      x-permission: retention.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [target], properties: {target: {type: string}, retention_days: {type: integer, nullable: true}, team_id: {type: string, format: uuid, nullable: true}}}}}}
      responses:
        "200": {description: estimate, content: {application/json: {schema: {$ref: "#/components/schemas/Estimate"}}}}
  /v1/retention/importance:
    post:
      operationId: markImportance
      summary: Mark items normal/not_important/keep (single ids or filter; bulk is counted in audit)
      x-permission: retention.cleanup
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/MarkImportanceInput"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {updated: {type: integer}, skipped_keep: {type: integer}}}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/retention/cleanup:
    post:
      operationId: retentionCleanup
      summary: mode=estimate returns an estimate_id; mode=execute needs estimate_id younger than 1 h and acknowledged=true
      x-permission: retention.cleanup
      x-entitlement: retention
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/CleanupInput"}}}}
      responses:
        "200": {description: estimate, content: {application/json: {schema: {$ref: "#/components/schemas/CleanupEstimate"}}}}
        "202": {description: execution queued, content: {application/json: {schema: {$ref: "#/components/schemas/PurgeRun"}}}}
        "409": {description: estimate stale or filter changed, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  /v1/retention/cleanup/{run_id}:
    get:
      operationId: getCleanupRun
      x-permission: retention.cleanup
      parameters: [{name: run_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/PurgeRun"}}}}
    delete:
      operationId: cancelCleanupRun
      x-permission: retention.cleanup
      parameters: [{name: run_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses: {"202": {description: cancel requested}}
  /v1/security-levels:
    get:
      operationId: listSecurityLevels
      x-permission: security.level.read
      x-entitlement: security_levels
      parameters:
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
        - {name: first, in: query, schema: {type: integer, default: 50, maximum: 200}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevelPage"}}}}
    post:
      operationId: createSecurityLevel
      x-permission: security.level.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevelInput"}}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevel"}}}}
        "402": {$ref: "#/components/responses/Problem"}
        "409": {description: key exists or limit 200 reached, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/security-levels/defaults:
    get:
      operationId: listSecurityDefaults
      x-permission: security.default.manage
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: "#/components/schemas/DefaultRule"}}}}}}}
    put:
      operationId: putSecurityDefault
      summary: upsert by (scope_type, scope_id)
      x-permission: security.default.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/DefaultRuleInput"}}}}
      responses:
        "200": {description: saved, content: {application/json: {schema: {$ref: "#/components/schemas/DefaultRule"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/security-levels/defaults/{id}:
    delete:
      operationId: deleteSecurityDefault
      x-permission: security.default.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses: {"204": {description: deleted}}
  /v1/security-levels/test:
    post:
      operationId: testSecurityAccess
      summary: Can user X see issue Y, and why (admin troubleshooting; audited at security level)
      x-permission: security.level.read
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [issue, user_id], properties: {issue: {type: string, description: UUID or DQ-123}, user_id: {type: string, format: uuid}}}}}}
      responses:
        "200": {description: result, content: {application/json: {schema: {$ref: "#/components/schemas/TestResult"}}}}
        "404": {$ref: "#/components/responses/Problem"}
  /v1/security-levels/{id}:
    parameters: [{name: id, in: path, required: true, description: UUID or key, schema: {type: string}}]
    get:
      operationId: getSecurityLevel
      x-permission: security.level.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevel"}}}}
        "404": {$ref: "#/components/responses/Problem"}
    patch:
      operationId: updateSecurityLevel
      x-permission: security.level.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevelPatch"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevel"}}}}
        "409": {$ref: "#/components/responses/Problem"}
    delete:
      operationId: deleteSecurityLevel
      summary: archive when in use (query archive=true) or delete when unreferenced
      x-permission: security.level.manage
      parameters: [{name: archive, in: query, schema: {type: boolean, default: false}}]
      responses:
        "204": {description: deleted or archived}
        "409": {description: in use; archive instead, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  /v1/security-levels/{id}/owners:
    put:
      operationId: setSecurityLevelOwners
      x-permission: security.level.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string}}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [owners], properties: {owners: {type: array, maxItems: 50, items: {$ref: "#/components/schemas/Owner"}}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/SecurityLevel"}}}}
  /v1/security-levels/{id}/members:
    parameters: [{name: id, in: path, required: true, schema: {type: string}}]
    get:
      operationId: listSecurityLevelMembers
      x-permission: security.level.read
      parameters: [{name: first, in: query, schema: {type: integer, default: 50, maximum: 250}}, {name: after, in: query, schema: {type: string}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/MemberPage"}}}}
    post:
      operationId: addSecurityLevelMembers
      description: needs security.level.manage OR being an owner of the level
      x-permission: security.level.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [subjects], properties: {subjects: {type: array, maxItems: 100, items: {$ref: "#/components/schemas/Subject"}}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {added: {type: integer}, already_member: {type: integer}, change_group_id: {type: string, format: uuid}}}}}}
        "422": {description: customers/guests as static subjects, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  /v1/security-levels/{id}/members/{member_id}:
    delete:
      operationId: removeSecurityLevelMember
      x-permission: security.level.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string}}, {name: member_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses: {"204": {description: removed}}
  /v1/security-levels/{id}/preview:
    get:
      operationId: previewSecurityLevel
      summary: Who can see this level (groups and roles expanded, paginated)
      x-permission: security.level.read
      parameters: [{name: id, in: path, required: true, schema: {type: string}}, {name: first, in: query, schema: {type: integer, default: 100, maximum: 250}}, {name: after, in: query, schema: {type: string}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/PreviewPage"}}}}
  /v1/security-levels/{id}/impact:
    post:
      operationId: securityLevelImpact
      summary: Dry run of an issue level change (subscribers who lose access, descendants, shares)
      x-permission: security.level.assign
      parameters: [{name: id, in: path, required: true, schema: {type: string}}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [issue_ids], properties: {issue_ids: {type: array, maxItems: 250, items: {type: string}}, cascade: {type: string, enum: [none, children]}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Impact"}}}}
  /v1/issues/batch-security-level:
    post:
      operationId: bulkSetSecurityLevel
      x-permission: security.level.assign
      x-rate-limit-cost: 250
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [issue_ids, level_id], properties: {issue_ids: {type: array, maxItems: 250, items: {type: string}}, level_id: {type: string, format: uuid, nullable: true}, cascade: {type: string, enum: [none, children], default: none}, reason: {type: string, maxLength: 500}}}}}}
      responses:
        "200": {description: per-item results, content: {application/json: {schema: {type: object, properties: {results: {type: array, items: {type: object, properties: {issue_id: {type: string}, ok: {type: boolean}, code: {type: string}}}}}}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/security/access-log:
    get:
      operationId: listSecurityAccessLog
      summary: override_used, access_denied_probe, level/member/default changes
      x-permission: security.audit.read
      parameters: [{name: first, in: query, schema: {type: integer, default: 50, maximum: 250}}, {name: after, in: query, schema: {type: string}}, {name: level_id, in: query, schema: {type: string, format: uuid}}, {name: actor_id, in: query, schema: {type: string, format: uuid}}, {name: event, in: query, schema: {type: string}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/AuditEventPage"}}}}
components:
  responses:
    Problem: {description: problem+json, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, security_level_mismatch, estimate_stale, internal]}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object}
    PageInfo:
      type: object
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: string, nullable: true}, end_cursor: {type: string, nullable: true}}
    AuditEvent:
      type: object
      required: [id, created_at, workspace_seq, action, level, category, outcome]
      properties:
        id: {type: string, format: uuid}
        created_at: {type: string, format: date-time}
        workspace_seq: {type: integer, format: int64}
        actor_type: {type: string}
        actor_id: {type: string, format: uuid, nullable: true}
        actor_label: {type: string, nullable: true}
        on_behalf_of_user_id: {type: string, format: uuid, nullable: true}
        elevation_id: {type: string, format: uuid, nullable: true}
        action: {type: string}
        level: {type: string, enum: [log, security]}
        category: {type: string}
        target_type: {type: string, nullable: true}
        target_id: {type: string, format: uuid, nullable: true}
        target_label: {type: string, nullable: true}
        outcome: {type: string, enum: [success, denied, failure]}
        ip: {type: string, nullable: true}
        user_agent: {type: string, nullable: true}
        request_id: {type: string, nullable: true}
        before: {type: object, nullable: true}
        after: {type: object, nullable: true}
        metadata: {type: object}
        row_hash: {type: string, description: hex}
    AuditEventPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/AuditEvent"}}, page_info: {$ref: "#/components/schemas/PageInfo"}, hidden_row_notice: {type: boolean, description: true when rows about restricted issues were omitted for this viewer; no count}}
    ExportJobRef:
      type: object
      properties: {export_job_id: {type: string, format: uuid}, status_url: {type: string}}
    AuditVerification:
      type: object
      properties:
        id: {type: string, format: uuid}
        status: {type: string, enum: [running, ok, broken, failed]}
        rows_checked: {type: integer, format: int64}
        first_bad_seq: {type: integer, format: int64, nullable: true}
        anchor_mismatch: {type: boolean}
        seq_from: {type: integer, format: int64, nullable: true}
        seq_to: {type: integer, format: int64, nullable: true}
        finished_at: {type: string, format: date-time, nullable: true}
        report: {type: object}
    AuditVerificationPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/AuditVerification"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    AuditAnchor:
      type: object
      properties: {id: {type: string, format: uuid}, anchored_at: {type: string, format: date-time}, seq_from: {type: integer, format: int64}, seq_to: {type: integer, format: int64}, root_hash: {type: string}, row_count: {type: integer, format: int64}, status: {type: string, enum: [pending, written, failed]}, object_lock_until: {type: string, format: date-time, nullable: true}}
    AuditAnchorPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/AuditAnchor"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    AuditSinkInput:
      type: object
      required: [kind, name, config]
      properties:
        kind: {type: string, enum: [s3, webhook], description: "splunk_hec and syslog are added right after launch (D-F22-2)"}
        name: {type: string, maxLength: 80}
        config: {type: object, description: "s3 {bucket,prefix,region,role_arn}; webhook {url}; splunk_hec {url,index,source}"}
        secret: {type: string, writeOnly: true, description: HEC token or webhook HMAC secret; stored enveloped, never returned}
        min_level: {type: string, enum: [log, security], default: log}
        categories: {type: array, nullable: true, items: {type: string}}
        filter_restricted: {type: string, enum: [drop, redact, include], default: drop}
        is_enabled: {type: boolean, default: true}
    AuditSinkPatch:
      allOf: [{$ref: "#/components/schemas/AuditSinkInput"}]
      required: []
    AuditSink:
      type: object
      properties:
        id: {type: string, format: uuid}
        kind: {type: string}
        name: {type: string}
        config: {type: object}
        min_level: {type: string}
        categories: {type: array, nullable: true, items: {type: string}}
        filter_restricted: {type: string}
        is_enabled: {type: boolean}
        cursor_seq: {type: integer, format: int64}
        lag_rows: {type: integer, format: int64}
        last_delivery_at: {type: string, format: date-time, nullable: true}
        last_error_at: {type: string, format: date-time, nullable: true}
        consecutive_failures: {type: integer}
        version: {type: integer}
    RetentionPolicyInput:
      type: object
      required: [target, expected_version]
      properties: {target: {type: string}, team_id: {type: string, format: uuid, nullable: true}, retention_days: {type: integer, nullable: true}, action: {type: string, enum: [purge, archive]}, is_enabled: {type: boolean}, expected_version: {type: integer}}
    RetentionPolicyView:
      type: object
      properties:
        target: {type: string}
        team_id: {type: string, format: uuid, nullable: true}
        retention_days: {type: integer, nullable: true}
        default_days: {type: integer, nullable: true}
        min_days: {type: integer}
        max_days: {type: integer}
        source: {type: string, enum: [policy, setting, plan, system, default]}
        setting_key: {type: string, nullable: true}
        editable: {type: boolean}
        supports_importance: {type: boolean}
        last_estimate: {$ref: "#/components/schemas/Estimate"}
        version: {type: integer}
    Estimate:
      type: object
      properties: {rows: {type: integer, format: int64}, bytes: {type: integer, format: int64}, computed_at: {type: string, format: date-time}, per_table: {type: object, additionalProperties: {type: integer}}}
    MarkImportanceInput:
      type: object
      required: [target, importance]
      properties:
        target: {type: string, enum: [notifications, files, email_messages]}
        importance: {type: string, enum: [normal, not_important, keep]}
        ids: {type: array, maxItems: 1000, items: {type: string, format: uuid}}
        filter: {type: object, description: "older_than_days, min_bytes, mime, sender, notification_type"}
    CleanupInput:
      type: object
      required: [mode, targets]
      properties:
        mode: {type: string, enum: [estimate, execute]}
        targets: {type: array, items: {type: string, enum: [notifications, files, email_messages]}}
        filter: {type: object}
        estimate_id: {type: string, format: uuid}
        acknowledged: {type: boolean}
    CleanupEstimate:
      type: object
      properties: {estimate_id: {type: string, format: uuid}, expires_at: {type: string, format: date-time}, per_target: {type: object, additionalProperties: {type: object, properties: {rows: {type: integer}, bytes_freed: {type: integer, format: int64}, skipped_keep: {type: integer}, in_grace: {type: integer}}}}}
    PurgeRun:
      type: object
      properties: {id: {type: string, format: uuid}, status: {type: string, enum: [queued, running, succeeded, failed, canceled]}, target: {type: string}, rows_purged: {type: integer, format: int64}, bytes_freed: {type: integer, format: int64}, started_at: {type: string, format: date-time, nullable: true}, finished_at: {type: string, format: date-time, nullable: true}}
    LocalizedName: {type: object, minProperties: 1, additionalProperties: {type: string, minLength: 1, maxLength: 80}}
    Owner:
      type: object
      required: [subject_type]
      properties: {subject_type: {type: string, enum: [user, group]}, user_id: {type: string, format: uuid}, group_id: {type: string, format: uuid}}
    Subject:
      type: object
      required: [subject_type]
      properties:
        subject_type: {type: string, enum: [user, group, role, dynamic]}
        user_id: {type: string, format: uuid}
        group_id: {type: string, format: uuid}
        role_id: {type: string, format: uuid}
        dynamic_kind: {type: string, enum: [reporter, assignees, customer_admins_of_issue_customer]}
    SecurityLevelInput:
      type: object
      required: [key, name]
      properties:
        key: {type: string, pattern: "^[a-z][a-z0-9_]{1,31}$"}
        name: {$ref: "#/components/schemas/LocalizedName"}
        description: {type: string, maxLength: 2000}
        color: {type: string, pattern: "^#[0-9a-fA-F]{6}$", default: "#ef4444"}
        icon: {type: string, default: lock}
        position: {type: integer}
        owners: {type: array, items: {$ref: "#/components/schemas/Owner"}}
        members: {type: array, items: {$ref: "#/components/schemas/Subject"}}
    SecurityLevelPatch:
      type: object
      properties: {name: {$ref: "#/components/schemas/LocalizedName"}, description: {type: string}, color: {type: string}, icon: {type: string}, position: {type: integer}, is_active: {type: boolean}, expected_version: {type: integer}}
      required: [expected_version]
    SecurityLevel:
      type: object
      properties:
        id: {type: string, format: uuid}
        key: {type: string}
        name: {$ref: "#/components/schemas/LocalizedName"}
        description: {type: string, nullable: true}
        color: {type: string}
        icon: {type: string}
        position: {type: integer}
        is_active: {type: boolean}
        archived_at: {type: string, format: date-time, nullable: true}
        owners: {type: array, items: {$ref: "#/components/schemas/Owner"}}
        member_count: {type: integer, description: direct rows, not expanded users}
        issue_count: {type: integer, description: only for holders of security.level.read; counts all issues in the level}
        default_rule_count: {type: integer}
        no_external_translation: {type: boolean, description: "translation switched off for issues at this level; read-only here, set with PUT /v1/translation/scope-switches/security-levels/{id} (F24 8.14), D-F24-5"}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    SecurityLevelPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/SecurityLevel"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    MemberPage:
      type: object
      properties: {nodes: {type: array, items: {type: object, properties: {id: {type: string, format: uuid}, subject: {$ref: "#/components/schemas/Subject"}, display: {type: string}, effective_user_count: {type: integer, nullable: true}, added_by_id: {type: string, format: uuid}, created_at: {type: string, format: date-time}}}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    PreviewPage:
      type: object
      properties: {nodes: {type: array, items: {type: object, properties: {user_id: {type: string, format: uuid}, name: {type: string}, via: {type: array, items: {type: string}}}}}, page_info: {$ref: "#/components/schemas/PageInfo"}, dynamic_note: {type: array, items: {type: string, enum: [reporter, assignees, customer_admins_of_issue_customer]}}, override_holders_note: {type: boolean}}
    DefaultRuleInput:
      type: object
      required: [scope_type, scope_id, level_id]
      properties: {scope_type: {type: string, enum: [team, project, issue_type]}, scope_id: {type: string, format: uuid}, level_id: {type: string, format: uuid}}
    DefaultRule:
      allOf: [{$ref: "#/components/schemas/DefaultRuleInput"}, {type: object, properties: {id: {type: string, format: uuid}, scope_name: {type: string}, created_at: {type: string, format: date-time}}}]
    TestResult:
      type: object
      properties: {visible: {type: boolean}, reasons: {type: array, items: {type: string, enum: [unrestricted, level_user, level_group, level_role, dynamic_reporter, dynamic_assignees, dynamic_customer_admin, override, team_privacy_denied, permission_denied, not_a_member]}}, level_id: {type: string, format: uuid, nullable: true}}
    Impact:
      type: object
      properties: {issues: {type: integer}, descendants: {type: integer}, subscribers_losing_access: {type: integer}, shares_orphaned: {type: integer}, notifications_to_remove: {type: integer}, will_run_as_job: {type: boolean}}
```

## 5. Events, notifications, webhooks, realtime

Emitted (all exist in catalogues; `F22-events.md` adds one):
| Area | Events |
|---|---|
| Audit | `audit.exported`, `audit.verified`, `audit_anchor.written`, `audit_anchor.failed`, `audit_sink.created|updated|deleted|delivery_failed` |
| Retention | `retention_policy.updated`, `retention.purge_completed`, `retention.cleanup_executed`, `retention.importance_changed`, `issue.purged`, `notification.deleted`, `system.partition_maintained`, `job.started kind=retention_cleanup`, `job.failed` |
| Security | `security_level.created|updated|archived|member_added|member_removed`, `security_default.set|removed`, `issue.security_level_changed`, `security.override_used`, `security.access_denied_probe`, `subscriber.removed (reason=access_lost)`, `issue.undo_applied (undo_of=security_level)`, `webhook.restricted_access_changed`, **new** `security_level.preview_viewed` |

Consumed: every event flagged `AU` (writes audit rows through `audit.Writer`), `issue.created|updated|moved|deleted` (to maintain defaults/inheritance checks), `member.removed`, `group.archived`, `role.deleted` (member cleanup rows -> `security_level.member_removed cause=...`), `config_version.published` (not used).

Notifications: `system_notice` to admins on `audit.verified (broken)`, `audit_anchor.failed` (after 3 consecutive), `audit_sink.delivery_failed` (after 5), to level owners on level changes (names of levels only to people who can see the level; the body never contains the issue title unless the recipient passes the predicate, RULE-24). Realtime: channel `admin:security-levels` invalidation on `security_level.*` (`RT`), channel `issue:{id}` dropped for users who fail the predicate after a change (RULE-23). Webhooks: restricted events follow S-11 (8.3). SIEM: `events-audit-siem` FIFO.

## 6. Permissions and visibility

### 6.1 Atoms (all existing; none new, so no `F22-permissions.md`)
| Operation | Atom (existing) | Notes |
|---|---|---|
| list/get audit | `audit.read` (scopes W,T,P) | team/project-scoped holders see rows whose `target`'s team is in scope; instance rows never |
| entity trail | `audit.entity.read` | `?target=` only; Team Lead role holds it |
| CSV export | `audit.export` | async export job, audited `security` |
| verify, anchors | `audit.verify` | |
| sinks | `audit.siem.manage` | entitlement `audit_siem` |
| retention read/edit | `retention.read`, `retention.manage` | |
| mark importance, cleanup | `retention.cleanup` | Owner, Admin |
| level list/get/preview/test | `security.level.read` | owners see only own levels (owner shortcut, 02 addendum) |
| level CRUD, owners | `security.level.manage` | |
| members | `security.level.manage` or owner of that level | |
| assign issue | `security.level.assign` (+ `issue.update`) | |
| override | `security.level.override` | effective per `security.admins_see_all` |
| defaults | `security.default.manage` | |
| access log | `security.audit.read` | |
| instance audit | `instance.audit.read` | out of scope (06 instance console) |

Member-type ceiling `internal`; customers/guests get 403 `forbidden` on all F22 routes (and they never learn levels exist: the issue 404 rule).

### 6.2 Visibility behaviour
- **Audit search of restricted targets**: rows with `metadata.restricted=true` are returned only if the viewer passes `security.row_visible` for `target_id` (batch `security.level_visible_ids(ws, uid, ids[])`) or holds the override. Otherwise omitted and the response sets `hidden_row_notice=true` (boolean only, no count). `security.audit.read` holders see level/member/default changes (`security_level.*`, which describe config, not issues).
- **Audit rows never contain issue titles of restricted issues** in `target_label` for `level='log'` rows from non-security domains: the Writer replaces `target_label` with the issue key (e.g. `DQ-12`) when `metadata.restricted`. Keys are not secrets to the audience that can read the row (which is already filtered).
- **Audit level** per op: `security` for sinks, retention edit/cleanup, level manage/assign/override/default, export; `log` for reads, verify, preview.
- **Admin visibility**: Owners and Admins pass the override when `security.admins_see_all=true`. Use is recorded (RULE-20).
- **Customer/guest**: never see levels, lock chips, or counts; a customer-admin dynamic member sees only the issues matched by the dynamic arm, and still passes L2.

### 6.3 Where the predicate is integrated (checklist, binding)
Every row must be ticked in the contract test `security/predicate_coverage_test.go` (section 11). "Frag" = L1b via `authz.SQL`; "Child" = `authz.SQLChild`; "Evt" = event `ctx.security_level_id` filter; "Idx" = level stored in the index payload.

| # | Module / path | Mechanism | Owner unit |
|---|---|---|---|
| 1 | `GET /v1/issues` list, board columns, `POST /v1/issues/query`, `GET /v1/issues/{key}` (404 on miss), counts, `total_count` | Frag | 02/F-issues |
| 2 | Views, view counts, view exports, temp views | Frag | F12 |
| 3 | FTS, trigram, quick search, key lookup, "go to issue", autocomplete (`@issue`, link picker) | Frag before ranking, never after | F12 |
| 4 | Query language `security_level:<key>`, `security_level:none`: filter values listed only for visible levels; unknown/hidden key = same error as unknown key | Frag + level-key resolver limited to visible levels (RULE-17) | F12 |
| 5 | Sub-issue lists, rollups `child_count`, `rollup_*` (S-7 trigger), parent/child tree | Frag + trigger `issues_counters` | 02 |
| 6 | Relations (`blocks`, `duplicate`...), graph/dependency view, "related issues" | placeholder `{restricted:true}` (S-6), graph drops placeholders | 02, F-planning |
| 7 | Comments, comment search, "mentioned me", "my activity", attachments, files by issue, worklogs, checklist, text versions, history (`issue_events`), `GET /v1/events` feed | Child | 02 |
| 8 | Mentions: resolution at render per viewer; notification fan-out | Child + `Filter.CanReceiveMany` | 02, 06 |
| 9 | Notifications create/inbox/digest/push/email body | recipient check at fan-out and again at render (inbox read joins `issues` + L1b); removed when access lost | 06 |
| 10 | Email (outbound replies, threading, customer notifications) | per-recipient render; customer receives only via dynamic arms | 05 |
| 11 | Inbound email creating issue | goes through `ResolveOnCreate` (defaults) | 05 |
| 12 | Webhooks (outgoing), `include_restricted` opt-in, Zapier/automation triggers | Evt (8.3) | 06 |
| 13 | Slack/Teams routing, link unfurls, slash commands, bots | suppressed unless channel bound to level; unfurl performs `row_visible` for the **Slack-linked user**, otherwise no unfurl | F-chat |
| 14 | Rules/automation: actions leaving the workspace blocked for restricted issues; run-as actor evaluated with predicate | S-11 | 06 |
| 15 | Exports (view CSV, workspace export, scheduled exports, API export jobs), report runs | exporter's predicate in the job, evaluated at run time using `run_as_user_id`; override used only if exporter holds it; export audit includes `excluded_restricted: true` | 06, F23 |
| 16 | Embeddings / semantic search / AI summaries / AI context assembly / MCP server | store `security_level_id` in vector row; retrieval Frag-equivalent filter on the vector store (`WHERE level_id IS NULL OR level_id = ANY($levels) ...`); AI never gets restricted text for a non-member | F-ai |
| 17 | Dashboards, widgets, analytics, rollup tables (`security_level_id` dimension), TV, scheduled reports | F23 contract 6.4 | F23 |
| 18 | Roadmap, release notes, KB links, public share links, customer portal | guest principal never member (S-12); `include_restricted` rejected by schema | F-planning, F-kb |
| 19 | SLA reports/timers, worklog/time reports | Child + Frag | F-sla |
| 20 | Customer portal lists/search, customer organisation views | Frag (static arrays empty) + L2 | 05 |
| 21 | Imports/sync (Jira levels mapping, fail-closed `imported_unmapped`) | S-10 | F-import, F17 |
| 22 | Sync engine `GET /v1/sync`, SSE `GET /v1/events`, offline cache | tombstones (6.5) + Frag on changed-id enumeration | F17, F26 |
| 23 | Bulk ops `batch-update`, `merge`, `move team`, `duplicate` | S-5, S-3, rule `security_level_mismatch` | 02 |
| 24 | Trash/archive/purge views (`deleted_at`), undo entries | Frag (trash also hidden) | 02 |
| 25 | Dynamic dashboards "my issues", inbox "assigned to me" | Frag | 02 |
| 26 | Search index / cache keys: cached results keyed with `visibility_hash` incl. override + sorted level arrays | | 04, F12 |
| 27 | Audit search / export / SIEM | rule 6.2 | F22 |
| 28 | `GET /v1/issues/{id}/shares`, share creation | `issue.share.*` refuses restricted issues | 01 |
| 29 | Realtime channels `issue:{id}` subscription authorisation | `row_visible` at subscribe and on `issue.security_level_changed` | F17 |
| 30 | Retention preview/purge listing (files, email) | never lists titles of restricted issues the admin cannot see (RULE-34) | F22 |

### 6.4 Hidden counts contract with F23
- F23 calls `security.viewer_scope(ws, uid)` once per request and passes `Viewer.Security` into `Analytics.Run`. F22 guarantees: (a) `FullLevels` = levels where the viewer matches without a row-level condition; `MixedLevels` = levels reachable only through dynamic arms; (b) `Override=true` iff `$sec_override`; (c) the function reflects `authz_version` (cache key part).
- Result shape fixed by 04 12.10: `visible_count` int, `hidden_count` scalar or null, `hidden.state in (shown, off, unavailable, not_applicable)`. **Never** an array, a per-level figure, a per-dimension breakdown, a level id, or a drill-down link. `hidden_count = greatest(restricted_total - restricted_visible, 0)` computed with `team_id = ANY($permitted_team_ids)`.
- State rules: customer/guest/link/TV and override holders -> `not_applicable`; setting `security.show_hidden_counts=false` -> `off`; spec filters on a sensitive dimension -> `unavailable`. F22 owns the setting toggle UI (9.6 tab "Settings"). The state is `off` at launch (R2-S11, AB-02): the semantic test that `hidden_count` equals ground truth (11.3) applies only if an owner decision reinstates the figure (S1 section 5).
- Cache invalidation: F22 emits events that F23's consumer uses: `issue.security_level_changed`, `security_level.member_added|removed|archived`.

### 6.5 Tombstones for sync (F17/F26)
Problem: a client has a restricted issue cached; the level changes (or membership is removed); the client must drop it **without learning anything new**.
- Producer: on `issue.security_level_changed`, `security_level.member_removed`, group/role membership changes affecting levels, F22 computes affected `(user, issue)` sets via `security.level_member_users` and writes to `sync_tombstones` one row per affected **entity** (not per user): `{entity_type:'issue', entity_id, level_id, sync_id, reason:'access_changed'}`; the same for children (comments, attachments) via the parent id (clients drop by parent).
- Sync response: `GET /v1/sync?since=N` returns `tombstones: [{entity_type, id, sync_id}]` **filtered**: a tombstone is sent to user U only if U's last-known state could contain it, i.e. always send for ids the client lists in `X-Draqen-Known-Ids` (cache manifest hash set; F17) **or** if `level_id IS NOT NULL` and the user fails the predicate **now** (so users who were never members also receive an indistinguishable drop of an id they do not hold = harmless). Clients treat unknown tombstones as no-ops. Reason is always `removed` (no `access_changed`) on the wire.
- Users who **gain** access: producer emits a normal `issue.updated` change for the issue and its children at `sync_id` so they fetch it; no tombstone.
- Offline clients (F26): on reconnect, if `since` is older than tombstone retention (35 days) the server answers `410 resync_required`; the client rebuilds its local DB (drop everything, bootstrap). Local DB stores `security_level_id` per issue only to render the lock chip for users who can see it; bootstrap never contains issues the user fails.
- Cached search/index on the client (F26 local FTS): purge entries on tombstone; fuse test 11.2.
- Client must also purge any pending offline mutation targeting a tombstoned issue: mutation returns `404 not_found`, surfaced as "No longer available".
- Realtime: `RT` consumer sends an `invalidate {type:'issue', id, removed:true}` to sessions of users who now fail; the SSE payload is the same for every unauthorised user and carries no level info.

## 7. Business rules and edge cases (all testable)

### 7.1 Audit
- RULE-1 Every event marked `AU` writes exactly one `audit_log` row in the **same transaction** as the change; if the audit insert fails the change fails (no silent loss).
- RULE-2 Chain: `row_hash = sha256(prev_hash || canonical_json(fields))` (RFC 8785); `workspace_seq` strictly +1 per workspace; gaps are detected by verify. Writers serialise through `UPDATE audit_chain_heads ... RETURNING` (row lock). Retries re-use the idempotency key `request_id + action + target_id` stored in `metadata.idem` (unique partial index per partition) so a retried tx yields one row.
- RULE-3 No UPDATE/DELETE on `audit_log` for any role except `draqen_retention` via `audit.delete_prefix` (needs written anchor covering the prefix); a trigger raises otherwise.
- RULE-4 `before`/`after` are passed through the Redactor allow-list (secrets, tokens, password hashes, `config_enc`, webhook secrets are replaced by `"[redacted]"`); size cap 16 KB, larger diffs are truncated with `metadata.truncated=true` and keys list.
- RULE-5 Merged users: history keeps the old `actor_id` (D-identity-13); display resolves through `users.merged_into_user_id`.
- RULE-6 Anchors: hourly job writes `{v:1, workspace_id, seq_from, seq_to, root_hash, anchored_at, prev_anchor_hash}` only when new rows exist, to S3 key `anchors/<ws>/<yyyy>/<mm>/<dd>/<hh>.json` with Object Lock compliance mode retention >= 1 year; insert `audit_anchors(status='pending')` first, flip to `written` after the S3 `PutObject` returns a `VersionId`; failure -> retry with backoff 3x, then `audit_anchor.failed` and alarm. Anchors never skip: `seq_from = previous seq_to + 1`.
- RULE-7 Verify recomputes hashes in order from the oldest retained row (starting from the anchor root of `seq_from - 1` when the prefix was purged), compares each anchor's `root_hash` with the local row hash at `seq_to` **and** with the S3 object (read via `GetObject` with `VersionId`); status `ok|broken|failed`; `anchor_mismatch` true when local differs from S3. Only one verification per workspace at a time (409). Limits: 5 M rows per run; larger runs resume in chunks (`report.cursor`).
- RULE-8 Search: default window last 30 days when no `from`; max range 366 days per request; `q` uses the GIN index on action+labels; case-insensitive prefix on `actor_label`. Keyset on `(created_at desc, id desc)`.
- RULE-9 CSV export is asynchronous (`export_jobs`), max 1 M rows, plan `export.max_bytes`; file expires with `export_files` retention (7 d); every export writes `audit.exported` with `filter_hash`, `rows`; restricted rows are filtered per RULE in 6.2 and the CSV footer says `restricted rows omitted: yes|no`.
- RULE-10 SIEM: delivery is at-least-once, ordered per workspace, cursor `audit_sinks.cursor_seq`; sinks receive rows with `level >= min_level` and category filter; 5 consecutive failures -> sink auto-disabled with `audit_sink.delivery_failed` + `system_notice`; backoff 1 m, 5 m, 30 m, 2 h; manual re-enable resets. Payload per row: `{v:1, seq, id, ts, ws, actor{type,id,label}, action, level, category, target{type,id,label}, outcome, ip, request_id, before, after, metadata, row_hash, prev_hash}`. Splunk HEC: `Authorization: Splunk <token>`, event JSON wrapped `{time, host, source:"draqen", sourcetype:"draqen:audit", index, event:{...}}`, batch <= 500 rows or 1 MB. Webhook: HMAC-SHA256 header `Draqen-Signature` as 12-api 9. S3: NDJSON gzip objects `prefix/<ws>/<yyyy>/<mm>/<dd>/<seq_from>-<seq_to>.ndjson.gz` via cross-account role (`role_arn`, external id = workspace id).
- RULE-11 SIEM and restricted rows: `filter_restricted` default `drop` (S1 events at `level=security` that name an issue are redacted to `{issue_id, key}`; `security.override_used` etc. are sent as is because they carry no issue titles).

### 7.2 Issue security levels
- RULE-12 Setting, changing or removing an issue's level needs `security.level.assign`; removal requires `reason` (3..500 chars). Missing -> `422 validation_failed` `fields[].code = reason_required`.
- RULE-13 Level `key` immutable `^[a-z][a-z0-9_]{1,31}$`; `name` jsonb must contain the workspace default language; max 200 levels; archive allowed always; delete allowed only if no issue, default rule or event references it, else `409 conflict` "archive instead".
- RULE-14 Archived level: cannot be assigned or used in a new default; enforcement unchanged; members editable; can be reactivated (`is_active=true`).
- RULE-15 Static members are internal only (`422` for customers/guests, `validation_failed`, i18n `security.err.internal_only`); dynamic `reporter` and `customer_admins_of_issue_customer` may match customers.
- RULE-16 Owners manage members of their own level but cannot rename, archive, assign issues, or see issues; ownership alone grants no viewing.
- RULE-17 A user who is not allowed to read a level never sees its key/name anywhere: pickers, filter value lists, query-language autocompletion, API errors (`security_level:hr` for an invisible level returns the generic "unknown value" error identical to a nonexistent key), saved view filters (value shown as "restricted level").
- RULE-18 Defaults (02 3.28.5, R3B-S3): resolution order parent > explicit > default rule (team scope in the first release; `project > issue_type > team` after first release); a default level **always applies**: the system sets it, the creator needs no membership and sees the key plus a "restricted to <level>" confirmation (no `security_default_skipped` warning).
- RULE-19 Level change effects (S-4) in one tx: update row/version, remove subscribers who fail the predicate, drop pending notifications/inbox rows of those users, re-contribute rollups, emit event, audit `before/after {security_level_id,key,name}`, notify owners of old/new levels, store undo entry. Cascade `children` > 200 descendants runs as job `issues.apply_security_level` with progress, otherwise inline.
- RULE-20 Override: `$sec_override = holds(security.level.override) AND (base_role=owner OR admins_see_all) AND NOT view_as`. With `admins_see_all=false` Admins are re-evaluated within 1 s (`authz_version` bump). Any returned row admitted solely by override produces `security.override_used` (first use per session immediate, then aggregated per (actor, resource kind, level) per 15 min). Dashboards/hidden counts do not use the override for counting the hidden number (`not_applicable`).
- RULE-21 Deny wins: an explicit deny on `issue.read` hides the issue even from override holders.
- RULE-22 `security.log_probes` (default false): when true, a non-member requesting an existing restricted key yields the normal 404, then (after response, outbox) `security.access_denied_probe` rate-limited 1/(actor,issue)/h and 60/actor/h; no UI feedback to the requester.
- RULE-23 Losing access takes effect for: next request (HTTP), realtime channel drop within 5 s, notification fan-out immediately, outbound webhooks immediately, sync tombstones on next sync, AI retrieval immediately (same predicate), exports already generated are **not recalled** (they were legitimate at the time; documented).
- RULE-24 Notification bodies are rendered per recipient after the predicate check; a recipient who fails gets nothing (not even "an issue was updated").
- RULE-25 Merge across levels `409 security_level_mismatch` unless actor holds assign; target level wins.
- RULE-26 Sub-issue creation inherits parent level (creator-visibility rule); reparenting never changes level; children contribute to parent rollups only if same level or null (S-7). A **restricted child of an unrestricted parent**: parent rollups exclude it for everyone (including admins), the parent's sub-issue list shows it only to those who pass the predicate.
- RULE-27 Level membership edits take effect <= 1 s (authz_version bump) and the unit tests assert the next request after commit.
- RULE-28 Entitlement lapse: management endpoints return `402 entitlement_required` (`feature: security_levels`); enforcement continues; reads of levels are still allowed (no new levels).
- RULE-29 Blueprint apply: `security_levels` blueprint part is empty by default; apply is idempotent by `key`; members only `role` or `dynamic` references (never users/groups).
- RULE-30 `issue.security_level_changed` is an `IE` event; its `payload.ctx.security_level_id` is the level at event time; restricted events are never fanned out to non-opted webhooks; `audit_log` rows for restricted issues set `metadata.restricted=true`.
- RULE-31 Import (S-10): unmapped source level -> quarantine level `imported_unmapped` (auto-created, no members; override holders only), never public; sync write that lowers restriction -> `conflict` unless the connector actor holds assign.
- RULE-32 Concurrency: level edits use `expected_version`; membership add/remove uses row-level unique constraints (idempotent: adding an existing subject returns `already_member`); two concurrent level changes on one issue resolve by issue `version` (loser gets `409 conflict`).
- RULE-33 Tenant isolation: all queries carry `workspace_id`; level ids from another workspace respond 404.

### 7.3 Retention
- RULE-34a Retention matrix (batch 20; `data-model/06` 14.1, 14.3, 14.5, DEC-3): the matrix is the 06 14.1 table: class S (outbox 7 d, consumer_inbox 2 d, change_log 30 d, sync_log 30 d), class M (90 d fixed: rule_runs, rule_run_actions, webhook_deliveries, webhook_event_payloads, receipts, notification_deliveries, mcp_usage_log), class L (notifications 13 months, audit by plan, issue_events per 02). Per-workspace knobs exist only for `notifications_read` and `audit_log` plus five named exceptions (`deleted_items`, `email_raw`, `closed_issue_archive`, `identity.access_reviews`, `issue_events.detach`); every other target is fixed (owner decision R5, batch 55; all numbers provisional until counsel review, B50-9). Receipts (`incoming_webhook_receipts`, `integration_event_receipts`) are class M 90 d, `idempotency_keys` are 24 h (35 d for scope `system` limiter receipts), `sync_tombstones` 35 d. **Legal hold:** batch purge skips held rows and the partition drop copies held rows out first; hold is workspace-wide (D-F22-3). `audit_payloads` (name and email snapshots, deletable) is separate from the immutable audit chain; it follows the `audit_log` policy and has no second setting (no `audit.payload_days`, owner decision R6, batch 55); `notification_keeps` holds `importance='keep'` marks. The legal wording in the UI is "needs counsel review"; no sentence claims compliance. Ids are opaque in audit rows.
- RULE-34 Single source: values for `deleted_items`, `notifications_read`, `email_raw` live in settings (`issues.trash_retention_days`, `retention.notification_days`, `retention.email_raw_days`); `PUT /v1/retention-policies` for these targets returns `422 validation_failed` code `use_setting` with `setting_key`; the UI edits through 03's API and shows `source: setting`.
- RULE-35 Bounds from 14.1; `audit_log` retention limited by plan `audit.retention_days` (Plus 1 y, Enterprise up to 7 y; Free/Pro: page read-only, fixed system retention shown). Lowering a policy requires a fresh estimate (< 1 h old) displayed in the confirm dialog; saved `last_estimate`.
- RULE-36 Purge jobs batch 5 000 rows, 200 ms pauses, resumable by `purge_runs.cursor`; per-workspace shorter retention uses batched DELETE; partition drop/detach only when `range_to <= now() - max(effective retention across workspaces)` (D-auto-8); `audit_log` prefix deletion only up to an anchored `seq_to` and keeps the chain starting at `seq_from-1` anchor.
- RULE-37 `keep` is exempt from every age job and from cleanup; `not_important` is **not** purged earlier by age; "delete not important" deletes only `not_important` rows with `marked_at <= now() - 24 h`, not under `legal_hold`, not `keep`.
- RULE-38 Execute needs `estimate_id` < 1 h old, same filter hash, `acknowledged=true`; else `409 estimate_stale`. Idempotent per `purge_runs.id`; resumable; cancel stops after the current batch.
- RULE-39 Files estimate = object bytes + derived text + versions; email estimate = raw S3 objects; notifications = rows (bytes approximated by avg row size from `pg_stats`).
- RULE-40 Preview never lists titles/keys of restricted issues the admin cannot see; aggregated counts only, and a "includes N items from issues you cannot access" note appears without N when `retention.cleanup` holder lacks override (shown as "some").
- RULE-41 Marking: users mark own notifications (no atom beyond baseline); admins with `retention.cleanup` mark any markable target items, single or bulk (filter or ids <= 1000/req, filter bulk capped 100 000 rows/req); comments and issues are not markable (`422 not_markable`); bulk marking audited as count + filter.
- RULE-42 Deleting a file referenced by an issue removes the attachment row and leaves a tombstone placeholder "file removed by retention" in the issue (history shows `attachment.removed` by `system`); deleted `notifications`/`email_messages` emit `notification.deleted` and `email_message.deleted` batches (no per-row events above 100 rows).
- RULE-43 Legal hold (`workspaces.legal_hold=true`, D-F22-3): all purge jobs skip the workspace and `purge_runs.status='failed'` with `error='legal_hold'`; set only through instance console.
- RULE-44 Limits: a workspace may run one cleanup at a time (409), 10 cleanup executes/day.

## 8. Backend design

### 8.1 Package layout (small files, each handler <= ~80 lines)
```
internal/audit/
  writer.go            // Write(ctx, tx, ws, Row): calls SQL audit.write
  redactor.go          // allow-list redaction, 16 KB cap
  canonical.go         // RFC 8785 canonical JSON, hash helper (shared with verifier)
  searcher.go          // Query -> SQL builder (parameterised)
  visibility.go        // restricted-row filtering (6.2)
  export_job.go        // CSV stream
  verify/verifier.go   // chain walk
  verify/anchorcheck.go// compare with S3 version
  anchor/job.go        // tick-audit-anchor
  anchor/s3.go         // PutObject with ObjectLockMode COMPLIANCE
  siem/dispatcher.go   // queue consumer events-audit-siem
  siem/s3.go siem/webhook.go siem/splunk.go siem/cursor.go
  http/list.go get.go export.go verify.go anchors.go sinks_crud.go sinks_test.go
internal/retention/
  service.go estimate.go policies.go importance.go cleanup.go
  jobs/tick_retention.go jobs/purge_age.go jobs/purge_not_important.go jobs/partitions.go
  purgefn/{files,email,notifications}.go   // call each owner's purge_fn
  http/policies.go estimate.go importance.go cleanup.go
internal/security/
  service.go levels.go owners.go members.go preview.go defaults.go assign.go resolve_create.go test_access.go
  filter.go            // Filter interface for webhooks/notifications/AI
  viewer_scope.go      // for F23
  tombstones.go        // sync producer
  jobs/apply_level.go  // issues.apply_security_level
  http/levels.go members.go preview.go defaults.go test.go impact.go bulk_assign.go access_log.go
```
UI: `src/features/audit/`, `src/features/retention/`, `src/features/security-levels/` (section 9).

### 8.2 Key algorithms and SQL
**Audit write (SQL function, executed in caller tx)**
```sql
CREATE FUNCTION audit.write(ws uuid, r audit_row) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER AS $$
DECLARE head audit_chain_heads%ROWTYPE; h bytea; n bigint; ts timestamptz := now();
BEGIN
  INSERT INTO audit_chain_heads(workspace_id,last_seq,last_hash,updated_at)
    VALUES (ws,0,digest('draqen-audit-genesis'||ws::text,'sha256'),ts) ON CONFLICT DO NOTHING;
  SELECT * INTO head FROM audit_chain_heads WHERE workspace_id=ws FOR UPDATE;
  n := head.last_seq + 1;
  h := digest(head.last_hash || audit.canonical(r, ws, n, ts), 'sha256');
  INSERT INTO audit_log(id,created_at,workspace_id,workspace_seq,prev_hash,row_hash, /*...*/)
    VALUES (r.id, ts, ws, n, head.last_hash, h /*...*/);
  UPDATE audit_chain_heads SET last_seq=n,last_hash=h,updated_at=ts WHERE workspace_id=ws;
  RETURN n;
END $$;
```
`audit.canonical` must equal the Go `canonical.go` output byte for byte (shared golden vectors, unit U-2). Hot-spot: row lock per workspace serialises writers; audit rate is low. If a workspace exceeds ~50 audit writes/s sustained, enable **batched writes** (D-F22-5): events emitted inside bulk jobs (imports) pass a `Writer.WriteBatch` that takes the lock once per batch.

**Search SQL (keyset)**
```sql
SELECT a.* FROM audit_log a
WHERE a.workspace_id = $1 AND a.created_at >= $from AND a.created_at < $to
  AND ($actor IS NULL OR a.actor_id=$actor) AND (cardinality($actions)=0 OR a.action = ANY($actions))
  AND ($level IS NULL OR a.level=$level)
  AND ($q IS NULL OR to_tsvector('simple', a.action||' '||coalesce(a.actor_label,'')||' '||coalesce(a.target_label,'')) @@ plainto_tsquery('simple',$q))
  AND ($scope_teams IS NULL OR a.metadata->>'team_id' = ANY($scope_teams))      -- team/project scoped audit.read
  AND ( NOT (a.metadata ? 'level_id') OR $sec_override
        OR (a.metadata->>'level_id')::uuid = ANY($sec_levels)
        OR security.row_visible($1,$uid,$mt,a.target_id) )                       -- restricted target rows only
  AND (a.created_at, a.id) < ($cur_ts, $cur_id)
ORDER BY a.created_at DESC, a.id DESC LIMIT $n + 1;
```
Uses `(workspace_id, created_at desc, id desc)` or the narrower filter indexes. `security.row_visible` is acceptable here because audit searches are bounded (not a list path of issues), documented exception to 02's "never on list paths" and marked `-- predicate-ok: audit-bounded` for the coverage test.

**Anchor job** (every hour, one job per workspace with new rows): read head `(last_seq,last_hash)` under `FOR SHARE`, insert `pending`, `PutObject(IfNoneMatch:*, ObjectLockMode: COMPLIANCE, ObjectLockRetainUntilDate: now()+retention)`, update `written`, emit `audit_anchor.written`. The S3 key is idempotent per hour. The anchor body hash chain: `prev_anchor_hash`.

**Verify**: stream rows in `workspace_seq` order in pages of 10 000, recompute hash, track `first_bad_seq`; checks gap-free; for each anchor in range: local `row_hash@seq_to == anchor.root_hash` and `S3.GetObject(version_id).root_hash == anchor.root_hash`; writes `audit_verifications`; on `broken` emits `audit.verified(result=broken, first_broken_seq)` -> `system_notice` and ops alarm.

**SIEM dispatcher**: consumer of `events-audit-siem`; per sink `cursor_seq`; reads `audit_log WHERE workspace_seq > cursor ORDER BY workspace_seq LIMIT 500`, applies filter + `filter_restricted`, sends, advances cursor only on 2xx; exponential backoff; dead sink flagged. Secrets decrypted via envelope (KMS) in memory only.

**Retention tick** (daily 02:00 UTC `tick-retention`): for each workspace and target with policy (or default): create `purge_runs(kind='age', mode='execute')`, call the target's purge function with the cutoff computed from effective days (`min(plan limit, policy)`); `partitions` job manages partitions; emits `retention.purge_completed` with `counts_by_table`. Default for targets lacking a row = default days from `retention_targets`.

**Purge-not-important**:
```sql
-- estimate (files)
SELECT count(*), coalesce(sum(size_bytes + coalesce(extracted_bytes,0)),0)
FROM files WHERE workspace_id=$1 AND importance='not_important' AND status='uploaded'
  AND marked_at <= now() - interval '24 hours' AND NOT legal_hold;     -- index (workspace_id, importance, created_at)
-- execute batch
WITH b AS (SELECT id FROM files WHERE workspace_id=$1 AND importance='not_important' AND marked_at <= now()-interval '24 hours'
           AND (created_at,id) > ($c_ts,$c_id) ORDER BY created_at,id LIMIT 5000 FOR UPDATE SKIP LOCKED)
UPDATE files f SET status='deleted', deleted_at=now() FROM b WHERE f.id=b.id RETURNING f.id, f.size_bytes;
```
Then S3 object deletion by the `files.purge` job; `bytes_freed` is summed from returned rows. A row that turned `keep` between estimate and execute is skipped (`importance` re-checked in the WHERE) and counted in `skipped_keep`.

**Security: assign (S-4)** pseudocode
```go
func (s *service) AssignIssue(ctx, tx, a, id, level *uuid.UUID, cascade Cascade, reason string) (AssignResult, error) {
  require(a.Can(ctx, "security.level.assign"), a.Can(ctx, "issue.update"))
  iss := lockIssue(tx, id)                  // SELECT ... FOR UPDATE, with L1b so a non-visible issue is 404
  if level == nil && reason == "" { return reasonRequired }
  if level != nil { lv := getLevel(tx, *level); if !lv.IsActive { return validation } }
  setLocal(tx, "app.security_assign", "on") // guard trigger
  update issues set security_level_id=$level, version=version+1 ...
  lost := subscribersFailingPredicate(tx, id, level)  // security.level_member_users diff
  removeSubscribers(tx, lost, reason="access_lost"); dropNotifications(tx, lost, id)
  recontributeRollups(tx, id)               // S-7
  if cascade==Children { enqueueOrInline(descendants(id)) }
  emit(tx, IssueSecurityLevelChanged{...removed_subscriber_ids: lost})
  audit.Write(tx, row{Action:"issue.security_level_changed", Level:"security", Before/After})
  undo.Record(tx, "security_level", before)
  tombstones.Produce(tx, id)                // 6.5
}
```
**Restricted event filter (webhooks etc.)**: `EventRestricted(e) = e.Ctx.SecurityLevelID != nil || e.UpdatedFrom.SecurityLevelID != nil`. Delivery: if restricted -> only to webhooks with `include_restricted=true` whose creator `CanSeeLevel` **now** (re-check per delivery), else suppress and write `audit` `webhook.restricted_suppressed` aggregated per hour per webhook (log level).

### 8.3 Transactions, outbox, jobs, schedulers
- Audit rows, config change, outbox events are in one tx (RULE-1).
- Jobs: `tick-audit-anchor` (hourly), `audit.verify` (on demand), `audit.export` (export job), `tick-retention` (daily), `system.partitions` (daily), `retention.purge_not_important` (manual), `issues.apply_security_level` (on demand), `security.reconcile_levels` (nightly: verifies RLS guard and `issues_counters` against recomputed rollups for issues with a level; alerts on drift).
- Queues: `jobs-maintenance` (retention, anchor, verify), `events-audit-siem` (FIFO).
- Hot indexes relied on: audit list `(workspace_id, created_at desc, id desc)`, `(workspace_id, workspace_seq)`; `ix_issues_security`, `ix_issues_security_team`; files `(workspace_id, importance, created_at) WHERE importance <> 'normal'`.

## 9. UI design

Features: `src/features/audit/`, `src/features/retention/`, `src/features/security-levels/` (admin), plus small integrations in `src/features/issue-detail/` (lock chip), `src/features/issue-create/` (default level), `src/features/bulk/` (bulk set level). Admin nav: Admin > Data > Audit log, Retention; Admin > Workspace security > Issue security levels (page spec 9.6). All admin pages are lazy chunks (ADR-012); admin config reads are **server-fetched with TanStack-style cache**, not part of the offline sync store, except the lock chip data on issues (a `security_level_id` field on the issue entity).

### 9.1 Components (all with states loading/empty/error/forbidden/offline)
| Component | Props | Notes |
|---|---|---|
| `AuditPage` | `{}` | filter bar + virtualised table + detail drawer; forbidden state when no `audit.read` |
| `AuditFilterBar` | `{value: AuditQuery, onChange}` | actor picker, action multi-select (catalogue prefixes), category chips, level toggle, outcome, IP, date range presets, search `q`; URL-synced |
| `AuditTable` | `{rows, onLoadMore, onOpen}` | keyset infinite scroll, row height 40, columns: time, actor, action, target, outcome, level badge, "restricted rows omitted" banner when `hidden_row_notice` |
| `AuditDetailDrawer` | `{id}` | before/after diff (JSON tree with redaction markers), hash and prev_hash (copy), request id |
| `AuditExportDialog` | `{query}` | confirms filters, starts async export, shows job link |
| `VerifyPanel` | `{}` | "Verify chain" button, progress, last result, anchors table, mismatch explanation, link to verifications history |
| `SiemSinksPanel` | `{}` | list + `SinkDialog` (kind-specific forms), test button, status chip, lag, enable/disable |
| `RetentionPage` | `{}` | table of targets with value editor (setting-sourced rows show "set in Settings" with inline edit), estimate button, storage usage |
| `RetentionEditDialog` | `{target, current}` | numeric input with bounds, shows estimate (rows, bytes) before save, warns when lowering |
| `ImportanceCleanupPanel` | `{}` | tabs notifications / files / email; filter, "Mark not important", counts, `Estimate bytes freed`, execute dialog with acknowledgment checkbox, run progress |
| `SecurityLevelsPage` | `{}` | see 9.6 |
| `LockChip` | `{levelId, size}` | issue sidebar/list; tooltip with level name (only if the viewer can read the level, else generic "Restricted") |
| `SecurityLevelPicker` | `{value, onChange, disabled}` | create/triage dialogs; lists only visible levels; shows default prefilled |
| `BulkSetLevelDialog` | `{issueIds}` | impact dry-run (`/impact`), cascade choice, reason |

### 9.2 Sync-store and data
- Issue entity gains `security_level_id` (nullable). Present only for issues the user can see; no server-side leak. `LockChip` reads level meta from a small `securityLevels` query (id, key, name, color, icon) filtered to levels the viewer may read; unreadable id renders "Restricted" with generic lock.
- Admin pages use server queries: `GET /v1/audit-events`, `/v1/retention-policies`, `/v1/security-levels...`; no local indexes. Cache keys include `authz_version` hint header (`X-Authz-Version`); invalidated on realtime `admin:security-levels` event.
- Mutations: audit sink toggle (optimistic, rollback on error), retention save (pessimistic after estimate), level CRUD (optimistic for rename/colour/order, pessimistic for archive/assign), issue level change: **pessimistic with confirm** dialog showing impact (`/impact`); never optimistic because side effects (subscribers, rollups) are server-computed. On success the issue is updated locally and if the **current user** no longer sees it (rare, owner removing own access) the detail view navigates back with toast "You no longer have access to this issue".
- Server fallbacks: search/filter on audit always server; the pseudo-offline state shows cached last page read-only with "Offline" banner and disables export/verify/save.

### 9.3 Keyboard (references `08-keyboard-shortcuts.md`)
`g a` open Audit log (admin), `/` focus audit search, `j/k` move rows, `Enter` open drawer, `Esc` close, `e` export dialog, `v` verify panel; Issue security levels page: `n` new level, `/` filter, `Enter` open level, `m` add member. Issue: `Shift+L` opens "Set security level" when user holds assign. Register with the global shortcut registry; no conflicts with existing (checked against 08: `g a` is free, if taken use `g u`; D-F22-6).

### 9.4 i18n keys (namespace `audit.*`, `retention.*`, `security.*`; must be added to `en` and pseudo-locale)
`audit.title`, `audit.filter.actor|action|category|level|outcome|ip|date|search`, `audit.empty`, `audit.restricted_omitted`, `audit.export.title|start|queued|footer_omitted`, `audit.verify.title|run|running|ok|broken|failed|anchor_mismatch|first_bad_seq|history`, `audit.anchor.title|status.pending|written|failed`, `audit.sink.title|kind.s3|webhook|splunk_hec|test|ok|failed|lag|autodisabled|restricted_policy.drop|redact|include|include_warning`, `retention.title|target.<key>|source.setting|policy|plan|system|edit|estimate|rows|bytes|lowering_warning|saved|use_setting`, `retention.importance.normal|not_important|keep|mark|bulk_mark|marked`, `retention.cleanup.title|estimate|bytes_freed|rows|skipped_keep|grace|ack|execute|running|done|stale|legal_hold|restricted_note`, `security.levels.title|new|archive|reactivate|delete|in_use|members|owners|defaults|preview|test|settings|access_log|empty`, `security.chip.restricted|level_named`, `security.assign.title|reason|cascade.none|children|impact.subs|impact.descendants|impact.shares|confirm|removed_access_toast`, `security.default.skipped_notice`, `security.err.internal_only|reason_required|mismatch|key_taken|limit_reached|not_found`, `security.settings.admins_see_all|admins_see_all_help|show_hidden_counts|log_probes`.

### 9.5 Accessibility, responsive, smoothness, Shadow DOM
- Tables: `role="grid"`, row `aria-selected`, keyboard nav above, live region announces "n more rows loaded"; drawer is a dialog with focus trap and `Esc`; diff colours are never the only signal (+/- glyphs); lock chip has `aria-label="Restricted: <level name>"` or "Restricted"; level colour contrast >= 4.5:1 against chip background (colour picker warns).
- Responsive: <= 768 px the audit table collapses to cards (time, action, actor, outcome); level editor is a full-screen sheet; filters in a bottom sheet.
- Smoothness (ADR-012): table virtualisation (window 60 rows), no layout shift on loading (skeleton rows of fixed 40 px), debounce search 250 ms, export/verify progress via SSE not polling (poll fallback 3 s), no blocking spinners > 150 ms without skeleton. Preview lists virtualised (<= 250 per page).
- Shadow DOM (embedded widget, ADR-003): admin pages are **not** embedded; the lock chip and picker work inside the Shadow DOM using CSS custom properties, no global `document.querySelector`, popovers rendered into the shadow root's portal; tests run in Shadow mode (U-26).

### 9.6 Page spec: `ui/admin-security-levels.md` (written here; U-27 copies it into that file)

**Purpose**: Jira-style named confidentiality levels. Route `/admin/security-levels` (owner-approved Dec 5 2026, batch 44, B44-19; the earlier text said `/admin/security/levels`), nav Admin > Workspace security > Issue security levels. Entitlement `security_levels` (Plus; lapsed workspace shows banner "Restrictions stay enforced; creating or editing levels needs Plus", read-only). Access: `security.level.read` (owners see only their levels), edit controls require `security.level.manage` (or owner for members).

**Layout**: left list of levels (name, colour chip with icon, `N issues` badge, `archived` filter toggle), right detail with tabs: **Overview**, **Members**, **Defaults**, **Preview and test**, **Access log**, and a top-level tab **Settings** next to the list.

| Tab | Content | Actions |
|---|---|---|
| Overview | **translation switch** (toggle "Allow content translation for issues at this level", off = `no_external_translation`; calls the F24 endpoint, confirm dialog with the number of affected issues, audit `security`), key (immutable after create), names per workspace language (add language), description, colour (palette + contrast warning), icon, position (drag order), owners (users and groups), counts (issues, direct members, default rules), created by | Rename, edit, **Archive** (warns: stays enforced on N issues; reactivate later), **Delete** (only when unused) |
| Members | table of subjects: user, group, role, dynamic (`Reporter`, `Assignees`, `Customer admins of the issue's customer`) with "effective users" count for group/role; add dialog with tabs Person / Group / Role / Dynamic (customers/guests not selectable for static types; hint explains) | Add, remove, bulk add (paste emails -> resolves internal users; unknown listed as errors); owner shortcut hides everything but Members tab for non-managers |
| Defaults | one table across levels: scope (Team / Project / Issue type) -> level; filter by scope; add rule (picker), remove | `security_default.set|removed`; shows warning icon if a rule's level has no members (everyone creating would be skipped unless override) |
| Preview and test | "Who can see this level": paginated expanded users with `via` chips (group/role/direct); notes for dynamic subjects ("plus the reporter and assignees of each issue"); override note ("Owners and Admins can see all levels because Security setting is on"); **Test an issue**: input key + user picker -> result with reasons (`TestResult.reasons`) | Each preview opens emits `security_level.preview_viewed` |
| Access log | `override_used`, `access_denied_probe`, level/member/default changes; filters by level, actor, event, dates; links to audit drawer | needs `security.audit.read` |
| Settings (workspace) | toggles: `security.admins_see_all` (default on; turning off asks confirmation showing which admins will lose access, via preview of count), `security.show_hidden_counts` (default **false**, reserved, not launched, R2-S11), `security.log_probes` (default off) | saved via settings API, audited, takes effect <= 1 s |

**States**: loading skeleton; empty (no levels): illustration + "Create your first level" and template buttons (Confidential, HR, Legal, Security incident) that prefill names and dynamic members (`reporter`, `assignees`) but not people; error with retry; forbidden shows "Ask an admin" (no list of levels); offline read-only.

**Dialogs**: *Create level* (key auto-slug from name, editable until saved; names; colour; icon; owners; initial members); *Archive confirm* (type level key); *Remove member* (shows `effective users who lose access: N` via `POST /impact`-like estimate computed server side as part of `DELETE` precheck `?dry_run=true`, D-F22-7 simple: count is shown on confirm using preview diff); *Admins-see-all off confirm*.

**Issue-side UI**: sidebar field "Security level" with lock chip + level name (for those who can read the level; others see "Restricted" or nothing when unrestricted); change via picker (assign holders only) -> impact dialog (`/impact`) -> reason (mandatory when removing) -> confirm. Create/triage dialogs show the default level (`SecurityLevelPicker` prefilled, disabled for non-assigners, tooltip "Set by your admin"). List views: optional "Security" column and filter `security_level` (values = visible levels + `none`). Bulk: toolbar "Set security level" for admins.

**Accessibility/keyboard**: as 9.3 and 9.5; list uses roving tabindex; every colour chip also shows an icon and text.

## 10. Work units

Side: api/ui/infra/docs. Sizes S/M/L. "Par" = can run in parallel with.

**Security level launch slice (R3B-S3, S1 section 4).** First release: levels with `user`, `group`, `role` members; single atom `security.level.assign`; default rule at team scope; per-issue override audit; lockout preflight; level lifecycle. **After first release (flag off, not built in the first release; the parts inside U-13 to U-16, U-23, U-24 are tagged `after` and split into new numeric units when scheduled):** dynamic member arms (`reporter`, `assignees`, `customer_admins_of_issue_customer`), default rules at project and issue-type scope, per-level team applicability, Slack and Teams channel binding, the `security.access_denied_probe` event, the "who can see this level" preview beyond a plain member list, and the customer visibility arm. U-14 (preview and test access) ships the plain member list only in the first release.

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Par |
|---|---|---|---|---|---|---|---|---|
| U-1 | audit.write SQL + canonical JSON (Go+SQL golden vectors) | api |  | `migrations/F22_001_audit_functions.sql`, `internal/audit/canonical.go`, `internal/audit/canonical_test.go`, `testdata/audit_vectors.json` | 06 0007 tables | 50 golden vectors hash identically in Go and SQL; seq strictly increments under 20 concurrent writers | M | U-9,U-13 |
| U-2 | Audit Writer + Redactor | api |  | `internal/audit/writer.go`, `redactor.go`, `writer_test.go` | U-1 | secrets redacted; > 16 KB truncated; failing audit insert rolls back the caller tx (RULE-1) | S | U-3 |
| U-3 | Immutability: grants, triggers, `audit.delete_prefix` | infra |  | `migrations/F22_001b_audit_immutability.sql`, `internal/audit/immutability_test.go` | U-1 | UPDATE/DELETE as app role fails; `draqen_retention` can delete only anchored prefix | S | U-2 |
| U-4 | Audit searcher + REST list/get | api |  | `internal/audit/searcher.go`, `visibility.go`, `http/list.go`, `http/get.go` | U-1, F23 predicate fn R-5 | keyset correct; filters; restricted rows hidden; p95 < 150 ms @ 5 M rows | M | U-5,U-6 |
| U-5 | Audit CSV export job | api |  | `internal/audit/export_job.go`, `http/export.go` | U-4, 06 export_jobs | 1 M rows streamed < 60 s; `audit.exported` written; footer note | M | U-6 |
| U-6 | Anchor job + S3 Object Lock writer | api/infra |  | `internal/audit/anchor/job.go`, `s3.go`, `infra/s3-audit-anchors.yaml` | U-1 | hourly anchor only when new rows; Object Lock compliance verified in Floci; `audit_anchor.failed` after 3 retries | M | U-4 |
| U-7 | Verify tool + REST | api |  | `internal/audit/verify/verifier.go`, `anchorcheck.go`, `http/verify.go`, `http/anchors.go` | U-1, U-6 | tampered row detected with `first_bad_seq`; anchor mismatch flagged; purge-prefix chain verifies from anchor | M | U-8 |
| U-8 | SIEM dispatcher and sinks (s3, webhook) + sinks REST | api |  | `internal/audit/siem/{dispatcher,s3,webhook,cursor}.go`, `http/sinks_crud.go` | U-1, 06 audit_sinks | ordered at-least-once; cursor survives crash; 5 failures auto-disable; secrets never returned | L | U-7 |
| U-9 | Retention service: policies, estimate, REST | api |  | `internal/retention/service.go`, `policies.go`, `estimate.go`, `http/policies.go`, `http/estimate.go` | 06 retention tables, 03 settings API | setting-sourced targets reject PUT with `use_setting`; bounds enforced; estimate cached into `last_estimate` | M | U-1 |
| U-10 | Retention tick + purge age jobs + partitions | api |  | `internal/retention/jobs/tick_retention.go`, `purge_age.go`, `partitions.go` | U-9, U-3 | batches 5 000/200 ms; resume after kill; `keep` exempt; audit prefix delete only up to anchor; `retention.purge_completed` counts | L | U-11 |
| U-11 | Importance marking + purge_fn adapters | api |  | `internal/retention/importance.go`, `purgefn/{files,email,notifications}.go`, `http/importance.go` | U-9, owners' columns | not_markable for comments/issues; bulk caps; audit count | M | U-10 |
| U-12 | Cleanup estimate/execute job + REST | api |  | `internal/retention/cleanup.go`, `jobs/purge_not_important.go`, `http/cleanup.go` | U-11 | stale estimate 409; 24 h grace; skips keep/legal hold; resumable; bytes_freed matches storage delta in test | L | U-13 |
| U-13 | Security service: levels/owners/members/defaults + REST | api |  | `internal/security/{service,levels,owners,members,defaults}.go`, `http/{levels,members,defaults}.go` | 02 tables, 01 authz | RULES 13-16, 29, 33; owner shortcut; internal-only static subjects | L | U-1 |
| U-14 | Preview + test access + impact | api |  | `internal/security/preview.go`, `test_access.go`, `impact.go`, `http/{preview,test,impact}.go` | U-13 | preview expands groups/roles <= 250/page; test reasons exact; audit `preview_viewed` deduped | M | U-15 |
| U-15 | Assign issue (S-4), undo, bulk, apply job | api |  | `internal/security/assign.go`, `jobs/apply_level.go`, `http/bulk_assign.go` | U-13, 02 undo | subscribers removed; rollups S-7; cascade > 200 via job; undo restores; merge mismatch 409 | L | U-14 |
| U-16 | ResolveOnCreate + defaults warnings | api |  | `internal/security/resolve_create.go`, tests | U-13 | order parent>explicit>default (team scope in the first release); default level always applies, no skipped-warning path (R3B-S3) | S | U-15 |
| U-17 | Filter service for webhooks/notifications/chat/AI + viewer_scope | api |  | `internal/security/filter.go`, `viewer_scope.go`, tests | U-13, 06, F23 | restricted events suppressed per S-11; viewer_scope matches fragment on 10k random cases | M | U-18 |
| U-18 | Tombstones producer + sync filtering | api |  | `internal/security/tombstones.go`, `migrations/F22_002_security_support.sql` | U-15, F17 | dropped ids delivered; 410 resync after retention; no level info on wire | M | U-17 |
| U-19 | Predicate integration PR set (checklist 6.3 rows 1-30) | api |  | edits owned by each module + `security/predicate_coverage_test.go` | U-13, 01 authz | coverage test enumerates all routes compiled by `authz.SQL` and fails on missing fragment; RLS guard returns zero restricted rows when fragment is forgotten | L | U-17 |
| U-20 | Audit UI (page, filters, table, drawer, export) | ui |  | `src/features/audit/{AuditPage,AuditFilterBar,AuditTable,AuditDetailDrawer,AuditExportDialog}.tsx`, `api.ts`, `queries.ts` | U-4,U-5 mocks | virtualised, keyset, URL-synced, states, shortcuts, a11y axe clean | L | U-21,U-22 |
| U-21 | Verify panel + SIEM sinks UI | ui |  | `src/features/audit/{VerifyPanel,SiemSinksPanel,SinkDialog}.tsx` | U-7,U-8 mocks | progress via SSE, forms per kind, secrets write-only | M | U-20 |
| U-22 | Retention + cleanup UI | ui |  | `src/features/retention/{RetentionPage,RetentionEditDialog,ImportanceCleanupPanel}.tsx` | U-9..U-12 mocks | estimate before save/execute; ack checkbox; progress; legal hold banner | L | U-20 |
| U-23 | Issue security levels admin page (9.6) | ui |  | `src/features/security-levels/{SecurityLevelsPage,LevelOverview,LevelMembers,LevelDefaults,LevelPreviewTest,LevelAccessLog,LevelSettings,CreateLevelDialog}.tsx` | U-13,U-14 mocks | all tabs and states; owner view limited; keyboard | L | U-24 |
| U-24 | Issue-side UI: LockChip, picker, impact dialog, bulk dialog | ui |  | `src/features/security-levels/{LockChip,SecurityLevelPicker,SetLevelDialog,BulkSetLevelDialog}.tsx`, issue-detail/create integration | U-15 mocks | chip never shows name to non-readers; default prefilled; navigates away on self-removal | M | U-23 |
| U-25 | Seed/fixtures/mocks | docs/api |  | `testdata/f22/{levels.json,audit_rows.ndjson,files_importance.json}`, `src/mocks/f22/*.ts` | contract | fixtures with 20 % restricted issues for 1 M-issue perf seed | S | all |
| U-26 | Contract tests (OpenAPI conformance) | api |  | `contract/audit-retention-security.yaml`, `internal/f22/contract_test.go` | all REST units | every operation validates request/response; `x-permission` enforced | M | U-27 |
| U-27 | Docs: write `ui/admin-security-levels.md` from 9.6; update `ui/admin-data.md` links | docs |  | `ui/admin-security-levels.md` | none | page spec identical to 9.6; links resolve | S | all |
| U-28 | Leakage and security test suite | api |  | `internal/security/leak_test.go`, `testdata/leak/*.json` | U-19 | section 11.2 scenarios green | L | U-29 |
| U-29 | E2E (Playwright) | ui |  | `e2e/f22/{audit,retention,security-levels}.spec.ts` | UI units | scenarios in 11.6 green on desktop and 375 px | M | U-28 |
| U-30 | Observability + alarms + dashboards | infra |  | `observability/f22/{metrics.yaml,alarms.tf,dashboard.json}` | U-6,U-8,U-10 | alarms fire in test; dashboard renders | S | - |
| U-31 | Security service for issues core | api |  | `internal/security/service/{default_for,assign,row_visible}.go` | U-13 | Provides `SecurityService` exactly as in F04 2.1: `DefaultFor(ctx, tx, LevelDefaultInput) (*uuid.UUID, *Warning, error)`; `Assign(ctx, tx, AssignInput{IssueID, LevelID *uuid.UUID, Cascade, Reason, Via}) (AssignResult, error)` (sets `app.security_assign='on'` for the statement, cascade inline <= 200 else job, writes `issue.security_level_changed` + audit); `RowVisible(ctx, tx, actor, issueID) (bool, error)`. Test: default order parent > explicit > rule project>type>team; cascade 201 children runs as job | L | F04-U18 |
| U-32 | Audit and logging of ban, unban, grants, bot detections | api |  | `internal/audit/events/{ban,readonly_grant,botdetect,abuse_flag}.go`, `internal/audit/botlog/{writer,retention}.go`, `migrations/F22_003_ban_events.sql` | U-2, F25-U29 | `account.banned/unbanned/readonly_granted/readonly_revoked` and `botdetect.blocked` write instance-level audit rows with actor, reason, scope, signal list; bot-detection log retained 12 months then purged; rows not visible to tenant admins; verify chain still passes | M | U-33 |
| U-33 | Ban and detection test + SIEM mapping | api |  | `internal/audit/events/ban_test.go`, `testdata/f22/ban_events.json` | U-32 | every ban/unban/grant/detection action yields exactly one audit row; SIEM sink payload contains event type and scope but no data content | S | U-32 |
| U-34 | Splunk HEC and syslog sinks (right after launch) (after first release, owner decision Dec 5 2026 (B10)) | api | after | `internal/audit/siem/splunk.go`, `internal/audit/siem/syslog.go`, `internal/audit/siem/splunk_test.go` | U-8 | behind flag `audit.siem.splunk_enabled` (off at launch); HEC batching, token never returned, RFC5424 over TLS for syslog; same cursor and ordering guarantees as U-8; contract enum extended additively | M |  |
| U-35 | Security-level translation switch: read model, audit, loader hook | api |  | `internal/security/translation_switch.go`, `internal/security/translation_switch_test.go` | U-13 | `SecurityLevel.no_external_translation` returned (read-only); F24 `ContentLoader` for issues/comments returns `security_level_id`; change audited `security` with before/after; archived level keeps its flag; test: issue at flagged level is blocked by F24 gate, unflagged level unaffected, level reassignment re-evaluates immediately | S | U-23 |
| U-36 | UI: translation switch on level Overview + issue hint | ui |  | `src/features/security-levels/LevelTranslationSwitch.tsx`, `src/features/security-levels/TranslationOffHint.tsx` | U-35, F24-28 mock | toggle with confirm and impact count; forbidden for non-managers; hint visible on issue sidebar for permitted viewers; keyboard + aria + pseudo-locale | S | U-23 |
| U-37 | Tests: audit sinks (S3+webhook) and level translation switch e2e | infra |  | `e2e/f22/sinks.spec.ts`, `e2e/f22/level-translation.spec.ts` | U-8, U-35, U-36 | S3 sink writes ordered objects with second bucket; webhook signature verified; level switch hides translate button and API returns `translation_disabled_for_scope` | S |  |

## 11. Test plan

### 11.1 Unit
Canonical JSON vectors; hash chain; redactor; retention bounds and source resolution (setting vs policy vs plan); cleanup eligibility (grace, keep, legal hold); level key regex, name schema, member CHECKs; dynamic arm SQL generator; tombstone filter.

### 11.2 Security / leakage (U-28, blocking for release)
Setup: workspace with levels L1 (members: group G1), L2 (dynamic reporter), actors: Owner, Admin (`admins_see_all` on and off), member A in G1, member B (not in G1), customer C (reporter of issue I2 in L2), guest, API key of B, OAuth app token of B, view-as session of A by Admin.
1. **Enumeration**: for every route compiled by `authz.SQL` (generated list), call as B: result sets contain zero issues with level; totals, `total_count`, facets, group-by counts, autocomplete suggestions, search ranking unaffected by presence of restricted docs (compare response body bytes with and without restricted docs present: identical for B).
2. **404 equality**: GET restricted key vs nonexistent key as B: same status, same body (except request_id), time delta < 5 ms median over 1 000 runs (timing test), same headers.
3. **Children**: comments/attachments/worklogs/history of a restricted issue by id: 404 for B; comment search, "mentioned me", my activity, SLA and worklog reports exclude them.
4. **Relations**: A sees relation to restricted issue as placeholder only if A can see the other side; B viewing the visible side sees "Restricted issue" placeholder without key or title (S-6).
5. **Notifications**: B subscribed then level applied -> subscription removed, no notification, no inbox row; mention of B in a restricted comment -> no notification, no email.
6. **Webhooks**: normal webhook gets no event for restricted issue; opted-in webhook created by A receives; A loses membership -> delivery suppressed on next event and audited; `include_restricted` by B (not a member) is rejected.
7. **Slack/Teams**: unbound channel gets nothing; unfurl for B gives no preview.
8. **Export/report/scheduled**: B's CSV has no restricted rows; Admin with override has them and `security.override_used` exists; scheduled export run-as B stays filtered.
9. **AI/embeddings**: semantic query by B never returns chunks with level; after level change old vectors are re-indexed with level (assert vector store row `level_id`).
10. **Dashboards**: widget for B returns `visible_count`, `hidden_count` equal to ground truth, no per-level values; customer/guest/TV `not_applicable`; setting off -> `off`; cache entries not shared between A and B (different `visibility_hash`).
11. **Public shares**: share link of a view containing restricted issues omits them; `include_restricted` key rejected; roadmap counts live predicate.
12. **Customer**: C sees I2 only through reporter arm and L2; C cannot list levels (403) and never sees lock chip; customer_admin dynamic works only within own organisation.
13. **Override**: Owner always; Admin only with `admins_see_all`; toggling takes effect <= 1 s; deny on `issue.read` still hides; view-as of A by Admin shows A's view (no override); audit rows written, aggregated per 15 min.
14. **Level change**: subscribers removed, rollups S-7 recomputed, undo restores, cascade job for 500 descendants, merge mismatch 409.
15. **Sync**: client of A caches I1 (L1); A removed from G1 -> next sync tombstone drops I1 and its comments; B receives no information; `410 resync_required` when `since` older than 35 days; offline mutation on tombstoned issue -> 404.
16. **RLS guard**: with predicate fragment deliberately removed from a test query, the restrictive RLS policy returns zero restricted rows; workers with `app.security_override='on'` still function.
17. **Audit**: B (with `audit.read` via custom role) search never returns audit rows of restricted issues; `hidden_row_notice=true` appears; export identical; SIEM drops them by default.
18. **Fuzz**: random filter ASTs (10 000) over saved views/query language: result ids subset of visible set computed by oracle `security.row_visible` per row.
19. **Injection/IDOR**: audit filter params parameterised (SQL meta-characters), level ids across tenants 404, CSV injection (cells starting with `=+-@` prefixed with `'`).
20. **Rate/abuse**: probe logging limited 60/h/actor; preview endpoint 30/min.

### 11.3 Contract and integration (Floci/docker)
OpenAPI conformance for every path (U-26); S3 Object Lock bucket (Floci): write anchor, attempt delete -> denied; webhook sink mock (signature check), S3 sink to second bucket; purge jobs on partitioned `audit_log` with anchor prefix; cleanup of 100 000 files estimate vs actual bytes; hidden count equals ground truth for 1 000 random viewers.

### 11.4 Performance (budget `15-performance-budget.md`)
- Audit write adds < 2 ms p95 to a transaction; 100 audit writes/s per workspace sustained.
- Audit search p95 < 150 ms (5 M rows, filtered by action+date); count not computed.
- Verify throughput >= 100 k rows/s.
- Issue list with 20 % restricted of 1 M issues, user B: p95 within +10 % of baseline (D-issues-14 budget); quick search p95 < 100 ms.
- Level preview for 5 000 effective users: first page < 300 ms.
- `actor_context` resolution < 5 ms p95 cached by `(ws,uid,authz_version)`.
- Purge: 1 M rows in < 20 min with <5 % DB CPU impact on neighbours.

### 11.5 Accessibility and i18n
axe-core on all pages and dialogs; keyboard-only run of each flow; screen-reader labels for chips; pseudo-locale (`xx-LONG`, +40 %) with no truncation of critical buttons; RTL smoke (`ar`); locale-aware dates in audit tables; ICU plurals for counts.

### 11.6 E2E (Playwright)
1. Admin creates level HR with group, sets default for team Support, creates issue (default prefilled), non-member cannot open it (404 page), member can; admin changes level with impact dialog; removed subscriber visible in toast.
2. Audit: change a role, find row in audit by action, open drawer, export CSV, verify chain ok; tamper in DB (test hook) -> verify broken banner.
3. Retention: lower notification days, see estimate, save; mark files not important in bulk, estimate bytes, execute with ack, see progress and bytes freed.
4. Mobile 375 px for audit and levels list.

### 11.7 Migration tests
Up/down on populated DB; backfill none (new columns are nullable); anchors continue after migration; verification over a chain written before `F22_001` (same function) is `ok`.

## 12. Observability

Log fields (structured): `ws`, `actor_id`, `request_id`, `audit_seq`, `action`, `job_id`, `purge_run_id`, `sink_id`, `level_id` (never issue titles).
Metrics (Prometheus/CloudWatch EMF): `audit_write_duration_ms`, `audit_chain_lock_wait_ms`, `audit_rows_total{category}`, `audit_anchor_lag_seconds`, `audit_anchor_failures_total`, `audit_verify_duration_s`, `audit_verify_result_total{result}`, `siem_sink_lag_rows{sink}`, `siem_delivery_failures_total`, `retention_purged_rows_total{target}`, `retention_bytes_freed_total{target}`, `retention_run_duration_s`, `cleanup_estimate_age_s`, `security_predicate_override_total`, `security_hidden_count_mismatch_total` (from nightly reconcile), `security_rls_guard_denials_total` (should be 0 in prod; non-zero means a missing fragment, page the owner), `sync_tombstones_written_total`.
Traces: spans `audit.write`, `audit.search`, `audit.verify.page`, `anchor.put`, `siem.deliver`, `retention.batch`, `security.actor_context`, `security.assign`.
Alarms: anchor older than 2 h with new rows; verify `broken` (page); sink lag > 10 000 rows for 15 min; purge run failed or exceeded 6 h; `security_rls_guard_denials_total > 0`; override use by an actor > 500 rows/h (anomaly); chain-lock wait p99 > 200 ms.
Dashboards: "Audit health" (writes, lag, anchors, sinks), "Retention" (bytes freed, run durations), "Issue security levels" (restricted ratio, override uses, probes).

## 13. Rollout

- Entitlements: `audit_log` (Plus+), `audit_siem` (Enterprise), `retention` (Plus+), `security_levels` (Plus, D-issues-17). Feature flags: `f22.audit_ui`, `f22.siem`, `f22.cleanup`, `f22.security_levels_ui`. Enforcement of existing levels and audit writing have **no flag** (always on).
- Order: (1) F22_001 audit functions and immutability (audit writing for all domains), (2) anchors job + bucket infra, (3) retention tick for `audit_log` plan retention last (do not purge until anchors proven for 7 days), (4) security service + predicate integration + RLS guard in **shadow mode** (log-only `security_rls_guard_denials` for 2 weeks in staging; then enforce), (5) UI.
- Backfills: none required. Optional: `issues.security_level_id` index creation `CONCURRENTLY`.
- Kill switches: `audit.siem.enabled=false` per instance (sinks paused, cursors kept), `retention.jobs.enabled=false` (purges stop), `security.rls_guard=off` (instance config; fragment still applies), webhook restricted delivery cannot be switched on globally (fail closed).
- Docs to update: `ui/admin-data.md` (link to this feature), new `ui/admin-security-levels.md`, `catalogs/addenda/F22-events.md`, API reference, admin guide "Choosing retention", runbook "Audit chain broken", runbook "Anchor bucket restore".

## 14. DECISIONS-NEEDED

Nov 17 addition: ban/unban, read-only grants and bot detections are audited (U-32).

| ID | Question | Options | Recommended (used) | Impact if wrong |
|---|---|---|---|---|
| D-F22-1 | Predicate use in audit search | (a) per-row `security.row_visible` in bounded audit search; (b) store `level_id` on every audit row and use `sec_levels` array only | (a) with R-1 `metadata.level_id` fast path | slower audit search for admins; switch to (b) later |
| D-F22-2 | SIEM sinks at launch | | **ANSWERED (batch 8): S3 and webhook at launch; Splunk HEC and syslog right after** | none |
| D-F22-3 | Legal hold | (a) only a skip flag read by jobs (instance console sets); (b) full UI | (a) | no self-service holds |
| D-F22-4 | Who owns tombstones | (a) F17 (F22 calls); (b) F22 table `sync_tombstones` | (b) until F17 confirms | duplicate mechanism; merge later |
| D-F22-5 | Audit chain lock contention | (a) single chain per workspace (06 D-auto-4); (b) sharded chains | (a) with batch writes for bulk jobs | throughput ceiling ~100/s per workspace |
| D-F22-6 | Shortcut `g a` | keep unless conflicts in 08 | keep | trivial rename |
| D-F22-7 | Member removal impact count on confirm | (a) preview diff computed server side; (b) none | (a) | one extra query |
| D-F22-8 | Recall of generated exports after losing access | (a) not recalled (documented); (b) expire/revoke export files created by the user for that level | (a) | compliance teams may ask for (b); add per-level export revoke |
| D-F22-9 | Should `security.access_denied_probe` default on | (a) off (setting) ; (b) on | (a) | slower breach detection; cheap to flip |

## 15. Definition of done

- [ ] Every audit-marked event writes one chained row in the same tx; golden vectors identical in Go and SQL; no UPDATE/DELETE possible except anchored prefix.
- [ ] Hourly anchors land in Object Lock bucket; verify detects tampering and anchor mismatch; alarms live.
- [ ] Audit search/filter/export UI complete; restricted rows hidden; CSV safe.
- [ ] SIEM sinks s3 and webhook deliver ordered at-least-once; secrets never returned.
- [ ] Retention page edits single-source settings correctly; estimates shown; purge and partition jobs resumable and safe with anchors; `keep` and legal hold honoured.
- [ ] Importance marking and `retention.purge_not_important` with bytes-freed preview, grace, acknowledgement, audit.
- [ ] Levels CRUD, owners, members, dynamic subjects, defaults, preview, test, impact all pass contract tests.
- [ ] Predicate checklist 6.3 all 30 rows ticked by the coverage test; RLS guard on; no regression of list p95.
- [ ] Override and `admins_see_all` behave per RULE-20/21 with audit; hidden counts contract verified with F23 ground truth tests.
- [ ] Tombstones and resync verified with F17/F26; no information leaks to non-members.
- [ ] All 20 leakage scenarios (11.2) pass in CI, timing test included.
- [ ] UI pages meet a11y, i18n pseudo-locale, responsive, Shadow DOM, keyboard requirements; `ui/admin-security-levels.md` created.
- [ ] Observability, runbooks, kill switches, rollout order documented and exercised in staging.
- [ ] Decisions D-F22-1..9 reviewed.
