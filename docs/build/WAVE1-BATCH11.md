# Wave 1, Batch 11: binaries (U24 done), plan for the rest (Dec 5 2026; results so far, plan is a proposal)

Status: **U24 merged; the rest of the batch is a PROPOSAL.** Nothing in section 3 or 4 is an owner approval. Baseline before the batch: `draqen-api` main `473e66c9` (after #79). After U24: main `b2d90fa8`. Docs main at the start of this sync: `71f251c1`. No work-unit row was changed by this file.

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
| F00-U27 contract and conformance harness (M) | U00, U04, U07: merged | Ready | `internal/platform/testkit/conformance/{validate,examples,schemathesis}.go`, `.github/workflows` snippets (the row says reference only: no workflow edit) | New dependency `kin-openapi` (not in `go.mod`): needs a licence audit row (expected MIT, UNVERIFIED) and `THIRD-PARTY-NOTICES.md`. The earlier order caveat against F28-U01 is cleared if F28-U01 is done (reported done in batch 10, not re-verified here). The row's accept test depends on the merged contract; 40 contract fragments exist. Schemathesis is an external tool: decide whether it runs in CI (docker) or stays a documented hook. |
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
