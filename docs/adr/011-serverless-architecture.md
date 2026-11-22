# ADR-011: AWS-serverless-first, Go, small files, local via Floci

Status: **Accepted (Nov 16)**: Go stays; console editing dropped; DB access configurable.

## 1. Decisions
| Topic | Decision |
|---|---|
| Language | **Go** (ADR-002 stands). Lambda runtime `provided.al2023`, **arm64** |
| Console editing | **Dropped** (compiled binaries cannot be edited in the console). Fixes go through git and CI |
| Small files | Kept as an engineering rule for readability and parallel AI sessions, not for console editing (section 3) |
| Local | Floci emulation plus a fast dev server (section 6) |
| DB access | **Default `neon`** in every environment including production (owner, Nov 20); `rds` (direct) and `rds-proxy` stay selectable (section 5) |
| SDKs | JS, **Python**, Go (plus CLI, MCP, explorer) |

## 2. Deployment shape: what is faster and cheaper
Lambda bills per request and per millisecond-GB, **not per function**, so cost is the same for 1 or 200 functions. The differences are cold starts and database connections.

| Shape | Cold starts | DB connections | Blast radius | Notes |
|---|---|---|---|---|
| One Lambda for the whole API (modular monolith, in-process router) | **Fewest**: every request keeps the same pool warm; Go binary ~15-25 MB starts in roughly 50-150 ms (estimate, measure in Phase 0) | **Fewest** | One bug can affect all routes; one memory setting for all | **Fastest and cheapest to run and to deploy** |
| Per module (~15) | More cold starts, traffic split across functions | More | Smaller | Slightly better isolation |
| Per route (~200) | Most | Most | Smallest | Slowest in practice, most deploy overhead |

**Decision: API = one Lambda (`api`) running the whole router**, plus a few **separate** functions where behaviour truly differs:
| Function | Why separate |
|---|---|
| `api` | HTTP API traffic, memory 512-1024 MB, timeout 29 s |
| `worker-events` | outbox relay, webhook delivery, notifications, rules; SQS-triggered, batch, retries, DLQ |
| `worker-jobs` | import/export/report jobs: long timeout (up to 15 min), more memory |
| `scheduler` | EventBridge Scheduler targets (SLA ticks, cycle creation, retention) |
| `email-in` | SES inbound parser |
| `stream` | SSE realtime via Function URL with response streaming |
| `authorizer` | API key / realm lookup, cached |
All built from the same Go module (`cmd/<name>/main.go`), same code. A CDK flag `apiShape: single | module | route` can split `api` later without code changes because routing is table-driven (`routes` generated from OpenAPI). Heavy or risky routes can be **pinned** to their own function.
Container/on-prem/Cloud Run: same router via `cmd/server`.

## 3. Small-files rule (still applies)
- One handler per file, <= ~80 lines; shared modules <= ~150 lines; enforced by a lint script in CI (count lines per `.go` file, allow-list for generated code).
- `internal/<module>/` layout: `handler_<op>.go`, `service_<op>.go`, `repo_<op>.go`, `<op>_test.go`; generated code under `internal/gen/` is excluded.
- Benefit: parallel AI sessions touch different files, reviews stay small, fewer merge conflicts.

## 4. Runtime shape on AWS
```
CloudFront -> S3 (draqen-ui bundle)
Client -> API Gateway HTTP API -> Lambda `api` (router, authz, handlers) -> Postgres
Realtime: Lambda Function URL + response streaming (SSE), polling fallback
Async: Postgres outbox -> SQS (or EventBridge Pipe) -> `worker-events`
Schedules: EventBridge Scheduler -> `scheduler`
Files: S3 presigned URLs; inbound email: SES -> S3 -> `email-in`
Config/secrets: SSM Parameter Store (free) / Secrets Manager only where rotation needed
Observability: structured logs by default; X-Ray/OTel/metrics via `observability.level`
```

## 5. Database access modes (configurable per stack; **default `neon`**, owner decision Nov 20)
CDK context `dbAccess`, runtime env `DB_MODE`. Neon facts below were read on **Nov 20 2026** from neon.com/pricing, docs/introduction/plans, docs/connect/connection-pooling, docs/introduction/regions, docs/extensions, docs/manage/roles, docs/guides/neon-private-networking, docs/introduction/ip-allow, docs/connect/connection-latency (**V**); anything else is **UNVERIFIED (U)**. **No Neon project or API key exists yet: every Neon number we depend on (cold wake, pooler behaviour, burst, RLS through the pooler) is UNMEASURED until spike S4 (Neon arm) and S8 H14 run** (they run after the RDS arms, as soon as the owner supplies `NEON_API_KEY` and `NEON_DATABASE_URL` as environment variables).
| Mode | What | Extra cost | Use |
|---|---|---|---|
| **`neon` (default)** | Neon pooled endpoint (`-pooler` host, PgBouncer transaction mode, up to 10,000 client connections) over TLS from Lambda **outside any VPC** (no NAT, no ENI cold start); migrations on the direct host; secrets in SSM | usage only: Launch 0.106 per CU-hour, Scale 0.222, storage 0.35 per GB-month, no minimum, no per-project fee (V). About 20 per month for one small always-awake database (`pricing-and-cost-model.md` 2.1) | Everything: dev, staging, prod, pooled hosted tenancy (Scale for hosted prod), per-silo project |
| `rds` | Direct pgx connection to RDS in a VPC (or public with TLS, weaker posture); pool 1-2 per Lambda instance and an `api` reserved concurrency cap (default 40) to protect `max_connections`; IAM auth | RDS instance + NAT instance (about 40 per month with VPC) | Customers who need the database inside their own account/VPC, a region Neon does not offer (Neon has **no `ap-south-1`**; nearest `ap-southeast-1`), compliance that forbids a third-party database, or the cheapest steady 24x7 low load |
| `rds-proxy` | Same code via RDS Proxy endpoint | about 22+ per month (U) | RDS with high Lambda concurrency or failover smoothing |
| `pg` (portability, ADR-014) | any DSN, optional external PgBouncer | n/a | container, single VM, on-prem, other clouds (self-hosted Postgres) |
Why Neon is the default: no VPC (fewer cold-start penalties, no NAT or IPv4 cost), connection pooling built in (10,000 client connections regardless of Lambda scale-out), copy-on-write branches for dev/PR/spike databases, instant restore (7 days Launch, 30 days Scale), autoscaling, and one provisioning API for per-silo projects (ADR-013). Costs and exit plan: `pricing-and-cost-model.md` R12 (standard Postgres, any Postgres works; `rds`, `rds-proxy`, `pg` need only a DSN change).

**Neon operating rules (binding for F00/F27; V = documented, U = to be measured by S4):**
| Topic | Rule |
|---|---|
| Endpoints | App pools use the **pooled** host; `MigrateDSN`, `pg_dump`, logical replication and any `LISTEN` holder use the **direct** host (V: pooled host cannot do `SET`, `LISTEN/NOTIFY`, session advisory locks, `WITH HOLD` cursors, temp tables, SQL-level `PREPARE`) |
| Request context | `app.set_context(...)` uses `set_config(..., true)` (= `SET LOCAL`) **inside the transaction**; session-level `SET` is forbidden (V: PgBouncer does not reset the server connection, `statement_timeout` and `search_path` carry over to the next client). `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout` are set **per transaction** and as role defaults (`ALTER ROLE ... SET`, applies to new server connections), never as a startup parameter (U: startup `options` through the pooler) |
| pgx exec mode | `QueryExecModeCacheDescribe` (unnamed statements, cached descriptions) default, `Exec` and `SimpleProtocol` as fallbacks. Protocol-level prepared statements are supported by the Neon pooler (V: PgBouncer 1.22+, `max_prepared_statements=1000`), so `CacheStatement` is a measured option in S4, not the default |
| Locks | only `pg_advisory_xact_lock` is allowed on pooled connections (it ends with the transaction); the migration runner's session lock runs on the direct host |
| LISTEN/NOTIFY | not available through the pooler (V); Lambda mode never relies on it (polling and outbox + SQS, ADR-012); container mode holds one direct connection (which keeps the compute awake) |
| Roles | Roles created in the console, API or CLI get `neon_superuser` including **BYPASSRLS** (V). The project is created with `role_name=draqen_owner` (owner of objects, migrations only, never in a Lambda that serves requests). `draqen_app`, `draqen_system`, `draqen_reporting` (and `draqen_auth`, `draqen_rollup`, `draqen_instance`) are created **with SQL** (V: such roles get no `neon_superuser`) with `NOBYPASSRLS`. **Round 3 (DEC-1, owner Nov 22):** no runtime role needs BYPASSRLS. `draqen_system` is NOINHERIT with column grants and explicit `TO draqen_system` policies (relay, claim, scheduler, partition upkeep, audit sealer); tenant work runs after `SET LOCAL ROLE draqen_app` inside the transaction; privileged modes are NOLOGIN roles, not GUC flags; `draqen_authn` ships in migration `0006`. The full matrix is `data-model/01` 4.5. Still U until measured (S4 step 12): `SET LOCAL ROLE` through the Neon pooler and that SQL-created roles stay NOBYPASSRLS; if `SET LOCAL ROLE` fails through the pooler the fallback is two connection pools (one per role), never a BYPASSRLS worker |
| Extensions | pgvector 0.8.7, pg_trgm, pgcrypto, citext, btree_gin, btree_gist, uuid-ossp, pg_uuidv7, unaccent, ltree, hstore, pg_stat_statements, pg_partman 5.1, pg_cron are listed (V); `pg_cron` only runs while compute is awake, we do not use it; no `file_fdw`, `sslinfo`, tablespaces |
| `max_connections` | 112 at 0.25 CU, 225 at 0.5, 450 at 1, 901 at 2, 1,802 at 4, capped 4,000 from 9 CU; 7 reserved; pool `default_pool_size` = 90 % per user and database (V). With autoscaling the value that applies to the current size is U |
| Wake | cold start after scale-to-zero typically a few hundred ms (V, "few hundred milliseconds"); our 1-minute scheduler tick keeps Launch/Scale computes awake, so wake affects only dormant dev/staging and dedicated deployments with idle-aware ticks; `ConnectTimeout` 5 s with 3 jittered retries in the DB layer (F00) |
| Region | Neon region = Lambda region (same-region, no cross-region transfer). Our prod: `aws-us-west-2` (V exists) with DR project in `aws-us-east-1` (V); spike: `aws-us-east-2` (V). Neon regions V: us-east-1, us-east-2, us-west-2, eu-central-1, eu-west-2, ap-southeast-1, ap-southeast-2, sa-east-1; **not** ap-south-1. A project's region cannot change (V) |
| Network | default: public pooled endpoint, TLS (`sslmode=require`; use `verify-full` with system roots, U), generated 32+ char passwords, one secret per role. **IP Allow (Scale) is unusable from Lambda without fixed egress IPs** (V: IP Allow restricts by IP; Lambda egress is dynamic) so it applies only with a NAT instance. **PrivateLink (Scale, V)** is the hardened option (`networkMode: vpc-privatelink`: Lambda in VPC + interface endpoint(s) per Neon service name in the region). Trade-offs and cost: F27 10.1 |
| Compliance | SOC 2, ISO 27001/27701, GDPR, CCPA, HIPAA (BAA) and the uptime SLA are **Scale-only** for the Neon side (V); hosted production therefore runs on Scale |
| Backups and DR | instant restore (PITR) up to 7 days Launch / 30 days Scale on root branches (V); snapshots 100 per project (V); plus nightly `pg_dump` to S3 so data is never only at Neon; cross-region = second Neon project in the DR region fed by logical replication (V: Neon-to-Neon, cross-region documented; keeps compute awake, DDL is not replicated, so fleet migrations run on both) or restore of the dump (F27 11) |
| Branching | copy-on-write branches (10 included per project on Launch, 25 Scale, extra 1.50 per branch-month) for dev, staging, PR and spike databases, TTL on every non-root branch (V) |
| Partitioning, logical replication | native partitioning is ordinary Postgres; logical replication is available (setting `wal_level=logical` is irreversible and restarts computes, V), so the pooled -> silo tier move of ADR-013 works Neon -> Neon (U until S4/S8 rehearse it) |
Code difference between modes is only the DSN, pool settings and exec mode; a `db.Prober` reports mode and pool stats. Expected load (500 issues/week, ~50 concurrent users) needs a few Lambda instances; reserved concurrency (default 40) x pool 2 stays far below the 10,000 client-connection ceiling. **The Neon-default numbers are unmeasured until S4/S8 run; the design rule is to fail safe (pool 2, retries, role defaults) rather than assume them.**

## 6. Local development
| Command | What runs | Use |
|---|---|---|
| `dq dev` | Go server (`cmd/server`) with air/reflex hot reload, Postgres + MinIO in docker | Daily coding; instant feedback |
| `dq up` | **Floci** (`floci/floci`, MIT, port 4566, no account): API Gateway v2, Lambda in real `provided.al2023` containers, SQS, SNS, S3, EventBridge Scheduler, SES, Cognito, RDS Postgres; CDK deployed with endpoint override | Integration tests, queue/schedule/streaming flows, CI |
Floci facts from its README (Nov 2026): MIT, ~24 ms start, ~13 MiB idle memory, ~90 MB image, Lambda via real AWS runtime images, compatibility tests for CDK/Terraform/OpenTofu, persistence modes, Testcontainers modules for Java/Node/Python/.NET (Go in progress). **Verified by spike S1 (Nov 18, Floci 2.5.0, local, `spikes/reports/S1-report.md`; GO-WITH-FALLBACK):** works: Go arm64 `provided.al2023` Lambda, API Gateway v2 JWT and Lambda authorizers, SQS event source mapping, EventBridge Scheduler (about +-5 s with the tuned tick), S3, KMS/SSM/Secrets Manager, CDK bootstrap and deploy, WebSocket API incl. `postToConnection` (execute-api host URL). Does not work locally: Lambda authorizer result cache on HTTP APIs, Function URL streaming abort and the Go `lambdaurl` helper, SES inbound, RDS pgvector and RDS Proxy behaviour, CodeDeploy canary; integration tests use a testcontainers `pgvector/pgvector:pg16` database, not Floci RDS. Required env: `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1`, `FLOCI_DOCKER_RESOURCE_NAMESPACE`, `FLOCI_BASE_URL`; details in F27 8.3a and `ci-cd.md` 17. Fallbacks: SAM CLI `sam local`, keep `dq dev` for gaps, nightly real-AWS smoke (the adoption-rule override is marked proposed, owner to confirm).

## 7. Better ideas folded in
- Single table-driven router means adding an endpoint never needs infra changes.
- Powertools-equivalent Go libraries: structured logging (`slog`), OpenTelemetry (off by default), idempotency via `idempotency_keys` table.
- Graviton arm64 builds (about 20% cheaper), small binaries (`-ldflags="-s -w"`), `GOMAXPROCS` tuning.
- Canary deploys with Lambda aliases + CodeDeploy (10%/5 min, auto-rollback on alarms) for prod.
- Provisioned concurrency only if measured p99 cold start is too high; Go cold starts are usually acceptable.
- Entitlements and authorizer results cached in memory per instance (TTL 30-60 s).
- Request cost metering (Linear-style) done in-process, counters in Postgres/Redis-less leaky bucket table with batched writes.

## 8. Consequences for other docs
ADR-002 unchanged (Go). ADR-005 AWS target is now first prod target. ADR-010 SDK list includes Python. `03-architecture.md` should be read with this ADR: modules remain, but deployables are those in section 2.

## 9. Amendment Nov 17 (product owner answers, Batch 1)
- **Regions.** The AWS region is deployment configuration: CDK context `primaryRegion` (default `us-west-2`; our production is multi-region, primarily `us-west-2`) and `secondaryRegions` (our prod: `us-east-1`). The edge stack (CloudFront certificate, WAF) stays in `us-east-1`. Section 2 function layout is unchanged; secondary regions run a pilot-light copy of the same stacks (scheduler disabled). DB: RDS stays (D-F27-12); replication is cross-region automated backup copy, optional cross-region read replica (`haReplica`); Aurora Global Database is reserved (`dbEngine: aurora-global`, D-F27-16). SES inbound availability per region must be verified (F27 6.8). Details: F27 6.10, 11.
- **DR.** Standard RPO <= 5 min, RTO <= 4 h (manual failover). `failover: manual|auto` is a switchable profile; `auto` requires `haReplica` and adds health-checked promotion with fencing and a 24 h cooldown (F27 11.5a). Cost per profile in F27 section 15.
- **Realtime.** Hybrid (ADR-012 item 7): push only for open issue, inbox and active comment thread, via the WebSocket API events route by default (the `stream` Function URL stays available as `pushTransport: sse`); all other data is polled. This supersedes the Lambda realtime line in section 4 (SSE with polling fallback) and the SSE-per-user cost concern of F27 6.7.
- **Reports renderer.** `reportsRenderer: off|lambda-container`, default `off`: the container-image Lambda with headless Chromium (F23 8.7) is built and tested but deployed only where enabled, gated by entitlement `reports.snapshots` and a usage meter (F23 rule 47, F27-I32).

## 10. Pointer Nov 20 2026 (portability)
AWS-first stays. Provider edge code (Lambda/API Gateway/SQS/EventBridge/KMS/SSM/EMF) is to be isolated behind ports so the same release also runs as a container, on a single VM (EC2, GCE, OCI Always Free, Hetzner), on Kubernetes and in compose. See ADR-014, `portability.md` and `diagrams/A12-portability.md`; units F27 I47-I69.

## 11. Amendment Nov 20 2026 (owner decision: Neon default)
Neon is the default database for **all environments including production** (`dbAccess=neon`), pooled multi-company tenancy is the default tier (ADR-013) and AWS Lambda is the primary launch target. Section 5 is rewritten accordingly; section 9 text about RDS ("RDS stays (D-F27-12)", cross-region backup copy, `haReplica`) now describes the `dbAccess=rds` path; the Neon path uses PITR plus a nightly dump and a DR Neon project (F27 6.10, 11). The default stack has **no VPC, no NAT and no RDS**. Spike order (owner): RDS arms and Lambda/WebSocket parts first, Neon arms PENDING until the owner creates a Neon project and exports `NEON_API_KEY` / `NEON_DATABASE_URL`.
