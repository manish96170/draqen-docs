# Wave 1, Batch 3 proposal

Status: MERGED Nov 23 2026 into `draqen-api` main `903c6a5` (all 7 units; `review/wave1-batch3/MERGE-REPORT.md`, DECISIONS-ANSWERED batch 25). The text below is the original proposal.
Baseline: draqen-api main `bdf8ce6` (F00-U00 to U05, U08, U25, U41, U42, U56, U72, U73 and F27-I47 merged), draqen-docs synced Nov 23 (batch 24).
Source of units: `python3 tools/work-units/build.py` (1,149 units, 0 problems; batch 24 added U75 to U79).
Rule (as in batch 2): every dependency in the unit row is a merged unit. Units whose dependency is free text ("01 tables", "F3 kit") are not counted as unblocked.

## 1. Selection

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U06 Migration runner and lint | - | L | 2.0 | U05 | Root of the schema path; unblocks U07 testdb (and with it every DB-backed test), U50, U65 |
| F00-U09 Auth and tenancy middleware | - | M | 1.0 | U02, U05, U08 | Next link of the request chain; unblocks U17, U19 |
| F00-U10 authz engine | - | L | 2.0 | U02, U03, U05 | Heart of access control; unblocks U11 and the handlers of every module. Includes the `Plan.Terms()` accessor (decision in section 9, proposal) |
| F00-U12 events.Unit, outbox, change_log, sync id | - | L | 2.0 | U02, U03, U05 | Every write path emits events through it; unblocks U13 and the outbox relay |
| F00-U22 Observability | - | M | 1.0 | U02, U05 | Logger, EMF metrics, tracing; U18 and U19 wait for it |
| F00-U48 Tenant KMS and cache keys | - | M | 1.0 | U42, U05, U73 | Both interface PRs behind it are merged (I47 keybox, U73 key); unblocks U43 and U44. Fakes only, no AWS |
| F00-U75 Contract dedupe | - | M | 1.0 | U04, U56 | Follow-up unit of batch 2 (U56 M01/M02); must land before F28-U01 |

Total: 7 units, 10.0 session-days. Three L, four M. Two L units of 2.0 days run in parallel and set the elapsed time.

## 2. Held back, with reasons

| Unit | Reason |
|---|---|
| F00-U07 testdb and server | Needs U06 merged (its own dependency). First unit of batch 4 |
| F00-U11 Visibility composer | Needs U10 (row: U01, U10). The accessor is decided now (section 9) so U11 can start from the merged U10 in batch 4 |
| F00-U17 Idempotency store and middleware | Needs the `Deps.Middleware` wiring from U09 (section 9) and a real database test (U07). Batch 4 |
| F00-U43 TenantResolver, U44 db.Router | Control-store schema needs U06 and U07; multi-company runtime. Batch 4 or later; U44 runtime and U55 Neon specifics stay behind the AWS and Neon spikes |
| F00-U55 Neon DB mode specifics | Needs Neon (external service) and spike results; hook points are in U05 |
| F00-U57 Visibility oracle suite | Needs U11 to have something to test |
| F00-U62 NextSyncID helper and lock-order lint, U65 per-user cursor, U67 partition job | Touch the same sync-id and migration surface as U12 and U06 (`syncid` package, `db/migrations/platform/`); start after both are on main to avoid a naming race |
| F00-U76 shared registry decoder | Low risk to wait; rides batch 4 (S, 0.5). First candidate to add if a worker is free |
| F00-U77 CI wiring, F00-U79 allow-list burn-down | U77 touches workflows and the Makefile (shared hotspot, owner's own small CI PR). U79 edits `testkit/cacheboundary.go`, which U48 may use; start after U48 is merged |
| F00-U78 spectral baseline | Needs F28-U01 (merged file to measure) |
| F28-U01 contract merge tool | Must follow U75 (batch 2 U56 M01/M02) |
| F28-U24 MCP reference resolver | Needs services 01, 02, 03 and a Postgres for its EXPLAIN test |
| F27-I50, I51, I54, I56, I58 adapters | Need real providers or provider SDKs; wait for the AWS and Neon spikes (W0b) or the owner |
| F27-I59 (lint: no provider SDK outside adapters) | S, deps merged; low value until an adapter exists. Batch 4 |
| F12-U00 collab spike | Excluded by instruction |
| All F01 to F26 and F29 units with free-text dependencies | Their real dependencies (tables, services of other features) are not merged |
| The 16 `after` units | Not counted for the first release |

## 3. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U06 | `internal/platform/migrate/{runner,plan,checksum,notx,lock,bootstrap,cli}.go`, `tools/lint/migrationlint/{main,rules,classify}.go`, `db/migrations/modules.yaml`, `db/migrations/platform/20260101000000_schema.sql` and tests |
| F00-U09 | `internal/platform/router/{mw_auth,mw_tenancy}.go`, `internal/platform/tenancy/resolve.go`, `internal/platform/testkit/authfakes.go` (fake Authenticator and WorkspaceResolver); additive edit of `router/iface.go` for `Deps.Middleware` (section 9) |
| F00-U10 | `internal/platform/authz/{can,gates,ceiling,credential,assign,scopematch,deny_allow,open_default,plan,snapshot,explain,cache,require}.go` and tests; additive `Terms()` on `Plan` in `authz/iface.go` and in `testkit/fakes_plan.go` (section 9) |
| F00-U12 | `internal/platform/events/{unit,emit,envelope,ik,spill,change,audit,validate}.go`, `internal/platform/syncid/allocate.go`, `internal/platform/outbox/alias.go` |
| F00-U22 | `internal/platform/obs/{logger,metrics_emf,tracing,level,redact,reload}.go` |
| F00-U48 | `internal/platform/tenantkms/{provider,envelope,context,rotate,shred}.go`, `internal/platform/tenantcache/key.go` (cache boundary helper only, see card) |
| F00-U75 | `tools/gen/routes/{refs,merge}.go`, `tools/gen/routes/testdata/refs/*`; the dedupe edit of `contract/platform.yaml` (U04-owned, edited with U04's consent) |

No path overlaps. Read-only for everybody: every `iface.go`, `router_iface.go`, `api.go` and `doc.go` of merged units except the two additive edits named above, `testkit/fakes*.go` except `fakes_plan.go` (U10), `contract/common.yaml`, `contract/_base.yaml`, `tools/gen/{eventcat,permcat,registries,catverify}`, `tools/lint/*` except `migrationlint` (U06), `internal/platform/db/*` (U05; U06 uses it, does not edit it).
Shared hotspots out of every PR except as noted: `Makefile`, `.github/workflows/*`, `go.mod` and `go.sum` (expected touch: U06 for SQL parsing). `tools/lint/allow.baseline` stays at 4: no unit adds an allow-list row; a new finding is fixed, not allow-listed.
Overlap watch: U12 and U10 read generated catalogues (`internal/gen/eventcat`, `permcat`); generated Go is not committed, so each PR states the `go run` it needs and CI runs the generators first (U77). U12 tests use a `dbtest` build tag and a throwaway docker postgres:16 as U05 did (reported as skipped when docker is absent); the DDL comes from `db/ddl/`, U06 owns the platform schema file.

## 4. Per-unit cards

Common rules for every implementer (also in the prompt of section 6):
- Repo: <DRAQEN_ROOT>/draqen-api (own worktree, never the main checkout). Docs repo (read only): <DRAQEN_ROOT>/docs.
- Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>`; check `git config user.email` before commit and `git log --format='%ae %ce'` before push.
- One PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`. Do not merge. Touch only the unit's files.
- Conventional commits, files at most 150 lines (`make lint-lines`), `go build ./... && go vet ./... && go test -race ./...` and the six `tools/lint` commands before opening the PR; no new allow-list row.
- Evidence first: the PR body lists each acceptance criterion with command and pasted output, plus the self-check of section 5. Unproven means NOT DONE.
- Frozen signatures do not change (exceptions: the two additive edits of section 3, each listed in its PR). If one is wrong, stop and report with the spec text.
- No secrets, company names, account IDs, real domains.

### F00-U06 Migration runner and lint (L, 2.0 d)
- Branch `wave1/f00-u06-migrate`. Deps U05. Unblocks U07, U50 and every module migration.
- Acceptance: applies expand files in module topological order on an empty database; a checksum mismatch aborts; a `-- +notx` file marks dirty then clears; `repair` works; a contract file is refused while the gate is not satisfied; `migrationlint` rejects `DROP` in expand files, edited merged files, and a tenant table without RLS, FORCE and composite FKs.
- Tests: table tests for plan order, checksum, notx, repair; lint fixtures (positive and negative, one per rule, with bypass forms: comment, quoted identifier, mixed case, multi-statement file); a `dbtest` run against postgres:16 for apply on an empty DB. Migrations connect with the `draqen_migrate` DSN only (never a request pool).
- Risks: the F00 text names `pg_query_go` (cgo) for statement classification; a new dependency that needs the owner's approval (section 9). Without approval the card builds a conservative tokenizer that fails closed on anything it cannot classify. Never edit a file already on main (git diff against base).

### F00-U09 Auth and tenancy middleware (M, 1.0 d)
- Branch `wave1/f00-u09-auth-tenancy`. Deps U02, U05, U08. Unblocks U17, U19.
- Acceptance: workspace from header or token, mismatch 403; suspended workspace blocked except allow-listed routes; instance routes carry no workspace; view-as write blocked; 12 fake-based cases.
- Tests: table tests, one per case; golden problem+json for 401, 403 mismatch, suspended; fake `Authenticator` and `WorkspaceResolver` in `testkit/authfakes.go`.
- Risks: wiring uses the proposed additive `Deps.Middleware` (section 9); if the owner declines, U09 edits `Chain` in `mw_problem.go` and U08's review notes apply. `mw_auth` refuses an unauthenticated request on a non-public route (fail closed); a nil `Authenticator` is a boot error, never "allow". `is_admin` comes from identity only (U05 M05 open item). The workspace header is untrusted: compare it to the token's workspace before any query.

### F00-U10 authz engine (L, 2.0 d)
- Branch `wave1/f00-u10-authz`. Deps U02, U03, U05. Unblocks U11 and the handlers of every module.
- Acceptance: passes the 300-case decision table (RULE-5); `Plan` and `Can` agree (property test); snapshot cache keyed by version, TTL cap 60 s; explain payload shape; denied `security` atoms audited via `AuditOnly`; `Plan.Terms()` per section 9.
- Tests: the decision table as data, property test, cache epoch tests (an entry is served only when the epoch pair of the transaction equals it), `ErrNoTxContext` outside a transaction, explain golden, `-race -count=3`.
- Risks: largest correctness surface of the batch; unknown atoms must deny; every closed list (steps, reasons, member types) compared with the spec by a test. `Require` renders 404 or 403 through `apperr`; extensions `why` only for holders of `authz.explain.self`. `Invalidate` must not race.

### F00-U12 events.Unit, outbox, change_log, sync id (L, 2.0 d)
- Branch `wave1/f00-u12-events`. Deps U02, U03, U05. Unblocks U13 (relay) and every write path.
- Acceptance: as the row: one transaction, N events, one `sync_id`, ordered `seq`; rollback leaves no rows; change_log coalescing RULE-12; unknown type, missing IK or foreign workspace rejected; payload over 200 KB spills via the fake object store; F04, F10, F13 and F15 aliases compile; `sync_id` allocated last, no I/O between allocation and commit, commit-order property test with 50 concurrent writers; `SyncAllocMs` metric.
- Tests: fakes for unit tests, `dbtest` (postgres:16) for the concurrency property test, a test that no I/O sits between allocation and commit.
- Risks: the schema comes from the data-model DDL (`db/ddl/`), not from U06 (not merged), so integration tests load the DDL directly and say so. Events validate against the generated `eventcat` set, never a copy.

### F00-U22 Observability (M, 1.0 d)
- Branch `wave1/f00-u22-obs`. Deps U02, U05. Unblocks U18, U19.
- Acceptance: JSON log fields of F00 8.16; valid EMF output; level reload within 60 s (fake clock); redaction tests; no-op tracing below `Full` allocates nothing (benchmark).
- Tests: golden log and EMF lines, redaction table (secrets, DSNs, tokens, emails), benchmark `-benchmem` with 0 allocs, reload test with the fake clock.
- Risks: redaction is a security control, so test bypass forms: nested fields, error chains, panic payloads, URL userinfo, query strings. Never log a payload; log type and code (U05 M03 and U08 M02).

### F00-U48 Tenant KMS and cache keys (M, 1.0 d)
- Branch `wave1/f00-u48-tenantkms`. Deps U42, U05, U73. Unblocks U43, U44.
- Acceptance: a data key per company with the encryption context `{workspace_id, purpose, v}` encoded canonically as the `aad` of `keybox.Box` (the same bytes the fake binds; I47 B01); decrypt with another company's context fails; rotation re-wraps without re-encrypting content; shred zeroes the wrapped keys and refuses later opens; the cache boundary rejects error keys on reads and writes and passes `testkit.AssertRejectsErrorKeys`; keys are built only by `tenantcache.Key` or `MustKey`.
- Tests: wrong tenant, wrong purpose, wrong version, empty and nil aad, rewrap keeps context; shred; boundary test with the helper; `-race`.
- Risks: `tenantcache/key.go` must not duplicate `Key` (single implementation in `api.go`, U73); it holds the guard helper only. Real KMS runs only in nightly (not this PR). The data key never appears in a log, error or panic message.

### F00-U75 Contract dedupe (M, 1.0 d)
- Branch `wave1/f00-u75-contract-dedupe`. Deps U04, U56. Unblocks F28-U01.
- Acceptance: the routes generator resolves an external response `$ref` (`common.yaml#/components/responses/...`) when merging fragments, with a merge fixture; `contract/platform.yaml` drops its 31 duplicate components and refs `common.yaml` (its local `RateLimited` becomes the shared ref); `go run ./tools/gen/routes -check` still reports 2 operations and 0 warnings; F28 RULE-3 and 8.2 hold.
- Tests: merge fixture with a response ref, a missing target (fails closed), a cycle; spectral on `contract/*.yaml` (0 errors, warnings stay at or below 141); `refs_test.go`.
- Risks: edits a U04-owned file; the PR names it. Unknown `$ref` forms fail the generator, never pass silently.

## 5. Pre-review self-check (batch 3 version)

What happened in batch 2: independent review found real issues in 8 of 8 PRs, about 64 findings (4 Blockers, the rest Major, Minor and Nit), against about 32 in 5 PRs in batch 1. The average per PR rose from 6.4 to 8.0 although the batch 2 prompt already carried a 9-item self-check. About 48 of 64 were fixed inside the PR with a failing test first; about 16 were owner decisions, docs or cross-PR items. Conclusion: the old list helped only where it was run mechanically; most findings sit in a few defect classes it did not name. The batch 3 list names them, one checkable item each. Every item in the PR body has a command and output, or "n/a" with a reason.

Carried over from batch 2 (items 1 to 9, unchanged): frozen signature diff; spec text for every public identifier; race and aliasing tests; closed lists compared with the spec; real catalogue input with counts; defaults per method or mode; acceptance map; cross-PR calls and the state of each callee; hygiene (build, vet, gofmt, `make lint-lines`, identity, grep for names, emails, home paths, DSNs).

New items, one per recurring defect class of batch 2:
10. **Privileged-role and trust-boundary refusal** (U05 B01, B02, M05; U08 M03). Wherever code accepts a credential, DSN, role, origin, header or `is_admin`, a test supplies a privileged or wrong-identity value (superuser, BYPASSRLS, owner role, foreign workspace, forged header) and expects refusal. List every place the unit trusts input and the test that refuses it.
11. **Secrets never in output** (U05 M03, U08 M02, I47 M04). Inject a marker secret into every error path, panic payload, hook, log line and probe result; grep the captured output for the marker. Log type and code, never the payload or the text of a foreign error.
12. **Fail-closed defaults and zero values** (U72 M01, U73 B01, U41 M04, U25 M14, U05 M01 and M02). Test `Options{}`, nil, empty, missing root, empty registry, negative and unknown values: each errors or takes a finite documented default, never "off", "unbounded", "allow" or a shared key. Every wait has its own deadline.
13. **Lint and checker false negatives** (U25 M01 to M09, M13). Every rule gets bypass fixtures: alias import, dot import, shadowing, result assigned to `_`, comment mention, value held in a variable, constant folding, split string, uppercase or quoted form. Malformed input (unkeyed literal, non-selector type) must not panic. An unparseable or unsupported form fails closed.
14. **Undeclared types and extras** (U72 Result, U73 extras, I47 types, U08 Deps). Each exported identifier not in the spec is listed as "no spec, owner question" and marked unapproved in its doc comment; every additive edit of a frozen file is listed in the PR (file, line, why).
15. **Spec-cited signatures and citations** (I47 B01 `GenerateDEK` without `aad`; F17 and F30 citing methods that never existed; U08 M05 method precedence). For each spec sentence the unit implements, quote it beside its test; every doc or comment that cites a method or file is checked against the real code (grep) before the PR.
16. **Error codes and HTTP contract closed lists** (U08 M01, M04, M08, M10; U56 M03 and M04). A table test maps every error code to status, retry, headers and body shape, compared with `12-api-conventions` sections 7 and 8 and `contract/common.yaml`; a code used in code must be in all three, or the PR lists the docs row to add.
17. **Lifecycle, aliasing and concurrency** (U05 M02, I47 M03, U08 M09, U72 N02). Returned slices, maps and structs are copies (mutation test); every goroutine has a stop path (leak test with `runtime.NumGoroutine`); each waiter selects on its own context; `-race -count=3 -shuffle=on`.
18. **Interaction with merged code** (batch 2 merge: clocklint flagged U73 and U72 code; baseline raised 1 to 4). After rebasing on current main, run the six lints and the generator `-check` calls; a new finding is fixed in this PR, not allow-listed. `lint.allow` rows do not grow (baseline stays 4).
19. **Evidence quality**. A repro test is written first and fails on the unmodified head; the PR pastes both outputs. Review repro tests stay as `review_repro*_test.go`. Anything needing docker or a database that did not run is reported as skipped, not passing.

Measure again: record findings per PR in the batch 3 merge report; keep the checklist only if the average drops below 6.

## 6. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, bdf8ce6 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH3.md (your card, sections 4 and 5), features/F00-platform-kit.md (your unit row, 2.2 and 16.2), docs/repo-layout.md, docs/testing-strategy.md, docs/ci-cd.md, review/wave1-batch2/MERGE-REPORT.md and the RESOLUTION files of batches 1 and 2 (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly. Do not change a signature except the additive edits named in your card; if one is wrong, stop and report with the spec text.
- Files at most 150 lines. Run go build, go vet, `go test -race -count=3 ./...`, the six tools/lint commands and `make lint-lines` before pushing. No new allow-list row.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows.
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text.
- Run the SELF-CHECK of section 5 (items 1 to 19) and paste it in the PR body. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE.
- Report: PR URL, head SHA, files changed, evidence table, self-check, open questions for the owner.
```

## 7. Merge order within the batch

All rebase onto the current main before the merge (force-with-lease). Smallest and most depended-on first:
1. F00-U06 (unblocks U07; `go.mod` for the SQL parser; merge first so batch 4 can start)
2. F00-U75 (generator and contract only; no Go overlap)
3. F00-U22 (no consumer yet)
4. F00-U48 (library; rebase if `go.mod` moved)
5. F00-U12 (events; rerun the dbtest suite after U06 is on main to prove the DDL path)
6. F00-U10 (authz; carries the `Plan.Terms()` edit that U11 consumes next)
7. F00-U09 last (router `Deps.Middleware` edit; rerun `-race` on the chain and the golden tests of U08)

After the last merge, as in batch 2: fresh clone of main: build, vet, `test -race`, `make lint-lines`, the six lints, the three generator `-check` runs with generation first, spectral. Record interaction fixes and any baseline change in the merge report.

## 8. Review protocol, CI, capacity

- Review protocol as batch 2: one independent review per PR (`bedrock-india/global.openai.gpt-6.1-terra`), evidence-first fixes, at most one re-review, owner decisions recorded as proposals, coordinator cross-PR check on a throwaway branch.
- CI: no new CI work inside units. Open from batch 2 (owner): generators need generation before `-check` (U77), the docs checkout pinned for `eventcat` and `permcat`, `-require-registry` after U11.
- Capacity: 7 PRs, review capacity 3 a day (1 to 2 for L): about 2.5 to 3 review days. Implementation: with 7 workers the longest unit is 2.0 days, elapsed about 2 days; with one worker 10.0 session-days. Add roughly 1 day of batch overhead (review, fix round, merge, docs sync): about 3.5 calendar days in parallel, about 11 days single worker. Batch 2 for comparison: 8.5 days of work.
- If the owner states less review capacity, drop in this order: U75 (F28-U01 waits), U22, U48. Do not drop U06 (it gates U07).
- Wave 1 critical path stays at 22.0 days (16 units, through F20 and F29); batch 3 moves the F00 chain U06, U07, U11 forward.

## 9. Decisions needed (proposals, nothing is decided without the owner)

1. **`authz.Plan` terms accessor (PR1-D1, SKIP-LIST D1)**. Proposal picked now so U10 can start (awaiting owner): U10 adds `Terms() []Term` to `Plan`, additive on the frozen `authz/iface.go` and in `testkit/fakes_plan.go`, in its first commit. `Term` is a closed, read-only value type `{Kind TermKind; Col LogicalCol; IDs []uuid.UUID; Negated bool}`; `LogicalCol` is the set of data-model 01 section 4.3 (`team_id`, `project_id`, `customer_id`, `created_by_id`, `assignee`, `visibility`, `security_level_id`); `Kind` is `in`, `is`, `all`, `none`; deny terms are `Negated`; terms are ORed after the negated terms are ANDed. U11 consumes it in batch 4 and may extend `Term` additively. U11 is NOT in batch 3 because its row depends on U10. If the owner rejects the shape, U10 still merges with `Trivial()` and `Clauses()` only, and U11 waits for a follow-up PR.
2. **`Deps.Middleware` (U08 M13)**. Proposal: an additive slice on `router.Deps`, inserted before the problem writer, used first by U09 (then U17, U19). Alternative: each unit edits `Chain`.
3. **SQL classification for `migrationlint` (U06)**. The F00 text says `pg_query_go` (cgo, needs a C toolchain in CI). Options: approve the dependency; or a tokenizer that fails closed on any unclassified statement (proposed fallback).
4. Carried open items from batch 2 (not blocking batch 3): `lintkit` package approval, `allow.baseline` 1 to 4 and the M07 flag exemptions; `Router.Probe` (U05 M04); `is_admin` from identity (M05); auth entry point with U23 and identity (M06); scheduler timeouts 60 s statement and 5 min wall; F00-U48 `key.go` ownership (this card limits it to the guard helper); U03 `Topics`; M04 gate schema; generator `-check` needs generation (U77); spectral baseline (U78); F30 and F17 key wrapping (`tenantkms.Seal` versus a later `Box.Wrap`); the 30 s fan-out default; `MustKey` in the spec.
5. Approve batch size 7, or drop to 6 (without U75) or 5 (also without U22).
6. Confirm U09 last in the merge order, so a declined `Deps.Middleware` does not block the others.
