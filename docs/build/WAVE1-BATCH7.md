# Wave 1, Batch 7 proposal

Status: **proposal awaiting owner**, nothing here is approved. Planning only, no code written. Every selection, size, order and file name below is a proposal awaiting owner.
**Update Dec 3 2026 (from `git log` and `gh pr list` of `draqen-api`; the plan below is NOT yet revised):** main is now `b093f51`: gate G0 merged as #51 (`8e544e5`, Dec 1) and F00-U29 merged as #34 (`b093f51`, Dec 2, five review rounds), so the U29 rework row is replaced by that merge (the exemptions that remain end when U97 adds the marker `internal/platform/ratelimit/.u97-pgstore-landed`) and the U85 migration name `...000520` is taken by the follow-up. Revise this file in the docs sync listed in `TODO.md` 1.2.
Baseline: `draqen-api` main `a840573` (U00 plus 44 units merged: batches 1 to 5 as in `WAVE1-BATCH6.md`, and batch 6: F00-U95, U87, U79, U63, U58, U88, U13, U16; fix PRs #37, #39, #30, #48, #49, #50). **F00-U29 (#34) is NOT merged.** In flight, not merged and not described as built: the limiter and relay definer-interface follow-up (branch `wave1/f00-u58b-limiter-relay-grants`, owner-approved W1B6-3 and W1B6-4, `features/DECISIONS-ANSWERED.md` batch 31). Docs synced Dec 1 (batch 32). Neon spike project `draqen-spikes` exists (connection data only in the untracked `LOCAL-PRIVATE.md`).
Source of units: `python3 tools/work-units/build.py` (1,174 units, 1,388.5 session-days, 0 problems; no unit was added by the batch 6 sync).
Rule (as in batches 2 to 6): every dependency in the unit row is a merged unit. Units whose dependency is free text, units that need real AWS, CDK, Floci or the Neon spike arms, units that edit CI files owned by someone else, and the `after` units are left out. Fill-ins in the order U89, U93, U84, U28, U27, F28-U01 when a worker is free. The generated candidate list (all dependencies merged, no external service) has 54 units; most are the contract-and-mock units of F02 to F25 (free-text coupling, `F28-U01` first) and the F27 adapters, which stay out.
Theme: **finish the roles work and complete the platform kit.** The follow-up PR closes the two open role gaps (limiter buckets, relay envelopes and inbox); U97, U85 and U59 build on its definer functions; U66 replaces the (0, 0) epoch sentinel; U96 opens U20 (batch 8); U29 gets its rework once the owner approves the per-table decisions.

## 1. Selection (proposal awaiting owner)

Gate G0 (not a unit of the batch): the follow-up PR `wave1/f00-u58b-limiter-relay-grants` merges first. U97, U85 and U59 do not start before it is merged.

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U99 CI follow-ups (generated code in lints, failing fixtures for `lockorderlint` and `neonlint`) | - | S | 0.5 | U77, U62, U55, U52 | Removes the two `unanalysed.allow` rows and the `pending.go` exception; CI generates before the lints; merges first so every other PR rebases on the final lint behaviour; the only unit that edits `Makefile` and `tools/ci/*` |
| F00-U96 Settings tables (`setting_defs`, `settings`) | - | S | 0.5 | U06 | Opens U20 (L) for batch 8; migration `20260101000600_settings.sql`; no grants in the file, the grant block comes with the same PR (`migrationlint` rule of U58) |
| F00-U66 Segmented authorization epochs | - | M | 1.0 | U05, U58 | Replaces the (0, 0) sentinel of `app.set_context` (a test fails when `workspace_members` appears); real pair in `db.TxInfo`; row names `0009_authz_epochs.sql`, proposal `20260101000530_authz_epochs.sql` |
| F00-U97 Postgres store for the rate limiter | - | M | 1.0 | U19, U81 (and gate G0) | Passes `storetest.Run` and `storetest.Pending` on the real roles through the limiter definer functions of the follow-up (no direct access to `rate_limit_buckets`); decides the bucket key (U19 B10 against U81 M03) and the atomic reservation (R2-B01) first |
| F00-U98 Neon pooler and role suites on the real roles | - | S | 0.5 | U55, U58 | The PgBouncer suite uses the real `app.set_context` and roles; the opt-in smoke stays off until the owner adds the endpoint id |
| F00-U59 Definer-function inventory lint | - | S | 0.5 | U58 (and gate G0) | After the follow-up, so the inventory of `data-model/01` 3.0.3 includes its functions; a lint over migrations, fails closed with accounting |
| F00-U85 Consumer-inbox claim function | - | S | 0.5 | U80 (and gate G0) | May be absorbed by the follow-up (W1B6-4 names an inbox definer interface); the row's name `...000400` is below the applied `...000500`, proposal `20260101000520_consumer_inbox_claim.sql`; edits `events/inbox.go` |
| F00-U64 Async audit sealer and verifier | - | L | 2.0 | U05, U58 | The system role already has the sealing column grants; opens U69; anchor writes through the ObjectStore port (no real S3); row names `0007_audit_sealing.sql`, proposal `20260101000540_audit_sealing.sql`; second review round mandatory |
| F00-U29 rework of PR #34 | - | M | 1.0 | U07, U10, U11, U12 (and the owner's per-table decisions) | The 17 rows of the U29 table decisions: role-aware policy allow-list, owner-side seeding, exempt registries, `definerAllow` and `viewAllow`; every exemption with owner, reason, expiry and a removal test (W1B6-5); only after the owner answers question 1 |

Total: 9 PRs (8 units plus the rework), 7.5 session-days (U64 2.0; U66, U97, U29 1.0 each; U96, U98, U99, U59, U85 0.5 each). Sizes: one L, three M, five S. Optional fill-ins (4.0 days): F00-U89 (S 0.5), U93 (S 0.5), U84 (S 0.5), U28 (S 0.5), U27 (M 1.0), F28-U01 (M 1.0).
Critical path of the plan stays 22.0 days (15 units in the generated path). With 9 workers the longest unit is U64 at 2.0 days.

## 2. Held back, with reasons (proposal awaiting owner)

| Unit | Reason |
|---|---|
| F00-U15 SQS and Lambda adapters, U24 `cmd` binaries, U30 Floci e2e, F27-I02 AWS bootstrap | Need Floci or AWS (U15 must implement `PublishFenced` of U13 and the transport fence); U24 needs U15 and U23; I02 needs Secrets Manager and `rds_iam`; stay behind the AWS and Floci spike plan (HANDOFF section 6) |
| F00-U20 Settings framework (L), U21 config engine, U23 bootstrap | U20 needs the U96 tables merged (batch 8); U21 needs U20; U23 needs U13 to U16 and U19 to U21 |
| F00-U60 two-step claim helper | Needs the Neon pooler measurement (S4 step 12) or a two-pool fallback; U14 already loads payloads as `draqen_app`, so the unit shrinks; spike gated |
| F00-U61 zero-rows suite, U57 oracle suite | U57 needs the hidden-fixture endpoints of F04-U36; U61 needs U57 and the U29 rework |
| F00-U65 per-user cursor (M), U67 partition job v2 (M) | Rows name `0008_` and `0010_` migrations; proposals `20260101000700_user_cursor.sql` and `20260101000800_partition_classes.sql`; conditional on the owner approving the names (question 2); U67 reuses `partition_registry` and FORCE RLS on every partition; U68 to U70 follow U67 and U64 |
| F00-U71 PG16 apply CI step | Adds `.github/workflows/ddl-check.yml`: a CI file, owner or U99 only |
| F00-U83, U86, U90, U91, U92, U94 | Owner decisions pending (proposals in the rows) |
| F00-U43, U44 and the tenancy runtime (U45 to U51) | Control-store schema and multi-company runtime; behind the AWS and Neon spikes |
| F00-U78 spectral baseline | Needs F28-U01 first |
| F01 and F02 identity feature modules | Start once the platform kit is complete: U20, U21, U23, U15 and U24 merged (batch 8 and later); F01 and F02 units name free-text dependencies today and are not counted as unblocked |
| Contract and mock units of F02 to F25, F27 adapters (I49 to I58) | Free-text coupling or contract naming rule; F28-U01 runs first as a fill-in |
| Spike arms and spikes | S4, S6, S9, S10, S8 H14 and the live Neon smoke stay out; the AWS ceiling is not approved |
| A golangci zero-baseline hygiene unit | Not numbered; a new unit would change the counts (question 4) |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| Follow-up PR (G0) | `db/migrations/platform/*` for the limiter and relay definer functions, `internal/platform/events/ROLES-GRANTS.md`, `tests/roles/*` (listed in its PR) |
| F00-U99 | `Makefile`, `tools/ci/lint-fixtures.sh`, `tools/lint/lockorderlint/unanalysed.allow`, `tools/lint/typedkit/pending.go` |
| F00-U96 | `db/migrations/platform/20260101000600_settings.sql` |
| F00-U66 | `internal/platform/authzepoch/{bump,read}.go`, `db/migrations/platform/20260101000530_authz_epochs.sql`, additive edit of `db.TxInfo` (listed; owner consent) |
| F00-U97 | `internal/platform/ratelimit/pg_store*.go` and tests |
| F00-U98 | `internal/platform/db/neon_realroles_dbtest_test.go` |
| F00-U59 | `tools/lint/definerlint/main.go`, `tools/lint/definerlint/testdata/*.sql` |
| F00-U85 | `db/migrations/platform/20260101000520_consumer_inbox_claim.sql`, `internal/platform/events/inbox.go` (edit, listed) |
| F00-U64 | `internal/platform/audit/{seal,verify,anchor}.go`, `db/migrations/platform/20260101000540_audit_sealing.sql` |
| F00-U29 (PR #34) | `internal/platform/testkit/security/*` |
| Fill-ins | U89 `internal/platform/apperr/typed_missing.go`; U93 `internal/platform/authz/terms_customer.go`; U84 `tools/lint/eventlint/*`; U28 `testkit/seedhooks_default.go`, `testdata/platform/*`, `testkit/mockserver/main.go`; U27 `testkit/conformance/*`; F28-U01 `tools/contract/*` |

No path overlaps among the units. Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go`, `doc.go`, the merged migrations (`20260101000000` to `20260101000515`), `tools/lint/*` (except U99 and U59), `.github/workflows/*`, `go.mod` and `go.sum` (only for a library a unit strictly needs, named in the PR), `catalogs-snapshot/` (the owner syncs it), `contract/*`.
Overlap watch: the migration files are applied in timestamp order and `migrationlint` refuses a file whose timestamp is not above the highest one on main, so the names above are reserved in the intended merge order (U85 520, U66 530, U64 540, U96 600); a PR that merges in another order is renamed by the merger (precedent: U88 moved from `...000320` to `...000505`). U66 replaces the body of `app.set_context`, a definer-owned function: after the ownership change the migration role cannot redefine or re-grant it, so U66 needs an approach reviewed with the U58 design (`SET LOCAL ROLE draqen_definer`, which the migration role holds SET-only) and a failing test first.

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
- Tests: `dbtest` on the real roles; a refusal test that `draqen_system` no longer needs whole-table access to `rate_limit_buckets` (the exception of 01 4.5 test 4 is removed once this merges, in the follow-up or here, stated in the PR).
- Risks: `Subject.KeyID`, `Delta.Batch`, `UsageRow.Batch` stay additive and listed; no new privilege without a spec contract.

### F00-U98 Neon pooler and role suites on the real roles (S, 0.5 d)
- Acceptance: the PgBouncer suite uses the real `app.set_context` and roles; a real `db.begin`, `set_context` and retry-counter test with a counted injected wake failure; the opt-in smoke stays off until the endpoint id is reviewed. PgBouncer runs over the docker network of `dockerargs.Bridge`.
- Tests: suite with `-race -count=3`; the smoke guard refuses a non-spike endpoint; no connection string in any file.

### F00-U59 Definer-function inventory lint (S, 0.5 d)
- Acceptance: CI fails a `SECURITY DEFINER` function that is not in `data-model/01` 3.0.3, lacks `SET search_path`, is executable by PUBLIC, or takes the workspace as an argument outside the PRE list; fails closed with accounting (counts of files and functions analysed; an unparsable migration is exit 2); failing fixtures for each rule.
- Risks: the migration lint of U58 already refuses PUBLIC grants; this lint covers inventory and arguments, not a second copy of that rule.

### F00-U85 Consumer-inbox claim function (S, 0.5 d)
- Acceptance: a claim function takes `pg_advisory_xact_lock(hash(consumer, event_id))` and looks up the current and the previous day partition before `INSERT`; retention days (2 versus 3) decided first; two-connection test with a crash between claim and handler; EXECUTE only for the role the follow-up names; no direct app access to `consumer_inbox`.
- Risks: if the follow-up already ships the inbox claim, this unit shrinks to the cross-day check or is dropped.

### F00-U64 Async audit sealer and verifier (L, 2.0 d)
- Acceptance: the hourly sealer assigns `workspace_seq`, `prev_hash`, `row_hash`, `sealed_at` in batches of 5,000 as `draqen_system` (column grants of U58); `audit.write` stays the only writer; the anchor covers sealed rows only; verification passes after a payload is erased; only the NULL to value update is allowed.
- Tests: tamper tests (flip a byte, delete a row, reorder); crash between seal and anchor; two sealers on one workspace; real roles; `lockorderlint` clean; the sealer never reads a tenant payload beyond the hash inputs.
- Risks: the highest-risk unit of the batch (integrity claim); second review round mandatory; anchor storage through the ObjectStore port only.

### F00-U29 rework of PR #34 (M, 1.0 d)
- Acceptance: the suite passes on the real roles with the 17 table decisions applied; no silent seed failures (the strict primary seed of every table must succeed; a non-strict row shape that violates a CHECK or foreign key is allowed only as a named entry of a pinned skip list, and an unlisted or stale skip fails the suite; a clarification of this criterion made by the assistant in PR #34 round 3: proposal awaiting owner); coverage numbers come from the run (relations seen, rows attacked); each `exempt` row has owner, reason, expiry and a removal test; the IDOR matrix on the U11 fixture (M04) and partition attach and detach are either done or listed NOT DONE.
- Risks: do not widen an allow-list to make the suite green; a role-aware policy check must still fail on a policy for `draqen_app` that does not test the GUC.

## 5. Pre-review self-check (batch 7 version)

Batch 6 produced 121 finding rows in 8 unit PRs (about 45 Blockers; 126 and 47 with PR #48). Items 1 to 44 are unchanged (1 to 19 in `WAVE1-BATCH3.md` section 5, 20 to 28 in `WAVE1-BATCH4.md`, 29 to 36 in `WAVE1-BATCH5.md`, 37 to 44 in `WAVE1-BATCH6.md`). New items from batch 6:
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

Measure again: record findings per PR in the batch 7 merge report; keep the list while the average is above 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, a840573 or later). Docs (read only): <DRAQEN_ROOT>/docs.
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
- Run the SELF-CHECK of section 5 (items 1 to 54) and paste it in the PR body. Write the hostile test of each item first and show it failing without the guard. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main. After your last commit compare the PR body with `git diff origin/main...HEAD` (item 40), including every grant as a table.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE; mark skipped docker, database or Neon tests as skipped.
- Report: PR URL, head SHA, files changed, evidence table, self-check, what already existed on main (item 35), open questions for the owner.
```

## 7. Merge protocol and order

Lessons of batch 6 (record in `review/wave1-batch7/`; sources `review/wave1-batch6/MERGE-REPORT-A.md`, `MERGE-REPORT-B.md`, `MERGE-PROGRESS.md`):
1. **One merger agent with `MERGE-PROGRESS.md` as the lock worked again**; interactions found only at merge: U63 probing as `draqen_app` after U58, stand-ins in U88 and U13, a migration renamed for timestamp order, a `rolesconform` test that stays red by owner decision. Item 36 (run everything on the rebased tree) and item 49 stay.
2. **Run the first failure twice and log the count**; a flake with a cause (item 51) is fixed, not dismissed.
3. **Docker**: `docker system df` and `df -h` before and after each merge job; own prefix; no `docker-clean.sh` on a shared daemon.
4. **A fresh clone of the final main** runs `make catalog-check`, `make gen-platform check-gen`, build, vet, `go test -race ./...`, `make lint-lines`, `make lint-platform`, `make lint-fixtures`, `make test-db` and the eventcat tests; this was not recorded for `a840573`, so batch 7 starts with that run.
5. The merger sets `git config user.email` to the noreply identity in every fresh clone (the global default is a company address).

Order (proposal awaiting owner):
0. The follow-up PR (limiter and relay definer interfaces); not part of the batch, a hard gate for U97, U85, U59.
1. F00-U99 (CI first; every later PR rebases on the final lint behaviour)
2. F00-U85 (`...000520`, after G0; may be absorbed)
3. F00-U66 (`...000530`)
4. F00-U64 (`...000540`)
5. F00-U96 (`...000600`)
6. F00-U98 (tests only)
7. F00-U59 (after G0; reads every definer function on the final tree)
8. F00-U97 (after G0; last of the database units, removes the system-role bucket exception)
9. F00-U29 rework (last; runs on the full combined tree)
Rules unchanged: one merger agent per merge job; `MERGE-PROGRESS.md` is the lock; all PRs rebase onto the current main (force-with-lease); after each merge fetch and confirm the merge SHA equals the tested tree.

## 8. Review protocol, CI, capacity

- Review protocol as batch 6: one independent review per PR (`bedrock-india/global.openai.gpt-6.1-terra`), evidence-first fixes, a **second round mandatory for U64 (integrity), U66 (changes a definer function and the authorization cache key), U97 (limiter on the real roles) and the U29 rework**, and for any PR whose first round has a Blocker in a lint, suite, role or policy; owner decisions recorded as proposals; coordinator cross-PR check on a throwaway branch (the lints, the U29 suite as rebased, the role contract and `roles_conform_test.go` on the combined tree). Reviewers receive the Docker rules and run only with their own prefix.
- CI: only the owner or U99 touches CI files; open (owner): required checks on `main`, the golangci hygiene unit, the catalogue sync policy.
- Capacity: 9 PRs, review capacity 3 a day (U64 and U66 need second rounds): about 4 review days. Implementation: with 9 workers the longest unit is 2.0 days, elapsed about 2 days; with one worker 7.5 session-days. Add about 1 day of batch overhead: about 5 days in parallel, about 9 days single worker. Batch 6 for comparison: 7.0 days of work, 8 PRs plus 4 fix PRs, 121 finding rows, merged in 7 calendar days (Nov 25 to Dec 1) with the CI repair.
- If the owner states less review capacity, drop in this order: the fill-ins, U98, U59, U85, U96, U97, U66; do not drop U99 (it removes the acknowledged lint rows) or U64 without dropping U66 first. The wave 1 critical path stays at 22.0 days; this batch opens U20 (after U96), U69 (after U64) and the platform-kit completion for F01 and F02.

## 9. Owner questions (proposals awaiting owner; at most five)

1. **Batch size and U29.** Approve the 8 units plus the U29 rework (about 7.5 days), or drop to 6 (without U59 and U85)? And approve the 17 per-table decisions of the U29 table list (reviewed policy by default; `exempt` only with owner, reason, expiry and a removal test; who signs the approvals record)?
2. **Migration names.** Approve `20260101000520_consumer_inbox_claim.sql` (U85), `...000530_authz_epochs.sql` (U66), `...000540_audit_sealing.sql` (U64), `...000600_settings.sql` (U96) and, if U65 and U67 join, `...000700_user_cursor.sql`, `...000800_partition_classes.sql`, with the rule that the merger renames a file merged out of order?
3. **U64 now or later, and the definer-function edit.** Include the audit sealer (L, integrity claim, second round) in this batch, and allow U66 to replace the body of `app.set_context` through `SET LOCAL ROLE draqen_definer` plus an additive `db.TxInfo` field (listed in its PR)?
4. **CI hygiene.** Add a numbered unit that fixes the 101 `golangci-lint` findings and re-enables the linter with no baseline file (it would change the unit counts), and make `platform-checks`, `dbtest` and `smallfiles` required checks on `main`?
5. **After the platform kit.** U15, U24, U30 and F27-I02 need Floci or AWS: schedule a Floci spike session (ceiling of the AWS plan unchanged) before the F01 and F02 identity modules, or start F01 and F02 on the database-only parts once U20, U21 and U23 are merged?
