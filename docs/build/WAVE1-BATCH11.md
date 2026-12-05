# Wave 1, Batch 11: binaries, contract harness, base migrations, dq CLI (U24, U26, U27, U112 merged; plan for the rest is a proposal)

Status: **U24, U27, U112 and U26 are merged (results in section 6, Dec 6 2026); sections 3 and 4 were the plan (a PROPOSAL, nothing in them is an owner approval).** Heads after the batch: `draqen-api` main `39217e9f`. Nothing in section 3 or 4 is an owner approval. Baseline before the batch: `draqen-api` main `473e66c9` (after #79). After U24: main `b2d90fa8`. Docs main at the start of this sync: `71f251c1`. No work-unit row was changed by this file.

## 1. Results so far

| PR | Unit | Merge | Result |
|---|---|---|---|
| `draqen-api` #80 | licence notices (docs, no unit) | `0026e3b6` | `THIRD-PARTY-NOTICES.md` refreshed from the Dec 5 licence audit; review follow-ups (distribution requirements, counts, UNVERIFIED labels) |
| `draqen-api` #81 | F00-U24 binaries | `b2d90fa8` | `cmd/server`, `cmd/lambda`, `cmd/worker` (`--role=events|jobs`), `cmd/scheduler`, shared start-up code in `cmd/internal/boot`, fakes in `cmd/internal/bootest`; 3 review rounds |

### 1.1 What U24 built (from the PR body)
- Hand-offs of U23 and U15 carried: `bootstrap.NewSSMCache` wraps the SSM client once per cold start; `events.Configure` and `obs.Configure` are called from each `main` (the two `ReviewedStartup` rows of tenantctxlint are removed); `Plan.Build` returns the list of every missing port plus the open items behind them; `QUEUE_MODE=sqs` worker and scheduler fail fast with `ErrRelayPublisher` naming B46-1 unless a `RelayPublisher` is injected (no fence is invented); the scheduler is built with `audit.Ticks` and needs an object store with object_lock and conditional_put; Lambda uses its own Runtime API loop (no aws-lambda-go) with the U15 adapters; `PlatformRoutes` registers `getHealth` and `getVersion`.
- Review findings fixed (rounds 1 and 2): the closing flush gets its own 5 s context after the drain; per-invocation flush for Lambda, worker and scheduler (success, error, panic; a panicking flush is contained); no raw error or panic text to logs or the Runtime API (`boot.Describe`, `SafeError`, `ConfigError`, a short list of fixed sentinels, correlation id in both places); the missing-ports failure is a typed `bootstrap.MissingPortsError` matched with `errors.As`; start failures are posted to `/init/error`; posts to the Runtime API are bounded (10 s, the `/next` long poll is not); a 6 MiB response cap (`APIGWOptions.MaxBody` default 4 MiB, 502 problem; `RunLambda` turns a result over 6 MiB into an invocation error); `_X_AMZN_TRACE_ID` set per invocation and cleared; lazy AWS config loader with one detached 30 s loader and a per-waiter context (success cached, failure not).
- Side effect to note: module failures now log "start failed, details withheld" plus class and correlation id; the module name is no longer printed.
- New dependency: AWS SDK for Go v2, 16 modules, all Apache-2.0, `internal/platform/adapters/awssdk` only (aws-sdk-go-v2 v1.49.0, config, credentials, imds, configsources, endpoints/v2, v4a, accept-encoding, presigned-url, signin, sqs, ssm, sso, ssooidc, sts, smithy-go v1.28.11). Recorded in `DEPENDENCY-LICENCE-AUDIT.md` (compiled in as of `b2d90fa8`).
- Tooling: `tools/ci/zipsize.sh` with self-test, `make check-zip-size`, wired into `build-arm64`, which now builds with `-tags eventcat` and enforces lambda 25 MiB, worker 20 MiB, scheduler 10 MiB (measured about 5.6 MB each). `lockorderlint` step budget raised from 3M to 8M (the walk needs about 4.5M steps): **a tooling change flagged for owner review.**
- Checks run by the author: catalog-check, gen-platform, check-gen, build, vet, lint-lines, lint-platform, lint-fixtures, golangci-lint 2.15.0 (0 issues), `go test -race -shuffle=on -short ./...`, zipsize self-test. dbtests were not run locally (CI is the evidence).

### 1.2 OPEN items of PR #81 (none approved; items 1 to 10 are numbered in the PR body, 11 and 12 are named OPEN in its text)
1. Cold start under 100 ms on arm64 Floci is not measured (an in-process test asserts plan plus build under 100 ms with no dial; the Floci measurement belongs to F00-U30).
2. No Postgres `flags.Source`, no `authz.SnapshotLoader`, no api-profile `LimiterStore`: the real binaries stop at start-up with the list of missing ports until these are injected.
3. B46-1: the SQS fenced publish is missing, so SQS workers and schedulers do not start (`ErrRelayPublisher`).
4. No S3 object-store adapter: the scheduler (audit anchor) does not start without one.
5. No SQS DLQ recorder (`system.dlq_message_received`): the Lambda SQS worker needs `Inputs.OnDead`.
6. The `migrate` profile and custom-resource entrypoint is not in `cmd/lambda`; `MIGRATE_ON_BOOT` is not acted on by `cmd/server`.
7. No module registers events consumers (the App has no consumer registry); the payload spill resolver is not wired; the `tick-jobs` SQS republish dispatcher is not wired (payload contract).
8. `scheduler.New` probes the pool for leader capacity, so the scheduler start dials the database.
9. The FIFO SIEM queue URL must come from `QUEUE_URLS_JSON`.
10. The container events worker runs the outbox relay (`Events.Run`): the author's reading of F00 8.11, to confirm.
11. (Tooling) the `lockorderlint` step budget raise from 3M to 8M needs owner review.
12. (Licence) the audit row for the 16 AWS SDK modules: done in this sync (`DEPENDENCY-LICENCE-AUDIT.md`); ten of the modules are UNVERIFIED against their LICENSE files here.

Count note: the PR body lists ten numbered open items and names two more as OPEN in its text (items 11 and 12 above); the task brief counted 13, probably by splitting item 2 into its three ports. No thirteenth item was invented here. Read the PR body if the exact count matters.

## 2. Verified state of main (`b2d90fa8`) for the candidates

Verified by reading the `draqen-api` tree and `git log` on a shallow clone, and the unit rows in `work-units.csv`. "Merged" means the unit id appears in a merged commit or the planned files exist on main; where file names differ from the row (rows are older than the built code) the evidence is the batch tables in `ROADMAP.md` section 2.

- Binaries exist: `cmd/server`, `cmd/lambda`, `cmd/worker`, `cmd/scheduler`. `cmd/dq/main.go` is a stub (`func main() {}`); `internal/platform/devtool` and `e2e/` do not exist; `perf/` is empty; `docs/runbooks/` does not exist.
- `tools/lint` has smallfiles, authzlint, visibilitylint, rawsqllint, clocklint, flaglint, tenantctxlint, cachekeylint, lockorderlint, neonlint, definerlint, migrationlint, lintkit. All six lints of the U25 row exist (merged in batch 2, `draqen-api` #12).
- No `kin-openapi` and no cobra in `go.mod`.
- `internal/platform/flags` has the service and hashing but no Postgres source; `authz` has the engine but no snapshot loader (the loader is implemented by F02 identity, F00 section 1 table row 01).
- Base migrations: `db/migrations/platform/` holds 17 files up to `20260101000710_config_tables.sql`; the other module folders are empty.

## 3. Candidate table (dependency status, readiness, file ownership, risks)

Files are the row's `paths` (the exact owner of those paths in a wave). "Ready" means every dependency is merged on main and nothing below holds it; it does not mean owner-approved.

### 3.1 Units with a row

| Unit | Dependencies (all verified on main unless stated) | Ready? | File ownership | Risks and held reasons |
|---|---|---|---|---|
| F00-U26 `dq` CLI (M) | U00, U06, U24: merged | Ready on dependencies, with a design caveat | `internal/platform/devtool/{dev,up,seed,gen,lint,explain}.go`, `deploy/compose/dev.yml`, `.air.toml`, `cmd/dq/main.go`, `Makefile` targets (the Makefile already calls `dq gen`, `dq migrate up`, `dq seed`) | `dq dev` must serve `GET /v1/health` in under 60 s, but the real server stops at start-up for the missing ports (open item 2): the unit needs dev-time ports (an in-memory or fake wiring) or those ports first. The row says cobra wrappers live in F28-U17/U19, so U26 should stay standard-library only. `dq up` to Floci needs Docker (shared with the owner: own prefixes only). The real `dq gen --check` is due before 2027-01-31 (allow rows expire): this unit is the natural owner. Owns the Makefile in a wave (no second unit edits it). |
| F00-U27 contract and conformance harness (M) | U00, U04, U07: merged | Ready | `internal/platform/testkit/conformance/{validate,examples,schemathesis}.go`, `.github/workflows` snippets (the row says reference only: no workflow edit) | New dependency `kin-openapi` (not in `go.mod`): needs a licence audit row (expected MIT, UNVERIFIED) and `THIRD-PARTY-NOTICES.md`. **Correction (batch 11 results): F28-U01 is NOT done** (api #82 checked main: no `tools/contract`, no merged `openapi.yaml`); the harness reads any OpenAPI file, so the order caveat did not block it (section 7). The row's accept test depends on the merged contract; 40 contract fragments exist. Schemathesis is an external tool: decide whether it runs in CI (docker) or stays a documented hook. |
| F00-U25 lints (M) | U00, U01: merged | **Already merged** (batch 2, #12) | none | Scope check result: all six lints named in the row exist and `make lint-platform` runs them, including `visibilitylint -require-registry`. Nothing is left except the row wording (docs correction of the unit table, not a code unit). |
| F00-U30 Floci e2e (M) | U00, U15, U24: merged; **U26: not merged** | **Held** | `e2e/platform/{api_lambda,sqs_relay,scheduler_tick,migrate}_test.go`, `deploy/cdk/test/platform.dev-local.json` | Needs `dq up` (U26). The e2e paths need working binaries: open items 2, 3, 4, 5, 6 (SQS fence, S3 adapter, DLQ recorder, migrate entrypoint, Postgres ports) block the sqs_relay, scheduler_tick and migrate tests; only the health path could run earlier. Owns the cold-start measurement (open item 1). Documented Floci gaps stay as skips. |
| F00-U107 SQS ordered-relay fence and consumer inbox (L) | U00, U13, U14, U15, U23, U58, U80: merged | Ready on dependencies; design note first | `internal/platform/events/{relay_fence_pg,relay_ack,inbox_event}.go`, `internal/platform/queue/sqs_fifo.go`; a new migration for `outbox_relay_state` (the row names the table; the migration file is not listed in `paths`: a row correction to confirm) | Counted by the owner (batch 47), design per B46-1. The design note (F00 section 2.2 `platform/events`) must come before code; it changes the contract (position fence, resend with the same FIFO dedupe id, inbox dedupes by event id). Touches `events/` which U13 and U12 own; a role or grant change may be needed (relay system transaction). Unblocks open item 3 and, with U24, SQS worker start-up. |
| F00-U108 integrations, rules, rule runs migrations (M) | U00, U06, U58, U81: merged; **F03:F03-37: not merged** | **Held** (dependency) | `db/migrations/platform/<ts>_integrations_core.sql`, `<ts>_rules_core.sql`, `<ts>_rule_runs.sql` | 14 tables; adds the FK `workflow_gates.gate_type`, so it needs the table from F03-37 first. Partitioned tables (`rule_runs`, `rule_run_actions`, `integration_event_receipts`) and `partition_registry`. Shared files: `db/migrations-order.md`, seed plans (U29 suite), `modules.yaml`: only one migration unit per wave edits them. |
| F00-U109 webhooks and notifications (M) | U108 not merged | **Held** | `<ts>_webhooks.sql`, `<ts>_notifications.sql` | 15 tables, five partitioned. After U108. |
| F00-U110 git, chat, channel routes, retention (M) | U108 not merged | **Held** | `<ts>_git_chat.sql`, `<ts>_retention.sql` | 12 tables. After U108. Differences between data model and DDL become OPEN items of the PR. |
| F00-U111 import, sync, export (M) | U108 not merged | **Held** | `<ts>_import_sync_export.sql` | 15 tables, `sync_log` partitioned. After U108. |
| F00-U112 translation, billing, instance secrets, audit sinks (M) | U00, U06, U58, U81: merged | Ready | `<ts>_translation.sql`, `<ts>_billing_vouchers.sql`, `<ts>_instance_admin_secrets.sql`, `<ts>_audit_sinks_verifications.sql` | 17 tables; no U108 dependency. Shares `db/migrations-order.md` and the seed-plan and hold lists with every other migration unit (merge conflicts, timestamp ordering, `migrationlint`). Row text: model versus DDL differences are OPEN items, not decided. |
| F03-37 workflow, fields and config base migrations (L); F02-48 identity (L); F04-U50 issues (L); F10-U-F10-92 planning (L); F14-U-44 service desk (L) | F00 U06, U58 (and U80 for F04-U50, U105 for F03-37): merged | Ready on dependencies (database-only parts; gate B39-11 met) | `db/migrations/<module>/<ts>_*.sql` | L units, 2 to 5 days each (sizes may understate); each also shares `db/migrations-order.md`; F03-37 gates U108 and has two implicit critical-path edges (F02-17, F29-U11). Not F00 units: listed because they gate U108 to U111. |
| F00-U104 (tenantctxlint build variants, swallowed redeclarations) | none: **no unit row** | PROPOSAL only | `tools/lint/tenantctxlint/*` | Named only in `WAVE1-BATCH8.md` and the Stage 1 review (R-14); a row needs owner approval of the count. |

### 3.2 F00 units still not done on main (not an exhaustive claim: derived from the unit table, the merged-batch tables of `ROADMAP.md` and the files on main)
- Tooling and docs: U26, U27, U28 (held, fixtures), U30, U31 (held, perf), U32 (runbooks: `docs/runbooks` does not exist).
- Multi-tenancy block: U43 (resolver and control store), U44 (db.Router, PoolSet), U45 (placement fence and `set_context` extension), U46 (fleet migration runner), U47 (admission gate), U49 (fan-out), U50 (tenant-table registry generator), U51 (isolation negative suite N1 to N14), U53 (tenant observability), U54 (runbooks). Only the interface stubs (`tenancy`, `fleet/api.go`, `admission/api.go`, `fanout`) and U48 (tenant KMS) are on main.
- Partitions, retention, erasure: U67, U68, U69, U70 (no `partitions`, `erasure` or `audit/payload` code; `partition/doc.go` only), U71 (PG16 apply CI step, `ddl-check.yml` absent), U61 (zero-rows suite), U60 (two-step claim helper; no `db/claim.go`).
- Follow-ups without code on main: U74 (route fragment normalisation), U84 (events lints), U86 (`change_log.change_group_id`), U89, U90, U91, U92, U93, U94, U101.
- Proposed and counted: U107 to U112 (section 3.1).
- Merged and recorded: U00 to U25, U29, U40 to U42, U48, U52, U55 to U59, U62 to U66, U72, U73, U75 to U83, U85, U87, U88, U95 to U100, U102, U103, U105, U24 (this batch). Read with care: the id list in `git log` titles is incomplete for some PRs (merge commits carry the number only), so the doc batch tables are the authority.

### 3.3 Open items that are unit-sized follow-ups (PROPOSALS: no unit row exists; a counted unit row needs the owner's approval of the count)

| Proposal | From open item | Depends on (verified on main) | File ownership (proposed) | Risks |
|---|---|---|---|---|
| Postgres `flags.Source` | 2 | U18, U88, U81 merged | `internal/platform/flags/pg_source.go` (new) plus dbtest | Small (S). Needs an agreed table (entitlements or settings tables). The F00-U88 row covers usage and entitlement adapters only. |
| `authz.SnapshotLoader` over Postgres | 2 | U10, U11, U58, U66 merged; **needs the F02 identity tables (F02-48, not merged)** | F02 owns `identity.SnapshotLoader` (F00 table row 01), not F00 | Held on F02-48 and F02 module code; not a F00 unit. |
| api-profile `LimiterStore` (transaction-only counterpart of `ratelimit.PgStore`) | 2 | U19, U97 merged; B46-7 accepted the transaction-only API queue | `internal/platform/ratelimit/api_store.go` (new) plus test | Small (S); an owner reading is needed on what an API profile may write (no system pool). |
| S3 object-store adapter (object_lock, conditional_put) | 4 | U15 and U24 merged; U64 audit anchor interface merged | `internal/platform/adapters/awssdk/s3.go` (new); adds `service/s3` | New SDK modules: re-run the licence check (probe saw s3 v1.117.1). Needs a Floci or S3 conformance for object_lock (U30). |
| SQS DLQ recorder (`system.dlq_message_received`) | 5 | U15, U24 merged; B46-4 accepted the recorder-failure behaviour | `internal/platform/adapters/sqs_dead.go` or `cmd/internal/boot` wiring plus an event emit | Small (S); needs the events catalogue entry for `system.dlq_message_received` (check it exists in the catalogue snapshot). |
| `migrate` entrypoint (custom resource profile; `MIGRATE_ON_BOOT`) | 6 | U06, U24 merged | `cmd/lambda` profile and `cmd/server` flag | Overlaps U26 (`dq migrate up`) and U30 (`migrate_test`); keep one owner. Medium (M). |
| Events consumer registry (App-level) and payload spill resolver, `tick-jobs` republish dispatcher | 7 | U13, U23, U24 merged | `internal/platform/bootstrap/*` (App) and `cmd/internal/boot`; touches the module registration contract (`modules_register.go`) | Medium (M); changes the module contract, so each feature module depends on the decision; owner review of the contract. |
| Scheduler leader probe without dialling the DB | 8 | U16, U24 merged | `internal/platform/scheduler/*` | Small; arguably intended (leader capacity); may only need a doc correction. |
| Cold-start measurement | 1 | needs U26 and U30 | part of U30 | Belongs to U30. |
| Confirm F00 8.11 reading (events worker runs the relay) | 10 | none | docs only | Owner or docs confirmation, no code. |
| lockorderlint step-budget review | 11 | none | `tools/lint/lockorderlint/*` | Owner review; consider reducing the walk cost instead of raising the budget. |
| F00-U104 | R-14 | U52 merged | `tools/lint/tenantctxlint/*` | See 3.1. |

Each proposal above needs a counted unit row with the owner's approval of the count (batch 47 did this for U107 and the U106 split). Until then they are listed here only. No row was added.

## 4. Proposed wave composition (batch 11, wave 2: U24 done)

Rule used: at most one migration unit per wave (shared `db/migrations-order.md`, seed plans, partition registry); one owner of the `Makefile`; one new third-party dependency review per wave where possible; no overlap in `events/` or `cmd/`.

| Slot | Unit | Why in the wave | Files (disjoint) |
|---|---|---|---|
| 1 | F00-U107 SQS fence (L), design note first | Unblocks open item 3 (SQS workers) and the sqs_relay e2e; owner counted it | `internal/platform/events/*` new files, `internal/platform/queue/sqs_fifo.go`, one migration for `outbox_relay_state` |
| 2 | F00-U26 `dq` CLI | Only Ready unit that unblocks U30 and gives the real `dq gen --check` before the allow rows expire (2027-01-31) | `internal/platform/devtool/*`, `cmd/dq/main.go`, `deploy/compose/dev.yml`, `.air.toml`, `Makefile` |
| 3 | F00-U27 contract harness | Ready; independent of runtime wiring; new dependency `kin-openapi` (licence row with it) | `internal/platform/testkit/conformance/*`, `go.mod`, `THIRD-PARTY-NOTICES.md` |
| 4 | F00-U112 translation, billing, secrets, audit sinks migrations | The only ready migration unit among U108 to U112; starts the base migration line without waiting for F03-37 | `db/migrations/platform/<ts>_translation.sql`, `_billing_vouchers.sql`, `_instance_admin_secrets.sql`, `_audit_sinks_verifications.sql`, `db/migrations-order.md` |
| 5 (optional) | one S proposal if the owner counts it: api-profile `LimiterStore` or Postgres `flags.Source` | Shrinks open item 2 (the three ports that stop the real binaries) | `internal/platform/ratelimit/api_store.go` or `internal/platform/flags/pg_source.go` |

Conflicts to check before launch: `go.mod` and `THIRD-PARTY-NOTICES.md` (slot 3 only), `Makefile` (slot 2 only), `db/migrations-order.md` (slot 4 and slot 1's migration: give slot 1's `outbox_relay_state` file a distinct timestamp and have it merge after slot 4 or before it, not at the same time; the migrationlint timestamp rule applies). Not in the wave: U30 (needs U26 and open items 2 to 6), U108 (needs F03-37), U109 to U111 (need U108), U25 (already merged).

Next wave (proposal): U30 after U26 and the first port follow-ups; F03-37 so that U108 can follow; then U108, then U109 to U111 in parallel only if each takes its own shared-file turn.

## 5. Owner decisions and actions waiting (none answered here)
1. The open items of section 1.2 (especially 2, 3, 4, 6, 7, 10 and 11).
2. Count approval for any follow-up proposal in 3.3 that should become a unit row; the F00-U104 row.
3. Row correction for U107 (migration path missing from `paths`) and the U25 row wording (already merged).
4. External: AWS role trust policy, `GITLEAKS_LICENSE`, `draqen.dev`, `deploy-dev` approvals (still deferred).

## 6. Results of batch 11, wave 2 (Dec 6 2026; all four PRs merged; every open item below is OPEN, none approved)

Heads: `draqen-api` main `39217e9f` (was `b2d90fa8` after #81). Merged after the plan above: #82 F00-U27 (`5b04e4dc`, 5 review rounds), #84 F00-U112 (`d3f2a040`, 4 rounds), #83 F00-U26 (`39217e9f`, 6 rounds). With #81 (3 rounds) that is four units, 18 review rounds. U107 (fence design) did not start. No work-unit row was changed by this section except the edge change of section 8.

| PR | Unit | Merge | Result |
|---|---|---|---|
| #81 | F00-U24 binaries | `b2d90fa8` | section 1 |
| #82 | F00-U27 contract and conformance harness | `5b04e4dc` | section 6.1 |
| #84 | F00-U112 translation, billing, secrets, audit sink base migrations | `d3f2a040` | section 6.2 |
| #83 | F00-U26 `dq` CLI | `39217e9f` | section 6.3 |

### 6.1 F00-U27 contract and conformance harness (#82)
Built `internal/platform/testkit/conformance` (`load`, `examples`, `pick`, `file`, `validate`, `headers`, `run`, `schemathesis`, `doc`). For every operation of a contract document it derives the example request, runs it against a handler (in process or any `Doer`) and validates status, content type, body schema and declared headers with kin-openapi; every 4xx/5xx body against the shared `Problem` schema; header rules (`X-Request-Id`, complete `X-RateLimit-*` groups, numeric `Retry-After` on 429). No network. Only `platform.yaml` has operations (`getHealth`, `getVersion`); a test fails when another fragment gains operations without a conformance run.

**Finding: F28-U01 is NOT done.** On main at `b2d90fa8` and in docs `8c4eeb9`: no `tools/contract`, no merged `openapi.yaml`, no `contract/operations.json`, no CI job that merges, no merged PR for it; `contract/developer-platform.yaml` is a 5-line placeholder; `contract/README.md`, `PASTE-LOG.md` and `SKIP-LIST.md` still list it as pending. The statement in batch 10 ("reported done") and in section 3.1 of this file ("not re-verified") was wrong or unverified and is corrected in this sync (this file, `WAVE1-BATCH10.md`, `HANDOFF.md`, `ROADMAP.md`, `TODO.md`, `DECISION-REGISTER.md`, `OWNER-DECISION-PACK.md`). Consequence: **the UI conditional go (F26-U01 scaffold after U23 merged and F28-U01 done) is not met; the UI stays closed until F28-U01 is merged and the paste check has run.** The harness does not depend on the merge tool (it takes any OpenAPI file or fragment), so U27 was not blocked; the "100% operations covered" gate of testing-strategy section 22 holds only trivially today and needs the paste check (F28-U39) to mean more.

Review rounds changed (round 1): body buffered so the caller's body is never consumed; declared status and required declared headers enforced independently of kin-openapi (HEAD and 3xx no longer skip them); `Problem` validated with JSON Schema 2020; section 8 headers required by default (`StrictHeaders`); example files supply required parameters and bodies; only `getHealth` 503 may skip the `Problem` shape.

OPEN (not approved):
1. **Dependency approval:** kin-openapi v0.153.0 (MIT) plus go-openapi/jsonpointer v0.22.5 (Apache-2.0, NOTICE), go-openapi/swag/jsonname v0.25.5 (Apache-2.0), go.yaml.in/yaml/v4 v4.0.0 (Apache-2.0, libyaml port files MIT, NOTICE). Test builds only (none is in `go list -deps ./cmd/...`). Graph only, not compiled: gorilla/mux v1.8.0 (BSD-3-Clause), go-openapi/testify/v2 v2.4.0 (Apache-2.0). They are in `go.mod` and `THIRD-PARTY-NOTICES.md` already; the owner needs to approve the dependency (`DEPENDENCY-LICENCE-AUDIT.md`).
2. **The platform router chain emits only `X-Request-Id`.** Missing: `X-RateLimit-Requests-Limit/Remaining/Reset`, `X-RateLimit-Complexity-Limit/Remaining/Reset`, `X-Complexity` (seven headers). The platform test runs with the `RequestIDOnly` profile; a second test pins the exact missing list and fails once emission lands (the profile must then be removed).
3. Schemathesis stays a documented hook (`SchemathesisArgs`, pinned seed, four built-in checks), not a CI job; the tool version is unpinned and its flag names are UNVERIFIED. Running it in CI (docker) is undecided.
4. kin-openapi's OpenAPI 3.1 support was exercised on `platform.yaml` only; the other fragments are placeholders.
5. F28-U01 is not done (above): the "merged contract" input is a single file or fragment until it lands.
Non-blocking (PR body): external `$ref`s resolve to local files under the document directory only (URLs and `..` refused, symlinks not resolved); path values escaped once; any declared 2xx accepted for derived cases.

### 6.2 F00-U112 base migrations (#84)
17 tables in four migrations (`20260101000720_translation.sql`, `..730_billing_vouchers.sql`, `..740_instance_admin_secrets.sql`, `..750_audit_sinks_verifications.sql`): glossaries, glossary_entries, translation_providers, translation_settings, translation_cache, translation_usage; vouchers, voucher_redemptions, workspace_discounts, seat_snapshots, billing_events, subscriptions, invoices; managed_secrets, managed_secret_versions; audit_sinks, audit_verifications. Expand only. Tenant tables: ENABLE and FORCE RLS with the DEC-1 `ws_isolation` policy, `UNIQUE (workspace_id, id)`, explicit grants for `draqen_app` only. `vouchers` is an instance table (no RLS, no grant to any role). Companions: testkit grant branches, security suite changes, grant matrix rows, dbtests `tests/roles/base_tables_*`. Review round 1: secret version pointers are bound to their own secret (`(workspace_id, secret_id, id)`, deferrable, tested for both pointers); the three one-statement seed plans got a removal check and a cross-tenant probe.

Deviations from the data model (decided conservatively by the author, not approved):
- `vouchers.code` is `text` with an upper-case CHECK `^[A-Z0-9-]{6,32}$` and UNIQUE, not `citext` (no migration installs the extension); the service must upper-case codes.
- The gin `term_normalized gin_trgm_ops` index of glossary_entries is not created (needs pg_trgm).
- `glossaries.created_by_id` is not created (absent from DDL and extracted schema).
- `vouchers.valid_to` has no default; `seat_snapshots.created_at` and the audit_verifications `rows_checked`, `anchor_mismatch`, `report` get defaults the model does not give; `voucher_value` positive and `free_months` integer checks added.
- The trigger checking `vouchers.plan_keys` against `plans` is not implemented.
- Natural-key tables (translation_settings, translation_cache, translation_usage, seat_snapshots) get a surrogate `id DEFAULT gen_random_uuid()` only for migrationlint's `UNIQUE (workspace_id, id)` (same open question as U81 and U105).
- `glossary_entries -> glossaries` is NO ACTION (the DDL), the model says ON DELETE CASCADE.
- The model's third managed_secrets FK to a table "versions" is a stale duplicate: not created.
- `set_updated_at()` is defined with CREATE OR REPLACE in each U112 file (the 0001 helper is not in this tree); ownership must be coordinated if a canonical helper is added.
- Writers are not defined (billing unit): vouchers, voucher_redemptions, workspace_discounts (definer `billing.redeem_voucher`), subscriptions, invoices, billing_events, seat_snapshots. The app role only reads these; no `draqen_system` grants or policies.
- Managed secret ciphertext (`private_*`) is unreadable by every role here; a consumer that must decrypt (SAML signing) needs a narrowly scoped definer function or system path, not designed in this unit.

Deferred foreign keys (OPEN, the later migration adds each NOT VALID then VALIDATE): OPEN-FK-1 `glossaries.team_id -> teams` and OPEN-FK-3 (`vouchers.created_by_id`, `voucher_redemptions.redeemed_by_id`, `audit_verifications.requested_by_id -> users`) and OPEN-FK-4 (`workspace_id -> workspaces` of the tenant tables) are owned by **F02-48**; OPEN-FK-2 `glossaries.customer_id -> customers` is owned by **F14-U-44**. `translation_settings.workspace_id` has no FK by design (data-model 15.4). To give the FKs a defined order the edge `F00:U112` was added to those two rows (section 8). The 17 tables already appear once in `db/migrations-order.md` (0007 and 0013): no change needed.

### 6.3 F00-U26 `dq` CLI (#83)
Standard library only except `dq migrate`, which links pgx through `internal/platform/migrate`. No new Go modules. Built `internal/platform/devtool` (`gen`, `lint`, `dev`, `up`, `migrate`, `seed`, `explain-authz`; every external effect goes through `Env`, tests use fakes), `deploy/compose/dev.yml` (ports on 127.0.0.1, images pinned, test forbids `latest`), and Makefile targets (`gen-platform`/`check-gen` call `dq`; new `gen`, `dq-lint`, `dev`, `floci`). A small edit in `internal/platform/migrate/cli.go` (`ErrUsage`, operand checks: stray operands are usage errors, exit 2, before any connection). `tools/ci/vacuous-jobs.allow`: the `contract-dq-gen` row is removed (the real `dq gen --check` exists: fails on stale, missing and unexpected generated files, runs with `-mod=readonly`); the `integration-postgres` row (expires 2027-01-31) **remains**.

**Acceptance of the U26 row is NOT fully met** (the PR says so):
- MET: `dq gen --check` fails on drift.
- NOT MET: `dq dev` serving `GET /v1/health` in under 60 s from the **real** server: the real server stops at start-up for three missing ports (`authz.SnapshotLoader`, `flags.Source`, `LimiterStore`). Only `dq dev --stub` (a stub answering `/v1/health`, announced on stderr) is healthy. The stub is an interim that **needs owner acceptance**.
- NOT MET: `dq up` deploying `dev-local` to Floci and passing smoke: `deploy/cdk` has no app (F27); `dq up` starts Floci, builds the zips and exits 3.

Safety found in review (all fixed; the review rounds found each class): `down -v` data loss (Floci volume removal needs the `dq-floci-` prefix and `--volumes`); port exposure (all published ports on loopback, `HTTP_ADDR` must be loopback); inherited `DB_*_DSN` reaching production (`dq dev` ignores and strips them); `host=` parameter bypass, comma-list and fallback hosts (every effective host must be a literal loopback IP or a unix socket; `service`, `passfile`, `hostaddr` refused); `localhost` resolution (rewritten to `127.0.0.1` before anything connects, tested with a hostile resolver); env injection into the default DSN (`net/url`, numeric ports, control characters refused, tested with the real driver and a recording dialer). STAGE guard: `dev`, `up`, `seed`, `explain-authz` and `migrate` other than `up`/`status`/`new` refuse unless STAGE is dev, local, test or unset; `migrate down` and `repair` are refused in production before any connection. Compose project names carry a hash of the path (`dq-dev-<slug>-<hash8>`, `dq-floci-<slug>-<hash8>`), collision tested.

OPEN (none approved):
1. Real server health (three missing ports): acceptance clause not met; `dq dev --stub` interim needs owner acceptance.
2. `dq up` deploy and smoke (no CDK app, F27): not met. Also not done: removing Lambda containers Floci spawns on `--down`; Floci health is "any HTTP answer".
3. `dq seed` and `dq explain-authz` only validate flags and the stage guard; they exit 3 until the U27/U28 generators and a DB-backed authz engine are injected.
4. `dq` links pgx via `dq migrate`; F28-U19 wants "no database import" (conflict).
5. No integration-tagged test: `integration-postgres` stays vacuous; the allow row expires 2027-01-31. A tagged integration test is still needed.
6. The dev DSN uses the owner role for the app pool (no passworded runtime roles yet).
7. `dev.yml` mounts `deploy/sql/draqen_roles.sql` into initdb; verified only by running the script by hand (no compose on the dev machine).
8. Image pins: pgvector `0.8.7-pg16` and mailpit `v1.34.1` are pinned by digest read from Docker Hub; the PostgreSQL 16 minor is whatever that digest carries. The Floci `2.6.0` digest was read from Docker Hub but not pulled or verified in CI. **MinIO and mc tags are UNVERIFIED** (`RELEASE.2025-09-07...`, `RELEASE.2025-08-13...`): minio no longer serves community images anonymously (`manifest inspect` is denied), so the S3 container may not pull; the owner picks a replacement or a mirror. MinIO is AGPL-3.0, used as a separate local container only.

### 6.4 Open items of #81 carried forward, tooling and dependency notes
Items 1 to 12 of section 1.2 stand unchanged (none approved). The `lockorderlint` step budget raise (3M to 8M) and the AWS SDK modules (16, Apache-2.0) are recorded in section 1.1 and `DEPENDENCY-LICENCE-AUDIT.md`. New dependency state: kin-openapi set (test builds only, section 6.1 item 1).

## 7. F28-U01 correction (Dec 6 2026)
Every passage that called F28-U01 done was corrected: `WAVE1-BATCH10.md` (two places), this file (section 3.1 row for U27), and the UI conditional go in `HANDOFF.md`, `ROADMAP.md`, `TODO.md`, `DECISION-REGISTER.md` (UI-GO) and `OWNER-DECISION-PACK.md` now say F28-U01 is NOT done, so the conditional go is not met. The rows of `work-units.csv`, `SKIP-LIST.md` (H6, H15, A6, O11) and the contract README already treated it as pending. Everything gated on it stays gated: U78 spectral baseline, F28-U02 to U39, the contract and mock units of F02 to F25, F28-U40, and the UI. F28-U01 is class 3 (gated by PD-API-1 and SKIP-LIST O11, owner answer B44-4 approved the conventions): it is a candidate code unit again (section 9).

## 8. Edge change inside approved units (assistant-proposed, B47-5)
`F00:U112` added to the dependencies of `F02:F02-48` and `F14:U-44` in `work-units.csv` and in the F02 and F14 feature tables, for the deferred FKs of section 6.2. No row added or removed. Regenerated with `python3 tools/work-units/build.py` and `skiplist.py` from `docs/`: **1,239 units, 0 problems, 1,450.0 session-days (unchanged). The critical path changed: 27.5 days (18 units) to 28.5 days (19 units)**, new chain U00, U06, U81, U112, F14-U-44, F16-U12, F16-U13, F27-I66, F26-U01, F08 chain; at 80 workers the wall clock is 28.5 days (was 27.5); 5, 10, 20 and 40 workers are unchanged (291.0, 146.0, 73.5, 37.5 days). Recorded as B47-5 in `DECISIONS-ANSWERED.md` for owner awareness; the owner may revert it.

## 9. Process lessons and next-wave candidates
Lessons:
- Review loops took 3 to 6 rounds per PR (U24 3, U27 5, U112 4, U26 6).
- Independent mutation probing found test guards that passed falsely (a test that still passes after the code it guards is broken): a green local run is not evidence of a guard.
- A reported sha (`b4d2d5e`) did not exist: always verify the pushed sha with `git ls-remote` against the branch head.
- Security review of dev tooling found whole classes: env and DSN injection, loopback bypass, inherited credentials to production, destructive `down -v`. Apply the same review to any new dev or deploy tool.
- Reading an earlier "reported done" without checking main produced a false statement (F28-U01): verify against the tree, not the report.
- `lockorderlint` step budget raised 3M to 8M (flagged for owner review, section 1.1); AWS SDK modules recorded (section 1.1).

Next-wave candidates (PROPOSALS, none approved):
- F00-U107 SQS fence: design note first (B46-1); unblocks SQS worker and scheduler start-up.
- F00-U30 Floci e2e: after the real-server ports exist (U26 is merged, but `dq up` needs the CDK app and the real binaries need the ports); cold start measurement belongs to it.
- Follow-up units that need the owner's count approval (no row exists): Postgres `flags.Source`, api-profile `LimiterStore`, S3 object-store adapter, SQS DLQ recorder, `migrate` entrypoint, events consumer registry (and spill resolver, `tick-jobs` dispatcher). `authz.SnapshotLoader` belongs to F02 (needs F02-48).
- Owner acceptance needed first: `dq dev --stub` as the interim (section 6.3), the kin-openapi dependency, the `lockorderlint` budget raise.
- F00-U108 held on F03-37; U109 to U111 held on U108.
- F28-U01 contract merge as a prerequisite for the UI, the contract units and U78; F28-U39 paste check afterwards.
- Before 2027-01-31: a tagged integration test so the `integration-postgres` allow row can go.
- Docs corrections still open: U25 row wording; U107 row `paths` lacks the `outbox_relay_state` migration; U26 and U27 rows may need wording that records the stub interim and the F28-U01 finding.
