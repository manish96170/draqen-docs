# F00 Platform kit: the Go backend foundation

Status: draft for review (conventions v2). Module `internal/platform/...` plus `cmd/{server,lambda,worker,scheduler}`, `tools/{gen,lint}`, `cmd/dq`. This is "F3 Core backend kit" of `18-parallel-build-plan.md` Wave 0. **Every other backend module builds on it; its interfaces are frozen first** (stubs with final signatures merge before any module starts; implementations follow in parallel). Owner of tables: none of the domain tables; it *uses* tables of 01, 03 and 06 and owns two infrastructure tables (`platform.schema_migrations`, `platform.app_releases`, section 3).

Naming note: other feature docs wrote their assumptions as `db.WithTx`, `sync.Allocate`, `outbox.Append|Emit|Write`, `jobs.Enqueue`, `entitlements.Has|Limit|Check`, `settings.Get|Set|Effective`, `authz.Can|SQL`. **This doc is the canonical definition**; every spelling a sibling doc used is kept as a thin alias in the same package (table in 2.3), so nobody has to rename anything to compile.

## 1. Summary and scope

**In scope (all of it ships at launch; nothing here is optional)**
1. Table-driven HTTP router generated from `contract/openapi.yaml` (+ `x-*` extensions), middleware chain, request/response helpers, pagination cursors, `problem+json` error model including `gate_failed`.
2. Request context: `reqctx.Actor`, request meta (request id, chain, origin, clock), and the four GUCs `app.workspace_id`, `app.user_id`, `app.member_type`, `app.actor_type` (R22, S9, S16).
3. Authorization engine `authz` (`Can`, `Plan`, `Explain`, snapshot cache, epoch pair `roles_epoch`/`authz_epoch`) and the **visibility predicate composer** (01 section 4.4: L1 team, L1b security level, L1c organisation, L2 member type, L3 permission plan) with plug-in layers owned by S1 (security level) and 05 (customer filter).
4. Tenancy middleware and RLS discipline: workspace resolution, membership gate, DB roles/pools, `set_context`, fail-closed tests, lint.
5. DB layer: `neon` (default, owner decision Nov 20) / `rds` / `rds-proxy` / `pg` modes, pool rules per runtime, `WithTx` (retry, timeouts, GUCs), `Prober`, sqlc integration, `testdb`.
6. Migration runner: module-tagged folders, expand/contract phases, ordering, checksum, lint, `dq migrate`.
7. Settings inheritance framework + registry (03 section F data, code here) and config drafts/versions engine (03 section G data, code here) with the domain applier interface.
8. Events: `events.Unit` (the one-transaction emit helper: `issue_events` / `audit_log` / `outbox` / `change_log` / `workspace_sync`), event catalogue registry generated from `catalogs/`, relay, consumer inbox.
9. Queue interface with Postgres and SQS adapters, `jobs`, scheduler ticks, DLQ handling.
10. Idempotency keys (`Idempotency-Key` header and internal scopes), `expected_version` helper.
11. Entitlements (`entitlements.Service`), usage metering buffer, feature flags.
12. Rate limits and request cost accounting (Linear headers), leaky buckets with batched writes.
13. Logging (`slog`), metrics (EMF), tracing (OTel), `observability.level` switch, health prober.
14. Adapters: `cmd/server` (net/http), `cmd/lambda` (API Gateway HTTP API v2 + Function URL), `cmd/worker` (SQS and Postgres queue consumer), `cmd/scheduler`, test adapter (`testkit.Server`).
15. Small-files lint and the other CI lints that guard the kit (`visibilitylint`, `rawsqllint`, `clocklint`), dev tooling `dq dev`, `dq up`, `dq migrate`, `dq gen`, `dq seed`, `dq lint`.

**Out of scope (owned elsewhere)**
- Identity data and flows (users, realms, tokens, roles CRUD, assignments): 01. F00 defines the `Authenticator` and `PrincipalStore` interfaces 01 implements; F00 implements the *resolution algorithm* (01 4.2) over the snapshot 01 loads through `authz.SnapshotLoader`.
- Domain handlers, repos, workflow/gate engines, SLA, rules, webhooks delivery, notifications fan-out, importer/export, billing: their modules. F00 provides the consumer runtime and registration API only.
- Filter AST compiler and query language (views unit): F00 only composes visibility fragments and pagination cursors.
- CDK/OpenTofu stacks (F1 infra), CI pipeline YAML (`ci-cd.md`), OpenAPI merge tooling beyond the generators listed here (F2 Contract).
- UI (no UI in this feature; section 9 is N/A).

**Launch scope.** Everything above. Deferred (interfaces exist, adapters not built): Cloud Tasks / Pub/Sub adapters (GCP), Neon serverless HTTP driver, cluster-wide limiter in Redis, OTLP exporters beyond ADOT.

**Links.** ADR-002 (Go, layout), ADR-004 (queue), ADR-005 (deploy), ADR-008 (authz), ADR-010 (API), ADR-011 (shape, DB modes, Floci, observability); data model 00 section 2, 01 sections 3.0.1, 4.2-4.5, 06 sections 9, 13, 17, 03 sections F-G, 4.3-4.4; `catalogs/events.md` sections 1, 5, 6; `12-api-conventions.md`; `ci-cd.md` sections 3, 13; `testing-strategy.md`.

## 2. Dependencies

### 2.1 Interfaces consumed (owned by others; F00 codes against these)

| From | Interface | Assumption |
|---|---|---|
| 01 | `identity.SnapshotLoader` (below) | returns roles, cells, assignments, group/team memberships, team closure, privacy, closed-field set, for `(workspace, roles_epoch)` and per-user `(roles_epoch, authz_epoch)` lazily |
| 01 | `identity.Authenticator` (below) | verifies Firebase ID token / `dq_` API key / OAuth token / share link, returns `Principal`; caches by token hash <= 60 s |
| 01 | `identity.WorkspaceResolver` | `Resolve(ctx, ref string) (Workspace, error)` slug or uuid; cached 60 s |
| 01 | DB function `app.set_context(ws uuid, user uuid, member_type text, actor_type text)` | transaction-local `set_config` (01 3.0.1) |
| 01 | `identity` epoch bumps (`roles_epoch`, per-member `authz_epoch`, 01 3.1.2) | after role/assignment/group/team/membership writes, same tx; F00 reads the pair from `app.set_context` (U66) |
| 02 | DB function/fragment `security.sql_fragment(alias)` and `security.level_visible(...)` | S1 predicate contract (01 4.4 L1b); provided as a `visibility.LayerProvider` by module `security` |
| 02 | `issue_events` table shape (02 3.24) | written by `events.Unit` through `IssueEventSink` registered by module `issues` |
| 03 | tables `setting_defs`, `settings`, `config_epochs`, `config_drafts`, `config_versions` (03 3.29-3.33) | framework code in F00 reads/writes them |
| 03 | registry files `internal/<module>/registry/settings.yaml` (U41 aggregates them; the per-module JSON path is superseded, owner to confirm) | embedded by each module, merged at boot |
| 03 | `config.Domain` appliers per domain (`workflow`, `fields`, `roles`, `rules`, `blueprint`) | implement 2.2 `config.Domain` |
| 05 | `customers.VisibilityFilter(ctx, tx, customerID) (Fragment, error)` | provided as the customer layer provider |
| 06 | tables `jobs`, `outbox`, `outbox_relay_state`, `idempotency_keys`, `workspace_sync`, `change_log`, `consumer_inbox`, `job_kinds`, `usage_counters`, `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `feature_flags`, `instance_config`, `plans`, `feature_registry`, `plan_entitlements`, `workspace_plans`, `workspace_entitlement_overrides`, `audit_log` (+ function `audit.write()`), `partition_registry`, `daily_job_runs` | F00 owns the Go access code; 06 owns DDL |
| generated | `internal/gen/eventcat` from `catalogs/events.md` + addenda; `internal/gen/permcat` from `catalogs/permissions.md` + addenda; `internal/gen/routes_gen.go` from the contract | produced by `dq gen` (unit U03, U04) |

### 2.2 Interfaces provided (exact Go, package paths under `draqen-api/internal/platform/`)

**Frozen by F00-U00 (merged to `draqen-api` main at `76833b7` after two independent reviews, `review/pr1-f00-u00/`).** The code under `internal/platform/*/iface.go` is the contract; where this section and the code differ, the code wins and this section has been aligned to it (Nov 23). Module path `github.com/manish96170/draqen-api`, Go 1.26 (`go 1.26.0`). The Go snippets below show the frozen shape; unchanged signatures are abbreviated.

All packages are leaf-first so modules import only what they use. Context keys are private; use accessors. Time is **never** `time.Now()` (semgrep fails CI): use `clock.Clock`. IDs are `uuid.UUID` (`github.com/google/uuid`, v7 via `ids.New()`).

#### `platform/clock`, `platform/ids`
```go
package clock
type Clock interface { Now() time.Time } // UTC
func System() Clock
func Fake(start time.Time) *FakeClock    // Advance(d), Set(t)
func From(ctx context.Context) Clock     // from reqctx meta; falls back to System()
func WithContext(ctx context.Context, c Clock) context.Context // merged batch 1 (U01); reqctx.WithMeta calls it when Meta.Clock != nil (nil keeps the default, nested meta replaces)

package ids
func New() uuid.UUID                     // UUIDv7, monotonic within a process
func NewAt(t time.Time) uuid.UUID        // tests, timer events (IK T)
func Seeded(seed int64, clk clock.Clock) func() uuid.UUID // deterministic (testkit)
```
Batch 1 notes: `platform/ids` has no `iface.go` (the implementation file `ids.go` is the contract); `ForJob` chain ids use `ids.New()` (UUIDv7). `fracindex` keys are at most 64 characters (F08 8.2): `Between` and `BetweenN` **panic** on invalid input or when the result would exceed `MaxLen`; callers near exhaustion or with untrusted bounds use `TryBetween` / `TryBetweenN`, which return `fracindex.ErrTooLong` (the caller rebalances and retries).

#### `platform/reqctx`
```go
package reqctx

type MemberType string  // "internal" | "customer" | "guest"
type ActorType string   // "user","api_key","app","rule","loop","integration","sync","import","system","share_link"  (S9)

type Actor struct {
    WorkspaceID  uuid.UUID   // uuid.Nil only for instance-level and pre-tenant (public) requests
    UserID       uuid.UUID   // uuid.Nil when none (system timers, public endpoints)
    MemberType   MemberType  // workers and system actors are always "internal"
    ActorType    ActorType
    ActorID      uuid.UUID   // api key id, app user id, rule id, connector id ... per ActorType; = UserID for "user"
    OnBehalfOf   uuid.UUID   // OAuth actor authorization / rule run_as; uuid.Nil if none
    Credential   Credential  // Kind "session"|"api_key"|"oauth"|"app_user"|"share_link"|"none"; ID; Scopes []string ("read","write","admin"); TeamRestriction []uuid.UUID
    SessionID    uuid.UUID
    ViewAsID     uuid.UUID   // 01 view-as session; writes are blocked when set
    CustomerID   uuid.UUID   // member's customer org (01 workspace_members.customer_id); Nil if none
    OrganizationID uuid.UUID // cross-company mode
    IsInstanceAdmin bool     // instance realm session; never carries WorkspaceID
    Language     string      // BCP-47, from user prefs/Accept-Language
}
// There is NO epoch field on Actor. The authorization epoch pair is transaction state (see db.TxInfo below).
type Epochs struct{ Roles, Subject int64 } // app.set_context result: workspaces.roles_epoch, workspace_members.authz_epoch (01 3.1.2); zero = not loaded
func (a Actor) System(ws uuid.UUID) Actor   // ActorType system, MemberType internal, UserID Nil
func (a Actor) IsSystem() bool // batch 1 (U02): true only when ActorType is system AND UserID is nil; a scheduled or worker job running as a user (ForJob runAs) has UserID = OnBehalfOf = runAs and is not system. There is no `scheduler` actor_type (S9, the type stays system); OPEN (owner): whether scheduled jobs get their own origin mapping

type Origin struct{ Type string; RefID uuid.UUID; Client string } // events.md envelope enum: ui,api,mcp,cli,rule,loop,import,sync,git,chat,email,portal,scheduler,system,undo,macro,publish
type Meta struct {
    RequestID      string
    ChainID        uuid.UUID   // loop guard (events.md 1.6); fresh for root requests
    ChainDepth     int
    ChainRules     []uuid.UUID
    Origin         Origin
    Suppress       []string    // "notifications","rules","webhooks","sla","sync","analytics"
    IdempotencyKey string      // client header, "" if none
    IP, UserAgent  string
    Clock          clock.Clock
    Cost           *Cost       // request cost accumulator; `reqctx.Cost` is the type, `ratelimit.Cost` an alias (import cycle); mutex-guarded, zero value ready
}
func WithActor(ctx context.Context, a Actor) context.Context
func ActorFrom(ctx context.Context) (Actor, bool)
func MustActor(ctx context.Context) Actor   // panics only in tests; production returns system-less zero Actor and logs
func WithMeta(ctx context.Context, m *Meta) context.Context
func MetaFrom(ctx context.Context) *Meta   // never nil: returns a default meta with System clock
func ForJob(ws uuid.UUID, runAs uuid.UUID, origin Origin, parent *Meta) (Actor, *Meta) // workers: member_type internal, chain inherited (depth+1)
```

#### `platform/apperr` (error model, 12 section 7)
```go
package apperr
type Code string
const ( Unauthenticated Code = "unauthenticated"; Forbidden = "forbidden"; NotFound = "not_found"; ValidationFailed = "validation_failed"
  Conflict = "conflict"; GateFailed = "gate_failed"; RateLimited = "ratelimited"; CostExceeded = "cost_exceeded"
  EntitlementRequired = "entitlement_required"; Internal = "internal"
  // In code the constants carry the prefix Code (CodeForbidden, CodeNotFound, CodeConflict, CodeEntitlementRequired ...) because the bare names clash with the constructors below.
  // extra codes defined by data model files (all map to the 12 section 7 families):
  SettingLocked = "setting_locked"; SyncExpired = "sync_expired"; RequestInProgress = "request_in_progress"
  IdempotencyKeyReuse = "idempotency_key_reuse"; ReplayUnavailable = "replay_unavailable"; SettingDisabled = "setting_disabled"
  ServiceUnavailable = "service_unavailable"
  EscalationForbidden = "escalation_forbidden"   // 403, reused from F02 RULE-14 by F19 (D-02, batch 15)
  KeyAudienceMismatch = "key_audience_mismatch"   // 403, F28 RULE-28 (D-04)
  RegistrationDisabled = "registration_disabled"  // 404, DCR off (F28, D-16)
  KeyMintingDisabled = "key_minting_disabled"     // 403, create or rotate of keys, apps, secrets or webhooks through the API while the workspace policy is off (F19 RULE-25, conventions section 6)
  AccountBanned = "account_banned"                // 403, banned account (conventions section 15; ban payload flags stay with F25)
  // the code set stays open (Problem.code is an open string); AllCodes() lists every known code in stable order )

type FieldError struct{ Path, Message, Code, MessageKey string }
type GateInfo struct{ RuleID uuid.UUID; Message string; Missing []Missing }   // Missing{Field, Reason string}. OPEN (owner, M04): this shape conflicts with F06 4.3 and 12-api-conventions section 7 (`gates[]` with `transition`, `gate_id`, `gate_type`). Proposed, awaiting owner: F06 and the conventions win; an additive `GateFailure` builder emits the `gates[]` payload and `GateInfo`/`Gate` stay as the legacy single-gate form. Not decided; do not build F06 gate enforcement on `GateInfo`.
type Error struct {
    Code Code; Status int            // default status per code table below, overridable
    MessageKey string               // i18n key, e.g. "issue.error.not_found"
    Message string                  // English fallback; the writer localises via MessageKey + Params
    Params map[string]any
    Fields []FieldError
    Extensions map[string]any       // gate, feature, why (authz explain), current (conflict body), retry_after_s ...
    Retry time.Duration             // sets Retry-After
    Cause error                     // never serialised
}
func (e *Error) Error() string; func (e *Error) Unwrap() error
func New(code Code, msgKey string, params ...any) *Error
func Validation(fields ...FieldError) *Error
func NotFound(entity string) *Error                  // also used for "not visible" (404 not 403)
func Forbidden(d authz.Decision) *Error              // generic 403, never carries extensions.why (batch 1 review M02)
func ForbiddenExplained(d authz.Decision) *Error     // adds extensions.why; only the authz boundary (Authz.Require, U10) calls it after the actor passed authz.explain.self
func Conflict(current any) *Error                    // 409 with current object (expected_version mismatch)
func Gate(g GateInfo) *Error                         // 422 code gate_failed, extensions.gate = {rule_id, message, missing[]}
func EntitlementRequired(feature string) *Error      // code entitlement_required, Status = EntitlementStatusDefault (403); never reads config
func Wrap(err error) *Error                          // pgx/sqlstate/context errors -> codes (23505 -> conflict, 23503 -> validation_failed, 40001/40P01 retried before reaching here, 57014 -> 503 timeout, 42501 -> internal + alarm)
type Policy struct{ EntitlementStatus int }         // injected from instance config api.entitlement_status; zero value = default (403); no global state
func (p Policy) Render(e *Error, requestID string, lang string) (status int, body []byte) // application/problem+json; only Render may rewrite entitlement_required to 402
func Problem(e *Error, requestID string, lang string) (status int, body []byte) // = Policy{}.Render
// router.Deps{Problem apperr.Policy}: the problem writer (middleware 14) renders with this policy.
```
Default status table: `unauthenticated` 401, `forbidden` 403, `not_found` 404, `validation_failed` 400 (shape) or 422 (semantic, caller chooses), `conflict` 409, `request_in_progress` 409, `idempotency_key_reuse` 409, `setting_locked` 409, `gate_failed` 422, `ratelimited` 429, `cost_exceeded` 429, `entitlement_required` 403 by default (402 only through instance config `api.entitlement_status`; conventions X5 still open for owner confirmation), `sync_expired` 410, `replay_unavailable` 409, `escalation_forbidden` 403, `key_audience_mismatch` 403, `registration_disabled` 404, `service_unavailable` 503, `internal` 500. A collision of a client-supplied issue id with a row the caller cannot read answers a **generic `409 conflict` with no `extensions.current` and no object** (D-07). The `code` field is an open string in the contract: clients tolerate unknown codes. Problem body: `{type: "https://draqen.dev/errors/<code>", code, message, status, request_id, fields[], extensions{}}`; `X-Request-Id` on every response; stack traces and SQL never leave the process; 500 messages are generic and carry only `request_id`.

#### `platform/db`
```go
package db

type Mode string // "neon" (DEFAULT) | "rds" | "rds-proxy" | "pg"   (env DB_MODE; CDK context dbAccess)

type Config struct {
    Mode         Mode
    AppDSN       string  // role draqen_app (RLS enforced, NOBYPASSRLS), pooled endpoint for neon/rds-proxy
    SystemDSN    string  // role draqen_system (NOBYPASSRLS, NOINHERIT, column grants; round 3 DEC-1), workers/scheduler only; empty in `api`
    AuthDSN      string  // role draqen_auth, only for pre-tenant realm resolution; optional
    MigrateDSN   string  // DIRECT connection, owner role draqen_migrate, never pooled/proxied (ADR-011 5)
    PoolMax      int32   // default by runtime, see rules below
    PoolMin      int32   // 0 on Lambda
    ConnMaxLife  time.Duration // 5m
    ConnMaxIdle  time.Duration // 30s on Lambda, 5m on server
    StmtTimeout  time.Duration // 10s api, 14m worker-jobs (SET via connection param, not SET LOCAL)
    ConnectTimeout time.Duration // 5s on neon (cold wake), 3s otherwise
    WakeRetries    int           // neon: 3 retries, 200 ms base, full jitter, only for connect errors and SQLSTATE 57P03/08006 before the first statement ran
    AcquireTimeout time.Duration // 3s: waiting for a pool slot (the Neon pooler itself queues up to 120 s: never rely on it)
}

type Querier interface { // satisfied by pgx.Tx and *pgxpool.Pool; repos accept this, never *Pool
    Exec(ctx context.Context, sql string, args ...any) (pgconn.CommandTag, error)
    Query(ctx context.Context, sql string, args ...any) (pgx.Rows, error)
    QueryRow(ctx context.Context, sql string, args ...any) pgx.Row
    SendBatch(ctx context.Context, b *pgx.Batch) pgx.BatchResults
    CopyFrom(ctx context.Context, t pgx.Identifier, cols []string, src pgx.CopyFromSource) (int64, error)
}

type TxOptions struct {
    ReadOnly   bool
    Isolation  pgx.TxIsoLevel   // default ReadCommitted; Serializable only by explicit request
    Timeout    time.Duration    // tx wall clock (default 25s api, 14m jobs); cancels ctx
    System     bool             // run on SystemDSN pool as draqen_system WITHOUT tenant GUCs (relay, queue claim, sweeps)
    Retry      int              // retries on 40001/40P01, default 2 (read-write), 0 for System
    Workspace  uuid.UUID        // override actor workspace (system code entering a tenant)
}

type DB interface {
    // WithTx: begin; SELECT app.set_context($1,$2,$3,$4) from the actor in ctx (or opts.Workspace + system actor);
    // run fn; commit. fn may be re-run on serialization/deadlock failures: it must be free of external side effects
    // (use tx.OnCommit hooks). Panics roll back and re-panic.
    WithTx(ctx context.Context, opts TxOptions, fn func(ctx context.Context, tx Tx) error) error
    // Read: read-only tx on the app pool with GUCs; for GET handlers (no sync_id, no outbox).
    Read(ctx context.Context, fn func(ctx context.Context, q Querier) error) error
    Prober() Prober
    Close()
}
type Tx interface {
    Querier
    OnCommit(func(ctx context.Context))   // best-effort kicks (relay kick, SQS send); never for correctness
    Raw() pgx.Tx
}
type Prober interface { Probe(ctx context.Context) Status }  // Status{Mode, Reachable, LatencyMS, PoolIdle, PoolInUse, PoolMax, ServerVersion, MigrationHead map[string]string, Replica bool}
func Open(ctx context.Context, cfg Config, clk clock.Clock) (DB, error)
func FromEnv() (Config, error)
```
**Pool and mode rules (binding; `neon` is the default since Nov 20 2026, owner decision. Neon behaviour below is DOCUMENTED (V: neon.com, read Nov 20 2026) but UNMEASURED: no Neon project exists yet, so spike S4 Neon arm and S8 H14 are PENDING; the defaults are the safe choice and S4 may only tune them)**

| Rule | `neon` (default) | `rds` | `rds-proxy` | `pg` (container, any DSN) |
|---|---|---|---|---|
| DSN | Neon **pooled** host (`-pooler`, PgBouncer transaction mode), `sslmode=require`; direct host only for `MigrateDSN` and `LISTEN` holders (container) | instance endpoint, `sslmode=verify-full`, IAM auth optional | proxy endpoint, TLS | any DSN |
| pgx exec mode | `QueryExecModeCacheDescribe` (unnamed statements + cached descriptions); fallbacks `Exec`, `SimpleProtocol`; `CacheStatement` only if S4 proves it faster (the Neon pooler supports protocol-level prepared statements, `max_prepared_statements=1000`) | `QueryExecModeCacheStatement` | `QueryExecModeCacheDescribe` (avoids RDS Proxy pinning) | `CacheStatement` direct, `CacheDescribe` behind an external pooler |
| Session state | none allowed in any mode (no `SET`, no `RESET`, no `LISTEN`, no session advisory locks, no temp tables outside `ON COMMIT DROP`, no `WITH HOLD` cursors, no SQL `PREPARE`). Context and timeouts travel only via `set_config(..., true)` inside the tx (R22) | same | same | same (one code path) |
| `PoolMax` | Lambda `api` 2; `worker-events` 2; `worker-jobs` 2 (4 only if S4 shows no pool wait); container `server` 10; `worker` 5 | Lambda `api` 2; workers 2; jobs 4; container 20 / 10 | Lambda 2; container 20 | container 10 |
| `PoolMin` | 0 | 0 Lambda, 2 container | same | 2 container |
| Connection ceiling | Neon accepts 10,000 client connections; `default_pool_size` = 90 % of `max_connections` per role and database (112 at 0.25 CU, 225 at 0.5, 450 at 1). `api` reserved concurrency 40 x `PoolMax` 2 = 80 clients, and **server connections are borrowed only while a transaction runs**. CDK fails synth when `sum(concurrency x PoolMax)` over all roles exceeds 10,000 | CDK sets reserved concurrency so `concurrency x PoolMax <= 0.8 x max_connections` | proxy limit | n/a |
| `ConnMaxLife` / `ConnMaxIdle` (Lambda) | 5 min / 30 s (client-to-pooler connections are cheap) | same | same | 30 min / 5 min |
| Cold start and wake | pool created lazily on first query (`Open` never dials). First connect after scale-to-zero can take a few hundred ms (V): `ConnectTimeout` 5 s, `WakeRetries` 3 with 200 ms base and full jitter; the retry applies only before any statement of the request ran, never inside a transaction body; metric `db_wake_retries_total` | lazy, 3 s, 1 retry | same | same |
| Statement timeout | role default `ALTER ROLE draqen_app SET statement_timeout='10s'` **and** `set_config('statement_timeout','10000',true)` in `app.set_context` per transaction (api 10 s; `worker-jobs` role 14 min); `idle_in_transaction_session_timeout` 15 s and `lock_timeout` 3 s api / 30 s workers set the same way. **Never** a startup parameter or session `SET` (V: `statement_timeout` carries over between pooled clients) | connection parameter allowed | same | connection parameter |
| Idle handling | Lambda freeze/thaw: a connection older than `ConnMaxLife`, or idle for more than 60 s and failing `Ping`, is dropped and re-dialled; `Close()` in the shutdown hook | same | same | same |
| Retry | `WithTx` retries 40001/40P01 twice (read-write); plus one transparent retry of the **whole** transaction on `08006`, `08003`, `57P01`, `57P03`, `53300` and pooler `server closed` / `query_wait_timeout` errors, only if the tx had not committed (safe: `events.Unit` has no external effects before commit) | same minus pooler errors | same | same |
| Migrations | always `MigrateDSN` = Neon **direct** host, role `draqen_owner`; the session advisory lock is allowed there | direct | direct, not proxy | direct |
| LISTEN/NOTIFY | not available through the pooler (V); never used in Lambda; container mode opens one extra direct connection (keeps the compute awake) | allowed | n/a | allowed |

**DB roles (all modes; Neon specifics V):** `draqen_owner` (owns all objects, runs migrations; on Neon it is the project's creation role with `neon_superuser` and therefore BYPASSRLS: **never used by a request-serving Lambda**), `draqen_app` (`LOGIN NOBYPASSRLS NOSUPERUSER NOCREATEROLE`, RLS enforced, used by `api`), `draqen_system` (`LOGIN NOBYPASSRLS NOINHERIT`, column grants and explicit `TO draqen_system` policies for relay, claim, scheduler, partition upkeep and the audit sealer; absent from `api`; tenant work only after `SET LOCAL ROLE draqen_app` plus `app.set_context`, round 3 DEC-1; whether `SET LOCAL ROLE` works through the Neon pooler is U, S4 step 12 verifies, fallback in ADR-011 section 5), `draqen_worker` and `draqen_authn` (`LOGIN`, `data-model/01` 4.5), the NOLOGIN privileged-mode roles of 01 4.5, `draqen_reporting` (`LOGIN NOBYPASSRLS`, `SELECT` on schema `reporting` views only, F23), plus `draqen_auth`, `draqen_rollup`, `draqen_instance` as in F27 `0000_roles`. **On Neon every role except `draqen_owner` is created with SQL, never through the console, API or CLI** (those grant `neon_superuser` and BYPASSRLS, V). `db.AssertRoles` fails the cold start when any `draqen_*` role has `rolbypassrls` or `draqen_app` has `rolsuper` or membership in `neon_superuser`. Each role has its own pooler pool (Neon pools are per user and database, V).

Verify list for the Phase 0 spike (S4 Neon arm, PENDING the owner's Neon project; not blockers for coding): cold-wake p95, pooler overhead per transaction, `CacheDescribe` vs `Exec` vs `SimpleProtocol` vs `CacheStatement` latency and correctness through PgBouncer, GUC leak suite on a pool of 1, burst 500, `draqen_system` BYPASSRLS creation, `max_connections` under autoscaling; RDS arms: Proxy pinning with `CacheDescribe`, `max_connections` at `t4g.small`.

Role/pool matrix (never crossed): `api` Lambda = AppDSN only (+AuthDSN for `auth.resolve_realm`); `worker-*`, `scheduler` = AppDSN + SystemDSN; instance console = `draqen_instance` DSN via a separate `db.Open` in module `instance` (01/F25); `dq migrate` = MigrateDSN. A handler that needs a pool outside this matrix fails to compile (the constructor `db.Open` returns only the pools the runtime profile permits: `Profile{API, Worker, Scheduler, Migrate, Test}`).

```go
// db.TxInfo: put into the ctx handed to every WithTx/Read callback, from THAT transaction's own app.set_context result.
type TxInfo struct{ Workspace, User uuid.UUID; Epochs reqctx.Epochs /* zero for System txs and actors without membership */; Q Querier }
func WithTxInfo(ctx context.Context, ti TxInfo) context.Context   // called by the DB implementation after set_context, once per attempt (retries start afresh)
func TxInfoFrom(ctx context.Context) (TxInfo, bool)               // false outside a callback
// db.Config also carries Profile (api|worker|scheduler|migrate|test): Open builds only the pools the profile permits (api has no system pool). Zero-value fail-closed behaviour is an open owner question (not decided).
```
**Tenancy middleware (step 7) versus `set_context` (8.3):** the tenancy middleware resolves workspace and membership with its own tiny read transaction; the epoch pair it may see there is **not** propagated. Every `WithTx`/`Read` runs `app.set_context` as its first statement and reads its own pair into `db.TxInfo`, so a revocation committed between two transactions of one request is seen by the second (F00-U66 acceptance).

**As built (batch 3, U12):** `db.Participating` (`db/precommit.go`) is implemented by every Tx that can host a participant (the events `Unit`: one value per key, stored on the Tx itself, gone with it). `WithTx` runs the registered pre-commit hooks on **every attempt** before commit; a hook error aborts the commit. `events.Begin` and `events.From` register `Unit.Flush` there, so a handler that stages events cannot forget to flush: staged events are written in the same transaction or the commit fails. A Tx that does not implement `Participating` cannot host a Unit (refused). A retry gets a fresh Tx and a fresh Unit. Staging without flush is the bug class this removes (outbox rows were silently lost in review).

**As built (batch 4, U17):** `db/fence.go` adds `type TxFence func(ctx, tx Tx) error`, `WithTxFence(ctx, f)` and `WithoutTxFence(ctx)` (additive, one hook in `attempt`, owner to accept; `idempotency.FenceOf(store, claim)` builds the claim fence). A fence is a function that `WithTx` runs inside the transaction right after `app.set_context` and before the callback, on every attempt; an error aborts the attempt before any business write. It is skipped for read-only transactions and for System transactions. The idempotency middleware is its first user (claim fence, see `platform/idempotency`). Fence by construction: the guard is installed in the context, so a handler cannot forget it, and a stale owner cannot write.

**As built (batch 5, U55, `neonlint` and the Neon suites):** `tools/lint/neonlint` is a fail-closed lint (exit 2 when a source directory is missing or unreadable or zero Go files are scanned). It treats SQL as a sink: a non-constant string reaching an `Exec`, `Query`, `QueryRow` or queue sink of pgx, database/sql or the platform `db` (resolved by type, through interfaces and helper wrappers) is a finding; a `+` chain is accepted only when every run-time operand is a `strconv` integer, `pgx.Identifier.Sanitize()` or an `sqlb` `Builder.Arg`; using an execution method as a value (`e := d.Exec`) is a finding. SQL is scanned with a tokenizer that respects strings, E-strings, quoted identifiers, nested comments and dollar quotes, in Go, in `db/queries/**/*.sql` (other files there are findings) and in migrations; PL/pgSQL `EXECUTE` is followed. Flagged: session `SET` (also `SET SCHEMA`, quoted and dotted names, `ALTER ROLE|DATABASE|SYSTEM ... SET`), `set_config` whose `is_local` is not literally true, `RESET`, `LISTEN`, `NOTIFY`, `LOAD`, `WITH HOLD`, `TEMP TABLE` without `ON COMMIT DROP`, non-transaction advisory locks, Neon-only SQL (also quoted or mixed-case `neon` schema); `SET LOCAL`, `SET TRANSACTION` and `SET CONSTRAINTS` are allowed. A conservative shape gate (unknown statement head, unbalanced parentheses, dangling keyword, `FROM WHERE`-style pairs) refuses what it cannot classify; it is not a parser, so valid SQL with an unlisted head is refused; a parser dependency and a licence review are owner decisions, as are `pgx` `Prepare` (kept banned until the lint is mode-aware) and whether a statement-shaped constant such as `var m = "SET search_path = x"` is a finding wherever it appears (kept: yes). The pooler suite runs PgBouncer 1.22 (image pinned by digest, `MAX_PREPARED_STATEMENTS=1000` asserted on the running ini) against the testkit clone (real migrations, `draqen_app`, the `workspace_sync` `ws_isolation` policy) in four exec modes incl. `CacheStatement`, with `SET LOCAL statement_timeout`, tenant GUC isolation and a mutation test (`USING (true)`) that must fail; it sets the tenant GUC itself because **no merged migration creates `app.set_context`** (U58 does; the real `db.begin`, `set_context` and retry-counter test on a Neon branch is NOT DONE, follow-up U98). The opt-in smoke needs `DRAQEN_NEON_SMOKE=1`, `DRAQEN_SPIKES_OK=1`, `NEON_BRANCH=spikes` (a declaration, not proof), an endpoint id listed in `deploy/neon/spikes_endpoints.txt` (empty until the owner adds one), a pooled host `<ep>-pooler.<rest>` and a direct host `<ep>.<rest>` on one `.neon.tech` domain, a non-production-looking database and `sslmode` require or verify; every refusal is fixed text, errors are never wrapped (step plus a validated five-character SQLSTATE), and nothing was run live. Every dbtest helper shares one guard: `DRAQEN_TEST_REQUIRE_DOCKER=1` fails when Docker is missing, otherwise a loud SKIPPED line is printed (`testkit/dockerreq.Unavailable`). One additive edit outside the unit: `visibility/temp_join.go` line 73 builds the temp table name with `pgx.Identifier{name}.Sanitize()` (name `_vis_N`, behaviour unchanged; owner to accept).

**As built (batch 6, U58, PR #47 `41cc0fe`, three review rounds):** roles are cluster objects, so the script `deploy/sql/draqen_roles.sql` (run by a CREATEROLE bootstrap, never by the migration role; idempotent; it verifies an existing role and never alters it) creates the 11 DEC-1 roles with no password and fails closed on any membership outside the closed set (a `pg_*` predefined role, a superuser, a provider admin role, an outsider holding `draqen_definer`). The migration `20260101000500_roles_and_grants.sql` then needs only that the roles exist. It adds `ops.role_report(final)` and `ops.check_roles(final)` (attributes, every edge touching a draqen role with exact SET, INHERIT and ADMIN options, recursive membership, role-level settings, CREATE on schemas and the database, default ACLs, ownership; final mode also checks that definer functions are owned by `draqen_definer`, have a pinned `search_path` and no PUBLIC EXECUTE) and `app.set_context(ws, user, member_type, actor_type, view_as, is_admin)`, which validates its arguments, sets the GUCs transaction-locally and returns the epoch pair **(0, 0)**: the "not loaded" value of `reqctx.Epochs`, which authz and visibility never cache; real epochs come with F00-U66 (a test fails when `workspace_members` appears, forcing it). Only the migration principals (`draqen_migrate`, `draqen_owner`, the database setting `draqen.migration_roles`, and the CREATEROLE role running the script) may hold `draqen_definer`, SET-only; `db.AssertRoleGraph` runs the same audit at every process start, so a no-op migration run cannot hide an outsider (review R3-B01). A non-superuser CREATEROLE bootstrap works on stock PostgreSQL 16 after the creator's ADMIN-only edges are accepted for that principal; Neon behaviour is not measured. **Policies and functions:** restrictive `system_nil_only` policies keep the system role on NULL-workspace rows of `consumer_inbox` and the nil-UUID rows of `daily_job_runs` under every GUC state (permissive policies are ORed with the tenant policy, so only a RESTRICTIVE policy narrows them); `jobs` has system claim policies plus a restrictive nil-only INSERT; `outbox` allows a system INSERT of one type only (`workspace_id IS NULL AND type = 'system.outbox_lag_alert'`) and the system SELECT is limited to relay metadata columns (never `envelope`, `payload_ref`, `entity_*`, `idempotency_key`); instance-only definer functions `ops.system_job_payload(id, token)` and `ops.system_outbox_envelope(id, created_at)` (EXECUTE for `draqen_system` only); views `feature_flags_effective` and `instance_config_public` (owner `draqen_definer`, `security_barrier`, column-limited SELECT) answer U81 M01. Partitions get the grants of their parent (435 children compared) and no policy of their own (FORCE RLS). `migrationlint` refuses a later migration that creates a table, partition, function or procedure without an exact grant block, a `GRANT ... TO PUBLIC`, a function grant without `REVOKE ... FROM PUBLIC` on the exact signature, and `set_config` outside the pinned `app.set_context`. The full list of grants is in `data-model/01` 4.5 (as built). Permanent suites: `tests/roles` (catalogue, grant matrix, 26 unsafe-role mutations, attack surface, per-relation isolation: 97 relations, 71 refused, 26 zero foreign rows, 188 write attempts refused, 0 leaks). **U29 was not closed by U58:** the suite of PR #34 failed with about 130 findings on the real roles and none was a leak or a defect of the roles (fixture, seeding and allow-list classes); it merged on Dec 2 (see the U29 paragraph below). **Closed after this paragraph was written:** the tenant relay envelope loader and inbox claim (W1B6-4) and the `rate_limit_buckets` limiter interface (W1B6-3) by PR #51 (`8e544e5`, next paragraph). **Still open (proposals awaiting owner):** the usage flush role, further `system.*` alert allow-list entries, an `audit_payloads` redaction grant (no unit), authenticated tenant binding of the definer functions (batch 38a).

**As built (batch 6 follow-up, U58, PR #51 `8e544e5`, Dec 1 2026, four review rounds; owner-approved W1B6-3 and W1B6-4):** one expand migration `20260101000520_limiter_relay_grants.sql` (the merged `...000500` is untouched; 40 files, +1,947 and -201 lines). **Limiter (D3):** `draqen_system` loses every privilege on `rate_limit_buckets`; the limiter reaches one bucket at a time through `ops.limiter_merge_bucket(workspace, kind, id, dimension, cost, capacity, leak_per_s)` and `ops.limiter_read_bucket(workspace, kind, id, dimension)` (owner `draqen_definer`, EXECUTE for `draqen_system` only, no function lists or scans). The merge inserts the key with `ON CONFLICT DO NOTHING`, locks the row (up to 5 tries, then SQLSTATE 40001), only then reads the clock, never moves `updated_at` backward, refuses a key owned by another workspace (23505) and validates its arguments (22023); the primary key `(subject_kind, subject_id, dimension)` still has no workspace, so the bucket key question of U97 (U19 B10 against U81 M03) stays open. A policy `limiter_definer` and column grants (SELECT, INSERT of 8 columns, UPDATE of `level, capacity, leak_per_s, updated_at`) serve the definer. **Relay (D4):** the system role keeps marking (column UPDATE of `relayed_at, attempts, next_attempt_at`, rows of every workspace) and has no other UPDATE on `outbox`; `draqen_app` keeps INSERT on `outbox` and has nothing on `consumer_inbox`. The tenant envelope is read through `ops.read_outbox_envelope(id, created_at)` (envelope and topics of the row whose workspace equals `app.workspace_id`, no context gives 42501) and the idempotent inbox claim is `ops.claim_consumer_inbox(consumer, event_id)` (transaction advisory lock on the pair, insert only when no claim of the last 24 hours exists for the context workspace, READ COMMITTED required: 25000). Both are bound to the `app.workspace_id` setting, which is a bug guard and **not an authentication boundary** (01 3.0.1): they are exactly as strong as `ws_isolation` of any tenant table (test `TestForgedContextIsNoStrongerThanWsIsolation`); authenticated tenant binding (for example a signed per-connection context) is a proposal awaiting owner. The definer reads `outbox` and `consumer_inbox` (and their 34 bootstrap partitions each) through column grants and the policy `definer_tenant_envelope`. **Contract (`relay_contract*.go`):** `RelayContract` now pins owner, exact EXECUTE set, `search_path`, an md5 of the normalised body and the policy expressions; the outbox INSERT pin must be a RESTRICTIVE policy exactly FOR INSERT and no restrictive SELECT, UPDATE, DELETE or ALL policy may apply to the system role on `outbox` (it would hide tenant rows and the relay would report an empty queue; `Run` and `Sweep` refuse admission with `ErrRoleContract`); an omitted USING or WITH CHECK is never read as a pin; partitions: instead of "no direct grant" the contract requires FORCE RLS and no policy of their own (a child reaches no row), with grant parity kept (U29 M08); `NewTxPublisher` accepts exactly `*queue.PG` (`ErrQueueNotTransactional` for wrappers, other queues and nil). `roles_conform_test.go` now reports 0 violations (was 7) and the test-only `contractFixture` is deleted. **Delivery of tenant events is at least once with dedupe, not atomic:** the publisher declares `ModeDeduped`; the tenant job rows are committed by `draqen_app` before the system role marks the rows; a `/* relay-fence */` re-check on the system transaction runs immediately before the tenant commit; the residual window (a failure between that check and the commit publishes without the lock) is absorbed by the queue dedupe key or the 24 hour inbox on the next relay pass (`internal/platform/events/ROLES-GRANTS.md`). **Evidence in the PR:** 10 new tests failed on the unmodified head and pass after; 16 interface mutations (`TestInterfaceMutationsAreCaught`) and 14 or more role-contract mutations are each refused. **Exemptions and leftovers (all ride U97 or a later unit):** the `system_buckets` policy `TO draqen_system` on `rate_limit_buckets` stays in the catalogue because `migrationlint` refuses `DROP POLICY` and `ALTER POLICY` in an expand file; it is inert (a policy grants nothing without a table privilege) and a later contract migration drops it; migrations 500 and 520 name the bootstrap partitions, so on a database whose retention dropped one, 520 fails closed with 42P01 and applies nothing (recreate the empty partition first, with FORCE RLS, no policy and the parent's grants; U67 must do both for every new partition and the U59 lint should assert it); `ops.read_outbox_envelope` also returns `topics`; one timing flake seen once under `-race -p 2` in `queue.TestInfrastructureLoadFailureCondemnsNoRow` (code untouched; rerun passed; a count is not recorded, UNVERIFIED). Decision D2 (role graph after a no-op migration, stock PostgreSQL 16 CREATEROLE path) was verified with no defect found (`tests/roles/d2_dbtest_test.go`; managed-service behaviour stays UNVERIFIED).

**As built (batch 6 follow-up, U29, PR #34 `b093f51`, Dec 2 2026, five review rounds, 42 files, +3,206):** `internal/platform/testkit/security/` (about 40 `_test.go` files, build tag `dbtest`, connected as plain `draqen_app` on a testkit clone with the real migrations and roles), not the four file names of the original row. What it asserts: every relation with a `workspace_id` (partitions included) is ENABLE and FORCE RLS with a USING and WITH CHECK on `app.workspace_id`; **role-aware policy pins** (a policy `TO draqen_system` or `TO draqen_definer` is reviewed by role and fails closed; only policies that apply to `draqen_app` must test the GUC; a restrictive policy is read as such); every fixture row is first verified as owner-visible before a behavioural attack counts; own-row UPDATE and DELETE controls prove the probes execute while foreign rows stay untouched; read, update, delete, insert, TRUNCATE and COPY attacks; GUC no-leak across transactions and pooled connections; `audit_log` append-only; `TestIDORMatrix` on sample tables (a foreign id is indistinguishable from an absent id); default-denied partitions refuse every row operation. **Seeding:** each table seeds through the app role, through a named definer function (`audit.write`, `ops.next_sync_id`, `ops.claim_consumer_inbox`) or as the owner for system-only tables (`seedplan_test.go`, 10 tables); there are no tolerated seed failures and no unapproved skip list, and a one-row table (`workspace_plans`) models only its valid layout. **Exemptions and allow-lists** (`allow_test.go`, `approvals_test.go`, CODEOWNERS guards `allow_test.go`, `approvals_test.go`, `inventory_test.go`, `rolepolicy_test.go`, `seedplan_test.go`): 10 exempt relations (`outbox_relay_state`, `partition_registry`, `platform.schema_migrations`, `platform.app_releases`, the registries `feature_registry`, `plans`, `plan_entitlements`, `job_kinds`, `instance_config` and `licenses`), the 9 pinned definer functions of `data-model/01` 3.0.3 (owner, EXECUTE grantees and `search_path` pinned) and the two views as `definerAllow` and `viewAllow`; **every approval carries an owner, a reason, a hard expiry (2027-06-30, or 2027-03-31 for the U97 rows) and a removal test that fails the run once the reason no longer holds**; an unlisted or stale entry fails the suite (W1B6-5). **U97 marker:** the `rate_limit_buckets` seed-plan exemption and the inert `system_buckets` policy exemption end when F00-U97 creates the file `internal/platform/ratelimit/.u97-pgstore-landed` (an acceptance criterion of U97); once the file exists the suite fails until both exemptions are removed (a similarly named type or SQL string is never evidence; an unreadable marker fails closed; tests `TestU97PredicateIsFalseNowAndFlipsOnAFixture`, `TestEventApprovalsFailTheRun`). **Numbers printed by the run (PR body, local):** 108 relations, 98 tenant relations, 10 exemptions; 13 tables attacked with confirmed rows and 4 privilege-denial-only tables; 196 seed attempts (115 successful owner-confirmed fixture rows, 81 expected direct default-partition refusals); read, update, delete, insert and truncate probes on 27, 4, 3, 7 and 98 tables; baseline on the rebased old head 136 findings in 15 top-level failures, final 0; the security suite takes about 313 s (before the last proof 251 s of mutation work; an earlier 367 s was reduced). **CI:** the `dbtest` job timeout went from 30 to 45 minutes and `make test-db` from 20 to 35 minutes. **Not done:** the U29 row names no partition attach and detach test (none found in the suite, UNVERIFIED beyond a search; it belongs with U67), and which of the 17 table decisions of `U29-TABLE-DECISIONS.md` the owner approved before the merge is UNVERIFIED (batch 38a).

#### `platform/pgtx` (sync id, helpers every module uses)
```go
package syncid   // alias import name "sync" is forbidden (collides with stdlib); sibling docs' `sync.Allocate` = syncid.NextSyncID
func NextSyncID(ctx context.Context, tx db.Tx, n int) (last int64, err error) // calls ops.next_sync_id(n); ws is read from the GUC app.workspace_id, never passed (06 9.5, 01 4.5); returns LAST id of the range; n=1 -> the sync_id; bulk chunk -> one call per chunk; only events.Unit.Seal may call it (lock-order lint, U62)
```

**As built (batch 5, U62, `lockorderlint`):** `NextSyncID(ctx, tx, n)` and `MaxRange` already existed in U12 (`syncid/allocate.go`); U62 added the lint and `syncid/order.go`, which exports only `Class`, `Step`, `String` and `Violates` (the contract U63 and U64 need; `Classify` and `AllowedAfterSync` live in the lint). Semantics of `tools/lint/lockorderlint`: statements of one transaction are classified into the DEC-2 steps by a real SQL tokenizer (quoted names, `audit . write`, `authz_version`, `audit_chain_heads`); `Violates` rejects a descending step, config statements against steps 3 and 4, consumer statements against steps 3 to 8, and private statements after step 8; after the sync-id allocation only inserts into history, outbox and change_log are allowed, reads and unknown SQL are `after-sync`, and statements it cannot classify (`LOCK`, `CALL`, `DO`) are refused; a second allocation or an allocation in a per-row loop is `second-allocation`. Calls resolve by go/types: an interface call resolves to every module implementer, a call it cannot resolve that receives an event unit is a finding anywhere, deferred calls run last-in first-out per exit path (every distinct stack is kept at a join), a deferred `recover()` turns a panic into a normal exit, and recursion is re-walked until the summary is stable. **It fails closed:** every type error is kept; a package that does not type-check, an unresolvable import, a file that no build configuration compiles or a call chain deeper than 24 is an `unanalysed` finding (exit 1) unless a reviewed row in `tools/lint/lockorderlint/unanalysed.allow` (kind, name, reason; an empty reason is an error, a stale row is a finding) acknowledges it; files are selected per build configuration with `go/build` (all subsets of the repository's tags `dbtest`, `eventcat`, `race`, more than six is an error, plus every other platform a file name or constraint names) and the output states the counts (107 packages, 387 files, 496 functions, 2 distinct configurations, 1 unanalysed and acknowledged at the time). Two rows are acknowledged because the generated `internal/gen/eventcat` is not committed (`[eventcat]` and, since U14, `[dbtest+eventcat]`); remove them when CI analyses the generated code (follow-up U99). Residuals: one transaction per function, a `*pgx.Batch` passed to an opaque function value, non-constant SQL before the allocation, and the sorted order of multi-row locks (not statically provable; documented in `main.go`). The negative test that `draqen_app` has no EXECUTE on `ops.next_sync_id` exists (42501); the positive end-to-end test with the app role waits for U58. Open (proposals awaiting owner): Go `MaxRange` 1<<20 against the SQL limit 100,000 (U80 M02; recommend Go = 100,000, as U80), and whether `Class`, `Step`, `String`, `Violates` stay exported or move internal (U62 M06).

#### `platform/authz` (ADR-008, 01 4.2)
```go
package authz

type Scope struct {                      // resource coordinates for Can; zero fields are "not applicable"
    TeamID, ProjectID, IssueTypeID, CustomerID uuid.UUID
    LabelIDs   []uuid.UUID
    Transition *struct{ From, To uuid.UUID }
    FieldKey   string
    Attrs      Attrs                     // for conditions: CreatorID, ReporterID, AssigneeIDs []uuid.UUID, StatusCategory string, CustomerID
}
type Decision struct {
    Allow   bool
    Reason  string                       // "ok","user_suspended","entitlement_required","member_type_ceiling","credential_scope","explicit_deny","no_grant","setting_disabled","workspace_inactive","view_as_write_blocked"
    Matched []Match                      // assignment id, role id, cell id, scope chain, source (for explain)
    Feature string                       // set when Reason == entitlement_required
    Setting string                       // set when Reason == setting_disabled
}
type Authorizer interface {
    Can(ctx context.Context, actor reqctx.Actor, atom string, res Scope) (Decision, error)
    // Require = Can + convert deny to *apperr.Error (404 when hide==true, else 403 with extensions.why if actor holds authz.explain.self)
    Require(ctx context.Context, actor reqctx.Actor, atom string, res Scope, hide bool) error
    Plan(ctx context.Context, actor reqctx.Actor, atom string) (Plan, error)    // memoised per (ws,user,roles_epoch,authz_epoch,atom)
    Explain(ctx context.Context, target reqctx.Actor, atom string, res Scope) (Explanation, error)
    Invalidate(ws uuid.UUID)             // drops every entry of ws (roles_epoch bump events)
    InvalidateActor(ws, user uuid.UUID)  // drops the entries of one member (authz_epoch bump events)
}
// Every Authorizer method validates against the epoch pair of the transaction in ctx (db.TxInfoFrom): a cache entry is served only when its pair equals it.
// Outside a tenant transaction (no TxInfo) a non-system actor gets authz.ErrNoTxContext (fail closed). An actor other than the one set_context ran for
// (Explain target, on_behalf_of) has its pair read with SnapshotLoader.Epochs through TxInfo.Q, in the same transaction.
// Plan: Trivial, Clauses and Terms. Terms() is the read-only L3 term list for visibility.LayerProvider, added by U10 (batch 3, proposal awaiting owner).
// Term{Kind (in|is|all|none), Col (LogicalCol), IDs, Negated, Group, Strs}: terms of one Group are ANDed (one grant cell: scope AND condition);
// L3 = NOT (OR of the negated groups) AND (OR of the other groups). LogicalCol: team_id, project_id, customer_id, created_by_id, assignee, visibility,
// security_level_id plus the additive issue_type_id, label_id, status_category. U11 may extend Term additively.
// Fail closed (as built): an atom whose registry row lacks member types or a valid api_scope (or a Registry that is not an authz.Catalog) is DENIED. permcat now emits the authz.Catalog adapter (U82, merged batch 4):
// api_scope is DERIVED and fails closed (security-audited non-read, instance, sensitive verbs override/publish/approve/lock/raise/import_export and unknown actions are admin; only the reviewed scopeOverride table lowers a scope),
// is_protected follows the protected list plus an override file, the instance flag must equal 'scopes include instance', a required gate (rule.manage.team -> rules.leads_can_manage) must be present or generation fails.
// GAP (B02, proposal awaiting owner): AtomInfo has no conditional gate or Owner exception, so security.level.override has no gate in the engine (follow-up U90). The plan cache entry lives min(60 s, earliest membership or assignment expiry)
// and re-checks the entitlement on every hit; view-as plans are never cached; credential and share expiry cannot bound it until reqctx.Credential has ExpiresAt (U83).
type Plan interface { // compiled L3 plus context needed by layers
    Trivial() (allowAll bool, denyAll bool)
    Clauses() int
    Terms() []Term
}
func New(deps Deps) Authorizer   // Deps: SnapshotLoader, Entitlements, Settings, Clock, Registry (generated permcat)

// identity (01) implements:
type SnapshotLoader interface {
    Workspace(ctx context.Context, q db.Querier, ws uuid.UUID) (*WorkspaceSnapshot, error)             // roles+cells+teams+closure+closed-field sets; key (ws, roles_epoch); WorkspaceSnapshot{WorkspaceID, RolesEpoch}
    Actor(ctx context.Context, q db.Querier, ws, user uuid.UUID) (*ActorSnapshot, error)               // assignments, groups, team memberships, role ids, status, expires_at
    Epochs(ctx context.Context, q db.Querier, ws, user uuid.UUID) (reqctx.Epochs, error)              // workspace row + member row in one query; used for other members and System txs (a request's own pair comes from db.TxInfo); ActorSnapshot carries Epochs
}
```
Resolution implements 01 4.2 steps 1-12 exactly (gate, entitlement, setting gate, member-type ceiling, baseline `me.*`, credential layer incl. view-as intersection, assignments, scope match, deny wins, allow, open-by-default families incl. `workflow_transition_acl`, otherwise deny, protected atoms). Cache: process-local, workspace snapshot keyed `(ws, roles_epoch)`, actor snapshot keyed `(ws, user, roles_epoch, authz_epoch)`, TTL 60 s hard cap, pair read per transaction from `app.set_context` (no extra round trip). Every denied check of an atom with audit level `security` writes `audit_log` (`outcome='denied'`) through `events.Unit.AuditOnly` in a separate short transaction.

#### `platform/visibility` (01 4.4 composition)
```go
package sqlb // platform/sqlb: collects positional args so independent layers never collide on $n
type Builder struct{ /* args []any */ }
func (b *Builder) Arg(v any) string          // appends, returns "$n"
func (b *Builder) Args() []any
type Fragment interface { Write(b *Builder) string }     // returns SQL text using b.Arg; empty string means TRUE (layer omitted)
func And(fs ...Fragment) Fragment            // skips empties; wraps each in parentheses
func Bind(f Fragment, start int) (sql string, args []any) // helper for callers that already hold args: renumbers from $start
```

```go
package visibility
type Entity string  // "issue","comment","project","customer","document","notification", ...
type Request struct {
    Actor  reqctx.Actor
    Atom   string           // governing read atom: issue.read, comment.read, project.read ...
    Entity Entity
    Alias  string           // SQL alias of the entity table, e.g. "i"
    Mode   Mode             // List | Get | Count | Search | Export | FanOut
    AdminConsole bool       // team-privacy bypass only for admin pickers, never issue lists
    PinTeam uuid.UUID       // additive (batch 4, U11): the team the caller's filter pins; the composer proves it visible or answers FALSE
}
// Layer = one ANDed term, in this fixed order. Providers register at boot (modules/layers_register.go).
type Layer string
const ( L1Teams Layer = "l1_teams"; L1bSecurity Layer = "l1b_security"; L1cOrg Layer = "l1c_org"; L2MemberType Layer = "l2_member_type"; L3Permission Layer = "l3_permission" )
type LayerProvider interface {
    Layer() Layer
    Entities() []Entity
    Fragment(ctx context.Context, q db.Querier, req Request, snap *authz.ActorSnapshot) (sqlb.Fragment, Meta, error) // Meta{ViaOverrideColumn string; Trivial bool}
}
type Composer interface {
    Compose(ctx context.Context, q db.Querier, req Request) (Composed, error)
}
type Composed struct {
    Where    sqlb.Fragment       // workspace_id = ws AND deleted_at IS NULL (per entity) AND layers...; callers add only their own filters
    DenyAll  bool                // L3 plan is FALSE: handler returns an empty page without querying
    OverrideCol string           // SQL boolean expr alias for `via_override` (L1b), "" when not applicable
    HiddenCount func(b *sqlb.Builder) string // negated L1b, for dashboards {visible, hidden_count} (04)
}
func NewComposer(a authz.Authorizer, providers ...LayerProvider) Composer
func NewComposerWith(a authz.Authorizer, o Options, providers ...LayerProvider) Composer // additive (batch 4): Options{Snapshots authz.SnapshotLoader; Clock clock.Clock; Registry *Registry}
// canonical providers shipped in F00: L1Teams, L1cOrg, L2MemberType (issue + comment + attachment + worklog variants), L3Permission (all entities).
// externally supplied: L1bSecurity (module security, S1/02), customer filter plugged into L2MemberType via CustomerFilter interface (05):
type CustomerFilter interface { Fragment(ctx context.Context, q db.Querier, customerID uuid.UUID, alias string) (sqlb.Fragment, error) }
```
Composition contract (normative, 01 4.4): `WHERE alias.workspace_id=$ws AND alias.deleted_at IS NULL AND <L1> AND <L1b> AND <L1c> AND <L2> AND <L3>`; each layer returns empty string when trivially true (Owner/Admin/Developer common case); the L3 clause counts are capped (>24 clauses or any `ANY(set)` > 500 ids degrades to a temp-table join `_vis ON COMMIT DROP`, built through `db.Tx` only); no OFFSET, no volatile functions; single-resource GET appends `AND id=$n` and answers **404** when absent; counts, aggregates, search candidates and exports use the same `Composed`. `$level_override` of L1b is computed from `Can(security.level.override)` plus setting `security.admins_see_all`, and `via_override` rows are audited by the caller through `events.Unit.AuditOnly` (`security.override_used`, **one row per issue admitted only through the override** as built in batch 4 (S1): helper `visibility.OverrideAuditor.Record(ctx, actor, level, issue)`, no 5-minute memory; proposal awaiting owner, the earlier text and D-identity-15 said one row per (actor, level, 5 min)).

Conformance: the lint `visibilitylint` (U22) fails CI when a list/get/count/search SQL in `internal/**/repo_*.go` reads an entity registered with a visibility atom (`x-visibility` registry file `internal/platform/visibility/entities.yaml`, format `version: 1`, `entities: [{entity, atom, tables}]`; U11 owns the file, U25 treats a present but empty one as an error) without calling `Composer.Compose` in the same function.

**As built (batch 4, U11):** fail closed throughout. L2 resolves the hide label for guests too (no source row is an error); `Compose` for a view-as actor keeps the **admin** context (admin team set on every target type, L1b and L1c also run for the admin, a non-staff admin is refused); the deny side of `own_only` is three-valued and a NULL `status_category_in` column is never shown (`Compose` and `authz.Can` agree on 7 rows x `own_only`); `comment.read.external` and `comment.read.internal` compose AND the parent `issue.read` predicate (alias `pi`) over `comments.visibility = 'external'` and `author_id`; the override exists only for ActorType user with a session credential, never for view-as, run-as or any machine credential (whether a human's personal API key may hold it is an owner decision); above 24 clauses or 500 ids without a `db.Tx` the answer is `ErrNoTemp`, never an inline fallback. `OverrideAuditor` signature: `NewOverrideAuditor(sink)`, `Record(ctx, actor, level, issue) error` with `OverrideSink func(ctx, actor, level, issue) error`; the sink must write in the caller's transaction and a failed record means the row must not be returned; `OverrideWindow` is removed. OPEN (proposals awaiting owner): owner flag in `ActorSnapshot` (U92), the 0.003 ms budget (measured Compose about 7 us), the U10 `Terms()` same-customer over-hide (U93), the independent oracle and 1M seed (U57).

#### `platform/router` (generated table)
```go
package router

type AuthMode string // "bearer" (default), "public", "signed" (HMAC/Bearer secret edge endpoints), "instance" (instance realm only)
type Route struct {
    Method, Pattern  string          // "GET", "/v1/issues/{id}"
    OperationID      string
    Module           string          // x-module, owning internal/<module>
    Auth             AuthMode        // x-auth
    Permissions      []string        // x-permissions (atoms checked by the handler or generic prelude; documentation + lint + explorer)
    Entitlement      string          // x-entitlement ("" none)
    Cost             CostSpec        // x-cost
    Idempotent       bool            // x-idempotent: bool or `claim-only` (reveal-once operations: the key still claims, the response is never stored; Meta.IdempotentClaimOnly). Absent: true for POST/PATCH, false otherwise; explicit false wins
    BodyLimit        int64           // x-body-limit bytes, default 1 MiB (uploads excluded: files use presign)
    TimeoutMS        int             // x-timeout-ms, default 25000
    Pin              string          // x-pin: pin to its own function ("" = api)
    RequestSchema, ResponseSchemas   string // generated refs for validation. ResponseSchemas format (frozen as a string): `status:Schema[|Schema]` entries joined by `,`, `inline` for inline schemas, external refs verbatim, local response `$ref`s resolved; an unresolvable `$ref` is an error. A structured encoding is for U08/U27 if needed
}
type CostSpec struct{ Base float64; PerItem float64; ItemParam string; Includes map[string]int } // 12 section 8 cost model
var Routes []Route                    // internal/gen/routes_gen.go (generated, never edited)

type Handler func(ctx context.Context, r *Request) (*Response, error)
type Request struct {
    *http.Request
    Route  *Route
    Params map[string]string          // path params, already unescaped
    Query  url.Values
    Actor  reqctx.Actor
    Meta   *reqctx.Meta
}
func (r *Request) Bind(v any) error                // JSON body -> v, strict (DisallowUnknownFields), size-capped, returns *apperr.Error validation_failed
func (r *Request) Page() (Pagination, error)      // first/after/order_by/count; first default 50, max 250; FORWARD ONLY at launch (12 section 4): `last` and `before` are rejected with validation_failed; Pagination{First *int; After, OrderBy string; Count bool}
func (r *Request) ExpectedVersion() (*int, error)  // body field expected_version
type Response struct{ Status int; Body any; Headers http.Header; Raw []byte; ContentType string; Stream func(io.Writer) error }
func JSON(status int, v any) *Response
func Created(v any) *Response; func NoContent() *Response; func Accepted(v any) *Response

type Registry interface {
    Handle(operationID string, h Handler)           // module registers in its Register(r) func; duplicate or unknown id panics at boot
    Mount(mux Mux)                                  // verifies that every Route has exactly one Handler (except routes pinned elsewhere) -> boot error listing missing ones
}
type Middleware func(Handler) Handler
func Chain(cfg Deps) []Middleware                   // fixed order below
```
Middleware chain (fixed, one file each in `internal/platform/router/mw_*.go`): (1) `recover` (panic -> 500 problem, metric), (2) `requestid` (accept `X-Request-Id` <= 64 chars `[A-Za-z0-9_.-]`, else generate), (3) `obs` (log, metric, trace span, `observability.level`), (4) `bodycap` (413 `validation_failed` above `BodyLimit`), (5) `cors` (strict per-workspace origin allow-list from branding/custom domain + instance default; `Vary: Origin`; no cookies, ever), (6) `auth` (`identity.Authenticator`; `public` routes skip), (7) `tenancy` (2.2 below), (8) `ratelimit.pre` (requests bucket + cost estimate), (9) `entitlement` (route `x-entitlement`), (10) `idempotency` (begin/replay), (11) `validate` (kin-openapi request validation, lazily compiled per route), (12) handler, (13) `ratelimit.post` + headers (`X-RateLimit-*`, `X-Complexity`), (14) `problem` writer. Handlers call `authz.Require` themselves (12 section 12: every handler calls `authz.Can`); the lint `authzlint` rule `handler-no-authz` fails a `handler_*.go` that has no non-dropped `Require` or `Can` call and no `//authz:public <reason>` marker (a comment that mentions `Require` does not count).

**As built (batch 3, U09):** `Deps.Middleware` is an additive `[]Middleware` holding positions 6 to 13 (auth, tenancy, ratelimit, entitlement, idempotency, validate), outermost first, run between `cors` and the `problem` writer (proposal awaiting owner). `guardMW` follows it and denies (401, logged) any bearer or instance route without the unexported proofs that `AuthMW` and `TenancyMW` leave in the context, and a signed route without a passed verifier, so **a boot that omits or mis-orders auth or tenancy cannot open a route**; every boot wires both and a nil or typed-nil Authenticator or WorkspaceResolver is a boot error. U17 (idempotency), U19 (rate limit, entitlement) and the validate step append to the same slice.

**As built (batch 6, U87, PR #40 `55d8633`):** idempotency wiring is a construction concern of the registry, not a separate check: `Deps.Idempotency *IdempotencyConfig{Store, Options}`; `NewRegistry` returns an error when a served `Idempotent` route exists and the config is nil, when an operation has no mode, when `ClaimOnly` conflicts with a body-storing mode, for an idempotent GET or DELETE, a stale `Routes` entry or a `RequireKey` route that is not `Idempotent`. The registry installs `IdempotencyMW` itself (after `Deps.Middleware`, before `guardMW`), snapshots the options, and `guardMW` answers 500 for a POST, PATCH or PUT `Idempotent` route that reaches the handler without the middleware's proof. `ClaimOnly` operations never store a body (reveal-once). Open (proposals awaiting owner): derive the mode from generated `Meta.WriteEnvelope` at U23 wiring, the contract list of operations that require a key, and a database prerequisites check with no owner unit.

#### `platform/tenancy`
```go
package tenancy
// identity.Principal, identity.Workspace, identity.Membership are declared by F00-U00 in internal/identity/ports.go (F02 extends them by fields only); do not implement Middleware inside package identity (import cycle): use a separate adapter package.
type Resolution struct{ Workspace identity.Workspace; Member identity.Membership }
type Middleware interface { Resolve(ctx context.Context, p identity.Principal, hdr string) (Resolution, error) }
```
Rules: workspace = `X-Draqen-Workspace` (slug|uuid) else the token's active workspace else `400 validation_failed (workspace_required)`; token workspace and header must agree for API keys/OAuth (mismatch `403 forbidden`, `extensions.reason=workspace_mismatch`); membership must be `active` and unexpired; workspace `status='active'` (suspended: `403 forbidden` reason `workspace_suspended`, `GET /v1/health` and billing read paths excepted via `x-auth`; `deleted`, `pending_deletion` or unknown status: `403 forbidden` reason `workspace_inactive`, no exception, as built by U09 and awaiting owner approval of the reason); instance routes (`x-auth: instance`) require the instance realm and carry **no** workspace; `app.set_context` runs as the first statement of every `WithTx` (a unit test fails the build if a repo method runs on a pool without a tx); RLS has no `missing_ok`, so forgetting context raises (fail closed).

#### `platform/events` (the one-transaction emit helper)
```go
package events

type Event struct {
    Type     string                 // catalogue name; validated against gen/eventcat at runtime (error in prod, panic in tests)
    Entity   EntityRef              // {Type string; ID uuid.UUID; Key string; Version *int}
    Scope    Scope                  // {TeamID, ProjectID, IssueID, CustomerID, UserID uuid.UUID} routing hints
    Payload  any                    // marshalled once; > 16 KB text truncated, > 200 KB spills to S3 payload_ref
    UpdatedFrom map[string]any
    Visibility string               // "internal" | "customer" (default from eventcat)
    Audience  Audience              // computed by the emitter from the entity snapshot (events.md section 2)
    InternalFields []string         // JSON pointers dropped from customer projections
    Suppress []string               // merged with Meta.Suppress
    IdempotencyKey string           // required by catalogue IK code; helper constructors build it
    OccurredAt time.Time            // zero -> clock.From(ctx).Now(); timer events pass the due time (IK T)
    // History sinks (all optional, executed in this transaction):
    Issue  *IssueEventRow           // inserts issue_events (module issues owns the row builder); sync_id and seq filled in
    Audit  *AuditRow                // inserts via audit.write() (hash chain); required when eventcat marks the type AU
    Change *ChangeSpec              // change_log row: {EntityType ("Issue","Comment","Config","Authz",...), Action create|update|remove, Channels []string}
}
type Unit struct{ /* opaque */ }
// Begin starts the emission unit of this transaction. STAGED protocol (DEC-2, 02 3.1 lock order steps 6 and 8): Emit and AuditOnly stage and write
// audit.write at once (step 6), they never allocate a sync_id; Seal (step 8) allocates the one sync_id via syncid.NextSyncID as the last locking statement,
// then inserts the buffered history, outbox and change_log rows (only inserts may follow). One Unit per transaction; a bulk path (one chunk per tx) begins one Unit per chunk.
func Begin(ctx context.Context, tx db.Tx, opts UnitOpts) *Unit     // UnitOpts{Workspace uuid.UUID (default actor's); ChangeGroupID uuid.UUID (default new)}; keyed fields only; NO Bulk
type Emitter interface {                                            // *Unit implements it; testkit has an ordered fake
    Emit(ctx context.Context, ev Event) error                       // stage: validate, audit.write now, buffer history/outbox/change_log rows; ErrSealed after Seal
    AuditOnly(ctx context.Context, a AuditRow) error               // no sync_id (denied checks, reads); ErrSealed after Seal
    Seal(ctx context.Context) (syncID int64, err error)             // idempotent: later calls return the same id
    SyncID() (syncID int64, sealed bool)                            // returned to clients as last_sync_id once sealed
    ChangeGroupID() uuid.UUID
    Flush(ctx context.Context) error                                // called by the db.WithTx wrapper: Seal when something was staged and not yet sealed, else no-op
}
var ErrSealed error
// constructors for the IK codes of events.md section 1.5: IKVersion(entityID, version), IKSync(syncID, seq), IKExternal(source, id), IKTimer(due time.Time, name), IKAudit(...)

// Relay and consumers
type Relay interface { Run(ctx context.Context) error; Sweep(ctx context.Context, olderThan time.Duration) (int, error); Kick() }
type Consumer interface { Name() string; Queue() string; Handle(ctx context.Context, env Envelope) error } // Envelope = events.md section 2
func Register(c Consumer)                                            // worker boot loads all registered consumers for the queues it serves
func Inbox(ctx context.Context, tx db.Tx, consumer string, eventID uuid.UUID) (first bool, err error) // consumer_inbox claim (9.7)
```

**As built (batch 4, U40 and U80):** `EmitDetached` is best effort and its dedupe is **per process**. State is a bounded set keyed by `tenantcache.Key(ws, "events.dedupe", type, ik)` behind an atomic pointer (no package-level map; an event without a workspace is not deduped). Entries are pending until the emit's transaction commits: a repeat waits for the outcome (bounded 500 ms) and retries when it failed; a repeat is a duplicate only when its request fingerprint equals the committed one, otherwise it runs the full `Unit.Emit` validation. The returned error is code-only. The U80 migration now provides the tables (`outbox`, `change_log`, `consumer_inbox`, `audit_log`, `audit_payloads` partitioned, see 3 and data-model 06 14.3); the U12 `dbtest` suite runs on them (the stand-in schema is gone). OPEN (proposals awaiting owner): additive `Event.DedupeKey`, shared dedupe store, behaviour at capacity, `code` metric dimension at Minimal (U94).

Aliases: `outbox.Emit`, `outbox.Append`, `outbox.Write` all delegate to a package-level helper that requires an active `Unit` in `tx` (`events.Unit` is stored on `db.Tx` via `events.From(tx)`; created lazily so single-event callers need no ceremony); this is the compat path, new code uses `Unit`.

**As built (batch 3, U12):** one `Unit` per transaction (a second `Begin` is refused; `From(tx)` returns the same value); `Unit.Flush` is called by the `db.WithTx` pre-commit hook (`db.Participating`, see `platform/db`), not by the caller, and `Seal` allocates the sync id last with no I/O between allocation and commit. The payload bound is measured on the **full envelope** including `sync_id` and `seq` (> 200 KB spills to the object store `payload_ref` or is rejected; data-model 06 9.2 says the same). `revoke` is refused until F17 supplies the previous-scope fields (owner decision). Until U80 creates the tables, the `dbtest` suite runs on a stand-in schema (U80 is merged; see the batch 4 paragraph below).

**Spike patch (Nov 19), S8 R2/H10/H11 (sync id and gate contract):** the `workspace_sync` counter row measured p95 18 ms but **p99 263 ms at 200 tx/s** (lock/commit stalls > 100 ms); with `next_sync_id` allocated as the last statement before the history/outbox/change_log inserts, as in the order below, the whole write transaction measured p50/p95 2.5/3.7 ms (cached gate config) to 4.8/8.1 ms (naive gate), 199 tx/s without errors. Rules: (1) keep the allocation at the position below, never earlier (no allocation before authz and gates, so denied requests never lock the counter); (2) bulk paths allocate **one id per chunk** (one `Unit` per chunk transaction), never per row; (3) a database sequence is NOT adopted (not commit-ordered: a slow tx can commit after a reader advanced past its id, so a delta read would miss a change; it would need a visibility horizon, e.g. ids below the oldest in-flight xmin); per-team counters are the next lever; **decided (Nov 19, events.md 1.4 and D-evt-2 resolved): keep the counter row** with the mitigations above plus: no advisory lock around allocation, no network call between allocation and commit, `fillfactor 50` on `workspace_sync`, metric `SyncAllocMs` with an alarm (p99 > 100 ms for 15 min, or > 100 allocations/s on one workspace), and the documented escape hatch (sequence + visibility horizon, setting `sync.alloc_mode`, not built now). (4) Gate contract (F04/F06): prefetch the gate config in ONE batch or CTE (0.6 ms) or cache it per Lambda with a TTL (0.37 ms); a per-gate round trip adds 0.3-1 ms on RDS; gate cost is not a concern at this scale (p95 <= 1.2 ms for 6 naive queries on loopback).

Emission order inside the transaction (events.md 1.1): GUCs, authz, gates, business change, `Unit.Emit` (stages; `audit.write` immediately), `idempotency.Checkpoint` (batch chunks, before Seal), `Unit.Seal()` (one `NextSyncID`), history row (`Issue`/`Audit`/own log table), `outbox`, `change_log` (flush). `Emit` enforces: workspace of the event equals GUC workspace (checked in SQL via `current_setting`), `sync_id`/`seq` non-decreasing, `type` known, IK present when the catalogue demands, `visibility`/`audience` present for entities with a customer projection, `chain_depth <= instance cap`, payload `v` key present. Relay behaviour is the one in events.md 1.2; adapter selection from `QUEUE_MODE`.

**As built (batch 6, U13, PR #46 `f05a920`, two review rounds):** `relay*.go` publishes in order per workspace through a publisher that is either atomic (`eventqueue.NewTxPublisher`, `ModeAtomic`: the `event.dispatch` job rows are written in the relay's transaction) or fenced (`NewFencedPublisher`, `ModeFenced`: per (workspace, destination queue) on `(SyncID, Seq, CreatedMicros)`, a stale resend is dropped; `NewRelay` refuses anything else with `ErrUnsafePublisher`); `Dispatch` carries `SyncID` and `Seq`, so an external transport (U15) must implement `PublishFenced` atomically. `Envelope.Meta` (`EnvelopeMeta`) keeps the security metadata (`ctx.security_level_id`, `refs_security_level_ids`, visibility, audience, internal fields, scope, origin, chain rules, `updated_from`, `payload_ref`, `suppress`, complete raw); additive producer contract `Event.Ctx *EventCtx` (strictest level plus references; an ambiguous context is refused at `Emit`) and `Envelope.AllowEgress(EgressPolicy)` fail closed (an issue-related event without `ctx`, a level without opt-in, a lost level); a consumer implementing `EgressConsumer` is withheld before `Handle`. The producer-side `eventproj` for the 22-type matrix and the webhook consumer stay with F19. The dispatcher skips the queue named by `suppress`, reads authoritative topics in the tenant transaction (a mismatching queue is permanent), resolves spilled payloads through `DispatcherConfig.Resolve` (`events.StorePayloadResolver(objectstore.Store)` is tenant-prefix bound; wiring is process wiring), handler errors keep only the permanent flag (no `Unwrap` chain, no payload in the error), and only a sealed `ConsumerRegistry` delivers (an unsealed one is a retry, not a DLQ; no package-level `Register`, no `ReviewedStartup` row). `Sweep` has its own cursor; the lag alert is written in its own transaction after the lag state commits (`outbox_lag_alert_errors_total`). `RelayContract` checks policy expressions, the exact definer body, `search_path = pg_catalog, pg_temp`, owner, no PUBLIC or app EXECUTE, no DELETE or TRUNCATE and no direct privileges on partitions (13 hostile setups); `internal/platform/events/ROLES-GRANTS.md` lists the statements it needs from U58. **Mismatch with U58 (resolved by PR #51, Dec 1):** the contract wanted the app role to read outbox envelopes, mark `relayed_at` and use `consumer_inbox`, and no partition grants; the owner-approved design (W1B6-4) keeps system-role marking, no direct app access to `outbox` or `consumer_inbox`, and partitions granted like the parent. PR #51 changed the relay to system marking plus `ops.read_outbox_envelope` and `ops.claim_consumer_inbox`, replaced the partition rule by FORCE RLS without a policy, deleted the test-only `contractFixture` and brought `roles_conform_test.go` (tags `dbtest rolesconform`) to 0 violations (was 7); see the follow-up paragraph after U58.

#### `platform/queue`, `platform/jobs`, `platform/scheduler`
```go
package queue
type Message struct {
    Queue       string        // catalog queue names (events.md 5.1/5.2)
    Kind        string        // "event.dispatch" or a job kind from job_kinds
    WorkspaceID uuid.UUID     // Nil for system messages
    Payload     json.RawMessage // <= 64 KB; bigger -> S3 pointer {v:1, ref:"s3://..."}
    GroupKey    string        // ordering key (Postgres mode: advisory-lock serial; SQS standard: ignored; FIFO queue: MessageGroupId)
    DedupeKey   string        // unique per (queue, workspace) while queued/running
    Delay       time.Duration // <= 15 min on SQS; longer delays are `run_at` in jobs and the tick promotes them
    Meta        Trace         // request_id, chain_id, chain_depth, traceparent, requested_by
}
type Delivery struct{ Message; ID string; Attempt int; ReceivedAt time.Time; Ack func() error; Nack func(delay time.Duration) error; Extend func(d time.Duration) error /* adapter failures (expired receipt, network) are returned, never swallowed */ }
type Queue interface {
    Publish(ctx context.Context, msgs ...Message) error
    Subscribe(ctx context.Context, queue string, h Handler, opts SubOpts) error   // blocks; container/worker mode
}
type Handler func(ctx context.Context, d Delivery) error                           // nil = ack; error = nack with backoff; apperr non-retryable (Permanent) = ack + DLQ record
func Permanent(err error) error
func NewPostgres(db db.DB, clk clock.Clock, opts PGOpts) Queue                      // jobs table, SELECT ... FOR UPDATE SKIP LOCKED, 200 ms idle back-off, reaper, group serialisation by pg_advisory_xact_lock(hash(group_key)) taken inside the claim tx
func NewSQS(client SQSAPI, urls map[string]string, clk clock.Clock) Queue           // Publish = SendBatch (<= 10 entries); Subscribe is unsupported on the SQS queue in Lambda (event source mapping drives adapters.SQSHandler): U15 returns an explicit unsupported error
// Provider-neutral batch port (ADR-014: no AWS types in core; an adapter under platform/adapters maps it to the SDK):
type BatchEntry struct{ ID, Body, GroupID /* FIFO MessageGroupId = Message.GroupKey */, DedupeID string; Delay time.Duration }
type BatchFailure struct{ ID, Code, Message string; Retryable bool }   // Retryable false = permanent rejection (oversize, invalid id)
type BatchResult struct{ Failed []BatchFailure }                       // entries not listed were accepted
type SQSAPI interface{ SendBatch(ctx context.Context, queueURL string, entries []BatchEntry) (BatchResult, error) } // non-nil error = no entry result known
// SubOpts{Concurrency int} and PGOpts{IdleBackoff time.Duration} are additive option structs. testkit fakes expose Acks(), DeadLettered() getters (private counters, deep-copied payloads, per-queue pending, redelivery to 3 attempts, Permanent dead-letters).

package jobs
type Job struct { Kind string; Workspace uuid.UUID; Payload any; RunAt time.Time; Queue string /* default from job_kinds */; GroupKey, DedupeKey string; Priority int; RequestedBy uuid.UUID }
func Enqueue(ctx context.Context, tx db.Tx, j Job) (uuid.UUID, error)   // inserts jobs row in the business tx; tx.OnCommit publishes (SQS) or notifies (pg); `tick-jobs` re-publishes undispatched rows
func Register(kind string, h Func)                                        // Func func(ctx context.Context, j Run) error ; Run{ID, Kind, Workspace, Payload json.RawMessage, Attempt int, Progress func(done,total int), Heartbeat func()}
func EnqueueKind(ctx context.Context, tx db.Tx, kind string, payload any, opts JobOpts) (uuid.UUID, error) // F10/F13/F15-style spelling; JobOpts{DedupeKey string; Delay time.Duration; GroupKey string; Priority int}
// completion/failure bookkeeping is internal to the runner and emits job.started/completed/failed when job_kinds.event_kind is set

package scheduler
type Tick struct{ Name string; Cadence time.Duration; Run func(ctx context.Context, due time.Time) error } // events.md 6 names
func Register(t Tick)
func Run(ctx context.Context, q db.DB) error      // container mode: in-process ticker with advisory-lock leader election per tick name
func Handle(ctx context.Context, name string, due time.Time) error // Lambda `scheduler`: EventBridge Scheduler payload {"tick":"tick-sla","due":"..."}
```
Handlers must be idempotent (at-least-once, events.md 1.5). Tenant fan-out ticks claim due rows with `UPDATE ... RETURNING` as `draqen_system`, then re-enter each tenant with `db.TxOptions{Workspace: ws}`.

**As built (batch 5, U14, PR #38, two review rounds):** a claim is one transaction: candidate select, `pg_advisory_xact_lock` over a length-prefixed key (queue, workspace or an explicit NULL marker, group; injective, a 64-bit hash collision costs availability only), the gate re-check in a fresh statement, then the update. The lock is held until the claim commits, so one group runs one job at a time in commit order. The claim runs as the system role and returns lifecycle columns only, never `payload` or `result`; a workspace job's payload is loaded and the row finished (Extend, Ack/Nack, the reaper transition, out-of-transaction Publish) as `draqen_app` in a workspace transaction (`app.set_context`); a system job (no workspace) reads its payload through `ops.system_job_payload(id, token)` (SECURITY DEFINER, a RUNNING row of that claim token with a NULL workspace, NULL otherwise). **Role contract** (`queue.RoleContract`, doc comment in `queue/pg_role.go`, verified by `queue.CheckRoleContract`): `draqen_system` has SELECT on 19 lifecycle columns of `jobs` (not `payload`, `result`), UPDATE on 9 (`state`, `run_at`, `attempts`, `locked_by`, `locked_until`, `heartbeat_at`, `started_at`, `finished_at`, `last_error`), INSERT on `jobs`, SELECT on `job_kinds`, a policy on `jobs` for SELECT and UPDATE, EXECUTE on `ops.system_job_payload(uuid, text)`, is not a member of `draqen_app`, has no BYPASSRLS and is not a superuser; `draqen_app` has SELECT, INSERT and UPDATE of the lifecycle columns under `ws_isolation` and SELECT on `job_kinds`; `jobs` has ENABLE and FORCE RLS. `Subscribe`, `Reap` and out-of-transaction `Publish` run the check first and refuse with `ErrRoleContract`: **fail closed until the roles migration (U58) exists**; U58 must call `CheckRoleContract` on the real roles and fail CI instead of skipping (a test-mode switch exists only in a `dbtest`-tagged file, absent from production builds). The `job.*` events and `system.dlq_message_received` are staged by `events.Unit` in the same transaction as the state change (`job.started` rides on the payload-load transaction; `PGConfig.OnLife` is an in-transaction extra hook, `jobs.Lifecycle` is removed); a refused event or a failed outbox insert rolls the transition back, the row stays running and the reaper writes the dead state and one event together. System jobs have no tenant event stream: the dead row and `job_dead_total` are the record (a platform alert stream is an owner decision). `PGConfig.Placement` rides on every system and app transaction and `Placements` routes out-of-transaction Publish; a routed `DB` without placement fails at the first call with `db.ErrNoPlacement`. **Quarantine:** a failed payload read of one row is charged as an attempt with the retry back-off and, after `max_attempts`, the row goes `dead` with `last_error = load_failed` and a DLQ event, so a poison row cannot starve a healthy one; infrastructure failures (connection, resource, privilege, cancellation, no pool or placement) condemn no row and the claim is released unchanged. The registry is built at start-up and sealed (`jobs.Reg.Seal`; `Register` after the seal panics; `Runner.Handle` refuses an open registry with `ErrRegistryOpen`); there is no package-level registry and no `typedkit.ReviewedStartup` row. Handlers of one group can overlap after a lease expiry (idempotent handlers and cancellation on a lost lease are required). Open (proposals awaiting owner): reusing `max_attempts` for load failures (no separate counter), the platform alert stream for system jobs, RULE-22 wording, and the claim's role split with F00-U60 (U60 is a two-step claim helper; U14 as built already runs the payload load as `draqen_app`, so U60 shrinks to the shared helper and `systemrolelint`).

**As built (batch 6, U16, PR #43 `40c56fb`, three review rounds):** `scheduler.New(q, ticks...)` returns an immutable, sealed `*Scheduler` (no package-level `Register`, so no mutable global; `Platform(deps)` returns the platform ticks; `cmd/scheduler` stays a stub for U24). A tick slot is one transaction: leader election by a transaction-scoped advisory lock (no session lock, so it works behind the Neon pooler), the callback runs in the leader transaction (`TxFrom`), the effect and the due-slot ledger row commit together, and a dead lock connection means the stale transaction cannot commit (`TestStaleLeaderIsFenced`); a lost lock returns `ErrLeaderBusy` and the loop retries until the slot ends (Lambda `Handle` returns the error for redelivery). Slots tolerate 2 s of boundary jitter (capped at cadence/4), weekly cadence is Sunday-anchored, replay horizon 30 days; the per-tick budget is 25 s and cancels in-flight SQL (a tick that blocks outside its context cannot be preempted; a watchdog goroutine is refused by `lockorderlint`, so the contract is "must honour ctx" and the hard bound is process-level escalation in U24); the capacity wait counts against the budget; leader capacity is `PoolMax/2` (minimum 1), one `Scheduler` per `db.DB`. `tick-jobs` republish fences before each send, skips a poison job per job, trips a 5-failure breaker per workspace and serves tenants round-robin over the oldest 2,000 candidates in batches of 200; external effects stay at-least-once with dedupe by `jobs.id`. **Activation gate:** `Verify` runs before `Run` and `Handle` and reads the catalogue (RLS enabled and forced, no bypass or owner, least grants, nil-only ledger policy, jobs columns); every applicable permissive policy (PUBLIC and inherited roles included, names ignored) must match a reviewed expression, and a rolled-back probe inserts nil and non-nil workspace rows as the system role. Lesson: the first gate required a privilege the queue role contract did not name and rejected the privilege the scheduler needs (`jobs.created_at`, `dispatched_at`); #49 fixed the contract and the gate now derives from the shared `queue.RoleContract` (migration `20260101000515_scheduler_jobs_grants.sql`: `SELECT (created_at, dispatched_at)` and `UPDATE (dispatched_at)` on `jobs` to `draqen_system`; `RoleContract` now includes `created_at` and `dispatched_at` and rejects extra system UPDATE or SELECT columns, failing closed on a contract gap).

#### `platform/idempotency`
```go
package idempotency
type CredentialRef struct{ Kind, ID string }            // "apikey:<id>", "oauth:<grant>", "session:<id>"; internal scopes Kind "system"
type Key struct{ Workspace uuid.UUID; Credential CredentialRef; Scope, Value string } // PK of idempotency_keys; Value 1..255 chars
type Claim struct{ Key Key; Gen int64 }                  // ownership token of one Begin; Gen = fencing token, a fresh random non-zero 62-bit value per owner (insert and takeover), never reused
type Handle struct{ Claim Claim; Replay *Stored /* nil when this call owns the key */; Checkpoints [][]byte /* slim results, in chunk order, of chunks committed by an earlier owner */ }
type Stored struct{ Status int; Headers map[string]string; ResourceRef uuid.UUID; LastSyncID int64; ChangeGroupID uuid.UUID; ETag string; Body []byte /* non-issue resources only (R2-X3) */; ChunkResults []byte /* batch only: slim result of each committed chunk */ }
type Options struct{ Lease time.Duration; Placements tenancy.Resolver } // owner holds a claim this long without Begin/Extend/Checkpoint renewing it; default 30 s; Placements (batch 4) resolves the placement every store tx runs on (multi_db)
func NewPostgres(db db.DB, clk clock.Clock, opts Options) Store
var ErrClaimLost, ErrCheckpointAfterSeal, ErrCheckpointGap, ErrCheckpointConflict error
type Store interface { // crash safe by lease and fencing: a dead owner stops renewing, Begin re-owns the claim atomically once the lease expired (Gen+1, Checkpoints returned); no Release is needed to recover
    // INSERT ... ON CONFLICT DO NOTHING. Same key + other hash -> IdempotencyKeyReuse (409). Lease running -> RequestInProgress (409, Retry-After 1). Lease expired -> takeover.
    // Complete -> Replay set. Withheld (reveal-once) or oversized (> 64 KB) -> *apperr.Error ReplayUnavailable (409), never a Replay (an empty successful replay stays distinguishable).
    Begin(ctx context.Context, k Key, requestHash []byte) (Handle, error)
    Extend(ctx context.Context, c Claim) error                    // heartbeat for long requests; ErrClaimLost when fenced out
    // Checkpoint: slim result of chunk `index` (0-based, consecutive, at most once per tx), written INSIDE the chunk transaction as an UPDATE guarded by Gen, so it commits or rolls back with the chunk
    // and a stale owner's chunk rolls back (ErrClaimLost). Runs BEFORE events.Unit.Seal (ErrCheckpointAfterSeal otherwise): the result never contains the chunk's sync_id; the request's
    // LastSyncID is read at Complete from the max sync_id of the change_log rows of the request's ChangeGroupID. Same index + same bytes = no-op; other bytes ErrCheckpointConflict; gap ErrCheckpointGap.
    Checkpoint(ctx context.Context, tx db.Tx, c Claim, index int, result []byte) error
    Withhold(ctx context.Context, c Claim, status int) error      // reveal-once: record status only, never the body
    Complete(ctx context.Context, c Claim, st Stored) error       // response <= 64 KB stored; else hash only -> replay answers ReplayUnavailable
    // Release on 5xx/panic: without checkpoints the claim is deleted (client may retry at once); with committed checkpoints only the lease is ended (takeover allowed) and the checkpoints are kept.
    Release(ctx context.Context, c Claim) error
}
func Scope(method, routeTemplate string) string        // "http:POST /v1/issues" (the credential is a separate key part, not in the string)
func ExternalScope(kind, id string) string              // "inwh:<endpoint>", "ext:<source>", "import:<job>" (claimed BEFORE the producer tx; 24 h)
```
**Crash and resume protocol (batch).** A batch request owns one claim. For each chunk of 50: `WithTx { business writes; Emit (stages); Checkpoint(c, tx, i, slimResult); Seal }`, so the chunk result commits with the chunk and before the sync id allocation (DEC-2: after `NextSyncID` only inserts may follow, and the claim write is an UPDATE). Long requests call `Extend`. If the owner dies after any number of chunks, its lease expires; the retry's `Begin` takes over (`Gen+1`), receives `Handle.Checkpoints` and runs only the remaining chunks; a stale owner's late `Checkpoint`, `Complete` or `Release` fails with `ErrClaimLost` and its chunk rolls back. Checkpoints hold no `sync_id`; `LastSyncID` for the response comes from `change_log` at `Complete`. Checkpoints live until the row's 24 h expiry, after which the key is new.

**As built (batch 4, U17):** the fence is what makes the crash matrix hold. `db` gained an additive `TxFence` (`WithTxFence`, `WithoutTxFence`, `FenceOf`; `db/fence.go`): `WithTx` runs it right after `set_context` and before the callback (not for read-only or System txs). The middleware installs the claim fence in the handler ctx, so every keyed read-write transaction first runs `UPDATE idempotency_keys SET applied = true ... WHERE generation = <token>`: a stale owner gets `ErrClaimLost` before it writes anything, the row stays locked until the effect commits (a takeover with NOWAIT answers `request_in_progress`), and the `applied` mark commits or rolls back with the effect (DDL addendum `idempotency_keys.applied boolean NOT NULL DEFAULT false`, proposal for U81). **5xx after commit:** `Release` after an applied effect keeps the row, and a retry or takeover answers 409 `replay_unavailable` and never re-runs the effect (owner decision to confirm, recommended); a rolled-back business transaction leaves the key free; the lost response is not stored durably. The store refuses a workspace different from the ctx actor's (403 before SQL); session claims use the verified `Actor.SessionID`; integers beyond 2^53 hash by digits; a reference-mode 4xx stores and replays the problem body (policy owner decision). Not fenced: System-pool transactions inside a keyed request. OPEN (proposals awaiting owner): `change_log.change_group_id` (U86), boot checks (U87), checkpoint and response-hash representation with the U81 DDL, binding the credential id to the authenticated key (U09).

Middleware behaviour: `Idempotency-Key` honoured 24 h on POST/PATCH (key 1..255 chars); **one key per logical mutation (batch 17 D2)**: a network retry resends the same key and a changed body is a new mutation with a new key; replay returns `Idempotent-Replay: true` and, for issue-family resources, **only** `{status, resource id, last_sync_id, change_group_id, etag}`, which the handler **re-reads** through the current read path under the caller's predicate (R2-X3; a deleted or narrowed resource answers `404`, never the old body); non-issue resources may store a body up to 64 KB; the request hash is sha256 over method, route template, path parameters and the RFC 8785 JCS form of the JSON body (headers excluded; absent and `null` differ; raw-bytes fallback if JCS does not fit rich text, UNVERIFIED); batch requests record the slim result of each committed chunk of 50 in the claim row (`claimed_until` lease, `generation` fence, checkpoint column; data-model 06 9.4) so a retry replays committed chunks and runs the rest; **key scope = workspace + credential (`CredentialRef`: `apikey:<id>`, `oauth:<grant>`, `session:<id>`) + method + route template (D-01, batch 15)**, so the same key from two credentials never collides and one credential never reads another's response; GET/DELETE ignore it. **Reveal-once exclusion:** operations tagged `x-reveal-once: true` in the contract (secret-bearing create and rotate) call `Withhold` instead of `Complete`: the claim stays, `response_withheld = true`, the body is never written, and `Begin` of a replay returns `409 replay_unavailable` (an error, never a `Replay`). Internal scopes (`inwh:`, `intg:`, `import:`, `ext:`) use `CredentialRef = system`. `expected_version` helper `versioning.Check(cur, expected *int, current any) error` returns `apperr.Conflict(current)`.

#### `platform/entitlements`, `platform/usage`, `platform/flags`
```go
package entitlements
type Service interface {
    Has(ctx context.Context, ws uuid.UUID, key string) bool                           // boolean keys; unknown key -> false (fail closed) + metric
    Limit(ctx context.Context, ws uuid.UUID, key string) (n int64, limited bool)      // limited=false means unlimited
    Check(ctx context.Context, ws uuid.UUID, key string) error                        // nil or apperr.EntitlementRequired(feature)
    CheckLimit(ctx context.Context, ws uuid.UUID, key string, current, adding int64) error // 402/403 with extensions {feature,key,limit,used}
    Enum(ctx context.Context, ws uuid.UUID, key string) (string, bool)
    Invalidate(ws uuid.UUID)                                                          // on plan.changed, entitlement.changed, license.updated
}
// Resolution order (06 13.5): override(unexpired) > license payload > plan_entitlements > feature_registry.default_value. Cache: per instance 30 s TTL (jittered), invalidated by events-config. Aliases (06 section 24.1) resolved through feature_registry.aliases at load.
// Sibling spelling entitlements.Has(ctx, key) (workspace from the actor in ctx) = entitlements.FromCtx(ctx).Has(key).
// As built (batch 4, U18), fail closed: CheckLimit rejects negative current or adding; a snapshot load re-checks the epoch and fence after the load (one retry, else deny); Used on error = MaxInt64 (`UsedChecked(ctx, ws, metric, dim) (int64, error)` exists on the concrete `usage.Buffered`, not on the frozen `Meter` interface); the gauge read looks back 12 periods; staged plus in-flight increments count against the buffer maximum; Close is idempotent and later writes are counted as dropped; a failed threshold Total read is retried at the next flush. OPEN (proposals awaiting owner): an error channel on the frozen `Meter.Used` (`Buffered.UsedChecked` exists but is not on the interface), batch id in Sink.Upsert with DB dedupe, DB adapters (U88), typed renderer error (U89).

package usage
type Meter interface {
    Add(ctx context.Context, ws uuid.UUID, metric, dimension string, n int64)         // buffered (flush every 5 s or 200 increments, one multi-row upsert); never blocks the request
    Gauge(ctx context.Context, ws uuid.UUID, metric string, v int64)
    Used(ctx context.Context, ws uuid.UUID, metric, dimension string) int64            // cached copy (30 s) + local unflushed buffer; frozen: returns math.MaxInt64 when the total cannot be read (never 0, never stale)
    Flush(ctx context.Context) error                                                   // called at the end of every Lambda invocation (adapter) and on shutdown
}

package flags
type Service interface {
    Enabled(ctx context.Context, key string) bool                       // workspace from actor; instance default when none; stable hash(key, workspace or user) < rollout_percent
    Variant(ctx context.Context, key string, v any) (found bool, err error) // payload jsonb
}
// Flags are not entitlements (06 17.1). Expired flags (expires_at passed) evaluate to their last value and the lint `flaglint` reports them. Cache 30 s.
```

**As built (batch 6, U88, PR #45 `f4bbe35`, two review rounds):** `usage.PgSink` (`pg_sink.go`, `pg_cross.go`, `pg_group.go`) writes receipt (batch id), counters, the `usage_events` row (`ON CONFLICT DO NOTHING`) and the `usage.limit_*` event (`events.Unit`, same transaction, audit for `limit_reached`) in one transaction per workspace, so an ambiguous commit replays with one count and a crash before commit leaves nothing; a tx-scoped advisory lock per (workspace, resource, period) in sorted order precedes the totals read (a deliberate change of 06 13.7 "counters never with steps 3 to 8": the flush takes counters, receipt, advisory locks, then `audit.write` and `next_sync_id`; `lockorderlint` has 2.8 of 3 million steps of budget left, so further growth of this call graph needs the lint raised). Batch age is read from the UUIDv7 id: older than `MaxBatchAge` (30 days; receipts kept 35, `ReceiptRetentionDays`) is refused (`ErrBatchExpired`) and discarded with `usage_batch_expired` (loses rather than double counts). `UsedChecked` skips in-flight rows once the batch is stored and fails closed on a lookup error; `flushGen` repeats a read that a flush interleaved. `Engine.LimitChecked` is the error channel for limits (`ErrUnresolved`; an unreadable limit fails the flush and keeps the rows, `usage_limit_unreadable`). The exact path stages crossings in the caller's transaction (`AddRulesInTx`, `PlanRules`); the per-rule dimension is `rule:{id}`. **Entitlements** (`pg_loader.go`, `pg_plan.go`, `pg_license.go`): past_due keeps the plan for `grace_days` (row) else `WithGraceDays` (default 14); canceled lasts until `cancel_effective_at`; `Snapshot.Expires` is respected by the cache; a licence-backed plan is Free when there is no verifier (`LicenseSource`, SYS-ONLY, not implemented here: blocked on a system-role definer path), the read fails, the status is not active or it is expired; two inventories exist (catalogue `entitlement_keys` 95, registry 120, 26 registry-only, `instance_admin` catalogue-only). Migrations: `20260101000505_usage_events_licenses.sql` (`usage_events` with surrogate id, `UNIQUE (workspace_id, id)`, FORCE RLS; `licenses`, SYS-ONLY, no grants) and `20260101000510_usage_events_grants.sql` (`GRANT SELECT, INSERT ON usage_events TO draqen_app`; the file was renumbered from 320 to 505 at merge because `migrationlint` needs a timestamp above U58's). **The buffer is process memory by design** (06 13.7: a 5 s buffer, soft overshoot): a process death loses buffered rows, the exact path is durable. Open (proposals awaiting owner): the flush role (card said system, code runs `draqen_app`), `Row.Batch` additive field and per-workspace isolation of retries, licence grace, lifecycle and members_all_admin (needs F25), a usage_events retention purge (needs its own system DELETE policy), U97's `api_usage_hourly` grants.

#### `platform/ratelimit` (12 section 8, 06 13.8)
```go
package ratelimit
type SubjectKind string // "user","app_user","oauth_app","ip","ui"
type Subject struct{ Kind SubjectKind; ID string; Workspace uuid.UUID }
type Result struct {
    RequestsLimit, RequestsRemaining int64; RequestsResetMS int64    // UTC epoch ms
    ComplexityLimit, ComplexityRemaining int64; ComplexityResetMS int64
    Complexity float64                                              // X-Complexity of this request
    Endpoint *EndpointResult                                         // X-RateLimit-Endpoint-* when an endpoint limit applies
}
type Limiter interface {
    Admit(ctx context.Context, s Subject, route *router.Route, estimate float64) (Result, error) // apperr RateLimited (429, Retry-After) or CostExceeded (429; estimate > 10,000 per request or bucket empty)
    Settle(ctx context.Context, s Subject, actual float64, estimate float64)                      // refund/charge difference after the handler; flushes batched deltas
}
type Cost struct{ /* in Meta */ }
func (c *Cost) Add(units float64)               // handlers add the real cost (objects returned x 1, scalars x 0.1, include fan-out bounded)
func (c *Cost) Items(n int)                     // n objects: adds n units AND n to Count in one step (one unit per object, 12 section 8); never call Add for objects already passed to Items; n <= 0 ignored
func (c *Cost) Total() float64                  // accumulated units = the actual cost passed to Limiter.Settle and X-Complexity
func (c *Cost) Count() int                      // accumulated object count; Add ignores negative values; mutex-guarded
func Estimate(spec router.CostSpec, q url.Values) float64
func Headers(r Result) http.Header
```
Algorithm and numbers are those of 06 13.8 (leaky bucket, per-instance local copy flushed every 1 s or 25 requests; accuracy bound = instances x 1 s of traffic). Limits come from `instance_config api.rate_limits` x plan multiplier (Free/Pro 1x, Plus 2x, Enterprise 5x, internal >= Enterprise) x `rate_limit_overrides`. First-party UI tokens use subject kind `ui` with a generous separate bucket. Unauthenticated: per-IP (600 requests, 100,000 cost per hour). `api_usage_hourly` rows are batched with the bucket flush.

**As built (batch 5, U19, PR #36, two review rounds):** the limiter fails closed on every read it depends on: an override or plan read failure denies with `service_unavailable` (nothing cached), a malformed matching override, a multiplier that leaves less than one request or an endpoint below one denies, multipliers and limits are bounded and NaN, Inf and negative values are refused. **Store outage (RULE-47, owner batch 18 R2-X6):** authenticated traffic fails open for at most 60 s (`MaxFailOpen`, the boundary is `>` so 60 s still fails open) with the `ratelimit.store_failopen` metric, then 50 percent of the limits; unauthenticated traffic is denied for all methods during an outage; every store call has `StoreTimeout` (2 s) so a hang starts the outage clock; `New` refuses a longer window and a nil `Metrics`. **Numbers:** workspace aggregate bucket (`KindAggregate`, R2-X6) default **2,500 requests per hour times the plan multiplier** (`DefaultAggregateRequests`, **UNVERIFIED**, configurable, negative = off for tests and dev; UI traffic is not counted; multiplier uses the plan and workspace row only); RULE-46 endpoint defaults in `DefaultEndpointLimits` times the plan multiplier, overridable, one bucket per credential (`KeyID`), `POST /v1/oauth/token` is **per IP only** because `Subject` has no client id. **Overrides (RULE-43, 06 13.9):** the shared user bucket always applies; a matching `api_key` override adds a restrictive per-key bucket; a key-authenticated subject without `KeyID` is bound by the strictest `api_key` row. **Accuracy:** a persisted bucket is read once on first use (zero-cost `Merge`, the lease) and refreshed on every flush, so a fresh or idle instance honours the persisted level; after `FlushAfter` charged an instance flushes synchronously before admitting more, so the overshoot is bounded by instances times `FlushAfter`; the atomic slice reservation in the store needs a `Store` interface change and is an owner decision (follow-up U97). **Batches:** an unacknowledged `Batch` is resent unchanged and a store must dedupe by batch id; `Flush` drains every pending snapshot (at most 16 rounds) and returns an error if work remains; `Close` uses it; new work is not rejected after `Close` (a Lambda instance is reused: owner decision). Bucket time only advances; idle persisted buckets are evicted at capacity and the buckets of the admission being assembled are pinned (`MaxBuckets` floor 8); the override cache is bounded (`MaxOverrideCache`); `Retry-After` is the maximum over exhausted dimensions; complexity exhaustion is `ratelimited` (retryable) and `cost_exceeded` is only the per-request cap; `X-Complexity` and the usage row report the handler's actual cost on every non-declared-only route (settle stays include-bearing only, F19 8.4). **Wiring:** `guardMW` needs a proof from `RateLimitMW` and, on routes with an entitlement, from `EntitlementMW`; a typed-nil `Limiter` is refused; the testkit `Server` installs `OpenGate`; U23 must install the real middleware and must call `Invalidate` for the four `InvalidationEvents`. **Conformance:** `ratelimit/storetest` (`Run(t, open)` plus the reference `Mem`: receipts, UTC hourly usage upsert, clock-rollback safety, lost-ack injection) is the suite every `Store` must pass; `storetest.Pending` lists what a Postgres adapter must add (RLS, concurrency, durable receipts, integer limits, cancellation, lease, global subjects). **No Postgres adapter exists yet** (B02 NOT DONE; follow-up U97), and `rate_limit_buckets` is keyed by `(subject_kind, subject_id, dimension)` with a nullable `workspace_id` (U19 B10 asks for a workspace-inclusive key, U81 M03 recommends keeping the global key and reaching buckets only through a system-role path: the two proposals conflict, owner decision). Open proposals: the 2,500 per hour number (needs product approval and an explicit production setting), the application id on `reqctx.Actor` for `oauth_app` subjects (U09; `Credential.ID` carries the grant, not the app), client plus IP for `POST /v1/oauth/token`, fractional cost rounding, declared-only route registry and header coverage of UI, signed and early-failure responses (needs generated route metadata), `reqctx.Cost.Items` unchecked sums.

#### `platform/settings` (03 section F)
```go
package settings
type Key string
type Registry interface {
    Def(key Key) (*Def, bool)
    All() []*Def
}
type Def struct {
    Key Key; Category, ValueType string; Schema json.RawMessage; Default json.RawMessage
    Scopes []string /* workspace,team,role,user */; InheritGroup string; Lockable bool
    FeatureKey string; Sensitive bool; InstanceMax json.RawMessage; Owner string
}
func Load(fsys ...fs.FS) (Registry, error)          // merges internal/<module>/settings/*.json; duplicate key across modules fails boot; validates defaults against schema
type Context struct{ TeamID, UserID uuid.UUID; RoleIDs []uuid.UUID }
type Resolved struct{ Key Key; Value json.RawMessage; Source Source; Locked bool; LockedAt *Source; Inherited *Inherited; Default json.RawMessage }
type Source struct{ Scope string; ID uuid.UUID }
type Service interface {
    Resolve(ctx context.Context, q db.Querier, ws uuid.UUID, key Key, c Context) (Resolved, error)       // 03 4.3 algorithm; one cached map per (ws, settings_epoch)
    Set(ctx context.Context, tx db.Tx, ws uuid.UUID, key Key, scope Source, value json.RawMessage, by uuid.UUID) error // validates schema/scope/lock/plan; bumps settings_epoch; emits setting.updated via events.Unit; atom check is done by the caller (module) except user scope
    Reset(ctx context.Context, tx db.Tx, ws uuid.UUID, key Key, scope Source, by uuid.UUID) error         // new = null
    Lock(ctx context.Context, tx db.Tx, ws uuid.UUID, key Key, scope Source, locked bool, by uuid.UUID) error // setting.locked / setting.unlocked
    DeleteScope(ctx context.Context, tx db.Tx, ws uuid.UUID, scopeType string, scopeID uuid.UUID) error  // hook for 01 deleting team/role/member
    ListScope(ctx context.Context, q db.Querier, ws uuid.UUID, scope Source) ([]Resolved, error)         // hot path GET /v1/teams/{id}/settings
}
func Get[T any](ctx context.Context, s Service, q db.Querier, ws uuid.UUID, key Key, c Context) (T, error) // typed read; panics at boot-time lint if T does not match value_type
```
Aliases: `settings.Get(ctx, ws, scope, key)` (F04 spelling) = `settings.GetAt[T]`; `settings.Effective(ctx, ws, key, teamID) (any, source string)`.

#### `platform/config` (drafts/versions engine, 03 section G)
```go
package config
type Subject struct{ Domain string; ID uuid.UUID /* Nil for fields, roles */ }
type Domain interface { // implemented by 03 (workflow, fields, blueprint), 01 (roles), 06 (rules)
    Name() string                                                   // workflow|fields|roles|rules|blueprint
    Snapshot(ctx context.Context, q db.Querier, ws uuid.UUID, s Subject) (json.RawMessage, error)          // live state as the draft document schema
    Validate(ctx context.Context, q db.Querier, ws uuid.UUID, s Subject, doc json.RawMessage) (Validation, error)
    Apply(ctx context.Context, tx db.Tx, u *events.Unit, ws uuid.UUID, s Subject, live, draft json.RawMessage) (Applied, error) // same tx; emits object-level events with origin.type=publish
    EntitlementKey() string                                        // draft_publish gate
}
type Applied struct{ Diff json.RawMessage /* RFC 6902 */; DiffSummary struct{ Added, Changed, Removed int }; Epochs []string }
type Engine interface {
    Open(ctx context.Context, tx db.Tx, s Subject, by uuid.UUID) (Draft, error)       // creates or returns the single open draft (unique partial index)
    Save(ctx context.Context, tx db.Tx, id uuid.UUID, doc json.RawMessage, expectedVersion int, by uuid.UUID) (Draft, error) // optimistic `version`; async validation job for large drafts
    Validate(ctx context.Context, tx db.Tx, id uuid.UUID) (Validation, error)
    Publish(ctx context.Context, tx db.Tx, id uuid.UUID, comment string, by uuid.UUID) (Version, error) // 03 4.4 algorithm
    Discard(ctx context.Context, tx db.Tx, id uuid.UUID, by uuid.UUID) error           // emits config_draft.discarded
    Restore(ctx context.Context, tx db.Tx, s Subject, version int, by uuid.UUID) (Draft, error)
    Rebase(ctx context.Context, tx db.Tx, id uuid.UUID) (Draft, []Conflict, error)     // three-way JSON merge
    DirectPublish(ctx context.Context, tx db.Tx, s Subject, doc json.RawMessage, by uuid.UUID) (Version, error) // plans without draft_publish (Free/Pro): create+publish in one request
}
func Bump(ctx context.Context, tx db.Tx, ws uuid.UUID, kind string) error  // config_epochs UPDATE ... SET <kind>_epoch = +1 (kind in fields,workflow,terminology,settings,branding,regional,roles,rules); emits channel workspace.config_changed
type Validation struct{ OK bool; Errors, Warnings []Issue; Resolutions []Resolution; Stats map[string]int } // 03 3.32 schema v1
```

#### `platform/obs` (logging, metrics, tracing, flags of level)
```go
package obs
type Level int // Minimal=0, Standard=1, Full=2 (instance_config observability.level, env OBS_LEVEL; hot-reload 60 s)
func Logger(ctx context.Context) *slog.Logger         // JSON; fields added from reqctx: request_id, workspace_id, user_id, actor_type, member_type, route, chain_id, trace_id
type Metrics interface {
    Count(ctx context.Context, name string, v float64, dims ...Dim)       // EMF line at Standard+; no-op at Minimal except the "core" set (below)
    Timing(ctx context.Context, name string, d time.Duration, dims ...Dim)
}
func Span(ctx context.Context, name string, attrs ...attribute.KeyValue) (context.Context, func(err error))  // no-op below Full; X-Ray sampled 5% at Standard via ADOT layer
func Redact(v any) any  // secrets, tokens, emails (hash) removed from log fields
```

**As built (batch 3, U22):** redaction is an **allow-list** policy, not a deny-list of secret patterns. Field keys must be lower snake case; a string value is kept only under an allow-listed key (enums, ids, templates); sensitive and customer-text keys and groups are omitted; a foreign error is logged as `type[:code]`; the same key-aware policy covers span names and attributes and metric names and dimensions (dimensions are an allow-list, ids are properties, route ids collapse to `{id}`). Arbitrary customer text cannot be made safe by regex, so a new key is added to `safeKeys` on purpose. Default level is `Minimal` (INFO is emitted at Minimal and Standard, DEBUG at Full); `trace_id` is a trusted field; a caller key that collides with a reserved root key is renamed `attr_<key>`; `cost` is read from `Meta.Cost.Total()` at each record.

#### `platform/bootstrap` (env and instance config, wiring)
```go
package bootstrap
func Load() (Settings, error)   // env + instance_config; see section 8.12 table
type App struct{ DB db.DB; Authz authz.Authorizer; Visibility visibility.Composer; Events events.Relay; Queue queue.Queue; Jobs jobs.Registry; Settings settings.Service; Config config.Engine; Entitlements entitlements.Service; Usage usage.Meter; Flags flags.Service; Limiter ratelimit.Limiter; Idem idempotency.Store; Router router.Registry; Clock clock.Clock; Obs obs.Metrics }  // keyed literals only; `Files` (files.Presigner, portability R5) is NOT frozen here: F05-U05 adds the field with the real port
func Build(ctx context.Context, p Profile, mods ...Module) (*App, error)
type Module interface { Name() string; Register(app *App) error }  // each internal/<module>/module.go: routes, consumers, jobs, ticks, layer providers, settings registry
```

### 2.3 Aliases accepted for sibling-doc spellings
| Sibling spelling | Canonical |
|---|---|
| `db.WithTx(ctx, opts, func(tx pgx.Tx) error)` (F04) | `db.DB.WithTx(ctx, TxOptions, func(ctx, db.Tx) error)`; shim `db.WithPgxTx` wraps `tx.Raw()` |
| `sync.Allocate(ctx, tx, ws, n) (firstSyncID, err)` (F04), `sync.Allocate(ctx, tx) syncID` (F10) | `syncid.NextSyncID(ctx, tx, n)` (ws from the GUC) returns LAST id; n=1 identical; for n>1 first = last-n+1 (helper `syncid.First`); bare `syncid.Allocate` no longer exists |
| `outbox.Append / outbox.Emit / outbox.Write(tx, "type", payload)` | `events.Unit.Emit` (aliases in `platform/outbox`) |
| `jobs.Enqueue(ctx, tx, kind, payload, opts)` / `jobs.Enqueue(ctx, tx, jobs.Job)` | both compile (`Enqueue` + `EnqueueKind`) |
| `entitlements.Has(ctx, key)`, `.Check(ctx, key)`, `.Limit(ctx, key)` | `entitlements.FromCtx(ctx).Has(key)`; `Check`, `Limit` via same accessor |
| `settings.Get(ctx, key)`, `settings.Get(ctx, ws, key, scope)`, `settings.Effective` | `settings.GetAt`, `settings.Effective` shims |
| `authz.SQL(plan, alias) (frag, args)`; `authz.SQLChild(plan, alias, fk)` | `visibility.Composer.Compose` + `sqlb.Bind(frag, 1)`; `authz.SQL` = Compose with entity from alias registry (shim returns `(frag, args)`); `SQLChild` composes the parent's visibility through a child FK (`EXISTS` on parent) |
| `usage.Add(ctx, "translation_chars", n)` | `usage.Meter.Add` via `usage.FromCtx(ctx)` |
| `audit.Log(ctx, tx, AuditEntry)` | `events.Unit.AuditOnly` / `Event.Audit` |
| `fracindex.Between(a, b)` | `platform/fracindex` (tiny pure package, U21) |
| `richtext.Normalize` | owned by 02/comments module (ADR-007), not F00 |

## 3. Data

**Tables used (owner file + section)**: all in 2.1. F00 writes them only through the packages above; no module touches `outbox`, `change_log`, `workspace_sync`, `idempotency_keys`, `rate_limit_buckets`, `usage_counters`, `consumer_inbox` directly (lint `rawsqllint`: those names appear only in `internal/platform/**`).

**Infrastructure tables owned by F00 (schema `platform`, not tenant tables, no `workspace_id`, no RLS, `draqen_migrate` owner, `draqen_system` and `draqen_app` SELECT only on `app_releases`)**
```sql
CREATE SCHEMA IF NOT EXISTS platform;
CREATE TABLE platform.schema_migrations (
  module       text        NOT NULL,
  version      bigint      NOT NULL,                  -- yyyymmddHHMMSS
  name         text        NOT NULL,
  phase        text        NOT NULL CHECK (phase IN ('expand','contract')),
  checksum     text        NOT NULL,                  -- sha256 of file bytes; never edit merged files
  release      text        NOT NULL,                  -- app semver that applied it
  applied_at   timestamptz NOT NULL DEFAULT now(),
  duration_ms  int         NOT NULL,
  dirty        boolean     NOT NULL DEFAULT false,    -- true while a -- +notx migration is running or failed
  PRIMARY KEY (module, version)
);
CREATE TABLE platform.app_releases (                    -- one row per deployed app version; drives contract gating
  release      text PRIMARY KEY,                      -- "1.4.0"
  deployed_at  timestamptz NOT NULL DEFAULT now(),
  git_sha      text NOT NULL,
  min_compatible_release text NOT NULL                -- oldest release that may still run against this schema
);
```
**Requests to other domains** (never redefining their tables):
| To | Table.column | Type | Reason |
|---|---|---|---|
| 06 | `jobs.dispatched_at` | timestamptz null | SQS mode: `tick-jobs` republishes `state='queued' AND dispatched_at IS NULL AND created_at < now()-30s`; index `(created_at) WHERE state='queued' AND dispatched_at IS NULL` |
| 06 | `jobs.workspace_id` RLS policy + `draqen_app` INSERT-only on `jobs` | policy | handlers enqueue in tenant tx; claim stays `draqen_system` |
| 01 | `workspaces.roles_epoch`, `workspace_members.authz_epoch` | bigint not null default 1 | returned by `app.set_context` per transaction into `db.TxInfo`; `SnapshotLoader.Epochs` for other members (bump in same tx as role/assignment/membership/group/team writes) |
| 01 | function `app.set_context(...)` also sets `app.view_as_session_id` and `app.is_admin` from optional args (defaults null) | function | one round trip per tx |
| 06 | `instance_config` key `db.mode` mirror? | none | rejected: mode is env-only (`DB_MODE`) |
| 06 | `instance_config` keys `api.entitlement_status` (`402`/`403`, default `403`), `platform.hot_reload_keys` (json array) | rows | section 2.2 `EntitlementRequired`, section 8 hot reload |
| 03 | `config_epochs` columns exactly as 03 3.31 | none | consumed as is |

**Migration ordering note.** F00's own migration `platform/20260101000000_schema.sql` (schema + two tables above) runs **first** on every fresh database, before any module: the runner creates `platform.schema_migrations` itself (bootstrap SQL embedded in the Go binary) so there is no chicken-and-egg. Module order is the topological order of `db/migrations/modules.yaml` (section 8.6).

## 4. API contract

F00 owns no business endpoints. It owns the **shared OpenAPI components** every module `$ref`s (`contract/platform.yaml`), the `x-*` vendor extensions and two public operational endpoints. Other modules' fragments (`contract/<module>.yaml`) `$ref: 'platform.yaml#/components/...'`; the merge tool concatenates `paths`, `components` and checks duplicates.

Vendor extensions (spectral rules enforce them): `x-permissions: [atoms]` (non-empty on every authenticated op), `x-entitlement: key|null`, `x-cost: {base, per_item, item_param, includes}`, `x-idempotent: bool|claim-only` (default true on POST and PATCH, false otherwise), `x-module: name`, `x-auth: bearer|public|signed|instance`, `x-body-limit`, `x-timeout-ms`, `x-pin`, `x-visibility: {entity, atom}` (read ops), `x-audit: log|security`. (`x-permission` singular used by some drafts is accepted by the generator as an alias and flagged by spectral as a warning.) **Batch 1 (U04):** an unknown `x-*` extension is an **error** for launch (typos exit non-zero); `x-permissions` entries must be non-empty after trimming; `x-rate-cost` alias values must be finite and nonnegative and legacy prose forms (`1 + 0.1/row`, `per-object`, `1/object`) are errors; the F28 merged artifacts `openapi.yaml` and `openapi.public.yaml` are skipped when expanding fragments. Fragments still using `x-rate-limit-cost` (F24, F11), prose `x-rate-cost` (F09, F10, F17, F23), `x-internal`, `x-draqen-*`, `x-atom`, or omitting `x-entitlement` (F19 and others) must be normalised by U56/F28 before their paths are merged. U08/U17 need an operation-id keyed accessor for `Meta` (no `internal/gen` to `router` coupling by index).

Per-operation rules implemented by the router, not by modules: Bearer auth; `X-Request-Id`; rate-limit headers; `Idempotency-Key` on POST/PATCH (24 h); `expected_version` body field on PATCH of versioned aggregates (409 `conflict` with current object); `gate_failed` is a 422 problem with `extensions.gate`; pagination parameters and `page_info`; filter JSON is parsed by the views unit but the router rejects `filter` > 8 KB on GET (`validation_failed`, use `POST /v1/<res>/query`).

`contract/platform.yaml` content:
```yaml
openapi: 3.1.0
info: { title: Draqen platform components, version: 1.0.0 }
servers: [{ url: /v1 }]
tags: [{ name: platform }]
paths:
  /health:
    get:
      operationId: getHealth
      tags: [platform]
      summary: Liveness and shallow readiness (public)
      x-auth: public
      x-module: platform
      x-permissions: []
      x-entitlement: null
      x-cost: { base: 0 }
      x-idempotent: false
      security: []
      parameters:
        - { name: deep, in: query, required: false, schema: { type: boolean, default: false }, description: "true also probes DB, queue and migration head; rate limited per IP" }
      responses:
        "200": { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Health' } } } }
        "503": { description: Degraded, content: { application/json: { schema: { $ref: '#/components/schemas/Health' } } } }
        "429": { $ref: '#/components/responses/RateLimited' }
  /version:
    get:
      operationId: getVersion
      tags: [platform]
      summary: Build and contract version (public)
      x-auth: public
      x-module: platform
      x-permissions: []
      x-entitlement: null
      x-cost: { base: 0 }
      x-idempotent: false
      security: []
      responses:
        "200": { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Version' } } } }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer, description: "Firebase ID token, dq_ API key or OAuth access token" }
  parameters:
    First: { name: first, in: query, required: false, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, required: false, schema: { type: string, maxLength: 512 }, description: Opaque keyset cursor }
    Last: { name: last, in: query, required: false, schema: { type: integer, minimum: 1, maximum: 250 } }
    Before: { name: before, in: query, required: false, schema: { type: string, maxLength: 512 } }
    OrderBy: { name: order_by, in: query, required: false, schema: { type: string, default: created_at } }
    Count: { name: count, in: query, required: false, schema: { type: boolean, default: false }, description: Adds total_count (extra cost) }
    IncludeArchived: { name: include_archived, in: query, required: false, schema: { type: boolean, default: false } }
    Workspace: { name: X-Draqen-Workspace, in: header, required: false, schema: { type: string }, description: Workspace slug or id; default is the token's active workspace }
    IdempotencyKey: { name: Idempotency-Key, in: header, required: false, schema: { type: string, minLength: 1, maxLength: 255 }, description: Honoured 24 h on POST and PATCH }
    RequestIdHeader: { name: X-Request-Id, in: header, required: false, schema: { type: string, maxLength: 64, pattern: '^[A-Za-z0-9_.-]+$' } }
  headers:
    X-Request-Id: { schema: { type: string } }
    X-RateLimit-Requests-Limit: { schema: { type: integer, format: int64 } }
    X-RateLimit-Requests-Remaining: { schema: { type: integer, format: int64 } }
    X-RateLimit-Requests-Reset: { schema: { type: integer, format: int64 }, description: UTC epoch ms }
    X-RateLimit-Complexity-Limit: { schema: { type: integer, format: int64 } }
    X-RateLimit-Complexity-Remaining: { schema: { type: integer, format: int64 } }
    X-RateLimit-Complexity-Reset: { schema: { type: integer, format: int64 } }
    X-Complexity: { schema: { type: number } }
    Retry-After: { schema: { type: integer }, description: Seconds }
    Idempotent-Replay: { schema: { type: boolean } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string, format: uri }
        code: { type: string }   # OPEN string (D-14): the cross-cutting codes are listed in 12-api-conventions section 7 and generated from this file; clients tolerate unknown values. Not an enum.
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { $ref: '#/components/schemas/FieldError' } }
        extensions: { type: object, additionalProperties: true }
    FieldError:
      type: object
      required: [path, message, code]
      properties: { path: { type: string }, message: { type: string }, code: { type: string }, message_key: { type: string } }
    GateFailed:
      allOf:
        - $ref: '#/components/schemas/Problem'
        - type: object
          properties:
            code: { const: gate_failed }
            extensions:
              type: object
              required: [gate]
              properties:
                gate:
                  type: object
                  required: [rule_id, message, missing]
                  properties:
                    rule_id: { type: string, format: uuid }
                    message: { type: string }
                    missing: { type: array, items: { type: object, required: [field, reason], properties: { field: { type: string }, reason: { type: string } } } }
    PageInfo:
      type: object
      required: [has_next_page, has_previous_page]
      properties:
        has_next_page: { type: boolean }
        has_previous_page: { type: boolean }
        start_cursor: { type: [string, "null"] }
        end_cursor: { type: [string, "null"] }
        total_count: { type: [integer, "null"] }
    MutationResult:
      type: object
      required: [success, last_sync_id]
      properties:
        success: { type: boolean }
        last_sync_id: { type: integer, format: int64 }
    Health:
      type: object
      required: [status]
      properties:
        status: { type: string, enum: [ok, degraded, down] }
        version: { type: string }
        db: { type: object, properties: { mode: { type: string, enum: [rds, rds-proxy, neon] }, reachable: { type: boolean }, latency_ms: { type: integer }, pool_in_use: { type: integer }, pool_max: { type: integer } } }
        migrations: { type: object, additionalProperties: { type: string }, description: Head version per module (deep only) }
        queue: { type: object, properties: { mode: { type: string, enum: [postgres, sqs] }, outbox_lag_s: { type: integer } } }
    Version:
      type: object
      required: [version, api_version, git_sha]
      properties:
        version: { type: string }
        api_version: { type: string, example: v1 }
        git_sha: { type: string }
        built_at: { type: string, format: date-time }
        min_compatible_release: { type: string }
  responses:
    Unauthenticated: { description: Missing or invalid credentials, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Forbidden: { description: Not allowed, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    NotFound: { description: Not found or not visible, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    ValidationFailed: { description: Invalid request, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Conflict: { description: Version conflict (body carries the current object in extensions.current) or idempotency conflict, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    GateFailed: { description: A workflow gate failed, content: { application/problem+json: { schema: { $ref: '#/components/schemas/GateFailed' } } } }
    RateLimited:
      description: Rate limit or request cost exceeded
      headers:
        Retry-After: { $ref: '#/components/headers/Retry-After' }
        X-RateLimit-Requests-Limit: { $ref: '#/components/headers/X-RateLimit-Requests-Limit' }
        X-RateLimit-Requests-Remaining: { $ref: '#/components/headers/X-RateLimit-Requests-Remaining' }
        X-RateLimit-Requests-Reset: { $ref: '#/components/headers/X-RateLimit-Requests-Reset' }
        X-RateLimit-Complexity-Limit: { $ref: '#/components/headers/X-RateLimit-Complexity-Limit' }
        X-RateLimit-Complexity-Remaining: { $ref: '#/components/headers/X-RateLimit-Complexity-Remaining' }
        X-RateLimit-Complexity-Reset: { $ref: '#/components/headers/X-RateLimit-Complexity-Reset' }
      content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } }
    EntitlementRequired: { description: Plan does not include the feature (extensions.feature), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Gone: { description: sync_expired, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Internal: { description: 'Unexpected error (generic message, request_id only)', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
security:
  - bearerAuth: []
```
Operation notes: `/health` shallow answers in < 5 ms with no DB call (Lambda warm check); `deep=true` runs `db.Prober`, outbox lag and migration head (public but IP rate limited at 60/min, returns no hostnames). `/version` is static. Both: no workspace, no cost accounting, no idempotency. `GET /v1/instance/health` (F25, atom `instance.health.read`) is the detailed variant.

## 5. Events, notifications, webhooks, realtime

F00 emits **no business events**; it provides the machinery and emits these operational catalogue events (instance events have `workspace_id` null, `sync_id` null):

| Event | When | Source |
|---|---|---|
| `system.outbox_lag_alert` | relay `lag_seconds` above threshold (10 min unrelayed row) | `events.Relay` health tick (`tick-health`) |
| `system.dlq_message_received` | SQS DLQ record / `jobs.state='dead'` | `queue` adapters (addendum F00.2 adds `adapter`) |
| `system.health_changed` | prober transition (`db`,`queue`,`storage`,`email`,`realtime`; addendum adds `migrations`,`outbox`) | `db.Prober`, relay |
| `system.partition_maintained` | daily partition job | `platform/partition` job `platform.maintain_partitions` (06 14.3 data) |
| `system.migration_applied`, `system.migration_failed`, `system.config_reloaded` | new, `catalogs/addenda/F00-events.md` | `platform/migrate`, `platform/bootstrap` |
| `setting.updated`, `setting.locked`, `setting.unlocked` | `settings.Service.Set/Reset/Lock` (catalogue 3 plus 03 addenda) | `platform/settings` |
| `config_version.published`, `config_version.restored`, `config_draft.discarded` | `config.Engine` | `platform/config` |
| `job.started`, `job.completed`, `job.failed` (and ephemeral `job.progress`) | `jobs` runner when `job_kinds.event_kind` is set | `platform/jobs` |
| `usage.limit_warning`, `usage.limit_reached`, `usage.limit_cleared` | `usage.Meter` flush crossing 80/95/100 % (idempotent through `usage_events` unique key) | `platform/usage` |
| `rate_limit_override.set/removed` | owned by 06/F25 (not F00) | n/a |

Consumed: `config_version.*`, `authz.invalidated`, `setting.updated`, `entitlement.changed`, `plan.changed`, `license.updated`, `role.published` via queue `events-config` handler `cache.Invalidate` (F00 implements: drops authz snapshots, effective settings, entitlements, flags caches and bumps in-process epochs; also serves SSE channel `sys` payloads to `stream`). Webhooks/notifications are not touched by F00. Realtime: F00 writes `change_log` through `Unit`; the `stream`/poll endpoints are F17's.

## 6. Permissions and visibility

- Atoms: none new (`catalogs/addenda/F00-permissions.md`). F00 **enforces** every `x-permissions` declared by modules through `authz`, plus: `instance.health.read` (F25's health endpoint uses the F00 prober), `authz.explain.self`/`authz.explain.any` (for `Explain` and `extensions.why`), `security.level.override` (L1b), `team.private.view_all` (admin pickers only).
- Scopes: workspace, team, project, issue_type, customer, label as in 01 3.0; transitions and fields travel inside dynamic atoms.
- Member types: internal/customer/guest ceiling is step 3 of resolution (cannot be bypassed); customers and guests never get open-by-default families, never the L1b override; `app.member_type` is `internal` for all workers and system actors.
- Visibility: `visibility.Composer` is the only way modules build list/get/count/search SQL for entities with a read atom; single GET returns 404 for invisible rows; counts and aggregates use the same fragment.
- Audit level: denied checks of `security`-level atoms audited (`outcome='denied'`); every `events.Event` of an `AU` type must carry `Audit` (Emit fails otherwise); `audit_log.level` from the permission catalogue.
- View-as: the middleware refuses any non-GET when `ViewAsID` is set (`403 forbidden`, reason `view_as_write_blocked`) and increments `view_as_sessions.blocked_write_count` through 01's hook.

## 7. Business rules and edge cases

| ID | Rule (each has a named test `TestRULE_n_...`) | i18n key |
|---|---|---|
| RULE-1 | Every authenticated route has non-empty `x-permissions` (or `x-auth: public|signed|instance`); the router refuses to boot when an `operationId` has zero or two handlers. | n/a (boot) |
| RULE-2 | A tenant transaction without GUCs fails: a query on an RLS table inside `WithTx` before `set_context` raises `unrecognized configuration parameter "app.workspace_id"`; the DB layer always calls `set_context` first and the test `TestRLS_NoContext` runs every tenant table. | `error.internal` |
| RULE-3 | GUC values are validated: `app.workspace_id` uuid or the tx aborts; `app.member_type` in {internal, customer, guest}; `app.actor_type` in the S9 list; workers/system always `internal`. Parameterised only; `rawsqllint` rejects the strings `app.workspace_id`, `set_config(` and `SET LOCAL` outside `internal/platform/db`. | n/a |
| RULE-4 | Context never leaks across pooled connections: `set_config(...,true)` only; after commit the next tx on the same connection sees no workspace (test with pool size 1 in all three DB modes' exec modes). | n/a |
| RULE-5 | `authz.Can` returns identical decisions to the 01 4.2 table-driven suite (>= 300 cases: layers 1-12, deny-wins at any scope, expired assignment, member-type ceiling, API key scope clamp, view-as intersection, open-by-default closed fields, transition ACL); `Plan` and `Can` agree on every row of a 1k-issue fixture (property test). | `authz.error.*` |
| RULE-6 | Visibility composition order is `L1, L1b, L1c, L2, L3`; omitted layers render nothing; `DenyAll` short-circuits to an empty page without a query; invisible single resources return 404, never 403; counts equal the number of visible rows. | `error.not_found` |
| RULE-7 | Security-level layer (L1b): restricted issue invisible to non-members in list, count, search and aggregate; override requires `security.level.override` and setting `security.admins_see_all`; override reads audited once per (actor, level, 5 min), writes always. | `security.error.restricted` |
| RULE-8 | the epoch pair is read per transaction by `app.set_context`; a role change committed before a transaction starts is effective in that transaction (no stale snapshot beyond the pair read); cache TTL hard cap 60 s even without a bump. | n/a |
| RULE-9 | One mutation = one transaction = one `sync_id` (`Unit` allocates lazily on the first Emit; none if nothing is emitted; reads never allocate). Rolled-back transactions leave no gap and no outbox/change_log rows. | n/a |
| RULE-10 | `Unit.Emit` rejects unknown types, missing IK, `workspace_id` different from the GUC workspace, and payloads without `v`; AU types without `Audit` fail; > 16 KB text truncated with `text_truncated=true`; > 200 KB spills to S3 `payload_ref`. | n/a |
| RULE-11 | Outbox relay is at-least-once: a crash after publish and before `relayed_at` republishes; consumers claim `consumer_inbox` or their natural unique key; replaying 10,000 events yields identical consumer state. | n/a |
| RULE-12 | `change_log` has one row per (entity, transaction) even if the transaction emitted several events for that entity (coalesced; last action wins: create+update = create, update+remove = remove). | n/a |
| RULE-13 | Idempotency: same key + same body replays the stored response with `Idempotent-Replay: true` (status and body identical); same key + different body = 409 `idempotency_key_reuse`; concurrent duplicate = 409 `request_in_progress` + `Retry-After: 1`; a 5xx releases the claim; key reuse across workspaces or credentials is independent; a response of an `x-reveal-once` operation is never stored and replays as 409 `replay_unavailable`; an issue-family replay re-reads under the caller's predicate and a batch retry replays committed chunks. | `error.idempotency_key_reuse`, `error.request_in_progress` |
| RULE-14 | `expected_version` mismatch = 409 `conflict` with the current object in `extensions.current`; omitted = last write wins (documented per endpoint). | `error.conflict` |
| RULE-15 | `gate_failed` is always 422 with `extensions.gate.{rule_id,message,missing[]}`; the transaction is rolled back; the same request retried with the missing fields succeeds atomically (module contract, tested with a fake `GateService`). | `gate.failed` |
| RULE-16 | Rate limits: numbers and headers exactly 12 section 8; request cost estimate > 10,000 is rejected before execution (`cost_exceeded`); `Remaining` never negative; `Reset` in epoch ms; unauthenticated limited per IP; first-party UI bucket separate; plan multipliers applied; internal plan >= Enterprise. | `error.ratelimited`, `error.cost_exceeded` |
| RULE-17 | Entitlements fail closed: unknown key = false; limit keys with no row = 0 (feature_registry default); `entitlement_required` carries `extensions.feature`; downgrades never delete data (06 13.4); cache TTL <= 60 s and invalidated by `entitlement.changed`. | `error.entitlement_required` |
| RULE-18 | Settings resolution = 03 4.3: default -> instance cap -> workspace -> role -> team ancestors (honouring `inherit_flags`) -> user; an upper lock stops the walk; writing under a lock = 409 `setting_locked`; clamps by `instance_max`; value validated against `json_schema`; scope must be in `setting_defs.scopes`; plan gate through `feature_key`. | `error.setting_locked` |
| RULE-19 | Registry integrity: duplicate keys across modules, defaults violating their schema, or a key referenced in code but missing from the registry fail `dq lint` and boot. | n/a |
| RULE-20 | Config publish is atomic (03 4.4): draft `FOR UPDATE`, base-version check (409 + `conflicted`), validation re-run, applier in the same tx, `config_versions` insert, epoch bump, `config_version.published`; any failure leaves live config untouched and the draft `open`. One open draft per subject (unique partial index). Plans without `draft_publish` use `DirectPublish`. | `config.error.conflicted` |
| RULE-21 | Migrations: never edit a merged file (checksum mismatch aborts), expand files cannot contain `DROP`, `ALTER ... DROP COLUMN`, `ALTER COLUMN ... SET NOT NULL` (allowed only in a contract file, or on a table created in the same file; the earlier prior-backfill marker is dropped, as built by U06), or type-narrowing; contract files run only when `min_compatible_release` of the target release > the release that introduced the dependent expand; `CREATE INDEX` on non-empty tables must be `CONCURRENTLY` in a `-- +notx` file; every table with `workspace_id` must have RLS enabled+forced, a `unique(workspace_id,id)` and composite FKs (schema lint `TestSchemaLint`). **Partitioned tables (batch 4, U80):** Postgres refuses a unique constraint without the partition key, so on a partitioned table the tenant unique is `unique (workspace_id, id, <partition key>)` (RANGE key, e.g. `created_at` or `processed_at`) and `migrationlint` accepts exactly that form (pair plus the partition key columns; another third column, a fourth column, no `id`, or the triple on an unpartitioned table is refused); every partition, including those the partition job creates later, must ENABLE and FORCE RLS (migration `20260101000200_partition_force_rls.sql`; testdb checks every partition). | n/a |
| RULE-22 | Queue: a job is claimed by exactly one worker (SKIP LOCKED + state check); expired `locked_until` rows are re-queued by the reaper; `attempts > max_attempts` => `dead` + `system.dlq_message_received`; jobs with equal `group_key` in one queue never run concurrently (Postgres mode); a job enqueued in a rolled-back tx does not exist. **As built (batch 5, U14):** group serialisation is an advisory transaction lock over an injective key (queue, workspace or an explicit NULL marker, group) taken inside the claim transaction plus a gate re-check in a fresh statement, so groups run one at a time in commit order; an attempt is charged when a claim's payload cannot be read (see 2.2 `platform/queue`); after a lease expires the old handler may still be alive and can overlap the next job of its group (the fence is on the row, not on external effects), so handlers must be idempotent and cancel on a lost lease: how this reads against the "never run concurrently" wording is an owner decision (proposal: say at-least-once with a row fence). | n/a |
| RULE-23 | Workers set context before touching tenant rows: `ForJob` sets `member_type=internal`, `actor_type` from the origin (`rule`, `import`, `sync`, `system`), chain depth+1, never the original user's member type (loop guard and privilege rule). | n/a |
| RULE-24 | Small-files lint: `handler_*.go` <= 80 non-blank non-comment lines, other files <= 150, tests <= 150; one exported handler per `handler_<op>.go`; no `util.go`/`helpers.go` with > 3 functions; function > 100 lines fails, > 60 warns; generated dirs excluded; allow-list requires `reason:`. | n/a |
| RULE-25 | No wall clock or randomness shortcuts in business code: `time.Now`, `rand.*`, `uuid.New()` outside `clock`/`ids` fail semgrep/`clocklint`. | n/a |
| RULE-26 | Request bodies: 1 MiB cap (413 `validation_failed`, key `error.body_too_large`), JSON strict (unknown fields rejected on writes), `Content-Type: application/json` required, UTF-8 validated; path params are validated as uuid/identifier before handlers run. | `error.body_too_large` |
| RULE-27 | CORS: per-workspace allow-list, `Access-Control-Allow-Origin` echoes only an allowed origin, `Vary: Origin`; credentials are never allowed; preflight answered without auth and without DB. | n/a |
| RULE-28 | Problem bodies never contain SQL, stack traces, other tenants' ids or secrets; 500 includes only `request_id`; 404 vs 403 follows 6; error messages are localised from `MessageKey` using the actor's language, English fallback. | `error.internal` |
| RULE-29 | Observability: `observability.level` hot reload within 60 s without restart; at `minimal` only slog JSON + core alarms metrics; log lines never include tokens, API keys, email bodies or rich text; PII fields hashed (`user_id` kept, email hashed). | n/a |
| RULE-30 | Feature flags: stable assignment (`hash(key, workspace_id or user_id) mod 100 < rollout_percent`); a flag past `expires_at` is reported by lint; flags never gate security checks or entitlements. | n/a |
| RULE-31 | Lambda adapter: no goroutine outlives the invocation without being awaited (usage and rate-limit flush happen before the response returns on `api`; adapters call `Flush` in a deferred step); cold start constructs no DB connection; response streaming only on `x-pin: stream`. | n/a |
| RULE-32 | `dq dev` and `dq up` produce the same behaviour for the same seed: same migrations, same seed profile, same registry; differences are limited to Lambda wrapping and emulated AWS services. | n/a |

Concurrency notes: `workspace_sync` row lock serialises writers per workspace (accepted, 06 9.5; hotspot option documented there); team counters and gates are owned by modules; idempotency claim uses `INSERT ... ON CONFLICT DO NOTHING` and a 2 s `lock_timeout`; the usage buffer is per process and flushed on invocation end, so overshoot is bounded by instances x flush window.

## 8. Backend design

### 8.1 Package layout (small-files rule: one handler per file, <= 80 lines; shared <= 150)
```
draqen-api/
  cmd/
    server/main.go            # net/http adapter (containers, Cloud Run, on-prem, dq dev)
    lambda/main.go            # API Gateway HTTP API v2 / Function URL adapter (function `api`, `stream` via x-pin)
    worker/main.go            # --role=events|jobs ; Postgres queue consumer or SQS Lambda handler (build tag lambda)
    scheduler/main.go         # Lambda `scheduler` (EventBridge Scheduler target) and container ticker
    dq/                       # developer CLI (section 8.13)
  contract/                   # platform.yaml (this doc) + one yaml per module; merged to openapi.yaml
  db/migrations/<module>/     # yyyymmddHHMMSS_<name>.sql ; .contract.sql for contract phase ; modules.yaml
  internal/
    gen/                      # routes_gen.go, eventcat/, permcat/, sqlc/, oapi types (excluded from lint)
    platform/
      clock/ ids/ fracindex/ sqlb/
      reqctx/ apperr/ obs/
      db/            open.go modes.go pool.go tx.go read.go prober.go ctxguc.go retry.go
      migrate/       runner.go plan.go lint.go checksum.go notx.go
      authz/         can.go gates.go ceiling.go credential.go assign.go scopematch.go deny_allow.go open_default.go plan.go snapshot.go explain.go cache.go
      visibility/    composer.go l1_teams.go l1c_org.go l2_member.go l3_permission.go temp_join.go override.go entities.yaml
      router/        table.go mount.go request.go response.go mw_recover.go mw_requestid.go mw_obs.go mw_bodycap.go mw_cors.go mw_auth.go mw_tenancy.go mw_ratelimit.go mw_entitlement.go mw_idempotency.go mw_validate.go mw_problem.go page.go cursor.go
      tenancy/ events/ queue/ jobs/ scheduler/ idempotency/ entitlements/ usage/ flags/ ratelimit/ settings/ config/ partition/ bootstrap/
      adapters/      apigw.go sqs.go eventbridge.go http.go lambdaenv.go
      testkit/       server.go testdb.go fakes.go seed_hook.go
  tools/
    gen/{routes,eventcat,permcat,registry}/   # code generators (main packages)
    lint/{smallfiles,visibilitylint,authzlint,rawsqllint,clocklint,flaglint,migrationlint}/
```

### 8.2 Request lifecycle (pseudocode of what the chain does)
```
func serve(w, r):
  route, params := table.Lookup(r.Method, r.URL.Path)          # radix tree built once at init from router.Routes; 404 problem if none; 405 with Allow
  meta := Meta{RequestID, Clock, ChainID: new, Origin: from User-Agent/ X-Draqen-Client (ui|api|mcp|cli)}
  actor := Authenticator.Authenticate(r)                       # skipped for public
  res   := Tenancy.Resolve(actor.principal, r.Header[X-Draqen-Workspace])   # skipped for public/instance
  ctx   := reqctx.With(actor, meta)
  est   := ratelimit.Estimate(route.Cost, r.URL.Query())
  if rl, err := Limiter.Admit(ctx, subject(actor), route, est); err != nil: write problem + rl headers
  if route.Entitlement != "": entitlements.Check(...)
  if route.Idempotent && key != "": h := idem.Begin(...) ; if h.Replay != nil: write stored; return
  validate request vs OpenAPI (kin-openapi, compiled lazily and cached per route)
  resp, err := handler(ctx, &Request{...})                     # handler calls authz.Require, db.WithTx, events.Unit
  actual := meta.Cost.Total() or est
  Limiter.Settle(ctx, subject, actual, est)
  if err: problem := apperr.Wrap(err); if 5xx: idem.Release(...)
  else:   idem.Complete(...) for idempotent routes
  write headers: X-Request-Id, X-RateLimit-*, X-Complexity, Deprecation (from route), Idempotent-Replay
  usage.Flush + ratelimit.Flush deferred (Lambda adapter awaits)
```
Transactions: **handlers own the transaction** (`db.WithTx`), middleware never holds one; the only pre-handler DB reads are cached lookups (token, workspace, membership, epoch pair, entitlements) executed as tiny read-only txs that set GUCs. External calls (SQS, S3, email, HTTP) never happen inside a tx; they go through `tx.OnCommit` (best effort) or the outbox.

### 8.3 `db.WithTx` algorithm
```
func (d *dbImpl) WithTx(ctx, opts, fn):
  pool := d.app; if opts.System { pool = d.system }       # system pool absent on api profile -> error at call site
  attempt := 0
  loop:
    ctx2, cancel := context.WithTimeout(ctx, opts.Timeout or default)
    tx := pool.BeginTx(ctx2, pgx.TxOptions{IsoLevel, AccessMode})
    if !opts.System:
        a := actor(ctx) ; if opts.Workspace != Nil { a = a.System(opts.Workspace) }
        SELECT app.set_context($1,$2,$3,$4)  -- ws, user (null when Nil), member_type, actor_type  (validated in Go first)
    err := fn(ctx2, wrap(tx))                              # events.Unit.Flush is invoked here if a Unit was begun
    if err == nil: err = tx.Commit(ctx2)
    else tx.Rollback
    if isSerialization(err) && attempt < opts.Retry: attempt++; sleep jittered 20ms*2^attempt; continue
    if err == nil: run OnCommit hooks (recover panics, log)
    return err
```
`Read` = `WithTx{ReadOnly:true, Retry:0}` sharing the same GUC step. A `*pgxpool.Pool` is never exposed outside `platform/db`.

### 8.4 Visibility SQL: hot query shape (issues list) and indexes it relies on (02 owns indexes)
```sql
SELECT i.id, i.identifier, i.title, i.status_id, i.priority, i.updated_at
FROM issues i
WHERE i.workspace_id = $1 AND i.deleted_at IS NULL AND i.archived_at IS NULL     -- RLS also enforces workspace
  AND i.team_id = ANY($2)                                                     -- L1 (omitted for admins with all teams)
  AND (i.security_level_id IS NULL OR EXISTS (...security_level_members...) OR $3)  -- L1b
  AND <L2 customer branch only when member_type <> 'internal'>
  AND <L3 permission plan>
  AND (i.updated_at, i.id) < ($4, $5)                                         -- keyset after
ORDER BY i.updated_at DESC, i.id DESC
LIMIT $6;                                                                     -- first+1
```
Indexes (02): `(workspace_id, team_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL`, `(workspace_id, security_level_id) WHERE security_level_id IS NOT NULL`, `security_level_members (workspace_id, level_id)`. Budget: p95 < 150 ms at 1M issues (15). Test: `EXPLAIN` snapshot test asserts no Seq Scan on `issues` for the composed query on the `large` seed.

### 8.5 Cursor encoding (all list endpoints)
`cursor = base64url(json{v:1, k:[sort_value, id], o:"updated_at", dir:"desc", f:fnv64(filter+order)})`; HMAC-less (opaque, not secret), but a cursor whose `f` hash differs from the request's filter/order is rejected (`validation_failed`, `error.cursor_mismatch`). `Pagination.Keyset(columns...)` returns SQL fragment and args (`(col, id) < ($n, $m)`), `Page[T](rows, first)` slices `first+1` rows and builds `page_info`. Never OFFSET.

### 8.6 Migration runner (`platform/migrate`, CLI `dq migrate`)
- Layout: `db/migrations/<module>/<yyyymmddHHMMSS>_<name>.sql` (expand, default) and `<...>_<name>.contract.sql` (contract). Header comments: `-- +module: issues`, `-- +phase: expand|contract`, `-- +depends: identity@20260301000000` (optional cross-module), `-- +notx` (no transaction; required for `CREATE INDEX CONCURRENTLY`), `-- +release: 1.4.0` (release that introduces it, filled by the lint from the PR's changelog entry). Up/down: only `-- +goose Up` is mandatory; `Down` is provided for expand migrations (used by test rehearsal), forbidden for contract migrations.
- Module order from `db/migrations/modules.yaml` (topological): `platform -> identity -> config(03) -> issues -> workflow? ...` (each module lists `depends`; cycles fail). Within one run: all modules' pending **expand** files in module-order then timestamp order; **contract** files only with `dq migrate up --contract` and only when every running release satisfies `min_compatible_release`.
- Mechanics: advisory lock `pg_try_advisory_lock(hashtext('draqen-migrate'))` as built (session lock allowed because it uses `MigrateDSN` direct; ci-cd.md and A09 earlier said `727274`: a different key does not serialize against this one, so every entry point must use this one, proposal awaiting owner); the connecting role is `draqen_migrate` (DEC-1) or `draqen_owner` (ADR-011), nothing else (`CheckRole` allow-list; `draqen_migrator` is dropped); session timeouts are positive duration literals and zero is allowed only in a `-- +notx` file marked `-- +long-running: reason`; one transaction per file except `-- +notx`; `schema_migrations` row inserted in the same tx (dirty flag for notx files, a dirty row blocks all further runs until `dq migrate repair`); checksum compared for applied files (mismatch aborts with the diff); out-of-order timestamps allowed only if the version is not yet applied and every module dependency is satisfied.
- Boot behaviour: `cmd/server` and `dq dev` run `migrate up` (expand only) at start when `MIGRATE_ON_BOOT=true` (default true in dev/compose, false on Lambda; Lambda deploys run a CDK custom resource `dq migrate up` before traffic shift).
- Lint (`tools/lint/migrationlint`, also run in CI stage 1): rules of RULE-21; per-file statement classification by a cgo-free tokenizer that fails closed on anything it cannot classify (`pg_query_go` was not adopted; owner may still approve it); `SET NOT NULL` only in contract files; a tenant policy only in the exact DEC-1 form; closed role and grant matrix; runs `migrate.Load` too (duplicate versions); `-base` is optional, so CI (U77) must pass `-base origin/main` after fetching main; verifies `-- +module` equals folder; refuses edits to files already on `main` (git diff against base); checks every new tenant table lists RLS+FORCE policy and composite FKs; checks monthly-partitioned tables are registered in `partition_registry` seed. **As built (batch 5, U81):** the lint requires `UNIQUE (workspace_id, id)` on every table that has `workspace_id`, so U81 added a surrogate `id` to tenant tables that data-model 06 keys by a natural primary key (see the convention decision proposal in data-model 06 and 98).
- N-1 compatibility test (CI stage 4): apply head migrations, run the previous release's integration suite against the new schema (expand-only guarantee); contract migrations tested separately against N.
- Events: `system.migration_applied` / `system.migration_failed` (addendum).

### 8.7 Settings framework internals
Registry: each module owns `internal/<module>/registry/settings.yaml` (03 3.29 shape; U41 merges and validates schemas and defaults into `internal/gen/registries_gen.go`, which `settings.Load` embeds; the earlier per-module `settings/registry.json` path is superseded, owner to confirm). At boot `settings.Load` merges, validates, and **upserts into `setting_defs` as `draqen_system`** (insert new keys; update changed metadata; set `deprecated_at` for removed keys; never delete). Resolution reads one map per `(workspace, settings_epoch)` with one query (`SELECT scope_type, scope_id, key, value, is_locked FROM settings WHERE workspace_id=$1`), cached up to 60 s and dropped on `setting.updated`; user-scope rows are loaded lazily per user (`WHERE scope_type='user' AND scope_id=$u`). Write path checks, in order: key exists; `scope_type in def.scopes`; plan gate (`feature_key` via entitlements); schema validation (`santhosh-tekuri/jsonschema/v6`, compiled once); `instance_max`; lock chain (`409 setting_locked` + `extensions.locked_at`); then upsert with `version+1`, `config.Bump(..., "settings")`, `events.Unit.Emit(setting.updated)` (AU when `is_sensitive`).

### 8.8 Config engine internals
Follows 03 4.4 verbatim; generic parts live in `platform/config`: draft CRUD with optimistic `version`, validation orchestration (sync under 200 KB, otherwise job `config.validate_draft`), three-way merge for rebase (`json-patch` diff of `base_snapshot` vs `live` vs `draft`, conflicts reported by JSON pointer), version numbering `1..n` per `(domain, subject)`, RFC 6902 diff via `evanphx/json-patch`, checksum sha256 of the canonical snapshot (RFC 8785), pruning job `config.prune_versions` (keep 50 or 12 months), publish pseudo-code:
```
Publish(id):
  d := SELECT * FROM config_drafts WHERE id=$1 FOR UPDATE ; require status=open
  UPDATE config_drafts SET status='publishing'
  live := domain.Snapshot(); cur := max(version) ; if cur != d.base_version -> status='conflicted'; return Conflict
  v := domain.Validate(d.document) ; if !v.OK -> status='open'; return Validation error (422 validation_failed)
  applied := domain.Apply(tx, unit, ws, subject, live, d.document)        # object-level events emitted with origin publish
  INSERT config_versions(version=cur+1, snapshot=d.document, diff=applied.Diff, checksum, source='publish')
  UPDATE config_drafts SET status='published', published_version_id=...
  for e in applied.Epochs: Bump(e)
  unit.Emit(config_version.published{...}) ; audit row
  jobs.Enqueue("config.recompute_effective", ...) via outbox (post-commit)
```

### 8.9 Outbox relay and queue adapters
```
relay loop (container: goroutine with advisory-lock lease in outbox_relay_state; Lambda: scheduler tick + post-commit kick):
  tx(System): SELECT id, created_at, type, ordering_key, topics, envelope FROM outbox
              WHERE relayed_at IS NULL AND (next_attempt_at IS NULL OR next_attempt_at <= now())
              ORDER BY workspace_id, sync_id, seq FOR UPDATE SKIP LOCKED LIMIT 100
  for each row: for topic in topics: queue.Publish(Message{Queue: topic, Kind:"event.dispatch", WorkspaceID, GroupKey: ordering_key, DedupeKey: id+":"+topic, Payload: {outbox_id,type}})   # ref only when > 200 KB or SQS limit
  UPDATE outbox SET relayed_at=now() WHERE id IN (...) ; on publish error: attempts++, next_attempt_at = now()+backoff(attempts) (cap 5 min)
  lag metric = now() - min(created_at) of unrelayed; > 10 min emits system.outbox_lag_alert
```
Postgres adapter: `Publish` inserts `jobs` rows (`kind='event.dispatch'`); **as built (PR #51, Dec 1 2026) the tenant jobs are written by `draqen_app` in a transaction of their own and the system role marks `relayed_at` afterwards, so delivery is at least once with dedupe (`ModeDeduped`), NOT atomic with the mark**: the queue dedupe key (outbox id and topic) or the 24 hour consumer inbox absorbs a republish after a failure between the two commits (`events/ROLES-GRANTS.md`, 2.2 follow-up paragraph). Tenant envelopes are read through `ops.read_outbox_envelope`, never by a direct `SELECT` on `outbox`. SQS adapter: `SendMessageBatch` then mark (at-least-once). `topics` come from the generated route table (events.md 5.1); `events.Consumer` handlers are invoked by `adapters.SQSHandler` (Lambda) or `queue.Subscribe` (container) with the same `Handler` signature. Partial batch failures: SQS adapter returns `batchItemFailures`; handlers run per message with `context` timeout = remaining Lambda time - 2 s. DLQ: queue redrive `maxReceiveCount` from events.md 5.1; the adapter on `Attempt >= max` writes `system.dlq_message_received` before returning failure.

### 8.10 Rate-limit and usage buffers
Process-local `buckets map[subjectKey]*localBucket` with `level, capacity, pendingDelta, lastFlush`; `Admit` computes `level' = max(0, level - leak*(now-t)) + estimate` locally against the last merged level and rejects over capacity; `flush` (every 1 s, every 25 requests, or end of invocation) issues one multi-row upsert as in 06 13.8 and refreshes local levels from `RETURNING`. Lambda invocations call `Flush` after the response is written but before the handler returns (adds one DB round trip only when `pendingDelta != 0` and (25 requests or 1 s) elapsed; otherwise flush is deferred to the next invocation, bounded by 5 s idle via the extension-less "next invocation or shutdown" rule). Failure of the limiter store **fails open for authenticated traffic for at most 60 s** with the `ratelimit.store_failopen` metric and the alarm `ratelimit_store_error`, then limits drop to 50 percent (F19 RULE-47 and owner batch 18 R2-X6 are binding; they replace the earlier five-minute default of D-F00-5, as built in U19, batch 5); unauthenticated traffic fails closed for every method (as built; the earlier text said only `/v1/*` write routes). `api_usage_hourly` and `usage_counters` ride the same flush.

**As built (PR #51, Dec 1 2026):** the system role has no privilege on `rate_limit_buckets`; the merge above is the body of `ops.limiter_merge_bucket` (one bucket per call, row locked before the clock is read, `updated_at` never moves back, 23505 when the key belongs to another workspace) and the lease read is `ops.limiter_read_bucket`. The multi-row upsert shape of 06 13.8 is therefore NOT available to the store: how U97 batches several buckets per flush is open (UNVERIFIED, decided in U97). No Postgres store exists yet (U97).

### 8.11 Adapters
- `adapters/apigw.go`: converts API Gateway HTTP API v2 payload (`events.APIGatewayV2HTTPRequest`) to `http.Request` and back (own 150-line converter, no third-party proxy lib to keep the binary small); handles base64 bodies, `cookies` (ignored), `requestContext.http.sourceIp` (trusted `X-Forwarded-For` only from API Gateway), Function URL variant; response streaming (`stream` function) via `lambda.NewHandlerWithOptions` streaming mode behind build tag `stream`.
- `adapters/sqs.go`: `SQSHandler(consumers) func(ctx, events.SQSEvent) (events.SQSEventResponse, error)`; resolves `outbox_id` payloads to envelopes (one query per batch `WHERE id = ANY`), calls `Consumer.Handle`, collects `batchItemFailures`.
- `adapters/eventbridge.go`: `{"tick":"tick-sla","due":"RFC3339"}` -> `scheduler.Handle`.
- `adapters/http.go`: `cmd/server` mux with graceful shutdown (SIGTERM -> `Shutdown(25s)`, flush usage/limiter/relay), `/v1/health`, pprof on `127.0.0.1:6060` only when `PPROF=true`.
- `testkit.Server`: `httptest.Server` around the same router with a fake clock, deterministic ids, in-memory `Queue`, `testdb` Postgres, `authz` with a fixture snapshot builder; helper `Do(t, actor, method, path, body)` returns decoded response and asserts the problem schema.
- Binary budget per function (ci-cd): `api` <= 25 MB zipped; `worker-events` <= 20 MB. Build tags keep SQS/EventBridge and OTel out of `cmd/server`; the AWS SDK modules imported per function only (`sqs`, `s3`, `ssm`).

### 8.12 Configuration (env, loaded by `bootstrap.Load`)
| Env | Meaning | Default |
|---|---|---|
| `DB_MODE` | `neon` / `rds` / `rds-proxy` / `pg` | `neon` (Lambda), `pg` (container profile) |
| `DB_APP_DSN`, `DB_SYSTEM_DSN`, `DB_AUTH_DSN`, `DB_MIGRATE_DSN` | DSNs (or `DB_*_SECRET_ARN`/SSM path resolved at cold start, cached) | required per profile |
| `DB_POOL_MAX`, `DB_POOL_MIN`, `DB_STMT_TIMEOUT` | overrides of the table in 2.2 | by profile |
| `QUEUE_MODE` | `postgres` / `sqs` | `postgres` (container), `sqs` (Lambda) |
| `QUEUE_URL_PREFIX` / `QUEUE_URLS_JSON` | SQS queue names -> URLs (`dq-<stage>-<queue>`) | CDK sets |
| `STAGE`, `RELEASE`, `GIT_SHA` | identity of the build | `dev` |
| `OBS_LEVEL` | `minimal` / `standard` / `full` | `minimal` |
| `S3_BUCKET_FILES`, `S3_BUCKET_EXPORTS`, `AWS_ENDPOINT_URL` | Floci/MinIO override via `AWS_ENDPOINT_URL`; Floci also needs `FLOCI_BASE_URL` set to the mapped port (queue URLs, presigned URLs and function URL hosts embed it) (Spike patch (Nov 19), S1) | |
| `MIGRATE_ON_BOOT` | run expand migrations at start | `true` in dev |
| `FEATURE_FLAGS_JSON` | dev override map | empty |
Secrets come from SSM Parameter Store (free) and are read once per cold start (batched `GetParameters`), never from `instance_config` plaintext. Hot-reloadable (60 s poll of `instance_config` with an advisory-lock claimed `system.config_reloaded`): `observability.level`, `api.rate_limits`, `api.entitlement_status`, `limits.*`. Everything else needs a deploy.

### 8.13 Dev tooling (`cmd/dq`, one command per file)
| Command | Does |
|---|---|
| `dq dev` | `docker compose -f deploy/compose/dev.yml up -d` (Postgres 16 + pgvector, MinIO, Mailpit), runs `dq migrate up`, `dq seed --profile tiny` (first time), then `air` hot reload of `cmd/server` on :8080 with `QUEUE_MODE=postgres`, `cmd/worker` roles events+jobs and the in-process ticker; prints URLs; `--profile small|large`, `--no-seed`, `--reset` |
| `dq up` | starts Floci (`floci/floci` pinned by digest, port 4566), deploys the `dev-local` CDK stack with `AWS_ENDPOINT_URL=http://localhost:4566`, builds arm64 `provided.al2023` zips, seeds; used by integration CI; `dq up --down` stops; documents fallbacks `sam local` for gaps recorded by the Phase 0 spike. **Spike patch (Nov 19), S1 (non-F27 parts; adoption rule decision is proposed, owner to confirm, see ci-cd.md 17):** `dq up` = start Floci (pinned digest, env `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1`, `FLOCI_DOCKER_RESOURCE_NAMESPACE=dqci`, `FLOCI_BASE_URL`) + `cdk bootstrap` (38 s, cache it in a persistent volume) + `cdk deploy` (12 s) + `aws ses create-receipt-rule-set` outside CDK (`AWS::SES::ReceiptRuleSet` is unsupported but reported as created) = 51 s measured; the database is a `pgvector/pgvector:pg16` container (testcontainers or compose), never Floci RDS (no pgvector, `CREATE EXTENSION vector` fails); `dq up --down` also removes the Lambda containers Floci spawned (`POST /_floci/state/reset` leaves them running); websocket URLs use the execute-api host form `ws://{apiId}.execute-api.localhost.floci.io:{port}/{stage}` (the documented path form returns 403) |
| `dq migrate up|down|status|repair|new <module> <name>` | runner of 8.6; `new` scaffolds a timestamped file with headers |
| `dq gen` | runs generators: routes, eventcat, permcat, registry JSON merge, oapi types, sqlc, SDK stubs; `--check` fails on drift (CI) |
| `dq seed --profile tiny|small|large --seed N` | deterministic seed (`testkit/seed`, testing-strategy 4) |
| `dq lint` | smallfiles, authzlint, visibilitylint, rawsqllint, clocklint, flaglint, migrationlint, spectral (if installed) |
| `dq explain-authz --user --atom --scope` | prints `Explain` (dev only) |
Generators: `routes` reads `contract/openapi.yaml` and emits `internal/gen/routes_gen.go` (sorted, stable) and `internal/gen/handlers_stub.go` listing unimplemented operation ids; `eventcat` parses `catalogs/events.md` + `addenda/*-events.md` tables (columns Event, Vis, WH, NT/RL, Other, Keys) into `eventcat.Types[...]{Visibility, IKCode, OrderingCode, Store, AU, Topics}` and topic route table (events.md 5.1); `permcat` parses `catalogs/permissions.md` + addenda into `permcat.Atoms`, member-type ceiling and entitlement keys. **Merged (U03):** the input is the merged YAML produced by `catalogs/tools/merge.py` (it replaces the Markdown parser); `tools/gen/catverify` re-runs the merge on a copy and fails when the committed merged YAML is stale (`-no-verify` opts out). The generated `Event` carries `NotifyRule`, `Consumers`, `Audit`, `AuditNote`, `Topics`, runtime visibility decoded to internal/customer plus `Profile` and `VisNote`; `Topics` is **derived per event** from its codes (events.md 5.1: WH, NT, RL, AN, SY, IX, RU, VM, SLA, PS, CI, SIEM), not looked up in a pattern table (OPEN, proposed keep per-event, awaiting owner). Required sections must be present, unique and non-empty; unknown sections, visibility, consumers, grant vocabulary and duplicate keys fail with file:line. Generated Go is not committed; CI needs a docs checkout and `python3`. Real run: 825 events, 438 atoms, 95 entitlement keys.

### 8.14 Small-files lint spec (`tools/lint/smallfiles`)
Lint loaders fail closed (batch 5, PERF-LINTS #37): `tenantctxlint` and `cachekeylint` load packages once per run from one `go list -deps -export`, hold no package-level state (two module roots, build tags and GOOS/GOARCH are never shared) and exit 2 on any load problem (bad `GOFLAGS`, unusable `GOCACHE`, dependency or scanned-package compile error, missing or corrupt export data, nonexistent package); the source-importer fallback survives only as the reference mode `LINT_SOURCE_IMPORTER`. Repository scan: 36 s and 8 s cold, 2.9 s and 4.7 s warm (about 3 minutes each before). Tolerated, owner decision pending: a `//go:build` file that imports an `internal/gen` package whose directory has no `.go` file (generated, uncommitted; its type errors are ignored; recommendation: keep, and run the lints after generation in CI), and "redeclared in this block" across GOOS-tagged files.
Counts non-blank, non-comment-only lines per `.go` file outside `internal/gen/**`, `*.pb.go`, sqlc output, `testdata/**`. Fails: `handler_*.go` > 80; other files > 150; `*_test.go` > 150; more than one exported `func(ctx, *router.Request)` in a handler file; file named `util*.go`/`helpers*.go` with > 3 funcs; functions > 100 lines (warn > 60); `internal/<module>` files not matching `handler_|service_|repo_|[a-z0-9_]+_test|module|ports|types|errors|doc` prefixes (platform packages exempt from the name pattern, not from the line limits). Allow-list `tools/lint/smallfiles.allow` rows `path | reason: ... | owner: ...` need CODEOWNERS approval and the list must not grow release over release (CI prints the delta). Output format `file:line: rule: message` and exit 1.

### 8.15 Jobs and schedulers owned by F00
| Job kind (queue) | Cadence | Purpose |
|---|---|---|
| `platform.relay_sweep` (tick `tick-outbox`) | 1 min | relay rows unrelayed > 5 s |
| `platform.republish_jobs` (`tick-jobs`) | 1 min | `jobs` queued and not dispatched |
| `platform.reap_jobs` | 1 min | requeue expired `locked_until` |
| `platform.purge_idempotency` (`jobs-maintenance`) | 10 min | `DELETE FROM idempotency_keys WHERE expires_at < now()` in batches of 5k |
| `platform.purge_rate_limit_buckets` | hourly | idle buckets > 2 h |
| `platform.purge_jobs` | hourly | succeeded > 1 day, failed/dead > 14 days |
| `platform.maintain_partitions` | daily 02:00 UTC with `tick-retention` | create 3 months / 7 days ahead, report `system.partition_maintained` |
| `config.prune_versions`, `config.validate_draft` | daily / on demand | 8.8 |
| `platform.flush_usage` | end of invocation / 5 s | metering (not a job row) |
Job kinds are registered in `job_kinds` through the registry seed of 06 section 24.2 (F00 contributes the kinds above under owner `platform`).

### 8.16 Observability contract (details in section 12) and error mapping
Every log line: JSON with `ts, level, msg, request_id, trace_id, workspace_id, user_id, actor_type, member_type, route, op, status, duration_ms, chain_id, queue, job_id, release`. Error mapping `apperr.Wrap`: `pgconn.PgError` SQLSTATE `23505` -> `conflict` (`extensions.constraint` sanitised to an allowlist: modules call `apperr.RegisterConstraint(db, public)` for each constraint they expose, unregistered names are omitted), `23503`/`23514` -> `validation_failed`, `40001`/`40P01` -> retried, `55P03` (lock_timeout) -> 503 `service_unavailable` + `Retry-After: 1`, `57014` -> 503, `42501` (insufficient privilege, RLS WITH CHECK failure) -> 500 + alarm `rls_violation` (never shows detail).

## 9. UI design

Not applicable: F00 has no UI. It exposes headers the UI relies on (`X-Request-Id`, `X-RateLimit-*`, `Retry-After`, `ETag`-style `config_epochs` via 03, `last_sync_id` in mutation responses) and the problem shape the sync engine maps to toasts. The UI error mapper (F26) consumes `contract/platform.yaml#/components/schemas/Problem` unchanged.

## 10. Work units

Interfaces (sections 2.2 and 4) are frozen by unit **U00** first; every other unit codes against the stubs and fakes. Sizes: S <= half a day, M <= 1 day, L <= 2 days of one focused session.

| ID | title | side | files to create (exact paths) | depends on | acceptance criteria | size | parallel with |
|---|---|---|---|---|---|---|---|
| U00 | Freeze interfaces (stubs + fakes) | api | `internal/platform/*/doc.go`, `*/iface.go` for every package of 2.2; `internal/platform/testkit/fakes.go` | none | `go build ./...` passes; every signature of 2.2 compiles; fakes satisfy every interface; `go vet` clean; doc comments quote the section rule | M | none (first) |
| U01 | clock, ids, sqlb, fracindex | api | `internal/platform/clock/clock.go`, `fake.go`; `internal/platform/ids/ids.go`; `internal/platform/sqlb/builder.go`, `fragment.go`; `internal/platform/fracindex/between.go` | U00 | UUIDv7 monotonic within process, ordered by time; `sqlb.Bind` renumbers `$n` correctly with nested fragments (property test); `fracindex.Between` total order, no collisions in 1M random inserts | S | U02,U03,U04,U05 |
| U02 | reqctx and apperr | api | `internal/platform/reqctx/{actor,meta,ctx}.go`; `internal/platform/apperr/{error,codes,problem,wrap,gate}.go` | U00 | problem+json golden files for every code; `Wrap` maps SQLSTATEs per 8.16; `gate_failed` body matches `GateFailed` schema; `ForJob` sets member_type internal | M | U01,U03,U04,U05 |
| U03 | Generators: event and permission catalogues | infra | `tools/gen/eventcat/main.go`, `parse.go`, `emit.go`; `tools/gen/permcat/main.go`, `parse.go`, `emit.go`; `internal/gen/eventcat/.gitkeep`; `internal/gen/permcat/.gitkeep` | U00 | parses `catalogs/events.md` + all `addenda/*-events.md` (incl. F00) and `permissions.md` + addenda; emits sorted Go tables; unknown column format fails with file:line; `dq gen --check` stable; counts printed (events, atoms) | M | U01,U02,U04 |
| U04 | Generator: routes + platform contract | infra | `tools/gen/routes/main.go`, `emit.go`, `ext.go`; `contract/platform.yaml`; `internal/gen/routes_gen.go` (generated) | U00 | contract section 4 validates with spectral; every `x-*` extension parsed; duplicate operationId or path fails; `x-permission` alias accepted with warning; generated table sorted and deterministic | M | U01,U02,U03 |
| U05 | DB layer | api | `internal/platform/db/{open,modes,pool,tx,read,prober,ctxguc,retry,env}.go` | U01,U02 | four modes build correct pgx config (exec modes, pool sizes, timeouts, wake retry and whole-tx retry per the 2.2 table, `AssertRoles`, role-level plus per-tx timeouts; unit-tested without DB; `neon` is the default); `WithTx` sets four GUCs first, retries 40001/40P01 twice, runs `OnCommit` after commit only; panic rolls back; `Open` never dials; `Read` is read-only (write attempt errors); profile restrictions enforced (`api` has no system pool) **Merged batch 2** (`draqen-api` #14, `bdf8ce6`; review fixes). Added by review: every app, system and auth connection runs `checkSession` on connect (allowed login names only, `session_user = current_user`, no superuser, no `BYPASSRLS`, no membership in such a role, no table ownership), so a privileged DSN is refused; `AssertRoles` rejects any non-owner `draqen_*` superuser and a missing `draqen_app`; the system pool exists for the worker, scheduler and test profiles only (`api`: `ErrNoSystemPool` before `Router.For`, and a routed handle keeps its profile); an exhausted pool waits `AcquireTimeout` only; the role check honours each waiter's own context; a panicking hook logs the panic type, never its payload; role and GUC are reset on pool return (tested on PostgreSQL 16); `set_context` forwards `view_as_session_id` (6-argument form) and returns `TABLE(roles_epoch, authz_epoch)`; `is_admin` stays false until identity supplies an authorised value. **PROPOSALS awaiting owner:** `Router.Probe(ctx)` on the frozen `Router` (U05 M04), a narrow auth entry point in U23/identity for `AuthDSN` (M06), `is_admin` supplied by identity (M05), scheduler timeouts 60 s statement and 5 min wall (spec silent), `draqen_owner`/`draqen_migrate` exemption by name (cannot reach a request pool) | L | U06,U07,U08 |
| U06 | Migration runner and lint | infra | `internal/platform/migrate/{runner,plan,checksum,notx,lock,bootstrap}.go`; `tools/lint/migrationlint/{main,rules,classify}.go`; `db/migrations/modules.yaml`; `db/migrations/platform/20260101000000_schema.sql`; `internal/platform/migrate/cli.go` (called by `dq migrate` in F28-U19) | U05 | applies expand files in module topological order on empty DB; checksum mismatch aborts; `-- +notx` file marks dirty then clears; `repair` works; contract file refused when gate not satisfied; migrationlint rejects DROP in expand, edited merged files, tenant table without RLS/FORCE/composite FK **Merged batch 3** (`draqen-api` #20, `52a40d4`). As built: `migrationlint` is a cgo-free, fail-closed tokenizer (no `pg_query_go`; a statement it cannot classify is refused). `SET NOT NULL` is allowed in a contract file only (or on a table created in the same file); the old prior-backfill marker is dropped (RULE-21). Accepted migration identities are `draqen_migrate` (DEC-1, F00) and `draqen_owner` (ADR-011, F27): `CheckRole` is an allow-list and `Dial` takes extra roles only for disposable test databases. Session timeouts must be positive duration literals (zero only in a `-- +notx` file with the marker `-- +long-running: reason`). `BuildPlan` plans all expand files, then all contract files; `Repair` drops the INVALID indexes a notx file builds; notx Up checks `indisvalid` before it clears dirty; notx Down marks the record dirty first; `New` validates the release with `ParseSemver`; the lint also runs `migrate.Load`, so duplicate versions fail in CI. Lint rules added by review: a tenant policy must be exactly `workspace_id = nullif(current_setting('app.workspace_id', true), '')::uuid` for all commands; CREATE/ALTER ROLE and GRANT follow a closed DEC-1 matrix (PASSWORD, ADMIN, SET and renames refused); function and procedure bodies are tokenised; `CREATE TABLE ... AS`, `INHERITS` and `OF` on a tenant table are refused; the unique pair must be exactly `(workspace_id, id)` and each FK maps `workspace_id` to `workspace_id`; on an existing table `ADD FOREIGN KEY`/`CHECK` need `NOT VALID` and `ADD UNIQUE`/`PRIMARY KEY` need `USING INDEX`; `CREATE TABLE IF NOT EXISTS` is not a new table. Advisory lock as built: `pg_try_advisory_lock(hashtext('draqen-migrate'))` (see 8.6). The platform schema file holds `schema_migrations` and `app_releases` only: no roles, no outbox, no change_log, no audit table (follow-ups U80, U81). Residual lint limits: calls in DEFAULT and CHECK expressions and policy command coverage are not analysed; `ALTER DEFAULT PRIVILEGES` is refused as unclassified. **PROPOSALS awaiting owner:** one lock key (F00 value everywhere, ci-cd and A09 to follow) and one role name across F00, ci-cd and F27; the runner re-applies the `Dial` timeouts after each file; `CLI.Open` returns an unexported `store` (recommend unexporting the field); U77 calls `migrationlint -base origin/main` after fetching main. | L | U07,U08 |
| U07 | testkit: testdb, server, seed hooks | api | `internal/platform/testkit/{testdb,server,actor,clockfake,seedhook}.go`; `internal/testkit/README.md` | U05,U06 | `testdb.New(t)` clones template DB as `draqen_app` (NOBYPASSRLS), fails when any tenant table lacks FORCE RLS; `Server` serves router with fakes; actor builders for each member type; runs in < 2 s per test with template DB **Merged batch 4** (`draqen-api` #25, `35e2ac3`). As built: `testkit.NewDB`/`testdb` clones a template database built once with the U06 runner; the app role is checked by `app_role_check.sql`: any membership (recursive over `pg_auth_members`, INHERIT/SET ignored) of a table-owner role, superuser, BYPASSRLS, CREATEROLE, CREATEDB, REPLICATION, or ownership of a relation, schema, function or database is **refused, NULL fails closed**; `OwnerExec` and `OwnerSQL` re-run the FORCE RLS check after each call and at cleanup; grants are rebuilt per object and column from the DEC-1 matrix (outbox INSERT only, append-only SELECT+INSERT, definer-only none, secret/key/hash columns excluded, no default privileges) and re-applied after every owner call (test-only until the U58 grants land); the testdb FORCE-RLS check covers every partition; failures report SQLSTATE only; the module root is found by an upward search from cwd and executable (works with `-trimpath`); the orphan reaper reads `docker ps --format` correctly and reaps only a dead owner pid on the same host (no age rule; PID reuse not solved); `testkit.Main(m)` is the `TestMain` hook (template build, reaper); size suffix `xl` accepted; README states that Windows has no watcher. Known gap: `make lint-lines` unchanged. **OPEN, proposals awaiting owner:** M01 customer and org ids are not carried by the U09 middleware (options: (a) carry them through canonical membership in U09/F02, recommended; (b) the testkit customer builder fails closed until then), N01 raw docker with `postgres:16-alpine` and no pgvector (recommend a scoped spec change, or testcontainers-go plus a pgvector image when the first vector migration lands); `TestParallelClones` is weak; flaky `TestQueueKeepsOtherQueuesAndDeliversLivePublishes` (ack counted after the handler returns, `fakes_queue.go:111-113`; follow-up U95). | M | U08,U10 |
| U08 | Router core and middleware | api | `internal/platform/router/{table,mount,request,response,page,cursor}.go`; `mw_{recover,requestid,obs,bodycap,cors,mw_problem}.go` split one per file | U02,U04 | radix lookup 404/405 problems; boot fails on missing/duplicate handler; body cap 413; CORS per workspace rules; cursor round trip + mismatch rejection; every response carries `X-Request-Id`; p99 routing overhead < 100 us (benchmark) **Merged batch 2** (`draqen-api` #13, `23c2d58`). Added by review: a well-formed feature code with an explicit 4xx or 5xx status (not 500) is rendered as is, other codes stay generic; the error log carries the code and Go type only; all handler `Access-Control-*` headers are stripped and the CORS policy is applied once at the end (also on 413, filter, panic, 404 and 405); `not_found` is canonical (no message override, status, retry or fields); a static path resolves first, then the method (405 with `Allow`); unknown-length bodies are buffered up to the limit (<= 4 MiB) so 413 precedes the handler; `Access-Control-Expose-Headers` lists the 12-api-conventions section 8 names; tables and routes are deep-cloned; `Bind` requires `application/json` and valid UTF-8 (415 `validation_failed`); streaming only when `Route.Pin == "stream"`; the problem writer encodes before outer middleware sees the response; cursors are bounded symmetrically (512 on decode and encode). **PROPOSALS awaiting owner:** additive `Deps.Middleware` slice inserted before the problem writer so U09, U17 and U19 wire without editing `Chain` (M13); owner for request validation on non-`Bind` paths, custom-domain preflight, `TimeoutMS`, `Keyset`, `Deprecation`/`Sunset`; p99 needs its own methodology (benchmark reports mean ns/op) | L | U09,U17,U19 |
| U09 | Auth and tenancy middleware | api | `internal/platform/router/{mw_auth,mw_tenancy}.go`; `internal/platform/tenancy/resolve.go`; fake `Authenticator`/`WorkspaceResolver` in testkit | U02,U05,U08 | workspace from header/token with mismatch 403; suspended workspace blocked except allow-listed routes; instance routes carry no workspace; view-as write blocked; unit tests with fakes cover 12 cases **Merged batch 3** (`draqen-api` #18, `903c6a5`). As built: `guardMW` runs after `Deps.Middleware` and denies (401, logged) a bearer or instance route that lacks the unexported context proofs left by `AuthMW` and `TenancyMW`, and a signed route without a passed verifier, so a missing or mis-ordered middleware cannot open a route; **every boot must pass `Deps.Middleware` with both middleware** and a nil or typed-nil Authenticator or WorkspaceResolver is a boot error, never allow. `Deps.Middleware` is an additive `[]Middleware` (proposal awaiting owner). A credential bound to a workspace loads only that workspace and the header is compared with its id or slug; unknown and foreign refs take the same path and answer alike (403). The 12-api-conventions 7.1 credential and endpoint matrix is enforced cell by cell (`AuthResult.Audience`, `AuthOptions.MintsSecret`, endpoint class from the route pattern, kind `explorer` added; a cell marked no without its own code answers `403 key_audience_mismatch`; `app_user` and `share_link` only on `/v1/*`, which the spec table does not say). The suspended allow-list applies to `suspended` only; `deleted`, `pending_deletion` and unknown answer `403 workspace_inactive` (not an approved reason). The boundary checks status active, a closed member type and expiry (`Deps.Clock`); an unknown mode is refused before the authenticator; `AuthResult` gains `SessionID`, `ActorID`, `ActorMode`, `OnBehalfOf` (a malformed identity is 401); `ViewAsEnabled` without a hook is a boot error and a view-as write is always denied; reasons come from a closed allow-list (`account_banned`, `key_audience_mismatch`). **PROPOSALS awaiting owner:** `Deps.Middleware`; `workspace_inactive`; the two `/v1/*`-only kinds; F19, F28 and U10 must supply Audience, ActorID and SessionID; session-path timing parity between unknown and foreign slugs is not guaranteed; `is_admin` from identity (U05 M05) and the auth entry point (M06) stay open. | M | U10,U17 |
| U10 | authz engine | api | `internal/platform/authz/{can,gates,ceiling,credential,assign,scopematch,deny_allow,open_default,plan,snapshot,explain,cache,require}.go` | U02,U03,U05 | passes the 300-case decision table (RULE-5); `Plan` and `Can` agree (property test); snapshot cache keyed by version, TTL cap 60 s; explain payload shape; audit of denied `security` atoms via `AuditOnly` **Merged batch 3** (`draqen-api` #21, `19ef3eb`). As built: `Plan` has `Terms() []Term` (additive on the frozen interface and in `testkit/fakes_plan.go`; proposal awaiting owner): `Term{Kind, Col, IDs, Negated, Group, Strs}`, kinds `in`, `is`, `all`, `none`, logical columns of data-model 01 4.3 plus `issue_type_id`, `label_id`, `status_category` (additive); terms of one `Group` are ANDed and the L3 is `NOT (OR of negated groups) AND (OR of the other groups)`. The plan cache entry expires at `min(60 s, earliest membership or assignment expiry)` and the entitlement is re-checked on every hit; view-as plans are never memoised; a missing customer keeps a deny alternative (as `Can`); an assignment scope compiles per cell effect; the baseline plan carries the team restriction; a nil or typed-nil renderer result is `ErrRendererNil`; an instance atom needs `IsInstanceAdmin` and no workspace; transition atoms read the ACL only; the transaction guard runs before unknown or dynamic atom handling. **Deny on missing catalogue metadata:** an atom whose Registry is not an `authz.Catalog` or whose row lacks member types or a valid API scope is denied, so the engine denies everything until `permcat` emits an `authz.Catalog` adapter (`Info`: entitlement, setting gate, audit, baseline, instance, protected, member types, api_scope; follow-up U82). The credential layer cannot bound a plan by credential or share expiry because `reqctx.Credential` has no `expires_at` (follow-up U83). **PROPOSALS awaiting owner:** B04 share clamp needs Scope or snapshot share level; M04 audit of denied `security` atoms needs U12 wiring; M05 view-as session contract with identity; M08 plannable setting predicate (deny-all is safe now); M09 Free-plan Admin hook deferral; M10 oracle against the real catalogue after U82; M11 the `Term` algebra shape; M12 audit explain payload after U12. | L | U11,U12 |
| U11 | Visibility composer and layers | api | `internal/platform/visibility/{composer,l1_teams,l1c_org,l2_member,l3_permission,temp_join,override,register}.go`; `internal/platform/visibility/entities.yaml` | U01,U10 | composed SQL equals golden for 12 actor archetypes x 4 entities (including, Spike patch (Nov 19), S8, the effective-team-set/pinned-team forms, constant `workspace_id` in every subquery and the customer/guest two-branch UNION of 01 4.4); compile cost <= 0.003 ms per request and no per-row SQL function in the fragment; `security.actor_context` memoised per `(ws, uid, roles_epoch, authz_epoch)` (uncached 1-2 ms); layer order fixed; temp-table degrade above 24 clauses / 500 ids; `DenyAll` path; `EXPLAIN` test on `large` seed shows index use; L1b/customer providers pluggable via fakes **Merged batch 4** (`draqen-api` #29, `367d000`). As built (fixes of the review, each with a failing test on the old head): **L2 resolves the hide label for guests too** and a share without a source row is an error (fail closed); **view-as keeps the admin context**: the admin team set applies to every target type, L1b and L1c also run for the admin, a non-staff admin is refused; the deny side of `own_only` is three-valued (unknown while there is no assignee) and `status_category_in` has no `COALESCE` (a NULL status is never shown), proven equal to `authz.Can` on 7 rows x own_only; a comment composes AND of the full parent `issue.read` predicate (alias `pi`); the override applies only to ActorType user with a session credential, no view-as or run-as, every machine credential refused; **audit per issue**: `OverrideAuditor.Record(ctx, actor, level, issue)` audits every issue admitted only through the override and remembers nothing (so a rollback cannot suppress a later committed audit); the sink must write in the caller's transaction; `OverrideWindow` is removed; real comment atoms `comment.read.external` and `comment.read.internal` over the `comments.visibility = 'external'` and `author_id` columns (`entities.yaml` and golden updated); above the temp-table threshold without a `db.Tx` `Compose` answers `ErrNoTemp` (fail closed, F00 371 "db.Tx only"). Additive API: `Request.PinTeam`, `NewComposerWith(a, Options{Snapshots, Clock, Registry}, providers...)`. **OPEN, proposals awaiting owner:** M02 an Owner stays override-able when the setting is off, which needs role identity in the authz snapshot (recommend (a) an owner flag in `ActorSnapshot`, cross-PR to U10, follow-up U92; (b) the authorizer returns the effective override decision), M03 the spec budget of 0.003 ms for the whole path against measured render 1.5 us and Compose about 7 us (keep the strict budget and optimise, or approve a changed budget), M05 the independent oracle/golden rebuild, the 1M seed and the real security DDL remain for the integration PRs (U57), B05 whether a human's personal API key may hold the override (this PR refuses every machine credential), the U10 `Terms()` same-customer over-hide (`TestNoLeakWhenTheActorHasNoCustomer`, 181 diffs; follow-up U93). Docs: 01 4.4 and 02 section 5 audit-per-issue replaces the 5-minute wording (proposal awaiting owner: the event `security.override_used` in `catalogs/addenda/02-events.md` still says aggregation per 15 minutes). | L | U12,U13 |
| U12 | events.Unit, outbox, change_log, sync id | api | `internal/platform/events/{unit,emit,envelope,ik,spill,change,audit,validate}.go`; `internal/platform/syncid/allocate.go`; `internal/platform/outbox/alias.go` | U02,U03,U05 | one tx emits N events with one sync_id and ordered seq; rollback leaves no rows; change_log coalescing (RULE-12); unknown type / missing IK / foreign workspace rejected; > 200 KB payload spills via fake S3; aliases compile for F04/F10/F13/F15 spellings; `sync_id` allocated last in the tx, one per bulk chunk, no advisory lock, no I/O between allocation and commit (lint on `Unit`), p99 of the counter row measured at 200 tx/s in CI perf (informational, S8 R2) and the commit-order property test (50 concurrent writers, a reader polling `last_sync_id` never misses a row committed with an id at or below the one it has seen); metric `SyncAllocMs` emitted (Spike patch (Nov 19)) **Merged batch 3** (`draqen-api` #19, `ac0b60a`). As built: `db.Participating` (`internal/platform/db/precommit.go`) is a pre-commit hook interface every Tx hosting a participant implements; `WithTx` runs the registered hooks before commit on every attempt and a hook error aborts the commit, so `events.Unit.Flush` runs without the caller; `Begin` and `From` register the Unit on the Tx itself (one Unit per transaction, a second `Begin` is refused, a Tx without `Participating` is refused, nothing lives in a registry and a retry gets a fresh Unit). The 200 KB bound is measured on the **full envelope** (metadata with the largest sync_id and seq): spill through the object store or reject. Aliases `outbox.Emit`/`Append`/`Write` delegate to the same helper. Integration tests ran against a stand-in schema: the real platform schema has no outbox, change_log or audit tables (M02, follow-up U80). **PROPOSALS and open items awaiting owner:** B03 `revoke` is refused until F17 supplies the previous scope fields (options: additive Scope/ChangeSpec fields now, recommended, or defer to an F17 unit); M01 DEC-2 versus 06 9.2 (reconcile the spec); M03 and M05 alias spellings and the default catalogue wiring (feature owners); M04 a lint for the `Batch.Queue` sink and M07 a no-I/O lint between allocation and commit (follow-up U84). | L | U10,U11,U13 |
| U13 | Relay, consumer runtime, inbox | api | `internal/platform/events/{relay,route_table,consumer,inbox,lag}.go` | U12,U14 | relay publishes in order per workspace, marks relayed, back-off on failure; crash-after-publish republishes (RULE-11); lag metric and alert event; consumer inbox claim idempotent; 10k-event replay test **Merged batch 6** (`draqen-api` #46, `f05a920`, Nov 26, two review rounds, 18 finding rows, 7 Blockers): as built in 2.2 `platform/events`. The eventqueue suite runs on the real roles script and migrations with a test-only relay-contract fixture; `roles_conform_test.go` (tags `dbtest rolesconform`, not in CI) had 7 recorded violations that PR #51 closed (W1B6-4, batch 38a). The inbox claim function exists since #51 (24 hour window); U85 shrinks to what it does not cover. Open (proposals awaiting owner): authenticated tenant binding of the definer functions, the producer-side `ctx` writer of F19 (`eventproj`), the S3 payload resolver wiring. | M | U15,U16 |
| U14 | Queue interface, Postgres adapter, jobs | api | `internal/platform/queue/{queue,message,pg_publish,pg_claim,pg_reaper,pg_group}.go`; `internal/platform/jobs/{enqueue,register,run,complete,kinds}.go` | U05,U12 | claim exactly-once under 16 concurrent workers (RULE-22); group_key serialisation; backoff/dead transition; `job.*` events when `event_kind`; `Enqueue` rolled back with tx; priority order **Batch 5 (merged, PR #38, `b2479a7`, two review rounds):** as built in 2.2 `platform/queue`: group lock plus gate re-check, payload and finish as `draqen_app`, `RoleContract` and `CheckRoleContract` (fail closed until U58), in-transaction `job.*` and DLQ events, placement, quarantine of poison rows, sealed registry. Open (proposals awaiting owner): system-job alert stream, `max_attempts` reuse for load failures, RULE-22 wording, U60 overlap. `lockorderlint` has an acknowledged `[dbtest+eventcat]` row because of this unit's dbtests (U99). | L | U13,U15,U16 |
| U15 | SQS adapter and Lambda adapters | infra | `internal/platform/queue/sqs.go`; `internal/platform/adapters/{apigw,sqs,eventbridge,http,lambdaenv}.go`; `tools/gen/..` none | U08,U13,U14 | APIGW v2 and Function URL conversion golden tests (base64, query, headers, ip); SQS partial-batch failure response; EventBridge tick payload; Floci smoke: message published -> Lambda handler consumes | M | U16,U17 |
| U16 | Scheduler | api | `internal/platform/scheduler/{register,run,leader,handle}.go`; tick stubs for F00 jobs in `internal/platform/scheduler/ticks_platform.go` | U05,U14 | advisory-lock leader election per tick name (two instances, one runs); tick idempotency via due time; Lambda `Handle` maps names; `tick-outbox`, `tick-jobs` implemented **Merged batch 6** (`draqen-api` #43, `40c56fb`, Dec 1, after #49 `ff05876`, three review rounds, 23 finding rows, 7 Blockers): as built in 2.2 `platform/scheduler`. #43 stopped at its first merge attempt (Nov 26) because U58 gave the system role no access to `jobs.created_at` and `dispatched_at`; the owner approved the narrow grant (W1B6-1) and it landed as migration `20260101000515_scheduler_jobs_grants.sql` (#49). Open (proposals awaiting owner): the `Register` shape (R2-B03: `New` plus methods, recommended), one `Scheduler` per `db.DB` (R2-M02), the hard wall bound of a tick that ignores its context (U24 process-level escalation), calendar and DST schedules (F27-I36). | S | U13,U15 |
| U17 | Idempotency store and middleware | api | `internal/platform/idempotency/{store,hash,scope}.go`; `internal/platform/router/mw_idempotency.go`; `internal/platform/versioning/check.go` | U05,U08 | RULE-13 matrix (replay, reuse, in-progress, 5xx release, > 64 KB replay unavailable, cross-workspace, cross-credential isolation, reveal-once never written: a grep of `idempotency_keys` after create-key finds no secret); header `Idempotent-Replay`; issue-family replay stores ids only and re-reads under the caller's predicate (an issue deleted or narrowed in between answers 404); canonical request hash (JCS body, route template, path parameters; header excluded); batch chunk results recorded in the claim row; **crash and takeover matrix** (owner dies after 0..N chunks: the retry takes over after the lease, every chunk effect runs exactly once; stale owner fenced with `ErrClaimLost` on Checkpoint, Complete and Release; `Extend` keeps a live owner; withheld and > 64 KB answer `replay_unavailable` from `Begin`; checkpoint before Seal enforced; checkpoint rolls back with its chunk; real-crash test on PostgreSQL); `expected_version` helper 409 with current **Merged batch 4** (`draqen-api` #27, `635bb7c`). As built: **db fence** (additive, `db/fence.go`: `TxFence`, `WithTxFence`, `WithoutTxFence`, one hook in `attempt`; `idempotency.FenceOf` builds the claim fence; no frozen signature changed, owner to accept): `WithTx` runs the fence right after `set_context` and before the callback, skipped for read-only and System txs; the middleware installs the claim fence in the handler ctx, so EVERY keyed read-write tx first runs `UPDATE idempotency_keys SET applied = true ... WHERE generation = <token>`: a stale owner gets `ErrClaimLost` before any write, the row stays locked until the effect commits (takeover with NOWAIT answers `request_in_progress`), and the mark commits with the effect; the fence lock is taken first so the DEC-2 order holds. `Claim.Gen` is a fresh random non-zero 62-bit token per owner (insert and takeover), never reused (no longer "raised by takeover"). **5xx after commit:** an owner that dies, or answers 5xx, after the effect committed keeps the row (`applied`); the retry or a takeover answers 409 `replay_unavailable` and never re-runs the effect (owner decision to confirm, recommended); a rolled-back business tx leaves the key free; a durable replay of the lost response is not stored. The store enforces the caller's workspace (a different workspace than the ctx actor is refused 403 before SQL; only an actor-less ctx runs as the workspace's system actor). Session claims always use the verified `Actor.SessionID`. `Options.Placements tenancy.Resolver` passes the resolved placement to every store tx. Integers beyond 2^53 hash by their digits. Reference-mode 4xx stores the problem body and replays it (policy owner decision, recommended as built). New exports `Options.Placements`, `FenceOf`; the `Store` interface is unchanged; the testkit fake store does not fence. DDL addendum (cross-PR to U81 and 06 9.4): `idempotency_keys.applied boolean NOT NULL DEFAULT false`. Not covered by a test: router-level proof that the middleware installs the fence, a real multi_db run, System-pool transactions inside a keyed request (not fenced). **OPEN, proposals awaiting owner:** M04 `change_log` has no `change_group_id` (06 9.6) although 9.4 requires `Complete` to read the max by group (options: (a) addendum `change_log.change_group_id uuid` plus index written by events with each chunk, recommended, cross-PR to U80/U81, follow-up U86; (b) last sync per chunk in the checkpoint, violates DEC-2; (c) keep the handler-supplied value, not the contract), M05 boot check that `Idempotent` routes have `IdempotencyMW`, M06 startup failure for any `Idempotent` operation without a mode (both follow-up U87), N01 checkpoint representation (base64 array versus `[{chunk,status,results}]`) and the response hash with the U81 DDL; binding the API-key and OAuth credential id to the authenticated key or grant is U09 AuthMW (cross-PR). | M | U09,U18,U19 |
| U18 | Entitlements, usage meter, flags | api | `internal/platform/entitlements/{service,resolve,cache,alias}.go`; `internal/platform/usage/{meter,buffer,flush,thresholds}.go`; `internal/platform/flags/{service,hash,variant}.go` | U02,U05,U12 | resolution order override > license > plan > default; fail closed; alias lookup; usage buffer flush on size/time/shutdown, threshold events idempotent; flag rollout stable (golden hashes) **Merged batch 4** (`draqen-api` #26, `862af45`). As built: **fail closed on read errors:** new `Buffered.UsedChecked` (concrete type, not on the frozen `Meter` interface) returns the error; the frozen `Meter.Used` returns `math.MaxInt64` on error (never 0, never a stale value); `CheckLimit` rejects negative `current` and `adding`; a failed threshold `Total` read is queued and retried on the next flush; the gauge read looks back up to 12 periods when the current month has none; pending plus in-flight staging count against the buffer maximum (a failed restore cannot bypass the bound); after a snapshot load the epoch and fence are re-checked, one retry, else deny; the 80 % warning of translation and AI rules uses the "" total; buffer `Close` is idempotent (`sync.Once`) and writes after Close are counted as dropped. **OPEN, proposals awaiting owner (most need the DB adapters, depend on B01):** B01 real adapters and DDL (U81), B02 add an error channel to the frozen `Meter.Used` (e.g. put `UsedChecked` on the interface) before U19 and U20 (recommend yes), B04 crash-durable atomic upsert plus threshold crossing plus outbox, B05 a batch id in `Sink.Upsert` with database dedupe (an ambiguous commit counts 14 instead of 7; recommend adding it with the real adapter), M02 licence expiry in the snapshot, M05 exact in-tx `rule_evaluations`, M06 rule mappings and the 95-key catalogue, M07 metric list, N01 EMF metric names and dimensions, N02 scope (these are follow-up U88); M04 `apperr` cannot import `entitlements` (import cycle): recommend a low-level typed error recognised by `apperr` instead of a 500 when no `Renderer` is set (follow-up U89). Docs to settle after the decisions: F25 8.3 and 06 13.7. | M | U17,U19 |
| U19 | Rate limit and cost accounting | api | `internal/platform/ratelimit/{limiter,bucket,flush,estimate,headers,overrides}.go`; `internal/platform/router/mw_ratelimit.go`, `mw_entitlement.go` | U05,U08,U18 | numbers and headers equal 12 section 8; estimate > 10,000 rejected; leaky math property test; two-instance accuracy bound test; fail-open rule; api_usage_hourly rows; plan multipliers **Batch 5 (merged, PR #36, `5854a00`, two review rounds):** as built in 2.2 `platform/ratelimit`. Additive frozen-signature changes (the PR body wrongly said none): `Subject.KeyID`, `Delta.Batch`, `UsageRow.Batch`, `Config.Metrics` required, `guardMW` proofs. D-F00-5 (five-minute fail-open) is superseded by RULE-47 (60 s, then 50 percent). Open (proposals awaiting owner): B02 Postgres adapter (U97), B10 bucket key against U81 M03, R2-B01 atomic reservation (`Store` interface change), oauth app id on `reqctx.Actor` (U09), client plus IP for `POST /v1/oauth/token`, the 2,500 per hour aggregate (UNVERIFIED). | L | U17,U20 |
| U20 | Settings framework | api | `internal/platform/settings/{registry,load,resolve,set,lock,scope,cache,typed,alias}.go`; `internal/platform/settings/registry_sync.go` | U05,U12,U18 | RULE-18/19 tests on the 03 registry examples; one-query cache; lock behaviour; `setting.updated` with `old/new`; registry upsert idempotent; `DeleteScope` hook **Batch 5 finding:** needs the tables `setting_defs` and `settings` of data-model 03 (3.30, section F), which no merged migration creates; new unit U96 creates them first. | L | U21 |
| U21 | Config drafts/versions engine | api | `internal/platform/config/{engine,draft,validate,publish,restore,rebase,epochs,diff,prune}.go` | U05,U12,U14,U20 | 03 4.4 steps pass with a fake `Domain`; base-version conflict -> `conflicted`; three-way rebase conflicts by pointer; `DirectPublish` for Free/Pro; atomic rollback; epoch bump and events; prune keeps 50 / 12 months | M | U20 |
| U22 | Observability | api | `internal/platform/obs/{logger,metrics_emf,tracing,level,redact,reload}.go` | U02,U05 | JSON log fields (8.16) present; EMF output valid; level reload within 60 s (fake clock); redaction tests; no-op tracing below Full allocates nothing (benchmark) **Merged batch 3** (`draqen-api` #17, `447c30a`). As built: an **allow-list log policy** (`log_policy.go`), not a deny-list: keys are lower-snake only, string values survive only under allow-listed keys (enums, ids, templates), sensitive and customer-text keys and groups are omitted, a foreign error is reduced to `type[:code]`, cookie and authorization header lines, `dq_`/`dqo_`/`dqr_` keys, URL fragments and nested JSON text are redacted; a new key is added to `safeKeys` on purpose. The same key-aware policy covers span names and attributes (string and string-slice) and metric names and dimensions. Trusted fields (trace_id) bypass redaction at every level; a caller key that collides with a reserved root key (also through `With`/`WithGroup`) is renamed `attr_<key>`; `cost` is read live from `Meta.Cost.Total()` (U18 and U19 must put the Meta in ctx). Metric dimensions are an allow-list, ids are properties only, route ids collapse to `{id}`. **Default level is Minimal** (OBS_LEVEL; `DefaultLevel = Minimal`); Minimal and Standard emit INFO, Full adds DEBUG (F27 12.1). Access logs and DEBUG sampling remain with U18 and U19; U23 wires the provider and reloader. **PROPOSALS awaiting owner:** M03 per-metric dimension schemas with U53 and F27 I10 (recommended) versus one global list; M06 F00 core metric set versus the F27 six-core budget; email hash is unsalted, use a keyed HMAC; span provider injection versus a global one; the remaining unapproved exports (`Source` etc.) need a spec-quote pass. | M | U18,U19 |
| U23 | Bootstrap and module wiring | api | `internal/platform/bootstrap/{config,build,module,profile,secrets}.go`; `internal/platform/modules_register.go` | U05,U08,U10..U22 | `Build(Profile{API})` assembles App with only permitted pools; env table 8.12 parsed with errors listing every missing var; module `Register` failures list module name; SSM resolution cached per cold start | M | U24 |
| U24 | Binaries | infra | `cmd/server/main.go`; `cmd/lambda/main.go`; `cmd/worker/main.go`; `cmd/scheduler/main.go` | U15,U23 | each starts with a fake config; `cmd/lambda` zip <= 25 MB, `worker` <= 20 MB (CI check); SIGTERM graceful flush; cold start (no DB dial) < 100 ms measured on arm64 Floci | M | U25 |
| U25 | Lints | infra | `tools/lint/smallfiles/{main,count,rules}.go`; `tools/lint/{authzlint,visibilitylint,rawsqllint,clocklint,flaglint}/main.go`; `tools/lint/smallfiles.allow` | U01 | each lint has positive and negative fixtures under `testdata/`; smallfiles rules of 8.14; visibilitylint uses `entities.yaml`; CI wiring documented; running on this repo yields zero violations **Merged batch 2** (`draqen-api` #12, `1da004a`). Rules as built (README of `tools/lint`): `handler-no-authz` (a `handler_*.go` needs a non-dropped `Require` or `Can` call, or `//authz:public <reason>`), `decision-forge`, `atom-const` (literal or const atoms only), `result-dropped`; visibilitylint also reads sqlc `db/queries/**/*.sql` (needs a `visible_*` predicate or `-- visibility:exempt <reason>`); `entities.yaml` is `version: 1` plus `entities: [{entity, atom, tables}]` (unknown field, duplicate table, non-dotted atom: exit 2; empty registry is an error; `-require-registry` joins CI when U11 lands); rawsqllint sink rule applies to platform code too (exempt `platform/{db,migrate,sqlb}`); flaglint exempts the four F00 section 13 keys only and fails closed on unparseable seeds, runtime keys and `flag-gates-security`; allow-list rows need reason, owner, existing path, known lint, `findings: N`. **PROPOSALS awaiting owner (outside the card):** the shared `tools/lint/lintkit` package, `allow.baseline` and the baseline raise 1 to 4 (rows for `testkit/cacheboundary.go`, `testkit/fanoutfakes.go` and `db/open.go` jitter; to be burned down by U79), more operational flag keys | M | all |
| U26 | `dq` CLI dev tooling | infra | `internal/platform/devtool/{dev,up,seed,gen,lint,explain}.go` (cobra wrappers live in F28-U17/U19); `deploy/compose/dev.yml`; `.air.toml`; `Makefile` targets | U06,U24 | `dq dev` brings up stack and serves `GET /v1/health` in < 60 s on a clean machine (docker); `dq up` deploys `dev-local` to Floci and passes smoke; `dq gen --check` fails on drift | M | U27 |
| U27 | Contract and conformance harness | api | `internal/platform/testkit/conformance/{validate,examples,schemathesis}.go`; `.github/workflows` snippets live in `ci-cd.md` (reference only) | U04,U07 | for every route of the merged contract the harness runs the example request and validates the response with kin-openapi; error bodies validated against `Problem`; header assertions (X-Request-Id, X-RateLimit-*) | M | U28 |
| U28 | Fixtures, seed hooks, mocks | api | `internal/platform/testkit/seedhooks_default.go`; `testdata/platform/{actors,snapshots,roles}.json`; `internal/platform/testkit/mockserver/main.go` | U07 | seed hooks let modules register generators; deterministic output (same seed => same sha256 of dump); mock server serves examples from `contract/*.yaml` | S | U27 |
| U29 | Tenant-isolation and RLS security suite | api | `internal/platform/testkit/security/{rls_nocontext,crosstenant,idor,injection}_test.go` | U07,U10,U11,U12 | every RLS table: no-context errors, cross-tenant read/write denied, `WITH CHECK` blocks foreign inserts; IDOR matrix on a sample module; SQL-injection corpus on filter/cursor/sort; fails build if a new tenant table is not covered **Merged** (`draqen-api` #34, `b093f51`, Dec 2 2026, five review rounds, after batch 6 and the U58 follow-up #51, so it ran on the real roles; the original row names were not used): as built in 2.2 (paragraph "batch 6 follow-up, U29"): role-aware policy pins, owner-confirmed behavioural attacks, strict seeding through the app role, named definer functions or the owner, 10 exemptions and the pinned definer and view allow-lists each with owner, reason, hard expiry and removal test, and the U97 marker file `internal/platform/ratelimit/.u97-pgstore-landed` that ends the two `rate_limit_buckets` exemptions. **Not done:** partition attach and detach (U67); which of the 17 table decisions the owner approved before the merge is UNVERIFIED. | M | U30 |
| U30 | Floci e2e | infra | `e2e/platform/{api_lambda,sqs_relay,scheduler_tick,migrate}_test.go`; `deploy/cdk/test/platform.dev-local.json` | U15,U24,U26 | on `dq up`: API Gateway -> `api` Lambda returns health; outbox event travels to SQS and `worker-events` consumes it once; EventBridge tick runs; migrations run via custom resource; records any Floci gap with fallback; gaps recorded as documented skips (Spike patch (Nov 19), S1 gaps matrix): Lambda authorizer result cache not implemented, 6 MB payload limit not enforced, Function URL client abort not propagated and Go `lambdaurl` helper unusable locally, SES inbound inert (feed raw MIME to the `email-in` handler through the local SMTP/inbound test harness), CodeDeploy canary and hooks not emulated, Scheduler flexible window/DST not emulated, `MaximumConcurrency` ignored, RDS Proxy control-plane only | M | U29 |
| U31 | Performance and soak harness | infra | `perf/platform/{authz_plan,visibility,router,relay}_bench_test.go`; `perf/k6/platform_health.js` | U10,U11,U13 | benchmarks and thresholds of section 11; CI nightly publishes numbers; regression > 20 % fails | S | U30 |
| U32 | Docs and runbooks | docs | `docs/runbooks/platform-migrations.md`, `platform-outbox-lag.md`, `platform-db-modes.md`, `platform-new-module.md` | U06,U13,U24 | runbooks list commands and alarms; "new module" checklist produces a compiling empty module | S | all |
| U40 | Detached event emission | api | `internal/platform/events/detached.go` | U12 | `events.EmitDetached(ctx context.Context, db db.DB, ev Event) error` opens its own short transaction (`db.WithTx`), writes outbox (and change_log if `ev.Change` set) with the same validation as `Unit.Emit`, never blocks the caller (timeout 500 ms), failure is logged and counted (`events_detached_failed_total`); optional `ev.DedupeKey` + TTL 10 s suppresses repeats (used by F06 `gate.failed`). Test: caller tx rolled back, event still stored once **Merged batch 4** (`draqen-api` #22, `b4ab88d`). As built: best effort and **per-process**. Dedupe state is a bounded set keyed by `tenantcache.Key(ws, "events.dedupe", type, ik)` held behind an atomic pointer (`dedupeSets()`, no package-level map: `tenantctxlint` flagged the first version), with pending versus committed entries: a repeat waits for the outcome of the pending emit (bounded 500 ms) and retries on failure; an entry is committed only after the transaction commits; a repeat counts as a duplicate only when its request fingerprint equals the committed one, otherwise it takes the full `Unit.Emit` validation path; an event with no workspace is not deduped. The returned error is code-only (`safeError`; `errors.Is` kept for package sentinels only). **OPEN, proposals awaiting owner:** M02 the frozen `Event` has no `DedupeKey` (A: additive field, recommended; B: keep the IK), M03 per-process dedupe (A: PG claim table after U80, recommended; B: document), M04 behaviour at dedupe capacity (A: refuse with an error, recommended; B: shared store), M05 non-cooperative DB hostile assumption (document the contract, bound workers, copy the Event), M06 `events_detached_failed_total` drops at Minimal and its `code` dimension is not in `dimKeys` (cross-PR to obs, U22/U53), M07 sinks are unbounded (async observability) (all follow-up U94). | S | any |
| U41 | Per-feature registry aggregation codegen | infra | `tools/gen/registries/{main,parse,emit_permissions,emit_settings,emit_events,emit_i18n}.go`; `internal/gen/registries_gen.go` (generated); `tools/gen/registries/registries_test.go` | U03 | Each feature owns its own files `internal/<module>/registry/{permissions,settings,events}.yaml` (no shared registry or barrel file is edited by feature units); the generator merges them into `internal/gen/registries_gen.go`; duplicate key across modules fails; output sorted and deterministic; `dq gen --check` fails on drift; UI side aggregation is F26-U09 **Merged batch 2** (`draqen-api` #9, `5b44e9d`). Added by review: only `.yaml`/`.yml` files are registry files (Go sources in `registry/` are ignored, F18 owns them); an extra YAML document, a missing root and unreadable directories are errors; setting schemas are compiled and defaults validated with `santhosh-tekuri/jsonschema/v6` (external `$ref` unresolved); **`emit_i18n.go` is dropped** (F00 gives no output or key pattern; key parity belongs to the apperr/i18n-keys test and F26-U09); with `DRAQEN_CATALOGS` set the tests also run `eventcat` and `permcat` on the same catalogue. CI must generate, then `-check`, and run `eventcat`/`permcat` first against a pinned docs revision (generated Go is not committed). **PROPOSAL awaiting owner:** extract a shared decoder from U03 (follow-up U76) | M | U04 |
| U42 | Freeze tenancy interfaces (stubs + fakes) | api | `internal/platform/tenancy/{placement,api}.go`; `internal/platform/db/router_iface.go`; `internal/platform/tenantkms/api.go`; `internal/platform/admission/api.go`; `internal/platform/fleet/api.go`; `internal/platform/testkit/tenancyfakes.go` | U00 | `go build ./...` passes; every signature of section 16.2 for tenancy, the db router (`TxOptions.Placement`, `TxOptions.ReadOnlyHint`, `Config.Router`), tenantkms, admission and fleet compiles (`fanout` and `tenantcache` are frozen by U72 and U73); fakes satisfy every interface; doc comments quote `multi-company-deployment.md` sections; no signature may change later without a PR to F00 owners | S | U05 |
| U43 | TenantResolver, placement cache, control store | api | `internal/platform/tenancy/{resolver,cache,control_store,stale,negative}.go` | U05, U42 | `Resolve` by id and slug; TTL cache with jitter and singleflight; negative cache 5 s; fail-static `staleIfError`, unknown tenant fails closed; epoch compare triggers refetch; limits cached 15 s; fake clock tests for all 9 status behaviours of section 4.5 of the guide; no DB access outside `control_store.go` | M | U44, U48 |
| U44 | db.Router and PoolSet | api | `internal/platform/db/{router,poolset,evict,dsn_resolve,modes_multi}.go` | U05, U42 | LRU of pools keyed by `database_ref`, `MaxPools` and `MaxConnsTotal` honoured (property test with 50 fake databases), idle eviction closes connections, per-pool `PoolMax`, mode per database (`rds`, `rds-proxy`, `neon`), DSN resolved from the secret reference once per cold start, no DSN in logs (grep test), `Open` and `For` never dial until first query, `schema` tier sets `search_path` and `SET LOCAL ROLE` inside the transaction only | L | U43, U45, U48 |
| U45 | Placement fence and set_context extension | api | `db/migrations/tenancy/0004_fence_keys.sql`; `internal/platform/db/{fence,ctxepoch}.go`; `internal/platform/db/fence_test.go` | U05, U44 | `app.assert_fence` raises `DQ001` for missing, wrong-epoch, `moved`, `deleted` fences and for writes on `read_only`; Go maps `DQ001` to cache evict plus one retry then 503 `placement_changing`; `fence_optional` refused by `dq doctor` in prod profile; the extended `app.set_context` stays one statement and one round trip; test with two databases simulating a move | M | U46, U47 |
| U46 | Fleet migration runner | infra | `internal/platform/fleet/{plan,runner,ring,skew,state,report}.go`; `internal/platform/migrate/fleet_cli.go`; `tools/lint/migrationlint/rules_fleet.go` | U06, U43, U44 | plan orders by ring then database; parallelism cap; one DDL stream per database; item failure halts only the ring and marks the placement `failed` while others finish; resume at the failed item; version-skew gate computed from `schema_head` versus `min_schema`; per-workspace `requires.schema.N` flag; new placement replays chain from empty; contract gate reads the fleet table; dry-run output lists items | L | U47, U49 |
| U47 | Admission gate, per-company limits and queue fairness | api | `internal/platform/admission/{gate,counter_store,share,breaker,limits_cache}.go`; `internal/platform/router/mw_admission.go`; `internal/platform/queue/fair.go` | U19, U43 | per-company token bucket and in-flight cap, strict mode with shared counter and lease TTL, share cap of reserved concurrency, `429` or `503 tenant_busy` with `Retry-After`; kill switches enforced by middleware and consumers; weighted dispatch with per-company batch share cap 0.5; noisy-neighbour test: company A saturates, company B p95 within 1.5x baseline | L | U46, U49 |
| U48 | Tenant KMS (envelope) and tenant cache keys | api | `internal/platform/tenantkms/{provider,envelope,context,rotate,shred}.go`; `internal/platform/tenantcache/key.go` | U42, U05, U73 | data key per company with encryption context `{workspace_id,purpose,v}`; decrypt with another company's context fails (KMS fake and real in nightly); rotation re-wraps without re-encrypting content; shred zeroes wrapped keys and refuses later decrypts; `tenantcache.Key` is the only constructor, includes workspace id, rejects empty id **Merged batch 3** (`draqen-api` #16, `04439b5`; fix `75a8733`). As built: every key use validates ctx, placement and KEK, then re-reads the shared Store (fail closed on error). `Config.Revalidate` defaults to 0 = check on every use, so a completed `Shred` in any process stops opens at once; a positive value (at most 5 min) is a bounded window and the residual exposure equals it; `Store.Load` must be linearizable (06d key-store contract) and an operation that passed the check before Shred completed linearizes before it. A per-workspace **fence token** in the cache stops a load that began before a wipe (shred or rotate) from publishing; Shred on a fenced load returns `ErrShredded` and the key is zeroed. Dependency errors become a fresh `ports.Error` (kind only, cause never printed, including typed wrapped errors). A background sweeper (`SweepInterval`, default 10 s, `Close()`) enforces TTL+sweep <= 5 min; rotation wipes the cache; the KEK is part of the cache key. Unapproved extras are marked in code (`New`, `Config`, `Service`, `Store`, `MemStore`, `Snapshot`, ...). **PROPOSALS awaiting owner:** M04 GCM nonce budget (random 96-bit nonces; no repro, about 2^32 seals per key): (a) per-message subkey via HKDF(DEK, random salt), recommended, changes the ciphertext format, (b) durable per-DEK counter with block leases and forced rotation, (c) accept and rely on rotation policy; the placement-DB Store adapter and CAS/tombstone, context purpose and version versus 06d (`workspace-data`, v=1), backup erasure and the global semaphore that serializes Load and Save are open. | M | U43, U44 |
| U49 | Per-placement fan-out for relay, scheduler and workers | api | `internal/platform/fanout/{plan,run,limits}.go`; `internal/platform/events/relay_multi.go`; `internal/platform/scheduler/fanout_ticks.go`; `internal/platform/queue/attrs.go` | U13, U16, U43, U44, U72 | relay and every W-class tick iterate placements with bounded parallelism and per-placement timeout and breaker; idle placements skipped by activity hint; queue attributes `workspace_id`, `placement_epoch`, `tier`, `ring` set and validated by consumers (mismatch to DLQ plus security alert); 200 fake placements finish a tick within the budget of section 16.4 | L | U47, U50 |
| U50 | Tenant-table registry generator and move/restore tooling | infra | `tools/gen/tenanttables/{main,parse,emit}.go`; `internal/gen/tenanttables_gen.go`; `internal/platform/tenantops/{extract,verify,rows_restore,replicate,checksum}.go` | U06, U44 | registry lists every table with `workspace_id` in FK order from migrations; build fails when a tenant table is missing from the registry; `extract` copies one company into a staging schema; `verify` compares row counts and keyset checksums; `rows_restore` refuses foreign `workspace_id` and runs under FORCE RLS; replication helpers create publication with row filters on a PG16 container | L | U49, U51 |
| U51 | Isolation negative suite N1 to N14 | api | `internal/platform/testkit/security/{n01_idor_matrix,n02_placement,n03_workers,n04_cache,n05_sqli_blast,n06_noisy,n07_restore,n08_kms,n09_s3,n10_pii,n11_support,n12_memory,n13_lifecycle,n14_fleet}_test.go` | U29, U43, U44, U45, U47, U48, U49 | all fourteen tests of guide section 7.1 run against three fake placements (pooled, schema, silo containers); suite is a release blocker and fails when a new route is not covered by the IDOR matrix | L | U50, U52 |
| U52 | Tenancy lints | infra | `tools/lint/tenantctxlint/main.go`; `tools/lint/cachekeylint/main.go`; `tools/lint/tenantctxlint/testdata/*.go`; `tools/lint/cachekeylint/testdata/*.go` | U25, U48 | tenantctxlint flags mutable package-level variables and `init()` writes holding request or tenant data; cachekeylint rejects cache keys not built by `tenantcache.Key`; positive and negative fixtures; zero violations on the repo **Merged batch 4** (`draqen-api` #28, `c7a3bb7`). As built: **recognition is structural, not name-based**: new `tools/lint/typedkit` (go/types) classifies writes: mutated package maps under any name, `sync.Map`, module types with a write verb (promoted, generic and method values rejected), receiver-mutation analysis of module methods, aliases, accessors, cross-package vars and mutating helpers; read-only tables, `go:embed` vars and ctx-fed lifecycle writes pass. `cachekeylint` accepts only keys built by `tenantcache.Key`/`MustKey` (exact module import path via types; fakes and same-suffix packages rejected; alias and dot imports ok): a Key result needs a dominating refusal (`Guard`/`IsErrorKey`, early return, error variable, if-init), a parameter key needs every caller (whole program) to pass a tenantcache key (no callers, used as a value or an interface = finding), only the keys of a cache map are keys, tier means `tenancy.Tier` or `Placement.Tier`. Start-up code is `init`, `main` and the functions only they call directly; name-prefix exemptions are gone. `typedkit.ReviewedStartup` lists 4 reviewed rows (`apperr.RegisterConstraint`, `obs.Configure`, `obs.SetTracerProvider`, `events.Configure`: init or boot-only, no in-tree caller yet; remove when real callers exist). The lints skip `internal/platform/testkit` and `internal/testkit`. Both lints exit 0 on the merged tree. Evidence: reviewer script 20 of 33 failed on the old head, 2 of 33 after (see deviation); own mutation script 27 of 27 killed. **OPEN, proposals awaiting owner:** B08 non-string keys are rejected unless `uuid.UUID` or a struct or array led by one (recommend keep), the reviewer's expectation that `cache[tc.Key(id,"valid")]` is clean contradicts B02 (ws may be uuid.Nil; relaxation: accept a constant non-empty kind), `ReviewedStartup` approval, M04 add both lints to `make lint` with a failing-fixture CI job (extend U77, not a new unit); residuals: calls through interface-typed caches and dispatch via interfaces are not traced. | S | U51, U53 |
| U53 | Tenant observability fields and metrics | api | `internal/platform/obs/{tenant_fields,tenant_metrics,pii_guard}.go` | U22, U43 | every log line carries `workspace_id`, `tier`, `placement_hash`, `ring`; EMF uses `workspace_id` as property, dimensions only tier, ring and database; PII guard test with seeded strings; pool and fence metrics (`db_pool_evictions`, `placement_stale_total`, `tenant_busy_total`) | S | U52, U54 |
| U54 | Runbooks for fleet and pools | docs | `docs/runbooks/fleet-migrate.md`; `docs/runbooks/placement-poolset.md` | U46, U44 | commands, alarms, rollback of a failed ring, how to add a database, how to read PoolSet metrics | S | all |
| U56 | Foundation contract components (D-14) | infra | `draqen-api/contract/_base.yaml`; `draqen-api/contract/common.yaml`; `draqen-api/contract/README.md` | U04 | `_base.yaml` holds `info`, `servers`, `bearerAuth`; `common.yaml` holds `Problem` (open string `code`), `PageInfo`, parameters `First`, `After`, `Last`, `Before`, `OrderBy`, `Filter`, `Include`, `Fields`, `IdempotencyKey` (header, 1..255), `WorkspaceHeader`, responses `Unauthorized`, `Forbidden`, `NotFound`, `Conflict`, `RateLimited`, `GateFailed`, `ValidationFailed`, `EntitlementRequired`, schema `Id`; every fragment `$ref`s these instead of redefining; `README.md` states the role of `_base`, `common` and the module files and one naming rule (`<module>.yaml`, kebab-case, one owner per file; legacy names `f21-data.yaml`, `f22-*.yaml` are renamed); lint passes on the merged file **Merged batch 2** (`draqen-api` #10, `f91215d`). As built: components `FieldError`, `Problem` (open string `code`, `extensions` required in the second `allOf`), `GateFailed`, `PageInfo`, `MutationResult`; ten responses (`Unauthorized`, `Forbidden`, `NotFound`, `ValidationFailed`, `Conflict` with `Retry-After`, `GateFailed`, `EntitlementRequired`, `Gone`, `Internal`, `RateLimited` with the endpoint headers), every one carrying the nine convention headers (tests in `contract/errors_headers_test.go`); `setting_disabled` (403) is in `common.yaml` and in 12-api-conventions section 7. Open: renames of `f21-data.yaml` and `f22-*.yaml` not applied (owner confirm); the 31 duplicate components in `platform.yaml` are removed by follow-up U75; spectral on `contract/*.yaml`: 0 errors, 141 warnings (baseline follow-up U78) | S | F28-U01, F28-U39 |
| U57 | Visibility oracle suite ("hidden equals absent", R2-X1) | infra | `internal/platform/testkit/oracle/{harness,compare,report}.go`; `tests/oracle/oracle_suite_test.go` | U05, U56 | one shared harness that, for every registered endpoint, issues a request for a hidden id and for a nonexistent id and asserts byte-identical status and body and the same size class (latency is the same class, not a hard gate); F04, F07, F19 and F28 register their endpoints (F04-U36 wires the first set); a fixture adds a hidden issue and checks that counts, group counts, sort order, cursors and `moved_to` do not change; fails closed when an endpoint is registered without a hidden fixture | M | F04-U36 |
| U55 | Neon DB mode specifics (`dbAccess=neon` default) | api | `internal/platform/db/{neon,roles_assert,wake_retry,txretry}.go`; `tools/lint/neonlint/main.go` | U05 | wake retry only before the first statement, jittered, counted; whole-tx retry list; `AssertRoles` rejects `rolbypassrls`/`neon_superuser` for `draqen_app`; `neonlint` rejects session `SET`, `LISTEN`, non-xact `pg_advisory_lock` in request-path code and Neon-only SQL in migrations; the role script `deploy/sql/neon_roles.sql` (owned by F27-I71) is exercised by the test; pgbouncer 1.22 testcontainer suite green **Batch 5 (merged, PR #32, `d6a28c4`, two review rounds):** as built in 2.2 `platform/db`. Open (proposals awaiting owner): M05 real `app.set_context` suite and M07 real `db.begin` and retry counter (U98), the SQL parser dependency, the constants-anywhere policy, `pgx` `Prepare`, PgBouncer image provenance (build upstream in CI instead of a digest pin), the reviewed `spikes` endpoint id; the smoke never ran live. | M | none |
| U58 | Roles, grants and RLS migration (DEC-1; split of F27-I02, first unit of batch 6) | infra | `db/migrations/platform/20260101000500_roles_and_grants.sql`; `tests/roles/*_test.go` (dbtest); `internal/platform/testkit/sql/template_grants.sql` (the testkit grants become a subset of the real ones; edit listed in the PR) | U05, U55 | roles of `data-model/01` 4.5 exist (`draqen_app` NOBYPASSRLS, `draqen_worker`, `draqen_system` NOINHERIT with column grants, `draqen_authn`, `draqen_reporting`, `draqen_public`, `draqen_definer`, the NOLOGIN privileged-mode roles) and creation is idempotent (roles are cluster objects); no `BYPASSRLS` role (`pg_roles` query empty) and `draqen_app` cannot DDL; the grants matrix of DEC-1 on every table of U80 and U81, partitions get the grants of their parent; `app.set_context(...)` (no merged migration creates it) validates its arguments and returns the epoch pair `roles_epoch`, `authz_epoch`; every `SECURITY DEFINER` function is inventoried with `SET search_path` and `REVOKE ALL ... FROM PUBLIC`, executable only by its named roles (`ops.system_job_payload(uuid, text)`, `ops.next_sync_id` for `draqen_app`; an unlisted definer function fails the test); policies for NULL-workspace system rows: `feature_flags` (U81 M01: recommend a narrow read-only view or function of instance defaults with tenant precedence, no lint exception), `jobs` for the system role (U81 M02), `rate_limit_buckets` and `daily_job_runs` nil rows reachable only through a system-role path with no tenant policy (U81 M03); the queue role contract: the test calls `queue.CheckRoleContract` on the real roles (a skipped test fails CI) and the 12 grant mutations of U14 are each caught; the testkit grants are proved by a conformance test (every testkit grant exists in the migration, `draqen_app` keeps refusing privileged membership); `db.AssertRoles` passes on the real roles; bare-session policy form `nullif(current_setting(.., true), '')` on every tenant table; **closes** U81 M01 to M03, U14 B02, U62 M02 (end-to-end EXECUTE), U55 M05, U29 M08 and U80 M06, M07 (as built: M01 to M03, B02, M02 and M05 closed; U29 M08 closed by the merge of PR #34, see U29); the file name `20260101000000_roles.sql` of F27-I02 collides with U06's schema file, so the next free timestamp is used; **proposal awaiting owner:** size L (scope grew from M), and how tables created by later migrations get their grants (F27-I02 and 01 4.5 name `ALTER DEFAULT PRIVILEGES` for `draqen_migrate`; recommend an explicit grant block in each migration, checked by `migrationlint`, not default privileges) **Merged batch 6** (`draqen-api` #47, `41cc0fe`, Nov 25, three review rounds, 22 finding rows, 8 Blockers, size stayed L): as built in 2.2 `platform/db` (roles script `deploy/sql/draqen_roles.sql`, `ops.role_report` and `ops.check_roles`, `app.set_context` returning the (0, 0) sentinel, `db.AssertRoleGraph`, restrictive nil-only system policies, two instance-only definer functions, two views, column grants) and the table of grants in `data-model/01` 4.5 (as built). `migrationlint` gained the grant-block rule (exact object and schema, exact function signature with `REVOKE ... FROM PUBLIC`, `GRANT ... TO PUBLIC` refused, `set_config` only inside the pinned `app.set_context`). **Follow-up merged:** PR #51 (`8e544e5`, Dec 1) closed the relay loader and inbox claim (W1B6-4) and the `rate_limit_buckets` interface (W1B6-3), see the follow-up paragraph in 2.2. Owner decisions still open: the U88 flush role, other `system.*` alert types, managed-service (Neon) behaviour of the role script (UNVERIFIED), the grants of an erasure `redact` job (no unit yet). | L | U59 |
| U59 | Definer-function inventory lint | infra | `tools/lint/definerlint/main.go`, `tools/lint/definerlint/testdata/*.sql` | U58 | CI fails a `SECURITY DEFINER` function that is not in `data-model/01` 3.0.3, lacks `SET search_path`, is executable by PUBLIC, or takes the workspace as an argument outside the PRE list; after PR #51 the inventory includes the four follow-up functions and the lint (or a test beside it) should also assert that a new partition gets FORCE RLS and its parent's grants | S | U58 |
| U60 | Two-step claim helper (`SET LOCAL ROLE draqen_app` after the claim) | api | `internal/platform/db/{claim,roleswitch}.go`, `tools/lint/systemrolelint/main.go` | U05, U58 | a claimed job runs its handler as `draqen_app` with `app.set_context`; lint rejects a tenant table access in a function that runs as `draqen_system`; works through the Neon pooler (S4 step 12 measurement recorded, fallback two pools) | M | U59 |
| U61 | Zero-rows suite (extension of U57) | infra | `internal/platform/testkit/oracle/zerorows.go`, `tests/oracle/zero_rows_test.go` | U57, U58 | a bare session as `draqen_app` sees 0 rows and writes 0 rows in every table of `schema.json` with `scope=tenant`; `draqen_system` cannot `SELECT *` from a tenant table; every definer function has `proconfig search_path` | S | U59, U60 |
| U62 | `NextSyncID` helper and lock-order lint (DEC-2) | api | `internal/platform/syncid/{next,order}.go` (`next.go` exports `NextSyncID(ctx, tx, n)`), `tools/lint/lockorderlint/main.go` | U05 | `ops.next_sync_id` reads `ws` from the GUC; one id per chunk; lint rejects `NextSyncID` before `audit.write`, a `team_counters` or issue-row statement, or an epoch bump in the same function (`data-model/02` 3.1 table) **Batch 5 (merged, PR #35, `a16289b`, two review rounds):** as built in 2.2 `platform/pgtx`. Open: M06 `MaxRange` and the export surface (proposals awaiting owner); `lockorderlint` is wired into `make lint-platform` by the merger (U77 merge), but the failing-fixture job covers only `tenantctxlint` and `cachekeylint` (U99). | M | U63, U64 |
| U63 | Lock-order concurrency test (six transaction shapes) | infra | `tests/lockorder/{shapes,pairs}_test.go` | U62 | pairs of create, move, bulk status change, comment, access change and publish run concurrently under `lock_timeout = 2s` for 60 s with no deadlock and no timeout **Merged batch 6** (`draqen-api` #44, `771a9ee`, Nov 25, 9 finding rows, 3 Blockers): runs on the real roles (the `draqen_app` EXECUTE on `ops.next_sync_id` exists since U58; U62 M02 is closed end to end). All 21 pairs run concurrently for the whole interval, each pair and lane in its own workspace on a 200-connection pool; a wait counts only when the peer's `pg_blocking_pids` contains this side's pid; `lock_timeout` is read back in every transaction; for every shape and lockable resource a holder blocks the shape and the rows it holds are probed with `FOR UPDATE NOWAIT` against the hard-coded spec order, so a reversed order fails; all 10 mutations of two scripts fail the suite. After the rebase onto U58 `draqen_app` has only SELECT on `workspace_sync`, so the suite probes the sync row through a test definer function `lo_probe_sync`. Stand-in schema (comment inserts issue 1, no outbox or `change_log` rows, no workflow rows) stays approximate until those tables are used (owner decision M03). | M | U62 |
| U64 | Async audit sealer and verifier (DEC-2, DEC-3) | api | `internal/platform/audit/{seal,verify,anchor}.go`, `db/migrations/platform/0007_audit_sealing.sql` | U05, U58 | `audit.write` inserts an unsealed row and a payload row; the hourly sealer assigns `workspace_seq`, `prev_hash`, `row_hash`, `sealed_at` in batches of 5,000; the anchor covers sealed rows only; verification passes after a payload is erased; only the NULL to value update is allowed | L | U62 |
| U65 | Per-user cursor for user-private state | api | `internal/platform/usercursor/{cursor,store}.go`, `db/migrations/platform/0008_user_cursor.sql` | U05 | read, unread and snooze changes write a per-user cursor row and never allocate a `sync_id`; a sync client sees them through its own cursor | M | U62 |
| U66 | Segmented authorization epochs (`roles_epoch`, per-subject epoch) | api | `internal/platform/authzepoch/{bump,read}.go`, `db/migrations/platform/0009_authz_epochs.sql` | U05, U58 | `app.set_context` returns both epochs in the same round trip; a group change bumps member epochs in one ascending batch; a role change bumps only `roles_epoch`; snapshot key is the pair; **the pair lives in `db.TxInfo`, read from each transaction's own `app.set_context` (not on `reqctx.Actor`): a revocation committed between two transactions of one request is effective in the second; `authz` outside a transaction returns `ErrNoTxContext`** | M | U62 |
| U67 | Partition job v2: classes S, M, L, 30-day pre-creation, default partitions (DEC-3) | infra | `internal/platform/partitions/{classes,create,gate}.go`, `db/migrations/platform/0010_partition_classes.sql` | U05 | `partition_registry.class` set for every managed table; every PART table has a `DEFAULT` partition; a row in a default partition raises the alert and flips the write gate, clearing when moved; PART-D pre-created 30 days **Batch 4:** `partition_registry` already exists (created by U80, which owns it): reuse it, do not recreate it; every partition this job creates must `ENABLE` and `FORCE` RLS (testdb refuses a partition without it); rows outside the bootstrap window sit in the DEFAULT partitions, whose gate this job reports. | M | U68 |
| U68 | Hold-aware drop with copy-out and `notification_keeps` | api | `internal/platform/partitions/{hold,copyout}.go`, `db/migrations/platform/0011_held_tables.sql` | U67 | a partition with rows of a held workspace is copied to `<table>_held` and then dropped in one transaction; other tenants' rows are not pinned; `keep` notifications land in `notification_keeps`; release removes the copy | L | U67 |
| U69 | `audit_payloads` writer and retention matrix test | api | `internal/platform/audit/{payload,matrix_test}.go`, `docs/runbooks/retention-classes.md` | U64 | personal fields are written to `audit_payloads` only; the class table of `data-model/06` 14.1 equals the seeded `retention_targets`; per-workspace knobs exist only for `notifications_read` and `audit_log` | M | U68 |
| U70 | `erasure_targets` registry and `erasure.redact` job | api | `internal/platform/erasure/{registry,redact,job}.go`, `db/migrations/platform/0012_erasure_targets.sql` | U69 | every plaintext store of 06 14.5 is registered; the job redacts by subject and by entity id (F19 RULE-13), skips held workspaces until release, writes one audit row; a test fails when a new column named in a payload catalogue is not registered | L | U69 |
| U71 | PG16 apply CI step and manifest lint (DEC-5) | infra | `.github/workflows/ddl-check.yml`, `tools/lint/migrationmanifest/main.go` | U58 | CI applies `docs/db/ddl/*.sql` after the tables of `schema.json` to an empty PostgreSQL 16 with 0 errors; every table appears exactly once in `docs/db/migrations-order.md` and every FK target is created in the same or an earlier migration | S | none |
| U72 | Freeze fan-out interfaces (stubs + fakes) | api | `internal/platform/fanout/api.go`; `internal/platform/testkit/fanoutfakes.go` | U42 | `go build ./...` passes; every `fanout` signature of section 16.2 (`ForEach`, `Options`, `Result`) compiles and is documented with section 16.3; the fake runs `fn` per placement with bounded parallelism and collects per-placement errors; `Result` fields frozen (placement, error, duration, skipped reason); no signature may change later without a PR to F00 owners (follow-up of the U42 review, resolves M01) **Merged batch 2** (`draqen-api` #8, `2eaf306`; fix `4d6c981`). As built: `DefaultParallel = 8`, `DefaultPlacementTimeout = 30 s` (never unbounded; the shorter of the parent deadline and the timeout wins; `PlacementContext`), `Result{Placement, Err, Duration, Skipped}` with `Failed()` (an unknown `SkipReason` is a failure), `SkipReason` closed set `""`, `idle`, `breaker_open`, `canceled` (`canceled` only for placements that never started; a started `fn` reports its own ctx error in `Err`; `SkipNone` means not skipped, read `Err`); an empty list is an empty success, so startup must not use `ForEach` as an availability probe. **PROPOSALS awaiting owner:** the 30 s value, the `Result`/`SkipReason` shapes and `SkipCanceled`. U49 tests `Options{}` with a blocked placement | S | U49 |
| U73 | Freeze tenant cache key interface | api | `internal/platform/tenantcache/api.go` | U42 | `Key(ws, kind, parts...)` signature frozen; decision recorded in the doc comment: nil workspace or empty kind panics in tests and returns a recognisable error key in production (never a shared key); key format `t:<ws>:<kind>:<p1>:<p2>`; `go build ./...` passes; compile-time assertion test; no signature may change without a PR to F00 owners (follow-up of the U42 review, resolves M01) **Merged batch 2** (`draqen-api` #7, `7604a38`; fix `0b1c7b7`). As built: two functions, `MustKey` (panics on nil workspace or empty kind; tests and start-up) and `Key` (production, never panics; an invalid input returns an error key `t:!:empty_kind:<ws>:<rand>` that keeps a valid workspace); a string key can never guarantee a miss, so the cache boundary (U48, U52) **must** reject error keys on reads and writes (`testkit.AssertRejectsErrorKeys`); `IsErrorKey`, `Prefix` and `ErrorMarker` are unapproved extras. **PROPOSALS awaiting owner:** bless `MustKey` in the spec (16.2, U52, U48) and the boundary rule; keep or remove the extras | S | U48, U52 |
| U75 | Contract dedupe (follow-up of U56 M01/M02) | infra | `tools/gen/routes/{refs,merge}.go`; `tools/gen/routes/testdata/refs/*` | U04, U56 | the routes generator resolves external response `$ref` (`common.yaml#/components/responses/...`) when merging fragments, with a merge fixture; the U04-owned platform contract file (edited here with U04's owner's consent) drops its 31 duplicate components and refs `common.yaml` (its local `RateLimited` becomes the shared ref); `routes -check` stays at 2 operations and 0 warnings; F28 RULE-3/8.2 (shared only in common) holds; PROPOSAL awaiting owner (batch 2 review U56) **Merged batch 3** (`draqen-api` #15, `8c2eb93`; fixes `8edea0a`). As built: `$ref` is resolved only as a **sibling** file: one plain file name in the fragment directory (no `..`, `./`, subdirectory, backslash; a symlink escape is refused); a non-string or empty `$ref` value fails closed on the operation and on every alias hop; the platform contract drops its duplicate components and the unused `Last`, `Before`, `RequestIdHeader` parameters. An unexplained one-off `go test -race` failure on the first run was not reproduced (4 reruns clean). | M | F28-U01 |
| U76 | Shared registry decoder (follow-up of U41 M05) | infra | `tools/gen/internal/vocab/*.go` | U03, U41 | the U03 vocabulary and catalogue decoding lives in one importable package used by `eventcat`, `permcat` and `registries` (their main files change to import it only); a catalogue with an unknown section fails the same way in all three (the divergence test of U41 passes); PROPOSAL awaiting owner **Batch 5 (merged, PR #31, `8b00aee`):** decoding is shared, **validation is not** (the earlier `doc.go` text was wrong): a catalogue with `member_types: []` is rejected by `permcat` but accepted by `registries` and `eventcat`, so the U03 gate (`eventcat` and `permcat` before `registries`) is mandatory; a duplicate `catalog_version` is now rejected by all three; real-catalogue test counts come from the snapshot via `DRAQEN_CATALOGS`. Open (proposals awaiting owner): G01 the U82 docs mention an override-file option that exists neither on main nor in the PR (recommend correcting the U82 docs; the alternative is a reviewed loader, see U91), and moving the U82 validation into `vocab`. | S | all |
| U77 | CI wiring for generators and lints | infra | `draqen-api/Makefile` | U25, U41 | CI checks out the docs at a pinned revision, runs `eventcat`/`permcat`, then `registries`, `routes` and the other generators to generate and only then `-check` (generated Go is not committed, so `-check` on a bare checkout reports drift); the six `tools/lint` commands run in stage 1 (`-require-registry` after U11); the Makefile uses `smallfiles` instead of `tools/lint-lines`; `-catalog` points at the docs checkout; PROPOSAL awaiting owner **Batch 3 evidence:** on a fresh clone of main the `eventcat`, `permcat` and `registries` `-check` runs report drift (missing generated files) until generated; `eventcat` with `DRAQEN_CATALOGS` passes the real catalogue (825 events); the permcat adapter (U82) joins the same step. **Batch 4 additions (proposal awaiting owner):** `make lint` also runs `tenantctxlint` and `cachekeylint` (U52 M04) with a CI job that must fail on the bad fixtures; batch 4 evidence: on main the three generators' `-check` still reports only "generated file is missing" (825 events, 438 atoms generate and then pass), `lint-lines` of the Makefile is unchanged (U07 gap). **Batch 5 (merged, PR #30, `bb3ce00`):** no token and no docs checkout: `catalogs-snapshot/` holds the whole `docs/catalogs` (merged YAML, Markdown sources, addenda, `tools/merge.py`) with `MANIFEST.json` (docs commit and a SHA-256 per file); `make catalog-sync DOCS=<docs checkout>` refreshes it (refuses uncommitted changes under `docs/catalogs`) and `make catalog-check` fails only when manifest and files disagree, never when docs moves ahead (the earlier text "checks out the docs at a pinned revision" is superseded; `ci-cd.md` section 3). `tools/ci/lint-fixtures.sh` builds the lints and needs exit 1 plus the expected rule on a bad fixture and exit 0 on a clean one (covers `tenantctxlint` and `cachekeylint` only); `continue-on-error` removed from the `dbtest` job; `testkit/dockerreq.Unavailable` makes all five dbtest helpers fail instead of skip when `DRAQEN_TEST_REQUIRE_DOCKER=1`; CI runs `-tags eventcat` for events; `make lint-platform` also runs `lockorderlint` and `neonlint`; `make test-db` uses `-p 2` and tags `dbtest,eventcat`; `DRAQEN_CATALOGS` must be absolute. `tools/ci/docker-clean.sh` removes every `dq-*` container and must not run on a shared daemon (a hotfix PR is in progress). Not verified: a real GitHub run and branch protection (owner action: require the `dbtest` check). Open (proposals awaiting owner): M04 docs-side job that opens the sync PR (needs a cross-repo credential; recommend manual), m02 drop `lint-lines` once `smallfiles` covers handlers, required checks. | S | all |
| U78 | Spectral baseline (follow-up of U56 N02) | infra | `draqen-api/.spectral.yaml` | F28-U01 | measured on the merged file (batch 2: 141 warnings: `oas3-unused-component` 49, `info-contact` 31, `oas3-api-servers` 30, `info-description` 30, 1 `unrecognized-format`); `oas3-unused-component` overridden for `common.yaml` only; any new warning code fails with `--fail-severity=warn`; PROPOSAL awaiting owner | S | F28-U39 |
| U79 | Allow-list burn-down | api | `tools/lint/allow.baseline`; `internal/platform/testkit/cacheboundary.go` | U25, U05, U72, U73 | the three `clocklint` rows (`uuid.New` in `cacheboundary.go`, `time.Now` in `fanoutfakes.go`, `math/rand/v2` jitter in `db/open.go`) are removed (a one-line edit in the db open file and the fan-out fakes, with the consent of the U05 and U72 owners) by using `ids.New` and `clock` (the jitter behind a clock-package helper); `allow.baseline` for `lint.allow` drops from 4 toward 1; PROPOSAL awaiting owner **Merged batch 6** (`draqen-api` #41, `9839f34`, Nov 25, 6 finding rows): the `lint.allow` baseline went from 4 to 1; the three rows were removed (the `db/open.go` jitter is `clock.Jitter`), the one row left is `clocklint` for `Fleet.Plan` in `testkit/tenancyfakes_fleet.go` (outside the card, expires 2027-03-31). **As built:** rows are finding-scoped (`site:` function, `id:` finding id, `count`, all fields mandatory including `expires`, judged against the UTC day of `internal/platform/clock`); a changed finding under an unchanged row is reported; `typedkit.ComputeStartup` admits a reviewed root only while the row is valid, unexpired and the function has no caller and no value use; `flaglint` and `visibilitylint` are rejected as row names. Open (proposal awaiting owner): an upper bound of `expires` (recommend one year ahead). | S | all |
| U80 | Platform events, sync and audit tables (follow-up of U12 M02) | api | `db/migrations/platform/20260101000100_events_sync_audit.sql` | U06, U12 | one expand file creates `outbox`, `outbox_relay_state`, `change_log`, `workspace_sync`, `consumer_inbox`, `audit_log` and the function `audit.write()` from data-model 06 (the generated DDL under `db/ddl/` is the source); `migrationlint -base origin/main` and `migrate.Load` pass; the U12 `dbtest` suite (with the `eventcat` tag) runs against the migrations instead of a stand-in schema and passes; RLS, FORCE and composite FKs where a table carries `workspace_id`; PROPOSAL awaiting owner (U12 M02); file names use the runner's timestamp form, so the `0006_`-style names of U58 to U70 need the same rename (owner question) **Merged batch 4** (`draqen-api` #24, `326ab6a`). As built: the five time-keyed tables are RANGE-partitioned (`outbox` and `consumer_inbox` daily, `change_log`, `audit_log` and `audit_payloads` monthly) with a DEFAULT partition each, a bootstrap window (daily 2026-11-22 for 31 days, monthly 2026-11 to 2027-02) and a row per partition in `partition_registry` (06 14.3; **U80 owns it**, U67 reuses it and creates later partitions; rows outside the window land in DEFAULT). Postgres refuses a unique constraint without the partition key, so the tenant unique is `unique (workspace_id, id, <partition key>)` (the same form 06 section 5 uses for `rule_runs`); `migrationlint` rule `tenant-unique` accepts the pair, or on a partitioned table exactly the pair plus the partition key columns (U06 edit made here, minimal, with negative fixtures), and `to_tsvector` is a safe call. `audit.check_metadata` is an allow-list (`v`, `via`, `reason`, `category`, `level_id`, `import_job_id`, `restricted`; flat; anything else 22023); personal fields go only to `audit_payloads`; `payload_hash` is sha256 of the persisted row through `audit.payload_canonical` (golden vector); rows with before/after are refused until the U64 RFC 8785 encoder exists; the seal guard needs `seq >= 1`, `sealed_at`, 32-byte `row_hash`, 32-byte `prev_hash` (NULL only for seq 1), reseal refused; `next_sync_id(n)` rejects n < 1, NULL and n > 100000; no `Down` section (`Runner.Down` answers `ErrNoDown`); `search_path` narrowed to `pg_catalog, ops|audit`. Interaction fix with U07: migration `20260101000200_partition_force_rls.sql` ENABLEs and FORCEs RLS on every bootstrap partition (the merged U80 file cannot be edited; **every partition the U67 job creates must also ENABLE and FORCE RLS**). **OPEN, proposals awaiting owner:** M01 `consumer_inbox` cannot dedupe across days (PK per partition; recommend a claim function with `pg_advisory_xact_lock(hash(consumer,event_id))` and a lookup of the current and previous day, follow-up U85), M04 `change_log.change_group_id` (follow-up U86), M05 actor attribution contract with U12, M06 and M07 roles migration (ownership by `draqen_definer`, system policies, no app access to `consumer_inbox`/`outbox`; prerequisite of U58 or F27-I02), M08 `workspace_sync -> workspaces` FK in the identity migration, N01 surrogate `id` on natural-key tables (recommend dropping them with a lint natural-key rule), N02 `outbox_relay_state` defaults, retention days (DEC-3 inbox 2 d versus 06 9.7 3 d), Go `MaxRange` 1<<20 versus SQL 100000 (recommend Go = 100000). | M | U07, U14, U17, U58 |
| U81 | Platform queue, idempotency, entitlement and limit tables | api | `db/migrations/platform/20260101000300_platform_runtime.sql` | U06 | one expand file creates `jobs`, `job_kinds`, `idempotency_keys`, `usage_counters`, `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `feature_flags`, `instance_config`, `plans`, `feature_registry`, `plan_entitlements`, `workspace_plans`, `workspace_entitlement_overrides`, `daily_job_runs` per data-model 06 (`partition_registry` is not created here: U80 owns it since batch 4; `idempotency_keys` carries the `applied` column and the random generation token that U17 needs; the file name follows the runner's timestamp form and comes after `20260101000200_partition_force_rls.sql`) (the 06 section names the tables, F00 owns the Go access code); same lint gates as U80; the `dbtest` suites of U14, U17 and U18 pass against it; PROPOSAL awaiting owner (alternative: each unit adds its own migration under `db/migrations/platform/` in its PR) **Batch 5 (merged, PR #33, `ebdde52`, after review):** 15 relations (see 06 section 13 and 9): `job_kinds`, `jobs`, `daily_job_runs`, `idempotency_keys`, `plans`, `feature_registry`, `plan_entitlements`, `workspace_plans`, `workspace_entitlement_overrides`, `usage_counters`, `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `feature_flags`, `instance_config`; tenant tables have ENABLE and FORCE RLS and `UNIQUE (workspace_id, id)`, instance tables have no `workspace_id` and no RLS. Seeds are a second migration `20260101000310_platform_seeds.sql` (idempotent, `ON CONFLICT DO NOTHING`, run by the migration role): **248 job kinds** (the document names 260; the difference is in-process kinds and kinds named only in prose), **120 feature keys** (06 section 25 plus `archive_tiering`), **600 plan x key rows** (section 25 values verbatim incl. `*` proposals) and **17 non-secret `instance_config` keys**; `feature_flags` has no rows (absent = off). Gaps: `enforced_in` (`{api}`) and `owner_domain` (`06`) are placeholders for every key, `schedule_slot`, `retention_key`, per-kind timeouts are not in the sources read, `instance_config` keys not stated or secret are not seeded (06 17.2). `api_usage_hourly.hour` is UTC-fixed in any session time zone. **No grants and no system policies** (the testkit grants are test-only): the roles migration U58 owns them. Surrogate `id` plus `UNIQUE (workspace_id, id)` was added to tenant tables that 06 keys naturally (`idempotency_keys`, `usage_counters`, `rate_limit_buckets`, `api_usage_hourly`, `daily_job_runs`, `workspace_plans`) because `migrationlint` demands it: data-model convention decision proposal (06 and 98). Open (proposals awaiting owner): M01 to M03 (U58), M05 U18 database suite (U88), N01 `rings` type (06d `text[]`, catalogue `text`; recommend `text[] NULL`), 06 section 25 should state `enforced_in` and `owner_domain` per key. | M | U14, U17, U18, U19 |
| U82 | `permcat` emits an `authz.Catalog` adapter (follow-up of U10 B01 and M10) | infra | `tools/gen/permcat/emit_catalog.go`; `internal/gen/permcat/` (generated) | U03, U10 | the generated registry implements `authz.Catalog` (`Info`) with entitlement, setting gate, audit, baseline, instance, protected, member types and `api_scope` for every one of the 438 atoms; U10's decision table and oracle run on it; a row with missing member types or scope fails the generator with file:line; `-check` stable; PROPOSAL awaiting owner **Merged batch 4** (`draqen-api` #23, `c64d323`; fix `281d1b3`). As built: the generated registry implements `authz.Catalog` and the **derived security metadata fails closed**: `apiScope` classifies as admin every security-audited non-read, instance, sensitive-verb (override, publish, approve, lock, raise, import_export) and unknown action; only the reviewed `scopeOverride` table lowers a scope (`me.*.manage` write, `search.*` read; `rule.manage.team` stays admin); `is_protected` follows the protected list (unchanged: owner decision pending on `role.publish`, `workspace.owner.transfer`, `workspace.support_access.manage`) and an override file; `validateCatalog` requires the `instance` flag to equal "scopes include instance" both ways; `requiredGates` (`rule.manage.team` -> `rules.leads_can_manage`) must be present or generation fails; `-out` equal to the catalogue output is rejected before any write. Tests: `TestAPIScopeFailClosed`, `TestRealCatalogueScopes` (no security-audited atom is write; the 9 named atoms admin), `TestInstanceFlagMustMatchScopes`, `TestRequiredGateMustBePresent`, `TestOutCollision`. Generated Go is still not committed; with it generated main builds, vets and `-check` passes (825 events, 438 atoms). **OPEN, proposals awaiting owner:** B02 `security.level.override` has no gate in the merged catalogue and the frozen `AtomInfo` has no conditional gate or Owner exception (recommend (a) extend `AtomInfo` additively with a conditional gate and an Owner exception, cross-PR to U10, follow-up U90; (b) enforce in the U11 composer only); M02 the 516-case table was not re-run (needs persona fixtures): disagreements guest/`issue.update` ceiling versus no_grant, and `write` key versus `issue.delete` and `rule.manage.team` now admin scope (`credential_scope`) versus fixture `no_grant`; the owner decides whether delete is write-scope, then the oracle is reconciled (follow-up U91); **the 438 classifications need owner review** (recommend `issue.delete` and `rule.manage.team` stay admin-scope); the catalogue needs a `setting_gate` column schema for all gated atoms (only 1 exists today; follow-up U91). | M | U11, U19, U23 |
| U83 | Credential `expires_at` in `reqctx` and authz (follow-up of U10 B02 and B04) | api | `internal/platform/reqctx/credential.go` (additive field); `internal/platform/authz/credential_expiry.go` | U02, U10 | `reqctx.Credential` carries `ExpiresAt` (zero = none); the plan cache entry expires at the earliest of 60 s, membership, assignment and credential expiry; an expired credential denies on a cache hit; additive edit of a frozen type listed in the PR; PROPOSAL awaiting owner (share-level clamp B04 waits for the same decision) | S | U09, U19 |
| U84 | Events lints (follow-up of U12 M04 and M07) | infra | `tools/lint/eventlint/{main,rules}.go`; `tools/lint/eventlint/testdata/*` | U12, U25 | a `Batch.Queue` call is flagged outside the approved sink; I/O between `NextSyncID` allocation and commit is flagged (positive and bypass fixtures: alias import, helper call, goroutine); zero findings on the repo; PROPOSAL awaiting owner | S | all |
| U85 | Consumer-inbox claim window to 48 hours (follow-up of U80 M01; rescoped Dec 4 2026 after the owner dropped the original code PR) | api | `db/migrations/platform/20260101000650_consumer_inbox_window.sql` | U80, U66, U97 | **Partly built by PR #51 (Dec 1):** `ops.claim_consumer_inbox(consumer, event_id)` takes the advisory lock and inserts only when no claim of the last 24 hours exists; the two-connection crash test passes without change and the row's own `...000400` and `...000550` names are not used. **Owner decision Dec 4 2026:** retention is 2 days (data-model/06 DEC-3), so the window widens from 24 to 48 hours through a definer redefinition of the function using the approach that U66 merged (`SET LOCAL ROLE draqen_definer`; the migration role cannot redefine a definer-owned function directly), keeping the signature, `SET search_path`, the exact-signature `REVOKE ... FROM PUBLIC` and `EXECUTE` for `draqen_app` only; test: a claim at 47 hours is a duplicate, at 49 hours is new, `ops.role_report` unchanged; U97 requires at least 24 hours, so the change is compatible | S | U13 |
| U86 | `change_log.change_group_id` and `Complete` max-by-group (follow-up of U17 M04 and U80 M04) | api | `db/migrations/platform/20260101000500_change_log_group.sql`; `internal/platform/idempotency/last_sync.go` | U80, U17, U12 | PROPOSAL awaiting owner (recommended option (a)): additive column `change_log.change_group_id uuid` plus index written by `events` with each chunk (U12 propagation); `Complete` derives `LastSyncID` as the max `sync_id` of the request's group; test with a 3-chunk batch killed after chunk 2 | S | U19 |
| U87 | Idempotency boot checks (follow-up of U17 M05 and M06) | api | `internal/platform/router/boot_idempotency.go` | U17, U08 | PROPOSAL awaiting owner: boot fails when an `Idempotent` route is not covered by `IdempotencyMW` and when an `Idempotent` operation has no mode; negative fixture for each; recommend startup failure **Merged batch 6** (`draqen-api` #40, `55d8633`, Nov 25, 8 finding rows, 3 Blockers): as built in 2.2 `platform/router`. Open (proposals awaiting owner): generated write-envelope mode reaching the router (M02: `Mode func(op)` at U23 wiring, recommended), which operations require a key (M03, `RequireKey` hook exists), the database prerequisites check (tables, `claimed_until`, fence path, app grants), which no unit owns yet. | S | U23 |
| U88 | Usage and entitlement database adapters (follow-up of U18 B01, B04, B05, M02, M05 to M07) | api | `internal/platform/usage/pg_sink.go`; `internal/platform/entitlements/pg_loader.go` | U18, U81, U80 | PROPOSAL awaiting owner: Postgres `Sink` with a batch id in `Upsert` and database dedupe (an ambiguous commit counts once), crash-durable atomic upsert plus threshold crossing plus outbox in one tx, exact in-tx `rule_evaluations`, licence expiry in the snapshot, the 95-key catalogue and rule mappings; decision on an error channel for `Meter.Used` first; `dbtest` for crash between flush and commit **Batch 5 additions (proposal):** the U18 database suite (plan resolution, overrides, counter flush on the real roles; U81 M05) belongs here; the flush writes run as the system role, whose grants come from U58. **Merged batch 6** (`draqen-api` #45, `f4bbe35`, Nov 26, two review rounds, 27 finding rows, 14 Blockers): as built in 2.2 `platform/entitlements`, `platform/usage`; contrary to this card the flush runs as `draqen_app` per workspace under `app.set_context` (open owner decision, proposal awaiting owner: keep that and amend the card, or a column-limited system aggregate interface). Migrations `20260101000505_usage_events_licenses.sql` and `20260101000510_usage_events_grants.sql`. | M | U19, U20 |
| U89 | Typed renderer-missing error in `apperr` (follow-up of U18 M04) | api | `internal/platform/apperr/typed_missing.go` | U18 | PROPOSAL awaiting owner: a low-level typed error recognised by `apperr` replaces the 500 when `entitlements` has no `Renderer` (`TestReviewMissingRenderer`); no import cycle | S | U19 |
| U90 | `AtomInfo` conditional gate and Owner exception (follow-up of U82 B02) | api | `internal/platform/authz/gate_conditional.go`; `tools/gen/permcat/emit_gate.go` | U82, U10, U11 | PROPOSAL awaiting owner (recommended option (a)): `AtomInfo` gains an additive conditional gate and Owner exception; `security.level.override` gets its gate (`security.admins_see_all` for Admin, Owner always); the 300-case table and the U11 oracle cover both signs; every `AtomInfo` implementation that lacks the field denies | M | U57 |
| U91 | Catalogue `setting_gate` column and scope review of 438 atoms (follow-up of U82 B04 and M02) | infra | `catalogs/permissions.md` (column addendum); `tools/gen/permcat/scope_override.go` | U82 | PROPOSAL awaiting owner: a `setting_gate` column schema for every gated atom (only `rule.manage.team` exists today); owner review of the 438 `api_scope` classifications (recommend `issue.delete` and `rule.manage.team` stay admin-scope); the 516-case persona table is reconciled against the generated registry | S | U57 |
| U92 | Owner flag in `ActorSnapshot` (follow-up of U11 M02) | api | `internal/platform/authz/snapshot_owner.go` | U10, U11 | PROPOSAL awaiting owner (recommended option (a)): the snapshot carries an owner flag so the override stays available to an Owner when `security.admins_see_all` is off; test: Owner sees, Admin does not; every snapshot loader without the flag denies the exception | S | U57 |
| U93 | `Terms()` same-customer over-hide (follow-up of U11 cross-PR) | api | `internal/platform/authz/terms_customer.go` | U10, U11 | the `Terms()` L3 clause over-hides rows of the actor's own customer; `TestNoLeakWhenTheActorHasNoCustomer` (181 diffs) goes green in both directions (no leak, no over-hide); PROPOSAL awaiting owner | S | U57 |
| U94 | Detached events hardening (follow-up of U40 M02 to M07) | api | `internal/platform/events/detached_dedupe_store.go`; `internal/platform/obs/dims_detached.go` | U40, U80, U22 | PROPOSAL awaiting owner: additive `Event.DedupeKey` (recommended A), a PG claim table for a shared dedupe window (A), refusal at dedupe capacity (A), copy of the Event, bounded async sinks, and the `code` dimension of `events_detached_failed_total` in `dimKeys` so it survives Minimal | S | F06 |
| U95 | testkit hardening (follow-up of U07 and the U80 flake) | api | `internal/platform/testkit/fakes_queue.go`; `internal/platform/testkit/testdb_reap.go`; `internal/platform/testkit/testdb_parallel_test.go` | U07, U80 | `TestQueueKeepsOtherQueuesAndDeliversLivePublishes` waits for the ack (360 reruns pass, `-race -count=20`); reaper handles pid reuse (start time check) and has a test with a second process; `TestParallelClones` proves isolation by asserting distinct row sets; pgvector image hook documented (U07 N01 decision pending); test containers start with `--rm` and are removed with `docker rm -fv`, and the reaper removes the anonymous volumes of killed runs (batch 4: about 1,100 orphaned volumes filled the docker disk) **Batch 5 additions:** the Docker incident of batch 5 (an agent ran an unfiltered `docker rm` and leaked 1,017 anonymous volumes, 39 GB, which filled the disk): test code and scripts remove only containers that carry their own prefix or label, never `docker rm` by an id list or a `docker ps -q` list piped to `xargs`, never `docker volume prune` or `docker system prune` on the shared daemon, and the reaper removes only what it started; the flaky claims of batch 5 were caused by container removals of another agent (`testdb: clone failed`, `conn closed`, `unexpected EOF` did not reproduce). **Merged batch 6** (`draqen-api` #42, `52acb9d`, Nov 25, 8 finding rows, 3 Blockers; with the hotfix PR #39 `c76f7b6` that landed first): a volume is removed only when the reaped container mounts it, the container carries the testkit label and `docker volume inspect` shows the anonymous-volume label (never a name pattern; a 64-hex named volume survives); the process start time is recorded in the label `draqen-testkit-start` and compared with a later `ps` reading of the same host (no daemon clock; unknown start means alive); `TestParallelClones` compares the exact row set of every clone; every reaper subprocess has a 20 s timeout. Open (proposals awaiting owner): hostname identity versus a per-machine random id (B02), Windows liveness (M04, recommend unix only). | S | all |
| U96 | Settings tables (follow-up of U20, batch 5) | api | `db/migrations/platform/20260101000600_settings.sql` | U06 | creates `setting_defs` (instance-only, no `workspace_id`, read-only to tenants) and `settings` as data-model 03 3.30 and section F define them, with ENABLE and FORCE RLS and `UNIQUE (workspace_id, id)` on `settings`; no grants (U58 owns them); module per `db/migrations/modules.yaml`; same lint gates as U81; Unit approved Dec 3 2026 (batch 39, batch 7 plan); the design below is the card proposal (alternative: U20 adds its own migration) | S | U20 |
| U97 | Postgres store adapter for the rate limiter (follow-up of U19 B02, B10, R2-B01, R2-M06) | api | `internal/platform/ratelimit/pg_store.go`; `internal/platform/ratelimit/pg_store_dbtest_test.go` | U19, U81 | Unit approved Dec 3 2026 (batch 39, batch 7 plan); the design below is the card proposal: a `Store` on the system pool that reaches `rate_limit_buckets` ONLY through `ops.limiter_merge_bucket` and `ops.limiter_read_bucket` (PR #51; `draqen_system` has no table privilege any more) and `api_usage_hourly`, and that passes `storetest.Run` and every item of `storetest.Pending` (RLS and the system-only access path, concurrent merges, durable receipts so a replayed `Batch` counts once, integer limits, cancellation, the lease read, global subjects with a NULL workspace, the UTC hourly usage upsert); first decisions: the bucket key (U19 B10 workspace-inclusive key against U81 M03 global key with a system-only path) and the atomic slice reservation, which needs a `Store` interface change (R2-B01); `dbtest` on the real roles after U58; **acceptance criteria added by the U29 merge:** the PR creates the marker file `internal/platform/ratelimit/.u97-pgstore-landed`, removes the `rate_limit_buckets` seed-plan exemption and the `system_buckets` policy exemption of the security suite (it fails otherwise), and a contract migration drops the inert `system_buckets` policy | M | U88, U20 |
| U98 | Neon pooler and role suites on the real roles (follow-up of U55 M05, M07) | api | `internal/platform/db/neon_realroles_dbtest_test.go` | U55, U58 | Unit approved Dec 3 2026 (batch 39, batch 7 plan); the design below is the card proposal: the PgBouncer suite uses the real `app.set_context` and the real roles instead of a test-set GUC; a real `db.begin`, `set_context` and retry-counter test with a counted injected wake failure; the opt-in smoke on the `spikes` branch only after the owner adds the reviewed endpoint id to `deploy/neon/spikes_endpoints.txt` | S | all |
| U99 | CI follow-ups of batch 5: lints see generated code (follow-up of U77, U62 M05, PERF-LINTS) | infra | `Makefile`; `tools/ci/lint-fixtures.sh`; `tools/lint/lockorderlint/unanalysed.allow`; `tools/lint/typedkit/pending.go` | U77, U62, U55, U52 | Unit approved Dec 3 2026 (batch 39, batch 7 plan); the design below is the card proposal: CI generates `internal/gen/*` before the lints, so the two `unanalysed.allow` rows (`[eventcat]`, `[dbtest+eventcat]`) and the `pending.go` exception for ungenerated imports are removed; `lint-fixtures.sh` also fails when the bad fixtures of `lockorderlint` and `neonlint` are accepted; branch protection requires the `dbtest` check (owner action, listed; the workflow file itself belongs to F27-I25) | S | all |
| U100 | golangci-lint zero-baseline hygiene (follow-up of the batch 5 CI repair; owner-approved Dec 3 2026, batch 39) | infra | `.golangci.yml`; `tools/ci/golangci.sh` | U99 | fix the 101 findings (in whatever files the linter reports, only those lines; the `lint` target of `Makefile` and the workflow step are edited only if U99 has merged and the PR lists the edit) that the golangci-lint job reported on the tree of batch 5 (number to be re-counted on the final tree, UNVERIFIED today) and re-enable the linter in the PR job with NO baseline file and NO new `nolint` without a written reason; the set of linters stays the one of `ci-cd.md` (errcheck, gosec subset, the defaults); runs last in its batch so it rebases on every other PR and touches no line another open PR owns; CI fails when a finding appears. Making `platform-checks`, `dbtest` and `smallfiles` required checks on `main` is an OWNER GitHub setting, not part of this unit (listed) | M | none |
| U101 | Test containers honour `DRAQEN_TEST_CONTAINER_PREFIX` and the reaper opt-out (follow-up of the batch 7 Docker findings; PROPOSAL awaiting owner, Dec 4 2026) | api | `internal/platform/testkit/testdb_prefix.go`; `internal/platform/testkit/testdb_prefix_test.go`; `internal/platform/testkit/security/privileged_test.go`; `internal/platform/visibility/pg_setup_dbtest_test.go` | U95, U29, U98 | (additive edits of `testdb_cluster.go` and `testdb_reap.go`, owned by U07 and U95, are listed in the PR) the testkit cluster, the security suite and the visibility harness name their containers `<prefix>-...` where the prefix is `DRAQEN_TEST_CONTAINER_PREFIX` when set (the default stays `dq-testkit-`, `tests/roles` already honours it) and the stale-container reaper removes only containers of its own prefix and has an explicit opt-out (environment variable, documented), so a parallel agent or a second worktree never reaps another run's containers; a test starts two prefixes side by side and proves each reaper leaves the other's container alone; no `docker rm` by an id list | S | all |
| U102 | PgBouncer helper cleanup of the U55 suite (follow-up of the batch 7 Docker findings; PROPOSAL awaiting owner, Dec 4 2026) | api | `internal/platform/db/neon_bouncer_ext_dbtest_test.go` | U55, U98 | the bouncer container and the bridge network created by the helper are removed on every exit path (test failure, panic, `t.Fatal`, signal), proven by a test that fails the suite on purpose and then asserts through `docker ps -a` and `docker network ls` filtered by the unit's own prefix that no container and no network remains (27 `dq-u55-*` networks leaked and exhausted the address pools of the shared daemon); the name uses the shared prefix of U101 when set | S | none |
| U103 | Lint loaders return accumulated errors (follow-up of U99, the `load.go` issue of PR #53; PROPOSAL awaiting owner, Dec 4 2026) | infra | `tools/lint/lockorderlint/load.go`; `tools/lint/typedkit/load.go`; `tools/lint/lockorderlint/testdata/*`; `tools/lint/typedkit/testdata/*` | U99, U77 | the loaders return every type error they collected (today the `errs` map is returned next to a nil error and an incomplete `types.Info` can hide a call), each lint exits 2 with the full list, and a failing fixture with two independent type errors proves both are reported; accounting (packages loaded, errors kept) is printed; no new allow-list row | S | none |

## 11. Test plan

**Unit (Go, `-race -shuffle=on`)**
- `apperr`: golden `problem+json` for all 17 codes; `Wrap` for SQLSTATEs 23505, 23503, 23514, 40001, 55P03, 57014, 42501; localisation fallback to English.
- `db`: config builder per mode asserts exec mode, pool sizes, DSN host rules (rejects pooler host for `MigrateDSN`), timeouts; `WithTx` against a fake pgx records GUC statement first; retry count; OnCommit order; panic safety.
- `router`: table lookup (static, param, trailing slash, 405 with `Allow`), boot-time missing handler listing, body cap, CORS cases, cursor encode/decode/mismatch, pagination bounds (`first` 0, 251, `last`+`first`).
- `authz`: the 300-case table (01 4.2): ceiling vs elevated role, API key `read` scope on a write atom, view-as intersection, group-assigned role, expired assignment, team scope ancestor with `team.inherit.access` false, label-scoped deny, closed field set, transition ACL deny/allow, protected owner atom, setting gate `rules.leads_can_manage`, instance atom without realm. Property test: random role matrices -> `Plan` predicate evaluated in-memory equals `Can` on 10k random issues.
- `visibility`: golden SQL per archetype (Owner, Developer, Support agent, Product manager with team deny, Customer org mode, Customer own mode, Guest with share, cross-company org member, security-level member, security admin with override on/off, API key team-restricted, view-as); layer order; `sqlb.Bind` nesting.
- `events.Unit`: sequences with 1, 5, 40 events; rollback; coalescing; IK constructors; validation failures; truncation and spill thresholds (16 KB, 200 KB exact boundaries).
- `idempotency`, `entitlements`, `usage`, `flags`, `ratelimit`, `settings`, `config`: as in the RULE table; ratelimit math uses fake clock: bucket refills, `Reset` equals `now + level/leak`, 25-request flush, two instances sharing a bucket stay within `instances x 1 s` of truth.
- Lints: fixtures for each rule (file at exactly 80 and 81 lines; two handlers in one file; `time.Now` in business package; raw `app.workspace_id`).

**Contract (OpenAPI conformance)**: `contract/platform.yaml` lint (spectral ruleset incl. `x-permissions` required on non-public ops); `oasdiff breaking` on platform components (additive only); `/health` and `/version` responses validated; every problem body from the error tests validated against `Problem`; `GateFailed` schema validated with a gate fixture; merged openapi builds with all module fragments `$ref`ing platform components.

**Integration (real Postgres 16 via testcontainers; template DB)**
1. RLS suite over every tenant table (generated from catalog of tables with `workspace_id`): no context errors; wrong context returns zero rows; insert with foreign workspace fails `WITH CHECK`; `draqen_app` cannot `SET ROLE`/alter policies.
2. Migration runner: empty -> head for all modules in topological order; idempotent re-run; checksum tamper; notx dirty/repair; N-1 compat suite; contract gating; concurrent runners (second waits on advisory lock).
3. Outbox: 1k mutations x 3 events with 8 concurrent writers on one workspace: `sync_id` strictly increasing by commit order, no gaps, relay delivers all exactly once to a fake queue after injected crashes (kill relay after publish, before mark) with consumer inbox dedupe.
4. Queue (Postgres adapter): 16 workers x 10k jobs: each job runs once; reaper recovers killed worker; group_key serial order; delayed jobs; DLQ.
5. Idempotency under concurrency: 20 parallel identical POSTs -> one execution, 19 replays or `request_in_progress`.
6. Settings/config: 03 examples; lock precedence; publish conflict with two concurrent publishers (one wins, one `conflicted`).
7. Visibility `EXPLAIN` tests on `large` seed: composed issues list query has no Seq Scan on `issues`, uses `(workspace_id, team_id, updated_at, id)`.
8. DB modes: connection tests against Postgres through PgBouncer >= 1.22 (transaction mode, `max_prepared_statements=1000`, the Neon pooler stand-in, plus a pgbouncer 1.21 run for `SimpleProtocol`) with `QueryExecModeCacheDescribe`, `Exec`, `SimpleProtocol`: GUCs, `statement_timeout` and `search_path` never leak between transactions on a pool of 1 connection; `AssertRoles` fails on a BYPASSRLS app role; wake-retry unit test with an injected `57P03`; a `nightly-neon` job repeats the suite against a real Neon branch once `NEON_API_KEY` exists.

**Floci/e2e (`dq up`)**: API Gateway -> Lambda; SQS relay -> `worker-events`; EventBridge Scheduler tick; migration custom resource; DLQ redrive after 5 receives raises `system.dlq_message_received`.

**Security**: tenant isolation (user of workspace A with workspace B id in path/header/cursor/body on 30 representative routes -> 404/403, no data); IDOR matrix; hidden-resource 404 vs 403 oracle test (response time and body equal for nonexistent vs invisible); cursor tampering (changed filter hash); SQLi corpus on `order_by`, `filter`, `after` (whitelist order columns; parameters only); header injection (`X-Request-Id` CRLF); oversized body; JSON depth bomb (limit 64); CORS reflected origin; token in logs scan; `govulncheck`, `gosec`, semgrep custom rules (no raw SQL concatenation, no `http.DefaultClient`).

**Performance (budget `15-performance-budget.md`)**: router overhead < 100 us p99; `authz.Can` warm < 50 us (10k-member workspace snapshot), `Plan` compile < 1 ms; visibility composition < 300 us; `WithTx` overhead (begin + GUC + commit) < 1.5 ms p50 on local Postgres; `events.Unit` with 5 events < 3 ms DB time; API list endpoints p95 < 150 ms at 1M issues (k6 `large`); idempotency check < 1 ms; rate-limit `Admit` < 20 us in-process; cold start of `api` (arm64 Lambda, no DB) < 150 ms init (verify, ADR-011 estimate 50-150 ms); binary sizes per ci-cd budgets.

**Accessibility / i18n**: not applicable to F00 itself except error i18n: pseudo-locale `en-XA` run renders every `message_key` of `apperr` constants (key parity test between Go constants and `i18n-keys.md` list; missing key fails CI).

**Migration tests**: runner tests above plus `TestSchemaLint` over all modules' migrations (RLS/FORCE/composite FK/unique(workspace_id,id)/partition registry).

## 12. Observability

- **Log fields** (always): `ts, level, msg, request_id, trace_id, release, stage, workspace_id, user_id, actor_type, member_type, route, op, status, duration_ms, cost, chain_id, chain_depth`; worker lines add `queue, kind, job_id, attempt, event_id`; DB slow queries (> 200 ms) add `sql_fingerprint` (never parameters).
- **Core metrics (emitted at every level; CloudWatch alarms)**: `http_5xx_rate`, `http_p95_ms` by route group, `outbox_lag_seconds`, `outbox_unrelayed`, `dlq_depth` per queue, `job_dead_total`, `rate_limit_store_errors`, `db_pool_in_use`, `db_connect_errors`, `rls_violation_total` (alarm on any), `migration_dirty` (alarm), `authz_cache_hit_ratio`.
- **Standard-level (EMF custom metrics, dashboards)**: per-route `requests`, `latency_ms`, `cost`, `throttled`; `authz_can_us`, `visibility_compose_us`, `tx_ms`, `sync_id_alloc_ms`, `events_emitted` by type group, `idempotent_replays`, `entitlement_denied` by key, `usage_flush_rows`, `flag_evaluations`, `settings_cache_miss`.
- **Full-level**: OTel spans `http.request > db.tx > events.unit > outbox.emit`, `queue.consume`, `job.run`; X-Ray sampling 5 % at Standard (ADOT layer), 100 % of errors; propagate `traceparent` through `queue.Message.Meta`.
- **Alarms (CDK `Observability` stack)**: `outbox_lag_seconds > 300` (5 min) warning, `> 600` critical (also `system.outbox_lag_alert`); `dlq_depth > 0`; `http_5xx_rate > 1 %` for 5 min; `rls_violation_total > 0`; `db_connect_errors > 5/min`; Lambda `api` throttles > 0; `migration_dirty = 1`; `ratelimit_store_errors > 10/min`.
- **Dashboards**: "Platform health" (request rate, p50/p95/p99, 5xx, throttles, pool use, cold starts); "Eventing" (outbox lag, relay rate, queue ages, DLQ, job states by kind); "Tenancy and authz" (cache hit ratio, denied atoms top 10, override reads); "Cost and limits" (usage thresholds crossed, 429 by endpoint).
- `observability.level` can be raised per incident by flag without redeploy (D-ci-4); `system.config_reloaded` records changes.

## 13. Rollout

- **Entitlement/flag keys**: F00 introduces none for end users. Operational flags (`feature_flags`): `platform.ratelimit_enforce` (default on; `false` = measure only), `platform.request_validation` (default on; kill switch for kin-openapi validation if a schema bug blocks traffic), `platform.visibility_temp_join` (default on), `platform.relay_inproc_kick` (default on).
- **Migration order**: first migration of the whole product is `platform/20260101000000_schema.sql`; then modules in `modules.yaml` order. Requests to 01 (`roles_epoch`/`authz_epoch`, extended `app.set_context`) and 06 (`jobs.dispatched_at`) land in their modules' first migrations and are prerequisites of U10 and U14 integration tests (fakes until then).
- **Backfills**: none. The `setting_defs` upsert is idempotent at boot.
- **Wave order** (18): U00 freezes first; U01-U05 parallel; U06-U09 next; U10-U14 then U15-U24; lints/CLI/tests continue in parallel. Modules (Wave 1) start when U00 merged plus fakes; they integrate with real implementations as units land (no signature changes after U00; additive only, via PR to F00 owners).
- **Kill switches**: flags above; env `QUEUE_MODE=postgres` fallback if SQS misbehaves; `DB_MODE` switch requires redeploy only (no rewrite); `OBS_LEVEL` live.
- **Docs to update**: `ci-cd.md` (add `authzlint`, `visibilitylint`, `rawsqllint`, `clocklint`, `migrationlint` to stage 1, `dq gen --check` to stage 3), `testing-strategy.md` (reference `internal/platform/testkit`), `README-docs-index.md` (F00), integrator folds `F00-events.md` into `catalogs/events.md` at catalog merge (T5).

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F00-1 | Migration tool | (a) `goose` library wrapped by our runner (module folders, phases, checksums), (b) `atlas`, (c) fully custom | (a) own thin runner modelled on goose semantics, with its own `platform.schema_migrations`; SQL files stay goose-compatible (`-- +goose Up/Down`) so switching is cheap | Re-tooling cost of a few days; files unaffected |
| D-F00-2 | Runtime OpenAPI request validation in prod | on everywhere (lazy per route) / dev+test only | on everywhere with kill switch `platform.request_validation` | Slight CPU and cold-start cost if off is needed later; security gap if validation off by default |
| D-F00-3 | pgx exec mode on `neon` and `rds-proxy` (changed Nov 20: Neon default) | `Exec` (unnamed), `CacheDescribe`, `SimpleProtocol`, `CacheStatement` (Neon pooler supports protocol-level prepared statements) | `CacheDescribe` for neon and rds-proxy, `Exec`/`SimpleProtocol` fallbacks (S4 Neon arm PENDING verifies latency, GUC leak suite and pinning) | Higher latency or pinned RDS Proxy connections; one-line change per mode |
| D-F00-4 | Who implements the authz engine | F00 (platform) with 01 supplying `SnapshotLoader`, or 01 entirely | F00 implements resolution; 01 owns data, CRUD and snapshot loading | If 01 insists on owning it, move `authz/` package ownership (code unchanged) |
| D-F00-5 | Limiter store failure policy | fail open 5 min / fail closed | fail open (authenticated), fail closed for unauthenticated writes | Abuse window of up to 5 min vs availability loss on store outage |
| D-F00-6 | `jobs.dispatched_at` column for SQS mode | add column (request to 06) / dispatch only after commit (lossy) / write outbox rows for jobs | add column + `tick-jobs` republisher | Without it a crash between commit and send delays jobs until the next full sweep (needs `created_at` scan) |
| D-F00-7 | Worker identity member type | always `internal` / replay originating member type | always `internal` (01 3.0.1); user-originated checks happen before enqueue | If replayed, customer-triggered flows could wrongly lose rights; chosen default is safer |
| D-F00-8 | Cross-instance caches (authz, entitlements, settings) invalidation | TTL only / TTL + `events-config` consumer + request-time version read | version read per request for authz, TTL 30-60 s for the rest, consumer invalidation as accelerator | Stale reads up to TTL for non-authz caches |
| D-F00-9 | Custom APIGW converter vs `aws-lambda-go-api-proxy` | own 150-line converter / library | own (binary size, fewer deps, tested goldens) | Slightly more code to maintain |

## 15. Definition of done

- [ ] All interfaces of 2.2 compile, are documented, have fakes in `testkit`, and no signature changed after U00 without a PR to F00 owners.
- [ ] `contract/platform.yaml` merged; spectral clean; routes generator deterministic; `dq gen --check` clean.
- [ ] Event and permission catalogue generators consume all addenda (including `F00-events.md`); counts printed in CI.
- [ ] RLS no-context, cross-tenant, IDOR and injection suites pass (RULE-2..6, section 11) and are release blockers.
- [ ] `authz.Can` passes the 300-case table; `Plan`/`Can` property test green; visibility golden SQL for all archetypes; `EXPLAIN` test on `large` seed shows no Seq Scan.
- [ ] One-transaction emit proven: sync_id gap-free, outbox/change_log rollback, relay crash test, consumer inbox idempotency.
- [ ] Queue Postgres adapter and SQS adapter pass the same conformance suite; Floci e2e passes or records a gap with fallback.
- [ ] Rate-limit headers and numbers equal `12-api-conventions.md` section 8; idempotency matrix green; entitlements fail closed.
- [ ] Settings and config engines pass the 03 examples; publish atomicity verified.
- [ ] Migration runner applies all modules from empty, N-1 compatibility test green, migrationlint in CI stage 1.
- [ ] Small-files lint and sibling lints active in CI with zero violations (allow-list empty or justified).
- [ ] Binary sizes within ci-cd budgets; `api` cold start measured and recorded.
- [ ] Observability: log fields, core metrics, alarms defined in the CDK stack; `observability.level` reload tested.
- [ ] `dq dev` and `dq up` documented and verified on a clean machine; runbooks written.
- [ ] Requests to 01 and 06 acknowledged (epoch pair, `app.set_context` args, `jobs.dispatched_at`); catalog addenda files present.
- [ ] Docs updated (ci-cd, testing-strategy pointers); integrator note for catalog merge left in rollout.

## 16. Tenant placement and DB routing (multi-company deployment, Nov 20, ADR-013)

Source of design: `multi-company-deployment.md` (sections 4 to 6, 7, 8, 12). Tables: `data-model/06` section 30. This section **adds** interfaces and units U42 to U54 (rows are in the table of section 10); it changes none of the signatures of 2.2 except the additive fields named below. In a single-database deployment (`tenancy.mode=single_db`, the default) the resolver returns the `primary` placement, the fence check is optional and every new code path is a no-op.

### 16.1 Rules (binding)
1. Business code never sees a DSN or a placement: it receives `db.DB` from the router through `WithTx`/`Read` as today. Only `platform/db`, `platform/tenancy` and `platform/fleet` import the control store.
2. Every tenant transaction starts with `app.set_context(...)` including `placement_epoch`; the database verifies the fence (`DQ001 placement_stale`). Go maps `DQ001` to: evict the placement, re-resolve, retry the transaction **once**, else `503 placement_changing`.
3. Tier differences are limited to DSN, `search_path` and `SET LOCAL ROLE`; there is no `if tier ==` in modules (lint `tenantctxlint` also flags it outside `platform/db`).
4. No tenant data in package-level variables; caches only through `tenantcache.Key` (section 16.2).
5. System work (`TxOptions.System`) takes a `Placement` explicitly: `TxOptions.Placement` or it fans out through `fanout.ForEach`; a system transaction without a placement fails in non-single-db mode.
6. Fan-out: every relay, tick, sweep and worker loop that touches tenant tables runs per placement with bounded parallelism (default 8) and a per-placement timeout and breaker; one slow placement never delays the others.

### 16.2 Interfaces (frozen by U42; package paths under `draqen-api/internal/platform/`)
```go
package tenancy

type Tier string // "pooled" | "schema" | "silo"

type Status string // "provisioning" | "active" | "read_only" | "suspended" | "moving" | "exporting" | "pending_deletion" | "deleted" | "failed"

type Placement struct {
    WorkspaceID   uuid.UUID
    Slug          string
    DatabaseRef   string // control.tenant_databases.database_ref
    Tier          Tier
    SchemaName    string // schema tier only
    DBRoleName    string // schema tier only (SET LOCAL ROLE)
    Region        string
    Epoch         int64  // fenced in every data database
    Status        Status
    Ring          string // internal | early | standard | late
    Lane          string // standard | priority | isolated
    KMSMode       string // shared_kek | company_cmk
    KMSKeyRef     string // reference only
    S3Bucket      string // empty = shared bucket
    S3Prefix      string // always set, ends with "/"
    S3Scope       string // prefix_check | session_policy
    SchemaEpoch   int64
    MigrationState string
    Limits        Limits // cached copy of control.tenant_limits
}

type Limits struct {
    RPS, Burst, MaxConcurrency, JobsMaxRunning, JobsPerMinute, QueueWeight int
    StrictConcurrency bool
    MaxUploadBytes, MaxDBBytesSoft, MaxDBBytesHard, MaxStorageBytes int64
    KillSwitches map[string]bool // api_writes, webhooks_out, email_out, rules, imports, exports, ai, push_realtime
}

type Resolver interface {
    Resolve(ctx context.Context, ws uuid.UUID) (Placement, error)       // ErrUnknownTenant for unknown or deleted
    BySlug(ctx context.Context, slug string) (Placement, error)
    Invalidate(ws uuid.UUID, atLeastEpoch int64)                         // accelerator only; the fence is authoritative
    List(ctx context.Context, f ListFilter) ([]Placement, error)        // for fan-out (status, ring, database)
}
type ListFilter struct{ Status []Status; Ring []string; DatabaseRef string; ActiveSince time.Time }

// ErrPlacementStale is returned by db.WithTx after one retry (HTTP 503 placement_changing, Retry-After 2).
var ErrPlacementStale, ErrUnknownTenant, ErrTenantReadOnly, ErrTenantBusy error
```
```go
package db

type Role string // "app" | "system" | "auth" | "migrate"

type Router interface {
    // For returns a DB bound to the placement's pool(s). It never dials. Concurrency-safe.
    For(ctx context.Context, p tenancy.Placement, r Role) (DB, error)
    Stats() []PoolStat      // per database_ref: open, in_use, idle, evictions, wait_ms_p95
    Evict(databaseRef string)
}

type PoolSetConfig struct {
    MaxPools        int           // Lambda 4, container 16
    MaxConnsTotal   int32         // Lambda api 4, workers 2
    PoolMaxDefault  int32         // 2 pooled, 1 silo and schema
    ConnMaxIdle     time.Duration // 30s
    ConnMaxLife     time.Duration // 5m
    ConnectTimeout  time.Duration // 3s
}

// TxOptions gains (additive, merged in U42 as an intentional change of db/iface.go):
//   Placement *tenancy.Placement // required for System txs outside single_db mode
//   ReadOnlyHint bool            // read tx on a read_only placement is allowed

// Config (additive, merged in U42): Config.Router Router replaces the single-DSN fields when tenancy.mode = multi_db;
// the old fields stay for single_db and tests.
```
Frozen by U42 beyond the signatures above (batch 1 review): `Placement.Epoch` is read from `Resolve` (there is **no** `Resolver.Epoch` method; the queue attribute epoch is compared with the resolved epoch, 4.2 of the guide); `db.DBRouter` is keyed by `(database_ref, role)` and returns `ErrNoRoute` for an unknown key (fail closed); the types the spec left without a signature (`db.PoolStat`, `tenantkms.Key`, `tenantkms.Sealed`, `fleet.RunPlan`, `RunStatus`, `Item`, `SkewReport`, `CodeVersion`) now exist in `draqen-api` and are **frozen** as defined there; owners U44 (`WaitMSP95` precision and window), U48 (envelope encoding) and U46 (`code_version`, item errors in the report) may extend them additively only. `fanout` and `tenantcache` are **not** in U42; their signatures are frozen by U72 and U73 (U42 card wording "every signature of 16.2" is amended to the packages tenancy, db router, tenantkms, admission, fleet). `tenantcache.Key` resolved its comment in U73: `MustKey` panics, `Key` returns an error key (merged batch 2).

**Frozen or changed by batch 2 (merged `bdf8ce6`):** `ports/keybox.Box` is `GenerateDEK(ctx, kekID, aad)`, `Unwrap(ctx, kekID, wrapped, aad)`, `Rewrap(ctx, from, to, wrapped, aad)`; the aad is the canonical encoding of `{workspace_id, purpose, v}` that `tenantkms` binds, and a nil aad equals empty (no context). `Box` has no `WrapDataKey`/`UnwrapDataKey` and cannot wrap caller-supplied bytes (F17 and F30 now cite the real API). `ports.Caps.Validate(flags, limits []Cap)` takes the two closed lists of the port (pushfan `KnownFlags`/`KnownLimits`), rejects unknown names of either kind, negative limits and a name of the other kind. Fakes route every untyped error through `ports.Sanitize` (kind `unavailable`, cause kept for `errors.Is`, never printed), the proxy upload fake sets `VerifyAfter`, and a slow-subscriber drop releases its goroutine. `db`: see U05 (privileged-role refusal, system pool only for worker, scheduler and test, role and GUC reset, `view_as_session_id`). `router.Deps` gained `Origins`, `Metrics`, `Logger`, `Level`, `Trace`, `Clock`, `Pin`, `APIVersion` (additive, optional; the additive-Deps approval is an owner item, proposed: approve). Open owner proposals: `Router.Probe(ctx)` (U05 M04), `Deps.Middleware` (U08 M13), `is_admin` from identity (U05 M05), auth entry point for `AuthDSN` (U05 M06), F30 and F17 use `tenantkms` `Seal`/`Open` (recommended) or a later `Box.Wrap` method.

**Frozen or changed by batch 3 (merged `903c6a5`):** `authz.Plan` has `Terms() []Term` (additive; see 2.2 `platform/authz`); `router.Deps` has `Middleware []Middleware` (additive; boot must wire auth and tenancy through it, `guardMW` denies otherwise); `db` has `Participating` and the pre-commit hook (2.2 `platform/db`); `events.Unit` lives on the Tx; `router.AuthResult` gains `Audience`, `SessionID`, `ActorID`, `ActorMode`, `OnBehalfOf`, `AuthOptions` gains `MintsSecret` and `ViewAsEnabled`; `obs.DefaultLevel` is `Minimal`. **`tenantkms` as built (U48):** every use validates ctx, placement and KEK and re-reads the shared `Store` (fail closed); `Config.Revalidate` 0 (default) = check on every use, so a completed `Shred` in any process stops opens at once, a positive value (at most 5 min) is a bounded window whose length is the residual exposure; `Store.Load` must be linearizable (06d key-store contract); a per-workspace fence token stops a load that began before a shred or rotate from publishing, and Shred on a fenced load returns `ErrShredded`; cache TTL plus sweep interval <= 5 min; dependency errors become a fresh `ports.Error` (kind only). Open owner items: GCM random-nonce budget (U48 M04, recommended per-message subkey via HKDF with a random salt), U10 B04/M04/M05/M08 to M12, U12 B03/M01/M03/M05, U22 M03 and M06, U06 lock key and role name, `CLI.Open` store type, U09 `workspace_inactive` and the credential matrix extras. Follow-up units: U80 to U84.

**Frozen or changed by batch 4 (merged `c7a3bb7`):** `db` has `TxFence` (`WithTxFence`, `WithoutTxFence`; additive, see 2.2 `platform/db`); `idempotency` has `FenceOf` and `Options.Placements`, `Claim.Gen` is a random unique token and `idempotency_keys` needs `applied`; `usage.Buffered` has `UsedChecked` (the frozen `Meter.Used` returns MaxInt64 on error and stays unchanged); `visibility.Request` has `PinTeam`, `visibility.NewComposerWith` and `Options` exist, `OverrideAuditor.Record` takes the issue id and `OverrideWindow` is gone; `permcat` emits the `authz.Catalog` adapter (the 438 classifications await owner review); `events.EmitDetached` dedupe is per process through `tenantcache.Key`; migration `20260101000200_partition_force_rls.sql` and `partition_registry` (owned by U80) exist, and every future partition must ENABLE and FORCE RLS; `migrationlint` `tenant-unique` accepts `(workspace_id, id, <partition key>)` on a partitioned table; `tools/lint/typedkit` with `ReviewedStartup` (4 rows) backs `tenantctxlint` and `cachekeylint`; `testkit.Main(m)` is the `TestMain` hook and the testdb app role refuses any privileged membership. Proposals awaiting owner are listed in the rows of U07, U11, U17, U18, U40, U52, U80, U82 and the new rows U85 to U95.

**Frozen or changed by batch 5 (merged `bb3ce00`):** the PR body of #36 said that no frozen signature changed and that the request path never calls the store; both statements are false. `ratelimit.Subject` has `KeyID`, `ratelimit.Delta` and `ratelimit.UsageRow` have `Batch` (all additive and UNAPPROVED), `ratelimit.Config` has `EndpointLimits`, `StoreTimeout`, `MaxOverrideCache` and a required `Metrics`, router `guardMW` requires the `RateLimitMW` and `EntitlementMW` proofs (testkit `OpenGate`), and `reqctx.Cost` is unchanged (its overflow is a cross-PR item). `queue` has `ErrRoleContract`, `RoleContract`, `CheckRoleContract`, `PGConfig.Placement`, `Placements` and an in-transaction `OnLife`; `jobs.Register`, `jobs.Default` and `jobs.Lifecycle` are removed and `jobs.Reg.Seal`, `ErrRegistryOpen` and `Runner.Placement` exist. `syncid` exports `Class`, `Step`, `String` and `Violates`. `db` has the Neon files of U55 (additive) and `visibility/temp_join.go` line 73 was edited. `tools/lint/lockorderlint` and `tools/lint/neonlint` exist, every type-checking lint (`tenantctxlint`, `cachekeylint`, `lockorderlint`, `neonlint`) fails closed with exit 2 when it cannot load or type-check, `tools/lint/typedkit` has no package-level state and no `ReviewedStartup` row, `tools/catsnap` and `catalogs-snapshot/` hold the catalogue inputs, and `testkit/dockerreq` guards the dbtest helpers. Migrations `20260101000300_platform_runtime.sql` and `20260101000310_platform_seeds.sql` exist (15 relations, seeds: 248 job kinds, 120 feature keys, 600 plan rows, 17 instance config keys). Proposals awaiting owner are in the rows of U14, U19, U29, U55, U62, U76, U77, U81 and the new rows U96 to U99.

```go
package fanout

// ForEach runs fn for every placement matching the filter with bounded parallelism (DefaultParallel 8),
// per-placement timeout and breaker. Errors are collected per placement, never abort the loop.
func ForEach(ctx context.Context, r tenancy.Resolver, f tenancy.ListFilter, o Options, fn func(ctx context.Context, p tenancy.Placement) error) []Result
type Options struct{ Parallel int; PerPlacementTimeout time.Duration; SkipIdleFor time.Duration } // PerPlacementTimeout <= 0 means DefaultPlacementTimeout (30s, proposal); never unbounded
type Result struct{ Placement tenancy.Placement; Err error; Duration time.Duration; Skipped SkipReason } // one per placement in List order; Failed(); SkipReason: "", idle, breaker_open, canceled (proposal)
```
```go
package admission

type Gate interface {
    // Enter applies kill switches, the company token bucket, the in-flight cap and the share cap.
    // The returned release func must be called (defer). Errors: ErrTenantBusy (429/503 + Retry-After), ErrTenantReadOnly.
    Enter(ctx context.Context, p tenancy.Placement, kind Kind) (release func(), err error)
}
type Kind string // "api_read" | "api_write" | "job" | "webhook_out" | "email_out" | "import" | "export" | "ai"
```
```go
package tenantkms

type Provider interface {
    // DataKey returns the plaintext data key of the company for the generation (cached in memory <= 5 min,
    // wiped on eviction, NEVER package-global: held in the request/job context).
    DataKey(ctx context.Context, p tenancy.Placement, gen int) (Key, error)
    Seal(ctx context.Context, p tenancy.Placement, purpose string, plaintext []byte) (Sealed, error)   // envelope, context {workspace_id,purpose,v}
    Open(ctx context.Context, p tenancy.Placement, purpose string, s Sealed) ([]byte, error)
    Rotate(ctx context.Context, p tenancy.Placement) (newGen int, err error)                          // re-wrap, no content re-encryption
    Shred(ctx context.Context, p tenancy.Placement) error                                             // zero wrapped keys, refuse later opens
}
```
```go
package tenantcache

// Key is the only way to build a cache key. It always includes the workspace id and a kind.
func Key(ws uuid.UUID, kind string, parts ...string) string     // "t:<ws>:<kind>:<p1>:<p2>"; never panics; invalid input returns an error key (IsErrorKey), which a cache boundary must reject
func MustKey(ws uuid.UUID, kind string, parts ...string) string // panics on nil ws or empty kind (tests, start-up); MustKey is part of the spec (proposal awaiting owner)
```
```go
package fleet

type Runner interface {
    Plan(ctx context.Context, in PlanInput) (RunPlan, error)       // ring order, per-database streams
    Run(ctx context.Context, runID uuid.UUID, o RunOptions) error  // parallel across databases, serial within a database
    Status(ctx context.Context, runID uuid.UUID) (RunStatus, error)
    Check(ctx context.Context, code CodeVersion) (SkewReport, error) // dq deploy check: every active placement >= min_schema?
}
type PlanInput struct{ Mode string /* expand|contract */; TargetHead map[string]string; MinSchema map[string]string; Rings []string }
type RunOptions struct{ Parallel int; FailFast bool; Resume bool }
```
Queue attributes (`platform/queue/attrs.go`): constants `AttrWorkspaceID`, `AttrPlacementEpoch`, `AttrTier`, `AttrRing`; `Validate(msg, payloadWorkspace)` returns a typed error that the consumer turns into DLQ + `security` alert.

### 16.3 Algorithms
**Resolve + route (hot path, per request)** — authorizer context carries `(workspace_id, placement_epoch)`; `api` calls `Resolve` (cache hit: no I/O), compares epochs, `Gate.Enter`, `Router.For`, `WithTx` which sends `set_context(..., epoch)`; `DQ001` evicts and retries once. Budget: resolver hit < 20 us, router lookup < 50 us, fence check < 0.1 ms (same statement as `set_context`).
**PoolSet** — a `map[databaseRef]*pool` guarded by a mutex plus an LRU list; `For` returns a lightweight handle; the pool is created on first query; when `MaxPools` or `MaxConnsTotal` would be exceeded the least recently used **idle** pool is closed first; if none is idle the caller waits up to `ConnectTimeout` then `ErrTenantBusy`. Handles never share connections across databases; `Ping` before first use after a freeze (Lambda).
**Fan-out** — `ForEach` lists placements through the control store (cached 10 s), skips placements with no activity for `SkipIdleFor` (activity hint = `tenant_summary.last_active_at`, never used for correctness; a periodic full sweep ignores it), runs `Parallel` workers, applies the breaker (3 consecutive failures open for 30 s).
**Fleet run** — see `multi-company-deployment.md` section 6: ring order, one stream per database, failure halts the ring, skew gate.

### 16.4 Budget table (all measured in spike S9 before use; marked unverified)
| Item | Target |
|---|---|
| `Resolve` cache hit | < 20 us (unverified) |
| Fence check | < 0.1 ms (unverified) |
| Fan-out tick over 200 placements, parallel 8, 50 ms per placement | < 2 s (unverified) |
| PoolSet with 50 databases, MaxPools 4, uniform random access | evictions measured; 5xx caused by pool churn 0 |
| Cold start with `multi_db` | no DB dial, < 100 ms (U24 preserved) |

### 16.5 Observability additions
Metrics (EMF, dimensions tier and ring and `database_ref`; `workspace_id` as property only): `db_pool_open`, `db_pool_evictions`, `db_pool_wait_ms`, `placement_resolve_ms`, `placement_cache_hit`, `placement_stale_total`, `tenant_busy_total`, `tenant_read_only_total`, `fanout_placements_ms`, `fanout_breaker_open`, `fleet_items_failed`. Alarms (F27 12.4 additions): `placement_stale` rate, `tenant_busy` ratio, fan-out breaker open, fleet item failed.

### 16.6 Test additions
Unit: resolver cache/negative/stale, PoolSet LRU (property), fence mapping, admission math, kms context, cache key, fleet ordering and skew. Integration (testcontainers, three databases): move simulation with fence, noisy neighbour, fan-out with a failing placement. Security: the N1 to N14 suite (guide 7.1) is a **release blocker** like RULE-2..6.

### 16.7 DECISIONS-NEEDED (this section)
| ID | Question | Recommended default | Impact if wrong |
|---|---|---|---|
| D-F00-10 | Resolver TTL and stale-if-error | 30 s, 10 min | longer staleness only affects non-fenced reads (fence still guards) |
| D-F00-11 | Retry once on `DQ001` | once | a second retry hides move bugs; zero retries makes every cut-over user-visible |
| D-F00-12 | Strict concurrency gate store | Postgres control table with leases (default), DynamoDB optional | extra write per request for strict tenants only |
| D-F00-13 | `TxOptions.Placement` mandatory for System txs in multi_db | yes | forgetting it would run on `primary` (guarded: fails closed) |
Guide-level decisions D-MC-1..16 live in `multi-company-deployment.md` section 14.
