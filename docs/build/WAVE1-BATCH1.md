# Wave 1, Batch 1 proposal

Status: proposal for owner approval. Planning only, no code written.
Baseline: draqen-api main 76833b7 (F00-U00 merged), draqen-docs bfead0d.
Source of units: `python3 tools/work-units/build.py` (1142 units, 16 `after` units excluded). Slice tags: `after` is excluded; a, b, c all count for the first release.

## 1. Selection

Only units whose dependencies are all merged (F00-U00 alone) qualify. The work-unit table gives exactly these:

| Unit | Slice | Size | Days | Why |
|---|---|---|---|---|
| F00-U01 clock, ids, sqlb, fracindex | - | S | 0.5 | Unblocks U05 (DB layer), U10/U11 (authz/visibility), U25 (lints) |
| F00-U02 reqctx and apperr | - | M | 1.0 | Unblocks U05, U08, U10, U12, U18, U22 |
| F00-U03 event and permission catalogue generators | - | M | 1.0 | Unblocks U10, U12, U41 |
| F00-U04 routes generator + platform contract | - | M | 1.0 | Unblocks U08, U27, U56, F28-U01 (contract merge tool, root of F28) |
| F00-U42 freeze tenancy interfaces | - | S | 0.5 | Unblocks U43, U44, U48 (tenancy tree), U52, U53 |
| F28-U24 MCP reference resolver | b | M | 1.0 | Only non-F00 unit with U00-only deps; unblocks F28-U25, U26 |

Total: 6 units, 5.0 session-days.

Not selectable now (need an unmerged unit): U05 (needs U01, U02), U25 lints (needs U01), U41 (needs U03), U56 (needs U04), F28-U01 (needs U04), U40 (needs U12).
Not selected on purpose: F28-U24 depends on F00 facade interfaces only through stubs. It is a stretch pick, so it is the first to drop if the owner wants five PRs.
No unit in the batch needs Neon, AWS or the F12 collab spike. U42 is interfaces and fakes only.

## 2. File ownership (disjoint check)

| Unit | Owns |
|---|---|
| F00-U01 | internal/platform/clock/{clock,fake}.go, internal/platform/ids/ids.go, internal/platform/sqlb/{builder,fragment}.go, internal/platform/fracindex/between.go |
| F00-U02 | internal/platform/reqctx/{actor,meta,ctx}.go, internal/platform/apperr/{error,codes,problem,wrap,gate}.go |
| F00-U03 | tools/gen/eventcat/*, tools/gen/permcat/*, internal/gen/eventcat/.gitkeep, internal/gen/permcat/.gitkeep |
| F00-U04 | tools/gen/routes/*, contract/platform.yaml, internal/gen/routes_gen.go |
| F00-U42 | internal/platform/tenancy/{placement,api}.go, internal/platform/db/router_iface.go, internal/platform/tenantkms/api.go, internal/platform/admission/api.go, internal/platform/fleet/api.go, internal/platform/testkit/tenancyfakes.go |
| F28-U24 | internal/mcp/refs/*.go |

No path overlaps. Shared hotspots to keep out of every PR: `go.mod`/`go.sum` (U03 and U04 may add a YAML dependency; the second to merge rebases), `Makefile`, `.github/workflows/*`, `internal/platform/testkit/fakes.go`, existing `iface.go`/`stubs.go` (see risks).

## 3. Per-unit cards

Common rules for every implementer (also embedded in each prompt):
- Repo: <DRAQEN_ROOT>/draqen-api. Docs repo (read only): <DRAQEN_ROOT>/docs.
- Git identity: `Manish Sharma <30901306+manish96170@users.noreply.github.com>`. Check `git config user.email` before commit and `git log --format='%ae %ce'` before push. Never commit another email.
- One PR per unit, base `main`, branch `wave1/<unit-id>-<slug>`. Do not merge. Do not touch files outside the unit's ownership list.
- Conventional commit titles. Files stay at or under 150 lines (`make lint-lines`). Run `go build ./... && go vet ./... && go test ./...` and `make lint-lines` before opening the PR.
- Evidence first: the PR body lists each acceptance criterion with the command and its pasted output. A criterion without evidence is not done.
- No secrets, no company or customer names, no account IDs, no real domains.

### F00-U01 clock, ids, sqlb, fracindex (S, 0.5 d)
- Branch: `wave1/f00-u01-clock-ids-sqlb-fracindex`
- Depends on: F00-U00. Unblocks: F00-U05, U10, U11, U25 and most modules (ids, sqlb).
- Acceptance: UUIDv7 monotonic within process, ordered by time; `sqlb.Bind` renumbers `$n` correctly with nested fragments (property test); `fracindex.Between` total order, no collisions in 1M random inserts.
- Tests: unit tests for clock/fake, ids monotonic under concurrency (`-race`), property test for sqlb nesting, 1M-insert test for fracindex (skippable with `-short`, run in CI).
- Risks: stubs/iface files from U00 already declare these packages; implement behind the frozen interface without changing signatures. Test time for 1M inserts.

### F00-U02 reqctx and apperr (M, 1.0 d)
- Branch: `wave1/f00-u02-reqctx-apperr`
- Depends on: F00-U00. Unblocks: U05, U08, U10, U12, U18, U22.
- Acceptance: problem+json golden files for every code; `Wrap` maps SQLSTATEs per 8.16; `gate_failed` body matches `GateFailed` schema; `ForJob` sets member_type internal.
- Tests: golden files under testdata, table test for the SQLSTATE map, schema check of the gate body, ForJob test.
- Risks: widest fan-out; the U00 review already adjusted the apperr policy (R2-M07), so follow the merged iface exactly. reqctx `cost.go` exists and stays untouched.

### F00-U03 event and permission catalogue generators (M, 1.0 d)
- Branch: `wave1/f00-u03-eventcat-permcat`
- Depends on: F00-U00. Unblocks: U10, U12, U41.
- Acceptance: parses `catalogs/events.md` + all `addenda/*-events.md` (incl. F00) and `permissions.md` + addenda; emits sorted Go tables; unknown column format fails with file:line; `dq gen --check` stable; counts printed (events, atoms).
- Tests: parser table tests with bad-format fixtures, determinism test (run twice, byte-equal), golden counts.
- Risks: catalogue source lives in the docs repo; the generator must take the catalogue path as a flag or read `draqen-api/docs` (synced copy). Confirm the synced path before coding. `tools/codegen` exists, check overlap. The `dq gen` entry point belongs to a later unit, so expose `go run ./tools/gen/eventcat -check`.

### F00-U04 routes generator + platform contract (M, 1.0 d)
- Branch: `wave1/f00-u04-routes-gen-platform-contract`
- Depends on: F00-U00. Unblocks: U08, U27, U56, F28-U01 (and so F28 as a whole).
- Acceptance: contract section 4 validates with spectral; every `x-*` extension parsed; duplicate operationId or path fails; `x-permission` alias accepted with warning; generated table sorted and deterministic.
- Tests: spectral lint on contract/platform.yaml (CI already runs it), parser tests per extension, duplicate-id failure test, determinism test.
- Risks: contract/ is the hottest shared area. Only `contract/platform.yaml` may be touched; `_base.yaml`/`common.yaml` belong to U56. Possible new YAML dependency in go.mod.

### F00-U42 freeze tenancy interfaces (S, 0.5 d)
- Branch: `wave1/f00-u42-freeze-tenancy-interfaces`
- Depends on: F00-U00. Unblocks: U43, U44, U48 and through them U45 to U54.
- Acceptance: `go build ./...` passes; every signature of section 16.2 compiles; fakes satisfy every interface; doc comments quote `multi-company-deployment.md` sections; no signature may change later without a PR to F00 owners.
- Tests: compile-time `var _ Iface = (*Fake)(nil)` assertions, `go build ./...`.
- Risks: `internal/platform/tenancy/iface.go` exists from U00 and the U42 file list adds `api.go`, `placement.go` beside it. Check for duplicate declarations. The owner should confirm section 16.2 is the signature source before approving, since signatures freeze.

### F28-U24 MCP reference resolver (M, 1.0 d, slice b)
- Branch: `wave1/f28-u24-mcp-ref-resolver`
- Depends on: F00-U00. Unblocks: F28-U25 (read tools), U26, then U41 (write tools).
- Acceptance: RULE-31: table-driven tests (ambiguity, invisible object -> not found, candidates and suggestions only through the facade, `me`, `current` cycle, renamed team key); each resolver is one indexed query (EXPLAIN in test).
- Tests: table tests against fakes; the EXPLAIN assertion needs a real Postgres, so gate it behind the DB test tag and run it only where a local Postgres exists (no Neon). If no local Postgres is available in CI yet, record the EXPLAIN test as skipped with a tracked note, not as passing.
- Risks: depends on a visibility facade that is still an interface stub; resolvers must use the facade only. Weakest candidate; hold back if capacity is tight.

## 4. Implementer prompt template

Each of the six is spawned with this prompt, substituting the bracketed values.

```
You implement one work unit for the Draqen API. Planning is done; write code.
Repo: <DRAQEN_ROOT>/draqen-api (base branch main, 76833b7 or later). Docs (read only): <DRAQEN_ROOT>/docs.
Unit: [UNIT-ID] [NAME]. Branch: wave1/[unit-id]-[slug]. Create it from main in a new git worktree.
Read first: docs/19-build-order.md sections 4, 7, 10, 11; docs/18-parallel-build-plan.md; features/F00-platform-kit.md (your unit row and interfaces); docs/repo-layout.md; docs/reuse-architecture.md; docs/testing-strategy.md; docs/ci-cd.md; your unit row from `python3 tools/work-units/build.py` output (tools/work-units/work-units.csv).
Files you own (touch nothing else): [PATHS]
Acceptance criteria (all must be proven): [ACCEPTANCE]
Tests required: [TESTS]
Rules:
- Git identity must be Manish Sharma <30901306+manish96170@users.noreply.github.com>. Verify `git config user.email` before committing and `git log --format='%ae %ce'` before pushing.
- Follow the interfaces frozen by F00-U00 exactly. Do not change an existing signature; if one is wrong, stop and report.
- Every file at most 150 lines (`make lint-lines`). Run go build, go vet, go test (with -race where relevant) and the repo lint before pushing.
- Do not edit go.mod beyond what your unit strictly needs, and not Makefile or .github/workflows.
- No secrets, tokens, real domains, account IDs, company or customer names in code, tests, comments or PR text.
- Open ONE pull request to main of draqen-api. Do not merge it. Do not push to main.
- Evidence first: the PR body has a table of acceptance criterion, command run, pasted output. Mark anything unproven as NOT DONE, never as done.
- Report: PR URL, head SHA, list of files changed, evidence table, open questions.
```

## 5. Merge order within the batch

All six are independent, so the order is by value and conflict risk:
1. F00-U01 (S, fewest conflicts, unblocks the DB layer)
2. F00-U02 (apperr/reqctx)
3. F00-U42 (interfaces, no logic)
4. F00-U03 (generators)
5. F00-U04 (routes + contract; rebase if go.mod collided with U03)
6. F28-U24 (last, lowest priority)

Merge only after CI is green, independent review done (section 6) and owner approval. Use squash merge from the owner side; implementers never merge.

## 6. Review protocol

1. Each implementer opens its PR with the evidence table.
2. After all six PRs are open (or after four if two are late), run one independent review pass per PR with `bedrock-india/global.openai.gpt-6.1-terra`, a reviewer that did not write the code. Input: PR diff, unit row, acceptance criteria, repo-layout and testing-strategy docs. Output: findings with severity (blocker, major, minor), each with file:line and a reproduction or command.
3. Evidence-first fixes: a fix PR commit must cite the finding id, show the failing command before and the passing command after. A finding with no reproducible evidence is returned to the reviewer, not fixed.
4. Reviewer re-checks only the finding list, not the whole PR, in a second pass (one re-review at most; remaining disagreements go to the owner).
5. Cross-PR check by the coordinator: build and test on a throwaway branch with all six merged, to catch integration problems before the owner merges.
6. Findings that touch frozen signatures (U00, U42) go to the owner, not to the implementer.

## 7. CI

draqen-api already has `.github/workflows/ci.yml` (changes, lint with `make lint-lines`, vet, golangci-lint, spectral, PR title check, later stages), plus CODEOWNERS and a PR template. No new CI unit is needed for this batch.
Checks to do before merging the first PR (owner or coordinator, 15 minutes, no code unit):
- Confirm the workflow runs on the F00-U00 merge commit and is green; confirm the required status checks are set in branch protection.
- Confirm `ubuntu-24.04-arm` runners are available for the account. If not, switch `runs-on` in a separate small PR.
- Note: `.github/workflows/ddl-check.yml` (F00-U71) and the contract CI includes (F28-U03, U36, U37) come later and wait on U58 and F28-U01. None is in this batch.
Gap: the EXPLAIN test in F28-U24 and later DB tests need a local Postgres service in CI. This is added with F00-U07 (testdb), not now.

## 8. Capacity and schedule

- Owner review capacity assumed: 3 PRs a day at most, 1 to 2 for M and L units, so 6 PRs take 2 review days. If the owner states a different number, shrink the batch: the first four to drop are F28-U24, U04, U03, U42 in that order.
- Implementation: the six are parallel. With N=5 workers the elapsed time is about 1 to 1.5 days; with 1 worker it is 5.0 session-days.
- Estimated total: 5.0 session-days of work (0.5+1+1+1+0.5+1). Add about 1 day for review and fixes (batch overhead), so about 2 calendar days with parallel workers and 6 with a single worker.
- Wave 1 critical path is 22 days over 16 units (from the build tool); this batch covers the first level only. Batch 2 should be U05 (L, needs U01+U02), U25, U41, U56, F28-U01, U43.

## 9. Hold back

| Unit | Reason |
|---|---|
| F00-U05 DB layer | Needs U01 and U02 merged first; L size |
| F00-U25 lints | Needs U01 |
| F00-U41, U56, F28-U01 | Wait on U03/U04 |
| F00-U55, U58, U71 and any Neon or AWS unit (U15, U30, U44-U49 runtime parts) | External services |
| F12 collab spike | Excluded by instruction |
| F28 SDK/CLI/docs units (U06-U22, U30) | Need F28-U01 or later stages; slice b/c work later |
| F00-U40 | Needs U12 |
| The 16 `after` units | Not counted for first release |
| F28-U24 (optional) | Weakest pick; drop to a batch of five if capacity is low |

## 10. Open questions for the owner

1. Approve batch size 6 or reduce to 5 (drop F28-U24).
2. Confirm the catalogue source path for U03 (synced `draqen-api/docs` or the docs repo).
3. Confirm section 16.2 signatures are final before U42 freezes them.
4. Confirm branch protection and required checks on draqen-api main.
