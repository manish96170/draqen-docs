# S4: Lambda cold start and database connection modes (Wave 0, Spike C, 2 days)

**Owner decision Nov 20 2026: Neon is the DEFAULT database (`dbAccess=neon`) in every environment including production, so `neon` is the PRIMARY mode this spike must measure; `rds` and `rds-proxy` are comparison arms.** The owner has not yet created a Neon project or API key. **Run order (owner, Nov 20): run the AWS spike first with the `rds` and `rds-proxy` arms and all Lambda parts (cold start, binary size, VPC vs no VPC, memory, burst, freeze/thaw on RDS); the Neon arm is PENDING (owner action: create a Neon project in the chosen AWS region, export `NEON_API_KEY` and `NEON_DATABASE_URL` as environment variables, never in chat) and runs as soon as the key exists, from the same EC2 harness or a laptop.** Until then every Neon-default number in the docs is UNMEASURED and the report rows read `NOT MEASURED, PENDING`.

Read `README.md` "Common rules" first. Sources: `ci-cd.md` Spike C, ADR-011 sections 2, 5, `features/F00` (D-F00-3, line ~227 verify list), `features/F27` (api memory, `dq tune`), `testing-strategy.md` (cold start, connection exhaustion).

## 1. Goal
Measure real cold-start and DB-connection behaviour of the minimal Go `api` Lambda in AWS for `dbAccess` = `neon` (primary), `rds`, `rds-proxy` (comparison arms, run first while the Neon key is pending), and fix the defaults: memory size, pool settings (`MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`), pgx exec mode per mode, reserved concurrency cap, provisioned concurrency yes/no.

## 2. Why it matters
Decides the default `dbAccess` per environment (ADR-011 section 5), D-F00-3 (pgx `Exec` vs `CacheDescribe` vs `SimpleProtocol`), `apiMemoryMb` in F27, whether RDS Proxy (+~$22/mo) is justified as an alternative mode, whether the Neon-default wake, pooler and role-model assumptions of ADR-011 section 5 hold, and the RLS-through-pooler safety of `SET LOCAL app.workspace_id`. Blocks `F00:U05` (DB layer defaults), `F27:I05`, `F27:I06`, `F27:I13`.

## 3. Hypotheses and thresholds
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Cold start of `api` (init + first handler, excluding DB connect) | p50 < 150 ms, p95 < 300 ms, p99 < 500 ms over >= 500 cold starts at the chosen memory |
| H2 | First DB query on a cold instance, total | **`neon` (no VPC, same region, compute awake) p95 < 600 ms**; `rds` (in VPC) p95 < 500 ms; `rds-proxy` p95 < 500 ms. Neon scale-to-zero wake recorded separately (H12) |
| H3 | Warm overhead (router + authz stub) | p50 < 5 ms, p95 < 15 ms |
| H4 | Connection safety | burst 100 -> 500 concurrent requests with reserved concurrency cap 40, pool 1-2: zero `too many connections` (SQLSTATE 53300) and zero pooler `query_wait_timeout`; excess requests get 429/throttle, not DB errors; record actual `max_connections` of the Neon compute (0.25 CU: 112 documented) and of `db.t4g.small` |
| H5 | RLS correct through all three modes, **Neon pooled endpoint first** | the RLS suite (see step 7) passes 100% in `neon` (pooled, transaction mode), `rds-proxy`, `rds`; no cross-tenant row visible in 10,000 randomized interleaved requests across 2 tenants |
| H6 | RDS Proxy no pinning from our query pattern | `DatabaseConnectionsCurrentlyBorrowed` stays <= cap; proxy pin metric (`DatabaseConnectionsCurrentlySessionPinned`) = 0 for the standard request pattern (BEGIN; SET LOCAL; queries; COMMIT) with `CacheDescribe` |
| H7 | Stale connection recovery after freeze/thaw | after a 10 min idle then invoke: first request error rate 0% with `MaxConnLifetime=5m`, health check enabled; if > 0% record retry count |
| H8 | Memory choice | best cost/latency among 256/512/1024/1769 MB documented; pick lowest cost with H1 passing |
| H9 | Binary size and VPC effect | 10 / 20 / 25 MB binary; with/without VPC; with parallel SSM + Secrets fetch at init; JWKS at init vs lazy: report delta p50/p95 for each factor |
| H10 | Provisioned concurrency need | needed only if H1 p99 > 500 ms at the best memory; report cost of 2 provisioned instances/month |
| H11 | Floci parity | the same binary passes functional tests (health, DB query, RLS test) on Floci/local Postgres (informational, depends on S1) |
| H12 | **Neon wake and pooler (primary)** | after 5+ idle minutes the first query succeeds with `WakeRetries` 3 and `ConnectTimeout` 5 s; wake p95 recorded (documented: a few hundred ms); steady-state per-transaction overhead of the pooled endpoint vs direct <= 5 ms p50 (record); `CacheDescribe` vs `Exec` vs `SimpleProtocol` vs `CacheStatement`: pick the fastest that passes the leak suite (default expected `CacheDescribe`) |
| H13 | **Neon role model** | `CREATE ROLE draqen_app ... NOBYPASSRLS` from SQL as `draqen_owner` succeeds and the role has no `neon_superuser`; `CREATE ROLE draqen_system ... BYPASSRLS` from SQL either succeeds or the documented fallback is chosen; roles created through the API are confirmed to receive BYPASSRLS (documented); `FORCE ROW LEVEL SECURITY` holds for `draqen_app`; per-role statement_timeout via `ALTER ROLE ... SET` applies through the pooler; `set_config('statement_timeout', ..., true)` takes effect per transaction |
| H14 | **Neon platform checks** | `CREATE EXTENSION` works for vector, pg_trgm, pgcrypto, citext, btree_gin, btree_gist, unaccent, uuid-ossp; branch create/restore (PITR) seconds recorded; logical replication Neon -> Neon smoke (feeds ADR-013); session `SET`, `LISTEN` and `pg_advisory_lock` confirmed to fail or misbehave through the pooler (negative tests that `neonlint` protects); `pg_dump` -> container Postgres exit rehearsal; PrivateLink only if a Scale trial exists (optional) |

## 4. Environment
- AWS dev account via `awsquery` (stage `spike`; region per HANDOFF section 5, `us-east-2`; older text said `us-west-2`): VPC with 2 private subnets (reuse default VPC if present, else minimal CDK), RDS Postgres 16 `db.t4g.small` single-AZ (`DeletionProtection=false`), RDS Proxy (TLS required, IAM auth off, secret in Secrets Manager), NAT instance `t4g.nano` only if VPC Lambda needs egress (prefer VPC endpoints for SSM/Secrets), Lambda arm64 `provided.al2023`, API Gateway HTTP API.
- **Neon (PRIMARY arm, PENDING the owner's project and key):** a project in the **same AWS region as the Lambda** (`aws-us-east-2` for the Ohio sandbox), branch `spike-s4` (child of `main`, TTL 3 days) created with `NEON_API_KEY`; DSN from `NEON_DATABASE_URL` (direct) with the pooled host derived by adding `-pooler`; autoscaling 0.25 to 2 CU, plus one measurement at fixed 1 CU. Lambda **outside any VPC** for the Neon arm (that is the default stack), and in a VPC for the `rds` arms (H9 factor sweep). Record plan, CU, `max_connections`, pooler settings; never print the DSN.
- Local: Go >= 1.23, `hey` or `k6` run from an EC2 `c7g.medium` in the same region (or `us-west-2` CloudShell) to avoid laptop latency in the numbers.

## 5. Procedure
1. `spikes-code/S4/` with Go module: `cmd/api/main.go` (router `net/http` mux, `GET /v1/health`, `GET /v1/db/ping` (one query `select 1` via tx with `SET LOCAL app.workspace_id`), `GET /v1/db/rls?ws=<uuid>` (reads tenant rows), `GET /v1/db/stats` (pool stats, `pg_backend_pid()`)), `internal/db` (`pgxpool` with config from env `DB_MODE`, `DB_DSN`, `POOL_MAX`, `POOL_LIFETIME`, `POOL_IDLE`, exec mode per D-F00-3 default: `CacheDescribe` for neon and rds-proxy, `CacheStatement` for rds; env `DB_EXEC_MODE` overrides to sweep `Exec`, `SimpleProtocol`, `CacheStatement` on Neon), `internal/authz` (stub verifying a pre-shared JWT, JWKS fetched lazily and eagerly by flag), `internal/obs` (emit `InitDuration` mark and `first_request_ms` log line). Build flags `-ldflags="-s -w" -tags lambda.norpc`; padding option to build 10/20/25 MB variants (embed an unused blob).
2. SQL `sql/rls.sql`: tables `tenants_items(workspace_id uuid, id uuid, payload text)` with `ENABLE` + `FORCE ROW LEVEL SECURITY` and policy `workspace_id = current_setting('app.workspace_id')::uuid`; non-owner app role `dq_app`; seed 2 tenants x 10,000 rows.
3. CDK app `deploy/` (or SAM) creating VPC/RDS/Proxy/Lambda/API GW with context `dbAccess`. Lambda env controls pool settings so no rebuild is needed. Tag everything.
4. Cold start harness `harness/coldstart.sh`: loop 500 times: update function configuration (env var `FORCE=<n>`) or publish new version + alias to force a cold start, invoke through API GW, read `Init Duration` from the REPORT log line (CloudWatch Logs Insights query `filter @type="REPORT" | stats pct(@initDuration,50),pct(@initDuration,95),pct(@initDuration,99)`), and first-request latency from the client. Run per memory 256/512/1024/1769 and per `dbAccess` mode. To save time use concurrency: invoke 50 parallel requests on a freshly updated function to create 50 cold instances per update (10 updates = 500 samples).
5. Factor sweep (H9) at the chosen memory: binary 10/20/25 MB; VPC vs no VPC (no DB); SSM/Secrets fetch sequential vs parallel; JWKS init vs lazy; record each delta (100 samples each).
6. Connection burst (H4): set reserved concurrency to 40, `POOL_MAX=2`; ramp 100 -> 500 concurrent over 60 s with `hey -c 500 -z 60s`; capture API GW 429/5xx, Lambda `Throttles`, DB `DatabaseConnections`, Postgres log for 53300, `pg_stat_activity` sampled every 2 s from the harness host. Repeat for each mode; for `rds-proxy` also capture proxy metrics (including pinning).
7. RLS suite (H5): table-driven Go test `tests/rls_test.go` run against the deployed endpoint: for tenant A/B alternate 10,000 requests across 50 parallel connections; assert row ownership; include a request that fails mid-tx (panic) to verify `SET LOCAL` does not leak to the next borrower; include a request without `SET LOCAL` expecting zero rows (fail-closed).
8. Freeze/thaw (H7): invoke once, wait 10 min, invoke 20 times in parallel, record errors and which connection errors appeared (`conn closed`, `unexpected EOF`); test with `MaxConnLifetime` 5 min vs 30 min and `HealthCheckPeriod`.
9. **Neon wake (H12):** let the Neon compute suspend (5 min idle default, confirm in the console/API), measure first query 30 times at 6-minute intervals through the pooled endpoint; record p50/p95 and retries used; repeat from a Lambda cold instance. Also measure the same query with the compute awake.
10. Provisioned concurrency probe only if H10 triggered; compute the cost.
11. Floci/local parity (H11): run the functional tests against local Postgres via `dq dev`-style `net/http` server.
12. **Neon role, extension and platform checks (H13, H14; this is "S4 step 12" referenced by ADR-011 and F00):** run `sql/neon_roles.sql` as `draqen_owner` on the direct host; attempt `CREATE ROLE draqen_system LOGIN BYPASSRLS`; run the RLS suite as `draqen_app` and `draqen_system`; `CREATE EXTENSION` list; create and restore a branch; logical replication between two branches/projects; negative tests (`SET`, `LISTEN`, session advisory lock through the pooler); `pg_dump | pg_restore` into a container Postgres.
13. Write the report and the pointer `docs/spikes/lambda-db.md`; teardown (delete branch `spike-s4`; the Neon project itself is deleted only if the session created it).

## 6. Measurements to record
| Mode | Memory MB | Binary MB | VPC | Samples | Init p50/p95/p99 ms | First-request p50/p95/p99 ms | First DB query p95 ms | Cost per 1M req ($) |
|---|---|---|---|---|---|---|---|---|
| rds | 256 / 512 / 1024 / 1769 | | | | | | | |
| rds-proxy | | | | | | | | |
| neon (PENDING key) | | | | | | | | |
| neon, wake (idle > 5 min) | | | | | | | | |
Burst table: mode, peak concurrency, throttles, 429, 5xx, 53300 count, peak DB connections, max_connections. Pinning metrics. RLS suite pass count / total per mode. Freeze/thaw error counts. Factor-sweep deltas. Neon wake time.

## 7. Time box and deliverables
2 days (day 1: build, deploy, cold start sweeps; day 2: burst, RLS, thaw, report). Deliverables: `reports/S4-report.md` including a **recommended defaults block** (`dbAccess` per env: dev/staging/prod, `apiMemoryMb`, `MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`, exec mode per mode, reserved concurrency, provisioned concurrency), `spikes-code/S4/` (db package promotable to `F00:U05`).

## 8. Decisions per outcome
| Outcome | Decision |
|---|---|
| H1-H7, H12-H14 pass on `neon` | **Confirm the owner default** (`dbAccess=neon` everywhere); freeze pool, exec mode and timeouts in F00 and ADR-011 section 5 with measured values; `rds` and `rds-proxy` stay selectable modes. |
| H12 wake p95 too high (> 1.5 s) | Keep computes awake in prod (`neon.suspendSeconds=0`, already implied by ticks), consider idle-aware ticks only for dedicated deployments (D-PRC-10), raise `ConnectTimeout`; if wake is erratic, document and keep `rds` as the per-customer alternative. |
| H5 or H13 fails on `neon` | Do **not** ship the failing exec mode; if RLS through the pooler fails with every exec mode or the app role cannot be NOBYPASSRLS, stop and escalate to the owner: Neon default requires a different role model (workers on an API-created role) or a switch of default to `rds-proxy`; update ADR-011 section 5 and ADR-001 Appendix B. |
| Neon arm still PENDING when the AWS run ends | Report `NOT MEASURED, PENDING` for every Neon row, keep the design defaults (flagged UNMEASURED), schedule the Neon arm for the day the key exists; do not block the Wave 0 gate on it, but F00:U05/U55 acceptance tests keep the PgBouncer testcontainer suite as the stand-in. |
| H1-H7 pass for `rds` | `rds` is a supported comparison/alternative mode; `rds-proxy` optional. |
| H1 p99 > 500 ms | Reduce binary/init work (lazy JWKS, parallel SSM) and re-measure; if still failing, provisioned concurrency 1-2 on `api` (F27 `provisionedConcurrency` per-env, cost in report), update ADR-011 section 7 and F27 section on `api`. |
| H2 fails for `rds` (VPC cold ENI) | Use VPC endpoints + keep functions warm via EventBridge ping only as last resort; document; consider `rds-proxy` default for prod. |
| H4 fails (53300 seen) | Lower reserved concurrency (cap) or `POOL_MAX=1`; if it persists mandate `rds-proxy` or `neon` for prod; update ADR-011 section 5 table and `testing-strategy.md` connection exhaustion row. |
| H5 fails on `neon` or `rds-proxy` | Do not offer that mode with transaction-level GUCs; switch exec mode to `SimpleProtocol`; if still failing remove the mode from supported list and update F00 D-F00-3, F27 I06, ADR-001 addendum. |
| H6 fails (pinning) | Use `SimpleProtocol` or drop RDS Proxy; record in D-F00-3. |
| H7 fails | Set `MaxConnLifetime` <= 4 min + `Ping` before use + one transparent retry in `db.Tx` (F00:U05 requirement). |

## 9. Cost cap, cleanup, safety
- **Cost cap USD 40 (AWS) plus a few USD of Neon usage (Launch, V rates 0.106 per CU-hour; a few hours at up to 1 CU and a few GB)**: RDS t4g.small ~$1/day, Proxy ~$0.9/day, load host ~$1/day, Lambda/APIGW for ~50k-150k invocations < $2. Keep RDS/Proxy up <= 48 h. Delete Neon branch `spike-s4` (Neon consumption limit set by the owner).
- Cleanup: delete Proxy, RDS instance (no final snapshot), Lambda, API GW, VPC endpoints/NAT, EC2 harness, SSM/Secrets entries `/dqspike-s4/*`, log groups; verify with tag query; remove Neon branch via API.
- Safety: dev account only; DB master password generated randomly, stored in Secrets Manager with tag; never reuse an existing RDS instance; security groups allow only the Lambda SG and the harness SG (no `0.0.0.0/0` on 5432); Neon IP allow-list unnecessary but connection string never printed.

## 10. Report template (`reports/S4-report.md`)
```
# S4 Lambda cold start + DB modes report
Date / session / account alias / region / Go version / pgx version / Lambda runtime:
## Verdict: neon (default, or PENDING) | rds | rds-proxy defaults (per env), provisioned concurrency yes/no
## Hypotheses H1..H11          id | measured | threshold | PASS/FAIL/NOT MEASURED
## Measurements tables (section 6)
## Recommended defaults block (copy into F00/F27)
## Burst / pinning / RLS / thaw results
## Cost per 1M requests per mode, monthly estimate at 50 concurrent users
## Deviations / BLOCKED
## Doc changes required (ADR-011 s5/s7, F00 D-F00-3, F27 apiMemoryMb, testing-strategy)
## Teardown proof
```
