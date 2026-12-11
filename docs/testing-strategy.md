# Testing strategy (binding for every work unit)

Sources: ADR-001/002/004/008/010/011/012, `15-performance-budget.md`, `18-parallel-build-plan.md` (rule 6, DoD), `12-api-conventions.md`, `data-model/00-conventions.md`, `features/_CONVENTIONS-v2.md` section 11, `features/S1-issue-security-levels.md`. CI wiring lives in `ci-cd.md`.

Principles: (1) tests ship with the code, same PR; (2) tests are deterministic (seeded, fake clock, no sleeps); (3) leakage and tenancy tests are release blockers, never skipped; (4) every rule in a feature doc (`RULE-n`) maps to at least one named test (`TestRULE_n_...` / `it('RULE-n ...')`).

## 1. Pyramid and ratios

| Layer | Go API (`draqen-api`) | JS UI (`draqen-ui`) | Target share | Run when |
|---|---|---|---|---|
| Unit | `go test` table tests, fake clock, in-memory fakes of interfaces (`Queue`, `Realtime`, `Translator`, `authz.Can`) | Vitest + Testing Library (jsdom), sync-engine in-memory IndexedDB (`fake-indexeddb`) | ~60% | every PR, < 3 min |
| Component/contract | OpenAPI conformance (section 3) | Vitest against mock server generated from `contract/*.yaml` | ~15% | every PR |
| Integration | real Postgres (RLS forced, non-superuser app role) via testcontainers-go; AWS pieces on Floci | Vitest browser mode for Shadow DOM / worker / IndexedDB | ~15% | every PR (Postgres), merge train (Floci full) |
| E2E | API-level flows on Floci stack (`dq up`) | Playwright (Chromium, + WebKit/Firefox nightly) against `dq dev` | ~5% | merge train + nightly |
| Non-functional | k6 load, security, chaos, a11y, visual | | ~5% | nightly / pre-release |

Rules: a bug found at a higher layer gets a regression test at the lowest layer that can reproduce it. No E2E for things a unit test can prove.

## 2. Tools

| Need | Tool | Notes |
|---|---|---|
| Go unit/integration | `go test -race -shuffle=on -count=1`, `testify/require`, `go-cmp` | `-race` mandatory in CI |
| Postgres | **testcontainers-go** `postgres:16` (+pgvector image); one container per package run, **template database** cloned per test (`CREATE DATABASE ... TEMPLATE`) for isolation and speed | App connects as role `draqen_app` (NOBYPASSRLS, not owner). Tests that need owner use `draqen_migrate` (as built, U06; ADR-011 also accepts `draqen_owner`). A test helper (as built, U07: `testkit.NewDB(t)` over `testdb.New(t)`, with `testkit.Main(m)` as the `TestMain` hook; raw docker with `postgres:16-alpine`, no pgvector yet, testcontainers-go and a pgvector image are a proposal awaiting owner) fails if RLS is not `FORCE`d on any table with `workspace_id`, **on every partition too**, and refuses an app role that is a member of a table-owner role (directly, transitively or SET-only), superuser, BYPASSRLS, CREATEROLE, CREATEDB, REPLICATION or an owner of any object; owner statements re-run the check; grants follow the DEC-1 matrix. Tenant-bug hiding rule (batch 4): a test helper must not widen what the tested code could do (no owner connection for the app, no grant the real role lacks, no stand-in schema when a migration exists). Original text: `testdb.New(t)` fails if RLS is not `FORCE`d on any table with `workspace_id` (schema lint) |
| AWS emulation | **Floci** (`dq up`; spike in ci-cd.md section 17, result: GO-WITH-FALLBACK, adoption override **proposed, owner to confirm**). Pinned by digest with `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1`, `FLOCI_DOCKER_RESOURCE_NAMESPACE=dqci`, `FLOCI_BASE_URL`. Fallback `sam local`/LocalStack-free paths documented per gap | Used for: Lambda `provided.al2023` arm64, API GW v2 routes and annotate-only authorizers (result cache NOT emulated: no local assertion on cache hits), SQS (partial batch, DLQ), Scheduler (assert +-5 s only with the 1 s tick), S3 presign, WebSocket API (execute-api host URL), Function URL streaming with our own streaming helper (Go `lambdaurl` broken locally, client abort untestable), SES **outbound capture only: inbound is not emulated, tests POST raw MIME to `email-in` through the local SMTP/inbound harness** (Spike patch (Nov 19), S1). The database is always a `pgvector/pgvector:pg16` testcontainer (Floci RDS has no pgvector) |
| SQL typing | `sqlc vet` + `sqlc diff` | schema/query drift fails CI |
| Contract | `oapi-codegen` stubs; `schemathesis` (property tests from OpenAPI) and `openapi-diff`/`oasdiff` (breaking-change check) | section 3 |
| Mock server | `prism` or generated Go mock from `contract/*.yaml` serving `testdata/` fixtures | UI tests never need the real API |
| UI unit | Vitest, `@testing-library/react`, `jest-axe` | |
| UI E2E | Playwright (traces on first retry, `trace: on-first-retry`) | custom fixture mounts `<draqen-app>` in a host page + standalone |
| Load | **k6** (scenarios as code, thresholds = pass/fail). `vegeta` for single-endpoint soak | numbers in section 12 |
| a11y | `axe-core` via `@axe-core/playwright` + `jest-axe` | |
| i18n | pseudo-locale `en-XA` (accented, +40% length, bracketed) and `ar-XB` (RTL) generated from catalog | section 14 |
| Visual | Playwright screenshots (`toHaveScreenshot`), fixed fonts/viewport, Linux container | section 15 |
| Fuzz | Go native `go test -fuzz`, `rapid` (property-based) for model-based tests | |
| Security | `gosec`, `govulncheck`, `semgrep`, `trivy`, `gitleaks`, ZAP API scan nightly, custom attack suites | section 16 |
| Mutation (optional, quarterly) | `go-mutesting` on `authz`, `visibility`, `sla` packages | target mutation score >= 70% there |
| Coverage | `go test -coverprofile`, Vitest c8 | section 22 |

## 3. Contract tests from OpenAPI

Source of truth: `contract/openapi.yaml` (merged from `contract/<module>.yaml`).
1. **Lint**: `spectral` ruleset: snake_case props, `problem+json` errors on every 4xx/5xx, every op has `x-permissions: [atoms]`, `x-entitlement`, `x-cost`, `x-idempotent`, pagination params (`first<=250`, `after`), `operationId`. Fails CI.
2. **Breaking-change gate**: `oasdiff breaking origin/main..HEAD` must be empty (additive only; `deprecated: true` plus `Deprecation` header allowed). Override needs label `api-break-approved` + ADR.
3. **Server conformance**: for each operation, run the Go handler (in-process `httptest` + test DB) with the generated request examples; validate responses with `kin-openapi` response validator. Any response not matching schema fails the test (including error bodies and headers `X-Request-Id`, `X-RateLimit-*`, `X-Complexity`).
4. **Schemathesis** (stateful, seeded, `--hypothesis-seed` pinned in CI, random in nightly): checks `not_a_server_error`, `response_schema_conformance`, `status_code_conformance`, `content_type_conformance`; custom check: **no 5xx ever**, never a 403 where 404 is specified for hidden resources.
5. **Consumer contract (UI)**: UI generates its client from OpenAPI and runs against Prism with examples; CI job `ui-contract` fails if an example violates the schema.
6. **SDK drift**: regenerate JS/Python/Go SDKs in CI; `git diff --exit-code` on committed generated output. Smoke test of each SDK against Floci stack (create issue, list, filter, webhook signature verify).
7. **Webhook payload schemas**: JSON Schema per event type in `catalogs/events.md`; every emitted event in integration tests validated against it.
8. **Idempotency/rate-limit headers** asserted on a canonical subset (section 8).

## 4. Fixtures, golden sets and the deterministic seed generator

Package `internal/testkit/seed` (also exposed as `dq seed`). Pure function of `(profile, seed int64)`; same inputs produce byte-identical data. Uses `math/rand/v2` PCG with per-entity sub-streams; UUIDv7 ids generated from a fake clock + seeded counter so ids are stable across runs (so goldens are diffable).

| Profile | Issues | Members | Customers | Comments | Restricted issues | Use |
|---|---|---|---|---|---|---|
| `tiny` | 50 | 8 | 3 orgs | 200 | 5 | unit/integration default |
| `small` | 1,000 | 50 | 20 orgs / 100 contacts | 8,000 | 5% | e2e, visibility matrix, UI |
| `large` | 100,000 | 1,000 | 500 orgs | 800k | 20% (S1 load rule) | nightly perf, sync-engine |
| `xl` | 1,000,000 | 10,000 | 5,000 orgs | 10M comments/events | 20% | pre-release perf (15-performance-budget) |

Every profile contains, deterministically, one named instance of each edge case (so tests refer to them by name via `seed.Fixture.ByName("restricted_hr_issue")`):
- 3 workspaces (A, B, C) with overlapping keys/slugs and same-looking data, to prove isolation (B and C must never appear in A queries).
- Member types: owner, admin, developer, support agent, PM, customer admin, customer user, guest (time-boxed, expired), suspended, app user, API-key actor, instance super admin (no tenant data).
- Teams: public, private; sub-teams (1 and 5 levels).
- Statuses: normal + **hidden statuses** (`status_visibility`), per-team workflows.
- Customer modes: customers disabled; customer with `reporter_customer_id` only; `issue_shares`; customer realm separate (`auth_realms`).
- Issue security levels: Confidential, HR, Legal; members by user/group/role/dynamic (`reporter`, `assignees`, `customer_admins_of_issue_customer`); `admins_see_all` true and false variants.
- Issues: sub-issue chains crossing levels, moved issues (old keys in `external_refs`), merged, archived, soft-deleted, imported (`origin`), 10k-comment issue, internal vs external comments, unicode/RTL titles, 1 MB rich-text doc, custom fields of each type.
- SLA: calendars in `Europe/London`, `America/New_York`, `Australia/Lord_Howe` (30-min DST), `Asia/Kolkata` (no DST), pause/resume history.
- Rules: chains with loops, delays, gates.
- Outbox/webhooks: pending, failed, DLQ rows.
Golden files: `testdata/golden/<module>/<case>.json` updated only with `-update` flag and reviewed in PR (diff must be explained). Rich text goldens: JSON->text and JSON->markdown converters (ADR-007) with a corpus of >= 60 docs including hostile ones.

Seed implementation: bulk `COPY` (not row inserts); `xl` loads in < 10 min; snapshots cached as a Postgres dump keyed by `sha256(seed code + migrations)` in CI cache/S3 to avoid regeneration. After load: `ANALYZE`; assert row counts and `distribution_checksum` (hash of aggregates) to catch generator drift.

## 5. Tenancy and visibility test matrix

This is the highest-value suite. Owned by the `authz`/`visibility` module owner; any change to `visibility` predicates requires its full run.

### 5.1 Dimensions (generated, not hand-written)
`endpoints` (every operation in OpenAPI that returns issue-derived or tenant data: lists, gets, search, quick-search, key lookup, autocomplete/mentions, counts, rollups, dashboards, exports, sync/bootstrap, sync delta, events SSE/poll, notifications, webhooks delivery, share links, KB, SLA reports, roadmap/release notes, embeddings/AI retrieval) x
`actors` (section 4 member types, plus: no auth, wrong-workspace token, other-workspace admin, expired guest, revoked access) x
`customer mode` (disabled / reporter / shared / separate realm) x
`security level` (none, level L1 member, L1 non-member, dynamic-member, override with `admins_see_all` true/false) x
`status` (visible, hidden for the actor) x
`team privacy` (public, private member, private non-member) x
`item state` (active, archived, deleted, moved, merged).

A generator reads `contract/openapi.yaml` (`x-visibility: tenant|issue|comment|none`) and the seed, computes the **expected visible set** from an independent, deliberately naive **oracle** (`testkit/oracle`: loads everything into memory and evaluates rules in plain Go, no SQL), then asserts the endpoint's result equals the oracle for each cell. A new endpoint without `x-visibility` fails the OpenAPI lint, so the matrix cannot silently miss it.

### 5.2 Assertions per cell
- Result set equality with oracle (ids, order, `page_info`).
- Pagination: walk all pages with `first` in {1, 7, 50, 250}; union equals oracle; no duplicate, no gap; `total_count` equals visible count only (no hidden counts leak; the separate "restricted (not visible to you)" figure appears only on dashboard/KPI/export endpoints and only if `security.show_hidden_counts`).
- Filter/sort/group cannot reveal hidden rows: for each filter comparator and `order_by`, results are a subset of the oracle; aggregations (group counts, facets, label counts, assignee lists, autocomplete) exclude hidden rows' contributions.
- Related data: relations to hidden issues show "restricted issue" only if the other side is visible; comments/attachments/worklogs/history inherit level; rollups carry `security_level_id`.
- Field-level: `customer_visible` fields only; internal comments absent for customer/guest; internal-only fields absent in webhooks/exports/emails.
- Webhooks/Slack/email/notifications: events for restricted issues delivered only to `include_restricted` webhooks created by a user who can see the level; subscribers who lose access are removed; no notification content to non-members.
- Embeddings/AI retrieval filtered by level.
- Share links never expose restricted issues; exports filtered by exporter's access.
- Sync: bootstrap and delta contain no hidden entities; losing access emits `access_revoked` tombstone and the client store purges (section 13).

### 5.3 Timing and 404 rules
- Hidden resource and non-existent resource return **identical** status (404), identical body shape (`request_id` aside), identical headers (except `X-Request-Id`, rate-limit values). 403 is used only when the actor can see the resource exists but lacks the permission (e.g. a visible issue, forbidden field edit).
- Timing test: for 200 samples each of (existing hidden id, nonexistent id) on get/key lookup/comment list, Mann-Whitney U test p > 0.01 and median difference < 3 ms in-process on test DB; run in nightly with CPU pinning (advisory in PR, blocking nightly).
- Error messages never include titles, keys of other issues, or counts. `security.access_denied_probe` audit event emitted (rate-limited) when a non-member requests a restricted key; test asserts event, not response difference.
- Search ranking leakage: ranking/`ts_rank` position, snippet, `count=true`, suggestion lists and spelling hints computed after predicate; test with a restricted issue containing a unique token: no response for non-members may differ from a corpus without that issue (differential test: run query on DB with and without the issue, assert identical responses for non-members).
- Rate-limit and cost headers must not differ between hidden/non-existent.

### 5.4 Property and fuzz tests
- **Model-based property test (`rapid`)**: random sequences of operations (create, move, change level, add/remove level member, change role, archive, delete, restore, share, hide status, change team privacy, suspend user) on a small world, after each step assert: for every actor and every list endpoint, `result == oracle(world)`; no actor ever receives an id the oracle says is hidden. Shrinks failing sequences. 1,000 sequences x 30 steps in PR (seeded), 20,000 nightly.
- **Predicate coverage fuzz**: Go fuzz target builds random filter ASTs (comparators, `or/and/every/none`, nested relations, custom fields, relative dates); executes as each actor; asserts subset-of-oracle and no 5xx. A static check (`go vet` custom analyzer `visibilitylint`) fails if any query in `db/queries/*.sql` that selects from a tenant table with issue-derived data does not include the `visible_issues` predicate CTE/function or an explicit `-- visibility:exempt <reason>` comment.
- **RLS test**: with `app.workspace_id` = A, a raw `SELECT * FROM <every table with workspace_id>` returns only A rows; `INSERT` with B's `workspace_id` fails; composite FK blocks cross-tenant references; unset `app.workspace_id` returns zero rows (not error-leak); `FORCE ROW LEVEL SECURITY` verified from `pg_class.relforcerowsecurity` for all tenant tables (generated from information_schema).
- **IDOR sweep**: for every path parameter ID type, substitute IDs from workspace B / hidden items under actor A token; expect 404 (or 403 per rule) and zero side effects (DB snapshot equality after mutations).
- **Cache poisoning**: authorizer and entitlement caches (TTL 30-60 s): request as user X then Y with the same API key prefix / similar tokens; verify no cross-user reuse; role change takes effect within TTL or by invalidation event.

## 6. Authz matrix tests (generated from the permissions catalogue)

Generator input: `catalogs/permissions.md` + `catalogs/addenda/*-permissions.md` (parsed to `permissions.json` in CI; parser fails on malformed rows), built-in role templates, `x-permissions` in OpenAPI.
1. **Atom coverage**: every atom is referenced by >= 1 operation (or marked `internal-only` in catalogue); every operation's `x-permissions` atoms exist in the catalogue. Orphans fail CI.
2. **Allow/deny table** per (operation x built-in role template x member type x scope): expected from catalogue columns (allowed member types, scopes, default roles). Test calls the real endpoint; asserts 2xx vs 403/404 and that state changed or not.
3. **Member-type ceiling**: for each atom whose allowed member types exclude `customer`/`guest`, attempt to grant via role edit, API, import, SCIM mapping, config-as-code apply: must be rejected in code (422) with audit entry, never accepted then ignored.
4. **Scope resolution**: grants at workspace/team/project/customer scope, union semantics, explicit `deny` wins, time-boxed grants expire at the exact boundary (fake clock +-1 s).
5. **Conditions**: `own_only`, `same_customer`, `status_category in [...]`: positive, negative and boundary cases.
6. **Dynamic atoms**: `field.<key>.edit`, `workflow.transition.<from>.<to>` generated per seeded field/transition.
7. **API keys**: key permissions are subset of creator's; creator loses permission -> key loses it on next request; scopes `read/write/admin`; team-restricted keys.
8. **Role changes** take effect <= 60 s (TTL) / immediately on invalidation; audit entries for permission changes and denied sensitive actions.
9. **Plan/entitlement gating**: each `x-entitlement` key returns `402/403 entitlement_required` with `feature` on Free, passes on the plan that includes it (table from `16-editions-and-plans.md`); on-prem licence file with same keys; limits (teams 2/5, issues 250, rule runs/month) enforced at boundary +-1.
10. **Differential test vs oracle**: `authz.Can` against naive oracle for 100k random (actor, atom, resource) triples per run (seeded).

## 7. Event, outbox and idempotency tests

- **Catalogue conformance**: for every event in `catalogs/events.md`: a producer test triggers it and validates payload against schema, checks `visibility` (internal/customer), idempotency key, ordering guarantee.
- **Transactional outbox**: event row written in same transaction as the change: (a) force failure after domain write before commit -> neither exists; (b) commit -> exactly one outbox row; (c) kill relay mid-batch -> on restart all delivered at least once, consumers dedupe by idempotency key -> effects exactly once.
- **Relay**: Postgres `SKIP LOCKED` two concurrent workers never double-claim (property test, 10k jobs); SQS adapter on Floci: duplicate delivery, out-of-order, visibility timeout expiry, DLQ after N attempts, poison message does not block batch (partial batch response).
- **Ordering**: per-aggregate ordering (same issue) preserved through relay; cross-aggregate not assumed (test reorders and expects convergence).
- **Idempotency-Key** (24 h): same key+same body -> same response, one side effect; same key+different body -> `422/409` per spec; concurrent identical requests (50 goroutines) -> one effect; key expiry after 24 h (fake clock); applies to POST/PATCH; inbound webhook `Webhook-Id` -> 202 once.
- **expected_version**: stale -> `409 conflict` with current object; concurrent PATCH race: exactly one wins; batch-update per-item results.
- **Webhook delivery**: HMAC-SHA256 signature verified with published algorithm (test vectors committed), `Draqen-Timestamp` and `Draqen-Delivery-Attempt` (signing string `delivery.attempt.timestamp.body`, vectors committed), consumers reject > 60 s; retries at 1 min, 1 h, 6 h using fake clock; non-200 or > 5 s timeout counts as failure; auto-disable after final failure and manual re-enable; delivery log entries; payload excludes internal comments/hidden fields unless `include_internal` (needs `webhook.internal.enable`, audited).
- **change_log**: every mutation yields `last_sync_id` monotonic per workspace (property test under concurrency: no gaps visible to readers, strictly increasing), 30-day retention, `410 sync_expired` beyond.
- **Notification/email dedupe**: same event twice -> one notification/email.

## 8. SLA clock tests (with DST)

Pure, table-driven tests on the `sla` clock package using fake clock and IANA tz database pinned (`time/tzdata` embedded; CI fails if tzdata version changes without PR note).
- Business-hour calendars with holidays; pauses (waiting on customer, status pause) and resume; escalations (`high_risk`, `breached`) scheduled at exact instants; policy change mid-flight; reopen; priority change recalculation.
- **DST cases** (each with expected UTC instants checked in): spring-forward gap (`America/New_York` 2026-03-08 02:30 non-existent), fall-back overlap (2026-11-01 01:30 twice), `Europe/London` last Sunday March/October, `Australia/Lord_Howe` 30-minute shift, `Asia/Kolkata` no DST, user and calendar in different zones, business day crossing midnight, 24x7 calendar across DST (elapsed time must be exact real elapsed, not wall-clock), SLA target "8 business hours" across a 23- and 25-hour day.
- Property: for random calendars/pauses, `due_at` is monotonic non-decreasing in start time and in target duration; pause then resume equals sum of working intervals; recompute is idempotent.
- **Scheduler accuracy** (Floci/real): tick fires within +-60 s of due; missed ticks (scheduler down 2 h) are caught up once, not duplicated; `IssueSLA` webhooks `set/high_risk/breached` each exactly once.
- Reports exclude restricted issues (visibility matrix applies).

## 9. Rule engine and loop-guard tests

- Truth tables for each trigger/condition/action; gates run inside originating transaction: failure -> `422 gate_failed` with `missing[]`, nothing persisted, retry with fields in the same PATCH succeeds atomically.
- Rules run after commit from outbox; failure of a rule never rolls back the originating change; run history written; dry-run mode has zero side effects (DB snapshot equality).
- **Loop guard**: chain id + depth propagated through outbox: A sets field -> triggers B -> triggers A... must stop at configured max depth (default documented in feature doc) with `rule_run` status `loop_guard_stopped`, one audit/notification, no unbounded growth (assert total runs <= bound). Cases: self-trigger, 2-cycle, 3-cycle, fan-out (1 -> 20 -> 400 bounded by per-chain budget), webhook echo (outgoing webhook -> incoming webhook trigger of same workspace), import/sync origin does not retrigger rules unless configured, schedule-trigger overlap, rule editing a field that is its own condition.
- Limits: actions per rule (20), rules per workspace (500), monthly runs per plan (100/5k/50k/500k), max delay (30/365 days); boundary +-1 and "cost warning + audit" when raised.
- Delays: `rule_delays` survive restart; fire exactly once; cancelled when condition no longer holds (if specified); clock-based tests with fake clock.
- Actor attribution: automation writes carry rule id; permission ceiling: rule actions run with a restricted actor and cannot see/modify hidden issues the rule owner cannot see (matrix cell).
- Loops (Phase 4 agents): budgets, recursion guard, human-approval step, undo; model calls mocked (record/replay), never live in CI.

## 10. Import and sync idempotency tests

- Importers (Linear, Jira, CSV, GitHub) fed with committed, anonymised export fixtures (`testdata/import/<source>/`), including malformed, huge, unicode, duplicated, cyclic parent chains, missing users, attachments with bad URLs.
- **Idempotency**: run import twice -> second run creates 0 rows, updates only changed ones (`origin_external_id` keyed), same counts, same `import_job_id` semantics; interrupted at random point (kill at step k for k in 1..N) then resume -> final state identical to uninterrupted run (property test).
- Marks: `origin`, `origin_source`, `origin_external_id`, `origin_url`, `imported_at`, system label "Migrated" (renamable, per-language, on/off); native issues never get it.
- Private bulk path: `bypass_gates` audited, no rate limit; public-API path honours rate limits and gates; both produce identical resulting data (differential test).
- Mapping: Jira security levels -> S1 levels; users unmatched -> placeholders (not counted as seats); statuses mapped to categories; hidden/restricted data not exposed in import preview to non-admins.
- **Sync connectors** (two-way/one-way Linear/Jira): echo suppression (our write -> remote -> back must not loop), conflict policy, deletion/tombstone propagation, remote rate-limit/backoff (fake remote server with fault injection), schema drift (unknown fields ignored, logged).
- Scale: import of 100k issues completes in a worker-jobs run within the 15-min Lambda limit via chunked continuation (checkpointing), memory < 80% of configured.

## 11. Migration tests (expand/contract, rollback)

- Every migration file `db/migrations/<module>/<ts>_<name>.sql` is applied in order on an empty DB in CI (`goose`/`atlas` up) and **diffed against `sqlc` schema**; `down` (or documented `irreversible` marker) is tested up->down->up for idempotence.
- **Expand/contract lint** (custom, see ci-cd.md section 7): rejects in expand phase: `DROP COLUMN/TABLE`, `RENAME`, `ALTER TYPE`, `SET NOT NULL` without validated check, `CREATE INDEX` without `CONCURRENTLY`, FK without `NOT VALID`, adding column with volatile default; requires `SET lock_timeout`/`statement_timeout` header; merged files immutable (hash manifest `migrations.lock`).
- **N-1 compatibility test**: run the *previous release's* integration + contract suite against the *new* schema (old binary, new DB) and the new binary against the previous schema shape where applicable (rolling deploy / canary reality). Required green for release.
- **Data migration rehearsal**: apply pending migrations to `large` (and before release, `xl`) seeded DB; record duration, max lock wait (via `pg_locks` sampler), table rewrite detection (`relfilenode` unchanged for expand steps). Pass: no lock held > 2 s on hot tables, no rewrite, p95 API latency during migration within 20% of baseline (k6 running concurrently).
- **Backfill jobs**: resumable, batched (e.g. 5k rows), throttled; test kill/resume, idempotent re-run, correctness check query (`count(*) where new_col is null` = 0) before the contract step; contract migration blocked by CI until check query passes in staging.
- **Rollback**: app rollback (alias flip) works against schema after expand; failed migration mid-way leaves schema in a known state (transactional DDL where possible; else `NOT VALID`/`CONCURRENTLY` steps are individually retriable); restore-from-backup drill (ci-cd.md section 12) automated monthly in staging.
- **Partition management**: job creates next months' partitions for `issue_events`, `audit_log`, `rule_runs`, `webhook_deliveries`, `notifications`, `doc_updates`; test a month boundary with fake clock; inserts to a missing partition fail loudly (alarm), never silently.
- **Local IndexedDB schema migrations** (UI): version key migration from N-1 and N-2 stores with real saved fixtures; failure -> wipe and re-bootstrap, never crash.
- **Neon branches**: migration tests run on a fresh Neon branch from staging snapshot for staging pipeline (ci-cd.md).

## 12. Performance and load plans (pass/fail from `15-performance-budget.md`)

Environments: PR smoke on `small` in CI container (relative thresholds only, +-20% vs main baseline); nightly on `large` on a fixed-size runner/stack (`db t4g.small` equivalent, `api` Lambda 1024 MB, `dbAccess=rds`); pre-release on `xl` against staging stack with prod-like config. All k6 thresholds are CI failures. Always run with 20% restricted issues and mixed member types (S1 rule).

| Budget metric (source) | Test | Dataset | PASS threshold |
|---|---|---|---|
| API list endpoint p95 < 150 ms at 1M issues | k6: `GET /v1/issues` with 12 filter/sort combos from `ui/issue-list.md`, keyset paging 50, as internal member and customer admin/own/guest (UNION shape) and including team+status and team+assignee lists (indexes 43-44); 20% restricted rows, RLS on | `xl` | p95 < 150 ms, p99 < 400 ms, error rate < 0.1%, `EXPLAIN` of each uses index (no Seq Scan, no Sort node on `issues`). S8 baseline (2 vCPU/4 GB, 1M issues): p95 1.2-8 ms at c=1, <= 40 ms at c=8 (Spike patch (Nov 19)) |
| Team and sidebar counts (S8 H6) | k6 + SQL: exact counters `team_issue_counts` + live restricted part vs a brute-force `count(*)` for random (principal, team) pairs; drift job `issues.reconcile_team_counts` reports 0 | `large`, `xl` | 0 mismatches in >= 60 random pairs; count p95 < 20 ms at c=1; badges (40 teams) p95 < 100 ms at c=1 |
| Search p95 < 200 ms server-side at 1M | k6: FTS **prefix** (`to_tsquery('simple','abc:*')`, order `updated_at`) title/quick queries and key lookups (hit, miss, short, unicode, rare and common words); trigram is not on the title path (Spike patch (Nov 19), S8 H9: measured p95 0.7-4.4 ms at c=1, 2-37 ms at c=8; trigram 29-1,131 ms / 5.9 s) | `xl` | p95 < 200 ms |
| Status/assignee change confirm < 300 ms p95 | k6: `PATCH /v1/issues/{id}` (status, assignee) at 50 VUs | `large` | server p95 < 300 ms incl. outbox write |
| Realtime propagation < 1 s | Two clients: A mutates, B receives via SSE (Function URL stream) and via polling fallback | `small` | p95 < 1 s SSE; polling mode documented separately (poll interval + 1 s) |
| Open issue from list (cached) < 100 ms, no spinner | Playwright: click row on warm store, measure with `performance.mark` + trace; spinner selector absent | `large` store | p95 < 100 ms over 50 runs |
| Command menu open < 50 ms | Playwright: keypress -> first paint of list (`event timing`) | `large` store | p95 < 50 ms |
| 10k rows scroll 60 fps | Playwright CDP tracing: scroll 10k-row list at fixed speed; frame times | 10k issues local | >= 58 fps average, p95 frame < 20 ms, 0 long tasks > 50 ms during scroll |
| INP < 100 ms; long task budget 50 ms | web-vitals + `PerformanceObserver('longtask')` in Playwright scripted journeys (create issue, change status, filter, group, board drag) | `large` | INP p75 < 100 ms; no task > 50 ms in journeys (allow-list file reviewed) |
| First module load JS <= 180 KB gzip (target 160, soft warning 165; measured skeleton 107.8 KB) | build step `size-limit` on entry + static graph + sync worker (React 19 + RTK + custom router + shell, excluding lazy) plus `scripts/check-lazy.mjs` (Spike patch (Nov 19), S5) | n/a | <= 180 KB gz; PR fails above; lazy chunks (editor 140-160, charts 14, editor extras 16) each have their own budget in `size-limit.json` |
| Bootstrap sync | k6 + Playwright: `GET /v1/sync/bootstrap` scoped (90 days) gzip, parallel chunks; time to interactive on warm Lambda | `large` | server p95 < 1.5 s for 20k-issue scope; client TTI < 2 s on mid-tier profile (4x CPU throttle) |
| Delta sync | 100 changes/s workspace-wide, 200 connected clients | `large` | delta fetch p95 < 200 ms; propagation < 1 s |
| Memory | 50k issues in store (soft cap) | `xl` scope | heap < 250 MB, no leak: 30-min soak growth < 5% |

Additional load plans:
- **Soak** (nightly, 2 h on `large`): 50 concurrent users (expected load: ~500 issues/week, ~50 concurrent), mixed 80% read/20% write; no error-rate growth, no connection leak (`db.Prober` pool stats), Lambda memory stable.
- **Stress/spike**: ramp to 10x expected; expect graceful `429 ratelimited` with `Retry-After`, never 5xx storm; DB connections capped by `api` reserved concurrency (e.g. 40) and pool size 1-2; compare `rds`, `rds-proxy`, `neon` (pass: no `too many connections`, p95 degrade < 2x).
- **Cold start** (Wave 0 spike, then monthly): p50/p95/p99 init+first request for `api`, `worker-events`, `stream`; target in section 17 of ci-cd (api: init < 150 ms p50, first DB query included < 500 ms p95 w/ `rds`). Provisioned concurrency only if p99 fails.
- **Rate-limit tests**: leaky bucket at documented numbers (2,500 req/h key, 5,000 OAuth, 600 unauth), cost max 10,000, headers consistent, plan multipliers (1x/2x/5x).
- **Worker throughput**: 10k outbox events drained < 60 s; webhook fan-out 1k endpoints; export of 1M issues streams without exceeding memory; import 100k in chunks.
- **Query-plan regression**: for every list query in `db/queries`, store `EXPLAIN (FORMAT JSON)` shape (node types, index names, not costs) as golden on `large`; changed plan needs approval.
- **Cost test**: load run records Lambda GB-s, DB CPU, S3 requests; budget in ci-cd section 11.

## 13. Sync-engine tests (ADR-012)

Units in Vitest + `fake-indexeddb`; integration in Playwright with real API mock/Floci; offline via Playwright `context.setOffline`.
- **Bootstrap**: scoped snapshot correctness vs oracle (no out-of-scope, no hidden entities); chunked/parallel/cursor resume after network drop; gzip; stores `last_sync_id`; quota error -> server-only fallback mode without breaking UI.
- **Delta**: `since` apply is transactional (kill tab mid-apply -> store consistent); own echoes dropped by origin; `410 sync_expired` -> full re-bootstrap; duplicate/out-of-order packets idempotent (apply by `sync_id` order).
- **Optimistic mutations**: instant local apply (< 100 ms), queue persisted across reload, sent with `Idempotency-Key` + `expected_version`; success reconciles; failure rolls back with actionable toast; `gate_failed` opens gate dialog and retry sends status + missing fields atomically; undo (`Mod+Z`) as mutation stack.
- **Offline**: go offline, perform 50 edits across 10 issues, reload while offline (store loads), go online -> queue drains in order; no duplicates (retry with same key after simulated lost response); app never blocks on a spinner for local data.
- **Conflict**: per-field LWW by server order for simple fields; two-client concurrent edits (Playwright two contexts) converge; `expected_version` conflict on rich text/config shows merge/reload UI, user choice preserved; delete wins over edit unless restored; edit of an issue that became inaccessible mid-queue -> mutation fails with 404/403 handled, local item purged.
- **Tombstones**: delete, archive, move to hidden team, `access_revoked`, security-level change, hidden status: client purges entity and dependants (comments, relations) from memory and IndexedDB; leak test: after revocation IndexedDB dump contains no trace of the entity id/title (scan raw store).
- **Local query engine**: same filter AST evaluated locally and by server over identical data: property test asserts equal result sets and order (differential), for random ASTs; fallback to server for out-of-scope data merges correctly and caches.
- **Segments and persistence (Spike patch (Nov 19), S7):** bootstrap of 100k rows persists one record per 1,000-row chunk (assert record count, not row count) in <= 10 s under load and <= 3 s unloaded; IDB size <= 40 MB; cold open 100k <= 1.5 s; overlay compaction at ~10%; generation swap on 410: queries sampled during the resync never see mixed state, killing the worker mid-resync reopens complete old data, orphan generations are deleted only by the leader and only if older than the active one; tombstone packets purge rows from memory, queries and IDB and an older upsert does not resurrect them; `QuotaExceededError` at open (CDP `Storage.overrideQuotaForOrigin` 8 and 20 MB) degrades to memory-only without an uncaught exception, keeps tier 1-2 rows when capped, and shows the "offline writes not durable" warning; two tabs: one leader, follower broadcast p95 < 100 ms, follower writes 0 entity records. Differential test: 20-query naive evaluator vs engine on 100k rows (counts equal, order incl. ms ties). Browsers: Chromium measured; **Firefox and WebKit runs are required and were NOT measured in S7**; IDB-bound timings are judged at host load < 80 (S7 saw 2-4x variance at load 60-170).
- **Editor in Shadow DOM (Spike patch (Nov 19), S3):** 3-browser P0 matrix (Chromium, Firefox, WebKit) with an open root; `injectCSS:false` leaves `document.head` untouched; hostile host CSS does not reach the editor; mount/unmount x10 leaves listeners and heap flat (known leak, F05-U29); closed root forbidden by lint; manual cells (real Safari, real IME on Firefox/Safari, spellcheck, autocorrect, screen reader) remain on the pre-release checklist.
- **Scale**: 50k issues in store: filter+sort+group < 10 ms (100k < 30 ms) in worker (Spike patch (Nov 19), S7: measured p95 0.06-16 ms at 100k); eviction LRU keeps open/current items; 1M-issue workspace uses server-driven older data.
- **Isolation**: DB name `draqen:<workspace>:<user>`; sign-out/realm change wipes; two users on one browser never read each other's store; no use of host storage keys.
- **Realtime**: SSE drop -> backoff -> polling fallback; visibility-aware polling pauses in hidden tab; `Last-Event-ID` resume; presence heartbeat/collision.
- **Collaborative docs (Yjs)**: two/three clients concurrent edits converge (Yjs property test with random ops and network partitions), awareness/presence, offline edits merge, snapshot compaction, access revoked mid-session closes socket, WebSocket reconnect; load: 20 editors one doc (see Wave 0 spike).
- **Local schema migration** from N-1/N-2 fixtures (section 11).

## 14. Accessibility and i18n tests

**Accessibility** (WCAG 2.2 AA target):
- axe on every route and every state variant (loading/empty/error/forbidden/offline), in light/dark/high-contrast themes, inside Shadow DOM (axe configured with `include` of the shadow root); zero serious/critical violations; moderate ones tracked.
- Keyboard-only E2E per feature: every action reachable by shortcut/command menu (`08-keyboard-shortcuts.md` table drives a test that each documented shortcut triggers its action and does not fire in inputs/contenteditable; `composedPath()` handling in shadow DOM; shortcut conflict test with a host page that has its own keydown handlers).
- Focus: never lost on re-render (test after optimistic update, after list virtualisation scroll, after dialog close returns to trigger); focus-visible rings; roving tabindex in lists/boards; no keyboard trap; modals max 2 deep, Escape closes topmost.
- Screen reader semantics checked by Playwright accessibility-tree snapshots (`ariaSnapshot`) for list, board, issue detail, command menu; live regions for toasts and sync status.
- `prefers-reduced-motion`: animations disabled/near-zero (assert computed durations); drag-and-drop keyboard alternative works.
- Contrast: token pairs checked automatically from design-system tokens for all themes and customer branding overrides (branding validation rejects non-AA colours or warns).
- Zoom 200%/400% reflow, touch target >= 24 px (44 px on mobile), responsive/PWA breakpoints (`ui/responsive-pwa.md`).

**i18n**:
- Lint: no hard-coded user-visible strings (eslint rule); every `t('key')` exists in `en`; every key in catalogs used (orphan check); ICU message syntax validated; placeholders identical across locales; plural categories complete per language (CLDR).
- **Pseudo-locale `en-XA`** in E2E smoke: all strings accented/bracketed (any unbracketed visible text = hard-coded string, found by DOM text scan); +40% length: no truncation/overflow of critical controls (Playwright screenshot + overflow detector `scrollWidth > clientWidth` on buttons, tabs, table headers).
- **RTL `ar-XB`**: layout mirrors (logical CSS properties), icons that imply direction flip, keyboard arrows semantics, mixed-direction text in titles (bidi isolation), caret in editor.
- Formats: dates/times/number/currency/relative time per locale and workspace regional settings, time zone user vs workspace vs calendar; first day of week.
- Translation feature: glossary placeholder pipeline tests (ADR-009): longest match first, case rules, `keep`/`replace`, missing target language falls back to `keep`, placeholder lost -> retry once then flag "glossary not applied", rich-text node batches preserve mentions/code/URLs/issue keys (never sent: assert provider fake never receives them), cache key (hash, src, tgt, glossary version, provider) invalidation on glossary change, monthly character cap, provider disabled setting, fallback chain; provider calls always faked in CI.
- Server-side i18n: error messages by key, emails localised, per-language status/label names, `ui_string_overrides`.
- Rich text: converters (JSON->text, JSON->markdown) golden tests with unicode, emoji, ZWJ, RTL, surrogate pairs.

## 15. Visual regression

- Playwright `toHaveScreenshot` for: component gallery (all shared components x states x themes x density x LTR/RTL), key pages (list, board, issue detail, inbox, admin pages, customer layout) on `small` seed with frozen clock, disabled animations, fixed fonts (self-hosted), Chromium on pinned container image.
- Threshold: `maxDiffPixelRatio` 0.001; baselines stored in git LFS or `s3://draqen-ci/visual-baselines/<branch>`; baseline updates only through a dedicated PR label `visual-update` with side-by-side report posted (reviewer must approve).
- Masks for dynamic content; no screenshots of loading skeleton timing.
- Embedded host test: mount `<draqen-app>` in a hostile host page (global CSS `* { all: revert }`, own React 17, own fonts) and compare to standalone; assert no style leakage in either direction.
- Cross-browser visual only for 6 smoke pages nightly (WebKit, Firefox).

## 16. Security tests

Owned by `security` working group; run in PR (fast static + targeted), nightly (dynamic).

**OWASP API Security Top 10 (2023) mapping**
| # | Risk | Tests |
|---|---|---|
| API1 | Broken object level authorization | IDOR sweep (5.4), matrix (5), all ID params |
| API2 | Broken authentication | JWT/SAML suite below; API key hashing, brute-force limit; `local` provider argon2id params; TOTP replay |
| API3 | Broken object property level authz | field-level write (`field.<key>.edit`), mass assignment fuzz (send `workspace_id`, `created_by_id`, `version`, `security_level_id` as non-admin -> ignored/403), customer-hidden fields not returned |
| API4 | Unrestricted resource consumption | rate-limit/cost tests, `first` > 250 -> clamped/400, max body 1 MB, deep filter nesting limit, regex/`contains` DoS, huge `include`, export abuse, webhook fan-out limit, import zip bombs, rich-text 1 MB cap, decompression limits |
| API5 | Broken function level authz | admin endpoints as each role; instance super admin cannot read tenant data and vice versa |
| API6 | Unrestricted access to sensitive business flows | invite abuse, email-in loops (auto-reply bounce loop), signup/invite enumeration, CSAT ballot stuffing, share-link brute force (token entropy >= 128 bit) |
| API7 | SSRF | below |
| API8 | Security misconfiguration | CORS strict per-workspace (test origins), headers (HSTS, `X-Content-Type-Options`, CSP for explorer), verbose errors absent, explorer behind login in prod, debug endpoints off, CDK/IAM least-privilege checks (cdk-nag, checkov) |
| API9 | Improper inventory management | OpenAPI = deployed routes (route table generated; undeclared route fails); deprecated versions flagged; no stale `/v0` |
| API10 | Unsafe consumption of APIs | importer/sync/translation providers responses validated, size/time limits, fault injection |

**SSRF (webhooks, importers, translation, avatar/URL unfurl, email images)**: egress policy test: resolve + connect-time IP check (block loopback, link-local `169.254.169.254` incl. IMDS and ECS metadata, RFC1918, CGNAT, `::1`, `fc00::/7`, IPv4-mapped IPv6, decimal/octal/hex IP forms, `localhost` variants), DNS rebinding (resolve twice with different answers via test DNS server: connection must pin the validated IP), redirects (max 3, each hop re-validated, no scheme downgrade to `file:`/`gopher:`), ports allow-list (80/443 default), response size/time caps, no credentials forwarded on redirect; allow-list override only for on-prem admin config and audited. Test corpus of ~80 URLs checked in.

**XSS in rich text (ADR-007)**: server whitelists nodes/marks; corpus from OWASP XSS cheat sheet encoded as TipTap JSON and as Markdown/HTML importer input: unknown nodes/attrs rejected; `javascript:`/`data:` link and image URLs rejected; mention/issue-link nodes by id only; images only `file_id`; markdown output escaped; email HTML sanitised server-side (bluemonday strict) ; UI render in Playwright with payloads: assert no script execution (`page.on('dialog')`, CSP report) in light DOM and shadow DOM; titles/labels/custom field values/status names/filenames/webhook delivery log viewer/audit viewer/KB rendering all included; Content-Disposition and sniffing for attachments (download as attachment, `nosniff`, SVG served as attachment or sanitised; no inline HTML from files domain; files served from a separate origin).
**CSRF**: API is Bearer-only with no cookies: test asserts no endpoint sets or accepts auth cookies; `Authorization` absent -> 401 even with cookies; CORS preflight denies unlisted origins; SSE/GET never mutate state. (Result expected: nothing to exploit; guard test prevents introduction of cookie auth.)
**JWT attacks**: `alg: none`, HS256 with public key as secret (algorithm confusion), wrong `alg` for key, `kid` injection/path traversal, unknown `kid` (JWKS refresh rate-limited, no DoS), expired/`nbf` future/clock skew bounds, wrong `iss`/`aud` (other Firebase project, other realm), token from realm A used in workspace B, signature stripping, oversized token, duplicated claims, `auth_time`/2FA claim downgrade, JWKS cache poisoning (served JWKS with mismatched kid), revoked user with unexpired token (membership checked each request or <= cache TTL), `firebase.sign_in_provider` enforcement for SSO-required workspaces.
**SAML attacks** (native SP): XML signature wrapping (XSW 1-8), comment injection in NameID (`user@evil.com<!---->.good.com`), unsigned assertion/response, signature on wrong element, certificate substitution / key confusion, replay (InResponseTo, `NotOnOrAfter`, assertion ID cache), audience/recipient/destination mismatch, XXE and DTD/entity expansion (DTDs rejected), billion laughs, encrypted assertion downgrade, open redirect via RelayState, ACS CSRF, certificate rotation overlap, clock skew limit; run with `saml-attack` fixtures and a differential run against `samltool`-generated vectors.
**Other**: SQL injection through filter AST/`order_by`/`custom_fields.<key>` names/`fields=`/`include=` (all parameterised; key charset whitelist; fuzz asserts no SQL error text), SSTI none, prototype pollution in UI JSON handling, path traversal in file names/export names, open redirects in `route`/`draqen:navigate`, postMessage origin allow-list for iframe mode (wrong origin ignored; token never posted to `*`), secrets never logged (log scanner test with canary tokens), PII redaction, mass-assignment, ReDoS in query-language parser (fuzz with time limit), API key leakage (shown once, hashed), SES inbound spoofing (SPF/DKIM result honoured, loop headers), attachment virus scan hook (Phase 3), webhook secret rotation.
**Static/dynamic scans**: see ci-cd.md section 6; ZAP API scan nightly against staging with authenticated contexts for 3 roles; dependency scan blocks on High/Critical with fix available; quarterly external pen-test checklist (not CI).

## 17. Chaos and failure tests

Run on Floci stack and staging (nightly subset, full monthly game day). Each has an expected behaviour; test fails if behaviour differs.
| Fault | Expected |
|---|---|
| Postgres down/failover (kill container; RDS failover in staging) | API returns `503`/`internal` with `request_id` within 5 s, no data corruption, recovers automatically < 60 s, pool re-dials; outbox continues after |
| DB slow (toxiproxy +2 s latency) | Statement timeout fires, 29 s API Gateway limit never hit by handlers; list endpoints return error not hang |
| Connection exhaustion (spike 500 concurrent) | Reserved concurrency caps; 429/503 not `too many connections`; Neon/RDS Proxy modes verified |
| Lambda timeout mid-write | Transaction rolled back; client retry with same `Idempotency-Key` yields exactly one effect |
| Worker crash after side effect before ack | At-least-once redelivery; idempotent consumer: single effect |
| SQS unavailable / throttled | Outbox keeps rows, relay backs off, no event loss, alarm raised |
| Webhook target down / slow / returns 500 / redirects / huge body | Retry schedule, timeout 5 s, auto-disable, no worker starvation (bulkhead per webhook) |
| SES / translation provider / importer remote down | Circuit breaker, degraded UI message, queued retry; fallbacks chain |
| S3 presign expiry / partial upload | `files/complete` rejects unfinished; orphan cleanup job removes |
| Clock skew (+-5 min) | JWT leeway bounds, SLA uses DB/server time, webhook timestamp check behaves |
| Region/AZ loss (staging game day) | Restore runbook meets RPO/RTO (ci-cd.md section 12) |
| Client: network flap, tab crash mid-queue, IndexedDB quota, corrupted store | No data loss for queued mutations, store wipe+re-bootstrap, UI usable |
| Poison data | Malformed rich text/JSONB in DB (from old version) renders safe fallback, never crashes list |
| Config publish failure mid-way | Draft/publish atomic: old version remains active |
| Partition missing / job overlap | Alarm, single-flight lock on scheduler jobs |

## 18. CI gating rules (summary; stages in ci-cd.md)

PR blocking (all must be green): lint incl. small-file rule; `go vet`/`staticcheck`/`visibilitylint`; sqlc diff; OpenAPI lint + breaking diff; unit (Go, UI) with `-race`; contract conformance; integration on Postgres; migration lint + N-1 compat; tenancy/visibility matrix on `tiny` + `small` (fast mode: 200 property sequences) ; authz matrix; bundle budget; a11y axe on changed routes; i18n lint; secret/vuln/license scans; coverage gates (section 22); Playwright smoke (5 journeys).
Merge train (blocking before merge to main): full Floci integration + e2e, full matrix (`small`), visual regression, Playwright full on Chromium.
Nightly (blocking next day's release candidate, auto-opens issue and pages owner): `large` perf thresholds, soak, 20k-sequence property tests, timing tests, ZAP, WebKit/Firefox, chaos subset, mutation subset, N-2 IndexedDB migrations, migration rehearsal on `large`.
Pre-release (RC): `xl` perf, full chaos game day checklist, restore drill evidence, N-1 compat suite, SBOM + licence report, pen-test checklist review.
No `skip` without issue link and expiry date (lint `testskiplint` fails after expiry). No `t.Parallel()`-unsafe shared state. No `time.Sleep` in tests (use fake clock/`Eventually` with deadline).

## 19. Flaky-test policy

- Definition: a test that fails then passes on re-run of the same commit.
- Auto-retry: Go none; Playwright 1 retry in CI (trace captured); a test that needed a retry is logged to `flaky-report` (job step output + weekly dashboard).
- Detection: nightly job runs the full suite 5x on `main` with `-shuffle` and different seeds; any inconsistent test is flagged.
- Quarantine: flaky test tagged `//go:build quarantine` / `test.fixme` within 24 h, owner issue opened (label `flaky`, SLA 5 working days), runs in a non-blocking job. A quarantined test unfixed after 10 days: test is deleted or the owner is escalated; quarantine list must be < 1% of tests, else merges to main of that module are paused (throttle signal in `18-parallel-build-plan.md`).
- Security/visibility/authz/tenancy tests cannot be quarantined: fix immediately (release blocker).
- Merge-train green rate target >= 90% (throttle rule). Seeds printed on failure (`SEED=...`) for exact reproduction.
- Root-cause categories tracked: time, order, shared state, network, resource, real bug.

## 20. Test ownership per module

Ownership = the work unit/stream that owns `internal/<module>/` or `src/features/<name>/` also owns its tests and fixtures (`testdata/`). Cross-cutting suites have named owners (Wave 0 sessions F1-F4, then standing owners).

| Suite / module | Owner | Notes |
|---|---|---|
| `internal/tenancy`, `authz`, `visibility`, oracle, RLS tests, matrix generator | Stream 1 + F3 | any change needs F3 owner approval (CODEOWNERS) |
| `internal/issues`, `comments`, relations, drafts, templates | Stream 2 | owns shared `issues` table migrations and seed core |
| `workflow`, `fields`, gates registry | Stream 3 | gates tests incl. atomic retry |
| `comments`, files, rich text converters | Stream 4 | goldens for converters, XSS corpus |
| `views`, filter AST, search | Stream 5 | local-vs-server filter differential, query-plan goldens |
| planning (projects, cycles, releases) | Stream 6 | |
| service desk, SLA, email-in | Stream 7 | DST suite, SES inbound |
| notifications, realtime, sync endpoints | Stream 8 + F26 (sync engine) | SSE, poll, change_log |
| rules, webhooks, git integrations | Stream 9 | loop guard, webhook signature, SSRF |
| importers, export, audit, retention, dashboards | Stream 10 | import idempotency, hidden counts |
| Contract/SDK/mock server | F2 | spectral, oasdiff, SDK drift |
| UI kit, shell, keymap, a11y base, i18n tooling, visual infra | F4 | |
| Seed generator, fixtures | F1/F3 with Stream 2 | versioned; schema changes require seed update in same PR |
| Perf suites, k6 scripts, budgets | Wave 2 perf owner; budgets file `perf/budgets.yaml` reviewed with F4 | |
| Security suites | security owner | |
| CI/infra tests (CDK assertions, snapshot) | F1 | |
CODEOWNERS enforces review for these paths. A module without a named owner cannot enter the merge train.

## 21. Test naming, layout and conventions

- Go: `internal/<module>/<op>_test.go` beside `handler_<op>.go` (small-files rule: test files <= 150 lines; shared helpers in `internal/<module>/testutil`; table data in `testdata/`). Integration tests tagged `//go:build integration`; Floci tests `//go:build floci`; slow `//go:build slow`.
- Names: `Test<Unit>_<Behaviour>` and `TestRULE_<n>_<what>`; subtests via `t.Run`.
- UI: `src/features/<name>/__tests__/*.test.jsx`, e2e `e2e/<feature>/*.spec.js`; test ids via `data-testid` only where role/label queries impossible.
- Each test creates its own workspace (random seeded slug) so tests run in parallel without cleanup; never rely on global rows.
- Fake clock (`clock.Clock` interface) injected everywhere; `time.Now()` banned outside `clock` by lint.
- Logs in tests include `request_id`; failures dump DB state of involved rows.

## 22. Coverage targets

| Area | Line coverage (unit+integration) | Extra |
|---|---|---|
| `authz`, `visibility`, `tenancy`, `sla`, `rules` engine, `idempotency`, `outbox`, converters | >= 90% | branch coverage >= 85%; mutation score >= 70% quarterly |
| Other Go modules | >= 80% | changed lines >= 85% (diff coverage gate) |
| Generated code (`internal/gen`) | excluded | |
| UI sync engine, store, local query | >= 90% | |
| UI features | >= 75% | every UI state (loading/empty/error/forbidden/offline) has a test |
| Operations in OpenAPI | 100% have conformance test | |
| Permission atoms | 100% referenced and allow/deny tested | |
| RULE-n in feature docs | 100% mapped (script `dq rulecov` greps) | |
Coverage never decreases on `main` beyond 0.5% without approval; gate is on diff coverage in PR.

## 23. Definition of done for tests (per work unit)

- [ ] Unit tests for new logic incl. error and boundary paths; fake clock; no sleeps.
- [ ] Each `RULE-n` of the unit has a named test.
- [ ] Contract: operations have `x-permissions`, `x-visibility`, `x-entitlement`, examples; conformance test passes; SDKs regenerated.
- [ ] Authz matrix rows exist (generated) and pass; new atoms registered in addenda.
- [ ] Tenancy/visibility: new queries embed predicate; matrix cells pass for any endpoint exposing tenant data; RLS applies to new tables (`workspace_id`, composite FKs, forced RLS).
- [ ] Events: payload schema test, outbox atomicity test, idempotency test where consumers exist.
- [ ] Migration: expand/contract lint green, N-1 compat green, backfill resumable (if any).
- [ ] Fixtures/seed updated; mocks serve new endpoints; goldens reviewed.
- [ ] UI: all states tested, axe clean, keyboard path tested, pseudo-locale smoke, no hard-coded strings, bundle budget ok, visual baseline added.
- [ ] Performance: query has supporting index; `EXPLAIN` golden added; k6 scenario updated if it is on a budget path.
- [ ] Security: injection/IDOR cases for new inputs; no new egress without SSRF guard.
- [ ] Observability fields present (tested via log assertion).
- [ ] No new flaky/quarantined tests; coverage gates met.

## 24. How AI sessions must write tests with each work unit

1. **Read first**: the feature doc sections 7 (RULE-n) and 11 (test plan), this file sections 5, 6, 23, and `testdata/` of the module.
2. **Test-first for rules**: before implementing, write failing tests named `TestRULE_<n>_...` for each rule in the unit; commit them in the same PR (can be separate commits: `test:` then `feat:`).
3. **Use shared kit only**: `testkit/seed`, `testdb`, `clock`, `oracle`, `httptest` helpers; never invent a second fixture loader. If missing, add it to the kit via a PR owned by F3 (or request in PR description), not inline.
4. **Never weaken tests to pass**: do not delete/skip/loosen assertions, snapshot-update, or raise thresholds without stating the reason in the PR and getting owner approval. Failing leakage/authz tests are treated as product bugs.
5. **Determinism**: seeds fixed; print seed; no real network, real time, random without seed.
6. **Include in PR description** a "Test evidence" block: commands run (`make test-unit test-int test-contract`, or `dq test <module>`), result summary, coverage of changed lines, list of RULE-n -> test names, matrix cells added, any skipped item with justification.
7. **Run locally before pushing**: `dq test <module>` (unit + integration on Postgres container), `dq test --contract`, `dq lint` (small-file rule); UI: `npm run test`, `npm run test:e2e -- <feature>`, `npm run size`.
8. **Respect ownership**: only edit tests in your module; changes to oracle, matrix generator, seed, perf budgets, CI config go through owners.
9. **Adversarial pass**: before finishing, add at least 3 negative/abuse tests (other-tenant ID, hidden item, customer actor, malformed/oversized input, replayed request) for each new endpoint.
10. **Bug fixes** begin with a failing regression test at the lowest layer; PR title references the issue.
11. **Update goldens consciously**: use `-update` only for intended changes and explain diff.
12. **Stop conditions**: if the feature doc is ambiguous on expected behaviour, choose the documented default, write the test for it, and flag `D-<id>-<n>`; do not leave behaviour untested.

## DECISIONS-NEEDED

| ID | Question | Options | Default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-test-1 | Postgres test infra | testcontainers-go / Floci RDS / shared docker compose DB | testcontainers-go with template DBs for DB tests; Floci for AWS-edge tests only | Slower CI or flaky port conflicts; low |
| D-test-2 | Load tool | k6 / vegeta / Gatling | k6 (thresholds as code), vegeta for single-endpoint | Rewriting scripts; low |
| D-test-3 | Coverage gates | strict 90/80/75 as above / looser at start | As above, diff coverage gate 85% | Slows early units if too strict; adjust per module with approval |
| D-test-4 | Timing-leak test blocking in PR | advisory in PR, blocking nightly / blocking in PR | Advisory in PR, blocking nightly (noisy shared runners) | Missed leak window of one day |
| D-test-5 | Visual baselines storage | git LFS / S3 bucket / Playwright cloud | S3 `draqen-ci` bucket with PR report | Repo bloat vs extra infra |
| D-test-6 | `xl` (1M) perf environment | dedicated staging stack on demand / permanent | On-demand stack created by pre-release workflow, destroyed after (cost guardrail) | Cost vs release friction |
| D-test-7 | Cross-browser scope | Chromium only / +WebKit,Firefox nightly smoke | Chromium on PR, WebKit+Firefox nightly smoke | Safari/Firefox regressions found late |
| D-test-8 | Mutation testing | none / quarterly on core packages / every PR | Quarterly on `authz`, `visibility`, `sla` | Weak assertions undetected |
| D-test-9 | Real-AWS test account for things Floci cannot emulate (SES inbound, Function URL streaming) | Floci-only with fallbacks / small dedicated "ci" AWS account | **Small dedicated `ci` account, nightly smoke (Spike patch (Nov 19), S1: chosen; scope in ci-cd.md 17):** authorizer cache TTL and revocation lag, 6 MB payload/body limits, streaming helper and client abort, SES inbound -> S3 -> Lambda, RDS Proxy pinning, CodeDeploy canary and rollback, cron DST and flexible window. Go testcontainers: generic container with an HTTP wait on `/_floci/health` (the Go module is "in progress") | Hidden emulator-vs-AWS drift |
| D-test-10 | Pen test | external yearly / none until launch | External test before launch + yearly; internal checklist per release | Compliance (SOC2 prep) gap |

## 25. Modern web platform tests (audit Nov 19, design-system 6.14)
- **XSS:** one shared hostile corpus (script, event handlers, `javascript:`/`data:` URLs, SVG, mXSS, bidi controls) run against `platform/sanitize` on both paths (Sanitizer API and DOMPurify) in Chromium, Firefox and WebKit, against server email HTML (golden), the diff viewer and provider markdown; lint test that `dangerouslySetInnerHTML` appears only in the sanitise module.
- **IME:** composition tests for every Enter-submitting input (QuickCreate, cell editor, row editor, composer): Enter during composition does not submit; real IME on Firefox/Safari tracked in manual release checks.
- **Text scale:** Playwright at 200 % text zoom and a 24 px root font; no clipped text, no horizontal page scroll; stylelint blocks `font-size` in px.
- **Reduced motion:** `prefers-reduced-motion` emulation: no non-essential transitions, view transitions skipped, toasts pause on hover/focus.
- **Reorder keyboard:** every drag surface can be reordered with the keyboard alone, the live-region message is asserted, focus stays on the moved item.
- **Fallbacks:** run the suite with `startViewTransition`, Popover, Sanitizer API and `moveBefore` forced absent.

## 26. Lessons of Wave 1 batch 5: suites that cannot pass falsely, and Docker hygiene (added Nov 24 2026)

**False passes (the reason lints and test suites needed two independent review rounds).** The recurring defect was a check that stayed green while it checked nothing. Rules for every lint, suite and helper:
- **Fail closed with accounting.** A lint that cannot load, type-check or classify what it was pointed at exits non-zero (2 for a tool error) and reports what it did not analyse; "0 findings" always comes with the counts of packages, files and functions it did analyse (`lockorderlint` prints them). A skipped or unclassifiable item is a finding unless a reviewed allow-list row names it with a reason and an expiry or owner.
- **Behavioural suites.** A security suite attacks real rows: it seeds through the app role in several row shapes (required columns only, every nullable column NULL, every column filled, mixed), expects a specific outcome per position (zero rows or `42501`/`22P02`, never "any error"), checks cursor and row errors, and fails when the seeding itself fails. Structural checks (policy text, FK shape) are secondary. A seed failure, zero tables found or a skipped Docker run is a failure, never a pass.
- **Honest coverage numbers.** Reports count what ran, not what was tried (U29: 91 relations, 87 tenant, 4 exempt, 4 tables fully behaviour-tested, 2 with skipped row shapes, 81 partitions default-denied; the earlier claim of 87 behaviour-clean tables was wrong). Allow-lists carry `approvals` with owner and expiry and are guarded by CODEOWNERS; this is mechanical enforcement, not independent human approval.
- **PR descriptions match the final diff.** The U19 body claimed that frozen signatures were unchanged and that the request path never calls the store; both were false (`Subject.KeyID`, `Delta.Batch`, `UsageRow.Batch` added, `Config.Metrics` required, `guardMW` needs proofs). U55 changed `visibility/temp_join.go` line 73 outside its unit. Every additive edit of merged code is listed in the PR and in the F00 16.2 paragraph.
- **One reviewer plus a second round for security tooling** (lints, test suites, role and policy migrations): batch 5 needed the second round for U14, U19, U29, U55 and U62; the second round found defects the first fix introduced or missed.
- **Reproduce before blaming.** The flaky-test reports of batch 5 (`conn closed`, `unexpected EOF`, `testdb: clone failed`, vanished containers, serial-only passes) did not reproduce once another agent stopped removing containers; no flaky test was recorded on main. Re-check in CI before adding anything to the quarantine list (section 19).

**Docker rules (shared daemon; incident of batch 5).** An agent ran an unfiltered `docker rm` (and `docker ps -q | xargs docker rm -fv`) which removed other agents' database containers, and the leaked anonymous volumes of killed runs (1,017 volumes, 39 GB) filled the owner's disk (the Colima disk was reclaimed with `fstrim`). Rules for tests, scripts and agents:
1. Start every test container with `--rm`, a name that starts with the unit's own prefix (for example `dq-u29f2-`) and a label; remove only containers by that prefix or label, with `docker rm -fv` (the `-v` removes the anonymous volume). Never remove by an id list, never `docker ps -q | xargs`, never `docker rm -f $(docker ps -aq)`.
2. Never run `docker volume prune`, `docker system prune` or `docker container prune` on a shared daemon; remove only volumes of your own containers. Before a long job run `docker system df` and record the disk use before and after.
3. A wrapper (shim) that refuses `rm`, `kill` and `prune` for any name outside the own prefix is acceptable for agents; the `testkit` reaper removes the containers of dead runs, and follow-up U95 (batch 6) adds the removal of their anonymous volumes and the process-id reuse check.
4. `tools/ci/docker-clean.sh` is for CI runners only. The ddl-check of `docs/db` uses a fixed container name and `docker rm -fv`.
5. Every long command (docker, `go test -race ./...`, generators, `git push`, `gh`) has a timeout; a hung dbtest is reported with the container state, not retried silently.

### 26a. Lessons of Wave 1 batch 6 (added Dec 1 2026)
Batch 6 (roles migration and its dependants) produced about 126 finding rows in 9 PRs (8 batch PRs plus the generator flake fix #48) and about 47 Blockers; four PRs needed a second round (U13, U16, U58, U88), U58 a third; no PR passed review without a finding. Rules added to section 26:
1. **Gate against the shared contract.** The scheduler activation gate (U16) listed the privileges it expected on `jobs` and rejected a grant the queue role contract needs (`created_at`, `dispatched_at`), so the two units could not both be green; the fix (#49) made the gate derive from `queue.RoleContract` and added the columns to the contract. Any gate, conformance test or fixture that checks a role, grant or policy reads the one contract that the consuming package exports; a second hand-written list is a defect. A stand-in role or grant in a test (`app.set_context`, grants of the owner) must be deleted when the real migration lands (U88, U13 and U63 each carried one); a fixture that "grants only when absent" logs INTERIM and a role-contract test that is skipped fails CI.
2. **A test must not depend on the calendar.** The usage rule tests passed in November and failed on Dec 1 because they read a fixed period while the code keys on the database's current UTC month (fixed in #50). Tests that touch month, week, day or DST boundaries take the clock from the fake clock or compute the expected period from the same source as the code; add a run with the clock set to the last and the first second of a month.
3. **Never leave a temporary directory inside the tree under test.** A generator test that wrote `internal/gen/permcattmp001` made `flaglint TestRepoClean` flake when another `go` run walked the repository at the same time (#48). Tests use `t.TempDir()` or a build overlay; a lint that sees a path vanish mid-run reruns once and then fails closed.
4. **Mutation scripts are part of the proof.** U63's two scripts (10 mutations: reversed lock orders, publish, descending teams and issues, wrong contract) all fail the suite; the first version passed both reversed orders. U58's 26 unsafe-role mutations (`TestUnsafeExistingRoleStateIsRefused`) and the 12 queue grant mutations of U14 are named tests. Keep the scripts next to the suite (or attach them to the PR) and run them on the rebased tree.
5. **A suite that probes a lock or a grant needs the same role as production.** After U58 `draqen_app` has only SELECT on `workspace_sync`, so U63 probed the sync row through a test definer function; before the rebase it had passed on stand-in grants.
6. **Shared role objects need an owner for every statement.** U13's relay contract and U58 disagreed about who reads outbox envelopes and marks rows; both PRs were individually green. A cross-PR check of the real roles script plus every dependent suite (`roles_conform_test.go` is the shape) runs before the first of them merges.
7. **First failures are reported with the count.** The `flaglint TestRepoClean` flake seen once on #44 and once on #46 was logged with its count instead of being rerun silently; its cause (item 3) was then found and fixed in #48.

**Follow-up lessons (U58 follow-up PR #51, Dec 1 2026, and F00-U29 PR #34, Dec 2 2026; added Dec 3 2026).** Both PRs went through four and five review rounds. Rules added:
8. **Omitted is not pinned.** PostgreSQL treats an omitted USING or WITH CHECK as TRUE. A contract or lint that compares policy expressions never reads NULL as a pin: SELECT, UPDATE and DELETE need a pinned USING, INSERT a pinned WITH CHECK, and a FOR ALL or UPDATE policy without WITH CHECK is checked by its USING. Prove it with omission mutations that are open before the fix and refused after.
9. **A policy for another role is reviewed by role.** A policy `TO draqen_system` or `TO draqen_definer` (for example `USING (true)`) does not test the GUC and must not fail the tenant-policy check; only policies that apply to `draqen_app` must test `app.workspace_id`, and a role-aware check must still fail on an app policy that does not. Do not widen an allow-list to make a suite green.
10. **Every exemption has an owner, a reason, a hard expiry and a removal test, and an event ends it.** The removal test fails the run once the reason no longer holds (a grant appears, a policy appears, a column appears); an expired or stale entry fails the run. An exemption that depends on a future unit names an authoritative marker (a file the unit must create, `internal/platform/ratelimit/.u97-pgstore-landed`), never a similarly named type or SQL string; an unreadable marker fails closed.
11. **Seeding is part of the proof.** A fixture row is verified as owner-visible before an attack on it counts; own-row UPDATE and DELETE controls prove the probes execute; seed failures are never tolerated (a table is seeded through the app role, a named definer function or the owner, and the plan is pinned); a one-row table models only its valid layout. The coverage numbers printed (relations, tenant relations, exemptions, tables attacked, seed attempts and outcomes) come from the run, not from the PR text.
12. **A restrictive policy can hide rows from the role it is meant to narrow.** A restrictive SELECT, UPDATE, DELETE or ALL policy on `outbox` that applies to the system role would make the relay report an empty queue; the pin on the INSERT must be a restrictive policy exactly FOR INSERT. The relay refuses admission (`ErrRoleContract`) instead of stalling silently.
13. **A context setting is a bug guard.** A definer function bound to `app.workspace_id` is exactly as strong as `ws_isolation` of any tenant table (a session can set the setting itself). Test that a forged context returns or writes only that workspace's rows (`TestForgedContextIsNoStrongerThanWsIsolation`) and record the limit in the PR; authenticated tenant binding is a proposal awaiting owner.
14. **A new CI suite has a runtime budget.** The security suite takes about 313 s locally; the `dbtest` job timeout was raised from 30 to 45 minutes and `make test-db` from 20 to 35 minutes in the same PR. Cheap static mutation checks are preferred to full sweeps; keep one end-to-end sweep per mutation class.
15. **An expand migration cannot drop a policy.** `migrationlint` refuses DROP and ALTER POLICY in an expand file, so an obsolete policy (`system_buckets`) stays inert until a contract migration; the suite carries a removal test so it cannot be forgotten.
16. **Partition recovery needs both halves of protection.** A recreated partition needs FORCE RLS with no policy and its parent's grants; a migration that names bootstrap partitions fails closed (42P01) when retention dropped one. The partition job (U67) must do both for every new partition and the U59 lint should assert it.

**Lessons of Wave 1 batch 7 (eight PRs merged Dec 4 2026, main `2893a7b7`; added Dec 4 2026).** Every PR needed 2 to 4 review rounds. Rules added:
17. **Check the combined tree before the first merge.** Eight individually green PRs produced, together, 12 golangci findings, two interactions (a lint rejecting another PR's migration; a new interface without a testkit fake), a helper deleted by one PR and used by a `dbtest` file of another, and test templates whose migration loop ran each statement outside a transaction (so a `SET LOCAL ROLE` had no effect). Build a throwaway branch with all PRs, run the whole gate list on it, and push the fixes to the PR branches.
18. **A lint gate added late must run on every open PR first.** The golangci gate (U100) arrived after the other PRs had been reviewed; the count of the legacy findings was 242, not the 101 estimated. Merge a new gate last and re-count on the final tree.
19. **Container names, labels and the reaper must honour the prefix.** The testkit cluster, the security suite and the visibility harness hard-coded the `dq-testkit-*` names and a reaper of stale containers and ignored `DRAQEN_TEST_CONTAINER_PREFIX` (only `tests/roles` honoured it). Parallel agents therefore reaped each other's containers, and bouncer containers of the U55 helper leaked 27 networks until the daemon ran out of address pools. Rule: every helper takes its name and its reaper label from the prefix, a reaper removes only containers of its own label, and a cleanup test proves it (units U101 and U102, batch 8). **Verification harness finding:** the fresh-clone `make test-db` ran with an overlay that disables the reaper, so the two reaper tests (`TestReaperWithSecondProcessForeignContainerAndVolume`, `TestReaperKeepsLiveOwnerAndRemovesDeadOwner`) failed only because of the overlay; with the reaper kept on under a private label key they passed. Never judge a reaper test on a run that disables the reaper.
20. **Exemption rules, as applied.** An exemption that cannot be removed (the `rate_limit_buckets` seed plan: the app role has no INSERT, so the suite cannot seed it) is turned into a plain reviewed plan with an owner, a reason and a hard expiry (2027-06-30), and the event, the deadline tied to a unit and the inert approval are removed; a hostile test proves that a surviving event row for it fails the run. A pin may be optional only when the recorded migration phase says so (`TestSuiteFollowsTheRecordedContractPhase`).
21. **A model-based lint needs a model check.** The definer lint (U59) is a text scanner; `TestModelMatchesPostgres` compares its model with the real catalogue after the migrations ran. Statement forms the scanner cannot follow are refused (exit 2), never interpreted.
22. **The hosted runner is slow and can stop.** `dbtest` on the hosted runner normally takes 16 to 19 minutes; one run timed out at the 45 minute limit (events 461 s against 41 s locally, queue 831 s against 105 s) and passed on re-run. Re-run once, record the count, merge only with the evidence. On Dec 4 GitHub Actions stopped ("recent account payments have failed or your spending limit needs to be increased"); until the billing is fixed no PR check can run and the local gate list of the merge protocol is the only evidence.

**Lessons of Wave 1 batch 8 (six PRs merged Dec 4 2026, main `2e7bebb5`; one open; added Dec 4 2026).** Every PR needed 2 to 4 review rounds. Rules added:
22. **CI finds what local runs miss.** U102 (#61) passed locally and failed in CI with a `WaitGroup` reuse panic in `dbtest`. Run the suite under `-race` and in CI before calling a cleanup helper done.
23. **Ask for robustness, not evasion.** A reviewer refused once when asked to hunt for ways around a lint. The same task phrased as a robustness review (which inputs does the lint fail to report?) was accepted.
24. **A migration that redefines a function needs a deploy gate.** U85 changes the claim window; the binary that pins the new function body must be released before the migration, and no rollback goes below it. Record the order in the PR and the plan.
25. **A lint loader returns every error it collected.** A loader that returns an error map beside a nil error hides calls behind an incomplete `types.Info` (U103). A fixture with two independent type errors proves both are reported; remaining false negatives (build variants, swallowed redeclarations) are a named follow-up.

## 27. Impact-based selection and the scheduled full run (owner idea of Dec 11 2026)
- A pull request runs only the tests its change can affect; the selection is computed by CI (`tools/ci/impact`), never by per-file flags. A full pipeline runs on `main` twice a day and is report-only (one issue, `Scheduled full pipeline failing`). Rules, post-merge full verification (FULL on push to `main` and merge group), forcing a full run (`ci:full`, `[ci full]`, `workflow_dispatch`) and rollback: `docs/build/CI-IMPACT-AND-SCHEDULED-FULL.md`; author duties: `docs/build/PARALLEL-LANES.md` section 14.
- Consequence for test authors: a test must live in the package it tests and import what it needs, so the import graph selects it; a test that depends on something the graph cannot see (environment, SQL by name, shared testdata, build tags) needs the `ci:full` label when that something changes.
- Dbtest runs as four shards behind the aggregate check `dbtest` (api #169); a skipped suite reports success so required checks stay stable.
