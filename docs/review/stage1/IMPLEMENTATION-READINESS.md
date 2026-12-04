# Draqen Stage 1 Review: implementation readiness report

Status: review deliverable, documentation only (Dec 4 2026). Nothing here is an owner decision. Every item carries exactly one classification from the legend. Where this report proposes something, it says PROPOSAL and the class is "Proposed / awaiting owner approval".

## Baselines and evidence dates

Checked on 2026-12-04 (20:46 IST) with `git ls-remote` against the public repositories. A historical baseline is kept as the evidence of the finding that cites it; it is not replaced by the current head. Only the head commit was re-verified here: findings that were read from a tree at an earlier commit were not re-read at the current head unless stated.

| Repository | Commit | Date checked | Current or historical | Evidence |
|---|---|---|---|---|
| `draqen-docs` | `33fc5b96` (main) | 2026-12-04 | Current head of main when this pass was made | `git ls-remote` of `refs/heads/main`; the review branch `docs/stage1-implementation-readiness-review` is based on it |
| `draqen-docs` | `ff948c2` | review start, 2026-12-04 | Historical snapshot (head of `docs/stage1-review` when the review began) | Baseline for the `file:line` citations of the first review pass; not re-verified |
| `draqen-api` | `45c7ddf` (`45c7ddf2`, main) | 2026-12-04 | Re-verified against current main (head unchanged); tree contents read earlier the same day | `git ls-remote` of `refs/heads/main`; tree read read-only from `origin/main` |
| `draqen-api` | `2e7bebb5` | as quoted by `HANDOFF.md`, `ROADMAP.md`, `WAVE1-BATCH8.md` | Historical: a stale statement in the docs, quoted not re-checked | See K-12 of the readiness report |
| `draqen-api` | `b093f51` | owner's local checkout and `HANDOFF.md` 3.1 | Historical (stale local checkout; 115 commits behind main); not used for any verdict | See K-13 of the readiness report |
| `draqen-ui` | `baadc5ac` (main) | 2026-12-04 | Head re-verified at 21:05 IST (unchanged); scaffold-only content re-read from a fresh clone at this head by the readiness review pass (151 tracked files; 101 under `src/`) | `git ls-remote`; the owner's local checkout `fda68bf` is stale and historical |
| `draqen-mock-ui` | `5449a71` (`5449a713`, main) | 2026-12-04 | Re-verified against current main (head unchanged); unit tests and bundle size re-run on it during the review | `git ls-remote`; smoke suites not run |
| `draqen-mock-ui` | `2467ace` | owner's local checkout | Historical: the figures 189 tests, 159.3 KB and 91 routes belong to it and are history only | Superseded by `5449a71` |

Companion files: `DECISION-REGISTER.md` in this folder (owner decisions, including batch 42; this report refers to its areas by name only and does not repeat the rows), `docs/build/*`, `docs/19-build-order.md`, `docs/features/F00..F30`, `HANDOFF.md`, `TODO.md`, `ROADMAP.md`.

## 1. Summary and legend

### 1.1 Method and evidence baseline

- **Code baseline checked:** `draqen-api` `origin/main` at `45c7ddf` (Dec 4 2026, merge of PR #61, U102). 67 pull requests exist, all merged, none open. The docs say main is `2e7bebb5` and PR #61 is open; both statements are stale (see K-12 and K-13).
- **How code was verified:** by reading the tree of `origin/main` (read-only, no checkout change): packages under `internal/`, migrations under `db/migrations/`, test files, `Makefile`, `.github/workflows/*`, `contract/*`, `go.mod`, and the PR list. A unit is called merged only when a PR with its id (or its code) is on `main`.
- **Size of what exists (counted on `origin/main`):** 572 non-test Go files under `internal/` (754 across the whole repository excluding `testdata/`: `internal/` 572, `tools/` 174, `cmd/` 5, `contract/` 1, `tests/` 2) and 696 test files; 1,733 `func Test*` functions; 226 test files with `dbtest` in the file name (280 carry a `dbtest` build tag; re-counted on a fresh clone of `45c7ddf`, Dec 4 2026, which replaces the earlier 227); 16 migration files, all in `db/migrations/platform/` (last `20260101000700_user_cursor.sql`). The other 57 module directories under `db/migrations/` hold only a `.gitkeep`. Every feature module under `internal/<module>/` (F01 to F28 areas) holds exactly two files, `doc.go` and `ports.go` (a package comment and an empty interface placeholder).
- **Script output quoted, not recomputed:** `python3 tools/work-units/build.py` (run on a scratch copy, so no tracked file changed): `units=1230 problems=0`, `session_days=1435.0`, `after_first_release_units=83 (86.0 session-days, not counted)`, `critical_path=22.0 days (15 units)`, workers 5/10/20/40/80 give 288.0/144.5/73.0/37.0/22.0 days. These match `HANDOFF.md` 3.2 and `docs/19-build-order.md`. `skiplist.py --check` was not run when this report was first written; it was run in the Dec 4 2026 readiness review pass (`READINESS-REVIEW-2026-12-04.md` section 10) and printed `skipped_units=103 skipped_days=110.5 counted_units=1230 critical_path=22.0 days (15 units) unchanged`.
- **Derived by this review, not by a script of the repository:** the merged-unit list (from PR titles), the per-feature merged counts, the "dependency edges satisfied now" list in section 4.3, and the remaining critical-path days. They use `work-units.json` as input and are labelled DERIVED where used.

### 1.2 Classification legend (exactly one per finding)

| Class | Meaning in this report |
|---|---|
| Owner-approved | An owner decision recorded in `DECISIONS-ANSWERED.md` or an ADR; binding. |
| Proposed / awaiting owner approval | A proposal, recommendation or default not yet approved. |
| Superseded decision | An earlier decision or plan replaced by a later one. |
| Deferred to a later release | Planned, kept, outside the counted first release. Not cancelled. |
| Explicit non-goal | Recorded as out of scope by a decision. |
| Missing specification | A gap in the docs that stops or weakens implementation. |
| Mock-only behaviour | Exists only in the clickable mock or in docs, not in production code. |
| Implemented | Code on `draqen-api` `main` with tests; verified in the tree. |
| Partially implemented | Some of the unit or area is on `main`; the rest is not, or is not wired. |
| Not implemented | No production code on `main` (placeholders and stubs count as none). |
| Not verified | Could not be confirmed from the docs or the code in this review. |

For spikes and external resources: Implemented = run with a report or resource exists; Partially implemented = run with an open confirmation; Not implemented = not run or does not exist.

### 1.3 Counts per classification

All classified rows of sections 2 to 6 and the proposal tables of sections 7 and 8 (rows whose first cell is an id such as `P-01`, `A-05`, `K-03`), recomputed by script after review round 1 (rows added by splitting compound rows: B-25b, T-12b, T-13b, T-15b) and again in the Stage 1 follow-up of Dec 4 2026 (ten rows added: A-TT-1, A-ITSM-1 to A-ITSM-3, B-29 to B-32, DR-11, O-12; 233 before).

| Classification | Findings |
|---|---|
| Owner-approved | 6 |
| Proposed / awaiting owner approval | 59 |
| Superseded decision | 6 |
| Deferred to a later release | 6 |
| Explicit non-goal | 3 |
| Missing specification | 25 |
| Mock-only behaviour | 4 |
| Implemented | 23 |
| Partially implemented | 17 |
| Not implemented | 70 |
| Not verified | 24 |
| **Total classified findings** | **243** |

### 1.4 What the report concludes

1. **Wave 1 platform kit (F00) is the only code that exists.** 59 of its 96 counted units (plus F27-I47) are merged: 60 units, 60.5 of 1,435.0 session-days (4.2 percent). Everything in F01 to F29 is unbuilt in production code.
2. **The kit is not yet runnable end to end.** No binary exists (`cmd/*/main.go` are empty stubs), bootstrap (U23) and the config engine (U21) panic with "not implemented", the SQS and Lambda adapters (U15) do not exist, and there is no AWS SDK in `go.mod`. Libraries and migrations are tested; nothing is wired into a process.
3. **The first feature modules are gated by a chain, not by one unit:** U21 and U23 (owner-approved gate for the F01 and F02 database-only parts, B39-11), and U23 itself needs U15 (needs Floci or AWS). The AWS ceiling is not approved, so this chain is blocked by an owner action.
4. **Contract fragments are placeholders.** The `contract/` folder holds 34 YAML files. Only `_base.yaml`, `common.yaml`, `platform.yaml` (two routes, `/health` and `/version`) and the 99-byte `breaking-allow.yaml` have content; the other 30 fragments are 283 to 309 bytes each. `contract/PASTE-LOG.md` shows every paste check "not run". The ready-unit rule of `18-parallel-build-plan.md` (contract section merged) is therefore not met for any feature module.
5. **Most spikes that gate real-infrastructure defaults have not run** (S4 except step 12, S6, S9, S10, S12, S13; S11 has no brief; S14 to S21 are proposals). Some merged units (U05, U55, U48, U52) are listed in the docs as gated by spikes that have not run; their numbers are unverified.
6. **Governance settings are partly open:** no required status checks on `main` (verified through the repository API), the AWS role trust restriction is an owner TODO, `deploy-dev` is a placeholder step, several CI jobs are `echo TODO`.

### 1.5 Top 10 blockers (ranked; details in section 3)

| Rank | Blocker | Item |
|---|---|---|
| 1 | AWS spend ceiling (USD 98 proposal) not approved; no CDK app or harness written; blocks S4, S6, S9, S10 and the real-AWS parts of S2/S2b | B-01, X-02 |
| 2 | U15 (SQS and Lambda adapters) needs Floci or AWS; blocks U23, U24, U30 and the owner-approved F01/F02 start gate | R-03, D-02 |
| 3 | U21 (config engine) and U23 (bootstrap) unbuilt; U23 is the wiring for every merged library | R-01, R-02 |
| 4 | Contract fragments are placeholders; paste check not run for any fragment | K-06, A-04 |
| 5 | Neon project and key not provided; Neon arms of S4, S8 H14 and the roles script on Neon are unmeasured while Neon is the default database | X-01, SP-04 |
| 6 | Owner questions of TODO 7.3 to 7.6 (about 36 rows) unanswered; ADR-013 and ADR-014 (and ADR-004/005/006/009) still "Proposed" while code is merged | B-03 to B-10 |
| 7 | No required status checks on `main`; CI jobs for size budgets, contract diff, SBOM and deploy are placeholders | C-01 to C-05 |
| 8 | S9, S10, S11 not run or not written; the tenancy runtime (U43 to U51) and F25 console cannot start | SP-06, SP-07, SP-08 |
| 9 | Legal reviews not done: licence, ban text, trial-abuse hashing, retention numbers, OCI terms; blocks launch and F30, not Wave 1 | L-01 to L-04 |
| 10 | U64 audit integrity residuals (hourly wiring, delete-marker evidence gap, unauthenticated erasure) and the open forged-context residual in U66 | B-17, RK-14, RK-15 |

## 2. State of the code per feature area

### 2.1 What the platform kit (F00) delivered on `main`

Merged units (59 of the 96 counted F00 units), derived from PR titles #1 to #66: U00 to U14, U16 to U20, U22, U25, U29, U40 to U42, U48, U52, U55 to U59, U62 to U66, U72, U73, U75 to U77, U79 to U83, U85, U87, U88, U95 to U100, U102, U103, plus F27-I47 (PR #11). The PR list also holds five fix PRs (#37, #39, #48, #49, #50) and the public-readiness chore #67.

| ID | Delivered area (units, PRs) | Evidence on `main` | Class | Remaining or caveat |
|---|---|---|---|---|
| P-01 | Frozen interfaces and fakes (U00, U42, U72, U73; #1, #6, #8, #7) | `internal/platform/*/doc.go`, `iface.go`, `testkit/fakes*.go`, `tenancy/placement.go`, `fanout/api.go`, `tenantcache/` | Implemented | Interfaces only for placement, fleet, admission, fan-out (see P-22). |
| P-02 | Primitives (U01, U02): clock, ids (UUIDv7), sqlb, fracindex, reqctx, apperr | `internal/platform/{clock,ids,sqlb,fracindex,reqctx,apperr}`; PRs #3, #2 | Implemented | None. |
| P-03 | Generators and codegen (U03, U04, U41, U75, U76, U82) | `tools/gen/*` (47 source, 24 test files), `internal/gen/*`, `catalogs-snapshot/` | Implemented | Generated Go is not committed; CI checks out the docs at a pinned revision (catalogue sync is an owner step each batch). |
| P-04 | DB layer and Neon mode specifics (U05, U55, U79, U98, U102; #14, #32, #41, #52, #61) | `internal/platform/db` (19 source, 46 test files); `tools/lint/neonlint`; PgBouncer suites | Implemented | Defaults (exec modes, pool sizes, wake retry) unmeasured on real Neon or RDS: S4 not run (SP-04). |
| P-05 | Migration runner and lint (U06) | `internal/platform/migrate` (21 source, 17 test); `tools/lint/migrationlint`; `db/migrations/modules.yaml` (58 modules) | Implemented | Fleet runner U46 not built (R-11). |
| P-06 | Platform tables, roles, grants, RLS (U58 + follow-up #51, U80, U81, U85, U96, U64, U66, U65, U97 contract file) | 16 files in `db/migrations/platform/`; `deploy/sql/draqen_roles.sql`, `neon_roles.sql`; `tests/roles/` (60 test files) | Implemented | Neon behaviour of the roles script UNVERIFIED (TODO 7.4). U85 deploy-order gate (K-09). |
| P-07 | Router core, auth and tenancy middleware, idempotency (U08, U09, U17, U87) | `internal/platform/router` (29 source, 33 test); `idempotency`; `versioning` | Implemented | The contract defines only two platform paths (`/health`, `/version`); no binary serves them. |
| P-08 | Authorization engine and visibility composer (U10, U11, U82, U83) | `internal/platform/authz` (25 source, 26 test), `visibility` (17, 25) | Implemented | S8 re-run list open (SP-05); Terms over-hide U93 not built. |
| P-09 | Events: Unit, outbox, change_log, sync id, detached emission, relay, consumer inbox (U12, U13, U40, U62, U63) | `internal/platform/events` (37 source, 55 test), `syncid`, `outbox`; `tests/lockorder/` | Implemented | Relay, scheduler ticks and consumer are libraries; no process runs them (P-23). |
| P-10 | Queue Postgres adapter, jobs, scheduler (U14, U16) | `internal/platform/queue` (16, 24), `jobs`, `scheduler` (9, 10) | Implemented | SQS adapter absent (R-03). |
| P-11 | Entitlements, usage meter, flags, rate limit (U18, U19, U88, U97) | `entitlements`, `usage`, `flags`, `ratelimit` (30 source, 35 test) | Implemented | Limiter capacities UNVERIFIED until S8 re-run. |
| P-12 | Settings framework (U20, U96; #64, #58) | `internal/platform/settings` (21, 21); migration `...000600_settings.sql` | Implemented | Key `shell.layout` excluded (undefined `$ref`); snapshot-cache inconsistency proposal open (B-16). |
| P-13 | Observability library (U22) | `internal/platform/obs` (12, 9) | Implemented | Tenant fields and metrics U53 not built. |
| P-14 | Tenant envelope encryption and cache keys (U48) | `internal/platform/tenantkms` (10, 10), `tenantcache` | Partially implemented | Fake provider only; `go.mod` has no AWS SDK, so no real KMS adapter; the acceptance text "real in nightly" has no nightly job. |
| P-15 | Lints (U25, U52, U59, U62, U99, U100, U103) | 14 lint directories under `tools/lint/` (174 source, 79 test files); `Makefile` targets `lint-platform`, `lint-fixtures` | Implemented | Residual gaps in section 6 (RK-12, RK-13). |
| P-16 | Tenant isolation and RLS security suite (U29, #34) | `internal/platform/testkit/security/` | Implemented | Exemptions with expiry remain (one expires 2027-06-30); owner's 17 table decisions UNVERIFIED (B-11). |
| P-17 | Visibility oracle harness (U57, #62) | `internal/platform/testkit/oracle`, `tests/oracle` | Partially implemented | Synthetic endpoint only; `RequireReal` is switched on by F04-U36. |
| P-18 | Audit sealer, anchor writer, verifier (U64, #59) | `internal/platform/audit/{seal,anchor,verify}*.go`; `...000630_audit_sealing.sql` | Partially implemented | No binary runs the hourly tick (gate test pins it); delete-marker evidence gap; erasure not authenticated; rewrite before next anchor undetectable (stated residual). |
| P-19 | Authorization epochs (U66, #56) | `internal/platform/authzepoch`; `...000610_authz_epochs.sql`; `tests/roles/epochs_*` | Implemented | Forged-context residual (RK-14). |
| P-20 | Per-user cursor (U65, #66) | `internal/platform/usercursor`; `...000700_user_cursor.sql` | Implemented | One Minor open: liveness probe can mask `ErrBadCursor`; aborted-transaction end-to-end case UNPROVEN. |
| P-21 | Ports package (F27-I47, #11) | `internal/platform/ports` (25 source, 19 test) | Implemented | Real adapters (ObjectStore, Keybox, SecretStore) not built. |
| P-22 | Tenancy runtime (U42, U09 resolution) | `internal/platform/tenancy` (resolve.go; placement and Resolver are interfaces); `fleet/api.go`, `admission/api.go`, `fanout` (`ErrNotImplemented`) | Partially implemented | Resolver, PoolSet, fence, fleet runner, admission, fan-out runtime: not built (R-10, R-11). |
| P-23 | Process wiring and binaries | `cmd/{server,lambda,worker,scheduler,dq}/main.go` are `func main() {}`; `bootstrap/stubs.go` panics | Not implemented | U23, U24 (R-02, R-04). |
| P-24 | CI and Make gates (U77, U99, U100, workflows) | `platform-checks.yml`: catalogue check, gen, smallfiles, platform lints, fixtures, race tests; `ci.yml`: lint with pinned golangci-lint, unit, build arm64 | Partially implemented | `ci.yml` jobs for oasdiff, size budgets, Floci e2e, UI e2e, CDK synth, SBOM and deploy are `echo TODO` (C-03). |
| P-25 | Testkit (U07, U95) | `internal/platform/testkit` (51 source, 76 test files); template-database clone as `draqen_app` | Implemented | U101 (container prefix, reaper opt-out) unbuilt (R-08). |

### 2.2 What remains of F00 (37 of 96 counted units; 37.0 session-days; DERIVED)

| ID | Unit(s) | Evidence of absence | Class | Gate or note |
|---|---|---|---|---|
| R-01 | U21 config drafts and versions engine | `internal/platform/config/stubs.go`: `panic("config: not implemented (F00-U21)")`; only `Bump` exists as an interface | Not implemented | Depends U20 (merged). Dependency edges satisfied now (4.3); not a readiness statement. Needed for F03 and F01/F02 gate. |
| R-02 | U23 bootstrap and module wiring | `internal/platform/bootstrap/stubs.go`: `const stub = "bootstrap: not implemented (F00-U23)"` | Not implemented | Needs U13 to U16, U19 to U21: U15 and U21 first. |
| R-03 | U15 SQS adapter and Lambda adapters; must implement `PublishFenced` | `internal/platform/queue/stubs.go` "not implemented (F00-U15)"; `internal/platform/adapters/doc.go` only; no AWS SDK in `go.mod` | Not implemented | Docs say needs Floci or AWS (batch 7 section 2); golden-test parts could use fakes: Missing specification of which parts can run without Floci (K-10). |
| R-04 | U24 binaries (`server`, `lambda`, `worker`, `scheduler`) | `cmd/*/main.go` empty | Not implemented | Needs U15, U23. |
| R-05 | U26 `dq` dev tooling, U27 conformance harness, U28 fixtures and mock server, U31 perf harness, U32 runbooks | no `devtool`, `conformance`, `mockserver`, `perf/` content (`perf/.gitkeep`) | Not implemented | U27 needs U04, U07 (dependency edges satisfied; it also reads the contract files that F28-U01 will merge, so its order against F28-U01 must be confirmed before it starts, see READINESS-REVIEW section 5, condition 5). |
| R-06 | U30 Floci e2e | no `e2e/platform/` | Not implemented | Needs U15, U24, U26; Floci spike S1 is GO-with-fallback. |
| R-07 | U60 two-step claim helper, U61 zero-rows suite | no `db/claim.go`, no `zerorows.go` | Not implemented | Dependency edges satisfied (4.3, not readiness); U61 needs U57 plus U58. |
| R-08 | U101 test containers prefix and reaper opt-out | proposal row only | Proposed / awaiting owner approval | Dec 4 proposal. |
| R-09 | U67 partition job v2, U68 hold-aware drop, U69 `audit_payloads` writer and retention matrix test, U70 `erasure_targets` and `erasure.redact`, U71 PG16 apply CI step and manifest lint | `internal/platform/partition/doc.go` only; no `partitions/`, `erasure/` | Not implemented | U67 must keep the 48 h inbox retention rule (U85). U69 after U64 (merged). F00 doc rows still quote old `0007_`/`0010_` names (K-07). |
| R-10 | U43 resolver and control store, U44 db.Router and PoolSet | no `resolver.go`, `poolset.go` | Not implemented | Held behind S9 and Neon (docs H11, H12). |
| R-11 | U45 placement fence, U46 fleet runner, U47 admission gate, U49 fan-out runtime, U50 tenant-table registry generator, U51 isolation negative suite N1 to N14, U53 tenant observability, U54 fleet runbooks | `fanout.ErrNotImplemented`; `fleet/api.go` interface only | Not implemented | S9, S10, S11 (SP-06 to SP-08). F00 16.6 calls N1 to N14 a release blocker. |
| R-12 | U78 spectral baseline | `.spectral.yaml` is `extends: ["spectral:oas"]`, `rules: {}` since the initial import | Not implemented | Needs F28-U01. |
| R-13 | U84 events lints, U86 `change_log.change_group_id`, U89 to U94 follow-ups | proposal rows | Proposed / awaiting owner approval | Each row says "PROPOSAL awaiting owner". |
| R-14 | F00-U104 (tenantctxlint build-variant gap and swallowed redeclarations) | named only in `WAVE1-BATCH8.md` section 10; no row in the F00 table | Missing specification | Not a numbered unit; counted in no script. |

### 2.3 Feature areas F01 to F30 (production code in `draqen-api`; UI in `draqen-ui`)

All feature modules follow the same pattern: `internal/<module>/doc.go` plus `ports.go`, a `db/migrations/<module>/.gitkeep`, and a 283 to 309 byte contract fragment. Units are the counted numbers of `docs/19-build-order.md` section 2 (session-days in brackets). "Merged 0" below means no unit of the feature has a PR on `main`.

| ID | Feature (units, days) | Evidence of state | Class | First gate |
|---|---|---|---|---|
| A-00 | F00 platform kit (96, 96.5) | 59 merged; see 2.1 and 2.2 | Partially implemented | U15, U21, U23, U24. |
| A-01 | F01 auth realms, sessions (36, 40.0) | `internal/auth/{doc,ports}.go`; `contract/auth.yaml` 285 bytes; no `db/migrations/auth` file; `tenancy.Resolution` uses placeholder identity types | Not implemented | Owner-approved start: database-only parts after U20, U21, U23 (B39-11); the batch 7 table says also U15 and U24 (K-12). |
| A-02 | F02 members, roles, access (37, 50.0) | `internal/identity/ports.go` (types only) | Not implemented | Same as A-01; F02-17 has a soft edge to F03. |
| A-03 | F03 workspace, teams, blueprints (35, 43.5) | `internal/config` placeholder; U21 stub | Not implemented | U21. |
| A-04 | F04 issues core (49, 49.0) | `internal/issues/ports.go` placeholder; no `issues` tables migration; `contract/issues.yaml` placeholder | Not implemented | Contract paste check, F00 U21/U23, F04-U31 split proposal. |
| A-05 | F05 issue detail, comments, attachments, worklogs (32, 37.5) | `internal/{issuedetail,comments,timelog,attachments,richtext}` placeholders | Not implemented | F04 schema; ADR-007 converters Proposed. Time tracking layer 1 only: layers 2 to 5 of the owner-confirmed time tracking direction (Dec 4 2026) have no specification and no work units; no `internal/` placeholder exists for them (Missing specification; code state: Not implemented). |
| A-06 | F06 and F06b workflow, fields, gates (34, 44.0) | `internal/{workflow,fields,gates}` placeholders | Not implemented | F03 and F04 schema. |
| A-07 | F07 filters, search, views (33, 39.5) | `internal/{filter,search,views,issueviews}` placeholders | Not implemented | F04. |
| A-08 | F08 list, board, layouts, issue menu (43, 56.0) | production UI none; the mock (`origin/main` `5449a71`) builds the issue-menu rows M-KEY-1..3 and M-MENU-1..21 (M-MENU-22 partly), as mock evidence only | Not implemented | F26-U01 and F08-U02; on the critical path. |
| A-09 | F09 triage, my issues, home (31, 35.0) | placeholders | Not implemented | F04, F17. Triage covers external tickets and, in parity scope (owner-approved Dec 4 2026), internal requests. Out-of-office skipping and an external on-call schedule source are not specified (Missing specification). |
| A-10 | F10 projects, roadmap, initiatives (60, 62.0) | placeholders; no `projects`/`initiative_*` tables migrated | Not implemented | F04; ADR-015 "Proposed" with owner-approved amendments. |
| A-11 | F11 cycles, releases (32, 33.5) | placeholders | Not implemented | F04, F10. |
| A-12 | F12 documents, collab editing (42, 51.5) | `internal/{docs,collab}` placeholders; S2/S2b/S3 spikes done | Not implemented | Wave 0 spike unit F12-U00 is a spike; collab default OFF. |
| A-13 | F13 knowledge base (30, 36.5) | `internal/kb` placeholder | Not implemented | F07, F11 soft edges. |
| A-14 | F14 customers (43, 58.5) | `internal/customers` placeholder | Not implemented | F01, F02, F04. |
| A-15 | F15 SLA, calendars (32, 34.5) | `internal/sla` placeholder | Not implemented | F14, F04. |
| A-16 | F16 support desk, email (32, 40.0) | `internal/{desk,email,incomingwh}` placeholders | Not implemented | F14, F15; SES or SMTP. |
| A-17 | F17 notifications, realtime (36, 36.0) | `internal/{notify,realtime}` placeholders; the outbox and sync id of F00 exist | Not implemented | S6 gates the push half only. |
| A-18 | F18 rules engine (29, 31.5) | `internal/rules` placeholder | Not implemented | F12 `filterast` soft edge. |
| A-19 | F19 webhooks, API keys, OAuth (39, 38.5) | `internal/{webhooks,apikeys,oauth}` placeholders | Not implemented | Part of the API v1.0.0 slice. |
| A-20 | F20 integrations: git, Slack, Teams (38, 47.5) | `internal/integrations` placeholder | Not implemented | F18 soft edges. |
| A-21 | F21 import, sync, export (34, 44.5) | `internal/{importer,syncer,exporter}` placeholders | Not implemented | F04. |
| A-22 | F22 audit, retention, security levels (37, 43.0) | only the F00 audit sealer (P-18); `internal/{audit,retention,security}` placeholders | Not implemented | F23, F17 soft edges. |
| A-23 | F23 dashboards, analytics (29, 42.0) | `internal/{dashboards,analytics,reporting}` placeholders | Not implemented | F25 entitlements soft edge. |
| A-24 | F24 translation, glossary (30, 27.5) | `internal/translation` placeholder | Not implemented | F03 settings. |
| A-25 | F25 billing, plans, instance admin (54, 67.0) | `internal/{billing,licensing,instance,usage}` placeholders; F00 entitlements and usage libraries exist | Not implemented | U45 to U55 gated by S9; Stripe test account. |
| A-26 | F26 UI shell and sync engine (47, 52.5) | `draqen-ui` has 101 tracked files under `src/` (97 README or `.gitkeep` files and 4 JavaScript stubs of one or two lines; re-counted on `baadc5a`); tooling never installed (`npm install` untried per HANDOFF) | Not implemented | Owner go for UI coding; S5 PASS and S7 GO are scratch prototypes, untracked. |
| A-27 | F27 infra, deploy, observability (72, 83.0) | Done: I47 ports, `deploy/compose/docker-compose.yml`, `deploy/sql/*`, two workflows. `deploy/cdk/` holds `.gitkeep` files only; `deploy/helm`, `deploy/gcp` empty | Partially implemented | I02 (needs Secrets Manager and `rds_iam`), I01 to I06, I13, I70 to I72 are S4-gated. |
| A-28 | F28 SDKs, CLI, MCP, explorer (47, 53.0) | `cmd/dq/main.go` empty; `sdk/.gitkeep`; F28-U01 (contract merge tool) not merged; `Makefile` `gen` is a placeholder | Not implemented | F28-U01 needs U56 (merged). |
| A-29 | F29 mock coverage, code reviews, E2E (41, 61.5) | no `e2e/`; mock covers part of it | Not implemented | UI and feature units first. |
| A-30 | F30 archive tiering (18 units, 23.0, not counted) | no code | Deferred to a later release | S12 not run; counsel review; plan-gate answer X5. |
| A-TT-1 | Time tracking layers 2 to 5: time capture, timesheet management, cost and billing, resource planning (owner-confirmed Dec 4 2026; F05 1.2) | No specification, no unit, no placeholder; the owning documents, data-model sections, atoms, events, entitlements and UI specifications do not exist (Missing specification). Layer 1 is A-05 and T-07 | Not implemented | Owner answers Q-TT-1 to Q-TT-12 first; write the L2 to L5 specifications before any unit. |
| A-ITSM-1 | Internal workplace and IT requests (Asks equivalent; owner-approved boundary, Dec 4 2026) | No specification beyond F09, F16 intake sources and F20 RULE-27; no units (details are Missing specification) | Not implemented | Blocked by Q-ITSM-1 (object model). Do not create units before it is answered. |
| A-ITSM-2 | External on-call provider integration (appropriate integration is in parity scope, owner-approved Dec 4 2026, CAP-ITSM-2; provider, direction, use, for example triage rotation, and release are undecided) | No specification, no unit id (Missing specification) | Not implemented | Blocked by Q-ITSM-5; would depend on F09 and the F20 provider framework. |
| A-ITSM-3 | Separate ITSM modules (incident, problem, change, CMDB, IT asset, full catalogue, enterprise on-call platform) | None planned; code state: Not implemented | Explicit non-goal | No work units and no readiness gate (at this stage; owner may revisit; recorded Dec 4 2026). |

### 2.4 Other repositories

| ID | Repository | Evidence | Class |
|---|---|---|---|
| M-01 | `draqen-mock-ui` (review mock, 114 inventory rows, 12 personas) | `origin/main` `5449a71`; 303 tests and 163.1 KB gzip first load, re-run by MD (section 4); the figures 189 tests, 159.3 KB and 91 routes belong to the older commit `2467ace` and are history only; smoke suites not re-run | Mock-only behaviour |
| M-02 | Mock rows not built even in the mock (M-MENU-22 partly, M-INIT-1..10, roadmap group-by initiative, team project status override; M-KEY-1..3 and M-MENU-1..21 are built in the mock) | `docs/review/ui-design/MOCK-TODO.md` | Mock-only behaviour |
| M-03 | Mock smoke suites, accessibility runs and i18n audit | the unit tests and bundle size were re-run by MD on `5449a71` (303 tests, 163.1 KB); the smoke suites were not run | Not verified |
| M-04 | `draqen-ui` production UI | scaffold and review copies; README says "Status: docs only, no code yet" and also still says "private repository" (stale since batch 41) | Not implemented |

## 3. Blockers and dependencies

### 3.1 Owner decisions blocking or shaping implementation

This section names the decision areas and the item they block. The rows themselves, their options and recommendations live in `DECISION-REGISTER.md`; areas below use the register's likely headings (infrastructure and spikes, tenancy and isolation, platform kit, API contract, security governance, legal). Where the register uses other headings, its headings win.

| ID | Area | Decision blocking | Blocks | Class |
|---|---|---|---|---|
| B-01 | Infrastructure and spikes | AWS sandbox ceiling (USD 98 proposal: S4 40, S6 25, S2 confirm 8, S2b confirm 7, S9 10, S10 8; prices UNVERIFIED) after `cdk diff` and estimate | S4, S6, S9, S10, S2/S2b confirmation, F27-I02 and the AWS bootstrap, U15 (if tested on Floci in AWS) | Proposed / awaiting owner approval |
| B-02 | Infrastructure and spikes | Order of the Floci spike versus F01/F02 database-only parts: approved as "F01/F02 DB-only parts once U20, U21, U23 merge, Floci spike in parallel" | Start of F01 and F02 | Owner-approved |
| B-03 | Tenancy and isolation | ADR-013 (multi-company tiers) "Proposed"; recommendation: accept after S9 and S10 | U43 to U51, F25 U45 to U55 | Proposed / awaiting owner approval |
| B-04 | Portability | ADR-014 (ports and adapters) "Proposed" while I47 and adapters are being built against it | F27 I48 to I69, adapter packages | Proposed / awaiting owner approval |
| B-05 | Platform kit | ADR-004 (queue), ADR-005 (deployment), ADR-006 (auth), ADR-009 (i18n) still "Proposed" although U14, U16, U09 etc. are merged | Documentation truth, F01 | Proposed / awaiting owner approval |
| B-06 | Tenancy and isolation | D-MC-3, D-MC-4 and D-MC-6 to D-MC-16 multi-company defaults (D-MC-1 and D-MC-2 were answered in batch 9, D-MC-5 matches batch 10: RF C-062; schema tier timing, who may choose a silo, move pause 30 s versus 5 s); D-MC-12 needs S11 | Silo and schema tiers | Proposed / awaiting owner approval |
| B-07 | Pricing and plans | D-PRC-2 to D-PRC-12 pricing defaults (plan prices, poll floors, Neon plan for pooled production, PrivateLink) | F25 prices data, S4 re-verification | Proposed / awaiting owner approval |
| B-08 | Issue menu, hierarchy, ledger | TODO 7.3: batch 33 menu picks (`Shift+H`, copy, convert, insights, folders, drafts, `Y` chord), hierarchy picks W1B7-H1 to H8, ledger classification, spike order | F08 menu units, F10 hierarchy units | Proposed / awaiting owner approval |
| B-09 | Platform kit | TODO 7.4: roles and grants questions, U13/U15 consumer, U16 scheduler, U63/U79/U87/U88/U95 details, D-conv-1 (surrogate keys), U19 limits, API conventions X5/X6/X8 | Details of U15, U23, F04, F19 | Proposed / awaiting owner approval |
| B-10 | Naming and settings parity | TODO 7.5: PAR-1..9, batch 27 refinements, exact names NAM-2/7/8 (es and fr need a native reviewer) | UI strings, settings units | Proposed / awaiting owner approval |
| B-11 | Security governance | Which of the 17 U29 per-table decisions the owner approved before PR #34 merged (B39-12) | Confidence in the isolation suite exemptions | Not verified |
| B-12 | Security governance | Authenticated tenant binding of `ops.read_outbox_envelope` and `ops.claim_consumer_inbox` (batch 38a question 2; recommendation: keep the context setting as a bug guard now) | Hardening, S4 | Proposed / awaiting owner approval |
| B-13 | Platform kit | U85 deploy gate versus a `claim_consumer_inbox_v2` function | Rollout of migration `...000650` | Proposed / awaiting owner approval |
| B-14 | Platform kit | Proposed F00-U104 follow-up (build-variant false negatives of `tenantctxlint`) | Tenant-context lint coverage | Proposed / awaiting owner approval |
| B-15 | Process | Approval of companion test files (#61 nine, #62 thirteen, #64 testkit owner helper) | Merge audit trail | Proposed / awaiting owner approval |
| B-16 | Platform kit | U20 snapshot-cache inconsistency with repeatable-read readers (owner proposal) | Settings consistency under RR | Proposed / awaiting owner approval |
| B-17 | Security governance | U64 residuals: hourly wiring with U23/U24, delete-marker evidence gap (version-aware inventory or external journal), unauthenticated erasure, anchor retention sink | Integrity claim of the audit chain | Proposed / awaiting owner approval |
| B-18 | Platform kit | U96 mismatch: F00 8.7 against data-model 4.5 (`draqen_system` has no grant on `setting_defs`) and the later replacement of `settings_guard()` | Settings registry sync design | Missing specification |
| B-19 | API contract | X5 (402 or 403 for `entitlement_required`; recommendation 403), X6, X8, X10; API numbers marked UNVERIFIED (mint limit, MCP workspace cap, limiter capacities) | Contract paste check, F19, F28 | Proposed / awaiting owner approval |
| B-20 | Platform kit | F04-U31 split recommendation | F04 scheduling | Proposed / awaiting owner approval |
| B-21 | Infrastructure and spikes | S1 adoption-rule override (Floci "proposed, owner to confirm") | CI stage 7, nightly real-AWS smoke | Proposed / awaiting owner approval |
| B-22 | Evidence ledger | Run S14, S20, S15, S16 first (about 7 days); S17 to S19, S21 later | Schema simplifications; none adopted | Proposed / awaiting owner approval |
| B-23 | Review process | Goldfish findings (`docs/review-findings.md`), fresh Goldfish round before going public and re-review of `draqen-api` and `draqen-ui` before later waves | Wave gating | Proposed / awaiting owner approval |
| B-24 | Process | Rule D-B: no simplification without evidence, no feature cut | Scope of every schema or plan change | Owner-approved |
| B-25 | Process | Merge of the eight batch 7 PRs approved (ANS B40-1); migration naming rule (the merger renames out-of-order files) and mandatory second review round for U64, U66, U97 (ANS B39-8, B39-9) | Process of every later batch | Owner-approved |
| B-25b | Process | Batch 8: seven PRs are merged, but the approval of the batch 8 plan and of its five questions is not recorded in ANS (RF C-097, Q-28) | Whether batch 8 followed an approved plan | Not verified |
| B-26 | Platform | Defaults: Neon default in every environment, AWS Lambda primary, pooled tenancy default, Postgres anchor, no Oracle | All infrastructure choices | Owner-approved |
| B-27 | Platform | Oracle Autonomous DB is not supported (Postgres is the anchor) | Portability scope | Explicit non-goal |
| B-28 | Hierarchy | The flat-only initiative model, replaced by multiple parents (ADR-015 amended Dec 2 and Dec 3) | F10 schema | Superseded decision |
| B-29 | Internal requests | Q-ITSM-1: object model of an internal request (issue in triage, separate object, or form-created issue) | A-ITSM-1; any internal-request unit | Missing specification |
| B-30 | Internal requests | Q-ITSM-5: which on-call providers, which direction, which release | A-ITSM-2 | Missing specification |
| B-31 | Triage | Q-ITSM-3: F09 RULE-16 (fewest pending items) against Linear's in-turn rotation; out-of-office skipping | F09 round-robin assignment units | Proposed / awaiting owner approval |
| B-32 | Time tracking | Q-TT-1 to Q-TT-12: requirements, owning documents, entitlements and release of layers 2 to 5 | A-TT-1; none of them blocks the first release | Missing specification |

### 3.2 Spikes (S1 to S21, SL1 to SL3b)

Source: `docs/spikes/README.md`, `docs/build/SKIP-LIST.md` sections 3 and 4, `HANDOFF.md` 3.4, report folder (11 reports present). Gating columns quote the docs.

| ID | Spike | State | Gating (what waits) | Class |
|---|---|---|---|---|
| SP-01 | S1 Floci | Run: GO-with-fallback; nightly real-AWS smoke does not exist | F00-U30, U26, F27-I22, F01-U29, every "integration (Floci)" test unit | Implemented |
| SP-02 | S2, S2b collab and lock (local) | Run: GO (collab optional, lock default); real-AWS confirmation pending | F12 `Y` units, F27-I15 collab half | Partially implemented |
| SP-03 | S3 TipTap in Shadow DOM, S5 bundle, S7 sync engine, SL1 to SL3b | Run: GO, PASS, GO, NO-GO (own DnD), GO-with-fallback, GO, conditional. Open: S7 acceptance gates in Firefox, WebKit and a real device | F26 and F08 designs | Implemented |
| SP-04 | S4 Lambda cold start and DB modes | Not run except step 12 (`SET LOCAL ROLE` through the pooler, passed on Neon Nov 26); report not written | F00-U05 defaults, U55, F27-I02, I05, I06, I13, I70 to I72, the `dbAccess` default (9 units, 12.5 days) | Partially implemented |
| SP-05 | S8 gate and visibility perf | Run: GO-with-changes; re-run for restrictive RLS, Neon H14, cold-cache RDS numbers not run | U10, U11, U12 numbers, F04-U05, F26-U13, UNVERIFIED limiter numbers | Partially implemented |
| SP-06 | S9 tier move by logical replication | Not run (brief only) | U43 to U54, F25 U45 to U55 (23 units, 33.5 days), any silo | Not implemented |
| SP-07 | S10 fair queueing | Not run (brief only) | F27-I08, I14, I37, I38, F17-U32 (4 to 5 units) | Not implemented |
| SP-08 | S11 fleet, PoolSet, schemas per database | No brief written | D-MC-12, D-MC-16, schema tier, any silo | Missing specification |
| SP-09 | S6 hybrid push | Not run (brief only); push off by default | F17-U32/U33, F26-U14, F27-I15 stream half, I35 | Not implemented |
| SP-10 | S12 archive restore latency | Not run (brief only) | All 18 F30 units | Not implemented |
| SP-11 | S13 AES-GCM segment overhead | Not run (brief only) | F17-U42 to U45, F26-U48 to U51 (8 units, 11.0 days, not counted) | Not implemented |
| SP-12 | S14 to S21 evidence-ledger spikes | Proposals inside `docs/review/simplification-evidence-ledger.md` section 6; no brief files, none run (about 18.5 days) | Any simplification of schema or plan under rule D-B | Proposed / awaiting owner approval |
| SP-13 | Brief files for S14 to S21 | `docs/spikes/README.md` lists them with reports `S14-report.md` to `S21-report.md` but no brief file exists | Running them | Missing specification |
| SP-14 | Manual checks (keyboard layouts, touch, VoiceOver, colour filters) | Moved to the build and test phase by the owner; not launch blockers | Written test cases | Deferred to a later release |

### 3.3 AWS and Floci dependencies

| ID | Dependency | State | Class |
|---|---|---|---|
| X-02 | AWS sandbox (profile, region us-east-2, `dqspike-*` names and tags, teardown proof); no AWS resource has been created | Ceiling unapproved; CDK app and harness not written; the spikes README still describes a dedicated account (TODO 4) | Not implemented |
| X-03 | Floci: local emulator for stage 7 of CI and `dq up` | S1 run; no job uses it (`ci.yml` integration jobs are `echo TODO`); `FLOCI=1` in `make up` | Partially implemented |
| X-04 | AWS SDK and adapters in code | `go.mod` has pgx only, no AWS SDK; `internal/platform/adapters` empty; `deploy/cdk` empty | Not implemented |
| X-05 | AWS deploy role for CI | `deploy-dev` is a step that echoes a TODO; `AWS_CI_DEPLOY_ROLE_ARN` is a placeholder secret (the repository secret list is empty); the role trust restriction to the repository, ref and environment is an owner TODO | Not implemented |

### 3.4 External services and accounts

| ID | Service | State | Class |
|---|---|---|---|
| X-01 | Neon project and key (`NEON_API_KEY`, `NEON_DATABASE_URL`) for the Neon arms; spending notice and consumption limit | Not provided (spike project exists, only step 12 ran); the CI inventory says Neon-dependent stages skip visibly without the key | Not implemented |
| X-06 | Email (SES inbound and outbound, SMTP, SendGrid, Mailgun adapters of F16); Floci covers SES inbound only partially | Nothing built; no sending identity or domain | Not implemented |
| X-07 | Stripe (first billing provider of F25; test account, webhooks) | Nothing built | Not implemented |
| X-08 | Slack and Teams apps, git providers (F20); Salesforce and HubSpot connectors (owner decision: at launch) | Nothing built; which F20 or F14 units carry the connectors was not checked | Not verified |
| X-09 | Real KMS for tenant keys (U48), S3 for attachments and audit anchors (U64 needs a write-once sink for retention below one year) | Not built (ports only) | Not implemented |
| X-10 | Domain `draqen.dev` ownership | Unverified (owner TODO) | Not verified |
| X-11 | Firebase JWKS for the host dashboard auth (F01) | Spec only | Not implemented |

### 3.5 Legal and compliance reviews

| ID | Review | Blocks | Class |
|---|---|---|---|
| L-01 | Lawyer review of the proprietary licence (DRAFT banner stays); contact and governing-law placeholders | Any release or commercial use; the repositories are already public | Proposed / awaiting owner approval |
| L-02 | Ban text (trial 30 d, grace 30 d, then ban; no export; GDPR portability tension) and trial-abuse hashing | Launch; F25 ban units | Proposed / awaiting owner approval |
| L-03 | Retention numbers (30 day non-current versions, 35 day backups) and legal claims of F30, F22, F17 | F30; before launch for retention text | Proposed / awaiting owner approval |
| L-04 | OCI terms; dependency licence re-audit (`THIRD-PARTY-NOTICES`) | Distribution; the audit result is UNVERIFIED | Not verified |
| L-05 | External penetration test before launch, then yearly (D-test-10, an accepted default without interview, ANS L77; DR PLT-11) | Launch | Proposed / awaiting owner approval |

### 3.6 CI and security settings

| ID | Setting | State (verified Dec 4 2026 through the repository API and the workflow files) | Class |
|---|---|---|---|
| C-01 | Required status checks on `main` (`platform-checks`, `dbtest`, `smallfiles`) | The API returns no `required_status_checks`; the rule requires a pull request with 0 approvals, no force push or deletion, administrators not enforced. The `ci-cd.md` checklist (1+ review, merge queue, linear history) differs | Not implemented |
| C-02 | AWS role trust policy restricted to the repository, ref `main`, environment `dev` | Owner TODO; cannot be seen from the repository | Not verified |
| C-03 | `ci.yml` placeholders: oasdiff breaking check, Lambda zip size budgets (`ls` only), Floci integration, UI Playwright, CDK synth with cdk-nag, SBOM and licence check, deploy | Steps are `echo TODO` | Not implemented |
| C-04 | Environment `dev` with required reviewer and branch policy `main` | Present (the API shows `required_reviewers` and `branch_policy`); a `deploy-dev` run waits on every push to `main` (a run was in `waiting` state); an accidental approval would run the job, today a placeholder and later a real deploy | Implemented |
| C-05 | `GITLEAKS_LICENSE` secret; secret scanning, push protection, private vulnerability reporting, read-only workflow token | Last four on (batch 41); the licence secret unset | Partially implemented |
| C-06 | A real nightly job for KMS, S3 and real-AWS smoke named in several acceptance rows | Does not exist | Not implemented |

### 3.7 Unresolved contradictions that affect design

| ID | Contradiction | Docs | Effect | Class |
|---|---|---|---|---|
| K-01 | "Launch only when everything planned is finished; phases are build waves" versus "first release" and 83 units tagged `after` (86.0 days) plus F30 and 103 skip-list units | `04-phases.md` header, `ROADMAP.md` 1 versus unit tables | Defines what must exist at launch; section 5 uses the counted-unit reading, but the term "first release" is not defined in one place | Missing specification |
| K-02 | ADR-008 is "Accepted (Nov 22)" (ANS B17 D8). TODO 7.6 item 4 and `build/SKIP-LIST.md` (U7, O19) asked to move it to Accepted; both were corrected in Stage 1 (RF C-059 to C-061); ADR-004, 005, 006, 009, 013, 014 remain Proposed with status notes (RF Q-21) | `adr/008`, `TODO.md` 7.6 | Authorization design status is Accepted; the other ADRs are open | Owner-approved |
| K-03 | ADR-013 and ADR-014 are "Proposed" while U42, U48, U52, U72, U73, I47 (built against them) are merged | `adr/013`, `adr/014` versus PR list | Code ahead of decision | Proposed / awaiting owner approval |
| K-04 | The spike gating table lists U48 and U52 (merged) under S9 and U05, U55 (merged) under S4 | `SKIP-LIST.md` 3.1 | Merged units have unmeasured numbers; the table implies they cannot start | Missing specification |
| K-05 | Batch 7 table says F01/F02 start when U20, U21, U23, U15 and U24 are merged; the owner-approved text and batch 39 B39-11 say U20, U21, U23 | `WAVE1-BATCH7.md` section 2 line versus section 9 item 5, `DECISIONS-ANSWERED.md` B39-11 | Defines the start gate of F01 and F02 | Missing specification |
| K-06 | Ready-unit rule requires the contract section merged; every paste check is "not run" and fragments are placeholders | `18-parallel-build-plan.md`, `contract/PASTE-LOG.md`, `contract/*.yaml` | No feature unit meets the rule today | Missing specification |
| K-07 | F00 doc unit rows quote old migration names (`0007_audit_sealing.sql`, `0009_authz_epochs.sql`, `0010_partition_classes.sql`, `0011`, `0012`, `0004_fence_keys.sql`) while the runner uses timestamp names (`...000630`, `...000610`; proposals `...000800` for U67) | `F00` section 10 rows U45, U64, U66, U67, U68, U70 | Future units may create the wrong file names | Missing specification |
| K-08 | U66 file list says the migration is `0009_authz_epochs.sql`; the merged file is `20260101000610_authz_epochs.sql` | same | as K-07, resolved in the code | Superseded decision |
| K-09 | U85 plan said migration `...000620`; merged name is `...000650`; the original code PR was dropped and rescoped | `WAVE1-BATCH7.md` versus code | Name drift; deploy gate "release the binary that pins the new body before `...000650`" | Superseded decision |
| K-10 | U15 is listed as needing Floci or AWS, but its acceptance text names golden conversion tests and a partial-batch response that can be unit-tested with fakes | `F00` row U15 versus batch 7 section 2 | Which parts of U15 can start without AWS is not specified | Missing specification |
| K-11 | `data-model/01` 4.5 versus F00 8.7 (`draqen_system` grant on `setting_defs`); `data-model/00` role names (`draqen_migrate` versus `draqen_owner`) | `TODO.md` 4 and 2 | Roles and grants text | Missing specification |
| K-12 | Docs still say PR #61 (U102) is open and main is `2e7bebb5`; the repository shows #61 and #67 merged and main `45c7ddf` | `HANDOFF.md` 1, `ROADMAP.md` 2, `WAVE1-BATCH8.md` 10 | Status docs lag the code by one merge | Missing specification |
| K-13 | HANDOFF 3.1 says 51 pull requests, none open, main `b093f51`; 67 pull requests exist | `HANDOFF.md` 3.1 versus the repository | Stale counts | Missing specification |
| K-14 | `ROADMAP.md` 5 says "Nothing is public today"; `HANDOFF.md` process rules say repositories are private; the four repositories are public since batch 41 | `ROADMAP.md`, `HANDOFF.md` 4, `draqen-ui/README.md` | Publication status | Superseded decision |
| K-15 | `ci-cd.md` says a real GitHub Actions run and branch protection are "Not verified"; runs exist and protection is partly set | `ci-cd.md` 62 versus the repository | Stale text | Superseded decision |
| K-16 | Initiative "I-n" ids, label groups and other after-release items sit in unit rows with "U-F10-xx" ids while counted F10 rows are 60 | `SKIP-LIST.md` 1, F10 | Counting convention only | Deferred to a later release |
| K-17 | Table count: HANDOFF says 381 tables (with `user_cursors`), batch 39 says 380; the older 613 FK and 294 CHECK counts not re-run | `HANDOFF.md` 3.2 | Generated numbers only | Not verified |
| K-18 | UI language set and Linear-first names: batch 28 names versus mock strings still old (MOCK-TODO row 16) | `TODO.md` 3 | Names in the production UI | Missing specification |

## 4. Dependency graph and critical path

### 4.1 Where the build stands against the 22.0-day critical path

Critical path quoted from `build.py` and `SEQUENCE.md` section 1 (22.0 days, 15 units). Status column DERIVED from the PR list.

| # | Unit | Title | Days | Cumulative | Status on `main` |
|---|---|---|---|---|---|
| 1 | F00:U00 | Freeze interfaces | 1.0 | 1.0 | merged |
| 2 | F00:U02 | reqctx and apperr | 1.0 | 2.0 | merged |
| 3 | F00:U05 | DB layer | 2.0 | 4.0 | merged |
| 4 | F00:U55 | Neon DB mode specifics | 1.0 | 5.0 | merged |
| 5 | F00:U58 | Roles, grants, RLS migration | 2.0 | 7.0 | merged |
| 6 | F27:I02 | `migrate` bootstrap action for the DB roles | 0.5 | 7.5 | not built (S4-gated; needs Secrets Manager and `rds_iam`) |
| 7 | F26:F26-U01 | Repo scaffold, Vite lib build, lint, size-limit | 1.0 | 8.5 | not built (soft edge to F27 roots) |
| 8 | F08:F08-U05 | Worker index and protocol | 2.0 | 10.5 | not built |
| 9 | F08:F08-U06 | Engine evaluate, group, sort, nest, flatten | 2.0 | 12.5 | not built |
| 10 | F08:F08-U08 | `useIssueView`, store bridge, server fallback | 1.0 | 13.5 | not built |
| 11 | F08:F08-U10 | ListView, IssueRow, cells, groups | 2.0 | 15.5 | not built |
| 12 | F08:F08-U11 | Inline pickers, hover actions, context menu | 2.0 | 17.5 | not built |
| 13 | F08:F08-U16 | TableView | 2.0 | 19.5 | not built |
| 14 | F08:F08-U29 | E2E suites | 2.0 | 21.5 | not built |
| 15 | F08:F08-U30 | Docs and help content | 0.5 | 22.0 | not built |

DERIVED: 7.0 of 22.0 days of the critical path are merged; 15.0 days remain. The remaining chain is entirely UI (F26, F08) plus F27-I02. It is not the longest practical chain in calendar time, because it assumes zero review latency; the observed pace is 2 to 4 review rounds per PR (`WAVE1-BATCH8.md` section 10).

| ID | Finding | Class |
|---|---|---|
| D-01 | The critical path computed by `build.py` is a lower bound (zero merge latency, perfect availability); the docs advise 20 to 40 percent extra; the extra was not measured | Not verified |
| D-02 | Chain to the first feature modules: U20 (merged) then U21 and U15, then U23, then U24; U15 needs Floci or AWS; U23 needs U13 to U16 and U19 to U21; F01 and F02 database-only parts start after U20, U21, U23 (owner-approved) | Owner-approved |
| D-03 | F27-I02 on the critical path is S4-gated, yet F26-U01 reaches it only by a soft edge ("F1 repo"); the path therefore overstates the dependency of the UI on infrastructure | Missing specification |
| D-04 | The day-one width of 82 or 83 units in `19-build-order.md` section 4 assumed only F00-U00 merged; it is stale | Superseded decision |

### 4.2 Dependency chains that hold the most work

| Chain | Units behind it | Evidence |
|---|---|---|
| Config engine U21 then U23 | F03 (draft, publish), F01, F02, F06, F10, every module `Register` | F00 row U21, U23 |
| Contract paste check (F00-U56, F04-U01, F19-01, F28-U01, F28-U39) | API v1.0.0 slice (F04 core + F19a + F19c + F28a + MCP read tools) | `ROADMAP.md` 3 |
| S9 then U43 to U54, F25 U45 to U55 | Tenancy runtime, console, silo tier | `SKIP-LIST.md` 3.1 |
| S4 then F27-I02, I05, I06, I13, I70 to I72 | Infrastructure stacks, `dbAccess` default | same |
| F26-U01 then F26-U02..U16, F08 | All UI production code | critical path |
| F28-U01 then U78, F28-U02..U39 | SDKs, CLI, MCP | A-28 |

### 4.3 Dependency edges satisfied now (DERIVED from `work-units.json`; hard edges only; not readiness)

Rule: a counted unit that is not merged has every named hard dependency merged (the Wave 0 spike unit F12-U00 counts as a unit; its own dependency U00 is merged). Merged set: the 59 F00 units whose pull requests are merged on `origin/main` (read from the merge commits of `draqen-api` `45c7ddf`: U00 to U14, U16 to U20, U22, U25, U29, U40 to U42, U48, U52, U55 to U59, U62 to U66, U72, U73, U75 to U77, U79 to U83, U85, U87, U88, U95 to U100, U102, U103) plus F27-I47 (60 units, 60.5 session-days). Result, reproduced by script from `work-units.json` in review round 1 of the Dec 4 2026 readiness change: **123 units** have every named hard dependency merged (122 without F12-U00), and **119** when soft dependencies must also be merged. The earlier figures of 124 and 120 are historical and are kept only for reference; the difference of one is explained: the earlier table listed F27-I45, whose dependency F27-I22 is not merged. This is a statement about dependency edges ("dependency edges satisfied"), not about readiness: it does not say that a unit is ready to implement, and it does not apply the batch plan gates (for example the contract merge tool F28-U01 and the contract naming rule hold the contract and mock units of F02 to F25 in `WAVE1-BATCH4.md` to `WAVE1-BATCH8.md`). The ready-unit rule and the proposed definition of ready (section 7) are separate; the ready-unit rule of `18-parallel-build-plan.md` (reviewed doc, merged contract fragment, fixtures, CI) is not met by feature units (K-06). See `READINESS-REVIEW-2026-12-04.md` section 4 and Appendix A.

| Feature | Units with hard dependency edges satisfied |
|---|---|
| F00 | 21: U15, U21, U27, U28, U31, U43, U44, U60, U61, U67, U69, U71, U84, U86, U89, U90, U91, U92, U93, U94, U101 (several are proposals, or S9/AWS-gated: U15, U43, U44) |
| F27 | 10: I01, I02, I10, I49, I50, I51, I54, I56, I58, I59 (the earlier table also listed I45; its dependency I22 is unmerged) |
| F03 | 9 |
| F05, F24 | 6 and 5 |
| F22 | 5 |
| F02, F04, F06, F08, F09, F12, F19, F23, F26 | 4 each |
| F13, F14, F15, F18, F28 | 3 each |
| F10, F11, F16, F17, F20, F25 | 2 each |
| F01, F07, F21, F29 | 1 each |

Practical reading (PROPOSAL, awaiting owner): of the F00 units with their dependency edges satisfied, U21, U27, U28 and U31 need neither AWS nor an open decision (U27 reads the contract files that F28-U01 will merge, `WAVE1-BATCH5.md` 31, so it may start only after its order against F28-U01 is confirmed; this platform-only start does not need the owner's UI coding go, which governs production UI code only: READINESS-REVIEW section 4.4). U60 is held on the Neon pooler measurement or a decided fallback; U61, U69 and U71 are in the unapproved batch 8 plan (U71 adds a CI workflow, owner territory); U67 waits on the partition-retention rule (`WAVE1-BATCH8.md` 27, 37, 202 to 206). U15, U43 and U44 wait on Floci or the S9 spike. The proposal rows (U84, U86, U89 to U94, U101) need owner approval first.

| ID | Finding | Class |
|---|---|---|
| D-05 | 123 units (the earlier 124 is historical, see 4.3) have their hard dependency edges satisfied by the script's own edges (dependency edges satisfied, not readiness), but only the F00 subset above has met interfaces, a test harness and a migration runner; feature units also need their contract fragment | Not verified |
| D-06 | The 33 feature-level references without a named unit (soft edges) hide real dependencies (for example F02-17 to F03, F08-U05 to F26) | Missing specification |
| D-07 | File-ownership conflicts between units: 0 exact and 0 glob (quoted from the generated `19-build-order.md` section 7; not re-derived) | Not verified |

## 5. Readiness per release train and phase

"Counted first release" means the 1,230 units (1,435.0 days) of `build.py`. "After the first release" means the 83 `after` units (86.0 days, `build.py`), plus F30 (18 units, 23.0 days) and F21-U35 and F21-U36 (2 units, 1.5 days); F30 and those two F21 units are prose tables that `build.py` does not parse, so they are outside the 1,230 counted units. Together 83 + 18 + 2 = 103 units and 86.0 + 23.0 + 1.5 = 110.5 days, the figures of `build/SKIP-LIST.md` (to be re-checked with `python3 tools/work-units/skiplist.py --check`). Both remain planned (rule D-B: nothing is cut to simplify). Milestones M1 to M6 and their gates and order are a PROPOSAL awaiting owner approval (`ROADMAP.md` 8); the train rows T-01 to T-06 below use them as labels and are not owner-approved release gates.

| ID | Train or capability | Must exist before it can start | State today | Class |
|---|---|---|---|---|
| T-01 | M1 platform kit complete (counted; milestone M1 is a proposal awaiting owner approval) | U15, U21, U23, U24, U26 to U28, U30 to U32, U60, U61, U67 to U71, tenancy runtime U43 to U54 (S9-gated) | 59 of 96 merged | Partially implemented |
| T-02 | M2 API v1.0.0 (F04 core + F19a + F19c + F28a + MCP read tools) | F01, F02, F03, contract paste check, SDK pipeline F28-U01, a deployed environment | None of the feature units merged | Not implemented |
| T-03 | M3 internal dogfood (UI spine F26, F08, F09 plus F10, F11) | Owner go for UI coding, F26-U01, S7 acceptance gates, F04 and F07 APIs | Mock only | Mock-only behaviour |
| T-04 | M4 service desk (F14 to F16, F13) | F01, F02, F04, F05, F17 (poll-only), an email path (SES or SMTP) | Nothing | Not implemented |
| T-05 | M5 enterprise and integrations (F20, F21, F22, F25, F18, F27 adapters) | S4, S9, S10 verdicts; Stripe; Slack and Teams apps | Nothing | Not implemented |
| T-06 | M6 launch review | Goldfish re-review, external pen test, legal reviews, public-readiness pass, owner decision | Public-readiness pass done for the four repositories (batch 41); the rest open | Partially implemented |
| T-07 | Worklogs (F05 slice b, entitlement `time_tracking`) | F04 issues and F05 detail units; duration parser (F05-U10, dependency edges satisfied); customer-visible worklogs need the setting `estimates.customer_visible_worklogs` | Counted in the first release; no code. Layer 1 only: layers 2 to 5 (timers, timesheets, cost and billing, resource planning) are Missing specification, so no readiness assessment is possible for them; they are not assumed to be first-release blockers under the current counted plan, and their placement is an owner decision (Q-TT-2) | Not implemented |
| T-08 | Documents (F12; collaborative editing default OFF, highest plan only, lock mode default) | F05 rich text (ADR-007 converters "Proposed"), editor package F12-U17 | F12 units are counted in `19-build-order.md` and not in the skip list; counted units not started; the S2 real-AWS confirmation is still pending | Not implemented |
| T-09 | Collaborative editing (Yjs) | Runtime enablement is a per-workspace setting that is OFF by default and gated by plan or add-on (F12 header, ADR-012; SUS-1); the F12 collab units are listed in `docs/features/F12-documents-collab-editing.md` and counted in `19-build-order.md`; S2 real-AWS confirmation; collab WebSocket stack | Spike S2 done locally (GO); default-off and plan gating are enablement defaults, not a release deferral, and no skip-list group covers F12 | Not implemented |
| T-10 | Knowledge base (F13; Plus and above) | F07 schema, F11 soft edges | Counted units not started | Not implemented |
| T-11 | Full customer service desk (F14 customers, F15 SLA and calendars, F16 support desk and email) | F01, F02, F04, F05, F17, F20 mocks | Counted units not started | Not implemented |
| T-12 | Desk items outside the plan | SMS, anonymous web forms, calendar layout, test-case management (`04-phases.md` "Not scheduled"; owner answers R1.5, R1.6, R5.4, R6.3 say not requested) | None built; revisitable by question (FC Q13) | Explicit non-goal |
| T-12b | User erasure and legal hold | `04-phases.md` still lists them under "Not scheduled", while F22, F30 and ANS B19 DEC-3 specify erasure targets and a legal-hold flag; the release for them is not decided (RF C-007, Q-08) | None built | Missing specification |
| T-13 | After-release groups: F05 later units, F17c and F26c strict data rules, F21 later adapters and F30-linked units, admin tier deferrals (owner decision Nov 24), initiative-later, initiative-attach-later | Entry criteria in `SKIP-LIST.md` section 1 (for example S13 for strict data rules, S12 for F30) | No code, entry criteria documented | Deferred to a later release |
| T-13b | Proposals tagged `after`: parity picks (Pulse, release pipelines, team permission defaults), settings parity units (AI and agents, Loops, MCP connectors, custom emojis, Google Sheets, agent personalization), issue-menu later units (view insights, convert to project, coding tools) | `SKIP-LIST.md` section 1: proposals awaiting owner (batches 26, 27, 33), none in the first release; the owner has not confirmed them | No code | Proposed / awaiting owner approval |
| T-14 | F30 archive tiering | S12 run with bytes per table at 100k issues, counsel sign-off on 30 and 35 day numbers, X5 answered, `tiered` tombstone reason | Brief only | Deferred to a later release |
| T-15 | Phase 3 scope: SAML, SCIM (no owning feature document: Missing specification for SCIM, RF Q-09); cross-company mode and operator tier (owner decision Nov 24, deferred until the first MSP customer) | Phase 3 entry; first MSP customer | Not started | Deferred to a later release |
| T-15b | Phase 4 scope: AI and Loops | Phase 4 entry; the owner has not approved the AI or Loops proposals (DR AIX-1 to AIX-3) | Not started | Proposed / awaiting owner approval |
| T-16 | Mock-based UI review (clickable mock, 12 personas) | Already exists; not production behaviour | Mock only | Mock-only behaviour |

## 6. Risks

### 6.1 Schema and model risks

| ID | Risk | Evidence | Class |
|---|---|---|---|
| RK-01 | Multi-tenant model: 381 tables in the generated model, 345 tenant tables, 96 polymorphic references, 4 `fk_no_index` (HANDOFF 3.2); the platform migrations hold 114 `CREATE TABLE` statements by text match (partitions included, not reconciled with the model). Every future migration must match the model | `docs/db`, `audit.py` figures in HANDOFF 3.2; platform migrations count | Not verified |
| RK-02 | Schema-per-company: maximum schemas per database (default 200, unverified); fleet migration time and catalogue size; S11 has no brief | `multi-company-deployment.md` D-MC-12, section 15 | Missing specification |
| RK-03 | Replica identity rule for every tenant table and DDL freeze of tenant tables before F01 to F06 depend on the S9 outcome | `spikes/README.md` S9 row | Not verified |
| RK-04 | Surrogate id plus `UNIQUE (workspace_id, id)` convention (D-conv-1) is only a recommendation; F02 to F06 migrations will bake it in | `TODO.md` 7.4 item 6 | Proposed / awaiting owner approval |
| RK-05 | Simplification candidates (91 ledger rows, 0 adopted) could change schemas after code exists: DM-X01 `issue_support` and `issue_stats`, DM-M10 `planning_snapshots`, small config tables | evidence ledger | Proposed / awaiting owner approval |

### 6.2 Performance budgets not verified

| ID | Budget | State | Class |
|---|---|---|---|
| RK-06 | Initiative rollup p95 under 300 ms at 100,000 issues (B39-1); must be measured before any counter or cache | Not measured; feature is after the first release | Not verified |
| RK-07 | Sync engine: bootstrap 50k scope under 20 s, delta p95 under 150 ms (S8 numbers 0.3 to 3.8 s and 4.8 to 73 ms at low concurrency); S7 gates in Firefox, WebKit and on a device not run; 100,000 issue cap | S7 and S8 reports | Partially implemented |
| RK-08 | API budgets: list p95 under 150 ms at 1M issues; limiter capacities and the 2,500 per hour workspace limit marked UNVERIFIED | `15-performance-budget.md`, `TODO.md` 7.4 | Not verified |
| RK-09 | Cold start under 150 ms p50 and Lambda zip sizes (api 25 MB, worker-events 20 MB, worker-jobs 25 MB, scheduler 10 MB): CI job only lists files; no binary exists | `ci.yml` build job | Not implemented |
| RK-10 | Tenancy budgets of F00 16.4 (resolve cache hit under 20 us, fence check under 0.1 ms, fan-out tick under 2 s) all "unverified" | F00 16.4 | Not verified |
| RK-11 | `lockorderlint` step budget at 2.8 of 3 million; U63 lock-order concurrency test (60 s, `lock_timeout` 2 s) | batch 6 notes | Implemented |

### 6.3 Security tooling gaps

| ID | Gap | Evidence | Class |
|---|---|---|---|
| RK-12 | `definerlint` (U59) is a text scanner, not a SQL grammar check; fail-closed on unknown forms; a model check compares it with `pg_proc` (`TestModelMatchesPostgres`); the real migration run is the backstop | F00 as-built U59 | Partially implemented |
| RK-13 | `tenantctxlint` false negatives with build variants and swallowed redeclarations (proposed F00-U104) | `WAVE1-BATCH8.md` 10 | Proposed / awaiting owner approval |
| RK-14 | Forged-GUC residual in U66: a session that can set `app.workspace_id` can bump one epoch by +1 per update; the definer functions are exactly as strong as `ws_isolation`; authenticated binding is open (test: `TestForgedContextIsNoStrongerThanWsIsolation`) | `tests/roles/forged_dbtest_test.go`, testing-strategy lesson 13 | Proposed / awaiting owner approval |
| RK-15 | Audit evidence gaps of U64: hourly sealer not wired, delete-marker evidence, erasure unauthenticated, a rewrite before the next anchor is not detected | F00 as-built U64 | Proposed / awaiting owner approval |
| RK-16 | Neon behaviour of the roles script (`neon_roles.sql`, non-superuser `rolbypassrls` assertions) UNVERIFIED beyond step 12 | `TODO.md` 7.4 | Not verified |
| RK-17 | Visibility oracle covers a synthetic endpoint only until F04-U36 switches on `RequireReal`; zero-rows suite U61 not built | P-17, R-07 | Partially implemented |
| RK-18 | Isolation negative suite N1 to N14 (F00 U51) is declared a release blocker but depends on the unbuilt tenancy runtime | F00 16.6 | Not implemented |
| RK-19 | Dependency licences and `THIRD-PARTY-NOTICES` not re-audited | batch 41 open list | Not verified |
| RK-20 | One history commit of `draqen-api` still holds a removed binary that exposes a local user name path; the repository is public | HANDOFF 3.6 | Not verified |

### 6.4 Operational risks

| ID | Risk | Evidence | Class |
|---|---|---|---|
| RK-21 | Docker and CI cost: `dbtest` takes about 15 minutes; the fresh-clone verification took 958 s for the `make test-db` equivalent and 198 s for race tests; arm64 hosted runners; shared Docker daemon rules; CI billing failed earlier and was resolved only by making the repositories public (free minutes) | batch 8 section 10, HANDOFF 3.6 | Not verified |
| RK-22 | A private repository would bring the billing risk back; the visibility decision is the owner's | HANDOFF 3.6 | Not verified |
| RK-23 | Review capacity: every PR had real Blockers; 2 to 4 rounds each; one reviewer refused an evasion-hunt prompt until rephrased; the merge train is the throttle, not CI | batch 8 lessons | Not verified |
| RK-24 | Scratch spike code lives in an untracked, unbacked 1.5 GB folder (`spikes-work/`) | HANDOFF 9 | Not verified |

### 6.5 Documentation debt

| ID | Debt | Evidence | Class |
|---|---|---|---|
| RK-26 | Status files lag the code by one merge (K-12, K-13, K-14, K-15) and the HANDOFF first lines mix Dec 3 and Dec 4 numbers | docs | Missing specification |
| RK-27 | ADR status lines disagree with the code and with each other (K-02, K-03, B-05) | ADRs | Missing specification |
| RK-28 | `docs/spikes/README.md` sandbox section describes a dedicated account; the plan uses an existing IAM user; S8 brief and report H14 wording; `testing-strategy.md` arms table not aligned to Neon default | `TODO.md` 4 | Missing specification |
| RK-29 | `PLAN-FOR-REVIEW.md` and the Goldfish prompt quote old line counts; Goldfish findings file exists but the decision column is unanswered | TODO 4, `review-findings.md` | Missing specification |
| RK-30 | F00 unit titles hold status words ("MERGED Dec 4 2026") inside the table cell, which `build.py` parses; a title change affects generated output | F00 section 10 | Not verified |

## 7. Definition of ready (checklist per unit type)

A unit may start only when all items of its type hold. The whole checklist DR-01 to DR-11 is a PROPOSAL awaiting owner approval and is not yet the owner's definition of ready; it extends the ready-unit rule of `18-parallel-build-plan.md` with lessons recorded in `WAVE1-BATCH8.md` (rules 56 to 60) and `testing-strategy.md` 26a.

| ID | Unit type | Definition of ready | Class |
|---|---|---|---|
| DR-01 | All units | Unit row exists in the F-doc with exact file paths, size, dependencies and acceptance criteria; dependencies named by unit id; every dependency merged on `main`; owned files not touched by another open PR; `build.py` reports 0 problems; baseline commit recorded; PR title is a conventional commit | Proposed / awaiting owner approval |
| DR-02 | Backend module unit (feature module `internal/<module>`) | Feature doc status reviewed; contract fragment of the module pasted and the paste check run; entitlement key, permission atoms and events registered in the catalogue snapshot; platform kit pieces consumed (`db`, `router`, `authz`, `events`, `settings`) merged; fixtures and mock set exist; migrations for the module use timestamp names and the module is in `modules.yaml`; owner answers recorded for any open question of the feature | Proposed / awaiting owner approval |
| DR-03 | Migration or schema unit | Table named in `data-model/*` and the generated `docs/db` model; tenant tables carry `workspace_id`, composite tenant FKs, RLS and FORCE RLS, a guard where needed; grants reviewed against `draqen_app`, `draqen_system`, `draqen_definer`; migration name follows the runner and the owner's rule (renamed by the merger if merged out of order); expand and contract split; `migrationlint` passes against `origin/main`; replica identity rule known once S9 reports | Proposed / awaiting owner approval |
| DR-04 | Security, lint or isolation unit | Positive and failing fixtures; a mutation that removes each rule fails the suite; fail closed on forms it cannot follow (exit 2) with accounting printed; a second review round booked (owner rule for integrity, role or policy PRs); residual risks written in the PR; test against a real Postgres model where the lint is a text scanner | Proposed / awaiting owner approval |
| DR-05 | Infrastructure or adapter unit (SQS, Lambda, CDK, KMS, S3, Neon) | AWS ceiling approved; account and region check first; CDK app with `cdk diff` and estimate; names `dqspike-*` and tags for spikes; teardown proof; secrets only through runtime resolution, never printed; Floci coverage known (SES inbound, authorizer cache, RDS Proxy gaps); the unit states which acceptance parts run without AWS | Proposed / awaiting owner approval |
| DR-06 | Contract unit | Fragment owner doc section 4 normative until the paste log row exists; spectral rules baseline (U78) available; oasdiff job real; examples present; the error type base and X5/X6/X8 answered | Proposed / awaiting owner approval |
| DR-07 | UI unit | Owner go for UI coding; `draqen-ui` tooling installed and size-limit configured (F26-U01); the mock screen and `docs/ui/*` spec exist; i18n keys and keyboard map entries named; the 180 KB budget slice allocated; S7 gates known; manual checks written as test cases | Proposed / awaiting owner approval |
| DR-08 | Spike unit | Brief file exists with pass and fail criteria and cost cap; ceiling approved when AWS or Neon is used; owner-provided keys present as environment variables; report template path; verdict vocabulary PASS, FAIL, NOT MEASURED | Proposed / awaiting owner approval |
| DR-09 | Proposal-follow-up unit (U84, U86, U89 to U94, U101, U104) | Owner approval recorded as a numbered batch row (`B..-n`) before the unit row loses the PROPOSAL label; counts regenerated | Proposed / awaiting owner approval |
| DR-10 | Docs, runbook or test-plan unit | Commands and alarms exist in code or are marked planned; run the generated checks (`build.py`, `skiplist.py --check`, `merge.py`, `db/build.sh`, `audit.py`, `naming-check.py`); no secrets, ids, local paths or employer names | Proposed / awaiting owner approval |
| DR-11 | Unit for time tracking layers 2 to 5 or for internal requests | An owning feature document, data-model section, permission atoms, events, entitlement and UI specification exist (F05 1.2 ownership map); the owner has answered the questions that block the unit (Q-TT-1 to Q-TT-12, Q-ITSM-1 to Q-ITSM-8); the unit row names its release only after the owner has placed it | Proposed / awaiting owner approval |

## 8. Recommended order of work (PROPOSAL awaiting owner; nothing below is decided)

All steps keep rule D-B: no feature is cut or deferred to save effort; "after the first release" items stay planned.

| Step | Proposal | Why | Class |
|---|---|---|---|
| O-01 | Owner actions with no code: required checks on `main`, the AWS role trust restriction, answers to TODO 7.3 to 7.6 in batches of five, statement on the 17 U29 table decisions | Unblocks governance and design questions cheaply | Proposed / awaiting owner approval |
| O-02 | Finish kit units that need neither AWS nor an open decision: U21, then U27 (order against F28-U01 to be confirmed) and U28. Not included: U60 (held on the Neon pooler measurement or a decided fallback), U61, U69, U71 (unapproved batch 8 plan; U71 adds a CI workflow) and U67 (partition-retention rule), each of which needs its named prerequisite first (`WAVE1-BATCH8.md` 27, 37, 202 to 206) | Moves U23 forward (U23 also needs U15, which waits on the Floci split); the units named have their dependency edges satisfied (4.3, not readiness) | Proposed / awaiting owner approval |
| O-03 | Write the CDK app and harness (no cost), show `cdk diff` and the estimate, ask for the AWS ceiling | Starts the longest-lead item | Proposed / awaiting owner approval |
| O-04 | Run S1-based Floci checks for U15 and U30 in parallel with F01 and F02 database-only parts once U21 and U23 merge (as approved), and split U15 into the parts testable with fakes and the Floci part (fixes K-10) | Follows owner-approved B39-11 | Proposed / awaiting owner approval |
| O-05 | Run S4 (RDS arms first), S6, S9, S10 under the approved ceiling; write S11; run S8 re-run and Neon H14 when the key exists | Unlocks F00-U43 to U54, F25 console, `dbAccess` defaults | Proposed / awaiting owner approval |
| O-06 | Paste the first contract fragments (foundation, developer-platform, webhooks-apikeys-oauth, issues) and run the paste check; make `oasdiff` and size-budget CI steps real | Meets the ready-unit rule for F04, F19, F28 | Proposed / awaiting owner approval |
| O-07 | Start F01 and F02 database-only parts, then F03, then F04 core, F06, F05, F07, F19, F28a (API v1.0.0 slice), as in `ROADMAP.md` 3 | Dependency order of the docs | Proposed / awaiting owner approval |
| O-08 | After the owner's UI go: F26-U01 scaffold, then the F08 critical chain in parallel with the API slice; S7 gates in the build phase | Critical path | Proposed / awaiting owner approval |
| O-09 | Planning (F10, F11), service desk (F14 to F16, F13), platform admin (F22, F25, F24, F21, F20, F18, F12, F27 adapters), E2E (F29) per `ROADMAP.md` 3 | Dependency levels | Proposed / awaiting owner approval |
| O-10 | Run S14, S20, S15, S16 (about 7 days) before F02 to F06 migrations if the owner wants the evidence before schemas are built | Cheapest moment to change schemas | Proposed / awaiting owner approval |
| O-11 | Legal reviews and the Goldfish re-review in parallel; counsel before any hosted trial, ban or retention text ships | Launch gates | Proposed / awaiting owner approval |
| O-12 | After the owner answers the time tracking questions (Q-TT-1 to Q-TT-12) and the internal-request questions (Q-ITSM-1 to Q-ITSM-8), write the layer 2 to 5 and internal-request specifications before any work unit is created | Units cannot be ready without an owning document (DR-11) | Proposed / awaiting owner approval |

## 9. UNVERIFIED items

1. Which of the 17 U29 table decisions the owner approved before PR #34 merged (B39-12).
2. Neon behaviour of the roles script and the pooler beyond S4 step 12; any Neon number.
3. The AWS role trust policy and whether `AWS_CI_DEPLOY_ROLE_ARN` exists as an environment secret (the repository-level secret list is empty).
4. Mock smoke suites, accessibility runs and the i18n audit (the unit tests and bundle size were re-run on `5449a71` by MD: 303 tests, 163.1 KB, 114 inventory rows), and the table, FK and CHECK counts of the generated model (381 tables; the older 613 FK and 294 CHECK counts were not re-run).
5. Whether the Salesforce and HubSpot connectors "at launch" have units in F14 or F20 (grep found the words, units not mapped).
6. Dependency licences and `THIRD-PARTY-NOTICES`; domain ownership of `draqen.dev`; lawyer review of the licence.
7. Every price, cost and latency figure in the docs that the spikes have not measured (AWS ceiling prices, limiter capacities, 2,500 per hour workspace limit, tenancy budgets of F00 16.4).
8. The count of tables the platform migrations create (about 114 `CREATE TABLE` statements counted by text match, including partitions); not checked against the model.
9. `skiplist.py --check` was run later in the Dec 4 2026 readiness review pass and matches the published 103 units and 110.5 days (see `READINESS-REVIEW-2026-12-04.md`).
10. The merged-unit list is derived from PR titles and the docs; a unit merged under a PR without its id would be missed (60 unit PRs counted against 67 PRs, 6 non-unit PRs, one follow-up PR #51).
