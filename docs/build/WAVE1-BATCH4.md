# Wave 1, Batch 4 proposal

Status: proposal for owner approval. Planning only, no code written.
Baseline: draqen-api main `903c6a5` (F00-U00 to U06, U08, U09, U10, U12, U22, U25, U41, U42, U48, U56, U72, U73, U75 and F27-I47 merged: U00 plus 20 units of batches 1 to 3), draqen-docs synced Nov 23 (batch 25).
Source of units: `python3 tools/work-units/build.py` (1,154 units, 0 problems; batch 25 added U80 to U84).
Rule (as in batches 2 and 3): every dependency in the unit row is a merged unit. Units whose dependency is free text are not counted as unblocked. Units that need Neon, AWS, CDK or the F12 spike, and the `after` units, are left out.

## 1. Selection

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U80 Platform events, sync and audit tables (new, proposal) | - | M | 1.0 | U06, U12 | Closes U12 M02: the real platform schema has no outbox, change_log, workspace_sync, consumer_inbox or audit table, so every U12 `dbtest` ran on a stand-in. Unblocks U07 realism, U14, U58 |
| F00-U07 testkit: testdb, server, seed hooks | - | M | 1.0 | U05, U06 | Root of every DB-backed test; the template database is built with the real runner and U80's tables |
| F00-U11 Visibility composer and layers | - | L | 2.0 | U01, U10 | Consumes `authz.Plan.Terms()` (merged in U10). Unblocks U57 and the list handlers of every module. S8 H14 (Neon parity) stays a pending re-run, it does not block the code |
| F00-U17 Idempotency store and middleware | - | M | 1.0 | U05, U08 | `Deps.Middleware` is merged (U09), so the middleware can mount without editing `Chain`. Crash and takeover matrix needs a real PostgreSQL |
| F00-U18 Entitlements, usage meter, flags | - | M | 1.0 | U02, U05, U12 | Unblocks U19 (rate limit and entitlement middleware), U20 (settings) |
| F00-U40 Detached event emission | - | S | 0.5 | U12 | One new file in the merged `events` package; held back in batches 1 to 3 only for U12 |
| F00-U52 Tenancy lints | - | S | 0.5 | U25, U48 | U48 and U73 are merged; the cache boundary rule becomes a lint instead of a convention |
| F00-U82 `permcat` emits an `authz.Catalog` adapter (new, proposal) | - | M | 1.0 | U03, U10 | Until it lands the authz engine denies every atom (U10 B01 fail-closed). Unblocks the U10 oracle (M10), U11 end-to-end, U19, U23 |

Total: 8 units, 8.0 session-days. One L (U11, 2.0 days) sets the elapsed time. Sizes: five M (U80, U07, U17, U18, U82), one L (U11), two S (U40, U52).

## 2. Held back, with reasons

| Unit | Reason |
|---|---|
| F00-U14 Queue, Postgres adapter, jobs (L) | Needs the `jobs` and `job_kinds` tables (U81, proposal) and the dbtest harness (U07). Batch 5, first L |
| F00-U13 Relay, consumer, inbox | Needs U14 |
| F00-U15 SQS and Lambda adapters, U16 Scheduler | Need U13 and U14 |
| F00-U19 Rate limit and cost, U20 Settings, U21 Config engine | Need U18 (and U14 for U21); batch 5 |
| F00-U23 Bootstrap and module wiring, U24 binaries | Need U11 to U22 merged; later |
| F00-U62 `NextSyncID` helper and lock-order lint, U63 | Its `dbtest` needs the `workspace_sync` table (U80) on main; batch 5. First candidate to add if a worker is free |
| F00-U65 per-user cursor, U67 partition job | Add migrations named `0008_`, `0010_`; the runner takes `<yyyymmddHHMMSS>_name.sql`. The naming decision (section 9, item 5) comes first |
| F00-U76 shared registry decoder | Touches all three generator mains, as U82 does for permcat. Do U76 after U82 so the diffs do not collide; batch 5 |
| F00-U77 CI wiring (generate, then `-check`), U78, U79 | U77 edits the Makefile (shared hotspot, owner's own small CI PR, with the batch 3 evidence added to its row). U78 needs F28-U01. U79 edits `db/open.go`, `fanoutfakes.go` and `testkit/cacheboundary.go`, which U07 and U52 read; batch 5 |
| F00-U81 Platform runtime tables (new, proposal) | Needs the owner's choice between one table unit and per-unit migrations (section 9, item 4). Not before U14, U17, U18 are written; the batch 4 PRs of U17 and U18 load the DDL from `db/ddl/` for their `dbtest`s and say so |
| F00-U83 credential `expires_at` in `reqctx` | Edits a frozen type; needs the owner's approval first (section 9). S 0.5 |
| F00-U84 events lints | S 0.5; low value until more call sites exist. Fill-in candidate |
| F00-U43 TenantResolver, U44 db.Router | Control-store schema and multi-company runtime; U44 and U55 stay behind the AWS and Neon spikes. U43 after U07 and U80 |
| F00-U55 Neon specifics, U58 to U60, U64, U66, U68 to U70 | U55 needs Neon; U58 depends on U55; the rest depend on U58 |
| F00-U57 oracle suite | Needs U11 to have something to test; batch 5 |
| F27-I02 roles migration, I50, I51, I54, I56, I58 | I02 is gated by spike S4 (AWS sandbox); the adapters need provider SDKs (AWS, GCP, OCI, Vault, local files). I59 (provider imports lint, S) is eligible but low value without an adapter |
| F28-U01 contract merge tool | U75 and U56 are merged, so it is unblocked. Held out of this batch only for capacity (it is the first fill-in; it must run before U78) |
| F02-01, F03-01, F04-U01, F06-17, F07-U01, F08-U01, F09-01, F12-U02, F23-U1, F25-U02, F28-U40 contract and mock units | They depend only on U04 (or U56), but they are feature contract files with free-text coupling (naming rule, renames of `f21-data.yaml` and `f22-*.yaml`, O12) and no platform handler yet. They start when F28-U01 has merged and the contract naming rule is confirmed |
| F12-U00 collab spike | Excluded by instruction |
| All F01 to F26 and F29 units with free-text dependencies | Their real dependencies (tables, services of other features) are not merged |
| The 16 `after` units | Not counted for the first release |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U80 | `db/migrations/platform/20260101000100_events_sync_audit.sql` and its test (names follow the runner's timestamp form; section 9 item 5) |
| F00-U07 | `internal/platform/testkit/{testdb,server,actor,clockfake,seedhook}.go`, `internal/testkit/README.md` |
| F00-U11 | `internal/platform/visibility/{composer,l1_teams,l1c_org,l2_member,l3_permission,temp_join,override,register}.go`, `internal/platform/visibility/entities.yaml` and tests |
| F00-U17 | `internal/platform/idempotency/{store,hash,scope}.go`, `internal/platform/router/mw_idempotency.go`, `internal/platform/versioning/check.go` and tests |
| F00-U18 | `internal/platform/entitlements/{service,resolve,cache,alias}.go`, `internal/platform/usage/{meter,buffer,flush,thresholds}.go`, `internal/platform/flags/{service,hash,variant}.go` and tests |
| F00-U40 | `internal/platform/events/detached.go` and its test (a new file in the U12 package; no edit of a U12 file) |
| F00-U52 | `tools/lint/tenantctxlint/*`, `tools/lint/cachekeylint/*` (code, `testdata/`) |
| F00-U82 | `tools/gen/permcat/emit_catalog.go` and its test; generated `internal/gen/permcat/` stays uncommitted |

No path overlaps. Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go` and `doc.go` of merged units, `testkit/fakes*.go`, `testkit/authfakes.go`, `testkit/cacheboundary.go`, `internal/platform/db/*`, `internal/platform/events/*` (except the new file of U40), `internal/platform/authz/*`, `internal/platform/router/*` (except the new `mw_idempotency.go` of U17), `tools/gen/{eventcat,registries,routes}`, `tools/lint/*` except the two lints of U52, `contract/*`.
Shared hotspots out of every PR: `Makefile`, `.github/workflows/*`, `go.mod` and `go.sum` (a PR may touch them only for a library the unit strictly needs, named in the PR). `tools/lint/allow.baseline` stays at 4: no unit adds an allow-list row.
Overlap watch: U07's template database applies the real migrations (U06 runner), so U80 must be on main before U07's tenant-table check means anything; U07 ships a fixture-table test so it proves the FORCE RLS refusal even when no platform tenant table exists. U17 and U18 write to tables that are not yet in `db/migrations/` (U81 is held): their `dbtest`s load the DDL from `db/ddl/` and each PR states this. U82 reads `catalogs/`; the generated `authz.Catalog` is not committed, so the PR states the `go run` it needs. U11 registers `entities.yaml` (format fixed in batch 2), which `visibilitylint -require-registry` starts to require when U77 lands.

## 4. Per-unit cards

Common rules for every implementer (also in the prompt of section 6):
- Repo: <DRAQEN_ROOT>/draqen-api (own worktree, never the main checkout). Docs repo (read only): <DRAQEN_ROOT>/docs.
- Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>`; check `git config user.email` before commit and `git log --format='%ae %ce'` before push.
- One PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`. Do not merge. Touch only the unit's files.
- Conventional commits, files at most 150 lines (`make lint-lines`), `go build ./... && go vet ./... && go test -race ./...` and the six `tools/lint` commands plus `migrationlint` before opening the PR; no new allow-list row.
- Evidence first: the PR body lists each acceptance criterion with command and pasted output, plus the self-check of section 5. Unproven means NOT DONE.
- Frozen signatures do not change. If one is wrong, stop and report with the spec text.
- Every command that can wait (docker, database, network, generators) runs with a timeout (section 7).
- No secrets, company names, account IDs, real domains.

### F00-U80 Platform events, sync and audit tables (M, 1.0 d)
- Branch `wave1/f00-u80-events-tables`. Deps U06, U12. Unblocks U07 (realistic template), U14, U58, U62.
- Acceptance: one expand file creates `outbox`, `outbox_relay_state`, `change_log`, `workspace_sync`, `consumer_inbox`, `audit_log` and the function `audit.write()` as data-model 06 and `db/ddl/` define them; every table with `workspace_id` has RLS enabled and forced, `unique(workspace_id, id)` and composite FKs; `migrationlint -base origin/main` and `migrate.Load` pass; the U12 `dbtest` suite (build tags `dbtest` and `eventcat`) runs on the migrated schema instead of the stand-in and passes; `Unit` rollback leaves no rows (re-proved on the real tables).
- Tests: the U12 dbtests rewired to the real schema (the only edit of an existing test is the schema loader, listed in the PR), RLS refusal for a foreign workspace, a lint negative run on a copy of the file with `FORCE` removed.
- Risks: the DDL under `db/ddl/` is a patch set, not an ordered migration; copy only what the platform schema needs and keep it expand-only. File names use `<yyyymmddHHMMSS>_name.sql`, not `0002_`; the grants to `draqen_app` and `draqen_system` belong to the roles migration (U58 or F27-I02), not to this file. `audit.write()` is `SECURITY DEFINER` only if data-model 01 4.5 lists it (check the inventory).

### F00-U07 testkit: testdb, server, seed hooks (M, 1.0 d)
- Branch `wave1/f00-u07-testdb`. Deps U05, U06. Unblocks every DB-backed unit test (the row names U08 and U10; also F28-U24).
- Acceptance: `testdb.New(t)` clones a template database (built once with the U06 runner) as `draqen_app` (NOBYPASSRLS) and fails when any tenant table lacks FORCE RLS; `Server` serves the router with fakes through `Deps.Middleware`; actor builders for each member type; under 2 s per test with the template.
- Tests: a template-clone test, a fixture table without FORCE (refused), a fixture table with it (accepted), a privileged DSN refused (superuser, BYPASSRLS, owner role), parallel clones do not share state (`-race -count=3`), server test with the U09 fake Authenticator, skipped (not passed) when docker is absent.
- Risks: the DEC-1 roles are not created by any merged migration (U58 and F27-I02 are gated). The card therefore bootstraps the roles it needs in a throwaway cluster from a test-only SQL string and marks that as unapproved; it never runs against a shared database. The clone must reset role and GUCs. A template left behind after a failed run must be reaped.

### F00-U11 Visibility composer and layers (L, 2.0 d)
- Branch `wave1/f00-u11-visibility`. Deps U01, U10. Unblocks U57, F04-U05 and the list handlers.
- Acceptance: as the row: composed SQL equals golden for 12 actor archetypes x 4 entities (effective-team-set and pinned-team forms, constant `workspace_id` in every subquery, the customer and guest two-branch UNION of 01 4.4); compile cost <= 0.003 ms and no per-row SQL function; `security.actor_context` memoised per `(ws, uid, roles_epoch, authz_epoch)`; fixed layer order; temp-table degrade above 24 clauses or 500 ids; `DenyAll` path; `EXPLAIN` test on the `large` seed shows index use; L1b and customer providers pluggable via fakes.
- Tests: golden SQL, a property test that `Composed` agrees with `authz.Can` on a generated population (reads `Plan.Terms()`), the `DenyAll` and trivial paths, `EXPLAIN` under `dbtest`, `-race -count=3`.
- Risks: the highest correctness surface of the batch (a leak is a data disclosure). Fail closed: an unknown term kind, column or layer denies. Memoised data must be keyed by the epoch pair and never outlive a revocation (batch 3 class). Terms of a deny group are negated: test both signs. U10's engine denies every atom until U82 lands, so the property test uses the in-package fake catalogue and says so.

### F00-U17 Idempotency store and middleware (M, 1.0 d)
- Branch `wave1/f00-u17-idempotency`. Deps U05, U08. Unblocks U23 and every POST handler.
- Acceptance: the RULE-13 matrix (replay, key reuse, in-progress, 5xx release, replay over 64 KB unavailable, cross-workspace and cross-credential isolation, reveal-once never written) and the crash and takeover matrix of the row (lease, `ErrClaimLost` fencing on Checkpoint, Complete and Release, `Extend`, checkpoint before Seal, real-crash test on PostgreSQL); `Idempotent-Replay` header; canonical request hash (JCS body, route template, path parameters); `expected_version` helper answers 409 with the current version.
- Tests: the matrix as table tests with the fake store, the PostgreSQL crash test under `dbtest` (DDL from `db/ddl/`, stated in the PR), the middleware mounted through `Deps.Middleware` in the U09 harness.
- Risks: replay answers must be re-read under the caller's predicate (an issue deleted or narrowed in between answers 404); never store a secret in `idempotency_keys` (grep test). The middleware must fail closed when the store errors on a write route. A replay served after revocation of the credential is the "cache outliving revocation" class: re-run authz on replay.

### F00-U18 Entitlements, usage meter, flags (M, 1.0 d)
- Branch `wave1/f00-u18-entitlements`. Deps U02, U05, U12. Unblocks U19, U20.
- Acceptance: resolution order override, license, plan, default; fail closed; alias lookup; usage buffer flushes on size, time and shutdown; threshold events idempotent (IK); flag rollout stable (golden hashes).
- Tests: order table, unknown key denies, buffer flush on each trigger with a fake clock, shutdown flush, threshold event emitted once under a retry, golden hash vector for flag variants, `-race -count=3 -shuffle=on`, a goroutine leak test for the buffer.
- Risks: caches outlive revocation: an entitlement cache entry must be re-checked or bounded by the next config epoch (no TTL alone); a missing key or plan row denies (fail closed by omission). The meter must not block the request path; a full buffer drops with a counter, never blocks and never grows without bound.

### F00-U40 Detached event emission (S, 0.5 d)
- Branch `wave1/f00-u40-detached`. Deps U12.
- Acceptance: `events.EmitDetached(ctx, db, ev)` opens its own short transaction through `db.WithTx`, writes outbox (and change_log when `ev.Change` is set) with the same validation as `Unit.Emit`, never blocks the caller (timeout 500 ms), counts failures (`events_detached_failed_total`), optional `DedupeKey` with TTL 10 s suppresses repeats; the caller's rollback leaves the event stored once.
- Tests: caller tx rolled back and event stored once (`dbtest`, after U80 or on the DDL), timeout path, dedupe under concurrency, no goroutine left after timeout (leak test), the failure log carries type and code only.
- Risks: it uses the merged `Unit` (one per transaction, flushed by the pre-commit hook), so it must not start a Unit on the caller's Tx. The dedupe map needs a bound and an expiry (unbounded growth is the class). A timeout must cancel the work, not abandon a goroutine.

### F00-U52 Tenancy lints (S, 0.5 d)
- Branch `wave1/f00-u52-tenancy-lints`. Deps U25, U48.
- Acceptance: `tenantctxlint` flags mutable package-level variables and `init()` writes holding request or tenant data; `cachekeylint` rejects cache keys not built by `tenantcache.Key` or `MustKey`; positive and negative fixtures; zero violations on the repo (no new allow-list row).
- Tests: per-rule fixtures with the bypass forms of self-check item 13 (alias import, dot import, shadowing, key held in a variable, constant folding, split string, string concatenation, `fmt.Sprintf` building `t:` keys, error key from `IsErrorKey` accepted by mistake); malformed input does not panic and fails closed.
- Risks: lint false negatives are the largest recurring class of batch 2 (U25 M01 to M09). Run the lints on the real tree after rebasing: the cache boundary of U48 and `testkit/cacheboundary.go` are the first customers.

### F00-U82 `permcat` emits an `authz.Catalog` adapter (M, 1.0 d)
- Branch `wave1/f00-u82-permcat-catalog`. Deps U03, U10. Unblocks U19, U23 and the U10 oracle (M10).
- Acceptance: the generated registry implements `authz.Catalog` (`Info`) with entitlement, setting gate, audit, baseline, instance, protected, member types and `api_scope` for each of the 438 atoms (count printed); a row without member types or scope fails the generator with file:line; U10's 300-case table and the real-catalogue test run on it; `-check` stable after generation.
- Tests: counts against `catalogs/permissions.md` plus addenda, a negative catalogue fixture per missing column, deterministic output, a test that `authz.New(Deps{Registry: gen})` no longer denies a known atom, and still denies an unknown one.
- Risks: it edits the U03-owned generator by adding a file (the PR names it). Generated Go is not committed, so the PR states the `go run` and the pinned docs revision. An atom the catalogue marks instance-only must keep the instance gate (U10 M06 test).

## 5. Pre-review self-check (batch 4 version)

What happened in batch 3: independent review found real issues in 7 of 7 PRs, 77 findings (18 Blockers) against about 64 (4 Blockers) in 8 PRs in batch 2 and about 32 in 5 PRs in batch 1: 11.0 per PR (U06 17, U10 18, U09 11, U12 10, U22 9, U48 8, U75 4). The batch 3 list (19 items) did not bring the average below 6, so it stays and is extended. About 56 findings were fixed inside the PR with a failing test first; about 21 were owner decisions, docs or cross-PR items. Four new classes recur and are now named. The most serious findings were all one of these shapes, and each had passing happy-path tests.

Items 1 to 19 as in `WAVE1-BATCH3.md` section 5 (unchanged: frozen signatures, spec text per identifier, race and aliasing, closed lists, real catalogue input with counts, defaults per mode, acceptance map, cross-PR calls, hygiene, privileged-role refusal, secrets never in output, fail-closed defaults, lint false negatives, undeclared types, spec-cited signatures, error codes, lifecycle and concurrency, interaction with merged code, evidence quality).

New items, one per recurring defect class of batch 3:
20. **Fail open by omission** (U09 B01, U10 B01 and M13, U22 B01). Every guard that relies on a caller or a sibling middleware doing its part must default to deny when that part is missing: a route without the auth proof, an atom without catalogue metadata, a registry that is not the richer interface, a nil or typed-nil dependency, a string key not on the allow-list. Test the omission itself (leave out the middleware, the catalogue column, the allow-list entry), not only the wrong value. Prefer an allow-list to a deny-list.
21. **Caches that outlive revocation** (U10 B02 and B03, U48 B01 and B02, U12 B02). For every cache, memo, fence or key, name the event that must end its life (expiry of a membership or credential, shred, rotate, epoch bump, view-as target change), the bound on its age, and a test that performs the event and expects the next read to miss. A load that started before the event must not publish after it (fence token). A cache that is cleared on one process is not cleared on the others: test with a second instance over the shared store.
22. **Redaction by deny-list** (U22 B01 and B02, M01). A redactor that matches known-bad patterns is a bypass waiting to happen (title, body group, attribute key, cookie tail, foreign error text, span attribute, metric dimension). For every sink (log, span, metric, error text, panic payload, problem body) the policy is an allow-list of keys and value shapes; arbitrary text is omitted. The PR lists each sink and the test that feeds it a marker secret and a customer-text field.
23. **Lint bypass cases** (U06 B01, B02, M01 to M09). Every rule is tested with: quoted identifier, mixed case, qualified name, comment inside the statement, multi-statement file, dollar-quoted body, `IF NOT EXISTS`, `CREATE ... AS`, `INHERITS`, `ALTER` of an existing object, role options in odd order. A statement the tool cannot classify is refused, never skipped. Add the rule's negative fixture for each bypass.
24. **Cross-process and cross-transaction effects** (U12 B01 and B02, U06 M04 and M05, U48 B01). State that must survive a crash or be visible to a second process (staged events, dirty flags, INVALID indexes, shred) is tested with two connections or two processes and with a failure injected between the steps: kill after stage and before flush, kill after the first notx statement, second instance after shred. In-memory registries keyed by transaction are suspect: keep the state on the transaction object.
25. **Unflushed staging** (U12 B01: outbox rows lost). Anything staged in memory (events, usage, audit, metrics, checkpoints) needs a named flush point, and a test that omits the explicit call and still finds the data persisted or the commit refused. Buffers have a bound, a shutdown flush and a drop counter.
26. **Import cycles forcing adapters** (U10 B01 optional `Catalog`; U09 testkit fakes; U22 span provider). When a frozen interface cannot carry data the new code needs, a side interface is added and an old implementation silently lacks it. List each such side interface, the types that do not implement it, and the test that proves the missing implementation denies or errors. The additive edit and the follow-up unit are named in the PR.
27. **Proof that a repro fails on the unmodified head** (batch 3 evidence quality: reviewer repros failed on every PR head). Before the PR, write the hostile test for each item above and show it failing on a build with the guard removed.
28. **Command discipline** (merge process, section 7). Long commands (docker, `go test -race ./...`, generators, `git push`) run with an explicit timeout and the PR body shows the exit code; a hung command is reported, not retried silently.

Measure again: record findings per PR in the batch 4 merge report. Keep the list while the average is above 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, 903c6a5 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH4.md (your card, sections 4 and 5), features/F00-platform-kit.md (your unit row, 2.2 and 16.2), docs/repo-layout.md, docs/testing-strategy.md, docs/ci-cd.md, review/wave1-batch3/MERGE-REPORT.md and the RESOLUTION files of batches 1 to 3 (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly. Do not change a signature; if one is wrong, stop and report with the spec text.
- Files at most 150 lines. Run go build, go vet, `go test -race -count=3 ./...`, the six tools/lint commands, migrationlint and `make lint-lines` before pushing. No new allow-list row. Use an explicit timeout for each long command.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows.
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text.
- Run the SELF-CHECK of section 5 (items 1 to 28) and paste it in the PR body. Write the hostile test of each item first and show it failing without the guard. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE; mark skipped docker or database tests as skipped.
- Report: PR URL, head SHA, files changed, evidence table, self-check, open questions for the owner.
```

## 7. Merge protocol and order

Lessons of batch 3 (record, `review/wave1-batch3/MERGE-REPORT.md` and `MERGE-PROGRESS.md`): a second merger agent acted on the same PRs at the same time as the first (rebases of the U10 and U48 branches, the merge of U12 and U48). The outcome was benign and was verified from a fresh clone of main (build, vet, `test -race`, `make lint-lines`, all lints, dbtests, noreply authorship), but nothing in the process prevented it, and the merge report could not say who merged what. A stale lease rejected one push (#15) and GitHub merged the PR at its remote head; one API call timed out and was retried; one first-run `-race` failure was not reproduced. Rules for batch 4:
1. **One merger agent per merge job.** The coordinator names it; no other agent rebases, force-pushes or merges a PR of the batch. A second agent that finds merge work in progress stops and reports.
2. **`MERGE-PROGRESS.md` is the lock.** Before each action the merger appends one line (PR, action, result, SHA) and re-reads it; it reads the file and `git ls-remote` before touching a branch. A PR already merged or already rebased by someone else is verified, not repeated.
3. **Every long command has a timeout** (docker, `go test -race ./...`, generators, `git push`, `gh` calls); a timeout is logged and retried once, then reported.
4. After each merge: fetch, confirm the merge SHA equals the tested tree (stale lease check), then continue. After the last merge: fresh clone, build, vet, `test -race`, `make lint-lines`, the lints, dbtests, generation then `-check`, spectral.

All PRs rebase onto the current main before merge (force-with-lease). Order, smallest and most depended-on first:
1. F00-U80 (migration only; U07 and U40 dbtests need it)
2. F00-U07 (testkit; rebuild the template on U80's tables)
3. F00-U52 (lints; run on the tree with U07 in)
4. F00-U40 (events; rerun the dbtest on U80)
5. F00-U82 (generator; rerun the U10 table on it)
6. F00-U18 (entitlements; rerun `-race -count=3`)
7. F00-U17 (idempotency; mounts through `Deps.Middleware`)
8. F00-U11 last (largest; consumes the generated catalogue and `Plan.Terms()`)

## 8. Review protocol, CI, capacity

- Review protocol as batch 3: one independent review per PR (`bedrock-india/global.openai.gpt-6.1-terra`), evidence-first fixes, at most one re-review, owner decisions recorded as proposals, coordinator cross-PR check on a throwaway branch.
- CI: no new CI work inside units. Open (owner): generators need generation before `-check` (U77), the docs checkout pinned for `eventcat`, `permcat` and now U82, `-require-registry` after U11, `migrationlint -base origin/main`.
- Capacity: 8 PRs, review capacity 3 a day (1 to 2 for the L): about 3 review days. Implementation: with 8 workers the longest unit is 2.0 days, elapsed about 2 days; with one worker 8.0 session-days. Add about 1 day of batch overhead (review, fix round, merge, docs sync): about 4 calendar days in parallel, about 9 days single worker. Batch 3 for comparison: 10.0 days of work, 7 PRs, 77 findings.
- If the owner states less review capacity, drop in this order: U52, U40, U82 (U10 keeps denying until it lands, so keep it if U11 or U19 follow), U18. Do not drop U80 or U07 (they gate the DB-backed test path).
- Wave 1 critical path stays at 22.0 days (16 units, through F20 and F29); batch 4 moves the F00 chain U07, U11, U17, U18 forward and opens U14, U19, U20 and U57 for batch 5.

## 9. Decisions needed (proposals, nothing is decided without the owner)

1. **Batch size**. Approve 8, or drop to 7 (without U52) or 6 (also without U40).
2. **New units U80 and U82** (proposals from the batch 3 sync): approve ids, sizes and their place in the batch, or move them to batch 5 (then U07 runs on a fixture schema only and U10 keeps denying every atom).
3. **U83 (credential `expires_at` in `reqctx`)**: approve the additive field on a frozen type, then add it to batch 5; until then U10 cannot bound a plan by credential or share expiry. Share-level clamp (U10 B04) needs the same decision.
4. **Where the platform runtime tables live (U81)**: one unit (proposal, M) or each unit adds its own migration under `db/migrations/platform/`. U17 and U18 use `db/ddl/` for their dbtests until you choose.
5. **Migration file naming**: the runner takes `<yyyymmddHHMMSS>_name.sql`; U58 to U70 use `0006_` to `0012_` names. Proposal: rename them to timestamps (docs only), keep the order.
6. **Lock key and role name** (U06): F00's `hashtext('draqen-migrate')` and `draqen_migrate` or `draqen_owner` as built; ci-cd.md, A09 and F27 now say so; confirm, then add a cross-entry-point test.
7. **Carried open items** (from batches 2 and 3, all proposals awaiting owner): U10 B04, M04, M05, M08 to M12; U12 B03 (revoke needs F17 fields), M01, M03, M05; U48 M04 GCM nonce budget (recommend per-message subkeys); U22 M03 (per-metric dimension schemas) and M06, email hash as keyed HMAC; U06 `CLI.Open` type; U09 `workspace_inactive`, `app_user` and `share_link` on `/v1/*`, `is_admin` from identity, auth entry point (U05 M06), `Router.Probe`; `lintkit` and the baseline 1 to 4; scheduler timeouts; M04 gate schema; U03 `Topics`; 30 s fan-out default; `MustKey` in the spec.
