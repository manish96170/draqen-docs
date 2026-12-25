# F27: Infrastructure, deployment, CI/CD, DR and observability

Status: draft for review. Follows `_CONVENTIONS-v2.md`. Code paths are relative to the `draqen-api/` repo (ADR-002 layout) unless stated. Prices and platform limits marked **(unverified)** were written from memory of public AWS pricing and must be re-checked in the AWS pricing calculator before anything is signed off.

`ci-cd.md` now exists; when it conflicts with section 8.4 of this doc, **the CI/CD doc wins**; this doc was written from ADR-005, ADR-011, `14-discovery-questions.md` R12.1-R12.5 and `18-parallel-build-plan.md`.

---
## 1. Summary and scope

### 1.1 What this feature delivers
One versioned Go artifact (ADR-011) deployed four ways, plus the tooling, observability and runbooks to run it.

**Owner rule of Nov 19 (binding): the default deployment is as cheap and as small as possible.** The collab WebSocket route group and `collab` Lambda exist only with CDK context `features.collab` (`off` default, `apigw`, `container`); the realtime push transport has its own flag `features.push` (`off` default, `ws`, `sse`) and never shares an API, route or Lambda with collab; every other standing cost is a named switch (Sections 6.11 to 6.13). With both feature flags `off` the stack has no WebSocket API, no collab or push Lambda, no connection-table writes, no container service, and clients never open a socket (`GET /v1/version` advertises `none`).

| Target | Artifact | Status at launch |
|---|---|---|
| AWS serverless (our prod, staging, dev) | arm64 Go zips (`provided.al2023`) deployed by **AWS CDK (TypeScript)** | **Launch scope** |
| Docker / docker compose (on-prem, self-host, local) | one image `draqen:<tag>` (all roles) + `draqen-ui:<tag>` | **Launch scope** |
| Kubernetes | Helm chart wrapping the same image | Outline + chart skeleton at launch; hardening post-launch |
| GCP (Cloud Run, Cloud SQL/Neon, GCS, Cloud Tasks) | same image, OpenTofu modules | Notes + skeleton only (Section 8.7); not launch |

### 1.2 In scope
- CDK app and stacks: security (KMS, SSM, permission boundary, alarm topic), network (optional), data (RDS direct / RDS Proxy / Neon modes), storage (S3: files, exports, raw mail, audit Object Lock), messaging (SQS queues, DLQs, EventBridge Scheduler), compute (Lambdas `api`, `authorizer`, `worker-events`, `worker-jobs`, `scheduler`, `email-in`, `stream`, `collab`, plus `migrate`), HTTP API, WebSocket API (collab), mail (SES in/out), edge (CloudFront + S3 for UI and KB, WAF, DNS), observability (alarms, dashboards, budgets), canary/rollback.
- CDK context flags and per-environment config; env-var contract between CDK and the Go binaries.
- `Dockerfile`, compose files (on-prem, dev, Floci), Helm outline, GCP/OpenTofu notes.
- `dq` developer tooling (dev server, Floci stack, deploy, migrate, db branches, cost estimate).
- CI/CD pipeline implementation (stages, OIDC roles, guards), migration runner, Neon branching, canary and rollback.
- Backup, restore, PITR runbook; multi-region (`primaryRegion`/`secondaryRegions`), cross-region DR profiles (standard RPO 5 min / RTO 4 h, switchable `failover: manual|auto`), hybrid realtime infra, optional PNG/PDF renderer (default off).
- Observability spec: log fields, metrics, alarms with thresholds, X-Ray/OTel switches, cost controls.
- Security baseline for infrastructure; cost model for our 200-user deployment.
- Platform Go packages needed by all modules: `internal/platform/obs` (logging, EMF metrics, OTel), `internal/platform/health`, `cmd/*` entry points, `cmd/draqen` multiplexer. Ops endpoints `/v1/health`, `/v1/health/ready`, `/v1/version`, `/v1/instance/health`.

### 1.3 Out of scope
Business logic of outbox relay, ticks, rules, SLA (owned by 06/platform docs; this doc provisions their queues, schedules, permissions and alarms). Per-PR preview stacks (decided no, R12.1). Multi-region active-active (cross-region DR with optional automatic failover is in scope: 6.10, 11). Billing/plan enforcement (F-plans). Application-level encryption design (06 D-auto-9; we provision the KMS key it uses).

### 1.4 Links
ADR-001 + addendum (Neon), ADR-004, ADR-005, ADR-011 (primary), ADR-010; `catalogs/events.md` sections 5 and 6 (queue and tick tables are copied into `lib/config/queues.ts` and `lib/config/ticks.ts`); `data-model/06-automation-integrations-platform.md` (instance settings seed keys: `observability.level`, `audit.anchor`, `kms.default_kek_id`; `outbox`, `jobs`, audit anchoring); `data-model/04-planning-views-content.md` (collab WebSocket design); `data-model/05-service-desk.md` (email); `12-api-conventions.md` section 11 (`/v1/health`, `/v1/version`); `15-performance-budget.md`; `16-editions-and-plans.md` (instance admin / licence).

---
## 2. Dependencies

### 2.1 Consumed (assumed to exist; owner in brackets)
| Interface | Signature (assumed) | Used by |
|---|---|---|
| `config.Load` [F3] | `func Load(env func(string) string) (Config, error)`; `Config` has typed fields for every env var in 3.2 | all `cmd/*` |
| `db.Open` / `db.Prober` [F3] | `func Open(ctx context.Context, c db.Config) (*db.Pool, error)`; `type Prober interface{ Probe(ctx context.Context) db.Status }`; `db.Status{Mode string; OK bool; Total, Idle, Acquired int32; AcquireWaitMs float64; ServerVersion string; LatencyMs float64}` | health, `obs` pool metrics |
| `migrate.Run` [F3] | `func Run(ctx context.Context, db *pgx.Conn, o migrate.Options) (migrate.Result, error)`; `Options{Direction string; Target int64; AllowContract bool; DryRun bool; LockID int64}`; `Result{Applied []string; Current int64; Pending []string; ContractPending []string}` | `cmd/migrate`, `cmd/draqen migrate` |
| `server.NewRouter` [F2/F3] | `func NewRouter(d Deps) http.Handler` (single table-driven router; the same function serves all `apiShape` values via `Deps.RouteGroup string`) | `cmd/api`, `cmd/server`, `cmd/stream`'s sibling |
| `events.Relay` [06/F3] | `func (r *Relay) Kick(ctx context.Context, workspaceID uuid.UUID) error`; `func (r *Relay) Sweep(ctx context.Context) (int, error)` | `scheduler` tick-outbox |
| `worker.Handler` [06] | `func (h *Handler) HandleSQS(ctx context.Context, e events.SQSEvent) (events.SQSEventResponse, error)` using **partial batch failure** (ESM has `ReportBatchItemFailures`) | `cmd/worker-events`, `cmd/worker-jobs` |
| `scheduler.Run` [06] | `func Run(ctx context.Context, ticks []string) map[string]error` (runs each tick under its own timeout) | `cmd/scheduler` |
| `email.ProcessInbound` [05] | `func ProcessInbound(ctx context.Context, raw io.Reader, meta InboundMeta) error` | `cmd/email-in` |
| `collab.Serve` [04] | WebSocket API Gateway handler for `$connect`, `$disconnect`, `$default` | `cmd/collab` |
| `authn.Authorize` [01/F3] | `func Authorize(ctx context.Context, req AuthorizerRequest) (AuthorizerResponse, error)` | `cmd/authorizer` |

### 2.2 Provided
**Go (package `internal/platform/obs`)**
```go
type Level string // "minimal" | "standard" | "full"
type Config struct {
    Level      Level
    Service    string // function name, e.g. "api"
    Stage      string
    Release    string // git sha
    LogLevel   slog.Level
    OTelOn     bool   // OTEL_SDK_DISABLED != "true"
}
func Init(ctx context.Context, c Config) (shutdown func(context.Context) error, err error)
func Logger(ctx context.Context) *slog.Logger          // carries request fields
func WithRequest(ctx context.Context, f RequestFields) context.Context
type RequestFields struct {
    RequestID, TraceID, WorkspaceID, UserID, ActorType, Route, Method string
}
type Metric struct { Name string; Unit string; Value float64; Dims map[string]string; MinLevel Level }
func Emit(ctx context.Context, m ...Metric) // CloudWatch EMF line to stdout when c.Level >= m.MinLevel; no-op otherwise
func Middleware(next http.Handler) http.Handler         // request log + cold_start + cost + metrics
```
**Go (package `internal/platform/health`)**
```go
type Component string // "db","queue","storage","email","realtime"  (events.md system.health_changed enum)
type Status struct { Component Component; OK bool; LatencyMs float64; Detail map[string]any }
type Check func(ctx context.Context) Status
type Registry interface {
    Register(c Component, chk Check)
    Live() Report                       // no I/O
    Ready(ctx context.Context) Report   // runs DB check only
    Full(ctx context.Context) Report    // all checks, 3 s total budget
}
type Report struct { Status string /* ok|degraded|down */; Checks []Status }
```
**Environment contract** (Section 3.2) consumed by every binary. **CDK config schema** (Section 4.1). **`dq` commands** (Section 8.5). **REST**: Section 4 (`contract/ops.yaml`). **Metrics and alarms** (Section 12) that other feature docs add to.

### 2.3 Requests to other docs
| To | Request |
|---|---|
| F3 (core kit) | `obs` and `health` packages are owned here (D-F27-11); F3 must call `obs.Init` in every `main` and use `obs.Middleware`. All tenancy GUCs must be set with `set_config('app.workspace_id', $1, true)` inside the transaction (never session-level `SET`) so RDS Proxy does not pin connections and Neon's transaction pooler works. `pgx` default query exec mode `exec` (no server-side prepared statements) when `DB_MODE` is `rds-proxy` or `neon`. |
| F3 | `db.Pool` max size is read from `DB_POOL_MAX` (default 1 for workers/stream/collab, 2 for api); `db.Open` with `DB_AUTH=iam` builds an RDS IAM auth token per new connection (`BeforeConnect` hook, token valid 15 min). |
| 06 | Seed instance setting `observability.level` is a **runtime override** within the env baseline (Section 12.1). Add `ops.maintenance` (bool) is **not** requested; maintenance is done at API Gateway throttle (Section 13). |
| F00, F01, F02, F07 | Jobs resolution (06 28.13.1): F00 implements `system.republish_jobs` (alias `platform.republish_jobs`) and `system.purge_jobs` (alias `platform.purge_jobs`), registers the `tick-jobs` handler through I36 and sets `jobs.max_attempts` default 5; F01 implements `identity.saml_cert_rotate`, `identity.saml_cert_expiry_check`, `identity.saml_metadata_refresh`; F02 `issues.reassign_open`; F07 `views.reseed_system`; the owners of the 15 new purge kinds of 06 28.13.2 (F17, F18, F19, F20, F21, F22, F23, F13, F16, F25) add one handler each to their own unit lists. This feature supplies only the scheduling, the Jobs API and the alarms. |
| 01 | (Hardening, not blocking) a DB role `draqen_authn` with `EXECUTE` on `authn.lookup_api_key(hash)` and `authn.lookup_realm(iss, aud)` only, for `authorizer`. Until it exists the authorizer connects as `draqen_app` (D-F27-6). |

---
## 3. Data

### 3.1 Tables used (no new tables)
| Table / setting | Owner | Use here |
|---|---|---|
| `instance_settings` keys `observability.level`, `audit.anchor`, `kms.default_kek_id`, `limits.*` | 06 (seed keys, "13.x instance settings") | `/v1/instance/health` reads; `bootstrap` writes `kms.default_kek_id` and `audit.anchor.bucket` |
| `outbox`, `jobs`, `consumer_inbox`, `partition_registry` | 06 | health: outbox lag, oldest unrelayed, queue age; `tick-health` metrics |
| `audit_anchors` (06 12.2: hourly anchor, `s3_bucket`, `s3_key`) | 06 | metric `AuditAnchorAgeSeconds` |
| `email_messages`, `email_addresses`, `email_domains` | 05 | SES inbound rule set; bounce metric |
| goose version table `goose_db_version` | F3 | `/v1/version` `schema_version`; contract-migration guard |

### 3.2 Environment variable contract (config only via env vars, ADR-005)
CDK sets these on Lambdas; compose/Helm set the same names. Secrets are **never** plain env values; env holds an SSM parameter name instead.

| Name | Example | Notes |
|---|---|---|
| `DRAQEN_STAGE` | `prod` | `dev|staging|prod|local` |
| `DRAQEN_RELEASE` / `DRAQEN_VERSION` | `9f3c2ab` / `1.4.0` | injected at build/deploy |
| `DRAQEN_ROLE` | `api` | function role; also `DRAQEN_ROUTE_GROUP` (`all` or module name for `apiShape: module`) |
| `DB_MODE` | `neon` (default) / `rds` / `rds-proxy` / `pg` (container) | ADR-011 section 5 |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | RDS or proxy endpoint | not for `neon` (DSN only) |
| `DB_AUTH` | `dsn` (neon, pg) / `iam` / `password` | `dsn` default; `iam` only with `rds` and `rds-proxy` |
| `DB_USER` | `draqen_app` / `draqen_system` / `draqen_rollup` | per function (Section 10.2) |
| `DB_USERS_ALLOWED` | `draqen_system,draqen_rollup` | workers may switch role per queue |
| `DB_DSN_PARAM` | `/draqen/prod/db/dsn-pooled` | SSM SecureString name, read at init (neon: pooled host, role `draqen_app`); one parameter per role: `.../dsn-pooled-system`, `.../dsn-pooled-reporting` |
| `DB_DIRECT_DSN_PARAM` | `/draqen/prod/db/dsn-direct` | migrate (role `draqen_owner`) and `dq db dump` only; never mounted on request-serving Lambdas |
| `DB_POOL_MAX` | `1` or `2` | connection budget in 10.3 |
| `DB_SSLMODE` | `verify-full` (rds, system CA bundle for neon where it verifies, U) / `require` (neon fallback) | RDS CA bundle baked into the zip (`certs/rds-global-bundle.pem`) only for `rds` and `rds-proxy` |
| `NEON_API_KEY_PARAM`, `NEON_ORG_ID`, `NEON_REGION_ID` | `/draqen/prod/neon/api-key`, `org-...`, `aws-us-west-2` | provisioning only: read by `dq` and the company-provisioning job (F25), **never** by `api`; the key is a project-scoped or organization API key kept in SSM SecureString (or the CI secret store), never in env values, config files or chat |
| `DRAQEN_KMS_KEK_ID` | `alias/dq-prod-app` | envelope KEK (06 D-auto-9) |
| `S3_FILES_BUCKET`, `S3_EXPORTS_BUCKET`, `S3_MAIL_BUCKET`, `S3_AUDIT_BUCKET`, `S3_SITE_BUCKET` | | see Section 6.3 |
| `QUEUE_URL_PREFIX` | `https://sqs.us-west-2.amazonaws.com/123456789012/dq-prod-` | queue URL = prefix + queue name (names deterministic, events.md 5) |
| `SES_CONFIG_SET`, `SES_FROM_DEFAULT` | `dq-prod` | |
| `DRAQEN_FEATURES_COLLAB` | `off` / `apigw` / `container` | set by CDK from `features.collab`; read by `internal/platform/transports` (default `off`) |
| `DRAQEN_FEATURES_PUSH` | `off` / `ws` / `sse` | set by CDK from `features.push` (default `off`) |
| `COLLAB_WS_ENDPOINT` | `https://abc.execute-api.us-west-2.amazonaws.com/prod` | only with `features.collab=apigw`: collab fan-out (`ManageConnections`); `WS_ENDPOINT` is a deprecated alias |
| `PUSH_WS_ENDPOINT` | `https://def.execute-api.us-west-2.amazonaws.com/prod` | only with `features.push=ws`: push fan-out (`ManageConnections`) on the **separate** push API |
| `PUBLIC_BASE_URL`, `API_BASE_URL`, `COLLAB_BASE_URL`, `PUSH_BASE_URL` | `https://app.example.com` | link generation, CORS defaults; the last two are set only when the matching feature is on (`WS_BASE_URL` deprecated alias of `COLLAB_BASE_URL`) |
| `ORIGIN_VERIFY_PARAM` | `/draqen/prod/edge/origin-verify` | current + previous value read at init |
| `OBS_LEVEL` | `minimal` | baseline (Section 12.1) |
| `LOG_LEVEL` | `info` | `debug` only temporarily |
| `OTEL_SDK_DISABLED` | `true` | default; `false` only at `full` with an endpoint |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | unset | |
| `GOMEMLIMIT` | `400MiB` | 80% of function memory (set by `GoFunction`) |
| `GOMAXPROCS` | `2` | |
| `REALTIME_MODE` | `poll` / `sse` / `ws` | Section 6.7; derived: `poll` whenever `DRAQEN_FEATURES_PUSH=off`, else the value of `features.push` |
| `AI_PROVIDER`, `TRANSLATE_PROVIDER` | `none` | adds IAM only when set |

### 3.3 Migration ordering note
`db/migrations/<module>/<timestamp>_<name>.sql`, merged into one ordered list at build time (embedded with `//go:embed db/migrations`). `0000_roles` (F27 unit I02) was planned as the first migration: creates `draqen_owner` (owns all objects), `draqen_app`, `draqen_system`, `draqen_rollup`, `draqen_reporting` (NOLOGIN until an admin enables BI access, R10.3) and grants `rds_iam` to the three login roles when `DB_AUTH=iam`. Role passwords (proxy mode) come from Secrets Manager via the `bootstrap` action, never from SQL files. **Batch 6 (proposal awaiting owner):** the name `20260101000000_roles.sql` collides with U06's `20260101000000_schema.sql` (the runner takes one file per version), and the roles are needed only after the tables exist, so the pure SQL script is F00-U58 `db/migrations/platform/20260101000500_roles_and_grants.sql` (data-model 01 4.5 roles, DEC-1 grants matrix, `app.set_context`, definer inventory, system-row policies, queue role contract); F27-I02 keeps the AWS and Go side (the `migrate` bootstrap action: passwords from Secrets Manager, `rds_iam` grants, checking that the roles exist). **Merged batch 6 (F00-U58, `draqen-api` #47):** the script is two files, `deploy/sql/draqen_roles.sql` (cluster roles, run by a CREATEROLE bootstrap, idempotent, verifies and never alters an existing role, no passwords) and `db/migrations/platform/20260101000500_roles_and_grants.sql` (schema objects, grants, policies, `app.set_context`); `ops.check_roles` refuses a migration when a role has the wrong shape, and `db.AssertRoleGraph` runs at every process start. Contract-phase files carry the header `-- +dq contract` and are skipped unless `AllowContract` (Section 9.3).

---
## 4. API contract

Only four small operational endpoints. They are mounted by the same router as all other routes (`internal/platform/health/handler_*.go`).

Rules: `/v1/health` and `/v1/health/ready` are public, cost 0, **exempt from the unauthenticated IP bucket** (600 req/h/IP in `12-api-conventions.md` section 8, would break uptime probes), and never touch `idempotency_keys`. `/v1/instance/health` needs `instance.health.read` (instance scope; instance super admin realm, ADR-006 amendment).

### 4.1 `contract/ops.yaml`
```yaml
openapi: 3.1.0
info:
  title: Draqen operational endpoints
  version: 1.0.0
paths:
  /v1/health:
    get:
      operationId: getHealthLive
      summary: Liveness. No I/O. Used by CloudFront, load balancers, compose healthcheck, k8s livenessProbe.
      tags: [ops]
      security: []
      x-permission: null
      x-entitlement: null
      x-rate-limit-cost: 0
      x-idempotent: true
      responses:
        '200':
          description: Process is up
          content:
            application/json:
              schema: { $ref: '#/components/schemas/HealthLive' }
  /v1/health/ready:
    get:
      operationId: getHealthReady
      summary: Readiness. Verifies one database round trip (SELECT 1) within 2 s. k8s readinessProbe, canary smoke test.
      tags: [ops]
      security: []
      x-permission: null
      x-entitlement: null
      x-rate-limit-cost: 0
      responses:
        '200':
          description: Database reachable
          content:
            application/json:
              schema: { $ref: '#/components/schemas/HealthReady' }
        '503':
          description: Database not reachable (code `unavailable`)
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
  /v1/version:
    get:
      operationId: getVersion
      summary: Build and schema version. UI checks `min_ui_version`; `draqen upgrade` compares `version`.
      tags: [ops]
      security: []
      x-permission: null
      x-entitlement: null
      x-rate-limit-cost: 0
      responses:
        '200':
          description: Version info
          headers:
            Cache-Control:
              schema: { type: string, example: 'public, max-age=30' }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/VersionInfo' }
  /v1/instance/health:
    get:
      operationId: getInstanceHealth
      summary: Detailed component health, outbox lag, queue ages, pool stats. Same data as the CloudWatch overview dashboard.
      tags: [ops]
      security:
        - bearerAuth: []
      x-permission: instance.health.read
      x-permission-scope: instance
      x-entitlement: null
      x-rate-limit-cost: 5
      x-audit-level: none
      responses:
        '200':
          description: Health report
          content:
            application/json:
              schema: { $ref: '#/components/schemas/InstanceHealth' }
        '401': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  responses:
    Problem:
      description: application/problem+json (codes `unauthenticated`, `forbidden`, `ratelimited`, `unavailable`, `internal`)
      content:
        application/problem+json:
          schema: { $ref: '#/components/schemas/Problem' }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields:
          type: array
          items:
            type: object
            properties: { path: { type: string }, message: { type: string }, code: { type: string } }
        extensions: { type: object, additionalProperties: true }
    HealthLive:
      type: object
      required: [status]
      properties:
        status: { type: string, enum: [ok] }
    HealthReady:
      type: object
      required: [status, db_mode]
      properties:
        status: { type: string, enum: [ok] }
        db_mode: { type: string, enum: [rds, rds-proxy, neon, pg] }
    VersionInfo:
      type: object
      required: [version, commit, built_at, schema_version, min_ui_version, stage]
      properties:
        version: { type: string, example: '1.4.0' }
        commit: { type: string, example: '9f3c2ab' }
        built_at: { type: string, format: date-time }
        schema_version: { type: integer, format: int64, description: Highest applied goose version }
        min_ui_version: { type: string }
        stage: { type: string, enum: [local, dev, staging, prod] }
        api_version: { type: string, example: v1 }
        transports:
          type: object
          description: Which socket transports this deployment has (Section 6.11). Clients open a socket only for a value other than none.
          required: [push, collab]
          properties:
            push: { type: string, enum: [none, ws, sse], default: none }
            collab: { type: string, enum: [none, apigw, container], default: none }
            push_url: { type: string, description: wss or https base of the push transport; absent when none }
            collab_url: { type: string, description: wss base of the collab transport; absent when none }
    InstanceHealth:
      type: object
      required: [status, checked_at, components]
      properties:
        status: { type: string, enum: [ok, degraded, down] }
        checked_at: { type: string, format: date-time }
        components:
          type: array
          items: { $ref: '#/components/schemas/ComponentHealth' }
        db:
          type: object
          properties:
            mode: { type: string }
            pool_total: { type: integer }
            pool_idle: { type: integer }
            acquire_wait_ms_p95: { type: number }
            server_version: { type: string }
        outbox:
          type: object
          properties:
            unrelayed: { type: integer }
            oldest_unrelayed_age_s: { type: integer }
        queues:
          type: array
          items:
            type: object
            required: [name, visible, oldest_age_s, dlq_visible]
            properties:
              name: { type: string }
              visible: { type: integer }
              oldest_age_s: { type: integer }
              dlq_visible: { type: integer }
        audit_anchor_age_s: { type: integer, nullable: true }
        observability_level: { type: string, enum: [minimal, standard, full] }
    ComponentHealth:
      type: object
      required: [component, ok]
      properties:
        component: { type: string, enum: [db, queue, storage, email, realtime] }
        ok: { type: boolean }
        latency_ms: { type: number }
        detail: { type: object, additionalProperties: true }
```
No `gate_failed`, pagination, `expected_version` or idempotency behaviour apply (read-only, no entities).

### 4.2 CDK config schema (the real "API" of this feature)
`deploy/cdk/lib/config/schema.ts` (zod). Merge order, lowest to highest: `cdk.json` `context` defaults, the matching entry of `config/environments.json` (the environment map: `default` plus `environments`, free names, each `{stage, accountId?, primaryRegion?, secondaryRegions?, stackLayout? split|single, tags?}`), `-c key=value` CLI flags. Select with `-c env=<name>` (alias `-c stage=<name>`) or `-c env=all`; without it the `default` environment is used. Tag keys with the prefix `aws:` or `dq:` are reserved and rejected. As built in F27-I01 (api #114): synth only, no AWS calls. Unknown keys fail synth.

| Key | Values (default in bold) | Effect |
|---|---|---|
| `stage` | `dev|staging|prod` (required, per environment entry) | class that drives policy (removal policy, idle-cost rules); stack names use the environment name: `dq-<name>-*` (`split` layout: `dq-<name>-security|data|compute`; `single`: `dq-<name>-all`) |
| `primaryRegion` | **`us-west-2`** (D-F27-2 answered: region is configurable per deployment; our production is multi-region, primarily `us-west-2`) | main region for compute, DB, storage, SES, queues; the edge stack (CloudFront ACM cert, CloudFront WAF) is always `us-east-1` regardless. `region` is accepted as a deprecated alias of `primaryRegion` |
| `secondaryRegions` | **`[]`**; our prod: `["us-east-1"]` | DR regions (Section 6.10). Non-empty enables cross-region backup replication, S3 replication, KMS multi-Region replica keys and the synthesizable pilot-light stack. Self-hosters leave it empty |
| `haReplica` | `false` | `rds`: cross-region read replica in the first secondary region (Section 11.1). `neon`: **warm standby project** in the DR region fed by Neon-to-Neon logical replication (Section 11.1); prerequisite of `failover: auto` |
| `failover` | **`manual`**, `auto` | switchable DR profile (D-F27-10 answered): `manual` = two-person runbook C (RTO 4 h), `auto` = health-checked automatic promote and DNS switch (Section 11.5a); `auto` requires `haReplica: true` and `secondaryRegions` non-empty (synth error otherwise); flip any time with a normal deploy |
| `dbEngine` | **`neon`** (with `dbAccess=neon`), `rds`, `aurora-global` | `aurora-global` reserved (Section 6.10, D-F27-16): not built in v1 |
| `accountId` | the entry's `accountId`, else env `DRAQEN_ACCOUNT_ID_<NAME>`, else `DRAQEN_ACCOUNT_ID` (never committed; `CDK_DEFAULT_ACCOUNT` is not read) | |
| `dbAccess` | **`neon`**, `rds`, `rds-proxy` | ADR-011 section 5 (default changed Nov 20 2026 by owner decision); `neon` creates no VPC unless `networkMode` forces one |
| `apiShape` | **`single`**, `module`, `route` | ADR-011 section 2; `apiPins` map moves chosen routes to own function |
| `observability.level` | **`minimal`**, `standard`, `full` | Section 12.1 |
| `backupProfile` | **`standard`**, `ha` | Section 11 (R12.3 calls this `profile`; same switch) |
| `bootstrapBlueprint` | **`software-team`**, `support`, `blank`, `none` | first-workspace blueprint applied by `bootstrap` action (blueprints in 00-conventions section 3 item 5) |
| `bootstrapAdminEmail` | email or `null` | first instance super admin (`instance_admins`) |
| `bootstrapWorkspaceName` | string | default `Anchor` for prod |
| `networkMode` | **`none`** (with `neon`), `vpc-privatelink` (neon on Scale through AWS PrivateLink), `vpc-nat-instance`, `vpc-nat-gateway`, `vpc-endpoints` | `none` only valid with `dbAccess: neon`; the VPC modes are the default for `rds` / `rds-proxy` (`vpc-nat-instance`); `vpc-privatelink` implies a VPC with interface endpoints per Neon service name of the region |
| `features.collab` | **`off`**, `apigw`, `container` | **Gate for all live-collaboration infrastructure (Section 6.11).** `apigw` = collab WebSocket API + Lambda `collab` (F12 V1, default when collab is wanted); `container` = Fargate `collab-server` behind an ALB (F12 V2, about USD 51 per month fixed, **unverified**, break-even about 1,500 editor-hours per month); `off` = nothing exists |
| `features.push` | **`off`**, `ws`, `sse` | **Gate for the realtime push transport (Section 6.11), independent of `features.collab`.** `ws` = separate push WebSocket API + Lambda `push`; `sse` = `stream` Function URL; `off` = no push infrastructure, every channel is polled. Our `config/prod.json` sets `ws`; the shipped default is `off` |
| `realtimeMode` | **`hybrid`**, `poll`, `push-all` | Section 6.7. A **policy** that takes effect only where `features.push` is not `off`; with `features.push=off` the effective mode is `poll` whatever this key says. `hybrid` (D-F27-5 answered): push for the open issue, inbox and active comment thread, polling for everything else. `poll` = no push at all (smallest, for tiny/dev). `push-all` = every channel pushed (not recommended, cost) |
| `pushTransport` | deprecated alias | read as `features.push` (`ws` or `sse`) for one release when `features.push` is absent; new configs use `features.push`. Section 6.7 |
| `waf` | `true` in prod, `false` else | Section 6.6 |
| `domain` / `hostedZoneId` | `null` | without a domain CloudFront default domain and execute-api URL are used (dev) |
| `canary` | prod `Canary10Percent5Minutes`, else `AllAtOnce` | Section 9.4 |
| `kmsMode` | prod `cmk`, else `aws-managed` | saves $3/mo per non-prod stage |
| `dbInstanceClass` | **`t4g.small`** | RDS class (only `dbAccess: rds`/`rds-proxy`) |
| `dbStorageGb` | **50** (max autoscale 200) | RDS only |
| `apiMemoryMb` / `apiReservedConcurrency` | **512** / **40** | ADR-011 |
| `provisionedConcurrency` | **0** | only if measured p99 cold start is too high |
| `monthlyBudgetUsd` | dev 20, staging 30, prod 150 | Section 12.7 |
| `alarmEmails` / `alarmSlackChannelId` | `[]` / `null` | SNS subscriptions; Chatbot optional |
| `xray` | `false` | Section 12.6 |
| `fileScan` | **`none`**, `guardduty`, `clamav` | `Scanner` adapter (14 R9.3) |
| `reportsRenderer` | **`off`**, `lambda-container` | D-F27-13 answered: PNG/PDF renderer (headless Chromium in a container-image Lambda) is built but **default off**; enable per deployment when someone pays (workspace entitlement `reports.snapshots`, usage meter `reports.snapshot_renders`, F23 rule 47); `off` = CSV only. Renamed from `none` |
| `siemSink` | `false` | creates `events-audit-siem.fifo` |
| `neon.projectId`, `neon.branch` | strings | `dbAccess: neon`: existing project/branch to adopt; if absent `dq` creates the project (Section 8.6) |
| `neon.plan` | `free` (dev), **`launch`** (staging, dedicated), **`scale`** (hosted prod) | informs synth checks only (PrivateLink and IP Allow need `scale`); the plan itself is set in the Neon console |
| `neon.regionId` | **= `primaryRegion`** mapped to `aws-<region>` | must be one of `aws-us-east-1`, `aws-us-east-2`, `aws-us-west-2`, `aws-eu-central-1`, `aws-eu-west-2`, `aws-ap-southeast-1`, `aws-ap-southeast-2`, `aws-sa-east-1` (V Nov 20 2026); synth fails for other regions (for example `ap-south-1`) with the hint "use `dbAccess: rds` or the nearest Neon region" |
| `neon.minCu`, `neon.maxCu` | **0.25**, **2** (prod 0.25 to 4) | autoscaling limits, a hard ceiling on compute spend |
| `neon.suspendSeconds` | **300** (Launch cannot be below), prod `0` = never suspend | scale to zero; with the 1-minute tick the compute is awake anyway |
| `neon.historyDays` | **1** dev/staging, **7** launch, **30** scale prod | instant-restore window (billed 0.20 per GB-month) |
| `neon.consumptionLimit` | per-project monthly caps for compute and egress | safety net via Neon API (suspends compute at the cap) |

### 4.3 Instance Jobs API, Jobs page and `dq job` contract (resolution of G11; registry rules in 06 28.13.6)
Lives in `contract/jobs-admin.yaml` (new file of I37; `contract/ops.yaml` stays as is). All paths are instance-scope (no workspace header), `x-rate-limit-cost: 1`, errors are problem+json. **Permissions (existing atoms only):** view = `instance.health.read`; every POST/PATCH below = `instance.settings.manage`. Customers, guests and workspace roles never see these routes (`404`). Every act needs body field `reason` (10-500 chars) and an `Idempotency-Key`; every act writes `instance_audit_log` and one event of `catalogs/addenda/Z2-events.md`.
| Method and path | Atom | Purpose | Notes |
|---|---|---|---|
| `GET /v1/instance/jobs` | `instance.health.read` | filterable list of `jobs` rows | filters `kind`, `queue`, `state`, `workspace_id`, `since`, `q` (id prefix); `first/after` (max 250); fields: id, kind, queue, workspace_id, state, attempts, max_attempts, run_at, started_at, finished_at, duration_ms, last_error (<= 500 chars), requested_by_id; never the payload (only `payload_bytes`) |
| `GET /v1/instance/jobs/{id}` | `instance.health.read` | one run | adds `result`, `chain_id`, `dispatched_at`, `heartbeat_at`, redacted payload keys |
| `POST /v1/instance/jobs/run` | `instance.settings.manage` | run a kind now | body `{kind, workspace_id?, payload?, dry_run, estimate_of?, reason}`; `202 {job_id}`; kind must be enabled and registered; `payload` must be `{v:1,...}` <= 64 KB; kinds with `supports_dry_run` refuse `dry_run=false` unless `estimate_of` names a succeeded dry run of the same kind and scope less than 24 h old (`409 dry_run_required`); `423 legal_hold` for purge kinds; banned workspace -> `409 account_banned` (platform kinds exempt); idempotency key per `(kind, workspace_id, payload sha256, minute)` |
| `POST /v1/instance/jobs/{id}/retry` | `instance.settings.manage` | re-queue a `failed`/`dead` job | resets `attempts`, keeps payload; `409 job_not_retryable` otherwise |
| `POST /v1/instance/jobs/{id}/cancel` | `instance.settings.manage` | cancel `queued`/`running` | running jobs stop at the next batch boundary (cancel flag) |
| `GET /v1/instance/queues` | `instance.health.read` | one row per queue (22, or 23 with `siemSink`) | depth, in flight, oldest age s, DLQ count, concurrency, paused, last failure at |
| `POST /v1/instance/queues/{name}/pause`, `/resume` | `instance.settings.manage` | pause/resume | AWS: disable/enable the ESM (F27 6.4); Postgres: skip claim; `jobs.queue.<name>.paused` in `instance_config` |
| `POST /v1/instance/queues/{name}/redrive` | `instance.settings.manage` | DLQ -> source queue | body `{limit (<= 1000), reason}`; returns `{requested, moved}` |
| `GET /v1/instance/ticks` | `instance.health.read` | one row per tick (rows of `job_schedules` with a tick key) | cadence, last success, last duration, last error, lag, consecutive failures, enabled |
| `POST /v1/instance/ticks/{name}/run` | `instance.settings.manage` | run one tick once | body `{due?, reason}`; runs `scheduler.Handle(name, due)`; due times make a repeat safe; `409 tick_running` while a run is in flight |
| `POST /v1/instance/ticks/{name}/enable`, `/disable` | `instance.settings.manage` | toggle | `jobs.tick.<name>.enabled`; `tick-outbox` and `tick-health` cannot be disabled here (use `outbox_relay_state.paused` and maintenance mode) |
| `GET /v1/instance/job-kinds` | `instance.health.read` | the registry with live stats | queue, cadence, slot, class, run_mode, max_attempts, supports_dry_run, enabled, runs 24 h, failures 24 h, success rate, p50/p95 duration (from `jobs` rows and EMF `JobDurationS`), next_run_at |
| `PATCH /v1/instance/job-kinds/{key}` | `instance.settings.manage` | `{enabled, reason}` | only `enabled` is writable; `jobs.kind.<key>.enabled` |
The page `/instance/jobs` has four tabs (Queues, Ticks, Kinds, Runs) bound to the endpoints above; acts open a reason dialog; the Runs tab offers Retry, Cancel and "Run now" with a payload editor; purge kinds show the dry-run result before enabling the live run. Polling interval 15 s (no push channel).

**`dq job run <kind>` contract** (`tools/dq/cmd/job.go`; `tick.go`, `queue.go` for the other two groups):
```
dq job run <kind> [--workspace <id|slug>] [--payload @file.json|-] [--dry-run] [--estimate-of <job_id>]
                   [--as-tick --due <RFC3339>] [--wait] [--timeout 15m] [--reason "<text>"] [--idempotency-key <k>]
                   [--stage <stage> | --local] [--json]
dq job list  [--kind K] [--state S] [--workspace W] [--since 24h] [--limit N]
dq job retry <job_id> --reason "<text>"      dq job cancel <job_id> --reason "<text>"
dq tick run <tick> [--due <RFC3339>] --reason "<text>"
dq queue pause|resume <queue> --reason "<text>"      dq queue redrive <queue> [--limit N] --reason "<text>"
```
Behaviour: `--stage` (default the active stage) calls the API of 4.3 with the signed-in instance admin's credentials (`dq login`); it never touches SQS or the database directly. `--local` (container/dev, `QUEUE_MODE=postgres`) inserts a `jobs` row and runs the registered handler in process with the current `DATABASE_URL`; allowed only for stage `dev`/`dev-local`. `--as-tick` is for tick kinds and means "run the tick body as if due at `--due`". `--reason` is required for any stage other than local (default `dq local run`). `--dry-run` exits 2 for kinds without `supports_dry_run`. `--wait` polls until a final state. Exit codes: 0 succeeded (or accepted without `--wait`), 1 job failed or dead, 2 usage or validation error, 3 forbidden or refused (`legal_hold`, banned workspace, `dry_run_required`, kind disabled), 4 `--timeout` reached. `--json` prints `{job_id, kind, state, attempts, duration_ms, result}`. The command is idempotent for the same `(kind, workspace, payload, minute)` unless `--idempotency-key` is given.

---
## 5. Events, notifications, webhooks, realtime

- **Emits (names already in `catalogs/events.md`, emitted by platform code, not by CDK):** `system.health_changed`, `system.outbox_lag_alert`, `system.dlq_message_received`, `system.partition_maintained`, `audit_anchor.written`. This feature provides the Lambda wiring, SQS DLQ redrive hook and CloudWatch alarms that correspond to them (Section 12.4). The DLQ hook: each DLQ has an SQS event source mapping to `worker-events` role `dlq` which emits `system.dlq_message_received` (does not reprocess).
- **Consumes:** none.
- **New events/permissions:** no permission atoms. Nine instance-audit events for the Jobs page actions (`job.run_requested`, `job.retried`, `job.canceled`, `job_kind.toggled`, `queue.paused`, `queue.resumed`, `queue.redriven`, `tick.toggled`, `tick.run_requested`) are registered in `catalogs/addenda/Z2-events.md` (no `F27-*` addendum is needed).
- **Realtime infra:** Section 6.7 (hybrid default: push for open issue, inbox and active comment thread over WebSocket or SSE Function URL; polling for everything else; collab WebSocket).
- **Webhooks:** outbound webhook delivery originates in the VPC via NAT (Section 10.4); egress IP is the NAT's Elastic IP and is documented to customers (allow-list) in the admin integrations page.

---
## 6. Architecture and CDK design (this feature's "backend design" core)

### 6.1 Stacks and dependency order
Stack names `dq-<stage>-<name>`. All from one app `bin/draqen.ts`; `cdk deploy 'dq-prod-*'` deploys all in order.

```
security ──► network? ──► data ──► migrate ──► (runner invoked by pipeline)
   │             │          │
   ├──► storage  └──────────┴──► compute ──► edge ──► observability
   └──► messaging ───────────────► compute        mail ◄── storage, compute
```
| Stack | Contents | Replacement-sensitive (guarded) |
|---|---|---|
| `security` | KMS keys (`data`, `audit`, `app`), SSM parameter tree `/draqen/<stage>/*`, permission boundary managed policy, alarm SNS topic, CI deploy role (trust OIDC) | KMS keys |
| `network` (optional; **absent in the default Neon stack**) | VPC `/20`, 2 AZ, public + private-isolated + private-egress subnets, NAT instance ASG(s) or NAT gateway, S3 gateway endpoint, security groups | VPC, EIPs |
| `data` | **default `dbAccess=neon`**: no AWS database resources; SSM parameters for the pooled/direct DSNs and the Neon API key reference, the Neon project/branch/roles created by `dq neon bootstrap` (not by CloudFormation: no official CDK construct is assumed, U) and a CloudWatch alarm set on Neon metrics via the metrics export (Scale) or the Neon API poller; **or** `dbAccess=rds`/`rds-proxy`: RDS Postgres 16, parameter group, subnet group, SG, optional RDS Proxy, Performance Insights, secret | RDS instance (rds mode); Neon project is `RETAIN` by construction (never deleted by `cdk destroy`) |
| `storage` | buckets `files`, `exports`, `mail`, `audit` (Object Lock), `site` (UI + KB), lifecycle, CORS | all buckets (RETAIN) |
| `messaging` | 22 SQS queues + DLQs, scheduler group, schedules, scheduler DLQ | none |
| `migrate` | Lambda `migrate` (zip), SG, role `draqen_owner` connect permission, master secret read | none |
| `compute` | Lambdas + aliases + CodeDeploy apps, HTTP API + custom domain, WebSocket API, authorizer, ESMs, Function URL | none |
| `mail` | SES identity, configuration set, event destinations, receipt rule set and rule, SNS topics | SES identity |
| `edge` (always `us-east-1`) | ACM cert, CloudFront distribution (+OAC), WAF web ACL, response headers policy, DNS records | none |
| `observability` | alarms, composite alarms, dashboard, log groups settings, budgets, anomaly monitor, synthetic probe schedule | none |

Cross-region: if `primaryRegion != us-east-1`, `edge` uses `crossRegionReferences: true`. With `secondaryRegions`, see Section 6.10 for the extra `dr-<region>` stacks. The `network` stack is created when `networkMode != none`.

### 6.2 Construct files (exact paths, one concern per file, each <= ~150 lines)
```
deploy/cdk/
  bin/draqen.ts
  cdk.json                           # context defaults (Section 6.9)
  package.json  tsconfig.json  jest.config.js
  config/environments.json
  lib/config/schema.ts               # zod schema (Section 4.2)
  lib/config/load.ts                 # merge cdk.json < the `config/environments.json` entry < -c
  lib/config/queues.ts               # table from events.md 5.1 and 5.2
  lib/config/ticks.ts                # table from events.md 6 (cadence groups)
  lib/config/lambdas.ts              # memory, timeout, concurrency, db user, policies per function
  lib/config/api-groups.ts           # apiShape module groups and capacity shares
  lib/config/features.ts             # zod fragment for features.collab / features.push (Section 6.11)
  lib/shared/naming.ts  tags.ts  removal.ts
  lib/shared/aspects/nag.ts          # cdk-nag AwsSolutions + custom rules
  lib/shared/aspects/guard-stateful.ts
  lib/stacks/security-stack.ts  network-stack.ts  data-stack.ts  storage-stack.ts
  lib/stacks/messaging-stack.ts  migrate-stack.ts  compute-stack.ts  mail-stack.ts
  lib/stacks/edge-stack.ts  observability-stack.ts
  lib/constructs/kms-keys.ts  permission-boundary.ts  alarm-topic.ts  ci-deploy-role.ts
  lib/constructs/nat-instance.ts  vpc-endpoints.ts  security-groups.ts
  lib/constructs/pg-instance.ts  pg-params.ts  pg-proxy.ts  neon-params.ts  db-access.ts
  lib/constructs/secure-bucket.ts  audit-bucket.ts  site-bucket.ts
  lib/constructs/queue-pair.ts  scheduler-group.ts  tick-schedules.ts
  lib/constructs/go-function.ts  function-env.ts  function-policies.ts
  lib/constructs/http-api.ts  route-table.ts  authorizer.ts  api-shape.ts
  lib/constructs/worker-mappings.ts  stream-function.ts  collab-ws-api.ts      # collab-ws-api only when features.collab=apigw
  lib/constructs/push-ws-api.ts  push-fanout.ts                                   # only when features.push=ws (separate API and Lambda)
  lib/constructs/collab-container.ts  collab-alb.ts                               # only when features.collab=container
  lib/constructs/feature-gates.ts                                                 # single place that reads features.* (Section 6.11)
  lib/constructs/canary-deploy.ts  pre-traffic-hook.ts
  lib/constructs/ses-sending.ts  ses-inbound.ts
  lib/constructs/ui-distribution.ts  waf.ts  response-headers.ts  dns.ts
  lib/constructs/alarms/api.ts  alarms/db.ts  alarms/queues.ts  alarms/platform.ts  alarms/mail.ts  alarms/edge.ts
  lib/constructs/dashboard-overview.ts  budgets.ts  synthetic-probe.ts
  test/*.test.ts  test/fixtures/*.json
```

### 6.3 Buckets (`storage-stack.ts`)
Names `dq-<stage>-<account>-<purpose>` (globally unique). All: block public access, `enforceSSL`, SSE-KMS with bucket key, `removalPolicy: RETAIN` in staging/prod, `autoDeleteObjects` only in dev.

| Purpose | Key | Versioning | Lifecycle | Notes |
|---|---|---|---|---|
| `files` | `data` | on | noncurrent versions expire 30 d; abort incomplete multipart 7 d | keys `files/<workspace_id>/<file_id>`; **presigned POST** (with `content-length-range` from `limits.*`, content-type condition) so the size cap is enforced by S3, not trusted from the client; CORS: UI origins + host dashboard origins from config `corsOrigins` |
| `exports` | `data` | off | expire objects 14 d (app deletes at `export_jobs.expires_at`, lifecycle is the backstop) | presigned GET only |
| `mail` | `data` | on | transition to Standard-IA after 30 d (no expiry; retention is app-managed) | SES writes `raw/<messageId>`; bucket policy allows `ses.amazonaws.com` with `aws:SourceAccount` and `aws:SourceArn` conditions; SES uses the `data` key (key policy grants `ses.amazonaws.com` `GenerateDataKey`) |
| `audit` | `audit` | forced on | none (Object Lock default retention) | **Object Lock enabled at creation**. prod: compliance mode, default retention `audit.anchor.retention_days` (365). dev/staging: governance mode, 1 day, so stacks can be destroyed. Bucket policy: allow `s3:PutObject` only to role of `worker-jobs` on `anchors/*`; explicit deny of `s3:DeleteObject*`, `s3:PutBucketObjectLockConfiguration`, `s3:BypassGovernanceRetention`, `s3:PutBucketPolicy` for everyone except break-glass role `dq-<stage>-breakglass` (no one assumes it by default). Key policy: deny `kms:ScheduleKeyDeletion`/`DisableKey` except break-glass. Floci probably cannot emulate Object Lock: those tests run only against real staging (Section 11 of tests) |
| `site` | `data` (UI/KB are public; use S3-managed SSE-S3 to avoid KMS request cost and OAC+KMS complexity) | on | noncurrent 30 d | prefixes: `ui/<release_sha>/` immutable, `ui/current/` (entry file only), `kb/` (rendered by `events-publish`), `share/` (public snapshots) |

### 6.4 Queues and schedules (`messaging-stack.ts`)
`lib/config/queues.ts` is a typed array copied from events.md 5.1/5.2 (`name, kind: 'event'|'job', batch, visibilityS, maxConcurrency, maxReceive, fifo?, batchWindowS`). Rules the construct applies:
- Name `dq-<stage>-<name>`; DLQ `dq-<stage>-<name>-dlq` (retention 14 d, alarm on any message).
- SSE-SQS (`SQS_MANAGED`) not KMS (avoids per-request KMS cost; no cross-service key policy).
- **Visibility timeout = max(spec visibility, function timeout)**. A single `worker-events` Lambda has timeout 120 s, so each event queue gets VT >= 120 s; the handler enforces the spec visibility as a soft deadline (`ctx` deadline = spec - 5 s). Job queues VT = 960 s (function timeout 900 s).
- ESM: `reportBatchItemFailures: true`, `maxConcurrency` from spec (SQS minimum is 2, so specs of 1 become 2 and the handler takes a Postgres advisory lock per group key where serial order matters), `maxBatchingWindow` 0 except `events-analytics`, `events-index`, `events-rollups`, `events-views` (10 s).
- `retentionPeriod` 4 d for queues; message size 256 KB (relay stores large payloads in `outbox`, queue message holds ids only).
- Sum of ESM `maxConcurrency` for `worker-events` is 42 (see 10.3), equal to its reserved concurrency, so throttling cannot burn receive counts.
- Delay retries: SQS delay cap is 15 min; webhook retries (1 min, 1 h, 6 h) live in `webhook_deliveries.next_attempt_at` and are driven by `tick-webhook-retries`.

**Schedules** (`tick-schedules.ts`; resolution of jobs-and-schedulers G6, G7, G16, 06 28.13.4): EventBridge Scheduler schedule group `dq-<stage>` holds **eight** schedules (not one per tick and not one per job kind). Per-record tick names from events.md section 6 are grouped by cadence; every other timed job kind (about 60 instance-wide and per-workspace kinds) is dispatched by the tick `tick-jobs` from the due table `job_schedules` (06 9.8a) with a per-kind slot, so adding a scheduled kind never adds an AWS resource. Each schedule invokes alias `live` of `scheduler` with `{"ticks":[...]}`. **Payload shape (confirmed by Michael Dec 12 2026, F27:I08-fix, B59-TICK1b):** `ticks` holds only `tick-*` names, never job kinds; a schedule that would otherwise be empty lists its own name (`["tick-daily-0330"]`, `["tick-10m"]`, `["tick-weekly"]`); the physical tick resolves the due job kinds from `job_schedules`, and there is no separate `kinds` field. The kinds named in the third column are what the tick starts, not payload entries; the Lambda runs ticks concurrently under per-tick budgets (default 25 s; `tick-expiry-security` and `tick-expiry-content` 10 s each; a failed tick never blocks others) and every tick writes its result to its `job_schedules` row (heartbeat for the Jobs page and alarm 34).

| Schedule | Cron/rate (UTC) | `ticks` payload (tick names only; job kinds in the notes are resolved by the tick from `job_schedules`) |
|---|---|---|
| `tick-1m` | `rate(1 minute)` | `tick-outbox`, `tick-jobs` (step 1 `system.republish_jobs`, step 2 `system.dispatch_due`: inline 1-minute kinds `kb.stats_flush`, `desk.template_usage_fold`, `presence.sweep`, `doc.sweep_rooms`, `email.sweep_retries`, plus every class I/W kind whose `next_run_at` is due), `tick-sla`, `tick-rule-delays`, `tick-rule-schedules`, `tick-snooze`, `tick-expiry-security` (role assignments, elevations, guests, invitations, access requests, shares, api keys), `tick-expiry-content` (export files, `kb_articles.publish_at`, CSAT send and expiry), `tick-webhook-retries`, `tick-health`, `tick-integrations-imap`; the container-mode kind `system.jobs_reaper` is not a payload entry (the ticker runs it) |
| `tick-5m` | `rate(5 minutes)` | `tick-reports`, `tick-views`, `tick-sync`, `tick-integrations-health` (includes `domain.verify_poll`, `email.domain_verify`, `customer.domain_verify`), `tick-synthetic` (registered kind `system.synthetic_probe`, 12.8) |
| `tick-10m` | `rate(10 minutes)` | `tick-10m` (starts kind `system.idempotency_purge`; `rules.purge_chain_visits` is a `job_schedules` inline kind at offset `:03`) |
| `tick-15m` | `rate(15 minutes)` | `tick-digest` (`chat.audience_sweep` is a `job_schedules` kind at offset `:07`) |
| `tick-1h` | `cron(0 * * * ? *)` | `tick-cycles`, `tick-audit-anchor`, `tick-daily` (the events.md tick that dispatches kind `system.daily`, the hourly catch-up sweep of missed W-class daily rows; the local-hour dispatch itself is `system.dispatch_due`) |
| `tick-daily-0200` | `cron(0 2 * * ? *)` | `tick-retention` (events.md 6; it starts kinds `system.partitions`, `system.retention` with its per-key purge steps, `system.change_log_purge`, `notifications.purge`, per jobs-and-schedulers sections 4 and 5) |
| `tick-daily-0330` | `cron(30 3 * * ? *)` | `tick-daily-0330` (starts kinds `usage.rollover`, `usage.storage_recompute`, `notifications.reconcile_counters`, `issues.reconcile_rollups`, `license.verify`, `issues.purge_trash`, `issues.expire_drafts`; **`files.reap_orphans` is hourly only**, slot `:53`) |
| `tick-weekly` | `cron(0 4 ? * SUN *)` | `tick-weekly` (starts kind `issues.thin_text_versions`) |

Fan-out numbers: 8 schedules = 1 994 invocations per day (1 440 + 288 + 144 + 96 + 24 + 2 daily + weekly), free tier of Scheduler (14 M per month) and about 60 000 `scheduler` invocations per month. One schedule per kind and tick (about 110) would be about 30 000 invocations per day (about 0.9 M per month, roughly $0.5 of Lambda) but 19 separate DB connections and wake-ups every minute; the dispatcher costs one indexed query per minute (`job_schedules (next_run_at) WHERE enabled`, 85 rows at 1 workspace, about 1 300 at 50 workspaces). The slot table (instance-wide fixed UTC slots 02:44-04:27, hourly minute offsets, per-workspace local-hour class W) is `lib/config/slots.ts`, generated into the `job_kinds` seed by `dq gen schedules` (I36); the last instance-wide slot is 04:27 so nothing overlaps the RDS backup window 04:30-05:30.

**Retry and redrive policy (G13, one value each; events.md 5.1/5.2 and this section win over `jobs.max_attempts` 8 of the older 06 text and over the `max receive 5 -> DLQ` generalisation in `ci-cd.md`).** Event queues: `maxReceiveCount` 5, except `events-rules` 3, `events-publish` 3, `notify-push` 3. Job queues (all seven `jobs-*`): `maxReceiveCount` **5**, backoff 30 s, 60 s, 120 s, 240 s (cap 1 h) set by the handler through `ChangeMessageVisibility`; `jobs.max_attempts` default is 5 so Postgres mode behaves the same. A kind may lower attempts (`integrations.refresh_token` 4, `integrations.expire_prev_secret` and `integrations.expiry_warn` 3), never raise them. Scheduler targets: 2 retries, max event age 300 s (`tick-1m`, `tick-5m`) or 3 600 s, DLQ `dq-<stage>-scheduler-dlq`. Permanent errors are acked with a DLQ record (no retries). Queue count: 22 queues by default plus `events-audit-siem.fifo` when `siemSink` is true (23); each with a DLQ, plus the scheduler DLQ.

**Queue pause.** The Jobs page and `dq queue pause <queue>` disable the queue's event source mapping (`lambda:UpdateEventSourceMapping`, scoped to ESMs tagged `dq:stage=<stage>`; statement supplied by I37 as `lib/config/jobs-admin-policy.ts` and imported by I09) so paused queues do not burn receive counts; in container mode the worker skips claiming. Redrive uses SQS `StartMessageMoveTask` from the DLQ to its source.

Target retry policy: 2 attempts, max event age 300 s for `tick-1m`/`5m`, 3600 s for the rest; target DLQ `dq-<stage>-scheduler-dlq` (alarm). RDS backup window is `04:30-05:30` so it does not overlap `tick-retention` or any class I slot.

### 6.5 Compute (`compute-stack.ts`)
`GoFunction` (`go-function.ts`): `lambda.Function` with runtime `PROVIDED_AL2023`, `Architecture.ARM_64`, handler `bootstrap`, code from `dist/lambda/<name>/` (built by `dq build lambda`), explicit `LogGroup` with retention by `observability.level` (14/30/90 d), `ParamsAndSecretsLayer` **not** used (we read SSM at init with the SDK), `tracing` from `xray`, environment from `function-env.ts`, `role` from `function-policies.ts` with `permissionsBoundary`, `currentVersion` with alias `live`, `reservedConcurrentExecutions`, `deadLetterQueue` only for async invokes (`email-in`).

| Function | Memory MB | Timeout s | Reserved concurrency | Subnets | DB user | Trigger |
|---|---|---|---|---|---|---|
| `api` | 512 (ctx) | 29 | 40 | private-egress | `draqen_app` | HTTP API `$default` + explicit public routes |
| `authorizer` | 256 | 5 | 10 | private-egress | `draqen_app` (D-F27-6) | HTTP API Lambda authorizer (simple response, TTL 60 s, identity source `Authorization` + `X-Draqen-Workspace`) |
| `worker-events` | 512 | 120 | 42 | private-egress | `draqen_system` (+`draqen_rollup` for `events-rollups`) | 15 SQS ESMs + DLQ ESMs |
| `worker-jobs` | 1536 | 900 | 5 | private-egress | `draqen_system`, `draqen_rollup` | 7 SQS ESMs |
| `scheduler` | 256 | 60 | 3 | private-egress | `draqen_system` | EventBridge Scheduler targets |
| `email-in` | 512 | 60 | 5 | private-egress | `draqen_app` | SES receipt rule Lambda action (async) + SNS feedback topic |
| `stream` | 256 | 900 | 20 | private-egress | `draqen_app` | Function URL with `RESPONSE_STREAM`, auth `NONE` + ticket check in code; created **only when `features.push=sse`** (and `realtimeMode` is not `poll`) |
| `collab` | 512 | 29 | 10 | private-egress | `draqen_app` | collab WebSocket API routes; created **only when `features.collab=apigw`** (absent for `off` and `container`) |
| `push` | 256 | 10 | 10 | private-egress | `draqen_app` | **separate** push WebSocket API routes `$connect`, `$disconnect`, `subscribe`, `ping`; created **only when `features.push=ws`**; the fan-out itself runs in `worker-events` |
| `migrate` | 1024 | 900 | 1 | private-egress | `draqen_owner` | direct invoke by pipeline (`dq migrate run`) |
| `pre-traffic-hook` | 256 | 60 | none | private-egress | none | CodeDeploy hook; runs readiness + smoke on the new `api` version |

Notes:
- `api` memory/timeouts per ADR-011 (512-1024 MB, 29 s). Tune with `dq tune api` (AWS Lambda Power Tuning state machine, executed manually) after the Phase 0 cold-start spike; change via `apiMemoryMb`.
- Neon mode: no VPC attachment (`vpc` omitted) for every function except none; `migrate` too.
- Lambda quota prerequisite: account concurrency >= 1000 (new accounts are often limited far below this) **(unverified)**; runbook step in Section 11.9.
- `apiShape: module` creates one `api-<module>` function per group in `api-groups.ts` with the same zip, `DRAQEN_ROUTE_GROUP=<module>`, reserved concurrency `max(4, ceil(apiReservedConcurrency * share))` where shares sum to <= 1.25 (headroom); `route` creates per-operation functions up to the HTTP API route quota (300 routes by default **(unverified)**; beyond that the construct falls back to module for the remainder and logs a synth warning). `apiPins: {"<operationId>": "<fnName>"}` moves single routes to their own function in any shape.

### 6.6 HTTP API, WebSocket API, edge
- **HTTP API** (`http-api.ts`): `$default` route -> `api` alias `live` with the Lambda authorizer; explicit routes without authorizer for operations whose OpenAPI `security: []` (list generated by `dq gen routes` into `deploy/cdk/generated/public-routes.json`: health, version, share, oauth token/authorize, webhook-in, integration events, email inbound, auth realm callbacks, file presigned redirect). CORS is handled by the app (per-workspace CORS, 12-api section 12), so the API-level CORS config is **disabled** and `Access-Control-*` come from Lambda. Stage default throttle `rate 100 / burst 200` per second (200 users) **(tunable)**; `$default` stage auto deploy. Access logs JSON to log group only at `standard`+. `disableExecuteApiEndpoint: true` when a domain exists (origin is the regional custom domain `origin.<domain>`).
- **No WAF on HTTP API directly** (AWS WAF does not attach to HTTP APIs **(unverified, re-check)**): WAF sits on CloudFront and CloudFront fronts the API (`/v1/*` behaviour). A secret header `X-Origin-Verify: <value>` is added by CloudFront and checked by the authorizer/`api` middleware for every request that did not come through a mock/local path; value in SSM `/draqen/<stage>/edge/origin-verify`, current and previous accepted, rotated every 90 d (`dq rotate origin-verify`).
- **Edge** (`edge-stack.ts`, `ui-distribution.ts`): one distribution, aliases `app.<domain>`; behaviours: default `/*` -> S3 `site` via OAC (`ui/`), `/ui/*` immutable (cache 1 y) except `ui/current/*` (TTL 60 s, stale-while-revalidate 300 s), `/kb/*` and `/share/*` -> S3 `site`, `/v1/*` -> HTTP API custom domain (`CachingDisabled`, origin request policy `AllViewerExceptHostHeader`, forwards `Authorization`, `Origin`, `X-Draqen-Workspace`, `Idempotency-Key`), SPA fallback: custom 403/404 -> `/index.html` only for default behaviour (not `/v1`). TLS `TLSv1.2_2021`, HTTP/2+3, response headers policy: HSTS, `X-Content-Type-Options`, `Referrer-Policy`, CSP with `frame-ancestors` from `embedOrigins` (iframe mode, ADR-003). Price class `PRICE_CLASS_100`. Access logging off by default (cost).
- **WebSocket APIs (both optional, Section 6.11).** (1) **Collab API** (`collab-ws-api.ts`, only `features.collab=apigw`): API Gateway WebSocket, route group `$connect` (ticket validated in `collab`), `$disconnect`, `sync`, `update`, `awareness`, `ping`, `$default`; idle timeout default 10 min, hard connection cap 2 h (matches `collab_connections.expires_at`, data-model 04). Custom domain `collab.<domain>` (regional cert), no WAF (ticket is single use, 30 s). Stage throttle 50 rps / 100 burst per connection group **(tunable)**; `$connect` rejections reach clients as 4xx (Floci answers 403 for all of them, real status mapping to be checked); `collab` has reserved concurrency 10 and role permission `execute-api:ManageConnections` on `arn:...:<api>/<stage>/POST/@connections/*` of **this API only**. (2) **Push API** (`push-ws-api.ts`, only `features.push=ws`): a **different** API Gateway WebSocket API, stage and Lambda (`push`), custom domain `push.<domain>`, routes `$connect`, `$disconnect`, `subscribe`, `ping`, `$default`; its own ticket key and `ManageConnections` scope; connection rows in `stream_connections`. The two APIs share no route, Lambda, role or domain; either can exist without the other. With both flags `off` this bullet creates nothing.
- **DNS** (`dns.ts`): Route 53 records only when `hostedZoneId` is given: `app` (CloudFront alias A/AAAA), `origin` (regional API custom domain; with `secondaryRegions` a latency-free **failover** record set, primary + secondary, Section 6.10), `collab` and `push` (same pattern, created only when the matching feature is on), SES DKIM CNAMEs, SES MAIL FROM MX/TXT, SPF/DMARC TXT starting policy `p=none` (admin raises later).

### 6.7 Realtime modes (`realtimeMode`, D-F27-5 answered Nov 17: hybrid)
**Rule.** Push (server-initiated) only for three channel kinds: the **open issue** (`issue:<id>`, includes its comments, attachments, presence), the user's **inbox** (`inbox`) and the **active comment thread** (`thread:<type>:<id>` for docs/KB/other threaded comments). Everything else (lists, boards, other teams' changes, `ws`, `user`, `sys`, dashboards) is **polled** and arrives within seconds. Client behaviour and wire: F17 8.6, F26 8.6, ADR-012 item 7.
| Mode | How | Propagation target (15-performance-budget) | Use |
|---|---|---|---|
| `hybrid` (default) | push channels above via `pushTransport`; poll `GET /v1/events/poll?since=` for the rest: **`realtime.poll_interval_s` (default 5 s visible, +-10% jitter; 60 s hidden tab; ADR-012 amendments)**; poll returns 204 with `last_sync_id` when nothing | subscribed objects < 1 s p95; lists/boards interval + 1 s (about 6 s) | production |
| `poll` | no push; polling for everything (inbox too, at the effective `poll_interval_s`, default 5 s) | everything < 5 s p95 (open issue included) | dev, tiny installs, kill switch fallback |
| `push-all` | every channel pushed | everything < 1 s p95 | only if a customer pays for it; cost row in Section 15 |
| container/on-prem | the API process holds SSE streams and uses `LISTEN/NOTIFY`; always effectively push-all | < 1 s | on-prem |
| collab (optional, separate, **default off**) | collab WebSocket API routes or container server, only with `features.collab` (F12) | n/a | docs co-editing; never part of the push transport |
**Gating (Nov 19).** Push exists only with `features.push` != `off`; the shipped default is `off`, so a fresh deployment polls everything (cost 6.7a, `poll` row) and `hybrid` in `realtimeMode` is a policy waiting for a transport. Our production sets `features.push=ws`. The hybrid cost figures below assume push is on. `ws` is the default **choice** on Lambda when push is wanted.
**`features.push` (formerly `pushTransport`).**
| Transport | How | Cost behaviour (all **unverified**) |
|---|---|---|
| `ws` (when `features.push=ws`) | the **separate push WebSocket API** (`push-ws-api.ts`, never the collab API; `$connect` uses its own ticket key); a fan-out handler on `worker-events` (triggered by the existing outbox relay after commit, no new queue) reads `change_log` rows since the last push, applies the F17 `Filter` per connection and posts invalidations with `ManageConnections`; connection rows live in the `stream_connections` UNLOGGED table already owned by F17 (`transport` column request R11) | $0.25 per M connection-minutes + $1 per M messages: 200 users x 4 h x 22 d = ~1.06M conn-min = **~$0.3** + ~1M invalidations = **~$1** |
| `sse` | `stream` Lambda via Function URL with response streaming (F17 U12) | Lambda **bills wall-clock for the whole stream**: `GB-s = streams_per_month * 900 s * memoryGB`; one user online 4 h/day over 22 days = 352 streams x 900 s x 0.25 GB = ~79,200 GB-s ~ $1.05 at $0.0000133334/GB-s arm **per connected user** (~$210/mo for 200 users). Hybrid does not shrink this because inbox needs a connection per online user; hence `ws` is the default on Lambda |
**Hybrid cost for our 200-user deployment (unverified; replace after the first month, Section 15; recomputed Nov 20 at the 5 s default with the 6.7a assumptions):** polling = 26.6M visible-seconds / 5 s + ~0.2M hidden-tab requests = **~5.5M requests/month**, about $5.5 API Gateway + $2.2 Lambda = **~$7.7**; WebSocket push (only when `features.push` is not `off`) adds ~$1.3, so hybrid is about **$9.0/mo** (matches the 6.7a table). The earlier figures (12.7M at a flat 4 s, ~8M with back-offs, +$6.6/mo delta) are withdrawn: they did not follow the 6.7a assumptions (the same assumptions at a flat 4 s give 6.85M requests, ~$9.6). With the cached head-pointer endpoint (`GET /v1/sync/head`, N8 c, F17-U37) idle polls become cache hits that cost no Lambda duration, so the Lambda part is an upper bound until measured. Measure with metrics `PollRequests`, `PushConnections`, `PushMessages`, `PropagationMs{kind=push|poll}` (Section 12.3). Kill switch: `realtime.instance_push_enabled=false` (instance setting; legacy `rt.push_enabled`) makes clients fall back to full polling within 30 s. The cadence below (4 s / 15 s / 30 s) is the Nov 17 model; since Nov 18 the interval is the setting `realtime.poll_interval_s` and costs per setting are in 6.7a.
**Phase 0 spike S-RT** (before enabling `ws` push in prod): WebSocket fan-out latency p95 < 1 s at 200 connections with the filter applied, reconnect storm behaviour, 2 h cap handling, cost per message; fallback `pushTransport: sse`.

### 6.7a Cost model per realtime mode and poll interval (Nov 18, policy in F17 8.6a; all figures unverified)
The transport is a setting (`realtime.mode`, `realtime.poll_interval_s` 1..60 default 5, floors `realtime.min_poll_interval_s` and plan floors), so cost is a function of the settings. **Assumptions:** 200-user deployment = 120 daily actives x 4 h x 22 days, 70% of that time with a visible tab (7,392 visible hours = 26.6M visible-seconds), hidden/idle tabs poll at 60 s (~0.2M requests); 10k-user deployment = 6,000 daily actives, same behaviour (x50: 1.33G visible-seconds, ~9.5M hidden requests). One poll = one batched request (all poll scopes together). Unit prices: API Gateway HTTP $1.00/M, Lambda (arm64, 256 MB, ~20 ms, request fee included) ~$0.40/M, so **~$1.40 per million polls**; polls are not cached (WAF adds $0.60/M if on, not counted). Peak rps = concurrent visible users / interval (peak concurrency ~50% of daily actives).

**Poll cost per setting (hybrid or poll mode; the polled channels cost the same in both):**

| `poll_interval_s` | 200 users: requests/mo | peak rps | API GW | Lambda | total/mo | 10k users: requests/mo | peak rps | API GW | Lambda | total/mo |
|---|---|---|---|---|---|---|---|---|---|---|
| **1 s** | 26.8M | 60 | $26.8 | $10.7 | **~$37** | 1,340M | 3,000 | $1,340 | $536 | **~$1,880** |
| **2 s** | 13.5M | 30 | $13.5 | $5.4 | **~$19** | 675M | 1,500 | $675 | $270 | **~$945** |
| **5 s** (default) | 5.5M | 12 | $5.5 | $2.2 | **~$7.7** | 276M | 600 | $276 | $110 | **~$386** |
| **10 s** | 2.9M | 6 | $2.9 | $1.1 | **~$4.0** | 143M | 300 | $143 | $57 | **~$200** |
Requests scale as `visible_seconds / interval`; doubling the interval halves the cost. At 1 s and 10k users the poll path needs ~3,000 rps (reserved concurrency, DB probe `change_log` PK lookups ~3k qps): do not allow it on shared hosted tenants (instance floor `realtime.min_poll_interval_s=2` or plan floors, F17 8.6a / 16).

**Per mode, total realtime cost per month (hybrid and push add push cost on top of the polling shown above; push-all keeps only a 60 s catch-up poll):**

| Mode (5 s unless stated) | 200 users | 10k users | Notes |
|---|---|---|---|
| `poll` 5 s | ~$7.7 | ~$386 | no connections, no connection minutes; updates <= interval + 1 s |
| `poll` 10 s | ~$4.0 | ~$200 | cheapest |
| `hybrid` 5 s over `ws` (default) | ~$9.0 (+$1.3 push: 1.06M conn-min $0.27 + ~1M msgs $1) | ~$444 (+$58: 31.7M conn-min $7.9 + ~50M msgs $50) | pushed channels < 1 s |
| `hybrid` 10 s over `ws` | ~$5.3 | ~$258 | same push cost, slower lists |
| `push` over `ws` (all channels) | ~$7 (conn $0.3 + ~5M msgs $5 + fan-out Lambda $1 + 60 s catch-up $0.5) | ~$360 (conn $8 + ~250M msgs $250 + fan-out $60 + catch-up $40) | everything < 1 s; message cost dominates and grows with change rate |
| `push` over `sse` (Lambda streaming) | ~$210 | ~$6,300 (use container mode instead) | not recommended; GB-s billed for the whole stream |
**Reading the table:** at 200 users poll-only 5 s costs about as much as push (single-digit dollars), so `hybrid` is chosen for latency, not cost; at 10k users 1 s or 2 s polling costs more than all-push. **Free-plan/tiny installs:** `poll` + 10 s. **Kill switch** `realtime.instance_push_enabled=false` removes every connection cost and the 4503 closes make clients poll within 30 s; the polling bill then rises by the converted channels only (they were already batched in the poll request in hybrid).
**Hourly cost of follower polling and the lock mode (spike S2b, Nov 19; local request rates measured, all prices UNVERIFIED, real AWS pending):** the single-editor lock mode (`features.collab=off`, default) has no WebSocket and its followers poll `GET .../content` / `GET /v1/changes` with `If-None-Match` (`docs.poll.interval_s`, default 5 s). Measured request rates on a laptop (one stateless Go process and Postgres; propagation p95 = 0.99 x interval at every interval); cost at HTTP API USD 1.00/M, REST API USD 3.50/M, Lambda arm64 256 MB 15 ms billed (assumption, local p50 is 2-3 ms), no data transfer, RDS or logs:

| clients | interval | req/s | HTTP API USD/h | Lambda USD/h | total HTTP USD/h | total REST USD/h |
|---|---|---|---|---|---|---|
| 200 | 1 s | 198 | 0.71 | 0.18 | 0.89 | 2.67 |
| 200 | 2 s | 100 | 0.36 | 0.09 | 0.45 | 1.34 |
| 200 | 5 s | 40 | 0.14 | 0.04 | 0.18 | 0.54 |
| 200 | 10 s | 20 | 0.07 | 0.02 | 0.09 | 0.27 |
| 1,000 | 1 s | 989 | 3.56 | 0.89 | 4.45 | 13.35 |
| 1,000 | 2 s | 495 | 1.78 | 0.45 | 2.23 | 6.68 |
| 1,000 | 5 s | 200 | 0.72 | 0.18 | 0.90 | 2.70 |
| 1,000 | 10 s | 100 | 0.36 | 0.09 | 0.45 | 1.35 |
Cost is linear: about USD 0.00075 per client-hour at 1 s on the HTTP API (**use the HTTP API, the REST API is 3x**). Lock traffic is negligible: heartbeat 3.3 req/s and draft autosave 20 req/s per 100 editors. Local load at 1,000 clients and 5 s: 9% of one core, Postgres 5%, p99 17.6 ms, 0 errors; worst cell 1,000 clients at 1 s: 989 req/s, p99 36 ms. API Gateway account throttling (default about 10,000 req/s, burst 5,000, from memory) is not exercised. **PENDING (Saturday AWS sandbox, `spikes/README.md`):** replace these figures with the measured API Gateway HTTP API + Lambda + RDS (Proxy) request cost, billed duration and p50/p95/p99 (F12 12.15 condition 3).

**Cost guard:** per-user cap (`realtime.max_connections_per_user`, 3), per-workspace connection cap by plan (`PushConnections` vs cap, alarm 43), instance interval floor, load-shedding hint (`X-Poll-Interval`, F17 8.6a), `dq cost estimate --realtime mode=hybrid,interval=5,users=10000` prints this table for a given setting.
**Alarms (12.4 rows 41-44):** `RealtimeFallbackRate`, `PollRateAnomaly` (poll rps > 1.5x the planned `users x 0.5 / interval`), `RealtimeConnectionsNearCap`, `PropagationOverTarget`.

### 6.8 Mail (`mail-stack.ts`)
- **Outbound**: SES domain identity with Easy DKIM, custom MAIL FROM, configuration set `dq-<stage>` with event destinations (bounce, complaint, delivery, reject) to SNS `dq-<stage>-ses-feedback` -> `email-in` Lambda (kind `feedback`; it inserts into `email_suppressions`, emits `email_message.bounced`). Sending role permission is on `worker-events` (queue `notify-email`, concurrency 3).
- **Inbound**: receipt rule set `draqen-inbound` (SES allows one active rule set per region **(unverified)**), one rule with no recipient filter (matches all verified domains) and actions: (1) S3 `mail/raw/` with KMS `data` key, (2) Lambda `email-in` (async). Spam and virus verdicts go in the SES event headers; the app decides (`email_message.received` payload has `spf`, `dkim`). Unknown recipients: `email-in` returns success without creating anything and increments `InboundUnrouted`.
- **Runtime identities**: admin custom sender domains (`email_domains`) are created through the SES API by `worker-events`; the role gets `ses:CreateEmailIdentity|GetEmailIdentity|DeleteEmailIdentity|PutEmailIdentityDkimAttributes` on `arn:aws:ses:<region>:<acct>:identity/*` (cannot be narrowed by tag at creation time **(unverified)**).
- **Region caveat (flag for verification before first prod deploy)**: SES inbound email receiving is offered only in a subset of regions **(unverified)**. My recollection is that `us-east-1`, `us-west-2` and `eu-west-1` are included, so `us-west-2` should work, but this must be checked in the SES docs/console for `primaryRegion` and every `secondaryRegion` (Phase 0 checklist item in `docs/runbooks/account-setup.md`); `dq doctor` fails when `primaryRegion` has no inbound endpoint. If a chosen region lacks inbound, `mailInboundRegion` (default = `primaryRegion`) may point to another region and `email-in` runs there. SES is **per region**: sending identities, DKIM records, configuration sets and sandbox exit must be done per region; the MX record can point to **one** region at a time, so DR for inbound mail means switching MX (Section 6.10, runbook C). Sandbox exit is a manual support request (runbook 11.9). SES sending quota alarm in Section 12.4.
- **Other providers** (SMTP, SendGrid, Mailgun, IMAP): configured at runtime per workspace; no CDK impact except egress through NAT.

### 6.9 `cdk.json` context defaults
```json
{
  "app": "npx ts-node --prefer-ts-exts bin/draqen.ts",
  "context": {
    "primaryRegion": "us-west-2",
    "secondaryRegions": [],
    "failover": "manual",
    "dbAccess": "neon",
    "apiShape": "single",
    "observability.level": "minimal",
    "backupProfile": "standard",
    "bootstrapBlueprint": "software-team",
    "networkMode": "none",
    "realtimeMode": "hybrid",
    "features.collab": "off",
    "features.push": "off",
    "waf": false,
    "canary": "AllAtOnce",
    "kmsMode": "aws-managed",
    "neon.plan": "launch",
    "neon.minCu": 0.25,
    "neon.maxCu": 2,
    "neon.historyDays": 7,
    "dbInstanceClass": "t4g.small",
    "dbStorageGb": 50,
    "apiMemoryMb": 512,
    "apiReservedConcurrency": 40,
    "provisionedConcurrency": 0,
    "xray": false,
    "fileScan": "none",
    "reportsRenderer": "off",
    "siemSink": false,
    "haReplica": false,
    "@aws-cdk/core:newStyleStackSynthesis": true,
    "@aws-cdk/core:bootstrapQualifier": "dq"
  }
}
```
The `prod` entry of `config/environments.json` overrides (Neon default since Nov 20 2026: `dbAccess: neon`, `neon.plan: scale`, `neon.maxCu: 4`, `neon.historyDays: 30`, `neon.regionId: aws-us-west-2`, DR project in `aws-us-east-1`): `"features.push": "ws"` (our own prod only), `primaryRegion: "us-west-2"`, `secondaryRegions: ["us-east-1"]`, `waf: true`, `canary: "Canary10Percent5Minutes"`, `kmsMode: "cmk"`, `monthlyBudgetUsd: 150`, `domain`, `hostedZoneId`, `alarmEmails`. The `staging` entry: `dbAccess: "neon"`, `neon.plan: "launch"`, `networkMode: "none"`, `canary: "AllAtOnce"`. The `dev` entry: `dbAccess: "neon"`, `networkMode: "none"`, `observability.level: "minimal"`.

### 6.10 Regions and multi-region (D-F27-2 answered Nov 17)
**Principle.** The region is configuration (`primaryRegion`, `secondaryRegions`), never hard-coded; all ARNs, endpoints and prices derive from it (`naming.ts` takes the region). Our production: primary `us-west-2`, secondary `us-east-1` (also where the CloudFront-bound resources must live, so the secondary doubles as the home of the global edge stack). Bedrock and image generation are also `us-west-2`, so same-region calls need no cross-region traffic. Any region may be chosen for a customer deployment (data residency: all customer data stays in `primaryRegion` plus its listed `secondaryRegions`; the list is documented in the privacy statement and `GET /v1/instance` `regions`).
| Layer | Primary (`us-west-2`) | Secondary (`secondaryRegions[0]`) | Replication and rules |
|---|---|---|---|
| Postgres | **`neon` (default)**: project in `aws-us-west-2` (PITR 30 d on Scale, nightly `pg_dump` to S3 replicated by CRR) | Neon region of the secondary (`aws-us-east-1`): `secondaryRegions` non-empty adds the nightly dump copy (restore to a new project on failover, RPO <= 24 h for the dump path, PITR in the primary covers in-region loss); `haReplica: true` adds a **standby Neon project** fed by Neon-to-Neon logical replication (RPO seconds, U; compute stays awake; DDL is not replicated, so the fleet migration runner applies every migration to both projects) | `rds`: instance, PITR, backups 7 d, cross-region automated backup replication, optional cross-region read replica (needs KMS key and subnet group in the destination) |
| Aurora alternative | n/a in v1 | n/a | **Aurora Global Database** would give managed cross-region replication (RPO about 1 s, managed switchover/failover, RTO about 1 min **(unverified)**) but needs Aurora instance classes (not `t4g.small` RDS), roughly 2-3x the DB cost, and a snapshot-restore migration from RDS. `dbEngine: aurora-global` is reserved; D-F27-16 decides when to move |
| S3 `files`, `exports`, `mail`, `audit` | source buckets | destination buckets `dq-<stage>-<name>-dr` | S3 **Replication** (CRR) with delete-marker replication off for `audit`; Object Lock replicated for `audit`; replication time control optional **(unverified price)**; KMS multi-Region replica key per bucket key; `site` bucket is rebuilt by CI into both regions (no CRR) |
| KMS | CMKs created as **multi-Region primary keys** when `secondaryRegions` non-empty (`kmsMode: cmk`) | replica keys | replica key policy mirrors primary; Secrets Manager secrets replicated with `addReplicaRegion` |
| Lambda, API Gateway, SQS, EventBridge Scheduler | full stack | **pilot light**: the same CDK app synthesizes `dq-<stage>-dr-<region>-*` stacks (compute, messaging, mail, security) with `scheduleState=DISABLED`, queues empty, functions deployed but no traffic; code artifacts copied by CI to a bucket in each region (Lambda zips must be in-region) | `dq deploy prod-dr` keeps it current on every release (second pipeline stage after prod succeeds); Scheduler groups disabled until failover |
| CloudFront, ACM (edge), WAF (scope CLOUDFRONT) | always `us-east-1` | n/a | one global distribution with **origin group** (primary origin = primary regional API custom domain, secondary = DR regional domain; failover on 5xx/timeouts) plus the S3 `site` origin group primary-bucket then replica |
| ACM for regional API/WebSocket custom domains | cert in `us-west-2` | cert in `us-east-1` (a **separate** cert per region) | DNS-validated via Route 53 |
| Route 53 | health checks on `origin.<domain>/v1/health/ready` | failover record sets (PRIMARY/SECONDARY) for `origin`, and `collab`/`push` when those features are on; TTL 60 s | manual mode: records exist but the secondary is switched by the operator (set record to `Failover` with health check off; Section 11.5); auto mode: health-check driven (Section 11.5a) |
| SES | domain identity, DKIM, config set, inbound rules in `primaryRegion` | identity + DKIM + config set pre-created and production access requested; inbound receipt rule set deployed but MX points to the primary | inbound DR = change MX (TTL 300 s); see 6.8 caveat on inbound region availability **(verify)** |
| Secrets, SSM parameters | per region; `/draqen/<stage>/db/host` etc. replicated by `dq deploy prod-dr` | | |
**CDK mechanics.** One app, `env.region` per stack; `crossRegionReferences: true` where the edge stack reads primary outputs; replica resources use `CfnReplicationConfiguration`/`CfnDBInstance` with `sourceDBInstanceIdentifier` ARN for the replica. `config/prod.json` is the only place the DR region is named. `dq cdk-guard` blocks replacement of replica/replication resources.
**Prices differ by region.** `tools/dq/internal/cost/prices.go` has a table per region (`us-west-2` Lambda/API Gateway/RDS list prices are the same as `us-east-1` for the services we use as far as known **(unverified)**; data transfer between regions is $0.02/GB **(unverified)**). Cost table in Section 15 is for `us-west-2` primary.

### 6.11 Feature gating of WebSocket infrastructure (owner rule, Nov 19)
**Rule.** The collab WebSocket route group and the `collab` Lambda are deployed **only** when CDK context `features.collab` is set (`off` default, `apigw` or `container`). The realtime push transport is **independent**: separate API, routes, Lambda, domain and connection table, switched by its own flag `features.push` (`off` default, `ws`, `sse`). With both `off`:
- no `AWS::ApiGatewayV2::Api` of protocol `WEBSOCKET`, no `collab`, `push` or `stream` Lambda, no Function URL, no ALB, no ECS cluster or Fargate service, no `ManageConnections` permission, no collab or push alarms, log groups or dashboard widgets, no custom domains `collab.*` or `push.*`;
- the application writes **no** rows to `collab_connections` or `stream_connections` (the tables exist, they belong to the migrations, but stay empty) and the `worker-events` fan-out hook is not registered;
- `GET /v1/version` returns `transports: {push: "none", collab: "none"}` and the clients never open a socket: F26 does not construct `PushTransport` (everything is polled, 6.7a `poll` row), F12 uses the single-editor lock mode and never calls `POST /collab-ticket` (it would answer `409 collab_unavailable_infra`).

**Audit of every consumer of WebSocket API Gateway or the collab Lambda**
| Consumer | Needs | Flag | Note |
|---|---|---|---|
| F12 live co-editing, serverless path (V1) | collab WebSocket API + Lambda `collab`, `collab_connections` | `features.collab=apigw` | default transport when collab is wanted |
| F12 live co-editing, container path (V2) | Fargate `collab-server` + ALB WebSocket target, `collab_connections` | `features.collab=container` | no API Gateway WebSocket API and no `collab` Lambda |
| F17 hybrid and push realtime over WebSocket | **separate** push API + Lambda `push` + fan-out hook, `stream_connections` | `features.push=ws` | no longer shares routes with collab (this supersedes the earlier "collab API gets an events route family") |
| F17 push over SSE | Lambda `stream` + Function URL (streaming) | `features.push=sse` | no WebSocket |
| S6 spike options | any option that reuses the collab API is superseded by the separate push API | n/a | S6 measures the push API on its own |
| F26 `PushTransport` (SSE and WebSocket adapters) | transport advertised by `GET /v1/version` | reads `transports.push` | never opens a socket for `none` |
| F27 6.6, 6.7, I15, I35, I46 | the constructs above | both | gated in `feature-gates.ts` only |
| Other features (F16 mail, F20 integrations, F23 dashboards, F19 webhooks) | none | none | they use HTTP, SQS or SES; none may add a WebSocket route |

**Resources by flag value** (the synth test of RULE-24 asserts this table)
| Resource | both `off` | `collab=apigw` | `collab=container` | `push=ws` | `push=sse` |
|---|---|---|---|---|---|
| API Gateway WebSocket API | none | collab API | none | push API | none |
| Lambda `collab` | none | yes | none | none | none |
| Lambda `push` | none | none | none | yes | none |
| Lambda `stream` + Function URL | none | none | none | none | yes |
| ALB + ECS service `collab-server` | none | none | yes | none | none |
| Writes to `collab_connections` | none | yes | yes | none | none |
| Writes to `stream_connections` | none | none | none | yes | yes |
| Domains `collab.*` / `push.*` | none | collab | collab (ALB) | push | none |
| `transports` advertised | `none`/`none` | `collab: apigw` | `collab: container` | `push: ws` | `push: sse` |

**Cost statement (from memory, unverified).** API Gateway WebSocket charges per message and per connection-minute and has no idle fee, so gating mainly removes surface area (APIs, Lambdas, IAM, alarms, certificates, runbooks), the ALB and Fargate standing cost of the container path (about USD 51 per month, F12 10.7) and operations work; it saves little by itself while nobody connects. The savings that matter are listed in 6.12.

**Mechanics.** `lib/config/features.ts` validates the values (zod); `lib/constructs/feature-gates.ts` exposes `collabEnabled`, `collabTransport`, `pushTransport` to the stacks (the only place `features.*` is read); `internal/platform/transports` reads `DRAQEN_FEATURES_COLLAB` and `DRAQEN_FEATURES_PUSH` and builds the `transports` object of `GET /v1/version` (`push_url` and `collab_url` only when on). Turning a flag on or off is a normal deploy (the constructs are stateless; connection tables are UNLOGGED and expire); turning `features.collab` off while workspaces still have `docs.collab.enabled=true` makes F12 fall back to lock mode (its mode-switch job runs the final-snapshot path) and `dq doctor` prints a warning. Compose and Helm use the same names (compose profile `collab`, `features.push` default `off`; the in-process SSE of the on-prem server is not a WebSocket and costs nothing, `DRAQEN_FEATURES_PUSH=sse` there, D-F27-19).

### 6.12 What costs money when idle (standing costs of the whole architecture)
All figures are USD per month, `us-west-2` list prices **from memory, unverified**; re-check with `dq cost idle` (6.13). "Default" is the shipped `cdk.json` default; our own prod overrides are noted.
| Component | Standing cost | On by default? | Switch that removes it | Note |
|---|---|---|---|---|
| **Neon Scale compute (prod, autoscaling 0.25 to 4 CU, average ~0.4 CU, U) + 20 GB storage + 30-day history** | ~65 + ~7 + ~2 | yes (`dbAccess: neon`) | `neon.maxCu` (hard ceiling), `neon.historyDays`; dev uses the Free plan, staging Launch (~8, scale to zero with 15-minute ticks) | the largest fixed line; Neon has no monthly minimum and no per-project fee (V), 0.222 per CU-hour on Scale and 0.106 on Launch |
| RDS PostgreSQL `db.t4g.small` single-AZ + 50 GB gp3 + RDS Proxy (comparison, `dbAccess: rds` / `rds-proxy`) | ~24 + ~6 (+ ~22 Proxy) | no | n/a | the previous default; cannot scale to zero; needs a VPC (+ NAT instance ~8) |
| NAT instance (`t4g.nano` + EBS) + its public IPv4 (only `rds` modes, or `vpc-nat-instance` for a fixed egress IP) | ~4 + ~4 | no (`networkMode: none` is the Neon default) | keep `none` | NAT Gateway is ~29 plus per-GB charges, never default |
| VPC interface endpoints (needed for `vpc-privatelink`: one per Neon service name of the region, plus SQS/KMS/SSM/SES as the Lambda leaves the public path) | ~7 per endpoint per AZ **(unverified)** plus 0.01 per GB on Neon (V, Scale) | no | keep none | PrivateLink hardened profile: roughly +23 per deployment for 2 AZ and a NAT instance **(unverified)** |
| Application Load Balancer | ~16 + LCU (about 22 together with the container path) | no | `features.collab` not `container` | |
| Fargate tasks for `collab-server` (2 x 0.5 vCPU, 1 GB) | ~29 | no | same | together with the ALB about USD 51, break-even against V1 about 1,500 editor-hours per month |
| WAF web ACL, rules, requests | ~5 + 1 per rule + 0.60 per million requests (~16 at 200 users) | prod only (`waf: true`) | `waf: false` (the default) | |
| KMS customer keys | 1 per key per month (3 keys; multi-Region replica keys +1 each) + requests | prod only (`kmsMode: cmk`) | `kmsMode: aws-managed` (free) | |
| Secrets Manager | 0.40 per secret per month (+ replica regions) | no (Neon DSNs live in SSM SecureString, no per-secret fee; RDS master secret only in `rds` mode) | keep SSM | rotation lambdas add cost |
| CloudWatch Logs | ingestion ~0.50 per GB, storage ~0.03 per GB-month; 14-day retention at `minimal` | yes, small | `observability.level: minimal`, explicit retention | never leave log groups without retention |
| CloudWatch alarms, dashboard, custom metrics | 0.10 per alarm, ~3 per dashboard beyond the free ones, 0.30 per custom metric | alarms yes (~20), dashboard at `standard`+ | `minimal` keeps only rows marked M | |
| Lambda provisioned concurrency | billed per GB-second all the time; roughly USD 5-8 per 512 MB instance-month | no (`provisionedConcurrency: 0`) | keep 0 unless the measured p99 cold start needs it | |
| Cross-region DR (S3 replication, backup replication, KMS replicas, Secrets replicas, Route 53 health checks, pilot-light stacks) | ~+15 | no (`secondaryRegions: []`) | keep empty except production | |
| `haReplica` read replica + DR NAT | ~+40 (see Section 15, +56 with the other DR items) | no | `haReplica: false` | prerequisite of `failover: auto` |
| Aurora Global Database | roughly 2-3x the DB line | n/a (reserved, `dbEngine: aurora-global`) | not built in v1 | |
| API Gateway WebSocket API(s) | no idle fee; messages and connection-minutes only | no | both `features.*` off | gating removes surface area, not an idle bill |
| Lambda, API Gateway HTTP API, SQS, SNS, EventBridge Scheduler, SES, CloudFront | per use, no standing fee (tick schedules ~44k invocations per month stay in the free tiers) | yes | none needed | |
| Route 53 hosted zone | 0.50 per zone | only with a domain | `domain: null` | |
| S3 storage and requests, Object Lock bucket | per GB and request | yes | lifecycle rules (6.3) | |
| ECR image for the reports renderer | <1 | no (`reportsRenderer: off`) | keep off | |
| X-Ray, Performance Insights, VPC flow logs, WAF logs, CloudWatch Synthetics, GuardDuty malware scan | usage based | no | keep off | |
| Neon dev (Free plan) and staging (Launch) | dev 0, staging ~8 | yes | n/a | Free is 100 CU-h and 1 GB per project (V), enough for one developer with ticks disabled |
| Neon standby project in the DR region (`haReplica: true`) | ~+48 (0.25 CU always awake x 0.222 + 20 GB) | no | keep `haReplica: false` | logical replication keeps the standby compute awake (V) |
Sum of the fixed lines in the shipped prod `minimal` profile with both feature flags off: about USD 126 on Neon Scale (previous RDS-based default 93; Section 15); dev about USD 1 and staging about 13 (Neon Launch ~8 + AWS ~5). **These are list-price estimates; Neon wake latency, pooler behaviour and real CU-hours are UNMEASURED until the S4 Neon arm runs.**

### 6.13 Default-off cost switches (checklist; `dq cost idle` verifies it)
The default deployment must keep every item at the value on the right; turning one on needs an owner or a named customer need.
- [ ] `features.collab: off` and `features.push: off` (no WebSocket API, no collab/push/stream Lambda, no ALB, no Fargate)
- [ ] `dbAccess: neon` everywhere (owner decision Nov 20); `rds` and `rds-proxy` only for named customer needs; `neon.plan` `free` (dev), `launch` (staging), `scale` (hosted prod); `neon.maxCu` set
- [ ] `networkMode: none` with Neon (no VPC, no NAT, no IPv4 cost); `vpc-privatelink` only for Enterprise/hardened; `vpc-nat-instance` (never a NAT Gateway) when a VPC is needed
- [ ] `waf: false` outside prod; `kmsMode: aws-managed` outside prod
- [ ] `provisionedConcurrency: 0`
- [ ] `secondaryRegions: []`, `haReplica: false`, `failover: manual`, `dbEngine: neon`
- [ ] `observability.level: minimal`, `xray: false`, no API access logs, no flow logs, explicit log retention
- [ ] `reportsRenderer: off`, `siemSink: false`, `fileScan: none`
- [ ] no VPC interface endpoints, no Secrets Manager secrets (Neon DSNs in SSM), no CloudWatch Synthetics
- [ ] canary `AllAtOnce` outside prod (no extra alias traffic or alarms)
- [ ] `monthlyBudgetUsd` set per stage with the 50/80/100% alarms (6.12 safety net)
`dq cost idle --stage <s>` reads the `config/environments.json` entry of that environment, prints this checklist with the actual values and the 6.12 lines that are on, and exits 1 when a default-off switch is on in `dev` or `staging` without an `allowIdleCost` justification string in the config; the jest test `idle-cost.test.ts` asserts the same on the synthesised templates.


---
## 7. Permissions and visibility

- Application permission atoms: only existing `instance.health.read` (instance scope; allowed to instance super admins; plan: n/a) and, for the Jobs page actions of 4.3, existing `instance.settings.manage`. No new atoms.
- Customers/guests: never see `/v1/instance/health`; `/v1/health*` and `/v1/version` return no tenant data.
- Audit level: none for health reads; `instance_setting.updated` (existing event) is audited when `observability.level` changes.
- AWS IAM permissions: Section 10.2.

---
## 8. Backend design (artifacts, local, CI/CD, other targets)

### 8.1 Entry points and build
`cmd/<name>/main.go` (<= 40 lines each) for `api`, `authorizer`, `worker-events`, `worker-jobs`, `scheduler`, `email-in`, `stream`, `collab`, `migrate`, `pre-traffic-hook`, plus container entry points `cmd/server`, `cmd/worker`, `cmd/collab-server` and the multiplexer `cmd/draqen` (`draqen server|worker|collab|migrate|bootstrap|health|upgrade-check`, ADR-005 `draqen upgrade`). Pseudocode of a Lambda main:
```go
func main() {
    ctx := context.Background()
    cfg := config.MustLoad(os.Getenv)
    shutdown, _ := obs.Init(ctx, obs.FromConfig(cfg, "api"))
    pool := db.MustOpen(ctx, cfg.DB)
    h := obs.Middleware(server.NewRouter(server.Deps{DB: pool, Cfg: cfg, RouteGroup: cfg.RouteGroup}))
    lambda.Start(httpadapter.NewV2(h).ProxyWithContext) // aws-lambda-go-api-proxy
    _ = shutdown
}
```
Build: `CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -tags lambda.norpc -ldflags "-s -w -X internal/version.Version=$V -X internal/version.Commit=$C -X internal/version.BuiltAt=$T" -o dist/lambda/<name>/bootstrap ./cmd/<name>` then zip. Expected zip 15-25 MB (ADR-011). Same module, same code; the router is table-driven from `routes_gen.go`, so new endpoints need no infra change (except new public routes: `dq gen routes` regenerates `public-routes.json`, CI fails if stale).

### 8.2 Docker image (on-prem and containers)
`Dockerfile`:
```dockerfile
# syntax=docker/dockerfile:1.7
ARG GO_VERSION=1.24
FROM --platform=$BUILDPLATFORM golang:${GO_VERSION}-bookworm AS build
ARG TARGETOS TARGETARCH VERSION=dev COMMIT=none
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags "-s -w -X internal/version.Version=$VERSION -X internal/version.Commit=$COMMIT" \
    -o /out/draqen ./cmd/draqen

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/draqen /draqen
COPY certs/ /etc/ssl/draqen-certs/
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/draqen"]
CMD ["server"]
```
Migrations are embedded in the binary. Multi-arch (`linux/amd64,linux/arm64`) via `docker buildx`. Healthcheck is defined in compose/Helm (distroless has no shell): `/draqen health` subcommand does an HTTP GET to `localhost:8080/v1/health/ready`. UI image `draqen-ui` is `caddy:2-alpine` + built bundle at `/srv/ui` (or a plain tar for CDN use).

### 8.3 Compose files (`deploy/compose/`)
**`docker-compose.yml`** (on-prem / self-host; `.env.example` lists all variables):
```yaml
name: draqen
x-app: &app
  image: ${DRAQEN_IMAGE:-ghcr.io/anchor/draqen:latest}
  env_file: .env
  restart: unless-stopped
  depends_on:
    postgres: { condition: service_healthy }
    migrate: { condition: service_completed_successfully }
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment: { POSTGRES_DB: draqen, POSTGRES_USER: draqen_owner, POSTGRES_PASSWORD: "${PG_OWNER_PASSWORD}" }
    volumes: [ "pgdata:/var/lib/postgresql/data" ]
    healthcheck: { test: ["CMD-SHELL","pg_isready -U draqen_owner -d draqen"], interval: 5s, retries: 20 }
  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment: { MINIO_ROOT_USER: "${S3_ACCESS_KEY}", MINIO_ROOT_PASSWORD: "${S3_SECRET_KEY}" }
    volumes: [ "miniodata:/data" ]
    healthcheck: { test: ["CMD","mc","ready","local"], interval: 5s, retries: 20 }
  minio-init:
    image: minio/mc:latest
    depends_on: { minio: { condition: service_healthy } }
    entrypoint: >
      /bin/sh -c "mc alias set l http://minio:9000 $$S3_ACCESS_KEY $$S3_SECRET_KEY &&
      mc mb -p l/files l/exports l/mail && mc mb -p --with-lock l/audit && mc version enable l/files"
    env_file: .env
    restart: "no"
  migrate:
    image: ${DRAQEN_IMAGE:-ghcr.io/anchor/draqen:latest}
    command: ["migrate","up"]
    env_file: .env
    depends_on: { postgres: { condition: service_healthy } }
    restart: "no"
  server:
    <<: *app
    command: ["server"]
    healthcheck: { test: ["CMD","/draqen","health"], interval: 10s, retries: 5 }
  worker:                       # events + jobs + in-process ticker with advisory-lock leader election (events.md section 6)
    <<: *app
    command: ["worker","--role=events,jobs"]
    deploy: { replicas: 1 }
  collab:                       # optional: compose profile `collab` (off by default, Section 6.11); enable with `docker compose --profile collab up`
    <<: *app
    profiles: ["collab"]
    command: ["collab"]
  ui-proxy:
    image: ${DRAQEN_UI_IMAGE:-ghcr.io/anchor/draqen-ui:latest}   # Caddy + static bundle
    ports: [ "443:443", "80:80" ]
    volumes: [ "./Caddyfile:/etc/caddy/Caddyfile:ro", "caddydata:/data" ]
    depends_on: [ server ]
  pg-backup:
    image: prodrigestivill/postgres-backup-local:16
    environment: { POSTGRES_HOST: postgres, POSTGRES_DB: draqen, POSTGRES_USER: draqen_owner, POSTGRES_PASSWORD: "${PG_OWNER_PASSWORD}", SCHEDULE: "@daily", BACKUP_KEEP_DAYS: 7, BACKUP_KEEP_WEEKS: 4 }
    volumes: [ "./backups:/backups" ]
volumes: { pgdata: {}, miniodata: {}, caddydata: {} }
```
`Caddyfile`: `{$PUBLIC_HOST} { handle /v1/* { reverse_proxy server:8080 } handle /collab/* { reverse_proxy collab:8081 }  # the `/collab/*` handler is only rendered when the `collab` profile is on handle { root * /srv/ui; try_files {path} /index.html; file_server } }`. SSE needs `flush_interval -1` on `/v1/events`.

**`docker-compose.dev.yml`** (used by `dq dev`; only dependencies, the Go server runs on the host with `air`): `postgres` (pgvector pg16, port 5432, tmpfs optional), `minio` (9000/9001) + init, `mailpit` (SMTP 1025, UI 8025). **`docker-compose.floci.yml`** (used by `dq up`): service `floci` (`floci/floci@sha256:a0fbf944d7f338cc0856f1ef83831ea749ff2be71956eb7a7fce08fc21458e19`, release 2.5.0, pinned by digest after S1; env and gaps in Section 8.3a), port 4566 (instructed spike runs used 45661; set `FLOCI_BASE_URL` to the mapped port), persistence volume optional, `cdk-deployer` one-shot container (node + cdk + dq) running `cdklocal`-style deploy with `AWS_ENDPOINT_URL=http://floci:4566`, `AWS_ACCESS_KEY_ID=test`, `AWS_SECRET_ACCESS_KEY=test`, `AWS_REGION=us-east-1`, and `mailpit`. The stack deploys with `features.collab=off` and `features.push=off` by default; the WebSocket tests run in a dedicated job with `-c features.collab=apigw -c features.push=ws`. The database is **not** Floci RDS: tests use a plain `pgvector/pgvector:pg16` container (testcontainers), because Floci RDS has no pgvector and RDS Proxy has no data plane. Phase 0 spike S1 verdict: GO-WITH-FALLBACK (Section 8.3a).

### 8.3a Local AWS emulation with Floci (S1 findings, Nov 18; pinned image `sha256:a0fbf944...e19`)
Spike S1 (`spikes/reports/S1-report.md`, local only, fake credentials `test`/`test`, `AWS_PROFILE` unset, `AWS_CONFIG_FILE=/dev/null`, account `000000000000` verified before every deploy) verified Floci 2.5.0 (MIT, arm64 native, pull 74.8 MB, 391 MB unpacked, idle about 25 MiB, start median 0.9 s). Verdict **GO-WITH-FALLBACK**: the strict adoption rule is not met (authorizer cache) but every failure is a setting or a gap with a fallback; CI stage 7 uses Floci with the settings below.
| Setting or helper | Value | Why (measured) |
|---|---|---|
| `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS` | **5** | default polling gives about 10 msg/s through an SQS event source mapping; with 5 ms 993 msg/s, zero loss |
| `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS` | **1** | default 10 s tick: lag up to 12.6 s and 200 s drift over 38 fires; with 1 s the maximum lag is 3.2 s |
| `FLOCI_DOCKER_RESOURCE_NAMESPACE` | `dqci` (CI), `dq` (local) | teardown removes containers with this label because `POST /_floci/state/reset` leaves Lambda containers running |
| `FLOCI_BASE_URL` | the mapped host port | presigned and queue URLs embed it |
| Image | pinned by digest (above); never `latest` | about two releases per month |
| Scheduler assertions | only accuracy of about +-5 s with the 1 s tick; no exact-next-fire, DST or flexible-window assertions | first `rate()` fire happens at creation, flexible window ignored, cron DST untestable (nightly AWS covers it) |
Gaps and what covers them
- **Authorizer result cache is ignored locally** (`authorizerResultTtlInSeconds` honoured for REST APIs only): no test may rely on "the second call does not invoke the authorizer"; the cache is verified in the nightly real-AWS smoke; the authorizer is unit-tested in process. 6 MB payload and body limits are not enforced either (httptest unit test plus nightly AWS).
- **Go streaming:** the official `aws-lambda-go/lambdaurl` streaming helper returns an empty 200 body under Floci (trailers); write and use our own streaming handler (about 40 lines, `deploy/floci/streamhelper/`) in `dev-local`, keep the official helper in AWS builds; client abort is not propagated locally (tested nightly on AWS).
- **SES:** outbound is captured at `GET /_aws/ses`; **inbound is unsupported** (receipt rules are stored inertly): tests POST raw MIME to `email-in`; `AWS::SES::ReceiptRuleSet` is not implemented by CloudFormation locally, so `dq up` creates the rule set with `aws ses create-receipt-rule-set` outside CDK.
- **Database:** pgvector is absent in Floci RDS (plain `pgvector/pgvector:pg16` container through testcontainers instead, Lambda reaches it via `host.docker.internal`); **RDS Proxy is control-plane only** (pinning and pooling are verified on real AWS, spike S4); Lambda in a VPC is accepted without network isolation.
- **WebSocket API:** supported including `postToConnection`, `GetConnection`, `DeleteConnection` and 410 for a deleted id; connect with the **execute-api host form** `ws://{apiId}.execute-api.localhost.floci.io:{port}/{stage}` (resolves to 127.0.0.1); the documented path form `ws://localhost:4566/ws/{apiId}/{stage}` answers 403. Every rejected `$connect` is a 403 (401/429 mapping is checked on real AWS).
- **Other:** SQS `MaximumConcurrency` stored but not enforced; CodeDeploy canary stepping, hooks and alarm rollback not emulated (staging AWS); the Go testcontainers module is "in progress", so use a generic container waiting for HTTP 200 on `/_floci/health`; `dq up` measured 51 s (Floci 1 s + CDK bootstrap 38 s + deploy 12 s), the bootstrap is cached in a persistent volume to save 38 s.
- **Upstream issues to file** (floci-io/floci): `lambdaurl` trailers, HTTP API authorizer TTL, SQS default poll, Scheduler drift and first fire, docs path form 403, `AWS::SES::ReceiptRuleSet` phantom success, streaming abort, state-reset container leak, 6 MB limit, x86_64 functions running the arm64 base image.

### 8.4 CI/CD pipeline (`ci-cd.md` is binding and wins; this section only maps it to `dq` commands)
Integration pass: this section was rewritten to follow `ci-cd.md` (sections 2-4, 7-10). Nothing here may contradict it; on doubt read `ci-cd.md`.

Pipeline is expressed as `dq ci <stage>` commands so GitLab (`.gitlab-ci.yml`) and GitHub (`.github/workflows/ci.yml`) files are thin wrappers (D-F27-7). Flow is trunk-based (`ci-cd.md` section 2): PR -> merge queue/train -> `main` -> auto deploy to **dev** -> nightly suites -> RC tag `vX.Y.Z-rc.N` -> auto deploy to **staging** -> verification checklist -> **manual approval gate (2 approvers from `release-managers`)** -> tag `vX.Y.Z` -> **prod** with the same artifact (no rebuilds, promoted by sha).

| `ci-cd.md` stage | `dq` command(s) | Trigger |
|---|---|---|
| 0 Setup, 1 Lint, 2 Unit, 3 Contract | `dq ci verify` (lint set incl. small-file rule, `visibilitylint`, `spectral`, `oasdiff breaking`, migration lint, commitlint, i18n lint; unit with `-race -shuffle=on`; codegen drift diffs) | every push/PR (blocking) |
| 4 Integration (Postgres) | `dq ci integration-pg` (testcontainers Postgres 16: RLS, migrations up/down, N-1 compat) | every push/PR |
| 5 Build arm64 Go, 6 UI build | `dq ci build` (zips + budget table, reproducible-build check, `size-limit`) | PR and `main` |
| 7 Integration (Floci), 8 E2E | `dq ci floci`, `dq ci e2e` (PR: smoke 5 journeys; merge queue: full) | merge queue + nightly |
| 9 Security scans, 10 SBOM, 11 License check | `dq ci security`, `dq ci sbom`, `dq ci licenses` | PR / queue / release |
| 12 Perf smoke, 13 Package | `dq ci perf-smoke` (advisory on PR, blocking in queue), `dq ci package` (image, compose, Helm, SDK dry-run) | PR / queue |
| Deploy dev | `dq ci deploy dev --sha` (CodeDeploy `AllAtOnce`) | auto on merge to `main` |
| Deploy staging | `dq ci deploy staging --sha` (CodeDeploy `Canary10Percent5Minutes`; then `dq smoke staging`, e2e, k6 smoke) | auto on RC tag |
| Promote | GitHub Environment `production` / GitLab protected environment, 2 approvers, checklist rendered into the request: staging >= 24 h, nightly green, N-1 and migration rehearsal report, SBOM/licence/vuln, restore drill <= 30 days, no freeze (this row is the list; `ci-cd.md` section 7 holds only the migration items), plus the contract-file line of `ci-cd.md` section 7 "Release-cut checklist line (contract files)" (raise `min_compatible_release`, Section 9.3; referenced, not copied) | manual |
| Deploy prod | `dq cdk-guard prod`; `dq db snapshot prod --label pre-<sha>` when migrations pending; `dq deploy prod infra`; `dq migrate run prod`; `dq deploy prod compute` (CodeDeploy `Canary10Percent10Minutes` on `api`, alarms `api-5xx-rate`, `api-latency-p95`, `authorizer-errors`, `outbox-lag`, `sqs-dlq-depth`, pre-traffic hook; auto-rollback; 15 min bake, 30 min before "stable"); `dq ui publish prod` | after approval |
| Scheduled | nightly `cdk diff` drift (read-only role), `large` perf, ZAP, WebKit/Firefox, migration rehearsal; weekly dependency/image scan; quarterly restore drill; monthly `dq cost report` | cron |

Environments (`ci-cd.md` section 4): `local`, `dev` (account `draqen-dev`, optional PR preview stacks `dev-pr-<n>`, TTL 3 days), `staging` (`draqen-staging`), `prod` (`draqen-prod`), separate accounts. Hotfix: branch from the release tag, same pipeline with the reduced checklist and one approver plus incident link. Freeze windows from `freeze.yaml`.

CI credentials: OIDC federation only, no long-lived keys. Role `draqen-ci-deploy-<stack>` (permissions boundary; the prod role is assumable only from the approved `release` environment job) trusts the CI provider's OIDC issuer with conditions on `sub` (repo + `main` or protected environment) and `aud`; it can only assume the CDK bootstrap roles `cdk-dq-*-<account>-<region>`, invoke the `migrate` Lambda and call `lambda:UpdateAlias` (rollback). Migrations: `goose` (D-ci-8), direct DSN as `draqen_migrator`, advisory lock `pg_advisory_lock(727274)`, expand before code, contract in a later release after a full-release soak (`ci-cd.md` section 7).

GitHub flavour of the staging deploy job (illustrative; GitLab uses `id_tokens`):
```yaml
jobs:
  deploy-staging:
    if: startsWith(github.ref, 'refs/tags/v') && contains(github.ref, '-rc.')
    runs-on: ubuntu-24.04-arm
    environment: staging
    permissions: { id-token: write, contents: read }
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with: { role-to-assume: "${{ vars.STAGING_DEPLOY_ROLE_ARN }}", aws-region: us-west-2 }
      - run: dq ci deploy staging --sha ${{ github.sha }}
```

### 8.5 `dq` tooling (`tools/dq/`, Go, one command per file)
| Command | What |
|---|---|
| `dq doctor` | checks docker, go, node, aws cli, tool versions |
| `dq dev` | compose dev deps + `air` for `cmd/server` + optional `vite` for `../draqen-ui`; seeds via `dq seed` |
| `dq up` / `dq down [-v]` | Floci compose (8.3), deploys CDK `stage=local`, prints endpoints; `dq up --keep` persists |
| `dq seed [--blueprint]` | fixtures from `testdata/` (users, workspace, issues) via the bulk path |
| `dq migrate new <module> <name>` / `up` / `status` / `run <stage>` / `check-contract <stage>` / `rehearse` | file scaffolding with timestamp; `run` invokes the `migrate` Lambda; `rehearse` restores a snapshot (or Neon branch) and runs pending migrations |
| `dq build lambda|image|ui` | Section 8.1 / 8.2 |
| `dq gen routes|queues|ticks` | routes JSON from OpenAPI; `queues.ts` and `ticks.ts` consistency check against `catalogs/events.md` (parses tables; CI fails on drift) |
| `dq deploy <stage> [infra|compute|<stack>...]` / `diff` / `synth` | wraps `cdk` with context from the `config/environments.json` entry |
| `dq cdk-guard <stage>` | parses `cdk diff --json`; fails on replacement/removal of stateful resources |
| `dq rollback <stage> [--to <version>]` | Section 9.5 |
| `dq maintenance on|off <stage>` | API stage throttle 0 / restore |
| `dq db branch create|delete|list` (Neon), `dq db snapshot|restore-test|psql|cutover` | Section 8.6 and 11 |
| `dq logs <fn> [--since 15m] [--request-id X]` | CloudWatch Logs Insights wrapper |
| `dq tune api` | Lambda power tuning run |
| `dq rotate origin-verify|neon` | Section 10.5 |
| `dq cost estimate [--users 200]` / `report` | prints the Section 15 table with live parameters; `report` reads Cost Explorer |
| `dq cost idle [--stage <s>]` | prints the 6.13 checklist with actual values and the 6.12 standing-cost lines that are on; exit 1 when a default-off switch is on in dev or staging without `allowIdleCost` |
| `dq smoke <stage>` | readiness, version, create/read round trip using a test API key |

### 8.6 Neon (default database): projects, branches, provisioning and the migration runner
- **Projects and branches (V: Neon docs Nov 20 2026).** One Neon **project** per deployment (hosted prod: one pooled project on Scale, region = Lambda region) and one per silo company (ADR-013). Root branch `main` = production data. dev and staging are separate projects (Free and Launch) or child branches of a staging project: child branches are copy-on-write, start at 0 storage, cost at most the logical data size (V), 10 branches included on Launch and 25 on Scale, extra 1.50 per branch-month; per-session/PR branches `s-<session>` created by `dq db branch create <name> --from staging` (seconds), TTL 3 days via the branch-expiration API, nightly sweep deletes expired branches unless tagged `keep`. PITR (instant restore) works only from root branches. `dq doctor --neon` checks plan, branch count, history window, spending notification and consumption limit.
- **DSNs.** Pooled (`-pooler` host, transaction mode) for `draqen_app`, `draqen_system`, `draqen_reporting`; direct host for `draqen_owner` (migrations, `dq db dump`). All in SSM SecureString under `/draqen/<stage>/db/`, read once per cold start (parallel `GetParameters`). Region and endpoint come from the project; the pooled host is the direct host with `-pooler` added to the endpoint id (V).
- **Provisioning (`dq neon bootstrap <stage>`, idempotent; also the code path used by the company-provisioning job for silo companies, F25 / `multi-company-deployment.md`):** (1) with `NEON_API_KEY` create project `{name: dq-<stage>[-<company>], region_id, pg_version 16 or 17, branch.role_name: draqen_owner, branch.database_name: draqen}`; (2) set `history_retention_seconds`, autoscaling limits `neon.minCu/maxCu`, `suspend_timeout_seconds`, consumption limit; (3) connect on the direct host as `draqen_owner` and run `roles` (SQL `CREATE ROLE ... NOBYPASSRLS`, passwords generated in the process and written straight to SSM, never printed); (4) `CREATE EXTENSION` for pgvector, pg_trgm, pgcrypto, citext, btree_gin, btree_gist, unaccent, uuid-ossp (V: all listed); (5) write the DSN parameters; (6) run migrations. The API key is read from SSM/CI secret store into the process environment only; `dq` never accepts it as a flag (RULE-17).
- **Free-plan limits** (V: 100 projects, 100 CU-h and 1 GB per project, 10 branches, 6 h history) are enough for dev with scheduler ticks disabled; staging uses Launch because a realistic seed exceeds 1 GB. Scale to zero adds a wake of a few hundred ms (V) after 5 idle minutes; accepted in dev and staging.
- Prod migration rehearsal (Neon): create a child branch of `main` (copy-on-write, seconds, no restore wait), run pending migrations and integrity checks, delete the branch (`dq migrate rehearse prod`); automatic in stage 6 only for migrations tagged `-- +dq heavy`. For `rds` prod: restore the latest automated backup to a temporary instance as before.
- **Runner** (`migrate` Lambda, `cmd/migrate/main.go`): input `{"action":"up|status|check-contract|bootstrap|roles","target":0,"allow_contract":false}`. Always connects **directly** (never proxy/pooler; ADR-011) as `draqen_owner` (Neon: password DSN from SSM; RDS: IAM auth, master secret for `roles`). Takes the runner's advisory lock `pg_try_advisory_lock(hashtext('draqen-migrate'))` (the key of `internal/platform/migrate/lock.go`; the earlier `727274` is superseded, owner to confirm) with 60 s wait so two deploys cannot interleave; each migration in its own transaction unless the file has `-- +goose NO TRANSACTION` (index `CONCURRENTLY`); statement timeout 10 min; returns JSON `Result`. `bootstrap` (idempotent): ensure instance settings (`kms.default_kek_id`, `audit.anchor`, `observability.level`), create first workspace from `bootstrapBlueprint` and grant `bootstrapAdminEmail` in `instance_admins` if no workspace exists; no-op otherwise. Execution order is Section 9.1.

### 8.7 Helm and GCP notes
**Helm chart outline** (`deploy/helm/draqen/`): `Chart.yaml` (appVersion = image tag), `values.yaml`, `values.schema.json`, templates `deployment-server.yaml`, `deployment-worker.yaml` (leader-elected ticker via advisory lock, so `replicas > 1` is safe), `deployment-collab.yaml`, `job-migrate.yaml` (Helm `pre-install,pre-upgrade` hook, `backoffLimit: 0`, `activeDeadlineSeconds: 900`), `service-*.yaml`, `ingress.yaml` (className, TLS, `nginx.ingress.kubernetes.io/proxy-buffering: "off"` for SSE), `hpa-server.yaml`, `pdb.yaml`, `configmap.yaml` (non-secret env), `externalsecret.yaml` (optional External Secrets Operator), `networkpolicy.yaml`, `serviceaccount.yaml`, `servicemonitor.yaml` (optional `/metrics` if `OBS_LEVEL=full`).
```yaml
image: { repository: ghcr.io/anchor/draqen, tag: "" , pullPolicy: IfNotPresent }
config: { stage: prod, publicBaseUrl: "", obsLevel: minimal, dbMode: pg }
database: { external: true, existingSecret: draqen-db }       # postgres is NOT bundled; document CloudNativePG as the recommended operator
objectStorage: { endpoint: "", region: "", buckets: { files: files, exports: exports, mail: mail, audit: audit }, existingSecret: draqen-s3 }
server:  { replicas: 2, resources: { requests: { cpu: 100m, memory: 128Mi }, limits: { memory: 512Mi } }, poolMax: 4 }
worker:  { replicas: 1, roles: "events,jobs" }
collab:  { enabled: true, replicas: 1 }
ingress: { enabled: true, className: nginx, host: "", tls: { secretName: "" } }
```
**GCP (OpenTofu) notes** (`deploy/gcp/`, post-launch): modules `cloud-run` (services `server`, `worker`, `collab`; `min_instances: 1` for worker because the in-process ticker is replaced by Cloud Scheduler, so worker can scale to 0 and be invoked by Cloud Tasks/HTTP), `cloudsql-or-neon`, `gcs` (audit bucket with locked retention policy = Object Lock equivalent), `tasks` (Cloud Tasks queues named as events.md `dq-<stage>-<queue>`), `scheduler` (Cloud Scheduler jobs per Section 6.4 schedule, HTTP targets `POST /internal/tick` with OIDC token; route exists only in container mode), `secrets` (Secret Manager), `kms`, `cdn` (HTTPS LB + backend bucket for UI), `armor` (rate limit policy). Email on GCP: no SES; use SMTP/SendGrid out and IMAP poll or provider inbound webhook (`POST /v1/email/inbound`). Realtime SSE works natively on Cloud Run (request timeout up to 60 min **(unverified)**).

---
## 9. Deployment, migrations, canary and rollback

### 9.1 Order of operations (prod)
1. `infra` stacks: `security, network, data, storage, messaging, migrate, mail, edge` (additive resources only; stateful replacement blocked by guard).
2. `dq migrate run`: invoke `migrate` (new zip) -> `up` (expand-only unless `-c allowContract=true` was approved).
3. `compute` stack: publishes new Lambda versions; CodeDeploy shifts alias `live`. `api` pre-traffic hook invokes `GET /v1/health/ready` and `GET /v1/version` against the **new version** via direct invoke, verifying `schema_version >= expected`.
4. UI: upload `ui/<sha>/`, then copy the entry file to `ui/current/draqen-ui.js`, invalidate `/ui/current/*` and `/version.json`.
5. `bootstrap` (no-op after first run), smoke, tag.
Because every migration is expand/contract (00-conventions, ADR-005), the **previous** release runs correctly on the **new** schema, so step 3 can roll back without touching the database.

### 9.2 Zero-downtime rules
Add columns nullable or with defaults, backfill in `jobs-bulk`, make constraints `NOT VALID` then `VALIDATE`, create indexes `CONCURRENTLY`, never rename/drop in the same release as the code stops using them.

### 9.3 Contract phase guard
Contract files (suffix `.contract.sql`, declared `-- +depends: <module>@<version>` on the expand files they finish; F00 RULE-21) run only with `up` and `allow_contract`, and only when `platform.app_releases.min_compatible_release` of the target release is strictly greater than the release that introduced every expand file they depend on. `check-contract` reports, per pending contract file, whether that gate holds (`contract_blocked` with a fixed reason code otherwise) without taking the lock or applying anything.

**Built (F27-I19 is partial: ledger and `min_compatible_release` guard merged, live probes open; `draqen-api` #205, owner answer Option A of Dec 14 2026):** `check-contract` reads the migration ledger, the migration files and the `min_compatible_release` row of `platform.app_releases` only. It does **not** list the Lambda alias `live` versions and does **not** query the container fleet's `/v1/version`.

**Open (uncounted unit F27:I19-probes, claim `docs/build/claims/F27-I19-probes.md`, blocked on the AWS spike A1/B58-SPIKES):** when F27:I19-probes is implemented, `check-contract` will additionally list every Lambda alias `live` version and the container fleet's `/v1/version` and require that all run a release at least the one that stopped using the dropped object. Today `check-contract` evaluates only the ledger, the files and `platform.app_releases.min_compatible_release`. Until then the operator guarantees, by raising `min_compatible_release` only once no running release needs the old schema, what the live probes will later verify. The earlier header `-- +dq contract` / `-- +dq min_release 1.5.0` form is not what the runner reads.

**Release cut:** raising `min_compatible_release` is a promote-step checklist item, kept in `ci-cd.md` section 7 "Release-cut checklist line (contract files)" (see the Promote row of Section 8.4); it applies to every merged contract file, for example api #206 `kb/20261213120000_snapshot_fk_dup_drop.contract.sql` (B73-MINREL1).

### 9.4 Canary (ADR-011 section 7)
`canary-deploy.ts`: per function with alias `live`, `LambdaDeploymentGroup` with config from context `canary`: prod `api` and `authorizer` -> `CANARY_10PERCENT_5MINUTES`; `worker-events`, `worker-jobs`, `scheduler`, `collab` -> `LINEAR_10PERCENT_EVERY_1MINUTE` (weighted alias routing applies to SQS ESM/Scheduler invocations that target the alias **(unverified: confirm in Phase 0 spike)**; if not, workers use `ALL_AT_ONCE` with the alarms below as post-checks); `email-in` -> all at once (SES Lambda action does not target aliases reliably **(unverified)**; points to the function ARN, uses `$LATEST`-published version via `currentVersion` update). Auto-rollback alarms attached to each group: `api`: `Api5xxRate`, `ApiLambdaErrors`, `ApiLatencyP95High`; workers: `WorkerErrors`, `AnyDlqNonEmpty`, `OutboxLagHigh`. Stage staging uses `ALL_AT_ONCE` plus the same alarms. dev has no deployment group (direct update).

### 9.5 Rollback
| Case | Action |
|---|---|
| Canary alarm trips | CodeDeploy stops and reverts alias automatically (no human) |
| Bad release found after full shift | `dq rollback prod` reads `/draqen/prod/release/previous` (written by pipeline: map function -> version), calls `lambda:UpdateAlias` for all functions in dependency order (api last), then sets `ui/current` to the previous release entry file. Pipeline pins the schema: no down-migrations exist; because of expand/contract the old code works |
| Bad migration | migration failed: transaction rolled back, release stops (step 2 before 3). Migration succeeded but harmful: forward-fix migration (`dq migrate new`); data repair from PITR (Section 11.4) |
| Infra change broke something | revert commit, redeploy (CloudFormation rollback on failure is enabled; stateful resources `RETAIN` and `UpdateReplacePolicy: Retain`) |
| Emergency stop | `dq maintenance on prod` sets API stage throttle to 0 (503), UI shows banner from `site` `maintenance.json` if present |

### 9.6 Per-environment summary
| | local | dev | staging | prod |
|---|---|---|---|---|
| DB | compose PG / Floci RDS | Neon free | Neon free (or small RDS, D-F27) | RDS `t4g.small` (ADR-001 addendum: "decide later"; this doc decides RDS) |
| Network | none | none (`neon`) | none | VPC + NAT instance |
| WAF | no | no | no | yes |
| KMS | local | aws-managed | aws-managed | CMK x3 |
| Canary | n/a | none | all-at-once | canary 10%/5 min |
| Observability | logs | minimal | standard | minimal -> standard (admin switch) |
| Backup | none | Neon PITR (plan limited) | Neon | `standard` (7 d PITR) or `ha` |

---
## 10. Security baseline

### 10.1 VPC decisions, NAT cost avoidance and the Neon network stance
**Default stack (Neon): no VPC.** Lambdas run outside a VPC and reach the Neon **pooled public endpoint** over TLS. Trade-offs, stated plainly: (+) no NAT, no IPv4 charge, no ENI cold-start penalty, fewer moving parts, Lambda reaches SES/SQS/S3/KMS/SSM and webhook targets directly; (-) the database is reachable from the internet, protected only by TLS, 32+ character generated role passwords, per-role least privilege, `FORCE` RLS and the Neon proxy; **IP Allow (Scale) cannot be used** because Lambda egress addresses are not fixed (V: it restricts by IP; Neon NAT/allow lists are for inbound-to-Neon replication only), unless a NAT instance gives one fixed egress IP (`networkMode: vpc-nat-instance`, `forceVpc: true`, about +8); (-) outbound SSRF protection is application-side only (06 `webhooks.allow_private_targets=false`) because there is no private-egress SG/NACL (10.4). **Security stance:** default acceptable for the shared hosted product with DB credentials in SSM, rotation (10.5), Neon SOC 2/ISO audited (V, Scale), alarms on auth failures, and no tenant data trust in the network layer (RLS). **Hardened profile `networkMode: vpc-privatelink` (Scale only):** Lambda in a VPC, one interface VPC endpoint per Neon endpoint-service name of the region (V: several per region, re-check after expansions), private DNS enabled after adding the endpoint id to the Neon organization (V), traffic stays on AWS private network, Neon bills 0.01 per GB both ways (V); the VPC then also needs NAT instance or endpoints for other AWS services and webhooks (about +23 per deployment, U). Choose it for Enterprise, regulated and silo-by-contract deployments (D-F27-NEON-1). Owners of customers with a rule against any public database path use `dbAccess: rds` in their VPC.

Why a VPC for RDS: RDS (and RDS Proxy) are VPC-bound and a publicly accessible RDS would rely only on password/TLS and a wide security group (Lambda egress IPs are not fixed). With `dbAccess: neon` there is no VPC at all (no NAT, no ENI cold-start cost).

| Option | Cost | Verdict |
|---|---|---|
| NAT Gateway per AZ | ~$33 + $0.045/GB each **(unverified)** | HA profile only if `networkMode: vpc-nat-gateway` |
| **NAT instance (fck-nat style) on `t4g.nano` in an ASG (min=max=1, auto-recovers)** | ~$4/mo + EIP $3.65 **(unverified)** | **Default** for prod: handles webhooks, Firebase/JWKS fetch, Slack/Teams/Git calls, SES API, SMTP, IMAP |
| Interface VPC endpoints (SQS, KMS, SSM, SES, SNS, logs...) | ~$7.3 per endpoint per AZ **(unverified)** | rejected as default (5 endpoints > NAT instance cost, and internet egress is needed anyway) |
| IPv6 egress-only gateway | free | rejected: GitHub and several APIs lack IPv6 **(unverified)** |
| Public RDS, Lambda outside VPC | $0 | rejected for prod: weakest posture; kept only as Neon-style dev |
`vpc-endpoints.ts`: S3 **gateway** endpoint always (free), so file traffic never uses the NAT. NAT-instance AMI by lookup (fck-nat arm64 AL2023 image; owner id verified at implementation) **(unverified)**; user data enables IP forwarding + masquerade; SG allows only the private subnet CIDRs; ASG health check EC2; alarm `NatStatusCheckFailed`. HA profile: one NAT instance per AZ (+$8). Subnets: `public` (NAT only), `private-egress` (Lambda, route to NAT), `isolated` (RDS, no route out).

### 10.2 Least-privilege IAM per function (`function-policies.ts`)
All roles get the permission boundary `dq-<stage>-lambda-boundary` (denies `iam:*`, `organizations:*`, `kms:ScheduleKeyDeletion`, `kms:DisableKey`, `s3:DeleteBucket*`, `s3:PutBucketPolicy`, `s3:PutBucketObjectLockConfiguration`, `s3:BypassGovernanceRetention`, all `ec2:*` except ENI management done by the VPC access managed policy, `rds:Delete*|Modify*|Stop*`), the AWS managed policy `AWSLambdaVPCAccessExecutionRole` only when in a VPC, and log group write on its own group.

| Function | Allowed (resources are always specific ARNs or the `dq-<stage>-` prefix) |
|---|---|
| `api` | `rds-db:connect` as `draqen_app`; `sqs:SendMessage` on `dq-<stage>-*` queues (not DLQs); `s3:GetObject|PutObject` `files/*`, `s3:GetObject` `exports/*`, `s3:GetObject` `mail/raw/*`; `kms:Decrypt|GenerateDataKey|Encrypt` on `data` and `app` keys with `kms:ViaService` (s3, rds) or `app` direct; `ssm:GetParameter` on `/draqen/<stage>/*`; `cloudwatch:PutMetricData` with `cloudwatch:namespace = Draqen/<stage>`; `scheduler:*` none |
| `authorizer` | `rds-db:connect` as `draqen_app`; `ssm:GetParameter` on `/draqen/<stage>/edge/*`; kms Decrypt `app` |
| `worker-events` | `rds-db:connect` as `draqen_system` and `draqen_rollup`; `sqs:ReceiveMessage|DeleteMessage|GetQueueAttributes|ChangeMessageVisibility` on its 15 queues + DLQs, `SendMessage` on `dq-<stage>-*`; `ses:SendEmail|SendRawEmail` on identities and the config set; SES identity admin actions (6.8); `s3` files/mail Get, exports Put; kms `app` and `data`; `execute-api:ManageConnections` none; `translate:TranslateText` only if `TRANSLATE_PROVIDER=aws`; `bedrock:InvokeModel` only on listed model ARNs if `AI_PROVIDER=bedrock` |
| `worker-jobs` | `rds-db:connect` as `draqen_system`, `draqen_rollup`; its 7 queues; files RW, exports Put/Get, mail Get; **`s3:PutObject` on `audit/anchors/*`** (only this role); kms `data`, `audit` (`GenerateDataKey`, `Encrypt` only), `app`; `ses:SendEmail` for scheduled reports |
| `scheduler` | `rds-db:connect` as `draqen_system`; `sqs:SendMessage` on `jobs-*` and `events-*`; `cloudwatch:PutMetricData` (heartbeat/synthetic); `sqs:GetQueueAttributes` on all queues and `cloudwatch:GetMetricData` (queue age metrics); `lambda:InvokeFunction` none |
| `email-in` | `rds-db:connect` as `draqen_app`; `s3:GetObject` `mail/raw/*`; kms Decrypt `data`; `sqs:SendMessage` event queues; own DLQ send |
| `stream` | `rds-db:connect` as `draqen_app` |
| `collab` | only with `features.collab=apigw`: `rds-db:connect` as `draqen_app`; `execute-api:ManageConnections` on the collab API only |
| `push` | only with `features.push=ws`: `rds-db:connect` as `draqen_app`; `execute-api:ManageConnections` on the push API only (never the collab API) |
| `migrate` | `rds-db:connect` as `draqen_owner`; `secretsmanager:GetSecretValue` on the RDS master secret and proxy-role secrets (only for actions `roles`, `bootstrap`); kms Decrypt `app`, `ssm:PutParameter` on `/draqen/<stage>/release/*` |
| `pre-traffic-hook` | `lambda:InvokeFunction` on the new `api` version ARN; `codedeploy:PutLifecycleEventHookExecutionStatus` |
| CI role | assume CDK bootstrap roles; `lambda:InvokeFunction` on `migrate`; `lambda:UpdateAlias`; `ssm:GetParameter|PutParameter` `/draqen/<stage>/release/*`; `rds:CreateDBSnapshot|RestoreDBInstanceToPointInTime|DeleteDBInstance` limited to `dq-<stage>-restoretest-*` and snapshots with tag `dq-purpose`; no data-plane access |

No policy statement uses `Resource: "*"` except `cloudwatch:PutMetricData` (constrained by condition) and `xray:Put*` (when enabled). A jest test walks the synthesized template and fails on any other `*` resource.

### 10.3a DB connection budget with Neon (default)
Neon pooler: 10,000 client connections per compute, `default_pool_size` = 90 % of `max_connections` per role and database, `query_wait_timeout` 120 s (V). Client connections: `api` 40 x 2 = 80, `worker-events` 42 x 2 = 84, `worker-jobs` 5 x 2 = 10, authorizer 10, email-in 5, scheduler 3 x 2 = 6, migrate 1 (direct): **about 200 client connections, 2 percent of the ceiling**. Server connections are held only during a transaction; with 0.25 CU (112 `max_connections`, 105 usable) the binding limit is concurrent *transactions per role*, so `api` reserved concurrency 40 is kept, `worker-events` maximum concurrency 10 per queue, and the alarm `DbPoolWait` (client waiting in the pooler, Neon monitoring or our `db_acquire_ms` p99 > 200 ms) pages before saturation. Autoscaling raises `max_connections` with CU (U for the autoscaling case). `synth` check: `sum(concurrency x PoolMax) < 10,000` and `0.9 x max_connections(min CU)` > per-role steady use (U, S4).

### 10.3 DB connection budget (RDS modes only; t4g.small, `max_connections` ~225 default formula **(unverified; read `SHOW max_connections` and set in `pg-params.ts`)**)
| Function | Max instances | Pool max | Connections |
|---|---|---|---|
| api | 40 | 2 | 80 |
| worker-events | 42 | 1 | 42 |
| worker-jobs | 5 | 2 | 10 |
| stream (only `features.push=sse`) | 20 | 1 | 20 |
| collab (only `features.collab=apigw`) | 10 | 1 | 10 |
| push (only `features.push=ws`; `stream` and `push` are alternatives) | 10 | 1 | 10 |
| authorizer | 10 | 1 | 10 |
| email-in | 5 | 1 | 5 |
| scheduler | 3 | 2 | 6 |
| migrate | 1 | 1 | 1 |
| RDS + superuser reserve | | | 15 |
| **Total** | | | **199 (<= 90% of 225)** |
The totals below count every row (worst case 209 with both `stream` and `push`, which are mutually exclusive, so the real maximum is 199); a default deployment without collab and push needs only 169. If the budget would be exceeded (instance class change or concurrency raised), `data-stack.ts` fails synth with the table. `rds-proxy` mode removes the constraint (proxy multiplexes) at +$22 **(unverified)**.

### 10.4 Egress control
With the default Neon stack there is no VPC and no fixed egress IP: SSRF protection is application-side only and customers that need a fixed source IP for webhooks or allow-listing use `networkMode: vpc-nat-instance`. In VPC modes workers run in the VPC; the NAT EIP is the only egress IP (documented). SSRF protection for webhooks is application-side (06: `webhooks.allow_private_targets=false`); additionally the private-egress SG denies outbound to the RDS subnet CIDR except 5432 and to link-local `169.254.0.0/16` except as required by Lambda runtime (Lambda has no IMDS), and NACL blocks RFC1918 other than the VPC CIDR.

### 10.5 Secrets and rotation
| Secret | Where | Rotation |
|---|---|---|
| DB access (rds) | none: **IAM database authentication**, tokens per connection | n/a |
| RDS master password | RDS-managed master secret in Secrets Manager | automatic 7 d (RDS-managed) |
| DB role passwords (`rds-proxy` mode only) | Secrets Manager, one per role (~$0.40/mo each) | hosted rotation, single-user strategy, 30 d |
| Neon DSNs (per role) | SSM SecureString (`app` key), one parameter per role | `dq rotate neon-role <role>` every 90 days: `ALTER ROLE ... PASSWORD` on the direct host (or Neon `reset password` API), write the new DSN to SSM, bump `CONFIG_EPOCH` so new execution environments pick it up; the old password is invalid immediately, so rotation runs in a 2-step window: set new password, deploy epoch, accept `28P01` retries for one cold-start cycle (the DB layer re-reads SSM once on `28P01`) |
| `NEON_API_KEY` | SSM SecureString or CI secret store; read only by `dq` and the provisioning job (F25), never by `api` | revoke and recreate every 180 days (Neon console/API key management), scope to the organization; **the key is never pasted in chat, files or logs** |
| `X-Origin-Verify` | SSM SecureString | 90 d, two values accepted during overlap (`dq rotate origin-verify`) |
| Webhook secrets, integration credentials, VAPID, managed secret keys | DB, KMS envelope (06 D-auto-9) | app-level rotation features; KEK annual automatic |
| CI | none (OIDC) | n/a |
| KMS keys | rotation enabled (annual) | automatic |

### 10.6 Encryption and transport
RDS storage, snapshots, Performance Insights: `data` key. S3: SSE-KMS bucket keys (except `site`). SQS: SSE-SQS. SSM SecureString: `app` key. CloudWatch Logs: default encryption (KMS at `full`). TLS: `rds.force_ssl=1`, `verify-full` with bundled RDS CA, S3 `aws:SecureTransport` deny, CloudFront TLS 1.2 minimum, HSTS. No customer data in logs (Section 12.2). `cdk-nag` AwsSolutions pack runs in CI; suppressions need a reason string and an expiry date checked by `nag.ts`.

### 10.7 WAF (prod, `waf: true`)
Web ACL on CloudFront (scope `CLOUDFRONT`, us-east-1): `AWSManagedRulesCommonRuleSet` (with `SizeRestrictions_BODY` and `CrossSiteScripting_BODY` overridden to **count** for `/v1/*` because rich-text JSON bodies would be blocked), `AWSManagedRulesKnownBadInputsRuleSet`, `AWSManagedRulesAmazonIpReputationList`, rate rules: 2000 requests / 5 min / IP on `/v1/*`, 100 / 5 min / IP on `/v1/oauth/token` and login realm paths; rule `maintenance` placeholder. Bot Control and Fraud Control are not enabled (cost). Sampled requests on; full logging only at `full`.

### 10.8 Other account-level controls (documented, not provisioned here)
CloudTrail management events (one trail is free), GuardDuty (optional; S3 Malware Protection for `files` is the `fileScan: guardduty` path, price per GB **(unverified)**), AWS Config off by default, Budgets (Section 12.7), Cost Anomaly Detection, SCP baseline in the prod account (deny leaving regions, deny root usage).

---
## 11. Backup, restore, PITR, DR

### 11.1 Profiles (R12.3, D-F27-10 answered Nov 17)
**Standard target (all prod deployments with `secondaryRegions`): RPO <= 5 min, RTO <= 4 h** (manual failover, pilot light). **Automatic failover is a switchable profile** (`failover: auto`) that can be turned on whenever wanted, with its price listed in Section 15. Two orthogonal switches: in-region resilience (`backupProfile`) and cross-region DR (`secondaryRegions`, `haReplica`, `failover`).
| | `backupProfile: standard` (default) | `backupProfile: ha` |
|---|---|---|
| RDS in region | single-AZ, automated backups 7 d, PITR (5-min granularity), backup window 04:30-05:30 UTC, deletion protection, final snapshot | Multi-AZ, backups 14 d |
| NAT | 1 NAT instance | 1 per AZ |
| S3 `files`, `audit` | versioning | versioning (CRR comes from `secondaryRegions`, not from this key) |
| In-region failover | restore (RTO 1-2 h) | automatic Multi-AZ failover RTO ~2 min, RPO ~0 **(unverified, drills)** |
Cross-region DR profiles (require `secondaryRegions` non-empty; combine freely with either `backupProfile`):
| DR profile | Keys | DB in DR region | Compute in DR region | Failover | RPO / RTO **(unverified, proven by drills)** |
|---|---|---|---|---|---|
| none | `secondaryRegions: []` | none | none | restore from in-region backups only | RPO 5 min (PITR in region), RTO 1-2 h; **no region-loss protection** |
| **standard DR** (our prod baseline) | `secondaryRegions: [..]`, `haReplica: false`, `failover: manual` | replicated automated backups (restore on demand) | pilot light (deployed, scheduler disabled) | two-person runbook C | RPO <= 5 min, RTO <= 4 h |
| warm replica, manual | `haReplica: true`, `failover: manual` | running read replica (promote on demand) | pilot light | runbook C (promote replica) | RPO seconds, RTO ~30-60 min |
| **auto failover** | `haReplica: true`, `failover: auto` | running read replica | pilot light + provisioned automation | health-check driven (Section 11.5a) | RPO seconds, RTO ~10-15 min (detection 5 min + promote ~5 min + DNS 60 s) |
**Neon (`dbAccess: neon`, the default) maps the profiles as follows** (plan facts V: Nov 20 2026; behaviour U until the Neon run):
| DR profile (Neon) | Keys | Database in DR region | In-region protection | Failover | RPO / RTO (U, proven by drills) |
|---|---|---|---|---|---|
| none | `secondaryRegions: []` | none | Neon instant restore (PITR) 7 d Launch / 30 d Scale on root branches, multi-AZ storage (V), nightly dump | restore branch or dump | RPO about 0 (WAL history), RTO minutes to 1 h for a branch restore; **no region-loss protection** |
| **standard DR** (our prod baseline) | `secondaryRegions: [us-east-1]`, `haReplica: false`, `failover: manual` | nightly `pg_dump` in S3 replicated by CRR; a **new Neon project** is created on demand in `aws-us-east-1` and restored from the dump (`dq db restore-dr`) | as above | two-person runbook C (Neon variant) | RPO <= 24 h (dump) unless WAL archiving is added; the owner-accepted standard RPO of 5 min is **met only with `haReplica: true`** on Neon (D-F27-NEON-2) ; RTO <= 4 h (restore time scales with size) |
| warm standby, manual | `haReplica: true`, `failover: manual` | standby Neon project in `aws-us-east-1`, Neon-to-Neon logical replication (V: documented, keeps compute awake, DDL not replicated, replication traffic counts as public network transfer) | as above | runbook C: promote = drop subscription, repoint DSN | RPO seconds (U), RTO 30-60 min |
| auto failover | `haReplica: true`, `failover: auto` | same standby | as above | health-checked state machine (11.5a), DSN switch instead of replica promote | RPO seconds, RTO 10-15 min |
Neon has **no cross-region read replica** (read replicas are computes on the same storage and region, V), so the RDS wording "cross-region read replica" maps to the standby-project design; Aurora Global stays reserved. A nightly `pg_dump` to S3 (`dq db dump`, `worker-jobs` `jobs-maintenance`, direct host) exists in every profile so that data is never only at Neon.

### 11.2 What is backed up
| Data | Mechanism | Retention |
|---|---|---|
| Postgres | RDS automated backups + PITR; pre-deploy snapshot when migrations pending (tag `dq-purpose=predeploy`) | 7/14 d; predeploy snapshots 14 d |
| Files, exports, mail | S3 versioning + lifecycle (files noncurrent 30 d); mail raw is the source of truth for email threads | see 6.3 |
| Audit anchors | Object Lock | >= 1 y (compliance in prod) |
| Config | in Postgres (config versions, draft/publish) + CDK in git | git history |
| UI releases | `site` bucket versioning, last 10 releases kept | |
| KMS | deletion window 30 d, keys cannot be disabled by app roles | |

### 11.3 Runbook A: accidental data deletion in one workspace (most likely case)
1. Check first whether the app can undo it (soft delete/trash/undo windows exist: `issues.purge_trash` daily, 24 h undo for rollovers).
2. Pick the restore time `T` just before the incident (CloudTrail/audit log `created_at`).
3. `dq db restore-side prod --time T` -> `aws rds restore-db-instance-to-point-in-time --source-db-instance-identifier dq-prod-db --target-db-instance-identifier dq-prod-db-side-<ts> --restore-time T --db-instance-class db.t4g.small --no-multi-az --vpc-security-group-ids <sg> --db-subnet-group-name <sg> --deletion-protection=false` (CI role can create only `dq-prod-restoretest-*`; operator uses the break-glass admin role for this runbook).
4. Connect read-only; export affected rows: `pg_dump --data-only --column-inserts -t issues -t comments --where` is not available per table, so use `COPY (SELECT ... WHERE workspace_id=$1 AND id IN (...)) TO STDOUT` and re-insert through the **bulk path** (`dq restore apply`) which writes `issue_events` with origin `restore` and raises `sync_id` so clients receive the rows.
5. Delete the side instance. Record in the incident log.

### 11.4 Runbook B: full database restore (corruption, bad migration, region-local failure)
1. `dq maintenance on prod`.
2. Restore to a new instance as in 11.3 step 3 (or from the pre-deploy snapshot: `restore-db-instance-from-db-snapshot`).
3. Verify on the new instance: `dq migrate status` (schema version equals expected), row counts for the top 10 tables vs last dashboard numbers, run job `system.audit_verify` (hash chain, 06 12.2) and compare the latest anchor.
4. Cut over: `dq db cutover prod --host <new>` which writes `/draqen/prod/db/host` (every Lambda reads `DB_HOST_PARAM` at init) and bumps `CONFIG_EPOCH` on all functions (forces new execution environments). For RDS the IAM auth resource ARN uses the new `DbiResourceId`: `function-policies.ts` allows `rds-db:connect` on `arn:...:dbuser:*/draqen_*` within the account **only during cutover** is not acceptable, so the policy is always scoped to `dbuser:db-*/<user>` for instances tagged `dq-stage=<stage>` via condition `aws:ResourceTag/dq-stage`.
5. `dq maintenance off prod`; rehearse `dq smoke`.
6. Reconcile CDK: either `cdk import` the restored instance into the `data` stack and delete the old (preferred), or keep `dbEndpointOverride` context until the next maintenance window. Both documented in `docs/runbooks/db-restore.md`.
7. Replay: events after `T` are lost; external systems (webhooks received, Slack posts) may have seen them; `sync_connectors` re-poll by `updated_at` heals sync (events.md 6 `tick-sync`).

### 11.5 Runbook C: regional DR, manual (`failover: manual`)
1. Declare disaster (two people; criteria: AWS Health shows the primary region impaired or `ready` probe red from both probe regions for > 15 min). `dq maintenance on prod` if the primary still answers.
2. In the first `secondaryRegions` entry: with `haReplica` promote the replica (`aws rds promote-read-replica`, minutes); otherwise restore the replicated automated backup to the latest restorable time (`dq db restore-dr --latest`), time scales with size (this is the 4 h budget).
3. `dq failover prod --to us-east-1` does the rest in order: write `/draqen/prod/db/host` in the DR region, run `migrate status`, enable Scheduler groups in the DR region (`scheduleState=ENABLED`), set `CONFIG_EPOCH`, switch Route 53 `origin` and `ws` records to the secondary (or let the health check flip once the DR stack is healthy), and verify `dq smoke prod-dr`.
4. S3: serve the replicated `-dr` buckets (the DR stack env points at them); KMS multi-Region replica keys decrypt replicated data; unreplicated objects at the failure instant are lost (documented RPO for files).
5. SES: DR region identities, DKIM and production access must exist beforehand (checklist `docs/runbooks/dr-region-prereqs.md`); change the **MX** record to the DR region inbound endpoint (only if SES inbound exists there, see 6.8) and accept inbound mail loss during the switch (senders retry for days).
6. Tell users (status page / `system` banner). Rehearse yearly (game day), record measured RPO/RTO in `docs/runbooks/drill-log.md`.
7. **Failback** (after the primary returns): rebuild the old primary as a replica of the DR database (new replica from a snapshot), wait for lag zero, schedule a maintenance window, repeat steps 1-3 in reverse (`dq failover prod --to us-west-2 --planned`). Never write to both regions.

### 11.5n Runbook C-Neon: regional DR on Neon (replaces steps 2-3 of 11.5 when `dbAccess: neon`)
1. Declare disaster as in 11.5 step 1 (AWS Health or Neon status shows `aws-us-west-2` impaired; two people).
2. **With `haReplica: true`:** on the standby project run `DROP SUBSCRIPTION` (or `ALTER SUBSCRIPTION ... DISABLE`) to stop applying, verify `max(sync_id)` against the last primary dashboard value, then promote by pointing `/draqen/prod/db/dsn-*` in the DR region to the standby (`dq failover prod --to us-east-1` does it). **Without it:** `dq db restore-dr --latest` creates a project in `aws-us-east-1` through the Neon API (needs `NEON_API_KEY`, which must be reachable from the DR region: kept in the DR-region SSM and the CI secret store), runs the `roles` action, then `pg_restore` of the latest replicated dump, then `dq migrate status`.
3. Roles, extensions and passwords are recreated by `dq neon bootstrap` (idempotent); pooled and direct DSNs written to DR-region SSM; `CONFIG_EPOCH` bumped.
4. Continue with 11.5 steps 3-7 (Scheduler groups, Route 53, S3, SES, status page). Failback: create a **new** primary-region project, logical-replicate from the DR project (or restore a fresh dump in a maintenance window), switch; never write to both.
5. **Neon outage but AWS healthy** (Neon control plane or compute down): the same restore-from-dump path works into RDS (`dbAccess=rds` break-glass stack kept as IaC but not deployed) as the documented exit route (`pricing-and-cost-model.md` R12); drilled once a year.

### 11.5a Runbook D: automatic failover (`failover: auto`)
**What it does.** Route 53 health checks (from at least 3 AWS probe regions, string match on `/v1/health/ready`) on the primary `origin`; CloudWatch alarm `dq-prod-primary-down` (health check unhealthy for 3 consecutive minutes) triggers a Step Functions state machine `dq-prod-failover` in the secondary region (EventBridge cross-region rule is not used because it would depend on the failing region): (1) **fence** (Neon: revoke `CONNECT` from `draqen_app` and `draqen_system` on the primary project through the API if reachable; RDS: set the primary DB read-only if reachable) and write a fence record in an SSM parameter in the secondary (`/draqen/prod/failover/active=secondary`, which the API in either region checks at start to refuse writes if not active); (2) promote the read replica (Neon: stop the subscription on the standby project); (3) update DB host parameter, bump `CONFIG_EPOCH`, enable Scheduler groups; (4) flip Route 53 records (the same health check also does this for `origin`/`ws` independently); (5) notify via SNS `dq-prod-alarms` (page) and Slack. CloudFront origin group already fails over per request on 5xx.
**Guards against split brain and flapping.** Needs both: health check unhealthy >= 3 min **and** a second independent signal (CloudWatch synthetic canary from the secondary region failing, or AWS Health event); one automatic failover per 24 h (`failover.cooldown`), after which it stays on the secondary until a human runs failback (11.5 step 7); `failover: manual` at any time disables the state machine (flag in SSM, takes effect in < 1 min). Expected data loss = replication lag at the failure (seconds).
**Switching profiles.** `failover: auto` is just config: set `haReplica: true` + `failover: auto` in the `prod` entry of `config/environments.json`, `dq deploy prod`, then `dq failover test --dry-run` (state machine runs against the staging pair, no DNS change); switching back to `manual` deletes only the state machine and health-check alarm actions. Replica and health checks keep running only while `haReplica: true`.
**Drill.** Quarterly in staging pair (restore drill pipeline extension), yearly in prod game day.

### 11.6 S3 restore
`aws s3api list-object-versions --bucket <files> --prefix files/<ws>/<file>`; restore by copying the previous version over the key. Bulk: `dq restore s3 --prefix ... --before <ts>`.

### 11.7 Restore drill (quarterly, automated)
Scheduled pipeline `restore-drill` (Neon: creates a child branch from a point in time of `main` (instant restore, V), runs the same checks and deletes it; plus a quarterly restore of the nightly dump into a temporary Neon project; RDS: restores the latest automated backup to `dq-prod-restoretest-<date>` (`db.t4g.micro`... **instance class must match enough memory for extensions; use `db.t4g.small`**), runs `dq migrate status`, a smoke query set and `system.audit_verify`, records RTO in `docs/runbooks/drill-log.md` (committed by the job) and deletes the instance. Estimated cost < $1 per drill **(unverified)**. Failure raises an alarm to the topic.

### 11.8 Retention and deletion alignment
Customer data deletion requests and retention policies (`retention_policies`, 06) apply to the live database; backups age out within 7/14 d, documented in the privacy statement. Audit Object Lock objects cannot be deleted before expiry (documented trade-off; anchors contain hashes only, no content).

### 11.9 One-time prerequisites per account/region (checklist `docs/runbooks/account-setup.md`)
Repeat for every region in `primaryRegion` + `secondaryRegions` (SES identities and sandbox exit, ACM regional certs, CDK bootstrap, Lambda quota, KMS replica keys). CDK bootstrap with qualifier `dq`; Lambda concurrency quota to >= 1000; SES production access request and inbound region choice; domain/hosted zone; ACM; Budgets email; CloudTrail; enable cost allocation tags `dq-stage`, `dq-stack`; OIDC provider for CI; Neon organization on the **Scale** plan for hosted prod (owner creates it; a Launch org for staging), organization API key stored in SSM / CI secret store, spending notification and consumption limits set, PrivateLink endpoint ids added when `vpc-privatelink` is used; `docs/runbooks/neon-setup.md`.

---
## 12. Observability

### 12.1 Levels (`observability.level`, R12.4)
| | `minimal` (default) | `standard` | `full` |
|---|---|---|---|
| Logs | structured JSON, request id, errors; retention 14 d; INFO | + access logs on HTTP API, DEBUG sampling 1%; retention 30 d | + DEBUG 10%, RDS Performance Insights + Enhanced Monitoring 60 s, WAF logging, VPC flow logs rejected-only; retention 90 d |
| Metrics | AWS built-in + **6 core EMF metrics** (stay within 10 free custom metrics) | + ~25 EMF metrics (list 12.3) | + per-route dimension metrics, cost per route |
| Alarms | critical set (12.4 rows marked M) | all | all + anomaly detection bands |
| Dashboard | none (alarms only) | `dq-<stage>-overview` | + `dq-<stage>-db` and `-queues` |
| Tracing | none | none | OTel (if endpoint) or X-Ray |
Baseline from CDK context (`OBS_LEVEL`); instance setting `observability.level` can raise **or lower** the runtime verbosity (logs and EMF emission, cache 60 s via `events-config`) without a deploy, but never above `OBS_LEVEL_MAX` (= `full` always allowed in code; infra-level extras need deploy). `dq` prints which parts need a redeploy.

### 12.2 Structured log fields (`slog` JSON, one line per event; `obs.Middleware`)
Always: `ts` (RFC3339 UTC), `level`, `msg`, `service` (function role), `stage`, `release`, `request_id`, `trace_id` (empty unless tracing), `cold_start` (bool, first invocation per environment), `aws_request_id`.
Request: `route` (template, e.g. `/v1/issues/{id}`), `method`, `status`, `duration_ms`, `bytes_out`, `cost_units` (12-api cost model), `ratelimit_remaining`, `workspace_id`, `user_id`, `actor_type` (`user|api_key|oauth_app|app_user|system|anonymous`), `api_key_id` (id, never the key), `db_ms`, `db_queries`, `db_pool_wait_ms`, `authz_decision_ms`, `error_code` (problem code), `idempotent_replay` (bool).
Worker/job: `queue`, `event_id`, `event_type`, `job_id`, `kind`, `attempt`, `batch_size`, `lag_ms` (now - event created_at), `handler`, `outcome` (`ok|retry|dead|skipped`).
Scheduler: `tick`, `tick_outcome`, `rows_claimed`.
Errors: `error` (message), `error_type`, `stack` (ERROR level only, sanitised).
**Never logged:** bearer tokens, API keys, webhook secrets, request/response bodies, email addresses, issue titles or rich text, search queries, DSNs, presigned URLs (log `file_id` only). Lint rule in `.golangci.yml` forbids logging structs tagged `pii:"true"`. Email addresses in errors from SES are hashed (`sha256` first 12 hex).
Retention: log groups explicit (14/30/90 d), `LogGroup` removal policy DESTROY in dev, RETAIN in prod.

### 12.3 Metrics (EMF, namespace `Draqen/<stage>`, dimensions in brackets)
`M` = emitted at `minimal`.
| Metric | Unit | Dims | Level |
|---|---|---|---|
| `OutboxLagSeconds` (oldest unrelayed age) | Seconds | | M |
| `OutboxUnrelayed` | Count | | M |
| `PollRequests`, `PushConnections`, `PushMessages` (hybrid realtime, 6.7) | Count | `Transport` | S |
| `PropagationMs` (commit to client ack, sampled from client telemetry) | Milliseconds | `Kind=push|poll`, `Mode=poll|hybrid|push` | S |
| `PollIntervalServed` (value of `X-Poll-Interval`), `PollIntervalRequested` | Seconds | `Plan` | S |
| `PushConnectionRejected`, `RealtimeFallback`, `RealtimeConfigFetches` (F17 8.6a) | Count | `Code` / `Reason` | S |
| `ReplicaLagSeconds` (cross-region replica, `haReplica`) | Seconds | | S |
| `ReplicationBacklogObjects` (S3 CRR `OperationsPendingReplication`) | Count | `Bucket` | S |
| `FailoverState` (0 primary, 1 secondary, 2 in progress) | None | | M |
| `TickHeartbeat` (scheduler, 1 per minute) | Count | `Tick` fixed to `tick-1m` | M |
| `AuditAnchorAgeSeconds` | Seconds | | M |
| `DbConnectErrors` | Count | `Service` | M |
| `SyntheticOk` (end-to-end probe, 12.8) | Count | | M |
| `RequestCostUnits` | Count | `Service` | standard |
| `DbQueryMs` p50/p95 (stat sets) | Milliseconds | `Service` | standard |
| `DbPoolAcquireWaitMs` | Milliseconds | `Service` | standard |
| `DbPoolInUse` | Count | `Service` | standard |
| `ColdStart` | Count | `Service` | standard |
| `AuthzDeniedCount` | Count | `Service` | standard |
| `RateLimited429` | Count | `Service` | standard |
| `IdempotencyReplays` | Count | | standard |
| `QueueMessageLagMs` (event created -> handled) | Milliseconds | `Queue` | standard |
| `QueueHandlerFailures` | Count | `Queue` | standard |
| `JobsRunning`, `JobDurationS` | Count/Seconds | `Queue` | standard |
| `JobKindsFailing`, `TicksLagging`, `JobsStuckRunning`, `DailyJobsMissing`, `PurgeRowsDeleted`, `LegalHoldBlocked`, `JobsRepublished` | Count | none (aggregates; per-kind detail lives in `job_schedules` and `jobs`, not in metric dimensions) | standard |
| `WebhookDeliveryMs`, `WebhookDeliveryFailures` | ms/Count | | standard |
| `NotificationSent`, `EmailSent`, `EmailBounced`, `EmailComplaints` | Count | `Channel` | standard |
| `InboundEmailReceived`, `InboundUnrouted` | Count | | standard |
| `SlaTickDurationMs`, `RuleRunDurationMs` | Milliseconds | | standard |
| `SyncLagSeconds` | Seconds | `Connector` bucketed | standard |
| `CollabConnections`, `CollabMessages` | Count | | standard |
| `UploadBytes`, `ExportBytes` | Bytes | | standard |
| `RouteLatencyMs`, `RouteErrors` | ms/Count | `Route` (<= 60 routes) | full |
Plus AWS built-ins used by alarms: Lambda `Errors`, `Throttles`, `Duration`, `ConcurrentExecutions`, `ProvisionedConcurrencySpilloverInvocations`; API Gateway `4xx`, `5xx`, `Latency`, `IntegrationLatency`, `Count`; SQS `ApproximateAgeOfOldestMessage`, `ApproximateNumberOfMessagesVisible`; RDS `CPUUtilization`, `FreeableMemory`, `FreeStorageSpace`, `DatabaseConnections`, `CPUCreditBalance`, `ReadLatency`, `WriteLatency`, `DiskQueueDepth`; CloudFront `5xxErrorRate`; WAF `BlockedRequests`; SES `Reputation.BounceRate`, `Reputation.ComplaintRate`, `Send`; EventBridge Scheduler `TargetErrorCount`, `InvocationDroppedCount`.

### 12.4 Alarms (SNS `dq-<stage>-alarms`; severity `crit` pages, `warn` emails; M = in minimal set)
Windows are 1-minute datapoints unless stated; `x of y` = datapoints to alarm.
| # | Alarm | Metric / expression | Threshold | Sev | M |
|---|---|---|---|---|---|
| 1 | `Api5xxRate` | `5xx / Count` (API GW) with min 50 requests | > 2% for 3 of 5 | crit | M |
| 2 | `ApiLambdaErrors` | api `Errors` | >= 5 in 5 min | crit | M |
| 3 | `ApiLatencyP95High` | API GW `Latency` p95 | > 1500 ms for 3 of 5 | warn | |
| 4 | `ApiThrottles` | api `Throttles` | >= 1 for 2 of 3 | crit | M |
| 5 | `ApiConcurrencyHigh` | api `ConcurrentExecutions` | >= 32 (80% of 40) for 3 of 5 | warn | |
| 6 | `AuthorizerErrors` | authorizer `Errors` | >= 3 in 5 min | crit | |
| 7 | `DbCpuHigh` | RDS `CPUUtilization` | > 80% for 15 min | warn | |
| 8 | `DbCpuCreditLow` | `CPUCreditBalance` | < 30 for 10 min | crit | M |
| 9 | `DbMemoryLow` | `FreeableMemory` | < 128 MB for 10 min | warn | |
| 10 | `DbStorageLow` | `FreeStorageSpace` | < 10 GB | crit | M |
| 11 | `DbConnectionsHigh` | `DatabaseConnections` | > 180 for 5 min | warn | |
| 12 | `DbLatencyHigh` | `WriteLatency` or `ReadLatency` | > 20 ms for 10 min | warn | |
| 13 | `DbConnectErrors` | `DbConnectErrors` | >= 5 in 5 min | crit | M |
| 14 | `AnyDlqNonEmpty` | sum of DLQ `ApproximateNumberOfMessagesVisible` (metric math over 22 DLQs + scheduler DLQ) | >= 1 for 1 of 1 | crit | M |
| 15 | `QueueAgeHigh` per queue | `ApproximateAgeOfOldestMessage` | events: > 300 s (rules 120 s, notify-email 600 s); jobs: > 1800 s; for 5 min | warn | |
| 16 | `WorkerErrors` | worker-events + worker-jobs `Errors` | >= 10 in 5 min | crit | |
| 17 | `JobsDurationNearLimit` | worker-jobs `Duration` max | > 810 s (90% of 900) | warn | |
| 18 | `OutboxLagWarn` / `OutboxLagCrit` | `OutboxLagSeconds` | > 120 s for 3 of 5 / > 600 s for 2 of 2 | warn / crit | M (crit) |
| 19 | `SchedulerHeartbeatMissing` | `TickHeartbeat` Sum, missing data = breaching | < 1 for 5 of 5 | crit | M |
| 20 | `SchedulerTargetErrors` | Scheduler `TargetErrorCount` or DLQ message | >= 3 in 10 min | warn | |
| 21 | `AuditAnchorStale` | `AuditAnchorAgeSeconds` | > 5400 s (1.5 h) | crit | M |
| 22 | `EmailInErrors` | email-in `Errors` | >= 1 in 5 min | warn | |
| 23 | `SesBounceRate` | `Reputation.BounceRate` | > 2% (SES review limit 5%) **(unverified)** | crit | |
| 24 | `SesComplaintRate` | `Reputation.ComplaintRate` | > 0.05% (limit 0.1%) **(unverified)** | crit | |
| 25 | `CollabErrors` | WS API `ExecutionError` / `IntegrationError` | >= 10 in 5 min | warn | |
| 26 | `CloudFront5xx` | `5xxErrorRate` (us-east-1) | > 5% for 5 min | crit | |
| 27 | `WafBlockSpike` | `BlockedRequests` | > 500 in 5 min | info | |
| 28 | `NatDown` | NAT instance `StatusCheckFailed` or ASG in-service < 1 | >= 1 for 2 of 3 | crit | M |
| 29 | `SyntheticFailing` | `SyntheticOk` | < 1 for 3 of 5 | crit | M |
| 30 | `RdsEvents` | RDS event subscription (categories backup, failure, failover, low storage, maintenance) -> SNS | any | warn | M |
| 31 | `BudgetActual50/80/100`, `BudgetForecast100` | AWS Budgets | % of `monthlyBudgetUsd` | warn/crit | M |
| 32 | `LambdaQuota` | account concurrency used / limit (`ClaimedAccountConcurrency`) | > 70% | warn | |
| 33 | `JobKindsFailing` | `JobKindsFailing` gauge written by `system.health` (kinds with failed/started > 10 % over 1 h and >= 20 runs; one alarm, not one per kind) | >= 1 for 2 of 2 (5 min) | warn | |
| 34 | `TicksLagging` | `TicksLagging` gauge (ticks whose `job_schedules.last_success_at` is older than 3 x cadence; replaces nothing: #19 stays the global heartbeat) | >= 1 for 3 of 3 | warn | |
| 35 | `JobsStuckRunning` | `JobsStuckRunning` gauge (`state='running' AND heartbeat_at < now()-10 min`) | >= 1 for 2 of 2 | warn | |
| 36 | `WorkerJobsSaturated` | worker-jobs `ConcurrentExecutions` = 5 and `jobs-*` `ApproximateAgeOfOldestMessage` > 300 s | both for 10 min | warn | |
| 37 | `DailyJobsMissing` | `DailyJobsMissing` gauge (an enabled daily kind has no `daily_job_runs` or `job_schedules.last_run_at` for today by 06:00 UTC) | >= 1 at 06:00 UTC | crit | |
| 38 | `PurgeVolumeAnomaly` | `PurgeRowsDeleted` per run > 10 x trailing 7-day median (computed by `system.health`) | >= 1 for 1 of 1 | crit | |
| 39 | `RetryStorm` | SQS `NumberOfMessagesReceived` / `NumberOfMessagesSent` (metric math over `jobs-*` and `events-*`) | > 3 for 15 min | warn | |
| 40 | `LegalHoldPurgeBlocked` | `LegalHoldBlocked` count (purge ended `error='legal_hold'`) | >= 1 per day | info | |
| 41 | `RealtimeFallbackRate` | circuit-open events (`RealtimeFallback`) / active push clients | > 10% for 10 min | warn | |
| 42 | `PollRateAnomaly` | poll requests per second vs planned `users x 0.5 / effective interval` (also catches a workspace set to 1 s) | > 1.5x for 15 min | warn | |
| 43 | `RealtimeConnectionsNearCap` | `PushConnections` / plan workspace cap | > 85% for 10 min | warn | |
| 44 | `PropagationOverTarget` | `PropagationMs` p95 per `Mode` vs 15-performance-budget (push < 1 s; poll <= interval + 1 s) | above target for 10 min | warn | |
Alarms 41-44 exist only when `features.push` is not `off`, and the collab alarms of F12 section 14 only when `features.collab` is not `off` (RULE-24). Alarms 33-40 are fed by one query set in `system.health` (1-minute `scheduler` tick) and add about $0.8 per month; they are in `lib/constructs/alarms/platform.ts` (I20). Rollback alarms for CodeDeploy are #1, #2, #3, #14, #16, #18-crit. `SesBounceRate`/`ComplaintRate` also pause outbound bulk notification fan-out automatically in app code (06 `usage.limit_*` pattern) when `Reputation.BounceRate` is high: not provisioned here.

### 12.5 Dashboards (`standard`+; `dashboard-overview.ts`)
`dq-<stage>-overview` rows: (1) API: requests, 4xx/5xx, p50/p95/p99 latency, throttles, concurrency; (2) DB: CPU, credits, connections vs 180, free storage, latency, pool wait; (3) async: outbox lag/unrelayed, queue ages (top 8 queues), DLQ count, worker errors, job duration; (4) scheduler heartbeat, tick failures; (5) mail: sent, bounce, complaint, inbound; (6) edge: CloudFront requests, 5xx, WAF blocks; (7) cost: estimated charges (billing metric in us-east-1, if enabled). Free for the first three dashboards **(unverified)**.

### 12.6 Tracing
- Default: **off** (no OTel exporter, `OTEL_SDK_DISABLED=true`); the `obs` package still generates and propagates `request_id`, W3C `traceparent` pass-through and logs `trace_id` if present.
- `xray: true`: Lambda `tracing: ACTIVE` on `api`, `worker-*`, `scheduler`, `collab`, `email-in`; SDK instrumentation through the OTel X-Ray propagator; sampling default 1 request/s + 5%. Note: API Gateway **HTTP APIs do not support X-Ray tracing** **(unverified)**, so traces start at the Lambda.
- `full` + `OTEL_EXPORTER_OTLP_ENDPOINT`: OTLP over HTTP to ADOT collector / vendor; ADOT Lambda layer adds cold start (measured in Phase 0 before enabling in prod). Span names: `http <route>`, `db <op>`, `sqs.send <queue>`, `event.handle <type>`.

### 12.7 Cost controls
Standing costs, default-off switches and `dq cost idle`: Sections 6.12 and 6.13.
Log retention explicit; DEBUG sampling not 100%; reserved concurrency caps (bill and DB protection); API Gateway stage throttles; WAF rate rules; S3 lifecycle (Section 6.3); SQS retention 4 d; DLQ 14 d; CloudFront `PRICE_CLASS_100`; no interface endpoints; Graviton arm64; GOMEMLIMIT; EMF metrics capped (<= 10 free at minimal); no Secrets Manager except rotation needs; X-Ray, Insights, flow logs, WAF logging off by default; AWS Budgets per stage (`budgets.ts`): actual 50/80/100% + forecast 100% to the alarm topic; Cost Anomaly Detection monitor (service-level, $20 absolute threshold) **(unverified)**; cost allocation tags `dq-stage`, `dq-stack`, `dq-fn`.

### 12.8 Synthetic probe
`tick-synthetic` (in `tick-5m`) performs an HTTPS GET of `https://app.<domain>/v1/health/ready` **through CloudFront and WAF** and a GET of `/ui/current/draqen-ui.js` HEAD; emits `SyntheticOk=1|0`. No CloudWatch Synthetics (it would cost ~$10/mo at 5 min **(unverified)**).

---
## 13. Business rules and edge cases (RULE-n)

- **RULE-1** Every stateful resource (RDS, S3 buckets, KMS keys, SES identity, EIP, Neon params) has `RemovalPolicy.RETAIN` and `UpdateReplacePolicy: Retain` in staging and prod; `dq cdk-guard` fails the pipeline on any diff that replaces or removes one. Test: synth + guard on a fixture diff.
- **RULE-2** Same artifact everywhere: the zips and image are built once per commit; stage differences are env vars only. Test: `dq build` twice yields identical sha256 of `bootstrap` (reproducible, `-trimpath`).
- **RULE-3** Migrations run before new code receives traffic and are expand-only; contract migrations require `check-contract`. Test (built): run a contract file while `min_compatible_release` is not strictly greater than the release of its expand file: the runner returns `contract_blocked`. The variant with an older Lambda version alive needs the live probes (open, F27:I19-probes, Section 9.3).
- **RULE-4** Migrations always use a direct DB connection and an advisory lock; two concurrent `dq migrate run` calls: the second waits 60 s then fails with `migration_locked`; no partial overlap.
- **RULE-5** `api` pool max 2 and `reservedConcurrency` 40 never exceed the connection budget in 10.3; CDK synth fails otherwise. Test: change `apiReservedConcurrency` to 200, expect synth error.
- **RULE-6** `/v1/health` performs no I/O and returns 200 within 5 ms warm; `/v1/health/ready` returns 503 `unavailable` within 2 s if the DB is down.
- **RULE-7** Health endpoints are never rate-limited and never write; they are not in the OpenAPI explorer security scope.
- **RULE-8** Raw requests reaching the execute-api endpoint without the correct `X-Origin-Verify` are rejected 403 when a domain is configured (WAF bypass protection). Test: call origin directly.
- **RULE-9** Audit bucket objects cannot be deleted or overwritten by any application role; deleting with the CI role fails. Test (real staging): `s3:DeleteObject` with version id -> `AccessDenied`.
- **RULE-10** No Lambda role has `Resource: "*"` (exceptions in 10.2). Test: jest policy walk.
- **RULE-11** A queue's DLQ receiving a message always raises `AnyDlqNonEmpty` within 2 minutes and emits `system.dlq_message_received` exactly once per message id (idempotent by message id).
- **RULE-12** Scheduler ticks are at-least-once and each tick is idempotent (`IK T`); the `scheduler` Lambda must not run two copies of the same tick name concurrently in one invocation. Concurrent invocations (reserved 3) are safe through claim queries.
- **RULE-13** Poll interval floor 15 s when tab visible, 60 s when hidden (UI); API Gateway stage throttle 100 rps protects against runaway clients; 429 includes `Retry-After`.
- **RULE-14** `dbAccess: neon` forbids `networkMode` other than `none` and `vpc-privatelink` (PrivateLink needs `neon.plan: scale`); `vpc-nat-*` with Neon needs `forceVpc: true` (fixed egress IP for IP Allow); synth error otherwise. `dbAccess: rds|rds-proxy` forbids `networkMode: none` unless `publicRds: true` (weakest posture, documented).
- **RULE-15** Changing `observability.level` at runtime must change log verbosity within 60 s and never require deleting log data; lowering it never disables error logs or core metrics.
- **RULE-16** Rollback never executes SQL. Test: `dq rollback` on staging with a newer schema works (smoke passes with previous version).
- **RULE-17** Secrets (DSN, keys) are never printed by `dq`, never in CloudFormation templates (SSM `SecureString` created by `dq` or console, referenced by name only), never in logs.
- **RULE-18** Free-text i18n: ops endpoints return machine codes only; the Problem `message` keys `ops.unavailable`, `ops.forbidden` exist in the i18n catalogue (Admin UI strings for the health page belong to the admin-data UI doc).
- **RULE-19** Public KB/share content is rendered to `site/kb/` by `events-publish` and unpublish deletes the object **and** invalidates the CloudFront path; stale cache window <= 60 s.
- **RULE-20** File upload size cap is enforced by S3 presigned POST policy (`content-length-range`), not by Lambda; the cap = min(workspace setting, `limits.max_upload_bytes`).
- **RULE-21** In dev/staging Object Lock uses governance mode and 1-day retention; `autoDeleteObjects` only in dev.
- **RULE-22** DR failover requires two approvers (documented), never automatic.
- **RULE-23** `dq maintenance on` is reversible in < 1 min and logged to the audit trail of the CI system (job log) and as `instance_setting.updated` after the app is back.
- **RULE-24** The collab WebSocket route group, the `collab` Lambda, the collab API custom domain, its IAM, alarms and log group exist only when `features.collab=apigw`; the ALB and Fargate service only when `features.collab=container`. Test (`features.test.ts`): synth with the defaults contains no `AWS::ApiGatewayV2::Api` of protocol `WEBSOCKET`, no Lambda named `collab`, `push` or `stream`, no `AWS::ElasticLoadBalancingV2::LoadBalancer`, no `AWS::ECS::Service`, no `execute-api:ManageConnections` statement; each non-default value adds exactly the resources of the 6.11 table.
- **RULE-25** Push never depends on collab: `features.push=ws` creates its own API, Lambda `push`, domain and role even when `features.collab=off`, and `features.collab=apigw` never adds a push route. Test: the two APIs have different logical ids, stages and roles; a role policy of one has no ARN of the other.
- **RULE-26** With both flags `off`: the api writes no `collab_connections` or `stream_connections` row, `GET /v1/version` returns `transports` `none`/`none`, and clients open no socket. Test: Go unit test of `transports.Advertise`; e2e network log with the default stack shows no WebSocket or SSE request.
- **RULE-27** Flipping a feature flag never replaces a stateful resource (RDS, buckets, KMS, SES identity) and is a normal deploy; `dq cdk-guard` fixture covers it. Flipping `features.collab` to `off` while documents are in collab mode is allowed; F12 falls back to lock mode (final snapshot) and `dq doctor` warns.
- **RULE-28** Every standing cost in 6.12 has a named switch and the shipped default is the cheapest value; `dq cost idle` and `idle-cost.test.ts` fail when a default-off switch is on in `dev` or `staging` without a justification.

---
## 14. Test plan

### 14.1 Unit and synth (jest, `deploy/cdk/test/`)
- `config.test.ts`: schema rejects unknown keys, merge order, `neon` + `networkMode: vpc-nat-instance` error (RULE-14), `apiReservedConcurrency` budget error (RULE-5).
- `stacks.test.ts`: snapshot of resource counts per profile (`standard`, `ha`, `neon`, `rds-proxy`, `apiShape` single/module/route).
- `iam.test.ts`: no wildcard resources beyond allow-list (RULE-10); each function role matches the 10.2 table; boundary attached.
- `buckets.test.ts`: audit bucket has Object Lock, deny policy, versioning; all buckets block public, enforce SSL.
- `queues.test.ts`: 22 queues + DLQs, VT >= function timeout, ESM `reportBatchItemFailures`, `maxConcurrency` sum = 42.
- `ticks.test.ts` and `dq gen ticks --check`: every tick name in events.md section 6 appears in exactly one schedule.
- `features.test.ts` and `idle-cost.test.ts` (RULE-24..28): default synth has no WebSocket API, collab/push/stream Lambda, ALB or ECS service; `features.collab=apigw|container` and `features.push=ws|sse` add exactly the resources of 6.11; the two WebSocket APIs are independent; `dev` and `staging` configs have every 6.13 switch at its default.
- `alarms.test.ts`: every alarm in 12.4 exists at its level with thresholds; `minimal` set only contains rows marked M.
- Go: `obs` log golden tests (field names, no PII), EMF format golden, `health.Registry` budget test (3 s total), migration runner with a fake `pgx` and a real Postgres container (lock contention, contract guard).

### 14.2 Contract
`contract/ops.yaml` validated with `spectral` and `oapi-codegen`; Schemathesis against local `cmd/server` for the four endpoints; `/v1/instance/health` without token -> 401 `unauthenticated`, customer token -> 403 `forbidden`.

### 14.3 Integration (Floci / docker)
`dq up` smoke: deploy `stage=local`, assert API Gateway -> `api` Lambda returns `/v1/health/ready`; SQS send -> `worker-events` consumes and DLQ after 5 receives; Scheduler `tick-1m` fires `scheduler` (accuracy tolerance 90 s); S3 presigned POST size cap; SES inbound path using a fixture mail dropped into `mail/raw/` + direct invoke; compose stack (`docker compose up`) boots to healthy, `migrate` completes once, restart is idempotent, `pg-backup` writes a dump. **Phase 0 spike matrix** (ADR-011): Go `provided.al2023` on Floci, HTTP API Lambda authorizer, Function URL streaming, SES inbound, Scheduler accuracy, Object Lock; each unsupported feature gets a skip tag with a link to the fallback (`sam local`, real staging).
Real staging only (tagged `@aws`): Object Lock deny (RULE-9), WAF rules, CloudFront behaviours, canary rollback (inject failing version), RDS IAM auth, NAT egress to a webhook echo, SES send to a mailbox simulator address, SES inbound end to end.

### 14.4 Security
IAM policy diff review test; `cdk-nag` clean; origin bypass test (RULE-8); WAF: send a 100 KB rich-text JSON to `/v1/*` (must pass), a SQLi probe (blocked); S3 public access probes; `trivy` image scan has no HIGH/CRITICAL without waiver; tenant isolation is tested by the module docs, but this feature adds a **migration test** that runs the app as `draqen_app` and verifies RLS is forced (`SELECT` without `app.workspace_id` returns 0 rows) after every migration run in CI; confirm `draqen_app` cannot `DROP`/`ALTER`.

### 14.5 Performance (budget)
Cold start `api` p95 < 400 ms **(unverified target; measured in Phase 0 and set as the CI threshold)**, warm `/v1/health` p95 < 30 ms at API GW edge, `/v1/health/ready` p95 < 80 ms, k6: 50 virtual users, issue list endpoint p95 < 150 ms on seeded 1M issues staging (budget 15), 200 rps for 5 min without throttles, DB connections stay < 150, no DLQ messages. SSE cost sanity test is by formula, not run.

### 14.6 Accessibility and i18n
No UI here. i18n: Problem `message` keys listed in RULE-18; `dq` messages are English only (developer tooling).

### 14.7 Migration and deploy tests
`dq migrate rehearse` from the last release's schema to HEAD in CI; run twice (idempotent); contract guard test; Helm `helm template | kubeconform` + `helm lint`; `helm test` hook runs `draqen health`; compose upgrade test (old image tag to new tag with data retained).

### 14.8 DR tests
Quarterly restore drill; yearly regional game day (standard DR, runbook C) and, when `failover: auto` is enabled, a quarterly automatic-failover drill on the staging pair plus a yearly prod game day: record RPO/RTO measured. Synth tests: `failover: auto` without `haReplica` or `secondaryRegions` fails synth; `secondaryRegions: []` produces no replication resources; DR stacks synthesize in any listed region; `dq cdk-guard` blocks replica/replication replacement. Alarms added at 12.4 (`standard`): `ReplicaLagWarn` (> 60 s for 5 min), `ReplicationBacklogWarn` (S3 > 10k pending for 15 min), `FailoverStateChange` (crit, any change).

---
## 15. Cost model: our 200-user deployment (prod, standard profile)

**Assumptions (all unverified; replace with measurements after the first staging month):** primary region `us-west-2` (list prices for the services used are assumed equal to `us-east-1`, to be verified with the AWS Pricing API through `dq cost estimate --region`); 200 named users, ~120 active per day, 4 active hours/day, 22 working days; hybrid realtime (6.7): ~11M API requests/month, of which ~8M are 4 s/15 s/30 s polls (was ~7M with 4.2M polls before the Nov 17 hybrid answer); average `api` request 60 ms at 512 MB arm64; 500 new issues/week (ADR-011 section 5); 100 GB files in S3, 5 GB raw mail, 20k outbound emails/month, ~1,000 inbound; 30 GB data out; 15 GB logs/month at `standard`, 5 GB at `minimal`; ~20 collab editors for 2 h/day; **Prod database is Neon Scale** (autoscaling 0.25 to 4 CU, average 0.4 CU = 292 CU-h x 0.222, 20 GB data, 30-day history; **U, unmeasured**); first-year free tiers **ignored** (conservative) except where noted.

| # | Item | Basis | $/month |
|---|---|---|---|
| 1 | Neon Scale compute (292 CU-h x 0.222; previous RDS `db.t4g.small` single-AZ 24) | autoscaling average 0.4 CU | 65 |
| 2 | Neon storage 20 GB x 0.35 (7.0) + 30-day instant-restore history ~10 GB x 0.20 (2.0) (previous RDS gp3 50 GB: 6) | | 9 |
| 3 | Nightly `pg_dump` to S3 (counted in row 11), pre-deploy branches (Neon child branches, free within 25 branches) | | 0 |
| 4 | NAT instance: **none in the Neon default** (no VPC; previous 4) | `networkMode: none` | 0 |
| 5 | Public IPv4 addresses: none (previous 4) | | 0 |
| 6 | Lambda (api, workers, scheduler, authorizer) | ~11M api req (incl. polls) + ~3M other, ~0.4M GB-s | 7.5 |
| 7 | API Gateway HTTP API | ~10.8M x $1.00/M (polls included) | 11 |
| 8 | API Gateway WebSocket (collab + hybrid push): **only with `features.collab` / `features.push` on** | ~3M collab messages + ~1M push invalidations + ~1.06M push conn-min (unverified prices); **0 in the default deployment** | 4.5 with both on, 0 default |
| 9 | SQS | ~3M requests | 1 |
| 10 | EventBridge Scheduler | ~0.45M invocations (under free 14M) | 0 |
| 11 | S3 (files 100 GB, mail, exports, audit, site) + requests | ~$0.023/GB | 3 |
| 12 | Data transfer out | 30 GB x $0.09 | 3 |
| 13 | CloudFront (requests + egress under free allowance) | | 0 |
| 14 | KMS: 3 CMKs + requests | $1/key | 4 |
| 15 | Secrets Manager: none (Neon DSNs in SSM; previous RDS master secret 1) | | 0 |
| 16 | CloudWatch Logs (minimal, 14 d) | 5 GB x $0.50 | 3 |
| 17 | CloudWatch alarms (~20) + 6 core metrics | $0.10/alarm | 2 |
| 18 | WAF (web ACL + 4 rules + ~11M requests) | $5 + $4 + $6.6 | 16 |
| 19 | SES (20k out + 1k in + data) | $0.10/1k | 3 |
| 20 | Route 53 hosted zone + queries | | 1 |
| 21 | X-Ray, Insights, flow logs, Synthetics, RDS Proxy, Secrets rotation | off | 0 |
| | **Total prod, `minimal`, no DR region, both features on** (our prod: `features.push=ws`, collab only for Enterprise workspaces) | | **~130** (previous RDS-based 97) |
| | **Total, shipped defaults (`features.collab=off`, `features.push=off`)**, same profile | row 8 is 0 and polling replaces push (about +$0 to +$2, 6.7a) | **~126** (previous 93) |

Variants and the other stacks (variant totals below are computed from the 97 baseline with both features on; subtract about 4.5 for the shipped defaults; the container collab path adds about 51 per month **only** when `features.collab=container`):
| Variant | Delta | Total (approx.) |
|---|---|---|
| prod `observability.level=standard` | +25 EMF metrics ($7.5), +10 GB logs ($5), API access logs ($1) | **~111** |
| prod `full` | + Performance Insights/Enhanced Monitoring, 90 d logs, WAF logs | ~127 |
| prod on RDS instead of Neon (`dbAccess=rds`, VPC + NAT instance, previous default) | +24 +6 +2 +4 +4 +1 instead of the Neon lines 1-5 and 15 | ~**93** (`rds-proxy` +22) |
| prod `backupProfile: ha` (in-region Multi-AZ, no DR region) | Multi-AZ RDS (+24 instance, +6 storage), 2nd NAT instance (+8) | **~135** |
| **Prod standard DR on Neon** (our baseline: `secondaryRegions: [us-east-1]`, `haReplica: false`, `failover: manual`): nightly dump copy via S3 CRR (+5 incl. storage and transfer), KMS multi-Region replica keys (+3), regional SSM/Secrets replicas (+1), Route 53 health checks/failover (+2), pilot-light stack ~0 | **~142** (+12 over no DR; RPO <= 24 h unless `haReplica`, see 11.1) |
| *(RDS variant of the same row)* | cross-region backup replication + backup storage (+4), S3 CRR requests, storage copy of 100 GB + transfer (+5), KMS multi-Region replica keys (+3), regional Secrets replicas (+1), Route 53 health checks/failover (+2), DR region ACM/other idle (~0), pilot-light stack idle (~0) | **~112** (+15) |
| **Prod warm standby on Neon** (`haReplica: true`, `failover: manual`) | standard DR + standby Neon project in `aws-us-east-1` (0.25 CU always awake 40.5 + 20 GB 7 + replication transfer ~1) | **~190** (+60 over no DR) |
| Prod warm replica, manual, RDS variant (`haReplica: true`, `failover: manual`) | standard DR + replica instance (+24) + replica storage (+6) + cross-region replication transfer (~+3) + DR NAT instance and IPv4 (+8) | **~153** (+56 over no DR) |
| **Prod auto failover on Neon** | warm standby + Route 53 health checks (+3), canary probe (+3), Step Functions (~+1) | **~197** (+67 over no DR) |
| Prod auto failover, RDS variant (`haReplica: true`, `failover: auto`) | warm replica + 3 Route 53 health checks incl. string match (+3), canary probe in secondary (+3 **(unverified)**), Step Functions/automation (~+1) | **~160** (+63 over no DR) |
| `push` realtime over `ws` (instead of hybrid) | see 6.7a: 200 users ~$7 vs ~$9 hybrid, 10k users ~$360 vs ~$444; polling at 1 s adds ~$37 (200) / ~$1,880 (10k) | see 6.7a |
| `push` realtime over `sse` | ~ $1.05 per connected user per month | ~+210 at 200 users (not recommended) |
| PNG/PDF renderer on (`reportsRenderer: lambda-container`) | ECR image storage (<$1) + Lambda GB-s per render (~4 s x 2 GB ~ $0.0001/render **(unverified)**, 1,000 renders/mo ~ $0.1) + `jobs-reports` log lines; billed to the workspace through the meter | ~+1 fixed |
| prod on PrivateLink (`networkMode: vpc-privatelink`, Neon Scale) | interface endpoints ~15 + NAT instance ~8 + 0.01 per GB **(unverified)** | ~+23 |
| staging (Neon Launch ~8 (0.25 CU with 15-minute ticks ~61 CU-h x 0.106 + 5 GB + history), no VPC, no WAF, aws-managed keys) | Lambda/APIGW/S3/logs/alarms ~5 + Neon ~8 | ~13 |
| dev (Neon Free, ticks disabled, same AWS shape) | | ~1 |
| **All environments, prod standard minimal, no DR region** | 126 (shipped defaults; 130 with push on) + 13 + 1 | **~140 (~144), ~$0.70 per user** (with standard DR ~152; warm standby ~200; auto failover ~207) |

Biggest levers: Neon compute (`neon.maxCu`, `neon.minCu`, idle-aware ticks D-PRC-10), WAF ($16, remove for a trusted-network deployment), NAT/VPC (already removed by Neon), SSE vs WebSocket push (ten-fold or more), RDS Multi-AZ, cross-region replica ($56). Polling interval is a direct lever: 4 s visible polls are about 70% of the API Gateway line; 6 s would save ~$3 but breaks the < 5 s list target. `dq cost estimate --users 200` recomputes this table from `config/*.json` and the price table in `tools/dq/internal/cost/prices.go` (single place to update). Neon price list read Nov 20 2026 (V); CU-hours, storage and history are estimates (U) until the S4/S8 Neon runs. Costs **not** included: CI minutes, container registry, domain registration, Neon support options above Standard, Bedrock/translation usage, support plan, taxes.

---
## 16. Work units

Paths under `draqen-api/` unless noted. Size S <= 0.5 day, M ~ 1 day, L ~ 2 days (one focused session each). "Parallel with" lists units that can run at the same time.

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| I01 | CDK app scaffold and config schema | infra |  | `deploy/cdk/bin/draqen.ts`, `cdk.json`, `package.json`, `tsconfig.json`, `jest.config.js`, `config/environments.json`, `lib/config/schema.ts`, `lib/config/load.ts`, `lib/shared/naming.ts`, `lib/shared/tags.ts`, `lib/shared/removal.ts` | none | `cdk synth -c stage=dev` produces empty stacks named `dq-dev-*`; schema errors on unknown/invalid keys; merge order tested | M | I02, I10, I12 |
| I02 | `migrate` bootstrap action for the DB roles (the SQL script is F00-U58, merged batch 6) | infra |  | `internal/platform/migrate/roles.go` | F3 migrate interface, F00-U58 | the bootstrap action sets role passwords from Secrets Manager (never from SQL files), grants `rds_iam` to the login roles when `DB_AUTH=iam`, creates the roles itself where the migration role may not (cluster objects) and verifies that the roles of F00-U58 exist with `db.AssertRoles`; idempotent; the file `20260101000000_roles.sql` is dropped (version collides with U06's schema file); **batch 6 split, as merged:** U58 owns `deploy/sql/draqen_roles.sql` and the roles migration; this action must (1) run the roles script as the CREATEROLE bootstrap principal on every deployment, (2) set the migration principals with `ALTER DATABASE ... SET draqen.migration_roles` when the migration owner is not `draqen_migrate` or `draqen_owner` and run the single printed `GRANT draqen_definer TO <owner> WITH SET TRUE, INHERIT FALSE, ADMIN FALSE`, (3) accept the creator ADMIN-only edges of a non-superuser CREATEROLE principal (the principal can then administer the draqen roles; the script accepts it only for an approved principal), (4) never grant a draqen role to anyone else (the audit fails on every run), (5) call `db.AssertRoleGraph` after setting credentials; behaviour on Neon and RDS is UNVERIFIED (W1B6-2, owner-approved: explicit approved principal set, graph verified after no-op migrations, stock PostgreSQL 16 CREATEROLE path tested); proposal awaiting owner for the exact bootstrap order | S | I01, I10 |
| I03 | Security stack | infra |  | `lib/stacks/security-stack.ts`, `lib/constructs/kms-keys.ts`, `permission-boundary.ts`, `alarm-topic.ts`, `ci-deploy-role.ts`, `test/security.test.ts` | I01 | 3 CMKs (or aws-managed per `kmsMode`), boundary policy denies listed actions, topic with email subs, OIDC deploy role scoped by `sub` | M | I04, I06, I08 |
| I04 | Network stack and NAT instance | infra |  | `lib/stacks/network-stack.ts`, `lib/constructs/nat-instance.ts`, `vpc-endpoints.ts`, `security-groups.ts`, `test/network.test.ts` | I01 | 2 AZ, 3 subnet tiers, S3 gateway endpoint, NAT ASG self-heals (terminate test on staging), skipped for `neon` | M | I03, I06 |
| I05 | Data stack: RDS (`dbAccess=rds`, selectable mode) | infra |  | `lib/stacks/data-stack.ts`, `lib/constructs/pg-instance.ts`, `pg-params.ts`, `db-access.ts`, `test/data.test.ts` | I03, I04 | RDS PG16 encrypted, IAM auth on, force SSL, backups 7/14 d, deletion protection, connection-budget synth check, RDS event subscription | M | I07, I08 |
| I06 | RDS Proxy mode (Neon moved to I70-I72) | infra |  | `lib/constructs/pg-proxy.ts`, `test/dbaccess.test.ts` | I05 | `dbAccess=rds-proxy` switches env (`DB_MODE`, DSN params) and VPC attach as specified; proxy secrets with rotation | M | I08 |
| I07 | Storage stack and buckets | infra |  | `lib/stacks/storage-stack.ts`, `lib/constructs/secure-bucket.ts`, `audit-bucket.ts`, `site-bucket.ts`, `test/buckets.test.ts` | I03 | Section 6.3 table verified by tests; Object Lock in audit; RETAIN in staging/prod | M | I05, I08 |
| I08 | Messaging stack: queues, DLQs, scheduler | infra |  | `lib/stacks/messaging-stack.ts`, `lib/config/queues.ts`, `lib/config/ticks.ts`, `lib/constructs/queue-pair.ts`, `scheduler-group.ts`, `tick-schedules.ts`, `test/queues.test.ts`, `test/ticks.test.ts` | I01 | 22 queues + DLQs (23 with `siemSink`); VT rule; redrive counts per 6.4 (5; `events-rules`, `events-publish`, `notify-push` 3); exactly 8 schedules in group `dq-<stage>`, `ticks` payloads hold only `tick-*` names (an otherwise empty schedule lists its own name, for example `["tick-daily-0330"]`; `tick-1h` lists `tick-cycles`, `tick-audit-anchor`, `tick-daily`; golden payload test; no `kinds` field) and the physical tick resolves due job kinds from `job_schedules`, every tick once (including `tick-jobs`, `tick-synthetic`, `tick-expiry-security`, `tick-expiry-content`), `files.reap_orphans` absent from `tick-daily-0330`, scheduler DLQ; `dq gen queues --check` passes against events.md | M | I05, I07 |
| I09 | `GoFunction`, env contract, IAM policies | infra |  | `lib/constructs/go-function.ts`, `function-env.ts`, `function-policies.ts`, `lib/config/lambdas.ts`, `test/iam.test.ts` | I03, I05, I07, I08 | each function matches 10.2 and 3.2; no wildcard resources; GOMEMLIMIT set | L | I13 |
| I10 | Go `obs` package | api |  | `internal/platform/obs/{init,fields,middleware,emf,otel}.go`, `internal/platform/obs/obs_test.go`, `testdata/obs/log_golden.jsonl` (logger and level live in F00-U22 and are extended through `obs.Option`) | F3 config | log golden test passes with fields of 12.2; EMF line valid; level gating works; OTel off by default | M | I01, I02 |
| I11 | Go `health` package and ops handlers | api |  | `internal/platform/health/{registry,checks_db,checks_queue,checks_storage}.go`, `handler_live.go`, `handler_ready.go`, `handler_version.go`, `handler_instance.go`, `contract/ops.yaml`, `*_test.go` | I10, F3 db.Prober, I43 | endpoints behave per RULE-6/7; contract valid; `GET /v1/version` returns `transports` from `internal/platform/transports` (`none`/`none` by default, RULE-26) | M | I09 |
| I12 | Lambda and container entry points | api |  | `cmd/{api,worker-events,worker-jobs,email-in,migrate,pre-traffic-hook}/main.go`, `cmd/draqen/main.go`, `cmd/draqen/health.go`, `internal/version/version.go` (binaries `authorizer`, `scheduler`, `stream`, `collab` are owned by F01-U07, F00-U24, F17-U12, F12-U12) | I10, I11 | each builds arm64; `draqen health` works; zip sizes reported | M | I05 |
| I13 | Compute stack: api, authorizer, HTTP API | infra |  | `lib/stacks/compute-stack.ts`, `lib/constructs/http-api.ts`, `route-table.ts`, `authorizer.ts`, `api-shape.ts`, `lib/config/api-groups.ts`, `deploy/cdk/generated/public-routes.json`, `test/api.test.ts` | I09, I12 | `single/module/route` all synth; public routes without authorizer; origin-verify enforced | L | I14 |
| I14 | Workers, scheduler targets, ESMs | infra |  | `lib/constructs/worker-mappings.ts`, `lib/constructs/scheduler-targets.ts`, `test/workers.test.ts` | I08, I09 | 15+7 ESMs with partial-batch failures; DLQ consumers; schedule targets use alias `live` | M | I13 |
| I15 | Realtime: stream Function URL and collab WebSocket API (both gated) | infra |  | `lib/constructs/stream-function.ts`, `collab-ws-api.ts`, `test/realtime.test.ts` | I09, I43 | `features.collab=apigw` creates the collab API, route group, domain `collab.<domain>`, Lambda `collab` (reserved concurrency 10) and `ManageConnections` scoped to that API; `container` and `off` create none of them; `features.push=sse` creates `stream` + Function URL; poll needs no infra; default synth has no WebSocket API, `collab` or `stream` (RULE-24); `$connect` 4xx note recorded | M | I13, I16 |
| I16 | Mail stack: SES in/out | infra |  | `lib/stacks/mail-stack.ts`, `lib/constructs/ses-sending.ts`, `ses-inbound.ts`, `docs/runbooks/ses-onboarding.md`, `test/mail.test.ts` | I07, I09 | identities, config set, feedback SNS to `email-in`, receipt rule to S3 + Lambda | M | I15 |
| I17 | Edge stack: CloudFront, site bucket, WAF, DNS | infra |  | `lib/stacks/edge-stack.ts`, `lib/constructs/ui-distribution.ts`, `waf.ts`, `response-headers.ts`, `dns.ts`, `test/edge.test.ts` | I07, I13 | behaviours per 6.6; WAF only when `waf`; CSP `frame-ancestors` from config | L | I16 |
| I18 | Canary deploy and rollback | infra |  | `lib/constructs/canary-deploy.ts`, `pre-traffic-hook.ts`, `test/canary.test.ts`, `docs/runbooks/rollback.md` | I13, I14, I20 | deployment groups with alarms; `dq rollback` restores; failing version test on staging triggers rollback | M | I17 |
| I19 | Migrate stack and runner | infra/api |  | `lib/stacks/migrate-stack.ts`, `internal/platform/migrate/lambda_handler.go`, `internal/platform/migrate/lambda_bootstrap.go`, `internal/platform/migrate/contract_guard.go`, `*_test.go` | I05, I02, F3 migrate | actions `up|status|check-contract|bootstrap|roles` work; advisory lock test; contract guard test **Partial: ledger and `min_compatible_release` guard merged (`draqen-api` #205), live Lambda alias and `/v1/version` probes open (uncounted F27:I19-probes, blocked on the AWS spike), see Section 9.3.** | M | I17 |
| I20 | Observability stack: alarms, dashboard, budgets, synthetic | infra |  | `lib/stacks/observability-stack.ts`, `lib/constructs/alarms/{api,db,queues,platform,mail,edge}.ts`, `dashboard-overview.ts`, `budgets.ts`, `synthetic-probe.ts`, `test/alarms.test.ts` | I05, I08, I13 | all 40 alarms of 12.4 exist at the right level (33-40 read the `system.health` gauges of I40); budgets and anomaly monitor; dashboard JSON snapshot | L | I18 |
| I21 | Docker image and compose | infra |  | `Dockerfile`, `.dockerignore`, `deploy/compose/{docker-compose.yml,docker-compose.dev.yml,.env.example,Caddyfile}`, `deploy/compose/README.md` | I12 | `docker compose up` yields healthy stack without the `collab` service (profile `collab` off by default); `--profile collab` adds it; upgrade test passes; image < 40 MB | M | I22 |
| I22 | Floci stack and spike suite | infra |  | `deploy/compose/docker-compose.floci.yml`, `deploy/floci/deploy.sh`, `tests/integration/floci/*_test.go`, `docs/runbooks/floci-spike-results.md` | I13, I14 | compose pins the digest of 8.3a and sets the tuned env (poll 5 ms, tick 1 s, namespace); spike matrix produced with pass/skip per feature including the documented gaps of 8.3a; `dq up` works in about a minute with features off, a second job runs the WebSocket tests with both flags on | M | I21 |
| I23 | `dq` core: doctor, dev, up/down, seed, build, gen | infra |  | `tools/dq/cmd/{doctor,dev,up,down,seed,build,gen}.go`, `tools/dq/main.go`, `tools/dq/internal/...` (<=80 lines per file) | I21, I22 | commands run on macOS/Linux; `dq gen` drift checks fail on mismatch | L | I24 |
| I24 | `dq` ops: deploy, migrate, db, rollback, rotate, cost | infra |  | `tools/dq/cmd/{deploy,diff,cdkguard,migrate,db,rollback,maintenance,rotate,smoke,logs,tune,cost}.go`, `tools/dq/internal/cost/prices.go` | I01, I19 | `dq cdk-guard` blocks replacement fixture; `dq cost estimate` equals Section 15 table | L | I23 |
| I25 | CI pipeline | infra |  | `.gitlab-ci.yml`, `.github/workflows/ci.yml`, `deploy/ci/README.md`, `deploy/ci/includes/README.md` (per-feature CI job files are included from `.gitlab-ci.yml`), `tools/dq/cmd/ci.go` | I23, I24 | stages 1-7 run on a sample commit; OIDC roles used; prod needs approval **Batch 5 (F00-U77, merged):** the catalogue inputs of the generators are vendored (`catalogs-snapshot/`, no token, no docs checkout in CI), the `dbtest` job no longer has `continue-on-error` and must be a required check (owner action in repository settings), the lint job runs `lint-platform` (all lints incl. `lockorderlint`, `neonlint`) and `tools/ci/lint-fixtures.sh`; see ci-cd.md section 3 "Wave 1 CI as built". | M | I26 |
| I26 | Neon branching and rehearsal tooling | infra |  | `tools/dq/cmd/dbbranch.go`, `tools/dq/cmd/rehearse.go`, `docs/runbooks/migration-rehearsal.md` | I24 | branch create/delete in seconds; stale branch sweep; rehearsal on RDS temp restore passes | M | I25 |
| I27 | Backup, restore, DR runbooks and restore drill | docs/infra |  | `docs/runbooks/{db-restore,db-side-restore,dr-region,dr-region-prereqs,account-setup,drill-log,secrets-rotation}.md`, `tools/dq/cmd/restoretest.go`, `deploy/ci/restore-drill.yml` | I05, I24 | drill on staging restores and verifies end to end and records time | M | I25 |
| I28 | Helm chart | infra |  | `deploy/helm/draqen/{Chart.yaml,values.yaml,values.schema.json}`, `templates/*.yaml` (Section 8.7), `deploy/helm/README.md` | I21 | `helm lint`, `kubeconform`, kind cluster install passes health | M | I29 |
| I29 | GCP/OpenTofu skeleton | infra/docs |  | `deploy/gcp/README.md`, `deploy/gcp/modules/{cloud-run,cloudsql,gcs,tasks,scheduler,secrets,cdn}/main.tf` (stubs) | I21 | `tofu validate` passes; notes of 8.7 reflected | S | I28 |
| I30 | Contract tests, fixtures and mocks | infra/api |  | `testdata/ops/{health,ready,version,instance_health}.json`, `tests/contract/ops_test.go`, `deploy/cdk/test/fixtures/{diff_replace_rds.json,diff_safe.json,context_*.json}` | I11, I24 | contract tests pass; mock server serves ops fixtures | S | all |
| I31 | E2E and smoke | infra |  | `tests/smoke/{health,version,roundtrip}_test.go`, `tests/e2e/deploy-staging.md`, `tools/dq/cmd/smoke_checks.go` | I25 | `dq smoke staging` passes; failing smoke blocks prod | M | none |
| I32 | Reports renderer (container-image Lambda, default off) | infra |  | `lib/constructs/reports-renderer.ts`, `lib/config/renderer.ts`, `deploy/renderer/Dockerfile`, `test/renderer.test.ts`, `docs/runbooks/reports-renderer.md` | I09, F23-U18 | `reportsRenderer: off` synthesizes no ECR repo/function and `jobs-reports` env has `REPORTS_RENDERER=off`; `lambda-container` builds an arm64 image (Chromium + Noto/CJK/Arabic/Hebrew fonts), 2 GB memory, 90 s timeout, no egress except the app origin (SG/egress test), invoked only by `jobs-reports`; flipping the key off then on is a clean deploy; unit cost estimate in `dq cost estimate`; entitlement/meter enforced in F23-U29 (not here) | M | I14 |
| I33 | Multi-region: `primaryRegion`/`secondaryRegions`, replication, DR stacks | infra |  | `lib/config/regions.ts`, `lib/stacks/dr-stack.ts`, `lib/constructs/db-replication.ts`, `s3-replication.ts`, `kms-replica.ts`, `edge-origin-group.ts`, `dns-failover.ts`, `test/regions.test.ts` | I05, I07, I17 | any region key synthesizes (default `us-west-2`); `secondaryRegions: []` creates no replication; non-empty creates backup replication, S3 CRR (audit Object Lock replica), KMS multi-Region keys, DR pilot-light stack with scheduler disabled, CloudFront origin group and Route 53 failover records; edge stack stays `us-east-1`; `dq doctor` verifies SES inbound availability per region; replacement guard fixture passes | L | I16, I20 |
| I34 | Failover profiles: `haReplica`, `failover: manual|auto`, runbooks C/D | infra/docs |  | `lib/constructs/failover-automation.ts`, `lib/constructs/health-checks.ts`, `tools/dq/cmd/failover.go`, `docs/runbooks/{dr-failover-manual,dr-failover-auto,dr-failback}.md`, `test/failover.test.ts` | I33, I27, I24 | synth error if `auto` without `haReplica`/`secondaryRegions`; staging pair drill: kill primary, replica promoted, DNS flips, RTO/RPO recorded; fence and cooldown tested; `manual` flip disables state machine in < 1 min; cost per profile matches Section 15 in `dq cost estimate` | L | I35 |
| I35 | Hybrid realtime infra: separate push WebSocket API, fan-out, poll sizing, kill switch | infra |  | `lib/constructs/push-ws-api.ts`, `lib/constructs/push-fanout.ts`, `test/hybrid-realtime.test.ts`, `docs/runbooks/realtime-spike-s-rt.md` | I15, I43 | `features.push=ws` adds the **separate** push API, Lambda `push`, `push.<domain>` and the fan-out handler on `worker-events` with `ManageConnections` scoped to the push API only; `sse` removes them and creates `stream`; `off` creates none (RULE-25); metrics of 12.3 emitted; spike S-RT recorded (p95 < 1 s at 200 connections with filter); `rt.push_enabled` kill switch verified; the F17 push fan-out unit it was built against is post-launch (F17 10.1), so this unit is built against its mock or deferred with it | M | I34 |
| I36 | `job_schedules` due table, slot table and `tick-jobs` dispatcher | api |  | `db/migrations/platform/20260301000000_job_schedules.sql`, `internal/platform/jobs/dispatch/{due,slots,inline,seed,catchup}.go`, `internal/platform/scheduler/ticks_dispatch.go`, `deploy/cdk/lib/config/slots.ts`, `tools/dq/cmd/genschedules.go`, `internal/platform/jobs/dispatch/dispatch_test.go` | F00-U14, F00-U16, I08 | migration is expand-only and adds `job_schedules` (06 9.8a) plus the new `job_kinds` columns and `jobs.max_attempts` default 5; seed inserts one class I row per kind with the slots of 06 28.13.3 (last slot 04:27, no two heavy kinds within 3 minutes, test over `slots.ts`); `system.dispatch_due` under a fake clock enqueues each due row exactly once with 4 concurrent schedulers (`SKIP LOCKED`), coalesces after more than one missed period, keeps daily W rows catch-up-once via `daily_job_runs`, computes W `next_run_at` in the workspace timezone (DST spring-forward and fall-back cases) with hash offset 0-49 min; inline kinds are capped at 5 s and cannot delay queued ones; `tick-jobs` runs republish then dispatch and a failing kind never blocks others; `dq gen schedules --check` fails on drift between `slots.ts` and the `job_kinds` seed; dispatch query p95 < 20 ms with 1 300 rows on the `large` seed | L | I37, I40 |
| I37 | Instance Jobs API (queues, ticks, kinds, runs) | api |  | `contract/jobs-admin.yaml`, `internal/platform/jobsadmin/{list,get,run,retry,cancel,queues,ticks,kinds,guard,audit}.go`, `deploy/cdk/lib/config/jobs-admin-policy.ts`, `internal/platform/jobsadmin/jobsadmin_test.go`, `testdata/jobsadmin/*.json` | I11, F00-U14, F00-U16, I36 | every route of 4.3 behaves per the table: view with `instance.health.read`, acts with `instance.settings.manage`, workspace roles, customers and guests get 404; `reason` and `Idempotency-Key` required; `run` refuses `dry_run=false` for `supports_dry_run` kinds without a matching `estimate_of` (`409 dry_run_required`), purge kinds under `legal_hold` (`423`), banned workspaces (`409 account_banned`, platform kinds exempt) and disabled kinds; each act writes one `instance_audit_log` row and one Z2 event in the same transaction; payload bodies are never returned; queue pause disables and enables the ESM through a fake `lambda` client without changing receive counts, and in Postgres mode skips claims; redrive moves at most `limit`; `tick-outbox` and `tick-health` cannot be disabled; contract validates and mock server serves fixtures | L | I38, I39 |
| I38 | `dq job`, `dq tick`, `dq queue` commands | infra |  | `tools/dq/cmd/{job,tick,queue}.go`, `tools/dq/internal/jobsclient/{client,wait,exit}.go`, `testdata/dq/job_run_*.json` | I23, I37 | contract of 4.3 holds: flags, `--wait`/`--timeout` (exit 4), exit codes 0-4, `--json` shape, `--dry-run` exit 2 for kinds without support, `--as-tick --due`, `--local` only for stage `dev`/`dev-local` and reason defaulted there, `--reason` required elsewhere; repeating the same command inside a minute returns the same job id; golden help text; no direct SQS or SQL access outside `--local` | M | I39 |
| I39 | Admin Jobs page `/instance/jobs` | ui |  | `src/features/instance/jobs/{JobsPage,QueuesTab,TicksTab,KindsTab,RunsTab,RunDialog,ReasonDialog}.tsx`, `src/features/instance/jobs/jobsApi.ts` | I37 (mock), F26 shell | four tabs bind to 4.3; states loading, empty, error, forbidden, offline; reason dialog on every act; purge kinds force the dry-run result view before the live button is enabled; payload never displayed; poll 15 s; route hidden without `instance.health.read`, actions hidden without `instance.settings.manage`; axe 0 violations | M | I38 |
| I40 | Jobs health feed and alarm gauges | api |  | `internal/platform/health/{checks_jobs,metrics_jobs}.go`, `internal/platform/health/jobs_queries.sql`, `internal/platform/health/metrics_jobs_test.go` | I11, I36 | `system.health` computes once a minute `JobKindsFailing`, `TicksLagging`, `JobsStuckRunning`, `DailyJobsMissing`, `PurgeRowsDeleted`, `LegalHoldBlocked`, `JobsRepublished` from `jobs`, `job_schedules`, `daily_job_runs` and `purge_runs` in one query set (< 50 ms on `large`); fixtures for each alarm condition of 12.4 33-40 flip the gauge; no per-kind metric dimension is emitted; per-tick rows appear in `GET /v1/instance/health` | S | I20 |
| I41 | Realtime policy infra: kill switch, caps, interval floor, poll-rate guard | infra |  | `lib/constructs/realtime-policy.ts`, `lib/config/realtime.ts`, `test/realtime-policy.test.ts` | I35, F17-U34 | `realtime.instance_push_enabled`/`min_poll_interval_s` seeded as instance defaults from CDK context; reserved concurrency for the poll path sized from `users x 0.5 / interval`; synth test for caps | S | I42 |
| I42 | Realtime metrics, alarms 41-44, cost estimate | infra |  | `lib/constructs/realtime-alarms.ts`, `deploy/dashboards/realtime.json`, `tools/dq/cmd/cost_realtime.go`, `test/realtime-alarms.test.ts` | I35, F17-U38 | the four alarms present in synth; `dq cost estimate --realtime` reproduces the 6.7a table within 5%; dashboard rows per mode | S | I41 |
| I43 | Feature flags `features.collab` and `features.push`: schema, gates, transports advertisement | infra/api |  | `deploy/cdk/lib/config/features.ts`, `deploy/cdk/lib/constructs/feature-gates.ts`, `deploy/cdk/test/features.test.ts`, `internal/platform/transports/{advertise,env}.go`, `internal/platform/transports/advertise_test.go` | I01 | zod accepts `off|apigw|container` and `off|ws|sse` and the deprecated `pushTransport` alias; `feature-gates.ts` is the only reader of `features.*`; env `DRAQEN_FEATURES_*` set on api and workers; `transports.Advertise` returns `none`/`none` by default and urls only when on; RULE-24..26 synth assertions green | M | I02, I10 |
| I44 | Idle-cost report and default-off checklist | infra |  | `tools/dq/cmd/costidle.go`, `tools/dq/internal/cost/idle.go`, `deploy/cdk/test/idle-cost.test.ts`, `docs/runbooks/idle-cost.md` | I24, I43 | `dq cost idle` prints the 6.13 checklist with actual values and the 6.12 lines that are on; exits 1 for a default-off switch on in dev or staging without `allowIdleCost`; jest test asserts the synthesised dev and staging templates; prices in one table with an `unverified` flag | S | I45 |
| I45 | Floci tuning, streaming helper, teardown | infra |  | `deploy/floci/{env.sh,create-ses-ruleset.sh,teardown.sh}`, `deploy/floci/streamhelper/{main.go,README.md}`, `tools/dq/cmd/flocireset.go`, `tests/integration/floci_helpers/{env_test.go,stream_helper_test.go}` | I22 | `env.sh` exports the fake credentials and the settings of 8.3a; `create-ses-ruleset.sh` runs in `dq up`; own streaming handler delivers 20 chunks and a 70 s stream locally while the official `lambdaurl` helper is not used in `dev-local`; teardown removes Lambda containers by namespace after `state/reset`; skip list of documented gaps asserted | M | I44 |
| I46 | Collab container service (Fargate + ALB) for `features.collab=container` | infra |  | `deploy/cdk/lib/constructs/collab-container.ts`, `deploy/cdk/lib/constructs/collab-alb.ts`, `deploy/cdk/test/collab-container.test.ts` | I09, I43, F12-U13 | only with `features.collab=container`: ECS cluster, Fargate service 2 x 0.5 vCPU / 1 GB arm64, ALB with WebSocket target group, health check, domain `collab.<domain>`, DB role `draqen_app`; no API Gateway WebSocket API and no `collab` Lambda; scaling and cost table in `dq cost estimate` (about USD 51 per month, unverified) | M | I35 |
| I47 | Ports package: capability types, ObjectStore, Keybox, SecretStore, Pushfan, AIProvider interfaces and fakes | api |  | `internal/platform/ports/{caps,adapter,errors}.go`, `internal/platform/ports/objectstore/{port,types,fake}.go`, `internal/platform/ports/keybox/{port,fake}.go`, `internal/platform/ports/secretstore/{port,fake}.go`, `internal/platform/ports/pushfan/{port,fake}.go`, `internal/platform/ports/aiprov/{port,fake}.go` | F00-U00 | `go build ./...` passes; every interface of portability.md 3.3-3.10 compiles; fakes satisfy them; `Caps` helpers unit-tested; no provider import (lint I59 clean) **Merged batch 2** (`draqen-api` #11, `26a861a`). As built: `keybox.Box.GenerateDEK(ctx, kekID, aad)` (aad = `{workspace_id, purpose, v}` canonical bytes, nil equals empty); `Caps.Validate(flags, limits)` with per-port closed lists; `ports.Sanitize` on every fake error; proxy upload fake sets `VerifyAfter`; no goroutine retained after a slow subscriber drops. **Owner sign-off pending:** Subscribe/replay, AI caps, numeric limits, undeclared types, lock-overwrite fake, testkit inventory extension, `Box.Wrap` versus `tenantkms` for F17 and F30 | M | I48, I59 |
| I48 | Runtime config `draqen.yaml`: schema, loader, capability matrix, secret refs | api |  | `internal/platform/runtimecfg/{schema,load,validate,matrix,refs,env}.go`, `contract/draqen-config.schema.json`, `deploy/examples/{draqen.lambda,draqen.container,draqen.vm,draqen.compose}.yaml` | F00-U23, I47 | file plus env override precedence tested; every example validates; each violation of the matrix in portability.md 3.12 gives an error or warning with fix hint; exit code 78 on error; env names of 3.2 produced as compiled form; no secret inline | M | I49, I59 |
| I49 | Adapter conformance suites | api |  | `internal/platform/ports/conformance/{run,objectstore_suite,queue_suite,scheduler_suite,keybox_suite,mailout_suite,mailin_suite,pushfan_suite,aiprov_suite}.go`, `testdata/conformance/inbound/{plain,multipart,dsn}.eml` | I47, F00-U14, F00-U07 | one `Run(t, factory)` per port; skipped cases follow declared capabilities only; Postgres queue, fakes and MinIO pass; a deliberately broken adapter fails at least one case per port | L | I50, I51 |
| I50 | S3-compatible ObjectStore adapter (AWS S3, MinIO, R2, GCS interop, OCI compat) | api |  | `internal/platform/adapters/s3compat/{store,presign,post_policy,lock,multipart,quirks,endpoints}.go`, `internal/platform/adapters/s3compat/store_test.go` | I47 | passes I49 on MinIO (with object lock) and Floci; `endpoints.go` knows path style and region rules for AWS, OCI (`<ns>.compat.objectstorage.<region>.oci.customer-oci.com`), GCS and R2; presign mode falls back POST to PUT to PUT-PROXY by capability; AWS S3 client import allowed here only | L | I49, I51 |
| I51 | Local filesystem ObjectStore (single VM) | api |  | `internal/platform/adapters/localfs/{store,sign,serve,gc}.go`, `internal/platform/adapters/localfs/store_test.go` | I47 | passes I49; HMAC signed URLs with expiry served by `cmd/server`; path traversal and symlink tests; startup refuses more than one replica; no object lock cap reported | S | I50 |
| I52 | Tick sources: HTTP tick endpoint, systemd, in-process wiring | api |  | `internal/platform/adapters/tick/{http_endpoint,hmac,oidc,systemd}.go`, `cmd/draqen/tick.go`, `deploy/vm/systemd/draqen-tick.service`, `deploy/vm/systemd/draqen-tick.timer` | F00-U16, I36 | `POST /internal/tick` accepts HMAC or OIDC and rejects replay older than 60 s; two sources firing together run each tick once effectively (idempotent, tested); `draqen tick` CLI works from cron or timer; missing source flagged by `/v1/ready` after 3 min | M | I53 |
| I53 | OpenTelemetry sinks and alert rendering for non-AWS targets | api |  | `internal/platform/adapters/otel/{setup,metrics_otlp,metrics_prom,traces,logs_bridge}.go`, `deploy/vm/prometheus/alerts.yml`, `deploy/vm/prometheus/scrape.yml`, `tools/dq/cmd/genalerts.go` | I10, I20, F00-U22 | `obs.level` gating unchanged; `/metrics` on loopback only; OTLP exporter configurable; `dq gen alerts` renders the F27 12.4 catalogue as Prometheus rules (golden file); EMF path unchanged | M | I52 |
| I54 | GCP adapters: Cloud KMS, Secret Manager, OIDC verifier, Cloud Run env | api |  | `internal/platform/adapters/gcp/{kms,secretmanager,oidc,runenv,probe}.go`, `internal/platform/adapters/gcp/gcp_test.go` | I47 | keybox and secretstore conformance pass against recorded fakes; OIDC verifier accepts Cloud Scheduler tokens for I52; no import outside this folder | M | I56, I58 |
| I55 | GCP Pub/Sub queue adapter and push endpoint (post-launch) (after first release, owner decision Dec 5 2026 (B10)) | api | after | `internal/platform/adapters/gcp/{pubsub_queue,pubsub_push}.go`, `internal/platform/adapters/gcp/pubsub_test.go` | I54, F00-U14, I52 | queue conformance passes against the Pub/Sub emulator; push handler returns non-2xx to retry; outbox relay unchanged; scale-to-zero Cloud Run worker demonstrated in the sandbox | M | I57 |
| I56 | OCI adapters: Vault keys and secrets, instance principal | api |  | `internal/platform/adapters/oci/{vault_keys,vault_secrets,instance_principal,probe}.go`, `internal/platform/adapters/oci/oci_test.go` | I47 | keybox and secretstore conformance pass with fakes; monthly real run on an Always Free tenancy documented in I65; no import outside this folder | M | I54, I58 |
| I57 | OCI Queue adapter (post-launch, service unverified) (after first release, owner decision Dec 5 2026 (B10)) | api | after | `internal/platform/adapters/oci/{queue,queue_push}.go`, `internal/platform/adapters/oci/queue_test.go` | I56, F00-U14 | decision gate first: confirm service limits and Always Free status from Oracle docs; if confirmed, queue conformance passes against a real tenancy; otherwise unit closed as not needed | M | I55 |
| I58 | Local-key and HashiCorp Vault keybox adapters | api |  | `internal/platform/adapters/localkey/{keybox,rotate,file}.go`, `internal/platform/adapters/vault/{transit,kv}.go`, `internal/platform/adapters/localkey/keybox_test.go` | I47 | AES-256-GCM envelope with AAD; key file mode 0400 checked at start; rotation by rewrap tested; Vault transit passes I49 against a dev Vault container; prod stage warns when localfile is used | M | I54, I56 |
| I59 | Lint: no provider SDK outside adapters | infra |  | `tools/lint/providerimports/{main,rules}.go`, `tools/lint/providerimports/allow.txt`, `tools/lint/providerimports/testdata/{bad_aws,bad_gcp,bad_oci,good_adapter}.go.txt` | F00-U25 | forbids aws, gcp, oci, azure SDK prefixes and the Lambda event types outside the allow list of portability.md 7.4; fixtures positive and negative; wired into `dq lint` and CI stage 1; current tree violations listed in the first run report | S | I47, I48 |
| I60 | Single-VM profile: install, systemd, Caddy, backup, restore, upgrade | infra |  | `deploy/vm/{README.md,install.sh,upgrade.sh,backup.sh,restore.sh,Caddyfile,draqen.yaml.example}`, `deploy/vm/systemd/{draqen.service,draqen-backup.service,draqen-backup.timer}` | I21, I48, I50, I51, I52, I58 | clean Ubuntu arm64 and amd64 VM: install script yields healthy stack in under 10 minutes; WAL archive plus base backup restored in a drill with RPO under 5 minutes; upgrade script runs migrate, swaps binary, rolls back on failed smoke; key file backup separate and checked | L | I61, I62 |
| I61 | GCP OpenTofu envs and portability notes | infra |  | `deploy/gcp/envs/dev/main.tf`, `deploy/gcp/envs/prod/main.tf`, `deploy/gcp/modules/wif/main.tf`, `deploy/gcp/modules/tick/main.tf`, `deploy/gcp/PORTABILITY.md` | I29, I52, I54 | `tofu validate` and `tflint` pass; env composes Cloud Run, DB DSN secret, GCS plus HMAC, Cloud Scheduler to `/internal/tick`, workload identity for CI; documents that Cloud Run free tier does not cover polling | M | I60, I62 |
| I62 | OCI OpenTofu: Always Free VM, network, Object Storage, Vault, Email Delivery, Container Instances | infra |  | `deploy/oci/README.md`, `deploy/oci/modules/{network,vm-always-free,object-storage,vault,email-delivery,container-instance}/main.tf`, `deploy/oci/envs/always-free/{main.tf,variables.tf,outputs.tf}` | I63, I56 | `tofu validate` passes; plan on the always-free env creates only resources tagged Always Free eligible (checked by a plan test); README states quotas VERIFIED/UNVERIFIED and the idle reclamation caveat; monthly real apply and destroy in the OCI sandbox | L | I61 |
| I63 | VM cloud-init OpenTofu module and examples (EC2, GCE, OCI, Hetzner) | infra |  | `deploy/vm/tofu/modules/cloud-init/{main.tf,variables.tf,cloud-init.yaml.tpl}`, `deploy/vm/tofu/examples/{aws-ec2,gce,oci-always-free,hetzner}/main.tf` | I60 | `tofu validate` on each example; cloud-init installs the VM profile unattended; same `draqen.yaml` for all four; no cloud-specific app code | M | I62 |
| I64 | CDK bridge: generate runtime config for Lambda and `computeProfile` key | infra |  | `deploy/cdk/lib/constructs/runtime-config.ts`, `deploy/cdk/lib/config/portability.ts`, `deploy/cdk/test/runtime-config.test.ts` | I09, I48 | CDK emits env equal to the compiled form of the AWS example config; `computeProfile: lambda or fargate` zod fragment merged by `schema.ts`; synth test compares env with I48 loader output | S | I65 |
| I65 | Portability CI matrix, sandboxes and emulator lanes | infra |  | `.github/workflows/portability.yml`, `deploy/ci/portability/{matrix.yml,README.md,sandbox-gcp.md,sandbox-oci.md}`, `deploy/compose/docker-compose.portability.yml`, `tools/dq/cmd/portability.go` | I49, I22, I50 | PR lane under 6 minutes (Postgres, MinIO, Mailpit, localfs, inproc); nightly lane runs Floci, Pub/Sub emulator, fake-gcs, kind; monthly lane runs `dq smoke` on GCP Cloud Run and OCI Always Free sandboxes; matrix per ci-cd.md portability section | M | I64 |
| I66 | Inbound SMTP listener (optional, VM profile) | api |  | `internal/email/edge/edge_smtp.go`, `internal/email/edge/edge_smtp_test.go`, `docs/runbooks/inbound-smtp.md` | F16-U13 | listener on configurable port feeds `ProcessInbound` with the same `RawInbound`; size and recipient limits; TLS optional; parity fixtures of I49 pass; disabled unless `mail.in.provider: smtp-listener` | M | I67 |
| I67 | `dq config validate` and `dq doctor --ports` | infra |  | `tools/dq/cmd/{configvalidate,doctorports}.go`, `tools/dq/internal/ports/{probe,report}.go` | I23, I48 | validates a file offline and online; prints capability table per port and extension checklist of portability.md 4.3; exit codes documented; JSON output | S | I66 |
| I68 | Portability runbooks | docs |  | `docs/runbooks/{portability-adapters,vm-profile,oci-always-free,gcp-cloud-run,object-store-quirks,provider-sandbox-smoke}.md` | I60, I61, I62 | each runbook has prerequisites, commands, rollback, quota table with VERIFIED or UNVERIFIED and fetch date; dry run by a second person on a scratch account | S | any |
| I69 | AWS container profile: Fargate service and ALB as alternative to Lambda | infra |  | `deploy/cdk/lib/stacks/container-stack.ts`, `deploy/cdk/lib/constructs/{fargate-service,service-alb}.ts`, `deploy/cdk/test/container.test.ts` | I09, I12, I64 | `computeProfile: fargate` synthesizes service running `cmd/draqen` roles with Postgres queue, inproc ticker, SSE; Lambda stacks absent in that mode; cost line added to `dq cost estimate`; default stays `lambda` | L | I60 |
| I70 | Neon data stack: SSM DSN parameters, `neon.*` config, synth checks (region list, plan vs PrivateLink, concurrency x PoolMax < 10,000, no VPC) | infra |  | `lib/stacks/data-stack-neon.ts`, `lib/constructs/neon-params.ts`, `lib/config/neon.ts`, `test/data-neon.test.ts` | I03, I04 | `dbAccess=neon` synthesizes no VPC, NAT, RDS or Secrets Manager; unsupported `neon.regionId` fails with the hint; `vpc-privatelink` requires `neon.plan=scale`; default stack passes `idle-cost.test.ts` | M | I05 |
| I71 | `dq neon bootstrap|rotate|branch|doctor` and Neon API client | infra/api |  | `tools/dq/cmd/neon_*.go`, `tools/dq/internal/neon/{client,project,roles,branch,limits}.go`, `deploy/sql/neon_roles.sql`, `docs/runbooks/neon-setup.md` | I02, I70 | idempotent project creation (`role_name=draqen_owner`), SQL-only role creation with `NOBYPASSRLS`, extensions, SSM DSN write without printing, branch TTL sweep, `NEON_API_KEY` read only from SSM/CI env (flag rejected); fake Neon server tests; `dq doctor --neon` checks plan, limits, spending notification **Batch 5 (F00-U55, merged):** `neonlint`, the PgBouncer suite and the opt-in smoke exist in `draqen-api`; the smoke needs a reviewed endpoint id in `deploy/neon/spikes_endpoints.txt` (empty until the owner adds one), so `dq neon` never needs to know the spike project; `deploy/sql/neon_roles.sql` stays the fixture of U55's role test and the SQL roles are F00-U58. | L | I70 |
| I72 | Neon DR: nightly dump job, standby project and logical replication, `dq db restore-dr`, `dq failover` Neon path, restore drill | infra/api |  | `internal/platform/jobs/db_dump.go`, `tools/dq/cmd/db_dump.go`, `lib/constructs/neon-dr.ts`, `tools/dq/internal/neon/standby.go`, `docs/runbooks/neon-dr.md` | I71, I07 | dump to S3 with CRR; restore-drill pipeline passes on a throwaway project; standby lag metric and alarm; failover dry run on the staging pair; migrations applied to both projects by the fleet runner | L | I71 |

Order for a team (I43 early in wave A/B because every gate reads it; I44-I46 in wave E/F; I32-I35 land in wave E/F; I33 before I34): wave A (I01, I02, I10) -> wave B (I03-I08, I11) -> wave C (I09, I12) -> wave D (I13-I17, I19-I22) -> wave E (I18, I20, I23-I27) -> wave F (I28-I31); the jobs units I36-I40 follow I08/I11 (I36, I40 wave D, I37-I39 wave E). Merge interfaces first: `obs`, `health`, env contract (Section 3.2), `config/schema.ts`.

---
## 17. Rollout

- **Flags:** none at app level. Infra switches are CDK context (Section 4.2). Kill switch: `dq maintenance on <stage>`.
- **Order:** local compose and Floci first; dev (Neon) -> staging -> prod. Prod first deploy: account setup checklist 11.9, then `dq deploy prod infra` -> `migrate roles` -> `migrate up` -> `compute` -> `edge` -> `bootstrap`.
- **Migrations:** `0000_roles` is first; no other tables are introduced here.
- **Backfill:** none.
- **Docs to update when merged:** ADR-005 (status Accepted, region decision incl. multi-region amendment, Helm outline), ADR-011 section 5 (add `forceVpc`, `dbAuth: iam`, proxy secrets note), ADR-001 addendum (prod = RDS `t4g.small`), `14-discovery-questions.md` R12.3 (`backupProfile` name), `18-parallel-build-plan.md` (units I01-I31), `README-docs-index.md` (add F27 and runbooks), the future `17-ci-cd.md` (reference this doc), `catalogs/events.md` section 5/6 (CDK consumes these tables; a change there requires `dq gen --check` to pass).

---
## 18. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F27-1 | CDK language | TypeScript / Python / Go | **TypeScript** (best construct ecosystem, cdk-nag, jest) | Rewriting stacks later; Go app team must read TS |
| D-F27-2 | Prod region | configurable per deployment; our prod multi-region | **ANSWERED Nov 17: `primaryRegion` configurable (default `us-west-2`), our production multi-region, primary `us-west-2`, secondary `us-east-1`; edge always `us-east-1`** (6.10) | SES inbound availability per region **(verify)**; India-user latency; replication cost (Section 15) |
| D-F27-3 | AWS accounts | one / two (nonprod, prod) / three | **Two** | Blast radius and billing separation; cost nil. **Superseded Dec 7 2026 (owner B50-2):** the CDK app takes an environment-to-account map (any number of accounts, one or many stacks per account); the shipped default is **one account with separate stacks per environment**; two or three accounts are configuration, not code changes. Needed in F27-I01 (as built, api #114: `config/environments.json` map, account resolved from the entry, `DRAQEN_ACCOUNT_ID_<NAME>`, then `DRAQEN_ACCOUNT_ID`; stacks `dq-<name>-*`): per-account bootstrap, one OIDC role per account (immutable `sub` format, owner action), tag-based teardown per account |
| D-F27-4 | Lambda networking | VPC + NAT instance / public RDS / VPC endpoints / Neon without VPC | **VPC + NAT instance** (prod), no VPC with Neon (dev/staging) | NAT instance is a single point of failure in standard profile (auto-recovers in ~2 min **(unverified)**); alternative NAT Gateway +$29/mo |
| D-F27-5 | Realtime default | poll / SSE / WebSocket | **ANSWERED Nov 17: hybrid** (push for open issue, inbox, active comment thread over WebSocket by default; poll for the rest; < 1 s subscribed, < 5 s lists) | `ws` fan-out latency/cost unproven until spike S-RT; fallback `pushTransport: sse` costs ~$210/mo at 200 users |
| D-F27-6 | Authorizer DB role | `draqen_app` now / dedicated `draqen_authn` | **`draqen_app` now**, dedicated role as hardening request to 01 | Over-broad credentials on a hot path; low risk short term |
| D-F27-7 | CI provider | GitLab / GitHub / both thin wrappers | **Both as thin wrappers over `dq ci`** | If one is dropped the other file is dead code only |
| D-F27-8 | WAF in prod | on ($12/mo) / off | **on** | Off = no managed rules or rate limits at the edge (app rate limits remain) |
| D-F27-9 | CloudFront in front of API | yes (WAF coverage, one domain, free 10M req tier) / API GW direct | **yes**, with origin-verify header | Extra hop (~few ms) and CloudFront request cost beyond free tier; bypass if verify header leaks |
| D-F27-10 | DR automation | manual / automatic | **ANSWERED Nov 17: RPO 5 min, RTO 4 h standard; automatic failover available as a switchable profile `failover: manual|auto`** (Sections 11.1, 11.5a; cost in 15) | Auto failover risks split brain (fencing, cooldown, two signals specified) and costs ~+$63 with replica |
| D-F27-11 | Owner of `obs` and `health` packages | F27 / F3 | **F27**, F3 consumes | Duplicate logging conventions if F3 also writes one |
| D-F27-12 | DB engine on AWS | RDS PostgreSQL / Aurora Serverless v2 | **RDS**: minute ticks and polling keep Aurora from ever scaling to zero (no savings); Aurora min ACU costs more than `t4g.small` **(unverified)** | If load grows 20x Aurora scales better; migration RDS -> Aurora is a snapshot restore |
| D-F27-13 | `jobs-reports` PNG/PDF rendering | none / container Lambda | **ANSWERED Nov 17: build it, default OFF** (`reportsRenderer: off`, unit I32, F23 rule 47 + U29: entitlement `reports.snapshots` + usage meter) | none until a customer pays |
| D-F27-14 | Staging DB | Neon free / Neon Launch / small RDS | **Neon Launch** (changed Nov 20: realistic seed needs more than the Free 1 GB; ADR-001 addendum) | Staging does not exercise IAM auth, VPC, NAT; mitigated by running `@aws` suite against a short-lived RDS stack before major releases |
| D-F27-15 | Weighted alias traffic shifting for SQS/Scheduler-triggered functions | rely on CodeDeploy canary / all-at-once + alarms | **canary for `api` only is certain**; workers use linear if Phase 0 spike confirms | Worker bad release hits 100% quickly; alarms still catch |
| D-F27-NEON-1 | Prod network posture on Neon | public pooled endpoint + TLS + strong passwords / PrivateLink (Scale, VPC, about +23) / NAT instance + IP Allow | **public pooled endpoint** for the shared hosted product, **PrivateLink** as a switchable hardened profile for Enterprise and silo contracts (10.1) | A regulated customer may require private paths; switch is a config change plus a deploy |
| D-F27-NEON-2 | DR RPO on Neon | dump only (RPO <= 24 h) / warm standby project (+~48 per month, RPO seconds) | **warm standby when the owner-accepted RPO of 5 min must be met** (`haReplica: true`); otherwise the dump | Without the standby the 5-minute RPO of D-F27-10 is not met in a region loss |
| D-F27-16 | When to move DB to Aurora Global Database | stay on RDS + cross-region replica / Aurora Global | **RDS** now; revisit when RPO must be ~1 s with managed failover or load grows 20x | DB cost 2-3x **(unverified)**; migration is a snapshot restore |
| D-F27-17 | Default for `features.collab` | off / apigw / container | **ANSWERED Nov 19: `off`** (collab is an Enterprise or paid add-on feature, F12, F25 7.12) | none; flag flips with a deploy |
| D-F27-18 | Default for `features.push` | off / ws / sse | **`off`** shipped default; our prod sets `ws`; hybrid policy degrades to poll when off | extra polling cost of a few dollars at 200 users (6.7a); latency of subscribed objects rises from < 1 s to the poll interval |
| D-F27-19 | On-prem compose push default | off / sse | **`sse`** (in-process on the server, not a WebSocket, no extra service); `off` available | on-prem users with `off` poll every few seconds |

---
## 19. Definition of done

- [ ] `cdk synth` passes for every `stage` x `dbAccess` x `apiShape` x `backupProfile` combination in the test matrix; `cdk-nag` clean; jest suites green.
- [ ] `dq cdk-guard` blocks replacement of RDS, buckets, KMS, SES identity on a fixture diff.
- [ ] Staging deployed from CI by OIDC role; `dq smoke staging` passes; prod pipeline requires approval; canary rollback demonstrated once by a deliberately failing version.
- [ ] Migration runner: advisory lock, expand-only default, contract guard, `bootstrap` idempotent, `roles` creates all DB roles.
- [ ] All 12.4 alarms exist at their level with the listed thresholds; SNS emails confirmed; budgets set; synthetic probe running.
- [ ] Log fields of 12.2 present in `api`, workers, scheduler (golden test); no PII lint failures; OTel off by default verified.
- [ ] IAM: no wildcard resources beyond the allow-list; boundary attached; audit bucket delete denied on real staging (RULE-9).
- [ ] Docker image builds multi-arch (< 40 MB), compose stack healthy, upgrade test passes, Helm lint/kubeconform pass; GCP skeleton validates.
- [ ] Gating: default synth has no WebSocket API, collab/push/stream Lambda, ALB or Fargate; flags add exactly the 6.11 resources; `GET /v1/version` advertises `none` by default; `dq cost idle` clean for dev and staging.
- [ ] `dq dev`, `dq up`, `dq deploy`, `dq migrate`, `dq db branch`, `dq rollback`, `dq maintenance`, `dq cost estimate` work; Floci spike results documented with fallbacks.
- [ ] Restore drill executed once on staging (time recorded); PITR runbook and DR runbook reviewed; `ha` profile synthesizes and its restore tested in a scratch account.
- [ ] Cost estimate regenerated by `dq cost estimate` and measured against the first full month of staging/prod; unverified assumptions list reviewed.
- [ ] `contract/ops.yaml` merged; docs listed in section 17 updated; D-F27 items reviewed by a human.

---
## 20. Portability profiles (added Nov 20 2026; ADR-014, `portability.md`)

Purpose: the same release runs on AWS Lambda, containers, a single VM, Kubernetes and compose by choosing adapters. This section lists the **profiles** and the work units that realise them. Units I47-I69 are in the section 16 table (the work-unit table of this doc; the request named "section 10" maps to it). Nothing here changes the AWS defaults: `computeProfile` defaults to `lambda`, and `profile: lambda` in `draqen.yaml` is generated by CDK (I64).

### 20.1 Profiles
| Profile (`draqen.yaml` `profile`) | Deploy tool | Units that build it | Defaults of the provider blocks | Not available / degraded |
|---|---|---|---|---|
| `lambda` | CDK (I01-I20) | existing + I64 | queue `sqs`, scheduler `eventbridge`, objects `s3compat` (AWS endpoint), keys `aws-kms`, secrets `ssm`, push `off`, collab `off` | none (reference) |
| `fargate` | CDK (I69) | I69, I64 | queue `postgres`, scheduler `inproc`, objects `s3compat`, keys `aws-kms`, push `inproc-sse` | Lambda-only transports (`ws`, `sse` Function URL) |
| `container` (Cloud Run, OCI Container Instances, Azure Container Apps, Fly.io) | OpenTofu `deploy/gcp`, `deploy/oci` (I61, I62) | I47-I54, I61 | queue `postgres`, scheduler `http` (Cloud Scheduler) or `inproc` with min-instances 1, objects `s3compat`, keys `gcp-kms` / `oci-vault` / `localfile` | scale-to-zero worker needs Pub/Sub (I55, post-launch); no SMTP listener; push billed while connected on Cloud Run |
| `vm` (EC2, GCE, OCI Always Free A1, Hetzner) | `deploy/vm` scripts, OpenTofu cloud-init (I60, I63, I62) | I47-I53, I58, I60, I63 | queue `postgres`, scheduler `inproc`, objects `localfs`, keys `localfile`, secrets `file`, push `inproc-sse`, observability `prometheus` | no HA, Object Lock only with a lock-capable store (audit `witness` mode), single node |
| `k8s` | Helm (I28) | I28 + I48 | queue `postgres`, scheduler `inproc` (leader elected), objects MinIO or cloud via `s3compat` | per cluster |
| `compose` | compose (I21) | I21 + I48 | like `vm` but containers | single host |

### 20.2 Env contract additions (compiled form of `draqen.yaml`, section 3.2 still valid)
| Name | Meaning |
|---|---|
| `DRAQEN_CONFIG` | path of the yaml file (default `/etc/draqen/draqen.yaml`); env overrides the file |
| `DRAQEN_PROFILE` | `lambda|fargate|container|vm|k8s|compose` |
| `QUEUE_PROVIDER` | `postgres|sqs|pubsub|ociqueue` (supersedes `QUEUE_MODE`, kept as alias) |
| `SCHEDULER_SOURCE` | `inproc|systemd|http|eventbridge` |
| `OBJECTS_PROVIDER`, `OBJECTS_ENDPOINT`, `OBJECTS_REGION`, `OBJECTS_PATH_STYLE`, `OBJECTS_PRESIGN` | object store (AWS spellings `S3_*_BUCKET` and `AWS_ENDPOINT_URL` stay as aliases) |
| `KEYS_PROVIDER`, `KEYS_KEK_REF` | keybox (replaces direct use of `DRAQEN_KMS_KEK_ID`, kept as alias for `aws-kms`) |
| `SECRETS_PROVIDER` | secret reference resolver for `*_REF` values |
| `AUDIT_ANCHOR_MODE` | `lock|witness` |
| `EDGE_TRUSTED_PROXIES`, `EDGE_VERIFY_HEADER` | replace API Gateway and CloudFront specific trust |
| `INTERNAL_TICK_SECRET_REF` | HMAC secret for `POST /internal/tick` |

### 20.3 Build waves (parallel with the F27 waves of section 16)
- Wave P1 (needs F00-U00, U23): I47, I48, I59 -> I49, I50, I51, I58.
- Wave P2: I52, I53, I54, I56, I64 -> I60 -> I61, I62, I63, I69 -> I65, I67, I68.
- Post-launch: I55 (Pub/Sub), I57 (OCI Queue, decision gate), I66 (inbound SMTP).
Effort: about 25 session-days in total, 22.5 at launch scope. Lower bound; add review time as in `19-build-order.md`.

**As built (batch 14 part 5, `draqen-api` PRs #117, #119 and #120, main `b35b46eb`):**
- **I48 (#117):** `internal/platform/runtimecfg`, schema `contract/draqen-config.schema.json`, examples. Follow-ups: `objects.path` `..` check; https-only and metadata-host warning for endpoints; `kek_ref` validation for KMS providers; the `Compile` denied filter is untested. Values needing sign-off: `mail.out.provider`, observability kinds, `queue.url_prefix`, `objects.path`, replicas, `scheduler.tick_secret_ref`. The sample in `portability.md` 6.3 no longer carries `migrate_dsn_ref`; the push default for the `lambda` profile is marked "confirm".
- **I51 and I58 (#119):** `internal/platform/adapters/localfs` and `localkey`. `BestEffortRetention` is an opt-in deviation from the port doc (owner decision). `MasterKeyEnv` must be `DRAQEN_*` and not `PG*`, `DB_MIGRATE_DSN*` or `AWS_*`. Upload tokens can be create-only. Not done: Vault adapter, the I49 conformance suite, `cmd/server` wiring and the single-replica startup refusal.
- **I59 (#120):** `tools/lint/providerimports` with `allow.txt` and a rule table. Follow-ups: segment-aware match for `cloud.google.com/go`; add `hashicorp/vault` with the vault adapter; document that env detection is literal-only; restrict the `node_modules` skip to `deploy/**`; decide the `allow.baseline`.

**As built (batch 14 part 6, `draqen-api` PR #122, main `632c0b93`):**
- **I49 (PARTIAL):** `internal/platform/ports/conformance` with `RunObjectStore`, `RunKeybox`, `RunPushFan`, `RunAIProv`; wired for fakes, localfs (unsigned and signed), localkey and the awssdk S3 adapter through an in-process stand-in (Floci run once by hand; MinIO not run; neither in CI). NOT built: queue, scheduler, mailout and mailin suites and three `.eml` fixtures (no Go port interfaces exist), Postgres queue suite, secretstore suite, Keybox on awssdk (no KMS adapter), Vault. Owner decision: should the queue suite target `internal/platform/queue` now? Follow-up: localfs best-effort retention past-date `KindInvalid` and `Head` retain-date checks are no longer covered.

### 20.4 Idle and free-tier cost switches
`dq cost idle` (I44) must include the new profiles: `vm` has a fixed VM line (EUR 0 on OCI Always Free if the tenancy keeps the instance, otherwise a few EUR), `container` on Cloud Run counts the `min-instances` line, `fargate` counts the service and ALB hours. Prices are UNVERIFIED until the cost model is regenerated.

### 20.5 DECISIONS-NEEDED (copy of `portability.md` section 12, defaults used above)
PD-1 launch adapters (default: AWS, container, VM, compose); PD-2 OCI support level (default: supported with monthly smoke); PD-4 s3compat only at launch; PD-5 audit `witness` mode allowed; PD-6 Cloud Run queue = Postgres with min-instances 1; PD-7 default key custody on VM = localfile with warning; PD-10 run spike S9 on an A1 VM before marketing the VM profile.



## Round 3 alignment (batch 20)

Applied from DEC-1, DEC-2, DEC-3 (`data-model/06` 14.3, `data-model/01` 4.5):
- The partition job `system.partitions` creates partitions **30 days ahead**; every PART-M and PART-D table has a `DEFAULT` partition, and a write-gate alarm fires on `system.partition_default_used`. **As built and decided (Dec 10 to 11 2026):** rule H of `build/BASE-MIGRATIONS-DESIGN.md`: a base migration registers its partitioned tables and never hard-codes a month; the creator (the `migrate.Up` step, `dq migrate partitions`, and the `tick-partitions` tick in the migrate Lambda, api #137 and #139) makes the partitions, and by owner decision Q2 (B57-Q2) it also bootstraps a table that has only a DEFAULT partition from the registry's class and period (lane A, before any F04 writer). Dec 25 2026: expired partitions are dropped automatically by default, with a toggle for manual drops (B97-PARTDROP1). The EventBridge schedule for `tick-partitions` is not defined yet (`deploy/cdk` is a placeholder; lane A). The scheduled CI full run and impact selection are in `docs/build/CI-IMPACT-AND-SCHEDULED-FULL.md`; the CI pipeline rows (I25) stay as written.
- The audit sealer job `audit.seal` runs hourly (async sealing of the audit chain; never on the request path).
- CDK defines no BYPASSRLS role: runtime roles are `draqen_app`, `draqen_system` (NOINHERIT, column grants), `draqen_authn` and the NOLOGIN privileged-mode roles of `data-model/01` 4.5.
