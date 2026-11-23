# Wave 1, Batch 2 proposal

Status: proposal for owner approval. Planning only, no code written.
Baseline: draqen-api main 91544a1 (F00-U00, U01, U02, U03, U04, U42 merged), draqen-docs synced Nov 23 (batch 22).
Source of units: `python3 tools/work-units/build.py` (1,144 units, 0 problems, 16 `after` units excluded). Slice tags: `after` is excluded; a, b, c all count for the first release.

## 1. Selection

Rule: every dependency in the work-unit table is a merged unit (U00 to U04, U42). Units of other features whose dependencies are free text (for example "F3 kit", "02 mig 002-003", "01 tables") are not counted as unblocked: the tool shows them with no resolved deps, but they need code that does not exist yet. That removes the many F02 to F26 rows that look free in the CSV.

| Unit | Slice | Size | Days | Deps (all merged) | Why |
|---|---|---|---|---|---|
| F00-U05 DB layer | - | L | 2.0 | U01, U02 | Root of the data path: unblocks U06, U07, U43, U44, U45, U48 and most modules. Held back from batch 1 |
| F00-U08 Router core and middleware | - | L | 2.0 | U02, U04 | Unblocks U09, U17, U19 and every handler. Parallel with U05 |
| F00-U25 Lints | - | M | 1.0 | U01 | Held back from batch 1. Guards every later PR (smallfiles, authz, visibility, rawsql, clock, flag) |
| F00-U41 Registry aggregation codegen | - | M | 1.0 | U03 | Lets features own their registry yaml files without a shared barrel |
| F00-U56 Foundation contract components | - | S | 0.5 | U04 | `_base.yaml` and `common.yaml` that every fragment `$ref`s; unblocks F28-U01 (root of F28) |
| F00-U72 Freeze fan-out interfaces | - | S | 0.5 | U42 | Follow-up from the U42 review; unblocks U49 |
| F00-U73 Freeze tenant cache key | - | S | 0.5 | U42 | Follow-up from the U42 review; unblocks U48, U52 |
| F27-I47 Ports package (interfaces and fakes) | - | M | 1.0 | U00 | Optional 8th. Interfaces and fakes only, no provider import, so no AWS. First to drop |

Total: 8 units, 8.5 session-days (7 units, 7.5 days without I47). Two L, three M, three S.

Not selected on purpose:

| Unit | Reason |
|---|---|
| F00-U06 migrations runner, U07 testdb | Need U05 merged. Batch 3 |
| F00-U09 tenancy resolver, U10 authz, U11 visibility, U12 events | Need U05, U06 or U08, U10 also needs the `authz.Plan` terms accessor agreed by U10 and U11 |
| F28-U01 contract merge tool | Needs the `_base.yaml` of U56. It runs parallel with U56 only through a stub, which would couple two PRs. Batch 3 |
| F28-U24 MCP reference resolver | Needs services 01, 02, 03 and a local Postgres for its EXPLAIN test (testdb is U07). Batch 3 or later |
| F12-U00 collab spike | Excluded by instruction |
| F00-U43 to U55, F27-I01..I03 and anything that needs Neon, AWS or CDK | External services. U55 (Neon specifics) and U44 runtime stay later; U05 tests the four modes without a database |
| F08-U03 sortkey, F04, F05, F06, F09 to F26 units | Their real dependencies (tables, services, contracts of other features) are not merged |
| The 16 `after` units | Not counted for the first release |

## 2. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U05 | `internal/platform/db/{open,modes,pool,tx,read,prober,ctxguc,retry,env}.go` and tests; may delete from `db/stubs.go` only the stubs it replaces (`Open`, `FromEnv`) |
| F00-U08 | `internal/platform/router/{table,mount,request,response,page,cursor}.go`, `mw_{recover,requestid,obs,bodycap,cors,problem}.go` and tests; may delete from `router/stubs.go` only the stubs it replaces |
| F00-U25 | `tools/lint/smallfiles/{main,count,rules}.go`, `tools/lint/{authzlint,visibilitylint,rawsqllint,clocklint,flaglint}/main.go`, `tools/lint/smallfiles.allow`, `testdata/` of each lint |
| F00-U41 | `tools/gen/registries/*` and `internal/gen/registries_gen.go` (generated, not committed, see the U03 decision) |
| F00-U56 | `contract/_base.yaml`, `contract/common.yaml`, `contract/README.md` |
| F00-U72 | `internal/platform/fanout/api.go`, `internal/platform/testkit/fanoutfakes.go` |
| F00-U73 | `internal/platform/tenantcache/api.go` |
| F27-I47 | `internal/platform/ports/{caps,adapter,errors}.go`, `ports/{objectstore,keybox,secretstore,pushfan,aiprov}/*` |

No path overlaps. Existing files owned by merged units stay read-only: every `iface.go`, `router_iface.go`, `testkit/fakes.go`, `tenancyfakes*.go`, `contract/platform.yaml` (U04), `tools/gen/{eventcat,permcat,routes,catverify}`.
Shared hotspots to keep out of every PR except as noted: `Makefile`, `.github/workflows/*`, `go.mod` and `go.sum`. Expected `go.mod` touches: U05 (pgx), U08 (a router library, or stdlib only), U41 (YAML). The PRs that touch it rebase and run `go mod tidy`; the merger resolves, nobody else edits it.
Overlap watch: `tools/lint-lines` (the current CI small-files check) stays until U25 is merged and a later unit retargets the Makefile; U25 does not edit the Makefile. U56 may rename `f21-data.yaml` and `f22-*.yaml` (its acceptance says so); no other batch 2 unit touches `contract/`.

## 3. Per-unit cards

Common rules for every implementer (also in the prompt of section 4):
- Repo: <DRAQEN_ROOT>/draqen-api (own worktree, never the main checkout). Docs repo (read only): <DRAQEN_ROOT>/docs.
- Git identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>`. Check `git config user.email` before commit and `git log --format='%ae %ce'` before push.
- One PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`. Do not merge. Touch only the unit's files.
- Conventional commits, files at most 150 lines (`make lint-lines`), `go build ./... && go vet ./... && go test -race ./...` before opening the PR.
- Evidence first: the PR body lists each acceptance criterion with command and pasted output, plus the self-check of section 5. Unproven means NOT DONE.
- Frozen signatures (all `iface.go`, `router_iface.go`, `api.go` of merged units) do not change. If one is wrong, stop and report with the spec text.
- No secrets, company names, account IDs, real domains.

### F00-U05 DB layer (L, 2.0 d)
- Branch: `wave1/f00-u05-db-layer`. Depends on U01, U02. Unblocks U06, U07, U43, U44, U45, U48 and all modules.
- Files: see section 2.
- Acceptance: four modes (`neon` default, `rds`, `rds-proxy`, `pg`) build the right pgx config (exec modes, pool sizes, timeouts, wake retry, whole-transaction retry per the F00 2.2 table, `AssertRoles`, role and per-transaction timeouts), unit-tested without a database; `WithTx` sets the four GUCs first, retries 40001 and 40P01 twice, runs `OnCommit` only after commit; a panic rolls back; `Open` never dials; `Read` is read-only (a write errors); profile restrictions enforced (`api` has no system pool). Uses `TxOptions.Placement`, `ReadOnlyHint` and `Config.Router` exactly as merged in U42 (single_db mode: no-op).
- Tests: table tests for the mode matrix, a fake `pgx` connection for retry and rollback paths, `-race -count=3`, a no-dial test with an unreachable DSN. Anything needing real Postgres goes behind a `dbtest` build tag and is reported as skipped, not passing (testdb is U07).
- Risks: widest fan-out of the batch; must use `reqctx` epochs through `db.TxInfo` as frozen; `db/stubs.go` and `txctx.go` already exist (read `txctx.go` first, do not duplicate). DSNs must never appear in logs or errors (add a grep test). Neon wake specifics belong to U55, only the hook points are built here.

### F00-U08 Router core and middleware (L, 2.0 d)
- Branch: `wave1/f00-u08-router-core`. Depends on U02, U04. Unblocks U09, U17, U19 and every handler.
- Acceptance: radix lookup with 404 and 405 problems; boot fails on a missing or duplicate handler (against `internal/gen/routes_gen.go` as generated by U04, via an operation-id keyed accessor, no `internal/gen` to `router` coupling by index); body cap 413; CORS per workspace rules; cursor round trip and mismatch rejection; every response carries `X-Request-Id`; p99 routing overhead under 100 us (benchmark, reported with the machine, not asserted in CI).
- Tests: table tests per middleware, one file per middleware, a golden problem+json check for 404, 405, 413 and `gate_failed`, a boot-failure test, a benchmark.
- Risks: `router/iface.go` is frozen (`Chain`, `Deps`, `Request`, `Response`); the chain order is in `doc.go`. Problem rendering must use `apperr.Policy.Render` (entitlement 402 rewrite lives there only). The `ForbiddenExplained` rule is for the authz middleware of U10, not here. Handler file limit 80 lines applies to nothing here; the 150 line limit does, so split by middleware.

### F00-U25 Lints (M, 1.0 d)
- Branch: `wave1/f00-u25-lints`. Depends on U01. Unblocks CI wiring and the module lints of later units.
- Acceptance: each lint has positive and negative fixtures under `testdata/`; smallfiles rules of F00 8.14; visibilitylint reads `entities.yaml`; CI wiring documented (not changed); running on this repo yields zero violations.
- Tests: fixture tests per lint, a run over the repo as a test or documented command.
- Risks: merges last (see section 6): clocklint and rawsqllint flag code of the other seven units, so the merger reruns the lints on the final main and the PR records the result. `tools/lint-lines` already exists; do not delete or reproduce it differently without a note. Keep allow-list entries (`smallfiles.allow`) minimal and each with a reason.

### F00-U41 Per-feature registry aggregation codegen (M, 1.0 d)
- Branch: `wave1/f00-u41-registries-codegen`. Depends on U03. Unblocks the per-module `registry/*.yaml` convention for all features.
- Acceptance: merges `internal/<module>/registry/{permissions,settings,events}.yaml` into `internal/gen/registries_gen.go`; a duplicate key across modules fails with file:line; output sorted and byte-identical on two runs; `-check` fails on drift; unknown top-level sections and bad vocab fail (the U03 lessons).
- Tests: parser tables with bad fixtures, determinism, duplicate-key, `-check` drift test. Entitlement and permission vocab validated against the U03 sets (95 keys, 438 atoms), not against a copy.
- Risks: reuse the U03 decoding code through a package import, do not copy it; U03 files stay read-only. Generated Go is not committed (open owner item): the PR states how CI produces it. YAML dependency shared with U03/U04 (already in `go.mod`).

### F00-U56 Foundation contract components (S, 0.5 d)
- Branch: `wave1/f00-u56-contract-foundation`. Depends on U04. Unblocks F28-U01 and the normalisation of fragments.
- Acceptance: `_base.yaml` holds `info`, `servers`, `bearerAuth`; `common.yaml` holds `Problem` (open string `code`), `PageInfo`, the parameters and responses listed in the unit card, schema `Id`; `README.md` states the roles and one naming rule (`<module>.yaml`, kebab-case, one owner per file); lint passes on the merged file; `go run ./tools/gen/routes -check` still passes.
- Tests: spectral on `contract/*.yaml` (0 errors, the 122 baseline warnings do not grow), the routes `-check`, a ref-resolution test that every `$ref` target exists.
- Risks: `contract/_base.yaml` and `common.yaml` already exist as scaffold files; read them and keep what other fragments reference. The YAML bug found in batch 1 (an unquoted comma in a flow-style description) must not be reintroduced: quote every description. The U04 generator rejects fragments using `x-rate-limit-cost`, prose `x-rate-cost`, `x-internal`, `x-draqen-*`, `x-atom`; normalising them is not in this unit (proposal: a separate unit before F28-U01, see section 10). Renames of `f21-data.yaml` and `f22-*.yaml` need the owner to confirm first.

### F00-U72 Freeze fan-out interfaces (S, 0.5 d)
- Branch: `wave1/f00-u72-freeze-fanout`. Depends on U42. Unblocks U49.
- Acceptance: `ForEach`, `Options`, `Result` of F00 16.2 compile; `Result` fields frozen (placement, error, duration, skipped reason); doc comments quote 16.3 (bounded parallelism default 8, per-placement timeout and breaker, one slow placement never delays the others); the fake runs `fn` per placement with bounded parallelism and collects per-placement errors without aborting; compile-time `var _` assertions.
- Tests: fake with 200 placements and parallel 8 (race, `-count=3`), error collection, context cancellation.
- Risks: resolve the unspecified `Result` shape in the PR and mark it as an owner question (the same problem U42 had with `PoolStat`). Do not implement breaker or timeout logic (U49).

### F00-U73 Freeze tenant cache key (S, 0.5 d)
- Branch: `wave1/f00-u73-freeze-tenantcache`. Depends on U42. Unblocks U48, U52.
- Acceptance: `Key(ws, kind, parts...)` frozen with format `t:<ws>:<kind>:<p1>:<p2>`; decision recorded in the doc comment: nil workspace or empty kind panics in tests and returns a recognisable error key in production, never a shared key; `go build ./...`; compile-time assertion test.
- Tests: key format table, nil and empty cases in both modes, parts containing `:` (document the rule: escape or reject, with a test), no collision between `(ws, kind, "a:b")` and `(ws, kind, "a", "b")`.
- Risks: the "tests versus prod" switch needs a mechanism that is not a global flag (suggest a build-tag-free `Strict(bool)` option or a `Must` variant; state the choice and ask the owner). This unit touches one file.

### F27-I47 Ports package (M, 1.0 d, optional 8th)
- Branch: `wave1/f27-i47-ports`. Depends on U00. Unblocks the adapter units of F27 that implement these ports.
- Acceptance: every interface of `portability.md` 3.3 to 3.10 compiles; fakes satisfy them; `Caps` helpers unit-tested; no provider import (no AWS SDK in the package).
- Tests: compile-time assertions, `Caps` table tests, an import-list test that fails on any non-stdlib provider import.
- Risks: interface-only, so low conflict; but the second to freeze signatures this wave. Keep it behind the same owner sign-off as U42 (signatures freeze). First to drop if capacity is tight.

## 4. Implementer prompt template

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, 91544a1 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree; never use the main checkout.
Read first: docs/build/WAVE1-BATCH2.md (your card, sections 3 and 5), features/F00-platform-kit.md (your unit row, section 2.2 and 16.2), docs/repo-layout.md, docs/testing-strategy.md, docs/ci-cd.md, review/wave1-batch1/MERGE-REPORT.md and the RESOLUTION files (what reviewers found last time).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity Manish Sharma <30901306+manish96170@users.noreply.github.com>; verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the frozen interfaces exactly (every iface.go, router_iface.go, api.go on main). Do not change a signature; if one is wrong, stop and report with the spec text.
- Files at most 150 lines (`make lint-lines`). Run go build, go vet, `go test -race -count=3 ./...` and the repo lint before pushing.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows.
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text.
- Run the SELF-CHECK of section 5 and paste it in the PR body. Fix what it finds before asking for review.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE.
- Report: PR URL, head SHA, files changed, evidence table, self-check, open questions for the owner.
```

## 5. Lessons from batch 1 and the proposed self-check

What happened: independent review found real issues in 5 of 5 PRs. About 32 findings in total: 26 were fixed inside the PR after a failing test reproduced them; 3 were cross-PR wiring (U01 M01 = U02 M06, and U02 N01) that the merger did in one commit after both PRs were on main; 3 were not changed by code (U02 M04 gate schema is an owner decision; U42 `Resolver.Epoch` rejected as a method because the spec has no such method; U42 M01 `fanout` and `tenantcache` missing from the card, turned into U72 and U73). One U04 finding (M07) was only partly right: the reviewer's `1/object` rejection is deliberate fail-closed behaviour.

| Unit | Findings | Fixed in PR | Other outcome |
|---|---|---|---|
| U01 | 2 | 1 | 1 cross-PR (wired at merge) |
| U02 | 8 | 5 | 2 cross-PR (wired at merge), 1 owner decision |
| U03 | 5 | 5 | - |
| U04 | 7 | 7 (1 partly) | - |
| U42 | 10 | 8 | 1 rejected, 1 follow-up units |

Lessons:
1. Fix per evidence. A failing test (or command output) on the unmodified head first, then the fix, then the same test green. This produced a clean outcome: no speculative signature change survived, and the rejected finding was rejected with a spec citation.
2. Most findings were one of five classes: a spec sentence not implemented (U02 M02 `Forbidden` leaking `why`, U03 M01 missing fields), a closed list that was incomplete (U02 M05 two codes, U03 M05 vocabularies, U04 M03 unknown `x-*`), a default per method not applied (U04 M02), a minimal type with no spec (U42), and a race or aliasing bug found only by `-race` (U42 M03). The self-check below targets exactly these.
3. Cross-PR wiring is done by the merger, after both PRs are on main, as a separate commit on the later PR (batch 1: U02 after U01). Implementers do not edit a sibling branch. They record "cross-PR to #N" with evidence.
4. Rebase order equals merge order, smallest and most depended-on first. All five rebases were clean (`--force-with-lease`). `gh pr merge` returned "Base branch was modified" right after a force-push; a retry succeeded with no change.
5. Generated artefacts: generator checks run against a temporary output path (generated Go is not committed). CI needs a docs checkout and `python3` for U03; that is not solved yet.
6. Docs lag: every merged unit produced a "docs to update" list. They were applied in one sync after the batch (batch 22). Batch 2 keeps the same rule, and implementers list doc changes in the PR instead of editing the docs repo.
7. Stubs and frozen interfaces: the most expensive findings (U42) were about the one signature file that later units would consume. For batch 2 that is U72, U73 and I47 (and the `db` types U05 consumes).

### Pre-review self-check: recommendation

Yes, add a self-check step to the implementer prompt. It costs about 15 to 30 minutes per unit, is mechanical, and each item maps to at least one batch 1 finding. It does not replace the independent review; the reviewer gets the self-check output as input and may skip what it proves. Proposed exact checklist (pasted into the PR body, each item with a command and output or "n/a" plus a reason):

1. Frozen signature diff: `git diff origin/main -- '*iface.go' '*router_iface.go' '*api.go'` is empty, or every changed signature is listed with the spec file and line that requires it (as U42 did for `TxOptions` and `Config`).
2. Spec text for every public signature: a table of each exported identifier added or changed, with the quoted spec sentence and file:line. An identifier with no spec text is listed under "no spec, owner question" (batch 1: `PoolStat`, `Key`, `Sealed`, `RunPlan`, `ResponseSchemas` format).
3. Race tests: `go test -race -count=3 -shuffle=on ./<your packages>/...` green, and `go test -race ./...` on the whole module. Anything exported that returns a slice or map is checked for aliasing with a test that mutates the result.
4. Closed lists: for every enum, code list, status list, vocabulary or extension list in the spec, a test that compares the implementation list with the spec list and fails on an unknown value (error codes, statuses, `x-*`, visibility, grant vocabulary). Unknown input must fail closed, not be ignored.
5. Catalogue and annotation values: when the unit reads a real catalogue or contract, run it on the real input, print the counts, and list every distinct annotation value found; each value has a test. Parsers get negative fixtures: typo, empty, negative number, duplicate, renamed section.
6. Defaults and per-method behaviour: every default in the spec (by HTTP method, by mode, by status) has a table test, including the explicit override case.
7. Acceptance map: every acceptance bullet maps to a named test or command in the PR evidence table; a bullet with no test is NOT DONE.
8. Cross-PR calls: list every call into a package owned by another unit with the state of the callee on main (exists, stub, or in an open PR) so the merger knows what to wire.
9. Hygiene: `go build ./...`, `go vet ./...`, `gofmt -l`, `make lint-lines`, `git config user.email`, `git log --format='%ae %ce'`, a grep of the diff for company or customer names, emails other than the noreply address, absolute home paths, account ids and DSN-like strings, and `git diff --stat` shows only owned files (plus the expected `go.mod` lines).

Expected effect: fewer findings per PR (batch 1 averaged 6 or more), most of them caught by items 2 to 6. Measure it: record findings per PR in the batch 2 merge report and keep the checklist only if the average drops.

## 6. Merge order within the batch

Smallest and most depended-on first; all rebase onto the current main before the merge (force-with-lease).
1. F00-U56 (contract, no Go, unblocks F28)
2. F00-U72, F00-U73 (tiny, interface only)
3. F27-I47 (if included)
4. F00-U41 (generators, shares YAML dependency with U03/U04)
5. F00-U05 (DB layer; `go.mod` pgx)
6. F00-U08 (router; rebase on U05 if both touched `go.mod`; no code dependency)
7. F00-U25 last: rerun every lint on the final main and record the result; violations in other units are fixed by the merger or allow-listed with a reason.

Cross-PR wiring expected (merger, after both are on main): U08 problem middleware renders through `apperr.Policy` (already merged, check only); U05 and U08 both append to `testkit` only through new files (none planned); any `go.mod` and `go.sum` conflict is resolved with `go mod tidy`. After the last merge: `go build`, `go vet`, `go test -race ./...`, `make lint-lines`, the three generator `-check` runs and spectral on main.

## 7. Review protocol

As in batch 1, with the self-check added:
1. Each implementer opens its PR with the evidence table and the self-check.
2. After all PRs are open, one independent review per PR with `bedrock-india/global.openai.gpt-6.1-terra` (a reviewer that did not write the code), input: diff, unit row, acceptance, self-check. Output: findings with severity and a reproduction.
3. Evidence-first fixes (batch 1 FIX-INSTRUCTIONS apply unchanged): failing test or command first, classify confirmed or not, fix only confirmed, record cross-PR items.
4. At most one re-review of the finding list. Disagreements go to the owner.
5. Findings that touch frozen signatures (U72, U73, I47, and any `db` or `router` type) go to the owner.
6. Coordinator cross-PR check on a throwaway branch with all PRs merged, then the owner merges.

## 8. CI

No new CI unit. Checks before the first merge: the batch 1 workflow ran green on main 91544a1 (CI runs `lint-lines`, vet, golangci-lint, spectral, PR title). Known gaps carried over: U03 generators need a docs checkout and `python3` in CI (not yet wired); the flaky baseline `testkit/TestQueueKeepsOtherQueuesAndDeliversLivePublishes` can fail unrelated PRs (record, do not fix in a unit PR); no local Postgres service in CI until U07, so any DB-backed test is skipped and reported as skipped.

## 9. Capacity and schedule

- Review capacity assumed: 3 PRs a day at most, 1 to 2 for L units. Eight PRs need about 3 review days; with seven, 2.5. If the owner states less, drop in this order: I47, U41, U25 (U25 can move to batch 3 without harm).
- Implementation: units are independent. With 5 workers the elapsed time is about 2 days (two L units of 2.0 days run in parallel and are the longest); with one worker 8.5 session-days.
- Estimate: 8.5 session-days of work, plus about 1 day batch overhead (review, fix round, merge, docs sync) for about 3 to 3.5 calendar days with parallel workers, and about 9.5 days with a single worker. Batch 1 estimate was 5.0 days of work and about 2 calendar days.
- Wave 1 critical path is 22.0 days over 16 units (build tool); batch 2 moves the chain U05, U06, U07 forward: U05 earliest finish is day 4.0 in the tool, after this batch the chain is at its first node.
- Batch 3 candidates (after batch 2 merges): U06 migrations runner (L), U07 testdb (M), U09 tenancy resolver, U10 authz and U11 visibility (after the Plan terms accessor), U12 events, F28-U01 contract merge, F28-U24, U43 resolver and U44 router (need U05).

## 10. Open questions for the owner

1. Approve batch size 8 or 7 (drop F27-I47) or 6 (also drop U41).
2. Confirm that the open items from batch 1 stay open and do not block batch 2: M04 gate schema (proposed: F06 and conventions win, additive `GateFailure`, `GateInfo` legacy, awaiting owner) and U03 per-event `Topics` (proposed: keep, awaiting owner). U08 renders `gate_failed` through the current `apperr.Gate`; if the owner decides M04 later, U08's golden test changes with it.
3. Approve a separate unit to normalise fragment extensions (`x-rate-limit-cost`, prose `x-rate-cost`, `x-internal`, `x-draqen-*`, `x-atom`, missing `x-entitlement`) before F28-U01 and before any fragment is merged with the U04 generator; it is not in U56's card. Proposed id F00-U74, S to M.
4. Confirm the renames of `f21-data.yaml` and `f22-*.yaml` demanded by the U56 acceptance.
5. Confirm adding the self-check (section 5) to the implementer prompt.
6. Decide whether CI gets the docs checkout and `python3` for the U03 generators in batch 2 (a small CI PR owned by the owner, not an implementer).
7. Confirm branch protection on draqen-api main still holds the required checks.
