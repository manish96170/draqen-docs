# Wave 1, Batch 7 plan (approved Dec 3 2026, batch 39)

Status: **APPROVED by the owner Dec 3 2026 (batch 39, every recommended answer)**: the 8 units U99, U85, U66, U64, U96, U98, U59, U97, the renumbered migration names, U64 now and the U66 definer-function edit, the CI hygiene unit (numbered **F00-U100**, unit 9 of this batch, last in the order) and the plan after the platform kit (section 9). Planning text; **update Dec 4 2026: all eight units merged as built, main `2893a7b7` (section 10)**. The owner signs the approvals record of the U29 exemptions; **which of the 17 U29 table decisions the owner approved before #34 merged is STILL UNVERIFIED (the owner replied only "Recommended: tell me" and has not stated it; do not assume)**. Sizes, per-unit file names and the order below follow the plan the owner approved; details may be refined at card time.
Revised Dec 3 2026 (docs sync of PR #51 and PR #34, `features/DECISIONS-ANSWERED.md` batch 38a): the baseline, the order and the migration names below follow main `b093f51`. Gate G0 (the limiter and relay follow-up, #51 `8e544e5`, Dec 1) and F00-U29 (#34 `b093f51`, Dec 2, five review rounds) are merged; the exemptions that remain end when U97 adds the marker `internal/platform/ratelimit/.u97-pgstore-landed`.
Baseline: `draqen-api` main `b093f51` (U00 plus 46 units merged: batches 1 to 5 as in `WAVE1-BATCH6.md`; batch 6: F00-U95, U87, U79, U63, U58, U88, U13, U16; then the U58 follow-up #51 (limiter and relay definer interfaces, W1B6-3 and W1B6-4, owner-approved) and F00-U29 #34; fix PRs #37, #39, #30, #48, #49, #50). (Update Dec 4 2026: batch 7 is merged, main `2893a7b7`; the baseline text is kept as planned.) Docs synced Dec 3 (batch 38a). Neon spike project `draqen-spikes` exists (connection data only in the untracked `LOCAL-PRIVATE.md`).
Source of units: `python3 tools/work-units/build.py` (1,227 counted units, 1,433.5 session-days, 0 problems at this revision; the PR #51 and #34 sync added no unit; batch 39 added F00-U100).
Rule (as in batches 2 to 6): every dependency in the unit row is a merged unit. Units whose dependency is free text, units that need real AWS, CDK, Floci or the Neon spike arms, units that edit CI files owned by someone else, and the `after` units are left out. Fill-ins in the order U89, U93, U84, U28, U27, F28-U01 when a worker is free. The generated candidate list (all dependencies merged, no external service) had 54 units at the original baseline (not re-counted after #51 and #34, UNVERIFIED); most are the contract-and-mock units of F02 to F25 (free-text coupling, `F28-U01` first) and the F27 adapters, which stay out.
Theme: **finish the roles work and complete the platform kit.** The follow-up PR (#51) closed the two role gaps (limiter buckets, relay envelopes and inbox); U97, U85 and U59 build on its definer functions; U66 replaces the (0, 0) epoch sentinel; U96 opens U20 (batch 8); U29 is merged and its remaining exemptions are removed by U97.

## 1. Selection (approved Dec 3 2026, batch 39)

Gate G0 is **met**: the follow-up PR `wave1/f00-u58b-limiter-relay-grants` merged as #51 (`8e544e5`, Dec 1; migration `20260101000520_limiter_relay_grants.sql`). U97, U85 and U59 build on its four definer functions. F00-U29 (#34) merged on Dec 2 and is no longer a row of this batch.

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U99 CI follow-ups (generated code in lints, failing fixtures for `lockorderlint` and `neonlint`) | - | S | 0.5 | U77, U62, U55, U52 | Removes the two `unanalysed.allow` rows and the `pending.go` exception; CI generates before the lints; merges first so every other PR rebases on the final lint behaviour; the only unit that edits `Makefile` and `tools/ci/*` |
| F00-U96 Settings tables (`setting_defs`, `settings`) | - | S | 0.5 | U06 | Opens U20 (L) for batch 8; migration `20260101000600_settings.sql` (first database unit; the other proposals are numbered above it); no grants in the file, the grant block comes with the same PR (`migrationlint` rule of U58) |
| F00-U66 Segmented authorization epochs | - | M | 1.0 | U05, U58 | Replaces the (0, 0) sentinel of `app.set_context` (a test fails when `workspace_members` appears); real pair in `db.TxInfo`; row name `0009_authz_epochs.sql`, proposal `20260101000610_authz_epochs.sql` (was `...000530`, renumbered to the merge order) |
| F00-U85 Consumer-inbox claim function (shrunk) | - | S | 0.5 | U80, #51 | `ops.claim_consumer_inbox` already exists (migration `...000520`, 24 hour window, advisory lock on consumer and event, READ COMMITTED required). What is left is UNVERIFIED and decided at card time: the retention days (2 versus 3), the two-connection crash test between claim and handler, the `events/inbox.go` edit. The row's name `...000400` and the old proposal `...000520` are both gone: proposal `20260101000620_consumer_inbox_claim.sql`, only if SQL is still needed; may be dropped |
| F00-U64 Async audit sealer and verifier | - | L | 2.0 | U05, U58 | The system role already has the sealing column grants; opens U69; anchor writes through the ObjectStore port (no real S3); row name `0007_audit_sealing.sql`, proposal `20260101000630_audit_sealing.sql` (was `...000540`); second review round mandatory |
| F00-U98 Neon pooler and role suites on the real roles | - | S | 0.5 | U55, U58 | The PgBouncer suite uses the real `app.set_context` and roles; the opt-in smoke stays off until the owner adds the endpoint id |
| F00-U59 Definer-function inventory lint | - | S | 0.5 | U58, #51 | The inventory of `data-model/01` 3.0.3 already includes the follow-up functions; also asserts that a new partition gets FORCE RLS and its parent's grants; a lint over migrations, fails closed with accounting |
| F00-U97 Postgres store for the rate limiter | - | M | 1.0 | U19, U81, #51 | Passes `storetest.Run` and `storetest.Pending` on the real roles through `ops.limiter_merge_bucket` and `ops.limiter_read_bucket` (no direct access to `rate_limit_buckets`); decides the bucket key (U19 B10 against U81 M03; the PK has no workspace) and the atomic reservation (R2-B01) first; **acceptance includes the marker file `internal/platform/ratelimit/.u97-pgstore-landed`, removal of the two U29 exemptions (the `rate_limit_buckets` seed plan and the inert `system_buckets` policy) and a contract migration that drops the `system_buckets` policy** |
| F00-U100 golangci-lint zero-baseline hygiene (**new, approved batch 39**) | - | M | 1.0 | U99 | Fixes the 101 legacy findings and re-enables the linter with no baseline file; runs LAST so it rebases on every other PR; the Makefile and workflow lines it touches are edited only after U99 has merged and are listed in its PR; required checks on `main` stay an owner GitHub setting |

Total: 9 PRs (9 units), 7.5 session-days (U64 2.0; U66, U97 and U100 1.0 each; U96, U98, U99, U59, U85 0.5 each; U85 may shrink or drop): the owner-approved 8 units are 6.5 days, U100 adds 1.0. Sizes: one L, three M, five S. The row order is the merge order (U100 last). Optional fill-ins (4.0 days): F00-U89 (S 0.5), U93 (S 0.5), U84 (S 0.5), U28 (S 0.5), U27 (M 1.0), F28-U01 (M 1.0).
Critical path of the plan stays 22.0 days (15 units in the generated path). With 8 workers the longest unit is U64 at 2.0 days.

## 2. Held back, with reasons (proposal awaiting owner)

| Unit | Reason |
|---|---|
| F00-U15 SQS and Lambda adapters, U24 `cmd` binaries, U30 Floci e2e, F27-I02 AWS bootstrap | Need Floci or AWS (U15 must implement `PublishFenced` of U13 and the transport fence); U24 needs U15 and U23; I02 needs Secrets Manager and `rds_iam`; stay behind the AWS and Floci spike plan (HANDOFF section 6) |
| F00-U20 Settings framework (L), U21 config engine, U23 bootstrap | U20 needs the U96 tables merged (batch 8); U21 needs U20; U23 needs U13 to U16 and U19 to U21 |
| F00-U60 two-step claim helper | Needs the Neon pooler measurement (S4 step 12) or a two-pool fallback; U14 already loads payloads as `draqen_app`, so the unit shrinks; spike gated |
| F00-U61 zero-rows suite, U57 oracle suite | U57 needs the hidden-fixture endpoints of F04-U36; U61 needs U57 (U29 is merged, so it no longer blocks) |
| F00-U65 per-user cursor (M), U67 partition job v2 (M) | Rows name `0008_` and `0010_` migrations; proposals `20260101000700_user_cursor.sql` and `20260101000800_partition_classes.sql`; conditional on the owner approving the names (question 2); U67 reuses `partition_registry` and FORCE RLS on every partition; U68 to U70 follow U67 and U64 |
| F00-U71 PG16 apply CI step | Adds `.github/workflows/ddl-check.yml`: a CI file, owner or U99 only |
| F00-U83, U86, U90, U91, U92, U94 | Owner decisions pending (proposals in the rows) |
| F00-U43, U44 and the tenancy runtime (U45 to U51) | Control-store schema and multi-company runtime; behind the AWS and Neon spikes |
| F00-U78 spectral baseline | Needs F28-U01 first |
| F01 and F02 identity feature modules | **Gate (owner-approved, B39-11, confirmed Dec 5 2026, batch 44, B44-2):** the database-only parts of F01 and F02 start once U20, U21 and U23 have merged. The earlier wording of this row ("U20, U21, U23, U15 and U24 merged" for the whole modules) is **retired** by the owner (batch 44); no separate gate for the non-database parts is recorded (Missing specification: they follow the order of `ROADMAP.md` section 3 and their own unit dependencies). F01 and F02 units name free-text dependencies today and are not counted as unblocked |
| Contract and mock units of F02 to F25, F27 adapters (I49 to I58) | Free-text coupling or contract naming rule; F28-U01 runs first as a fill-in |
| Spike arms and spikes | S4, S6, S9, S10, S8 H14 and the live Neon smoke stay out; the AWS ceiling is not approved |
| (none) | The golangci hygiene unit is now F00-U100 and part of this batch (batch 39) |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U99 | `Makefile`, `tools/ci/lint-fixtures.sh`, `tools/lint/lockorderlint/unanalysed.allow`, `tools/lint/typedkit/pending.go` |
| F00-U96 | `db/migrations/platform/20260101000600_settings.sql` |
| F00-U66 | `internal/platform/authzepoch/{bump,read}.go`, `db/migrations/platform/20260101000610_authz_epochs.sql`, additive edit of `db.TxInfo` (listed; owner consent) |
| F00-U97 | `internal/platform/ratelimit/pg_store*.go` and tests, the marker `internal/platform/ratelimit/.u97-pgstore-landed`, the exemption rows of `internal/platform/testkit/security/{allow,approvals,seedplan}_test.go` (edit, listed; CODEOWNERS applies), a contract migration for `system_buckets` |
| F00-U98 | `internal/platform/db/neon_realroles_dbtest_test.go` |
| F00-U59 | `tools/lint/definerlint/main.go`, `tools/lint/definerlint/testdata/*.sql` |
| F00-U100 | `.golangci.yml`, `tools/ci/golangci.sh`, the lines the linter reports (rebased last); `Makefile` and workflow lines only after U99 merged, listed in the PR |
| F00-U85 | `db/migrations/platform/20260101000620_consumer_inbox_claim.sql` (only if SQL is still needed), `internal/platform/events/inbox.go` (edit, listed) |
| F00-U64 | `internal/platform/audit/{seal,verify,anchor}.go`, `db/migrations/platform/20260101000630_audit_sealing.sql` |
| Fill-ins | U89 `internal/platform/apperr/typed_missing.go`; U93 `internal/platform/authz/terms_customer.go`; U84 `tools/lint/eventlint/*`; U28 `testkit/seedhooks_default.go`, `testdata/platform/*`, `testkit/mockserver/main.go`; U27 `testkit/conformance/*`; F28-U01 `tools/contract/*` |

No path overlaps among the units. Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go`, `doc.go`, the merged migrations (`20260101000000` to `20260101000520`), `tools/lint/*` (except U99 and U59), the rest of `internal/platform/testkit/security/*`, `.github/workflows/*`, `go.mod` and `go.sum` (only for a library a unit strictly needs, named in the PR), `catalogs-snapshot/` (the owner syncs it), `contract/*`.
Overlap watch: the migration files are applied in timestamp order and `migrationlint` refuses a file whose timestamp is not above the highest one on main, so the names above are reserved in the intended merge order (U96 600, U66 610, U85 620, U64 630); the follow-up took 520, so the earlier reservations 520 to 540 are void; a PR that merges in another order is renamed by the merger (precedent: U88 moved from `...000320` to `...000505`). U66 replaces the body of `app.set_context`, a definer-owned function: after the ownership change the migration role cannot redefine or re-grant it, so U66 needs an approach reviewed with the U58 design (`SET LOCAL ROLE draqen_definer`, which the migration role holds SET-only) and a failing test first.

## 4. Per-unit cards

Common rules for every implementer (also in the prompt of section 6): repository `<DRAQEN_ROOT>/draqen-api` in its own worktree, never the main checkout; docs repository read only; Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` (check `git config user.email` before committing and `git log --format='%ae %ce'` before pushing); one PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`, do not merge; conventional commits, files at most 150 lines, `go build ./... && go vet ./... && go test -race ./...`, every lint of `make lint-platform` (exit 2 is a failure) and `migrationlint -base origin/main`, no new allow-list row, rebase first and run everything on the rebased tree; evidence first (acceptance criterion, command, pasted output; unproven means NOT DONE); frozen signatures never change, additive edits of merged code are listed in the PR and rechecked against the final diff; Docker rules of `testing-strategy.md` section 26; no secrets, company names, account IDs or real domains.

### F00-U99 CI follow-ups (S, 0.5 d)
- Acceptance: CI generates `internal/gen/*` before the lints, so the two `unanalysed.allow` rows (`[eventcat]`, `[dbtest+eventcat]`) and the `pending.go` exception for ungenerated imports are removed; `lint-fixtures.sh` also fails when the bad fixtures of `lockorderlint` and `neonlint` are accepted; the requirement of the `dbtest` check is an owner action (listed).
- Tests: removing a row makes the lint report the item; a mutation per fixture (clean fixture as bad, bad toolchain, nonexistent root) fails the job; the lints still exit 2 on a broken `GOFLAGS`.
- Risks: the generated-code import resolution must still fail closed when generation fails; the `go` floor is 1.26.11.

### F00-U96 Settings tables (S, 0.5 d)
- Acceptance: `setting_defs` (instance-only, no `workspace_id`, read-only to tenants) and `settings` as data-model 03 3.30 define them, ENABLE and FORCE RLS and `UNIQUE (workspace_id, id)` on `settings`, module per `modules.yaml`, an explicit grant block with exact objects (`migrationlint`), second apply a no-op.
- Tests: `dbtest` on the real roles (bare `draqen_app` session reads zero rows; instance table has no tenant write); `tests/roles` matrix rows for both tables; `migrationlint -base origin/main`.
- Risks: a grant wider than the data-model text is a tenant leak no unit test sees: list every grant as a table (role, object, privilege, source).

### F00-U66 Segmented authorization epochs (M, 1.0 d)
- Acceptance: `app.set_context` returns both epochs in one round trip; a group change bumps member epochs in one ascending batch; a role change bumps only `roles_epoch`; the snapshot key is the pair; the pair lives in `db.TxInfo` read from each transaction's own `app.set_context`; `authz` outside a transaction returns `ErrNoTxContext`; the (0, 0) sentinel test of U58 is replaced, not deleted.
- Tests: revocation committed between two transactions of one request is effective in the second; `lockorderlint` and the U63 suite on the new bump statements; mutation: reading the pair from `reqctx.Actor` fails.
- Risks: definer-owned function redefinition (section 3); the lock order of an epoch bump relative to `ops.next_sync_id` (`data-model/02` 3.1); the entitlement config epoch is a separate cache and must not take the sentinel.

### F00-U97 Postgres store for the rate limiter (M, 1.0 d)
- Acceptance: a `Store` that passes `storetest.Run` and every item of `storetest.Pending` (RLS and the system-only access path, concurrent merges, durable receipts so a replayed `Batch` counts once, integer limits, cancellation, the lease read, global subjects with a NULL workspace, the UTC hourly upsert) using only the limiter definer functions of the follow-up; the bucket key and the atomic slice reservation are decided first (owner proposals), the second needs a `Store` interface change.
- Tests: `dbtest` on the real roles; the security suite of #34 fails once the marker exists until the two exemptions are removed (do both in the same PR); a test that `draqen_system` has no privilege on `rate_limit_buckets` (the exception of 01 4.5 test 4 was removed by #51); the contract migration drops `system_buckets` (an expand file may not).
- Risks: `Subject.KeyID`, `Delta.Batch`, `UsageRow.Batch` stay additive and listed; no new privilege without a spec contract; the definer merge is one bucket per call, so batching several buckets per flush is a design decision of this unit (UNVERIFIED cost).

### F00-U98 Neon pooler and role suites on the real roles (S, 0.5 d)
- Acceptance: the PgBouncer suite uses the real `app.set_context` and roles; a real `db.begin`, `set_context` and retry-counter test with a counted injected wake failure; the opt-in smoke stays off until the endpoint id is reviewed. PgBouncer runs over the docker network of `dockerargs.Bridge`.
- Tests: suite with `-race -count=3`; the smoke guard refuses a non-spike endpoint; no connection string in any file.

### F00-U59 Definer-function inventory lint (S, 0.5 d)
- Acceptance: CI fails a `SECURITY DEFINER` function that is not in `data-model/01` 3.0.3, lacks `SET search_path`, is executable by PUBLIC, or takes the workspace as an argument outside the PRE list; fails closed with accounting (counts of files and functions analysed; an unparsable migration is exit 2); failing fixtures for each rule.
- Risks: the migration lint of U58 already refuses PUBLIC grants; this lint covers inventory and arguments, not a second copy of that rule.

### F00-U100 golangci-lint zero-baseline hygiene (M, 1.0 d; new, approved Dec 3 2026, batch 39)
- Acceptance: the golangci-lint findings of the tree (101 at batch 5; re-counted on the final tree, UNVERIFIED today) are fixed, the linter runs in the PR job again with NO baseline file and no `nolint` without a written reason, CI fails when a finding appears, the set of linters is the one in `ci-cd.md`.
- Tests: a fixture with a known finding makes the job fail; the job passes on the rebased tree; `go build`, `go vet` and `go test -race ./...` unchanged.
- Risks: it touches many files, so it merges LAST and rebases on every other PR; fixes change only the reported lines (no refactor); the required checks on `main` (`platform-checks`, `dbtest`, `smallfiles`) are an owner GitHub setting, not part of the PR.

### F00-U85 Consumer-inbox claim function (S, 0.5 d)
- Acceptance: a claim function takes `pg_advisory_xact_lock(hash(consumer, event_id))` and looks up the current and the previous day partition before `INSERT`; retention days (2 versus 3) decided first; two-connection test with a crash between claim and handler; EXECUTE only for `draqen_app` as in #51; no direct app access to `consumer_inbox`.
- Risks: the follow-up (#51) already ships the claim function (24 hour window, advisory lock, no direct app privilege on `consumer_inbox`): this unit shrinks to the retention decision, the crash test and the `inbox.go` edit, or is dropped; do not add a second claim function.

### F00-U64 Async audit sealer and verifier (L, 2.0 d)
- Acceptance: the hourly sealer assigns `workspace_seq`, `prev_hash`, `row_hash`, `sealed_at` in batches of 5,000 as `draqen_system` (column grants of U58); `audit.write` stays the only writer; the anchor covers sealed rows only; verification passes after a payload is erased; only the NULL to value update is allowed.
- Tests: tamper tests (flip a byte, delete a row, reorder); crash between seal and anchor; two sealers on one workspace; real roles; `lockorderlint` clean; the sealer never reads a tenant payload beyond the hash inputs.
- Risks: the highest-risk unit of the batch (integrity claim); second review round mandatory; anchor storage through the ObjectStore port only.

### F00-U29 (merged, no card)
PR #34 merged on Dec 2 2026 (`b093f51`); there is no rework unit. The remaining exemptions (`rate_limit_buckets` seed plan, the inert `system_buckets` policy) are removed in U97; which of the 17 table decisions of the review the owner approved before the merge is UNVERIFIED. Not covered by the suite: partition attach and detach (U67).

## 5. Pre-review self-check (batch 7 version)

Batch 6 produced 121 finding rows in 8 unit PRs (about 45 Blockers; 126 and 47 with PR #48). Items 1 to 44 are unchanged (45 to 54 below; 55 and 56 added by the PR #51 and #34 sync) (1 to 19 in `WAVE1-BATCH3.md` section 5, 20 to 28 in `WAVE1-BATCH4.md`, 29 to 36 in `WAVE1-BATCH5.md`, 37 to 44 in `WAVE1-BATCH6.md`). New items from batch 6:
45. **Gate against the shared contract.** A gate, conformance test or fixture that checks a role, grant or policy reads the one contract the consuming package exports (`queue.RoleContract`, `events.RelayContract`); a second hand-written list is a defect. List who consumes each privilege before adding a gate (U16 rejected a privilege the queue needs).
46. **No calendar in tests.** Tests that touch month, week, day or DST boundaries derive the expected period from the same clock as the code; run once with the clock on the last and the first second of a month (the usage tests failed on Dec 1).
47. **Policies are proved under every GUC state.** A permissive policy is ORed with the tenant policy and narrows nothing; only RESTRICTIVE policies narrow. Every system-role claim is tested with the GUC unset, empty, A and B, and for parent and child partitions.
48. **Delete the stand-in when the real object lands.** A fixture that grants or defines only "when absent" logs INTERIM and fails once the shipped object exists; a stand-in `app.set_context` or grant in a test is removed on the rebase; a role-contract test that is skipped fails CI.
49. **Cross-PR items are tests on the combined tree.** A finding that says "cross-PR to #N" becomes a test that runs on both heads before the first of the two merges (the `roles_conform_test.go` shape).
50. **The role graph is closed.** A new role edge, definer function, view or grant goes through `ops.role_report`; after the ownership transfer the migration role cannot redefine or re-grant definer-owned functions; every function has `SET search_path`, `REVOKE ... FROM PUBLIC` on the exact signature and a named EXECUTE.
51. **Never write inside the tree under test.** Tests use `t.TempDir()` or a build overlay; a lint reruns once when a path vanishes mid-walk and then fails closed.
52. **Migration names and grant blocks.** The timestamp is above the highest file on main at merge time (the merger renames on a collision); every new table, partition, function or procedure has an explicit grant block with the exact object (`migrationlint` checks); no `GRANT ... TO PUBLIC`; the PR body lists every grant as a table.
53. **A suite that can pass vacuously proves itself.** Every concurrency or isolation suite has a self-test that fails when its guard is removed (U63: both reversed lock orders passed the first version); the counts printed come from the run.
54. **Mutation scripts travel with the PR.** Attach the scripts and the kill list; run them on the rebased tree.

55. **Exemptions expire by marker and by date.** Every new allow-list or exemption row has owner, reason, hard expiry and a removal test (`testing-strategy.md` 26a items 8 to 16).
56. **A definer function bound to the context setting is a bug guard.** State the limit in the PR and test the forged-context case.

Measure again: record findings per PR in the batch 7 merge report; keep the list while the average is above 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, b093f51 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH7.md (your card, sections 4, 5 and 7), features/F00-platform-kit.md (your unit row, 2.2 and 16.2, including the "As built" paragraphs of batches 3 to 6), data-model/01 4.5 (as built grants), docs/repo-layout.md, docs/testing-strategy.md (sections 26 and 26a), docs/ci-cd.md ("Wave 1 CI as built" and its batch 6 update), the RESOLUTION files of batches 1 to 6 (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly. Do not change a signature; if one is wrong, stop and report with the spec text.
- Files at most 150 lines. Rebase on main, then run go build, go vet, `go test -race -count=3 ./...`, every lint of `make lint-platform` (exit 2 is a failure), migrationlint -base origin/main and `make lint-lines`. No new allow-list row. Use an explicit timeout for each long command.
- Docker: containers named `dq-[unit]-...` with the testkit label, `--rm`, removed with `docker rm -fv` by that prefix only. Never `docker rm` an id list, `docker ps -q | xargs`, `docker volume prune`, `docker system prune`, or tools/ci/docker-clean.sh. Run `docker system df` before and after and report it.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows (U99 only).
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text. Never write a Neon connection string anywhere.
- Run the SELF-CHECK of section 5 (items 1 to 56) and paste it in the PR body. Write the hostile test of each item first and show it failing without the guard. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main. After your last commit compare the PR body with `git diff origin/main...HEAD` (item 40), including every grant as a table.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE; mark skipped docker, database or Neon tests as skipped.
- Report: PR URL, head SHA, files changed, evidence table, self-check, what already existed on main (item 35), open questions for the owner.
```

## 7. Merge protocol and order

Lessons of batch 6 (record in `review/wave1-batch7/`; sources `review/wave1-batch6/MERGE-REPORT-A.md`, `MERGE-REPORT-B.md`, `MERGE-PROGRESS.md`):
1. **One merger agent with `MERGE-PROGRESS.md` as the lock worked again**; interactions found only at merge: U63 probing as `draqen_app` after U58, stand-ins in U88 and U13, a migration renamed for timestamp order, a `rolesconform` test that stays red by owner decision. Item 36 (run everything on the rebased tree) and item 49 stay.
2. **Run the first failure twice and log the count**; a flake with a cause (item 51) is fixed, not dismissed.
3. **Docker**: `docker system df` and `df -h` before and after each merge job; own prefix; no `docker-clean.sh` on a shared daemon.
4. **A fresh clone of the final main** runs `make catalog-check`, `make gen-platform check-gen`, build, vet, `go test -race ./...`, `make lint-lines`, `make lint-platform`, `make lint-fixtures`, `make test-db` and the eventcat tests; this was not recorded for `a840573` or `b093f51`, so batch 7 starts with that run.
5. The merger sets `git config user.email` to the noreply identity in every fresh clone (the global default is a company address).

Order (proposal awaiting owner; gate G0 and U29 are already merged):
1. F00-U99 (CI first; every later PR rebases on the final lint behaviour)
2. F00-U96 (`...000600`; opens U20)
3. F00-U66 (`...000610`)
4. F00-U85 (`...000620`, shrunk or dropped)
5. F00-U64 (`...000630`)
6. F00-U98 (tests only)
7. F00-U59 (reads every definer function on the final tree)
8. F00-U97 (last of the database units: marker file, removal of the two U29 exemptions, contract migration for `system_buckets`)
9. F00-U100 (CI hygiene; last, so it rebases on everything; approved batch 39)
Fill-ins when a worker is free: U89, U93, U84, U28, U27, F28-U01.
Rules unchanged: one merger agent per merge job; `MERGE-PROGRESS.md` is the lock; all PRs rebase onto the current main (force-with-lease); after each merge fetch and confirm the merge SHA equals the tested tree.

## 8. Review protocol, CI, capacity

- Review protocol as batch 6: one independent review per PR (`bedrock-india/global.openai.gpt-6.1-terra`), evidence-first fixes, a **second round mandatory for U64 (integrity), U66 (changes a definer function and the authorization cache key) and U97 (limiter on the real roles)**, and for any PR whose first round has a Blocker in a lint, suite, role or policy; owner decisions recorded as proposals; coordinator cross-PR check on a throwaway branch (the lints, the U29 suite (`go test -race -tags=dbtest ./internal/platform/testkit/security`, about 313 s) as rebased, the role contract and `roles_conform_test.go` on the combined tree). Reviewers receive the Docker rules and run only with their own prefix.
- CI: only the owner or U99 touches CI files; open (owner): required checks on `main`, the golangci hygiene unit, the catalogue sync policy.
- Capacity: 9 PRs (8 approved units plus U100), review capacity 3 a day (U64, U66 and U97 need second rounds): about 4 review days. Implementation: with 8 workers the longest unit is 2.0 days, elapsed about 2 days; with one worker 7.5 session-days (6.5 without U100). Add about 1 day of batch overhead: about 5 days in parallel, about 8 days single worker. Batch 6 for comparison: 7.0 days of work, 8 PRs plus 4 fix PRs, 121 finding rows, merged in 7 calendar days (Nov 25 to Dec 1) with the CI repair.
- If the owner states less review capacity, drop in this order: the fill-ins, U98, U59, U85, U96, U97, U66 (dropping U97 leaves the two U29 exemptions and the whole-table `system_buckets` policy in place); do not drop U99 (it removes the acknowledged lint rows) or U64 without dropping U66 first. The wave 1 critical path stays at 22.0 days; this batch opens U20 (after U96), U69 (after U64) and the platform-kit completion for F01 and F02.

## 9. Owner decisions (ANSWERED Dec 3 2026, batch 39: every recommended answer)

1. **Batch size and U29: approved.** The 8 units U99, U85, U66, U64, U96, U98, U59, U97 (6.5 days); the U29 rework is replaced by the merged suite; the owner signs the approvals record of the exemptions. **Which of the 17 per-table decisions the owner approved before #34 merged: STILL UNVERIFIED** (the owner replied only "Recommended: tell me"; the owner must state it; recorded as unverified, not guessed).
2. **Migration names: approved** with the renumbering: U96 `20260101000600_settings.sql`, U66 `20260101000610_authz_epochs.sql`, U85 `20260101000620_consumer_inbox_claim.sql` (only if SQL remains), U64 `20260101000630_audit_sealing.sql`; the rule that the merger renames a file merged out of order. The names of U65 and U67 (`...000700`, `...000800`) are not part of this batch and stay proposals until those units are chosen.
3. **U64 now and the U66 definer-function edit: approved.** U66 replaces the body of `app.set_context` through `SET LOCAL ROLE draqen_definer` with an additive `db.TxInfo` field (listed in its PR); a second review round is mandatory for U64, U66 and U97.
4. **CI hygiene: approved, numbered F00-U100** (M, 1.0 d, unit 9 of this batch, last in the order); the unit counts changed (1,226 to 1,227 units, 1,432.5 to 1,433.5 session-days). Making `platform-checks`, `dbtest` and `smallfiles` required checks on `main` is an owner GitHub setting (not a unit).
5. **After the platform kit: approved.** Start the database-only parts of F01 and F02 once U20, U21 and U23 have merged, and run the Floci spike in parallel (ceiling of the AWS plan unchanged; the spike plan itself still needs `cdk diff` and the cost estimate).
6. Open and carried (not part of this answer): authenticated tenant binding of the two tenant definer functions (batch 38a question 2, TODO 7.2 item 2a).

## 10. Execution status Dec 4 2026 (FINAL: batch 7 merged as built)

**Result.** Eight PRs on `manish96170/draqen-api` merged on Dec 4 2026 with the owner's approval; main moved from `b093f51` to **`2893a7b7`**. Merge order as it happened (merge commits, `gh pr merge --merge`):

| Order | Unit | PR | Merge commit | Review rounds | Notes |
|---|---|---|---|---|---|
| 1 | F00-U99 CI follow-ups | #53 | `cb1e70c` | 2 | scripts `lint-fixtures.sh`, the mutation script, the absent-catalogue check; `pending_test.go`; the `load.go` accumulated-errors issue became unit U103 (batch 8) |
| 2 | F00-U96 Settings tables | #58 | `4324951` | 2 | see as-built note below |
| 3 | F00-U66 Segmented authorization epochs | #56 | `b4904ca` | 3 | table `authz_epochs`; `db.TxInfo` gained `Writes`, `Simulated`, `Cacheable` |
| 4 | F00-U98 Neon pooler and role suites on the real roles | #52 | `63b9bf5` | 2 | none open |
| 5 | F00-U59 Definer-function inventory lint | #54 | `5d92502` | 4 | fail-closed statement forms; `TestModelMatchesPostgres` |
| 6 | F00-U64 Async audit sealer and verifier | #59 | `c2907b53` | 2, third pending at the Dec 3 to 4 status (final count UNVERIFIED) | tables `audit_chain_heads`, `audit_anchors` |
| 7 | F00-U97 Postgres store for the rate limiter | #57 | `4141ae83` | 3 | UUIDv7-only batch ids, receipts in `consumer_inbox` |
| 8 | F00-U100 golangci-lint zero-baseline | #55 | `2893a7b7` | 2 | pinned `golangci-lint` v2.15.0 gate, real count 242 (not 101) |

The agreed order was U99, U96, U66, U64, U98, U59, U97, U100; U98 and U59 merged before U64 because the fix branches were ready first (the orchestrator finished the merging; see process findings). **F00-U85 was DROPPED as a code PR** and rescoped into batch 8 (PR #65, the 48 hour claim window; `WAVE1-BATCH8.md`).

**As built (per unit).**
- **U99:** CI generates `internal/gen/*` before the lints; `lint-fixtures` fails when a bad fixture is accepted; selectors (`LINT_ONLY`) unlock only in the mutation run (argument `--mutation`, which `make` never passes); 37 mutations killed; `lint-gen-absent` checks that the lints exit 2 with the "not generated" hint when a catalogue is absent. Edits outside the four listed files were approved by the owner.
- **U96:** `setting_defs` (instance-only) and `settings`; **non-workspace scopes are refused with SQLSTATE `0A000`** by `settings_guard()` until the team, role and member tables exist (workspace scope stays valid: `scope_id = workspace_id`, RLS pins `workspace_id`). **`draqen_system` has no grant on `setting_defs`**: this contradicts F00 8.7 (which has the system role write the registry mirror) and is open against data-model 4.5 (UNVERIFIED which side the owner wants). Dependent units must not enable non-workspace scopes before the guard is replaced.
- **U66:** storage is one table **`authz_epochs`** with a `bumped_mark` column (the transaction mark, written only by a trigger; round 2 replaced the early `bumped_txid` and the `TxInfo.Local` slot), a trigger that lets a row only start at 1 and move by +0 or +1; `app.set_context` was replaced through `SET LOCAL ROLE draqen_definer` (migration `20260101000610_authz_epochs.sql` per plan) and returns both epochs in the same round trip. `db.TxInfo` gained **`Writes`, `Simulated` and `Cacheable`**; a transaction that can write bypasses the shared authorization and visibility caches (closed option, owner-accepted). Residual: a forged context can only bump an epoch by 1 (authenticated workspace binding stays batch 38a question 2).
- **U64:** the sealer and verifier plus tables **`audit_chain_heads`** and **`audit_anchors`**; `draqen_system` reads the 11 hash-input columns of `audit_log` **including `metadata`** (owner decision Dec 4) and two new tables. The hourly sealer wiring **waits for U23 and U24**; a gate test pins that no binary runs it yet. **Delete-marker evidence gap:** a version-aware inventory or an external journal is still needed. **Erasure is not authenticated.** Rewrites before the next anchor stay undetectable (stated residual).
- **U97:** a `Store` on the system pool that reaches the buckets only through `ops.limiter_merge_bucket` and `ops.limiter_read_bucket`; batch ids are **UUIDv7 only** by default; **receipts are rows of `consumer_inbox`** (one per bucket per flush); clock **skew is applied and counted** (`Dropped()`, a batch older than 23 hours or beyond 55 minutes ahead is untrusted: stale dropped, future refused with `ErrBatchFuture`); the `rate_limit_buckets` seed-plan exemption stays as a plain reviewed plan, **expiry 2027-06-30** (owner decision Dec 4); the inert `system_buckets` policy is dropped by a contract migration and the marker file `.u97-pgstore-landed` is part of the PR (that both are on main is UNVERIFIED here; the fresh-clone run passed the security suite).
- **U59:** the lint is fail-closed (an unrecognised statement form, dynamic DDL, `ALTER DEFAULT PRIVILEGES`, a changed `search_path` that cannot be followed: exit 2 or a finding); `TestModelMatchesPostgres` compares its model with the real `pg_proc`; it now accepts exactly the window `SET LOCAL ROLE draqen_definer ... RESET ROLE` that U66 needs (found by the combined-tree check). Residual: it is a text scanner; a syntactically invalid migration is caught only when applied to PostgreSQL.
- **U100:** `make lint-golangci` with a pinned `golangci-lint` v2.15.0 step in `.github/workflows/ci.yml` (CI file edit approved under the Dec 4 answer on edits outside the file lists), the fixture self-test, zero findings, no baseline file; the real finding count was **242**, not 101.

**Combined-tree check (before merging).** A throwaway branch with all eight PRs found: 12 golangci findings in the code of four PRs (errcheck, gosec G115, QF1001, G304); two interactions (the U59 lint rejected U66's `SET LOCAL ROLE`; `ratelimit.Reserver` of U97 had no testkit fake); `randCellAt` removed by U100 but used by a `dbtest` file; and the migration loops of two test templates ran each statement outside a transaction, so U66's role switch had no effect (template tx fixes). The fixes were pushed to the PR branches and merged with them.

**Fresh-clone verification of main `2893a7b7` (source: the reviewer's `FRESH-CLONE-VERIFY.md` in the local review folder, not linked).** All passed: `go build`, `go vet` (also `-tags dbtest`), `go test -race -short` (478 s), `lint-lines`, `lint-platform`, `lint-fixtures`, `lint-fixtures-mutations` (329 s), `lint-gen-absent`, `lint-golangci` (0 issues), `catalog-check`, `gen-platform` and `check-gen`; `make test-db` (68 packages ok in 1,293 s) with **two red tests** (`TestReaperWithSecondProcessForeignContainerAndVolume`, `TestReaperKeepsLiveOwnerAndRemovesDeadOwner`) that are artifacts of the harness overlay disabling the reaper; with the reaper kept on in a private-label overlay the testkit tree was all green. The security suite took 407 to 515 s. UNVERIFIED: the production container label was deliberately not exercised; `make test` with `-shuffle` was not run; the dedicated suites were not re-run one by one.

**Owner decisions taken Dec 4 2026 (the recommended answers, `DECISIONS-ANSWERED.md` batch 40).** Merge approved; `draqen_system` may read the 11 hash-input columns of `audit_log` including `metadata` (U64); U97 keeps the plain reviewed seed-plan exemption (expiry 2027-06-30); edits outside the units' file lists approved; U85 retention 2 days.

**Process findings.**
- Every PR needed 2 to 4 review rounds (findings per PR 5 to 13).
- The golangci gate (U100) arrived after the other PRs were reviewed: the combined tree needed 12 lint fixes.
- Merger agents stalled twice (approval and permission prompts); the orchestrator finished the merging. Planned order was not kept (U98 and U59 before U64).
- CI `dbtest` on the hosted runner normally takes 16 to 19 minutes; one run timed out at 45 minutes on a slow runner and passed when re-run.
- **GitHub Actions stopped on Dec 4** with "recent account payments have failed or your spending limit needs to be increased". OWNER ACTION: Billing and plans. Until then no PR check can run; batch 8 PRs have no CI result.
- The shared Docker daemon ran out of network address pools because `dq-u55-*` bouncer networks leaked (27 to 28); the testkit, the security suite and the visibility harness ignore `DRAQEN_TEST_CONTAINER_PREFIX` and a reaper of other agents' containers (units U101 and U102, batch 8).

**Open owner items after batch 7:** GitHub Actions billing; required checks on `main` (`platform-checks`, `dbtest`, `smallfiles`); the U64 residuals (delete-marker evidence gap, unauthenticated erasure, hourly wiring with U23 and U24); the U96 F00 8.7 against data-model 4.5 mismatch; the U59 contract-file and grammar proposals; the authenticated tenant binding (batch 38a question 2); the U29 per-table question (B39-12, still UNVERIFIED).
