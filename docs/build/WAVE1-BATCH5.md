# Wave 1, Batch 5 proposal

Status: proposal for owner approval. Planning only, no code written.
Baseline: draqen-api main `c7a3bb7` or later (U00 plus 28 units merged: batches 1 to 3 as in `WAVE1-BATCH4.md`, and batch 4: F00-U80, U07, U17, U40, U18, U82, U11, U52), draqen-docs synced Nov 24 (batch 29). Neon spike project `draqen-spikes` exists (aws-us-east-2, Postgres 16, branch `spikes`; connection data only in the untracked `LOCAL-PRIVATE.md`).
Source of units: `python3 tools/work-units/build.py` (1,170 units, 1,385.0 session-days, 0 problems; batch 29 added follow-ups U85 to U95).
Rule (as in batches 2 to 4): every dependency in the unit row is a merged unit. Units whose dependency is free text are not counted as unblocked. Units that need real AWS or CDK, the F12 spike, and the `after` units are left out. Neon: only U55 (pgbouncer and role checks in containers, plus an opt-in smoke against the `spikes` branch) and the Neon arm of spike S8 (H14) are eligible; no production-like Neon work is scheduled.

## 1. Selection

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U81 Platform queue, idempotency, entitlement and limit tables (proposal) | - | M | 1.0 | U06 | The tables of U14, U17, U18, U19. U17 and U18 `dbtest`s still load fixture DDL from `db/ddl/`; this replaces them with the real migration (stand-in schema class). Merges first |
| F00-U14 Queue interface, Postgres adapter, jobs | - | L | 2.0 | U05, U12 | The first L of the F00 chain; unblocks U13 (relay, inbox), U15, U16 and every job. Its `dbtest`s need U81 |
| F00-U19 Rate limit and cost accounting | - | L | 2.0 | U05, U08, U18 | Unblocks U20 and the 429 contract (`mw_ratelimit` and `mw_entitlement` of the router chain); reads usage through U18 |
| F00-U62 Lock-order lint (and `NextSyncID` reconciliation) | - | M | 1.0 | U05 (U80 merged) | `workspace_sync` and `ops.next_sync_id` are on main since U80, so the DEC-2 order can be tested. `NextSyncID` already exists in U12 (`syncid/allocate.go`): scope is the lint, `order.go` and the two-connection test. Unblocks U63, U64 |
| F00-U29 Tenant-isolation and RLS security suite | - | M | 1.0 | U07, U10, U11, U12 | Proves what batches 3 and 4 only unit-tested: every RLS table (including every partition) refuses no-context, cross-tenant and foreign `WITH CHECK`. Fails the build when a tenant table is not covered. Unblocks U30 |
| F00-U55 Neon DB mode specifics | - | M | 1.0 | U05 | `neonlint`, pgbouncer 1.22 container suite, role checks, and an opt-in smoke on the Neon `spikes` branch. Much of the row already exists in U05 (`AssertRoles`, wake retry): the PR first lists what is left |
| F00-U76 Shared registry decoder | - | S | 0.5 | U03, U41 | Planned after U82 in batch 4; U82 is merged, so the three generator mains no longer collide |
| F00-U77 CI wiring for generators and lints | - | S | 0.5 | U25, U41 | The only Makefile and workflow editor of the batch. Adds generate-then-`-check`, `tenantctxlint` and `cachekeylint` with a failing-fixture job (U52 M04), `migrationlint -base origin/main`, `smallfiles` instead of `lint-lines` |

Total: 8 units, 9.0 session-days. Two L (U14, U19, 2.0 days each) set the elapsed time. Sizes: four M (U81, U62, U29, U55), two L (U14, U19), two S (U76, U77).

## 2. Held back, with reasons

| Unit | Reason |
|---|---|
| F00-U13 Relay, consumer, inbox | Needs U14 |
| F00-U15 SQS and Lambda adapters, U16 Scheduler | Need U13 and U14; U15 also needs AWS or Floci emulation |
| F00-U20 Settings framework (L), U21 Config engine | U20 needs the `settings` tables of data-model 03 (not in U81) and is a third L; first candidate for batch 6. U21 needs U14 and U20 |
| F00-U23 Bootstrap and module wiring, U24 binaries | Need U11 to U22 merged (U13 to U16, U19 to U21 still open) |
| F00-U27 Contract and conformance harness (M), U28 Fixtures, seed hooks, mocks (S) | Unblocked (U04, U07). Left out for review capacity: first fill-ins if a worker is free (U28 before U27). U27 reads the contract files that F28-U01 will merge |
| F00-U57 Visibility oracle suite (M) | Unblocked on paper (U05, U56). A real oracle needs hidden-fixture endpoints (F04-U36) and the real security DDL; U11 M05 says the same. Batch 6, after U29 |
| F00-U63 Lock-order concurrency test | Needs U62 |
| F00-U64 Async audit sealer, U66 segmented epochs, U68 to U70 | Depend on U58 (roles and grants), U62 or U67; later |
| F00-U65 Per-user cursor, U67 Partition job v2 | Their rows name `0008_` and `0010_` migrations; the runner takes `<yyyymmddHHMMSS>_name.sql` and `20260101000000` to `20260101000200` are taken (U06, U80, U07). Rename them first (WAVE1-BATCH4 section 9 item 5, still open). U67 must reuse `partition_registry` (owned by U80) and FORCE RLS on every partition it creates |
| F00-U79 Allow-list burn-down | Edits `db/open.go`, which U55 may also touch; after U55 |
| F00-U83 credential `expires_at` | Edits a frozen type; needs the owner's approval (carried decision) |
| F00-U84 events lints, U85 to U95 follow-ups of batch 29 | U85, U86, U90, U92, U94 and U88 wait on owner decisions (recorded as proposals in the F00 rows) or on U81 (U88); U87, U89, U93 and U95 have no owner question and are the first fill-ins (U95 first: the testkit flake and the docker volume leak) |
| F00-U43 TenantResolver, U44 db.Router | Control-store schema and multi-company runtime; U44 stays behind the AWS and Neon spikes |
| F00-U58 to U60, U64, U66, U68 to U70 | U58 (roles and grants) depends on U55 and the owner's roles decision; the rest depend on U58 |
| F27-I02 DB roles migration | Unblocked on paper (SQL only) but gated by spike S4 as before, and its file name `20260101000000_roles.sql` collides with U06's `20260101000000_schema.sql` (duplicate version). Proposal: split the pure SQL role script from the AWS parts and use the next free timestamp; owner decision. It is the prerequisite of U80 M06 and M07 and of every grant that is test-only today |
| F27-I10 Go `obs`, I59 provider imports lint | I10 overlaps the merged U22 (same package); I59 is low value without an adapter (S, fill-in) |
| F28-U01 contract merge tool, F28-U24, F28-U40 and the contract and mock units of F02, F03, F04, F06, F07, F08, F09, F12, F23, F25 | As in batch 4: free-text coupling and the contract naming rule (O12); F28-U01 is still the first fill-in of the contract group and must run before U78 |
| F02-03 `authzcache` snapshot loader, F02-05 seats, F11-01, F26-U28 | Their dependencies are free text (`01` tables, F3 services); the tables they need are not on main |
| F12-U00 collab spike | Excluded by instruction |
| Spike arms | S8 H14 (visibility parity on Neon) is runnable now (U11 merged) as a spike session on the `spikes` branch, not as a PR unit. The S4 Neon arm needs the Lambda (AWS): held |
| All F01 to F26 and F29 units with free-text dependencies | Their real dependencies are not merged |
| The 52 `after` units | Not counted for the first release |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U81 | `db/migrations/platform/20260101000300_platform_runtime.sql` and its tests; the only edit of merged tests is the schema loader of the U17 and U18 `dbtest`s (listed in the PR) |
| F00-U14 | `internal/platform/queue/{queue,message,pg_publish,pg_claim,pg_reaper,pg_group}.go`, `internal/platform/jobs/{enqueue,register,run,complete,kinds}.go` and tests; removal of the replaced stubs in `queue/stubs.go` and `jobs/stubs.go` only |
| F00-U19 | `internal/platform/ratelimit/{limiter,bucket,flush,estimate,headers,overrides}.go`, `internal/platform/router/mw_ratelimit.go`, `mw_entitlement.go` and tests |
| F00-U62 | `internal/platform/syncid/order.go` (and `next.go` only if U12's `allocate.go` lacks something, named in the PR), `tools/lint/lockorderlint/*` |
| F00-U29 | `internal/platform/testkit/security/*_test.go` and its helper files |
| F00-U55 | `internal/platform/db/{neon,neon_roles_test}.go` (new files only; `wake_retry.go` and `txretry.go` only if U05's `retry.go` cannot be extended without edits), `tools/lint/neonlint/*`, `deploy/sql/neon_roles.sql` test fixture |
| F00-U76 | `tools/gen/internal/vocab/*.go`; the `main.go`/`parse.go` import edits of `tools/gen/{eventcat,permcat,registries}` |
| F00-U77 | `draqen-api/Makefile`, `.github/workflows/*` |

No path overlaps. Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go`, `doc.go`, `testkit/fakes*.go`, `testkit/testdb*.go`, `internal/platform/db/*` except U55's new files, `internal/platform/events/*`, `internal/platform/authz/*`, `internal/platform/idempotency/*`, `internal/platform/visibility/*`, `internal/platform/entitlements/*`, `internal/platform/usage/*`, the merged migrations (`20260101000000` to `20260101000200`), `tools/lint/*` except the lints of U55, U62 and the edits of U77, `contract/*`.
Shared hotspots out of every PR except U77: `Makefile`, `.github/workflows/*`, `go.mod` and `go.sum` (a PR may touch them only for a library the unit strictly needs, named in the PR). `tools/lint/allow.baseline` stays at 4: no unit adds an allow-list row.
Overlap watch: U14 and U19 and U29 run their `dbtest`s on U81's tables, so U81 merges first and each of them rebases and reruns before merge; until then they say they are on the proposed DDL and mark that as NOT DONE. U29 covers every table the template database contains, so it must be rerun after U81 and after each later migration (the PR lists the table count it saw). U19's `mw_entitlement.go` and U17's `mw_idempotency.go` are separate files of the router package; U19 must not edit `Chain`. U55 and U79 both touch `db/open.go` (U79 is held for that reason). U77 runs the lints on the final tree, so it merges last.

## 4. Per-unit cards

Common rules for every implementer (also in the prompt of section 6):
- Repo: <DRAQEN_ROOT>/draqen-api (own worktree, never the main checkout). Docs repo (read only): <DRAQEN_ROOT>/docs.
- Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>`; check `git config user.email` before commit and `git log --format='%ae %ce'` before push.
- One PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`. Do not merge. Touch only the unit's files.
- Conventional commits, files at most 150 lines (`make lint-lines`), `go build ./... && go vet ./... && go test -race ./...`, the lints (`smallfiles`, `authzlint`, `visibilitylint`, `rawsqllint`, `clocklint`, `flaglint`, `tenantctxlint`, `cachekeylint`) and `migrationlint -base origin/main` before opening the PR; no new allow-list row. Rebase on the current main first and run all of them on the rebased tree.
- Evidence first: the PR body lists each acceptance criterion with command and pasted output, plus the self-check of section 5. Unproven means NOT DONE.
- Frozen signatures do not change. If one is wrong, stop and report with the spec text. Additive edits of merged code are listed in the PR and in the report.
- Every command that can wait (docker, database, network, generators) runs with a timeout and `docker run --rm` (or `docker rm -fv`) so a killed run leaves no anonymous volume (section 7).
- No secrets, company names, account IDs, real domains. The Neon connection data is never written to a file, log or PR.

### F00-U81 Platform queue, idempotency, entitlement and limit tables (M, 1.0 d)
- Branch `wave1/f00-u81-platform-runtime`. Deps U06 (U80 on main). Unblocks U14, U17 and U18 real-schema tests, U19, U88.
- Acceptance: one expand file `20260101000300_platform_runtime.sql` creates `jobs`, `job_kinds`, `idempotency_keys`, `usage_counters`, `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `feature_flags`, `instance_config`, `plans`, `feature_registry`, `plan_entitlements`, `workspace_plans`, `workspace_entitlement_overrides` and `daily_job_runs` as data-model 06 defines them (NOT `partition_registry`: U80 owns it); `idempotency_keys` has the `applied` column and a bigint `generation`; RLS enabled and forced, `unique (workspace_id, id)` (or the partition-key triple on a partitioned table) and composite FKs; instance tables follow `INST-RO`; each table created partitioned has a DEFAULT partition, a `partition_registry` row, and ENABLE plus FORCE RLS on every partition it creates; `migrationlint -base origin/main` and `migrate.Load` pass; the `dbtest` suites of U17 and U18 pass against it with the fixture loader replaced.
- Tests: schema test comparing the migration with the fixture DDL the two `dbtest`s used (every column of the fixtures exists with the same type and null), RLS refusal for a foreign workspace on each table, lint negative run on a copy with `FORCE` removed, partition children FORCE RLS test.
- Risks: the DDL under `db/ddl/` is a patch set, not an ordered migration; copy only what the runtime needs and keep it expand-only. No grants to `draqen_app` (the roles migration owns them); the testdb grants matrix is test-only. A table in `db/ddl/` that U81 omits must be listed with the owning unit. Stand-in schema class: after this PR no test of U14, U17, U18, U19 may create its own copy of one of these tables.

### F00-U14 Queue interface, Postgres adapter, jobs (L, 2.0 d)
- Branch `wave1/f00-u14-queue-jobs`. Deps U05, U12; tables from U81. Unblocks U13, U15, U16, U21.
- Acceptance: as the row: claim exactly once under 16 concurrent workers (RULE-22: SKIP LOCKED plus state check); `group_key` serialisation; backoff, `dead` transition and DLQ event; `job.*` events when `event_kind`; `Enqueue` rolled back with the caller's tx; priority order; the reaper re-queues expired `locked_until` rows; `ForJob` context (RULE-23: member type `internal`, chain depth plus one, never the original user's member type).
- Tests: real PostgreSQL (`dbtest`) with 16 workers and `-race -count=3`, kill of a worker between claim and complete (two connections), a stale worker's `Complete` after the reaper re-queued the job fails (fence by construction: a token that is never reused), an error injected into each read of the claim query (nothing is claimed, never "queue empty"), payload with a marker secret never reaches log, span or metric, goroutine leak test.
- Risks: the claim must be one statement (no read-then-update gap); a reaper racing a live worker is the U17 B01 shape, so use a fresh random token per claim. Retry counts must survive a crash (state in the row, not in memory). A job payload may hold personal data: allow-list logging only. The queue must not reach for the `draqen_system` pool in a request path.

### F00-U19 Rate limit and cost accounting (L, 2.0 d)
- Branch `wave1/f00-u19-ratelimit`. Deps U05, U08, U18; tables from U81. Unblocks U20 and the 429 contract.
- Acceptance: numbers and headers equal 12 section 8; cost estimate above 10,000 rejected; leaky-bucket math property test; two-instance accuracy bound; the documented fail-open rule (only where the spec says so, with a metric); `api_usage_hourly` rows; plan multipliers; `mw_entitlement.go` denies a route whose entitlement is off (402/403 with `extensions`) and consults limits through U18.
- Tests: table tests with a fake clock, the property test, a two-instance test over the shared store, `-race -count=3 -shuffle=on`, a test that a bucket row of workspace B is invisible to workspace A (key built by `tenantcache.Key`), a failing usage read (`Buffered.UsedChecked` error) denies the limit check, never allows it.
- Risks: U18 B02: the frozen `Meter.Used` returns MaxInt64 on error; U19 must read through a narrow consumer-side interface that `usage.Buffered.UsedChecked` satisfies, not by adding a method to the frozen `Meter` (owner decision pending). Caches (bucket levels, overrides) must not outlive an override change or revocation: name the event and test it. The limiter must not block the request path on a flush; a full buffer drops with a counter. Fail-open is allowed only for the documented store-unavailable case and is itself tested.

### F00-U62 Lock-order lint (and `NextSyncID` reconciliation) (M, 1.0 d)
- Branch `wave1/f00-u62-lockorder`. Deps U05 (U80, U12 on main). Unblocks U63, U64.
- Acceptance: the lint `lockorderlint` rejects, inside one function or one call chain of the same transaction, `syncid.NextSyncID` before `audit.write`, before a `team_counters` or issue-row statement, or an epoch bump after it (`data-model/02` 3.1 table); recognition is by resolved objects (go/types), not by identifier names; `syncid/order.go` holds the ordered statement classes; the PR states that `NextSyncID(ctx, tx, n)` and `MaxRange` already exist in U12 and adds no second one; a test shows `ops.next_sync_id(n)` takes the workspace from the GUC and one id per chunk (U80).
- Tests: positive and negative fixtures with the bypass forms of item 31 (helper function, method value, alias import, closure, goroutine, build tag, a same-named function in another package, interface dispatch refused as unprovable = finding); a mutation script that moves `NextSyncID` earlier in a real caller and expects a finding; two-connection test that a transaction allocating a sync id holds the `workspace_sync` row lock until commit; zero findings on the repo; malformed input does not panic.
- Risks: the lint is a security-adjacent ordering rule, so a call it cannot classify is a finding, not a skip. The Go `MaxRange` (1<<20) versus the SQL limit 100000 (U80 M02) must be settled in the PR text or as a failing test; recommend Go = 100000 and report it as an owner item.

### F00-U29 Tenant-isolation and RLS security suite (M, 1.0 d)
- Branch `wave1/f00-u29-isolation-suite`. Deps U07, U10, U11, U12. Unblocks U30.
- Acceptance: for every table of the template database that has `workspace_id`: no-context statement errors or returns zero rows, cross-tenant read, update and delete affect zero rows, `WITH CHECK` refuses a foreign insert; every partition is checked; an IDOR matrix on a sample module (the U11 fixture tables); an SQL-injection corpus on filter, cursor and sort inputs; the build fails when a tenant table is neither covered nor listed with a reason; the app role of the suite is the real `draqen_app` shape (item 33).
- Tests: the suite itself, plus self-tests: an injected tenant bug (a table created without FORCE, a policy without `WITH CHECK`, a partition without RLS) makes the suite fail; the suite prints the table count it covered and the PR lists it (rerun after U81 and U14).
- Risks: this suite is the proof for the test helpers: it must not use the owner connection to "set up" rows the app role could not create (set up through the real path or through a declared owner step that is re-checked by `OwnerExec`); vacuous passes (skipped docker, zero tables found) fail, not skip.

### F00-U55 Neon DB mode specifics (M, 1.0 d)
- Branch `wave1/f00-u55-neon-mode`. Deps U05. Unblocks nothing in the counted table except U58 later.
- Acceptance: the part of the row not already in U05 (the PR starts with a table: acceptance item, where U05 already satisfies it, what is added): `neonlint` rejects session `SET`, `LISTEN`, a non-xact `pg_advisory_lock` in request-path code and Neon-only SQL in migrations (structural recognition, bypass fixtures); `AssertRoles` rejects `rolbypassrls` and `neon_superuser` for `draqen_app`; wake retry only before the first statement, jittered and counted; a pgbouncer 1.22 container suite (transaction pooling) green; the role fixture `deploy/sql/neon_roles.sql` is exercised by the test (F27-I71 owns the real script).
- Tests: the container suite; an opt-in smoke (`DRAQEN_NEON_SMOKE=1`, branch `spikes` of the spike project, read from the environment only, never a file) that connects as the least-privileged role, runs `set_context` plus one RLS-protected read and the wake-retry path, and is skipped (reported as skipped, not passed) when the variable is absent; it never runs in CI.
- Risks: no production-like Neon work: no migration against a shared branch, no data copied in, no new Neon resources, the smoke uses a throwaway schema and drops it. Connection data must not appear in test output or errors (SQLSTATE only). If U05 already satisfies most of the row, the honest size is S: say so in the PR and the owner may cut it.

### F00-U76 Shared registry decoder (S, 0.5 d)
- Branch `wave1/f00-u76-vocab`. Deps U03, U41.
- Acceptance: the U03 vocabulary and catalogue decoding lives in `tools/gen/internal/vocab`, used by `eventcat`, `permcat` and `registries` (their mains and parsers import it only); an unknown section fails the same way in all three (the divergence test of U41 passes); generated output of the three tools is byte-identical to before (counts 825 events, 438 atoms printed).
- Tests: divergence test, golden byte comparison before and after, `-check` after generation.
- Risks: U82 changed `permcat` (classification and gates); the PR rebases on it and does not change derived security metadata (item 32): the 438 classifications are identical before and after.

### F00-U77 CI wiring for generators and lints (S, 0.5 d)
- Branch `wave1/f00-u77-ci-wiring`. Deps U25, U41.
- Acceptance: CI checks out the docs at a pinned revision, runs `eventcat`, `permcat`, `registries`, `routes` to generate and only then `-check`; the Makefile runs `smallfiles`, `authzlint`, `visibilitylint -require-registry`, `rawsqllint`, `clocklint`, `flaglint`, `tenantctxlint`, `cachekeylint` and `migrationlint -base origin/main`; a CI job runs both U52 lints against bad fixtures and must fail; the `dbtest` job runs `-tags dbtest` with the docker cleanup of section 7.
- Tests: run `make lint` on the final tree; show the fixture job failing when a fixture is made clean (mutation); a fresh clone run.
- Risks: it is the one PR that edits shared files; keep it small and keep the pinned docs revision in one place. The owner reviews it as the CI PR.

## 5. Pre-review self-check (batch 5 version)

What happened in batch 4: independent review found real issues in 8 of 8 PRs, 95 findings (38 Blockers) against 77 (18 Blockers) in 7 PRs in batch 3: 11.9 per PR (U18 17, U80 16, U52 13, U17 12, U11 11, U07 10, U40 9, U82 7). The list of 28 items did not bring the average below 6, so it stays and is extended. About 75 findings were fixed inside the PR with a failing test first; about 20 are owner decisions, docs or cross-PR items, and two interactions appeared only at merge (U07 x U80 FORCE RLS on partitions, U52 x U40 package map). Six new classes recur and are named below.

Items 1 to 19 as in `WAVE1-BATCH3.md` section 5; items 20 to 28 as in `WAVE1-BATCH4.md` section 5 (unchanged).

New items, one per recurring defect class of batch 4:
29. **Fence by construction** (U17 B01, B02, B05; U80 B01; U07 B02). A guarantee that depends on "the caller remembers" becomes a mechanism installed once and always run: a fence in the context that `WithTx` runs first, a pre-commit hook, a database constraint or trigger, FORCE RLS on every relation including every partition. Fencing tokens are unique and never reused; the mark that an effect happened commits with the effect. Test by omitting the caller's step and by stalling the old owner between the steps.
30. **Fail closed on read errors** (U18 B02, B03, B04; U11 B01, B04, M04; U07 B01; U40). A failed read of usage, entitlement, label, source row, role membership or snapshot never yields zero, empty, "no restriction", "queue empty" or a stale value. Inject an error into each read with a fault-injecting fake and expect deny, error or the maximum. NULL is unknown (three-valued): no `COALESCE` that turns it into a permitted value. Negative numbers and out-of-range inputs are refused before use.
31. **Structural, not name-based, lint recognition** (U52 B01 to B07, M01 to M03). Rules identify what they guard by resolved types, objects and the exact module import path (go/types), never by identifier name, prefix, file name or comment. Fixtures: renamed, aliased, dot-imported, embedded and promoted, generic, method value, helper, closure, a same-named type in another package. Each rule has a mutation script that edits guarded code and expects the lint to fail; report kills over total. What the tool cannot prove (interface dispatch) is a finding or is listed as a residual in the README.
32. **Derived security metadata fails closed** (U82 B01, B03, B04, M01; U10 B01 batch 3). Any scope, protected flag, gate, ceiling or tier computed from catalogue text defaults to the most restrictive value; only an explicit reviewed override table lowers it; a missing or inconsistent input aborts generation with file:line. Add invariants with counts ("no security-audited atom is below admin", "instance flag equals scopes include instance", "required gates present"), list each derived field, and say which classifications still await owner review.
33. **Test helpers that can hide tenant bugs** (U07 B01 to B03, M02; U80 x U07 interaction). A helper that connects as owner, grants more than the real role has, creates its own copy of a platform table, skips partitions, swallows errors, prints SQL text with data, or lets a test pass vacuously (skipped, zero tables found) is a tenant-bug hider. Each helper gets a negative test showing it fails when a tenant bug is injected (table without FORCE, policy without `WITH CHECK`, privileged role, partition without RLS). Skipped is reported as skipped, never as passed.
34. **Stand-in schemas** (U12 M02, U17 and U18 fixture DDL from `db/ddl/`, U80). A test that creates its own version of a platform table proves the stand-in, not the product. Use the migrations on main; when a table does not exist yet, say so in the PR, name the unit that delivers it, mark the test NOT DONE for the real schema and rerun after it merges. A stand-in is compared with the migration by a schema-diff test and removed when the real table lands.
35. **Duplicate and reduced surface** (U62 `NextSyncID` already in U12; U55 `AssertRoles` and wake retry already in U05; U80 `partition_registry` owned there, not by U67). Before adding an exported function or table, search main and the merged follow-up rows; the PR starts with a table of what already exists and what is added, and the unit shrinks accordingly. Additive edits of merged files are listed with the owner to accept.
36. **Run everything on the rebased tree** (the two merge-time interactions of batch 4). Before the PR: rebase on the current main, then run build, vet, tests, `make lint-lines`, every lint (including `tenantctxlint` and `cachekeylint`), `migrationlint -base origin/main`, the dbtests, and the generators followed by `-check`. Paste the exit codes. A new migration must pass the testdb checks of U07 on every partition.

Measure again: record findings per PR in the batch 5 merge report. Keep the list while the average is above 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, c7a3bb7 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH5.md (your card, sections 4 and 5), features/F00-platform-kit.md (your unit row, 2.2 and 16.2, including the "As built" paragraphs of batches 3 and 4), docs/repo-layout.md, docs/testing-strategy.md, docs/ci-cd.md, review/wave1-batch4/MERGE-REPORT.md and the RESOLUTION files of batches 1 to 4 (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly. Do not change a signature; if one is wrong, stop and report with the spec text.
- Files at most 150 lines. Rebase on main, then run go build, go vet, `go test -race -count=3 ./...`, every tools/lint command, migrationlint -base origin/main and `make lint-lines`. No new allow-list row. Use an explicit timeout for each long command and `docker run --rm`; leave no container or anonymous volume.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows (only U77).
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text. Never write a Neon connection string anywhere.
- Run the SELF-CHECK of section 5 (items 1 to 36) and paste it in the PR body. Write the hostile test of each item first and show it failing without the guard. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE; mark skipped docker, database or Neon tests as skipped.
- Report: PR URL, head SHA, files changed, evidence table, self-check, what already existed on main (item 35), open questions for the owner.
```

## 7. Merge protocol and order

Lessons of batch 4 (record, `review/wave1-batch4/MERGE-REPORT.md` and `MERGE-PROGRESS.md`): one merger agent with `MERGE-PROGRESS.md` as the lock worked; there was no concurrent action on a PR and the report says who merged what (all eight rebases were textually clean, three interaction fixes were needed). Findings of the merge:
1. **Merge-time interactions** are the cost of reviewing PRs in isolation: U07 x U80 (testdb rejected every partition without FORCE RLS: fixed by a new migration because a merged file cannot be edited) and U52 x U40 (a package-level map). Item 36 moves that check into each PR; the merger still runs the lints after each merge.
2. **Docker disk full**: about 1,100 orphaned anonymous volumes (44 GB) made the colima disk 100 percent full, containers died and dbtests hung. Rules: every test container starts with `--rm` and an explicit `docker rm -fv` in cleanup; before a merge job run `docker system df`, and remove only dangling anonymous volumes (64-hex names) when the disk is above 80 percent; U95 makes the testkit remove the volumes of killed runs. The merger records disk use before and after.
3. **Timeouts**: every long command (docker, `go test -race ./...`, generators, `git push`, `gh`) has a timeout; a hung dbtest is reported with the container state, not retried silently.
4. **Flaky test**: `TestQueueKeepsOtherQueuesAndDeliversLivePublishes` is a real, rare race on main (fixed in U95); a first failure is rerun once and logged with the count.
5. **Generated files are not committed**, so `-check` reports "missing" on a bare checkout; the merger generates first. U77 removes the need.

Rules (unchanged from batch 4): one merger agent per merge job named by the coordinator; no other agent rebases, force-pushes or merges a PR of the batch; `MERGE-PROGRESS.md` is the lock (read before and append after each action, read `git ls-remote` before touching a branch); after each merge fetch and confirm the merge SHA equals the tested tree; after the last merge a fresh clone runs build, vet, `test -race`, `make lint-lines`, all lints, dbtests, generation then `-check`.

All PRs rebase onto the current main before merge (force-with-lease). Order, most depended-on first:
1. F00-U81 (migration only; the dbtests of U14, U19 and U29 need it; also rewires the U17 and U18 loaders)
2. F00-U62 (lint; small, no database dependence beyond U80)
3. F00-U55 (db package; rerun the testdb checks)
4. F00-U14 (queue and jobs; rerun the dbtest on U81)
5. F00-U19 (rate limit; rerun on U81 and with U14 in)
6. F00-U29 (isolation suite; rerun after every migration above and print the table count)
7. F00-U76 (generators; byte-identical output)
8. F00-U77 last (CI and Makefile; run the whole lint set on the final tree)

## 8. Review protocol, CI, capacity

- Review protocol as batch 4: one independent review per PR (`bedrock-india/global.openai.gpt-6.1-terra`), evidence-first fixes, at most one re-review, owner decisions recorded as proposals, coordinator cross-PR check on a throwaway branch (run the lints and the isolation suite on the combined tree).
- CI: only U77 touches CI. Open (owner): the docs checkout pin, `-require-registry`, `migrationlint -base origin/main`, the failing-fixture job.
- Capacity: 8 PRs, review capacity 3 a day (1 to 2 for each L): about 3 review days. Implementation: with 8 workers the longest unit is 2.0 days, elapsed about 2 days; with one worker 9.0 session-days. Add about 1 day of batch overhead: about 4 to 5 calendar days in parallel, about 10 days single worker. Batch 4 for comparison: 8.0 days of work, 8 PRs, 95 findings.
- If the owner states less review capacity, drop in this order: U76, U55 (largely covered by U05), U77 (the owner may do the CI PR alone), U62. Do not drop U81 (gates U14, U19, U29).
- Wave 1 critical path stays at 22.0 days (16 units, through F20 and F29); batch 5 moves the F00 chain (U14, U19, U62, U29) forward and opens U13, U15, U16, U20, U21, U63 for batch 6.

## 9. Decisions needed (proposals, nothing is decided without the owner)

1. **Batch size**. Approve 8, or drop to 7 (without U76) or 6 (also without U55).
2. **U81 as one unit** (carried item 4 of batch 4): approve it, its file name `20260101000300_platform_runtime.sql` (the earlier `...000200` name is taken by the batch 4 partition migration) and the removal of `partition_registry` (U80 owns it). Alternative: U14, U19 and later units each add their own migration.
3. **U19 and the frozen `Meter.Used`** (U18 B02): recommend that U19 reads through a narrow consumer interface satisfied by `usage.Buffered.UsedChecked` now, and that the owner decides before U20 whether to put an error channel on the frozen interface.
4. **U55 scope**: U05 already has `AssertRoles` and wake retry. Approve a smaller U55 (neonlint, pgbouncer suite, opt-in `spikes` smoke), or drop it from the batch. Confirm that no production-like Neon work runs, and that the S8 H14 Neon parity arm runs as a separate spike session on the `spikes` branch.
5. **U62 scope**: `NextSyncID` already exists (U12). Approve U62 as the lint plus the ordering test, and the recommendation Go `MaxRange` = 100000 to match the SQL (U80 M02).
6. **Roles migration** (F27-I02): approve splitting the pure SQL role script from the AWS parts, with a free timestamp (its current name collides with U06's schema file), so U80 M06 and M07 and the test-only grants can be closed; it is the largest gap between the test schema and the product.
7. **Carried open items** (all proposals awaiting owner, `features/DECISIONS-ANSWERED.md` W1B4-2): U80 M01 and M04 to M08, U17 M04 `change_log.change_group_id` and the 5xx-after-commit behaviour, U18 B01, B05, M02, M05 to M07, U82 B02 and the 438 classifications, U11 M02, M03, M05 and the U10 `Terms()` over-hide, U40 M02 to M07, U07 M01 and N01, U52 B08 and M04, the additive `db.TxFence` and `typedkit.ReviewedStartup` (4 rows), and the batch 2 and 3 lists (W1B3-2). U83 (credential `expires_at`) stays held until approved.
8. **Fill-in order** if a worker is free: U95 (testkit flake and docker volume leak), U89, U87, U93, U28, U27, F28-U01.
