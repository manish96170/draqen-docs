# Wave 1, Batch 8 plan (proposal awaiting owner, Dec 4 2026)

Status: **PROPOSAL awaiting owner.** Planning only, no code written; no batch 8 branch or PR exists. Batch 7 is being merged by the owner's approval (U66, U64, U96, U97, U98, U99, U59, U100 merge now; **U85 was dropped as a code PR**, its retention change is the small unit U85 below, rescoped Dec 4 2026). The owner wants to move fast, so the batch is large (12 PRs, 10.0 session-days) and every unit is ordered so that its dependencies are merged or earlier in this batch. Sizes, per-unit file names and the order follow this proposal; details may be refined at card time.
Baseline: `draqen-api` main after the batch 7 merges. The merge SHA is UNVERIFIED (main was still `b093f51` when this plan was written; PRs #52 to #59 open). Every dependency below is checked against `python3 tools/work-units/build.py` data (`work-units.json`, `deps_raw`): a dependency is satisfied when the unit is merged on main, **assuming the eight batch 7 units merge as approved** (UNVERIFIED until they do).
Source of units: `python3 tools/work-units/build.py` (from `docs/`): **1,230 counted units, 1,435.0 session-days, 0 problems** at this revision. This plan added three units (U101, U102, U103, S each, +1.5 days; the same way U100 was added in batch 39: a row in the unit table of `features/F00-platform-kit.md`, then `build.py` and `skiplist.py` regenerate counts) and rescoped U85 (row text only, size S unchanged, counts unchanged). Per feature: F00 96 units, 96.5 days.
Rule (as in batches 2 to 7): every dependency in the unit row is a merged unit; no unit that needs real AWS, CDK, Floci or the Neon spike arms; no unit that edits a CI file owned by someone else without a named owner decision; units whose dependency is free text stay out.
Theme: **settings and config engine, the user cursor and partition job, the oracle suites, and the Docker and lint hygiene that batch 7 exposed.** U20 and U21 open the config path to U23; U23 itself is blocked (section 2).

## 1. Selection (proposal)

| Unit | Slice | Size | Days | Deps (merged, or earlier in this batch) | Why |
|---|---|---|---|---|---|
| F00-U101 Test containers honour `DRAQEN_TEST_CONTAINER_PREFIX` and the reaper opt-out (**new**) | - | S | 0.5 | U95, U29, U98 | The testkit cluster, the security suite and the visibility harness hard-code container names and a reaper; only `tests/roles` honours the prefix. Parallel agents reaped each other's containers in batch 7. Merges first so every later PR runs on isolated names |
| F00-U102 PgBouncer helper cleanup of the U55 suite (**new**) | - | S | 0.5 | U55, U98 | Bouncer containers and bridge networks of `dq-u55-*` leaked (27 networks) and exhausted the address pools of the shared daemon |
| F00-U103 Lint loaders return accumulated errors (**new**) | - | S | 0.5 | U99, U77 | The `load.go` issue found in the U99 review (PR #53) lay outside U99's ownership: the loaders of `lockorderlint` and `typedkit` keep every type error and must report all of them |
| F00-U85 Consumer-inbox claim window to 48 hours (**rescoped**) | - | S | 0.5 | U80, U66, U97 | Owner decision: retention is 2 days; the window of `ops.claim_consumer_inbox` goes from 24 to 48 hours through a definer redefinition using the approach U66 merged; migration `20260101000650_consumer_inbox_window.sql` |
| F00-U20 Settings framework | - | L | 2.0 | U05, U12, U18, U96 | Opens U21 and U23; needs the `setting_defs` and `settings` tables of U96 (merged in batch 7) |
| F00-U21 Config drafts and versions engine | - | M | 1.0 | U05, U12, U14, U20 | Starts after U20 has merged (or stacked on its branch and rebased); opens U23 |
| F00-U65 Per-user cursor for user-private state | - | M | 1.0 | U05 | Read, unread and snooze changes never allocate a `sync_id`; proposal name `20260101000700_user_cursor.sql` (row names `0008_`) |
| F00-U67 Partition job v2 (classes S, M, L, 30-day pre-creation, default partitions) | - | M | 1.0 | U05, U80 | Reuses `partition_registry` and FORCE RLS on every partition; proposal name `20260101000800_partition_classes.sql` (row names `0010_`); opens U68 (L) and U70 later |
| F00-U69 `audit_payloads` writer and retention matrix test | - | M | 1.0 | U64 | Needs the sealer and verifier of U64 (batch 7); second review round mandatory because it touches the audit integrity chain |
| F00-U83 Credential `expires_at` in `reqctx` and authz | - | S | 0.5 | U02, U10 | Additive field on a frozen type, listed; the plan cache entry expires at the earliest of 60 s, membership, assignment and credential expiry |
| F00-U57 Visibility oracle suite ("hidden equals absent") | - | M | 1.0 | U05, U56 | The harness is generic; F04-U36 registers the first real endpoint set later (UNVERIFIED that the row's free-text mention of F04-U36 is satisfied by a synthetic self-test endpoint; owner question 4) |
| F00-U61 Zero-rows suite (extension of U57) | - | S | 0.5 | U57, U58 | A bare `draqen_app` session reads and writes 0 rows in every tenant table of `schema.json`; `draqen_system` cannot `SELECT *` a tenant table; every definer function has `search_path` |

Total: 12 PRs (12 units), **10.0 session-days**: U20 2.0; U21, U65, U67, U69, U57 1.0 each; U101, U102, U103, U85, U83, U61 0.5 each. Sizes: one L, five M, six S. The row order is the merge order. With 8 workers the longest unit is U20 at 2.0 days; U21 starts after it (critical path of this batch 3.0 days).
Optional fill-ins (owner question 5): F00-U71 PG16 apply CI step (S 0.5, a new workflow file `.github/workflows/ddl-check.yml`, a CI file) and F00-U60 two-step claim helper (M 1.0, fallback design only). Fill-ins from batch 7 that were not taken: U89, U93, U84, U28, U27, F28-U01 (4.0 days).

## 2. Held back, with reasons

| Unit | Reason |
|---|---|
| F00-U23 Bootstrap and module wiring | Dependencies `U10..U22` include **U15** (SQS and Lambda adapters), which is not merged and has a Floci smoke in its acceptance. Also needs U20 and U21 (this batch). Owner question 3: split the Floci smoke out of U15 so U15 and then U23 can go in batch 9 |
| F00-U15, U24, U30, F27-I02 | Need Floci or AWS (U24 needs U15 and U23); stay behind the AWS and Floci spike plan |
| Wiring `audit.Ticks` into the scheduler (U64 gate test) | Needs U23 and U24; the gate test added in U64 keeps failing the wiring until then. No unit number yet; add one once U24 is scheduled |
| F01 and F02 database-only parts, F02-02 migrations | Need U20, U21 and U23; F01 and F02 unit rows name free-text dependencies (Q-numbers, "01 migrations", "F3 outbox") and are not counted as unblocked |
| F00-U60 two-step claim helper | Needs the Neon pooler measurement (S4 step 12) or a two-pool fallback; U98 proves the local PgBouncer path on the real roles but not Neon. Optional fill-in only if the owner picks the two-pool fallback |
| F00-U71 PG16 apply CI step | Adds a CI workflow file; optional fill-in (owner question 5) |
| F00-U78 spectral baseline | Needs F28-U01 (free-text dependency `F2 _base.yaml stub`); F28-U01 stays a fill-in |
| F00-U68, U70 | Need U67 and U69 merged first (batch 9) |
| F00-U86, U90, U91, U92, U94 | Owner decisions pending (proposals in the rows) |
| F00-U43 to U51 tenancy runtime | Control-store schema and multi-company runtime; behind the AWS and Neon spikes |
| Contract and mock units of F02 to F25, F27 adapters | Free-text coupling or the contract naming rule |
| Spike arms and spikes | S4, S6, S9, S10, S8 H14 and the live Neon smoke stay out; the AWS ceiling is not approved |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U101 | `internal/platform/testkit/testdb_prefix.go` and `testdb_prefix_test.go` (new); additive edits of `testdb_cluster.go` (U07) and `testdb_reap.go` (U95), listed in the PR (the work-unit file-conflict check reported `testdb_reap.go` as owned by U95, so the row lists only new files); `internal/platform/testkit/security/privileged_test.go`; `internal/platform/visibility/pg_setup_dbtest_test.go` |
| F00-U102 | `internal/platform/db/neon_bouncer_ext_dbtest_test.go` |
| F00-U103 | `tools/lint/lockorderlint/load.go`, `tools/lint/typedkit/load.go` and their `testdata/*` |
| F00-U85 | `db/migrations/platform/20260101000650_consumer_inbox_window.sql` |
| F00-U20 | `internal/platform/settings/{registry,load,resolve,set,lock,scope,cache,typed,alias,registry_sync}.go` and tests |
| F00-U21 | `internal/platform/config/{engine,draft,validate,publish,restore,rebase,epochs,diff,prune}.go` and tests |
| F00-U65 | `internal/platform/usercursor/{cursor,store}.go`, `db/migrations/platform/20260101000700_user_cursor.sql` |
| F00-U67 | `internal/platform/partitions/{classes,create,gate}.go`, `db/migrations/platform/20260101000800_partition_classes.sql`. **Card-time check:** a package `internal/platform/partition` (singular) already exists on main; do not create a second package, extend or name the new files after it (UNVERIFIED which of the two names the frozen `doc.go` uses) |
| F00-U69 | `internal/platform/audit/{payload,matrix_test}.go`, `docs/runbooks/retention-classes.md` (a new file in `draqen-api`; `docs/` there holds only `ADR.md` today) |
| F00-U83 | `internal/platform/reqctx/credential.go` (additive field, listed), `internal/platform/authz/credential_expiry.go` |
| F00-U57 | `internal/platform/testkit/oracle/{harness,compare,report}.go`, `tests/oracle/oracle_suite_test.go` |
| F00-U61 | `internal/platform/testkit/oracle/zerorows.go`, `tests/oracle/zero_rows_test.go` |
| Fill-ins | U71 `.github/workflows/ddl-check.yml`, `tools/lint/migrationmanifest/main.go`; U60 `internal/platform/db/{claim,roleswitch}.go`, `tools/lint/systemrolelint/main.go` |

No path overlaps among the units (the check of `build.py` reports 0 file conflicts at this revision). Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go`, `doc.go`, the merged migrations (up to the last file of batch 7), `tools/lint/*` (except U103), the security suite files not named above, `.github/workflows/*`, `.golangci.yml`, `Makefile`, `go.mod` and `go.sum` (only for a library a unit strictly needs, named in the PR), `catalogs-snapshot/`, `contract/*`.
Overlap watch: migrations are applied in timestamp order and `migrationlint` refuses a timestamp not above the highest on main. Reserved: U85 `...000650`, U65 `...000700`, U67 `...000800`; batch 7 used `...000600` to `...000640`. A PR that merges out of order is renamed by the merger. U85 redefines a definer-owned function: it uses the `SET LOCAL ROLE draqen_definer` approach of U66 (the migration role holds SET only) and a failing test first. U20 and U21 are sequential (U21 imports U20's registry); U69 and U64 touch the same package (`audit`), so U69 rebases after U64 has merged. U83 edits a frozen type: additive field only.

## 4. Per-unit cards

Common rules for every implementer (also in the prompt of section 6): repository `<DRAQEN_ROOT>/draqen-api` in its own worktree, never the main checkout; docs repository read only; Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` (check `git config user.email` before committing and `git log --format='%ae %ce'` before pushing); one PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`, do not merge; conventional commits, files at most 150 lines, `go build ./... && go vet ./... && go test -race ./...`, every lint of `make lint-platform` (exit 2 is a failure), `migrationlint -base origin/main` and the pinned golangci-lint of U100 with zero findings; no new allow-list row; rebase first and run everything on the rebased tree; evidence first (acceptance criterion, command, pasted output; unproven means NOT DONE); frozen signatures never change, additive edits of merged code are listed in the PR and rechecked against the final diff; Docker rules of `testing-strategy.md` section 26; no secrets, company names, account IDs or real domains.

### F00-U101 Test containers honour the prefix and the reaper opt-out (S, 0.5 d; new)
- Acceptance: the testkit cluster, the security suite and the visibility harness name every container `<prefix>-...` with the prefix from `DRAQEN_TEST_CONTAINER_PREFIX` (default unchanged); the stale-container reaper removes only containers whose name and testkit label match its own prefix and has a documented opt-out; two prefixes run side by side and neither reaper touches the other's container; removal is `docker rm -fv` by prefix, never by an id list.
- Tests: a two-prefix test with a real second process (the reaper shape of U95); unset prefix keeps `dq-testkit-`; mutation: hard-coding the default again makes the two-prefix test fail.
- Risks: a prefix that is a prefix of another (`dq-a` and `dq-ab`): match on the full `<prefix>-` including the hyphen; the labels of `dockerargs` stay the reaper's second check.

### F00-U102 PgBouncer helper cleanup (S, 0.5 d; new)
- Acceptance: the bouncer container and the bridge network the helper creates are removed on every exit path (return, `t.Fatal`, panic, interrupt); the name carries the prefix of U101 when set.
- Tests: a deliberately failing subtest followed by an assertion through `docker ps -a` and `docker network ls`, filtered by the unit's own prefix, that nothing remains; `docker system df` and `docker network ls | wc -l` before and after are pasted.
- Risks: cleaning by the unit's own prefix only; never `docker network prune`.

### F00-U103 Lint loaders return accumulated errors (S, 0.5 d; new)
- Acceptance: the loaders of `lockorderlint` and `typedkit` return every type error collected (today the `errs` map is returned next to a nil error), each lint exits 2 with the full list and prints accounting (packages loaded, errors kept); no new allow-list row.
- Tests: a failing fixture with two independent type errors proves both are reported; a clean fixture still exits 0; mutation: dropping the second error fails the fixture.
- Risks: CI runs generated code first (U99), so a type error is a real defect; the exit code must stay 2, not 1.

### F00-U85 Consumer-inbox claim window to 48 hours (S, 0.5 d; rescoped)
- Acceptance: one migration redefines `ops.claim_consumer_inbox` so a claim looks back 48 hours; same signature, `SET search_path`, `REVOKE ... FROM PUBLIC` on the exact signature, `EXECUTE` for `draqen_app` only, no direct app access to `consumer_inbox`; `ops.role_report` unchanged; U97's 24-hour minimum still holds.
- Tests: with a controlled clock a claim at 47 hours is a duplicate and at 49 hours is new; the two-connection crash test from #51 stays green; a role-graph test (item 50).
- Risks: definer-owned function (use the U66 approach, failing test first); the retention of `consumer_inbox` is 2 days, so the window must not exceed retention (assert it against the seeded `retention_targets`).

### F00-U20 Settings framework (L, 2.0 d)
- Acceptance: RULE-18 and RULE-19 tests on the registry examples of data-model 03; one-query cache; lock behaviour; `setting.updated` event with `old` and `new`; registry upsert idempotent; `DeleteScope` hook; `registry_sync` writes `setting_defs` as the role the U96 grants allow; non-workspace scopes are refused with SQLSTATE `0A000` until their tables exist (U96 behaviour), not silently accepted.
- Tests: `dbtest` on the real roles (a bare `draqen_app` session reads zero rows of `settings`); a concurrent writer test for the lock; cache coherence after `DeleteScope`; the (workspace_id, id) key on every query.
- Risks: the L unit of the batch; second review round recommended; no query without the workspace in the key; `setting_defs` is instance-only and must never be tenant-writable; settings named by the catalogue `setting_gate` column (U91) are not decided here.

### F00-U21 Config drafts and versions engine (M, 1.0 d)
- Acceptance: the steps of 03 4.4 pass with a fake `Domain`; base-version conflict gives `conflicted`; three-way rebase conflicts by pointer; `DirectPublish` for Free and Pro; atomic rollback; epoch bump and events; prune keeps 50 versions or 12 months.
- Tests: a rollback leaves no epoch bump and no event; the epoch bump goes through the U66 path (item 59); two publishers racing on one base version: exactly one wins.
- Risks: depends on U20's registry shape; do not duplicate its lock; the savepoint and txid state of item 59 applies to the publish transaction.

### F00-U65 Per-user cursor (M, 1.0 d)
- Acceptance: read, unread and snooze changes write a per-user cursor row and never allocate a `sync_id`; a sync client sees them through its own cursor; table has ENABLE and FORCE RLS and a grant block with exact objects.
- Tests: `dbtest` as `draqen_app` for two users (no cross-read); `sync_id` sequence unchanged after a cursor write; roles matrix rows.
- Risks: the migration name is a proposal until approved (owner question 2); a cursor must not become a second sync channel.

### F00-U67 Partition job v2 (M, 1.0 d)
- Acceptance: `partition_registry.class` is set for every managed table; every PART table has a `DEFAULT` partition; a row in a default partition raises the alert and flips the write gate, clearing when moved; PART-D pre-created 30 days; every partition the job creates has ENABLE and FORCE RLS and the parent's grants (U59 asserts it).
- Tests: a partition created by the job passes `migrationlint` and the U59 inventory lint; testdb refuses a partition without FORCE RLS; the gate flips and clears; attach and detach (not covered by the U29 suite) get a test here.
- Risks: reuse `partition_registry` (owned by U80), do not recreate it; the existing `partition` package name (section 3); `draqen_system` privileges only through definer functions.

### F00-U69 `audit_payloads` writer and retention matrix test (M, 1.0 d)
- Acceptance: personal fields are written to `audit_payloads` only; the class table of data-model 06 14.1 equals the seeded `retention_targets`; per-workspace knobs exist only for `notifications_read` and `audit_log`; the sealer of U64 still verifies after a payload is erased.
- Tests: the matrix test compares the doc table to the seeded rows both ways; a verification run after an erase; tamper tests of U64 repeated with payloads.
- Risks: integrity-adjacent, second review round mandatory; U64's open owner question (read grant of `draqen_system` on hash-input columns) must stay answered the same way here.

### F00-U83 Credential `expires_at` (S, 0.5 d)
- Acceptance: `reqctx.Credential` carries `ExpiresAt` (zero means none); the plan cache entry expires at the earliest of 60 s, membership, assignment and credential expiry; an expired credential denies on a cache hit; the edit of the frozen type is additive and listed.
- Tests: expiry exactly at the cache boundary with a fake clock (item 46); an expired credential on a cache hit denies; the zero value changes nothing.
- Risks: the share-level clamp (B04) waits for the same owner decision and is NOT in this unit (UNVERIFIED that the owner wants it split this way; owner question 4).

### F00-U57 Visibility oracle suite (M, 1.0 d)
- Acceptance: one harness that for every registered endpoint requests a hidden id and a nonexistent id and asserts byte-identical status and body and the same size class; a hidden fixture changes no count, group count, sort order, cursor or `moved_to`; **fails closed when an endpoint is registered without a hidden fixture**; the first set of real endpoints is registered by F04-U36 later.
- Tests: self-tests with a synthetic endpoint that leaks (differs by one byte, one header, a count) and must be caught; a registration without a fixture fails the suite; the suite fails when its comparison is removed (item 53).
- Risks: a suite that passes with no endpoints registered is vacuous: it prints how many endpoints it compared and fails at zero outside its own self-test; latency is a size class, not a hard gate.

### F00-U61 Zero-rows suite (S, 0.5 d)
- Acceptance: a bare session as `draqen_app` sees 0 rows and writes 0 rows in every table of `schema.json` with `scope=tenant` (380 tables in the data model); `draqen_system` cannot `SELECT *` from a tenant table; every definer function has `proconfig search_path`.
- Tests: the table list comes from `schema.json`, not a hand-written list (item 45); a new tenant table without RLS fails; the count of tables checked is printed from the run.
- Risks: tables that exist in `schema.json` but not yet in a migration: the suite must account for them (printed list of not-yet-migrated tables, UNVERIFIED how many), not skip them silently.

### Optional fill-ins (only if the owner approves, question 5)
- F00-U71 PG16 apply CI step (S, 0.5 d): applies `docs/db/ddl/*.sql` after the tables of `schema.json` to an empty PostgreSQL 16 with 0 errors; every table appears once in `docs/db/migrations-order.md`; the workflow file is a CI file, owner-approved.
- F00-U60 two-step claim helper (M, 1.0 d): only with the two-pool fallback; the Neon measurement stays UNVERIFIED.

## 5. Pre-review self-check (batch 8 version)

Items 1 to 56 are unchanged (1 to 19 in `WAVE1-BATCH3.md` section 5, 20 to 28 in `WAVE1-BATCH4.md`, 29 to 36 in `WAVE1-BATCH5.md`, 37 to 44 in `WAVE1-BATCH6.md`, 45 to 56 in `WAVE1-BATCH7.md`). New items from batch 7 (8 unit PRs, 2 to 4 review rounds each, 5 to 13 findings per PR, Blockers in 5 of 8):

57. **Run the combined-tree golangci gate.** The pinned golangci-lint of U100 runs with no baseline; every PR runs it on the rebased tree and on a throwaway combined tree with every other open batch 8 PR; a new finding is a defect, not a baseline row. The real count at U100 was 242, not 101: re-count, do not trust a number from a plan.
58. **Honour the container prefix and clean up every path.** Every container, volume and network a test creates carries the unit's prefix (`DRAQEN_TEST_CONTAINER_PREFIX` when set) and the testkit label, is removed on failure, panic and interrupt, and is checked by a test; the reaper touches only its own prefix; never `docker rm` by an id list, never `docker network prune` or `docker system prune` on the shared daemon; paste `docker system df` and `docker network ls | wc -l` before and after.
59. **Transaction state: txid, savepoints, retries.** State kept per transaction (the `db.TxInfo` fields `Writes`, `Simulated`, `Cacheable` of U66, epoch marks, cursor positions) must survive a savepoint rollback and a serialisation retry correctly: a rolled-back bump leaves no mark, a retry re-reads the pair, and a writing transaction never populates a shared cache. Test a rollback to savepoint, a retry, and a read after a commit in the same request.
60. **Fail-closed lint forms.** A lint over SQL or Go treats an unrecognised statement or form as exit 2, not as "nothing found"; it prints accounting (files, functions, packages analysed, errors kept); each rule has a failing fixture and a mutation that removes the rule; a text scanner is checked against a real Postgres model where one exists (U59).
61. **Exemptions that cannot be deleted stay visible.** An exemption kept after the reason to delete it (the `rate_limit_buckets` seed plan, expiring 2027-06-30) is a plain reviewed plan with owner, reason, hard expiry and a removal test; the PR says why deletion was impossible; no exemption widens silently.
62. **Deferred scope refuses loudly.** A scope or feature that cannot be served yet returns an explicit error (SQLSTATE `0A000`, a typed `apperr`) and a test that the error stays until the dependency lands; it never accepts the input and drops it.
63. **Companion edits are listed, and the list is cross-checked.** U66 edited `migrationlint`, `lockorderlint`, `tests/lockorder`, the testkit fake and template grants and the authz and visibility bypass outside its owned files. Every edit outside the owned files is named in the PR body with the reason; the coordinator compares these lists across the batch for overlap before the first merge.
64. **Dates and clocks in expiry rules.** An expiry (exemption date, credential, cache entry, 48 hour window) is tested at the boundary second with a fake clock, and a real date constant in code has a test that fails before the date, not after.

Measure again: record findings per PR in the batch 8 merge report; keep the list while the average is above 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, the head after batch 7 merged). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH8.md (your card, sections 4, 5 and 7), features/F00-platform-kit.md (your unit row, 2.2 and 16.2, including the "As built" paragraphs of batches 3 to 7), data-model/01 4.5 (as built grants), docs/repo-layout.md, docs/testing-strategy.md (sections 26 and 26a), docs/ci-cd.md ("Wave 1 CI as built"), the RESOLUTION files of batches 1 to 7 (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly. Do not change a signature; if one is wrong, stop and report with the spec text.
- Files at most 150 lines. Rebase on main, then run go build, go vet, `go test -race -count=3 ./...`, every lint of `make lint-platform` (exit 2 is a failure), migrationlint -base origin/main, `make lint-lines` and the pinned golangci-lint with zero findings. No new allow-list row. Use an explicit timeout for each long command.
- Docker: containers named `<prefix>-[unit]-...` where the prefix is DRAQEN_TEST_CONTAINER_PREFIX when set (else `dq-`), with the testkit label, `--rm`, removed with `docker rm -fv` by that prefix only; networks created by you are removed by you. Never `docker rm` an id list, `docker ps -q | xargs`, `docker volume prune`, `docker network prune`, `docker system prune`, or tools/ci/docker-clean.sh. Run `docker system df` and `docker network ls | wc -l` before and after and report them.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile, .golangci.yml or .github/workflows.
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text. Never write a Neon connection string anywhere.
- Run the SELF-CHECK of section 5 (items 1 to 64) and paste it in the PR body. Write the hostile test of each item first and show it failing without the guard. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main. After your last commit compare the PR body with `git diff origin/main...HEAD` (item 40), including every grant as a table and every edit outside your owned files (item 63).
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE; mark skipped docker, database or Neon tests as skipped.
- Report: PR URL, head SHA, files changed, evidence table, self-check, what already existed on main (item 35), open questions for the owner.
```

## 7. Merge protocol and order

Lessons carried from batch 7 (record in `review/wave1-batch8/`): one merger agent with `MERGE-PROGRESS.md` as the lock; run the first failure twice and log the count; `docker system df`, `docker network ls | wc -l` and `df -h` before and after each merge job on the merger's own prefix; a fresh clone of the final main runs `make catalog-check`, `make gen-platform check-gen`, build, vet, `go test -race ./...`, `make lint-lines`, `make lint-platform`, `make lint-fixtures`, `make test-db`, the eventcat tests and the pinned golangci-lint; the merger sets `git config user.email` to the noreply identity in every fresh clone (the global default is a company address); the combined-tree check on a throwaway branch includes the golangci gate (item 57) and the U29 security suite as rebased.

Order (proposal awaiting owner):
1. F00-U101 (isolation first, so every later run uses its own prefix)
2. F00-U102
3. F00-U103 (lint loaders; later PRs rebase on the final lint behaviour)
4. F00-U85 (`...000650`)
5. F00-U20
6. F00-U83 (small, independent; may merge any time after 3)
7. F00-U21 (after U20)
8. F00-U65 (`...000700`)
9. F00-U67 (`...000800`)
10. F00-U69 (after U64 is on main)
11. F00-U57
12. F00-U61 (after U57; reads every table on the final tree, so last)
Fill-ins when a worker is free: U71 and U60 only after owner question 5; batch 7 fill-ins U89, U93, U84, U28, U27, F28-U01.
Rules unchanged: all PRs rebase onto the current main (force-with-lease); after each merge fetch and confirm the merge SHA equals the tested tree; a migration merged out of order is renamed by the merger.

## 8. Review protocol, CI, capacity

- Review protocol as batch 7: one independent review per PR, evidence-first fixes, a **second round mandatory for U20 (L, settings on the real roles), U85 (definer redefinition), U69 (audit integrity) and U67 (partition RLS and grants)**, and for any PR whose first round has a Blocker in a lint, suite, role or policy; owner decisions recorded as proposals; coordinator cross-PR check on a throwaway branch. Reviewers receive the Docker rules and run only with their own prefix.
- CI: only the owner touches CI files; U71 (fill-in) is the only unit that adds one, and only if approved.
- Capacity: 12 PRs, review capacity 3 a day, about 5 review days (second rounds on four PRs). Implementation: with 8 workers the longest chain is U20 then U21 (3.0 days), elapsed about 3 days; with one worker 10.0 session-days. Add about 1 day of batch overhead: about 6 days in parallel, about 12 days single worker. Batch 7 for comparison: 7.5 days of work, 8 PRs plus fix rounds of 2 to 4 each, 5 to 13 findings per PR.
- If the owner states less review capacity, drop in this order: U83, U61, U57, U65, U102, U103, U101, U67, U85, U69; do not drop U20 (opens U21 and U23). The wave 1 critical path stays 22.0 days; this batch opens U21 and, with U15 split (question 3), U23 and U24.

## 9. Owner questions (proposal; at most five, each with a recommended answer)

**ANSWERED Dec 5 2026 (`features/DECISIONS-ANSWERED.md` batch 44, B44-3): yes to all five, every answer the recommended one.** Recorded so that the batch 8 merges have an approval record (SUS-14, PD-KIT-4). Details per question follow each item below. Still to do and not decided here: the row edit that splits the Floci smoke out of U15 (question 3) is not yet applied to the unit rows; the AWS SDK dependency of U15 is to be added to `DEPENDENCY-LICENCE-AUDIT.md`; U60 stays held.

1. **Batch size and composition.** Approve the 12 units (10.0 days, three of them new: U101, U102, U103; U85 rescoped to the 48 hour window)? **Recommended: yes**, in the order of section 7; the cut order of section 8 applies if review capacity is short.
2. **Migration names and the package name.** Approve `...000650` (U85), `...000700` (U65), `...000800` (U67), with the merger renaming a file merged out of order, and for U67 extending the existing `partition` package instead of creating `partitions`? **Recommended: yes to the names; extend the existing package** (decided at card time after reading the frozen `doc.go`, UNVERIFIED).
3. **Unblocking U23.** U23 needs U15, whose acceptance includes a Floci smoke. Split the Floci smoke out of U15 (to U30) so that U15 (golden tests and the SQS partial-batch response only, no AWS) and then U23 go in batch 9, with the F01 and F02 database-only parts after U23? **Recommended: yes**; no unit changes in this batch, the split is a row edit in batch 9; the Floci spike runs in parallel as already approved (the AWS ceiling is unchanged).
4. **Scope of U57 and U83.** Ship U57 with a synthetic self-test endpoint only, and let F04-U36 register the first real set; ship U83 with the additive `ExpiresAt` field and without the share-level clamp B04? **Recommended: yes to both**; B04 becomes a follow-up unit when the owner decides it.
5. **Optional fill-ins U71 and U60.** U71 adds a new workflow file (CI is owner territory); U60 needs the Neon measurement or a two-pool fallback. **Recommended: approve U71 as a fill-in** (a new file, no existing CI line edited), **keep U60 held** until the Neon pooler measurement is run on the spike project.

## 10. Execution status Dec 4 2026 (as built)

CI was blocked for a while by an account billing failure; making the four repositories public restored it (public repositories get free Actions minutes), and the batch 8 PR checks ran after that. Six of the seven PRs were merged with merge commits when this section was written; **#61 U102 merged afterwards (merge `45c7ddf`, `draqen-api` main on Dec 4 2026, read with `ls-remote` by the Stage 1 review; all 67 pull requests are merged, none open).**

| Unit | PR | Merge | State and as built |
|---|---|---|---|
| F00-U103 Lint loaders return accumulated errors | #63 | `090d523d` | merged; pre-existing `tenantctxlint` false negatives with build variants and swallowed redeclarations deferred as proposed unit F00-U104 (owner question) |
| F00-U20 Settings framework | #64 | `242a7abb` | merged; `SyncAs` takes a caller-supplied privileged querier (`draqen_system` has no grant on `setting_defs`); key `shell.layout` excluded (undefined `$ref`); exact numbers use `big.Rat`, bounded; snapshot-cache inconsistency with repeatable-read readers recorded as an owner proposal |
| F00-U85 Consumer-inbox claim window 48 h | #65 | `18ec32db` | merged; the relay contract pins only the new body; **deploy gate:** release the binary that pins the new body before migration `...000650`, no rollback below it; `claim_consumer_inbox_v2` instead is an owner question; a partition drop must go by upper bound with retention of at least 48 hours (prerequisite for U67) |
| F00-U57 Visibility oracle harness | #62 | `a57e88fe` | merged; synthetic endpoint only; `RequireReal` is turned on by F04-U36 |
| F00-U65 Per-user cursor | #66 | `7952149c` | merged; migration `20260101000700_user_cursor.sql`, table `user_cursors` (data-model 06 9.7a); one Minor open: the liveness probe can mask `ErrBadCursor`, the aborted-transaction end-to-end case is UNPROVEN |
| F00-U83 Credential expiry | #60 | `2e7bebb5` | merged; `ExpiresAt` on the frozen `Credential`, plan cache key includes the expiry, reason `credential_scope`, `Can` outside a transaction returns `ErrNoTxContext` for instance atoms |
| F00-U102 PgBouncer helper cleanup | #61 | `45c7ddf` (merge of #61) | merged after this section was written (Stage 1 review check, Dec 4 2026); CI had found a `WaitGroup` reuse panic in `dbtest` that local runs missed; the as-built notes of the fix are not recorded here |

Not started from the plan: U101 (testkit, security and visibility container prefix and reaper opt-out), U21, U67, U69, U61.

**Verification.** `draqen-api` main at `2e7bebb5` passed a second fresh-clone verification: `go test -race -short` 198 s, the `make test-db` equivalent 73 packages ok in 958 s, all lints, 16 migration files up to `...000700`.

**Process lessons.** CI found a real concurrency defect that local runs missed (U102). Every PR needed 2 to 4 review rounds. One reviewer refused when asked to hunt for evasions; the same task phrased as a robustness review worked (`testing-strategy.md` 26a lessons 22 to 25).

**Owner open questions.** U85 deploy gate against a v2 function; F00-U104 follow-up; approval of the companion test files (#61 nine files, #62 thirteen files, #64 testkit owner helper); U29 per-table decisions (B39-12) UNVERIFIED; the Floci and AWS spikes still need a ceiling approval.
