# Wave 1, Batch 6 proposal

Status: **merged** (Nov 25 to Dec 1 2026, `draqen-api` main `a840573`); results, statistics and lessons in `features/DECISIONS-ANSWERED.md` batch 32 and `WAVE1-BATCH7.md`. Text below is the plan as proposed, kept for the record; as built is in `features/F00-platform-kit.md` (unit rows, 2.2) and `data-model/01` 4.5. Two corrections from the reviews: the U79 card row format is finding-scoped (`site:`, `id:`, `count`, `expires`, all mandatory), so section 5 item 37 reads "an acknowledgement is a reviewed row scoped to its finding"; and U88 runs its flush as `draqen_app` per workspace, not as the system role named in its card.
Baseline: draqen-api main `bb3ce00` or later (U00 plus 36 units merged: batches 1 to 4 as in `WAVE1-BATCH5.md`, and batch 5: F00-U81, U76, U62, U55, U19, U14, U77; U29 is NOT merged), draqen-docs synced Nov 24 (batch 30). Neon spike project `draqen-spikes` exists (aws-us-east-2, Postgres 16, branch `spikes`; connection data only in the untracked `LOCAL-PRIVATE.md`).
Source of units: `python3 tools/work-units/build.py` (1,174 units, 1,388.5 session-days, 0 problems; batch 30 added F00-U96 to U99 and resized U58).
Rule (as in batches 2 to 5): every dependency in the unit row is a merged unit. Units whose dependency is free text are not counted as unblocked. Units that need real AWS, CDK or Floci, the F12 spike, the Neon spike arms (S4, S8 H14, the live smoke) and the `after` units are left out.
Theme: **the roles migration first.** U58 closes the largest gap between the test schema and the product: the grants, system-row policies, `app.set_context`, definer inventory and queue role contract that batches 4 and 5 left as test-only or fail-closed. Five of the other seven units run their database tests on the real roles after U58 merges.

## 1. Selection

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U58 Roles, grants and RLS migration (DEC-1; the SQL script of F27-I02) | - | L (proposal, was M) | 2.0 | U05, U55 | Merges first among the database units. Closes U81 M01 to M03, U14 B02 (queue role contract, fail closed until then), U62 M02 (EXECUTE on `ops.next_sync_id`), U55 M05 (`app.set_context`), U29 M08 and U80 M06, M07; gates the scheduler start (U16), U29 and U97 |
| F00-U95 testkit hardening | - | S | 0.5 | U07, U80 | The queue-ack flake, the reaper (pid reuse, anonymous volumes of killed runs) and the container rules of the Docker incident; merges before the database units so their runs are cheaper and safer |
| F00-U13 Relay, consumer runtime, inbox | - | M | 1.0 | U12, U14 | U14 is merged; opens U15 and U23; runs as the system role, so the dbtests rerun on U58 |
| F00-U16 Scheduler | - | S | 0.5 | U05, U14 | U14 is merged; the `daily_job_runs` nil-row policy and claim grants come from U58 (U81 M02 hard gate) |
| F00-U63 Lock-order concurrency test | - | M | 1.0 | U62 | U62 is merged; the app-role EXECUTE test of U62 M02 needs U58; the test must prove it detects a deadlock |
| F00-U88 Usage and entitlement database adapters (and the U18 database suite) | - | M | 1.0 | U18, U81, U80 | U81 is merged; replaces the in-memory sinks with Postgres, with batch-id dedupe; the U18 database suite (U81 M05) lives here; U19 and U20 read through it |
| F00-U79 Allow-list burn-down | - | S | 0.5 | U25, U05, U72, U73 | U55 is merged, so the `db/open.go` edit no longer collides; allow baseline 4 toward 1 |
| F00-U87 Idempotency boot checks | - | S | 0.5 | U17, U08 | No owner question beyond the recommendation (boot fails); fill-in with a negative fixture per check |

Total: 8 units, 7.0 session-days (U58 2.0; U13, U63, U88 1.0 each; U16, U95, U79, U87 0.5 each). One L (U58) sets the elapsed time. Sizes: one L, three M, four S. With U58 kept at M the total is 6.0.

## 2. Held back, with reasons

| Unit | Reason |
|---|---|
| F00-U29 Tenant-isolation suite (PR #34) | 43 failures on the U81 tables; needs reviewed policies or exemptions with owner and expiry (owner decision: decide per table after U58). Rebase, rerun and merge in batch 7 once decided; U57 follows it |
| F00-U96 settings tables, U20 Settings framework (L), U21 config engine | U20 needs `setting_defs` and `settings` (U96, new, batch 7); U21 needs U20 |
| F00-U97 Postgres store for the rate limiter | Needs U58 (system role path) and two owner decisions (bucket key, atomic reservation); batch 7 |
| F00-U98 Neon suites on real roles | Needs U58; batch 7 |
| F00-U99 CI follow-ups (generated code in lints, fixtures for `lockorderlint` and `neonlint`) | Edits the Makefile and lint allow files; batch 7, after the owner reviews the U77 CI as built |
| F00-U59 definer-function lint, U60 two-step claim helper, U61 zero-rows suite | Need U58 (U59, U60) and U57 and U29 (U61). U60 shrinks: U14 as built already loads payloads as `draqen_app` |
| F00-U64 audit sealer, U66 segmented epochs, U68 to U70 | Depend on U58 and U62 or U67; batch 7 |
| F00-U65 per-user cursor, U67 partition job v2 | Their rows name `0008_` and `0010_` migrations; the runner takes timestamp names. Proposal: `20260101000700_user_cursor.sql` and `20260101000800_partition_classes.sql` (U58 takes `...000500`, U96 `...000600`, U85 `...000400`); owner approval of the rename first. U67 reuses `partition_registry` (U80) and FORCE RLS on every partition |
| F00-U15 SQS and Lambda adapters | Needs U13 (this batch) and AWS or Floci emulation |
| F00-U23 bootstrap, U24 binaries, U30 Floci e2e | Need U13 to U16, U19 to U21 and AWS or Floci |
| F00-U57 Visibility oracle suite | After U29 and F04-U36 (hidden-fixture endpoints) |
| F00-U27 Contract and conformance harness (M), U28 Fixtures, seed hooks, mocks (S) | Unblocked; left out for review capacity; first fill-ins after U89 |
| F00-U83 credential `expires_at`, U90 conditional gate, U91 catalogue `setting_gate`, U92 owner flag, U85 inbox claim function, U86 `change_group_id`, U94 detached events hardening | Owner decisions pending (recorded as proposals in the rows); U85 edits `inbox.go` after U13 merges |
| F00-U84 events lints, U89 typed renderer-missing error, U93 `Terms()` over-hide | No owner question; first fill-ins if a worker is free (U89, U93, U84) |
| F00-U43 TenantResolver, U44 db.Router | Control-store schema and multi-company runtime; U44 stays behind the AWS and Neon spikes |
| F27-I02 `migrate` bootstrap action (S), F27-I10, I59, I49 | I02 now depends on U58; I10 overlaps U22; I59 low value without an adapter; I49 needs I47 conformance and AWS |
| F28-U01 contract merge tool, F28-U24, F28-U40, F00-U78 and the contract and mock units of F02 to F25 | As in batch 5 (free-text coupling, contract naming rule O12); F28-U01 runs before U78 |
| Spike arms and spikes | S8 H14, S4, S6, S9, S10 and the live Neon smoke stay out; AWS spikes need the owner's ceiling approval |
| All F01 to F26 and F29 units with free-text dependencies; the 52 `after` units | Their real dependencies are not merged / not counted for the first release |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U58 | `db/migrations/platform/20260101000500_roles_and_grants.sql`, `tests/roles/*_test.go` (dbtest), and the edit of `internal/platform/testkit/sql/template_grants.sql` (U07's file; listed in the PR) |
| F00-U95 | `internal/platform/testkit/{fakes_queue,testdb_reap}.go`, `testdb_parallel_test.go` |
| F00-U13 | `internal/platform/events/{relay,route_table,consumer,inbox,lag}.go` and tests |
| F00-U16 | `internal/platform/scheduler/{register,run,leader,handle,ticks_platform}.go` and tests |
| F00-U63 | `tests/lockorder/{shapes,pairs}_test.go` |
| F00-U88 | `internal/platform/usage/pg_sink.go`, `internal/platform/entitlements/pg_loader.go` and tests (no edit of `iface.go`) |
| F00-U79 | `tools/lint/allow.baseline`, `internal/platform/testkit/cacheboundary.go`, one line each in `internal/platform/db/open.go` and `testkit/fanoutfakes.go` (listed) |
| F00-U87 | `internal/platform/router/boot_idempotency.go` and tests |

No path overlaps. Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go`, `doc.go`, `testkit/fakes*.go` (except the U95 files), `testkit/testdb*.go` (except U95), `internal/platform/db/*` (except U79's line), `internal/platform/queue/*`, `internal/platform/jobs/*`, `internal/platform/ratelimit/*`, `internal/platform/syncid/*`, the merged migrations (`20260101000000` to `20260101000310`), `tools/lint/*`, `Makefile`, `.github/workflows/*`, `go.mod` and `go.sum` (a PR may touch them only for a library the unit strictly needs, named in the PR), `catalogs-snapshot/` (owner syncs it), `contract/*`.
Overlap watch: U58 is the only migration of the batch and the only editor of the testkit grants; U13, U16, U63 and U88 run their `dbtest`s on the testkit grants while they are built and must rerun them after U58 merges (each PR states the head it was rerun on; "NOT DONE on the real roles" until then). `tools/lint/allow.baseline` goes down, never up. U95 and U58 both touch the testkit area but different files; U95 merges first.

## 4. Per-unit cards

Common rules for every implementer (also in the prompt of section 6):
- Repo: <DRAQEN_ROOT>/draqen-api (own worktree, never the main checkout). Docs repo (read only): <DRAQEN_ROOT>/docs.
- Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>`; check `git config user.email` before commit and `git log --format='%ae %ce'` before push.
- One PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`. Do not merge. Touch only the unit's files.
- Conventional commits, files at most 150 lines (`make lint-lines`), `go build ./... && go vet ./... && go test -race ./...`, every lint of `make lint-platform` (the lints now fail closed: exit 2 is a failure of the run, not a pass) and `migrationlint -base origin/main` before opening the PR; no new allow-list row. Rebase on the current main first and run all of them on the rebased tree.
- Evidence first: the PR body lists each acceptance criterion with command and pasted output, plus the self-check of section 5. Unproven means NOT DONE.
- Frozen signatures do not change. If one is wrong, stop and report with the spec text. Additive edits of merged code are listed in the PR body and in the report, and the PR body is rechecked against the final diff before review (self-check 40).
- Docker: section 7 rules. Test containers carry the unit's own prefix (`dq-<unit>-`), `--rm`, removed with `docker rm -fv` by prefix. Never an unfiltered `docker rm`, `docker ps -q | xargs`, `docker volume prune` or `docker system prune`; never `tools/ci/docker-clean.sh`.
- No secrets, company names, account IDs, real domains. The Neon connection data is never written to a file, log or PR.

### F00-U58 Roles, grants and RLS migration (L, 2.0 d)
- Branch `wave1/f00-u58-roles-grants`. Deps U05, U55. Unblocks U59, U60, U64, U66, U68 to U70, U97, U98, F27-I02 and the real-role reruns of U13, U16, U63, U88, U29.
- Acceptance: one migration `20260101000500_roles_and_grants.sql` (name chosen because `...000000` is U06's file; roles are cluster objects, so creation is idempotent and tolerates roles that exist). Roles of data-model 01 4.5: `draqen_app` (NOBYPASSRLS, no DDL), `draqen_worker`, `draqen_system` NOINHERIT with column grants, `draqen_authn`, `draqen_reporting`, `draqen_public`, `draqen_definer`, the NOLOGIN privileged-mode roles (`draqen_bulk_import`, `draqen_security_assign`, `draqen_security_override`, `draqen_support_access`); `pg_roles` has no BYPASSRLS role. Grants matrix per DEC-1 for every table of U80 and U81, with partitions granted like their parent (the testkit rule of U29 M08, now in the real migration). `app.set_context(...)`: validates its arguments (uuid cast, enum check), sets the GUCs transaction-locally and returns the epoch pair (`roles_epoch`, `authz_epoch`) in one round trip (no merged migration creates it today). Definer function inventory: every `SECURITY DEFINER` function has `SET search_path` and `REVOKE ALL ... FROM PUBLIC`, EXECUTE only for its named roles, owner `draqen_definer` (NOLOGIN, no BYPASSRLS); includes `ops.system_job_payload(uuid, text)` and EXECUTE on `ops.next_sync_id` for `draqen_app` (U62 M02). Policies for NULL-workspace system rows: `jobs` (system role SELECT and UPDATE policy), `feature_flags` (recommended: a narrow read-only view or function of instance defaults with tenant precedence, no lint exception; U81 M01), `rate_limit_buckets` and the nil rows of `daily_job_runs` reachable only through a system-role path with no tenant policy (U81 M03; keep the global bucket key). Queue role contract: the migration test calls `queue.CheckRoleContract` on the real roles and fails when it is skipped or off; the 12 grant mutations of U14 are each caught by name. The testkit grants (`template_grants.sql`) are proved by a conformance test: every grant the testkit gives `draqen_app` exists in the migration (testkit grants are a subset), and the testdb app role still refuses privileged membership. `db.AssertRoles` passes on the real roles. Bare-session policy form `nullif(current_setting(.., true), '')` on every tenant table.
- Tests (dbtest, real PostgreSQL 16): role catalogue assertions through `pg_roles`, `pg_auth_members`, `has_*_privilege` and `pg_policies` (never "try and see" for a privilege); a zero-rows check per tenant table as a bare `draqen_app` session; refusal tests as the system role (SELECT payload: 42501; tenant table without context: zero rows); partition parent versus child privilege comparison; each definer function checked for `proconfig` search_path and PUBLIC EXECUTE; mutation tests (add BYPASSRLS, drop a policy, grant PUBLIC EXECUTE, drop FORCE, grant payload to the system role) each make the suite fail; rerun of `go test -tags dbtest` for `queue`, `usage`, `entitlements`, `idempotency`, `events` and the testkit packages on the new grants; `migrationlint -base origin/main`; a second apply is a no-op.
- Risks: this is the highest-risk unit of the wave: a grant that is too wide is a tenant leak that no unit test sees, so list every grant in the PR as a table (role, object, privilege, source rule in 01 4.5 or the RoleContract). Do not use `ALTER DEFAULT PRIVILEGES` to grant to runtime roles (proposal: each later migration carries an explicit grant block checked by `migrationlint`; owner decision recorded). Do not invent a role or privilege the docs do not name. Neon: roles may not be creatable by the migration role there (F27-I71 owns the Neon role script and `deploy/sql/neon_roles.sql` is the test fixture of U55): the migration must work when the roles already exist. Review: independent review plus a second round (security migration).

### F00-U95 testkit hardening (S, 0.5 d)
- Branch `wave1/f00-u95-testkit`. Deps U07, U80. Unblocks cheaper reruns for every database unit.
- Acceptance: as the row (the queue-ack flake waits for the ack, `-race -count=20`; the reaper handles pid reuse with a start-time check and has a test with a second process; `TestParallelClones` asserts distinct row sets; pgvector image hook documented; containers start with `--rm` and are removed with `docker rm -fv`; the reaper removes the anonymous volumes of killed runs). Added by the Docker incident: the reaper and every helper remove only containers carrying the testkit's own label, never by an id list, and never run a prune; a test shows that a foreign container of another prefix survives a reaper run.
- Tests: the reaper test with a second process and a foreign container that must survive; a volume-leak test (kill a test binary mid-run, run the reaper, `docker volume ls -qf dangling=true` shows no volume of its own); `-count=20` on the flake; a Docker-unavailable run that fails with `DRAQEN_TEST_REQUIRE_DOCKER=1` and prints SKIPPED without.
- Risks: the reaper must never remove another agent's container (the incident); label, not name matching alone; the pid-reuse check must not kill a live run.

### F00-U13 Relay, consumer runtime, inbox (M, 1.0 d)
- Branch `wave1/f00-u13-relay-inbox`. Deps U12, U14. Unblocks U15, U23, U85.
- Acceptance: as the row: relay publishes in order per workspace, marks relayed, back-off on failure; crash-after-publish republishes (RULE-11); lag metric and alert event (`system.outbox_lag_alert` after 10 minutes); consumer inbox claim idempotent for one day (the cross-day dedupe is U85); 10k-event replay test; the Postgres adapter publishes `event.dispatch` job rows in the relay's own transaction so publish and mark are atomic (F00 8.9).
- Tests: `dbtest` with the real migrations; kill between publish and mark (two connections); an error injected into each read (nothing published, never "queue empty" or "no lag"); order test with interleaved workspaces; a payload with a marker secret never reaches log, span or metric; role check: the relay uses the narrow system path and never reads a tenant payload as the system role (U14 B02 shape); rerun on U58.
- Risks: the claim must be one statement or one lock plus gate re-check; outbox and `consumer_inbox` partitions must be FORCE RLS (testdb refuses otherwise); `ReviewedStartup` must not return.

### F00-U16 Scheduler (S, 0.5 d)
- Branch `wave1/f00-u16-scheduler`. Deps U05, U14.
- Acceptance: as the row (leader election per tick name, two instances and one runs; idempotency by due time; Lambda `Handle` maps names; `tick-outbox` and `tick-jobs` implemented; per-tick timeout 25 s and a failed tick never blocks others).
- Tests: two-instance test on a real database; a stale leader after a stalled connection does not run twice; tick with an injected error does not stop the next; `neonlint` clean (no session advisory lock: use a transaction-scoped lock or a lease row, because the scheduler may run behind the Neon pooler); the dbtests rerun on U58 (system role on `daily_job_runs`, `jobs`).
- Risks: leader election through a pooler; clock skew (use the injected clock and the database time for due rows); fan-out ticks claim as the system role and re-enter each tenant with a workspace context, never read tenant data as the system role.

### F00-U63 Lock-order concurrency test (M, 1.0 d)
- Branch `wave1/f00-u63-lockorder-test`. Deps U62. Unblocks U64.
- Acceptance: pairs of create, move, bulk status change, comment, access change and publish run concurrently under `lock_timeout = 2s` for 60 s with no deadlock and no timeout; uses `syncid.Class`, `Step`, `Violates` as the contract; the transactions run as the real `draqen_app` role with the EXECUTE grant on `ops.next_sync_id` from U58 (the end-to-end test of U62 M02); a transaction allocating a sync id holds the `workspace_sync` row lock until commit.
- Tests: the suite, plus a self-test that proves it can fail: a variant of one shape that takes the locks in the wrong order must be reported as a deadlock (`40P01`) or a lock timeout (`55P03`) within the run; the report prints how many pair runs and transactions executed (an honest count, zero is a failure); skipped Docker is a failure with `DRAQEN_TEST_REQUIRE_DOCKER=1`.
- Risks: a 60 s concurrent test can pass vacuously when the shapes never overlap: assert overlap (barriers) and the number of lock waits observed in `pg_blocking_pids`; keep wall time bounded and gated for CI (nightly or `dbtest`).

### F00-U88 Usage and entitlement database adapters (M, 1.0 d)
- Branch `wave1/f00-u88-usage-entitlements-pg`. Deps U18, U81, U80. Unblocks U19's real store reads and U20.
- Acceptance: as the row: Postgres `Sink` with a batch id in `Upsert` and database dedupe (an ambiguous commit counts once); crash-durable atomic upsert plus threshold crossing plus outbox in one transaction; exact in-transaction `rule_evaluations`; licence expiry in the snapshot; the 95-key catalogue and rule mappings; the U18 database suite (plan resolution, overrides, counter flush on the real roles; U81 M05) replaces any stand-in; decision on an error channel for `Meter.Used` is taken first (owner; the frozen `Meter` stays unchanged, `UsedChecked` is the narrow consumer interface).
- Tests: `dbtest` on U81's tables with `-race -count=3`; crash between flush and commit; an error injected into each read denies, never zero; two workspaces; UTC hour boundary in a non-UTC session; the grants the flush needs are listed for U58 and verified after it merges.
- Risks: the stand-in schema rule (self-check 34): use the migration only; the flush runs as the system role: no payload or tenant read beyond the aggregate rows.

### F00-U79 Allow-list burn-down (S, 0.5 d)
- Branch `wave1/f00-u79-allow-burndown`. Deps U25, U05, U72, U73.
- Acceptance: as the row: the three `clocklint` rows removed (`uuid.New` in `cacheboundary.go`, `time.Now` in `fanoutfakes.go`, `math/rand/v2` jitter in `db/open.go` behind a clock-package helper); `allow.baseline` drops from 4 toward 1; every lint of `make lint-platform` still exits 0 and the clocklint fixtures still fail on the bad cases.
- Tests: the lint on the tree; a mutation that reintroduces each removed call must fail; the wake-retry jitter test keeps its determinism.
- Risks: one-line edits of merged files with the owners' consent; list them in the PR. The row count must go down.

### F00-U87 Idempotency boot checks (S, 0.5 d)
- Branch `wave1/f00-u87-idempotency-boot`. Deps U17, U08.
- Acceptance: as the row: boot fails when an `Idempotent` route is not covered by `IdempotencyMW` and when an `Idempotent` operation has no mode; a negative fixture for each; recommendation: startup failure.
- Tests: fixtures for both failures and a clean one; boot with the generated route table; a route added to the table without the middleware fails the test.
- Risks: the check reads the generated route table, which is not committed (CI generates it first): the test must fail, not skip, when the table is missing.

## 5. Pre-review self-check (batch 6 version)

What happened in batch 5: all nine PRs (U81, U76, perf lints, U62, U29, U55, U19, U14, U77) had findings: about 130 finding rows in the RESOLUTION tables (U19 32, U55 23, U29 18, U62 17, U14 16, U81 9, U77 9, U76 4, perf lints 4), about 50 of them Blockers; 5 of 9 (U14, U19, U29, U55, U62) needed a second review round, and the second round found defects the first fix introduced or missed (a lint that exited 0 while it analysed nothing; a suite that reported 87 clean tables while the seeds failed; a fix that moved the race). The average stays far above 6, so the list stays and is extended. Items 1 to 36 are unchanged (items 1 to 19 as in `WAVE1-BATCH3.md` section 5, 20 to 28 as in `WAVE1-BATCH4.md`, 29 to 36 as in `WAVE1-BATCH5.md`).

New items, one per recurring defect class of batch 5:
37. **Lints fail closed, with accounting** (PERF-LINTS B02, U62 R2-B03, U55 M11, U77 M01). A load error, type error, unresolved import, missing source directory, zero files scanned or unclassifiable construct is a failure of the run (exit 2) or a finding (exit 1), never a pass; "0 findings" is printed with what was analysed (packages, files, functions, build configurations) and what was not; an acknowledgement is a reviewed allow-list row with reason (empty reason is an error, a stale row is a finding). Test with a broken `GOFLAGS`, a dependency that does not compile, a corrupt export file and a nonexistent package. A tolerated exception (ungenerated import, tag-redeclared names) is named in the README and in the PR.
38. **Suites are behavioural and fail on error paths** (U29 B01 to B03, M05, M07; U55 M06; U77 M03; U14 statistical tests). A suite attacks real rows in several shapes, expects a specific outcome per position, fails when its own seeding fails, checks every cursor and row error, and treats skipped Docker, zero tables or zero iterations as failure. A statistical or sampling test is labelled a smoke test; the proof is a deterministic test that fails when the guard is removed.
39. **Honest coverage numbers** (U29). Report what ran (relations seen, rows attacked, operations executed), separate gaps from passes, and never write "N clean" for N tried. A coverage table in the PR comes from the run, not from a count of files.
40. **The PR description matches the final diff** (U19 "frozen signatures unchanged", U55 `temp_join.go`). After the last commit, diff the PR against main and compare it with the body: every added field, signature, additive edit of merged code and removed file is listed; claims such as "request path never calls the store" are checked by a test or deleted.
41. **Docker rules** (the batch 5 incident). Own prefix and label on every container, `--rm`, `docker rm -fv` by prefix, never an unfiltered `docker rm`, `docker ps -q | xargs`, `docker volume prune` or `docker system prune` on the shared daemon; record `docker system df` before and after; every long command has a timeout.
42. **Reproduce before you fix, and before you blame** (U81, U55 flaky claims). Copy the reviewer's repro onto the unmodified head and show it failing; a "flaky" or "environment" claim needs a rerun log with the count; infrastructure interference (another agent's container removal) is ruled out first.
43. **Mutation kill report for every guard** (U14 group mutants, U62 real-caller mutations, U29 mixed NULL). For each guard list the mutations tried (remove the lock, drop the gate re-check, move the call earlier, drop FORCE, widen a grant) and which test kills each; a mutant that no test kills means the test is not proof.
44. **Role and grant claims are read from the catalogue** (U14 B02, U29 M08, U81 M02). Prove privileges with `pg_roles`, `has_*_privilege`, `pg_policies`, `pg_proc` (`prosecdef`, `proconfig`) and refusal tests as the real role; list every grant in the PR as a table with its source rule; partitions and later migrations are covered; a role-contract test that is skipped fails CI.

Measure again: record findings per PR in the batch 6 merge report. Keep the list while the average is above 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, bb3ce00 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH6.md (your card, sections 4, 5 and 7), features/F00-platform-kit.md (your unit row, 2.2 and 16.2, including the "As built" paragraphs of batches 3 to 5), docs/repo-layout.md, docs/testing-strategy.md (section 26), docs/ci-cd.md ("Wave 1 CI as built"), review/wave1-batch5/MERGE-REPORT.md and the RESOLUTION files of batches 1 to 5 (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly. Do not change a signature; if one is wrong, stop and report with the spec text.
- Files at most 150 lines. Rebase on main, then run go build, go vet, `go test -race -count=3 ./...`, every lint of `make lint-platform` (exit 2 is a failure), migrationlint -base origin/main and `make lint-lines`. No new allow-list row. Use an explicit timeout for each long command.
- Docker: containers named `dq-[unit]-...` with a label, `--rm`, removed with `docker rm -fv` by that prefix only. Never `docker rm` an id list, `docker ps -q | xargs`, `docker volume prune`, `docker system prune`, or tools/ci/docker-clean.sh. Run `docker system df` before and after and report it.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows.
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text. Never write a Neon connection string anywhere.
- Run the SELF-CHECK of section 5 (items 1 to 44) and paste it in the PR body. Write the hostile test of each item first and show it failing without the guard. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main. After your last commit compare the PR body with `git diff origin/main...HEAD` (item 40).
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE; mark skipped docker, database or Neon tests as skipped.
- Report: PR URL, head SHA, files changed, evidence table, self-check, what already existed on main (item 35), open questions for the owner.
```

## 7. Merge protocol and order

Lessons of batch 5 (record, `review/wave1-batch5/MERGE-REPORT.md` and `MERGE-PROGRESS.md`):
1. **One merger agent with `MERGE-PROGRESS.md` as the lock worked again** (nine actions, no concurrent action). Extra commits by the merger were needed for three interactions: U55 x PERF-LINTS (neonlint fixtures lacked `import "strings"` under the fail-closed loader), U14 x U62 (the new `dbtest` build configuration made `[dbtest+eventcat]` unanalysed in `lockorderlint`: an acknowledged row, to be removed by U99) and U77 (relative `DRAQEN_CATALOGS`, `lockorderlint` and `neonlint` into `lint-platform`, `test-db -p 2`). Item 36 (run everything on the rebased tree) stays.
2. **Docker incident.** An agent ran an unfiltered `docker rm` (and `docker ps -q | xargs docker rm -fv`) on the shared daemon: it removed other agents' Postgres containers (the source of the "flaky" reports, none reproduced afterwards) and leaked 1,017 anonymous volumes (39 GB) which filled the owner's disk; the Colima disk was reclaimed with `fstrim`; a hotfix PR for `tools/ci/docker-clean.sh` is in progress. Rules: containers have their own prefix and label, `--rm`, `docker rm -fv` by prefix only; never prune on the shared daemon; the merger uses the prefix `dq-mrg6-` and does not run `tools/ci/docker-clean.sh`; `docker system df` and `df -h` are recorded before and after each merge job; `fstrim` of the Colima disk only on the owner's request.
3. **Timeouts**: every long command (docker, `go test -race ./...`, generators, `git push`, `gh`) has a timeout; a hung dbtest is reported with the container state, not retried silently. The lint tests are slow under load (cachekeylint 187 s, tenantctxlint 170 s, lint package 200 s at load 30): the full `go test -race ./...` needs a 600 s budget.
4. **A first failure is rerun once** and logged with the count; a failure that does not reproduce without outside interference is not recorded as a flaky test.
5. **Generated files are not committed**; the merger runs `make gen-platform check-gen` first. The catalogue snapshot is synced from docs by the owner (`make catalog-sync`); the merger does not touch it.
6. **Merge-time facts to record**: merge SHA, tested tree, exit codes, docker disk before and after, author emails (all noreply; the merge committer is GitHub).

Rules (unchanged): one merger agent per merge job named by the coordinator; no other agent rebases, force-pushes or merges a PR of the batch; `MERGE-PROGRESS.md` is the lock (read before and append after each action, read `git ls-remote` before touching a branch); after each merge fetch and confirm the merge SHA equals the tested tree; after the last merge a fresh clone runs `make catalog-check`, `make gen-platform check-gen`, build, vet, `go test -race ./...`, `make lint-lines`, `make lint-platform`, `make lint-fixtures`, `make test-db` and the eventcat tests.

All PRs rebase onto the current main before merge (force-with-lease). Order:
1. F00-U95 (testkit; small, no schema; makes the following database runs cheaper)
2. F00-U58 (roles migration; every database unit below reruns on it; run the whole dbtest set and the lints after it; record the table of grants)
3. F00-U63 (lock-order test, needs the app-role EXECUTE)
4. F00-U13 (relay and inbox; rerun on U58)
5. F00-U16 (scheduler; rerun on U58)
6. F00-U88 (usage and entitlement adapters; rerun on U58)
7. F00-U79 (allow-list; run every lint on the final tree)
8. F00-U87 (boot checks; last, it reads the generated route table)

## 8. Review protocol, CI, capacity

- Review protocol as batch 5: one independent review per PR (`bedrock-india/global.openai.gpt-6.1-terra`), evidence-first fixes, a **second review round mandatory for U58 (security migration) and U63 (a suite that can pass falsely)** and for any PR whose first round has a Blocker in a lint, suite, role or policy; owner decisions recorded as proposals; coordinator cross-PR check on a throwaway branch (run the lints, the isolation suite U29 as rebased and the role contract on the combined tree). Reviewers receive the Docker rules and run only with their own prefix.
- CI: only the owner or U99 touches CI; open (owner): require the `dbtest` check, the catalogue sync policy, whether `lint-lines` stays beside `smallfiles`.
- Capacity: 8 PRs, review capacity 3 a day (U58 about 2 days with its second round): about 3 review days. Implementation: with 8 workers the longest unit is 2.0 days, elapsed about 2 days; with one worker 7.0 session-days. Add about 1 day of batch overhead: about 4 days in parallel, about 8 days single worker. Batch 5 for comparison: 9.0 days of work, 9 PRs reviewed, about 130 finding rows, one PR (U29) not merged.
- If the owner states less review capacity, drop in this order: U87, U79, U95, U88, U16. Do not drop U58 or U13/U63 together with it (U63 proves U62 and U58 together).
- Wave 1 critical path stays at 22.0 days (16 units, through F20 and F29); batch 6 closes the F00 database gap and opens U15, U23, U59, U60, U64, U66, U85, U97, U98 for batch 7.

## 9. Decisions needed (proposals, nothing is decided without the owner)

1. **Batch size**: approve 8, or drop to 7 (without U87) or 6 (also without U79).
2. **U58 size L** (2.0 days instead of M) and its file name `20260101000500_roles_and_grants.sql`; the split of F27-I02 (SQL script in U58, bootstrap action in F27-I02). Alternative: keep M and drop the definer inventory to U59.
3. **U58 policy choices** (U81 M01 to M03): `feature_flags` NULL-workspace rows via a narrow read-only view or function (recommended) or a tenant policy with a lint exception; `jobs`, `rate_limit_buckets` and the nil `daily_job_runs` rows through the system role only; keep the global `rate_limit_buckets` key (U19 B10 asks for a workspace key: conflict, decide before U97).
4. **Grants of later migrations**: explicit grant block per migration checked by `migrationlint` (recommended) or `ALTER DEFAULT PRIVILEGES` for `draqen_migrate` (the 01 4.5 matrix names it).
5. **U29**: per-table decisions after U58 (reviewed policy or `exempt` with owner and expiry) for the 9 unseedable tenant tables and the 5 instance tables; who signs the approvals records.
6. **Data-model convention D-conv-1**: narrow `migrationlint` `unique (workspace_id, id)` to composite-FK targets (recommended) or add the surrogate `id` to six natural-key tables in 06.
7. **Migration file names** for U65 and U67 (`20260101000700_`, `20260101000800_`), the carried item from batch 4.
8. **Open owner items of batch 5** (all proposals, `features/DECISIONS-ANSWERED.md` batch 30, W1B5-3): U19 B02 and B10 and R2-B01, the oauth application id on `reqctx.Actor` (U09), client plus IP for `/v1/oauth/token`, the 2,500 per hour number; U14 system-job alert stream and RULE-22 wording; U55 M05 and M07, parser dependency, constants policy, endpoint id, PgBouncer provenance; U62 M06 and the lockorderlint acknowledgements (U99); U76 G01 (correct the U82 docs, recommended); the perf-lints PR (#37) tolerated ungenerated-import and redeclared cases; U77 M04 and m02.
9. **Fill-in order** if a worker is free: U89, U93, U84, U28, U27, F28-U01.
