---
id: ci-impact-and-scheduled-full
title: CI impact-based test selection and the scheduled full pipeline
audience: internal
status: proposed
features: [F00, F27]
entitlement: none
verified_against: 2026-12-11
owner: Britani
---

# CI: impact-based test selection and the scheduled full pipeline

Design note of Dec 11 2026. The owner approved the idea on Dec 11 2026 (`docs/features/DECISIONS-ANSWERED.md` batch 58). It is a design: the tooling is built in `draqen-api` (`tools/ci/impact`, `.github/workflows/full-scheduled.yml`) and later in `draqen-ui`. Until a PR in those repositories says "merged", treat every rule below as the plan, not as the behaviour of CI.

## 1. Goals

1. A pull request runs only the tests that its change can affect. The selection is computed by CI from the diff, never by flags that authors set per file.
2. Every ~15 hours a **full** pipeline runs on `main`. It is **report-only**: it never gates a merge. When it fails, one GitHub issue is opened or updated, with the commits since the last green run. The owner asks a session to look at it.
3. Docs stay current: plans and docs contain the decisions and the guides that let people work smoothly (section 12 and the DOCS-CURRENCY RULE in `CLAUDE.md`).

Non-goals: no change to the required check names (section 6), no relaxing of any lint or security check, no per-author skip flags.

## 2. Principles

- **Conservative.** When the selector is unsure, it runs everything (FULL). A wrongly skipped test is worse than a slow run.
- **One switch.** The selector has a single setting `mode: select | full`. `full` makes every run full (rollback, section 11).
- **Stable names.** Required checks keep their names; a suite that is skipped reports success (section 6).
- **Visible.** Every run prints what it selected and why (one line per rule that fired) in the job summary.

## 3. Selection rules (`draqen-api`)

`tools/ci/impact` reads the list of changed files (`git diff --name-only <merge-base>...HEAD`) and prints a plan: which suites run, and which Go packages. Rules are evaluated in order; the union of everything that fires is the plan.

| # | Changed path | Plan |
|---|---|---|
| 1 | Shared infra: `internal/platform/db/**`, `internal/platform/testkit/**`, `modules.yaml`, `go.mod`, `go.sum`, `.github/**`, `Makefile`, `tools/ci/**`, `tools/dbshard/**` | **FULL** (all suites, all packages, all dbtest shards) |
| 2 | Go files outside rule 1 | the changed packages plus all **reverse dependents**, computed with `go list -deps` or `go list -f '{{.ImportPath}} {{.Imports}}'` over the module (test imports included, build tags `dbtest` and `eventcat` included) |
| 3 | `contract/**` | `contract` suite, `routes` generation check, and the `tools/contract` tests |
| 4 | `db/migrations/**` | **all** dbtest shards (conservative; no per-module split), plus migrationlint |
| 5 | docs or markdown only (`**/*.md`, `docs/**`, nothing else) | lint only (markdown, hygiene, gitleaks) |
| 6 | Any path that no rule maps (new top-level directory, unknown file type) | **FULL** |
| 7 | The selector fails (error, no merge base, shallow clone, unparsable `go list`) | **FULL** |
| 8 | Label `ci:full`, the text `[ci full]` in the PR title or head commit message, or `workflow_dispatch` with `full: true` | **FULL** |

Notes:

- **dbtest.** The sharded job (api #169, four shards) keeps one aggregate check named `dbtest`. The shards run when the plan contains a `db/migrations` change (rule 4), a change under `internal/**`, `tools/lint/**`, `testkit`, or `tests/**`, or FULL. A PR that touches none of those skips all shards and `dbtest` reports success (section 6).
- **Reverse dependents** make a change in a leaf package (`internal/platform/apperr`) select a large part of the tree. That is correct; it is the point of the rule.
- **Lints** (golangci-lint, lockorderlint, neonlint, migrationlint, definerlint, `make lint-platform`) are cheap relative to dbtest and stay on every code PR. Only a docs-only PR skips them (rule 5).
- **Security** (govulncheck, gitleaks, trivy) stays on every PR; the heavy nightly parts (integration-floci) run in the scheduled full run (and, until it is proven, in the existing 02:00 UTC nightly, section 3.1).
- A new top-level directory needs a rule in `tools/ci/impact` in the same PR (rule 6 would make it FULL until then, which is safe but slow).

### 3.1 Reconciliation with the CI that exists today (`draqen-api` `ci.yml`)
- **The selector REPLACES the `changes` job.** `ci.yml` has a `changes` job with `dorny/paths-filter` (coarse path filters). Once `mode: select` is switched on, `tools/ci/impact` is the only place that decides what runs and the `changes` job is removed (its `pull-requests: read` permission goes with it); during the shadow period (section 8) both exist and the filter still drives the jobs. Two sources of selection are never kept in parallel.
- **`tools/dbshard` splitting is exempt from the "no `-run` filters" rule.** `tools/dbshard` assigns packages to shards and splits the two heaviest packages (`testkit/security`, `tests/roles`) by test name so that each shard fits its time limit. That is partitioning of a full run, not skipping: the union of all shards runs every test. Any other `-run` or `-skip` filter in a workflow is still forbidden (PARALLEL-LANES section 14).
- **The nightly cron stays for now (PROPOSED).** `ci.yml` has `schedule: cron "0 2 * * *"` that runs the nightly extras, `integration-floci` and `security`. Proposal: the 02:00 UTC nightly **stays unchanged** until the scheduled full run (section 9, 03:00 and 18:00 UTC) has been proven for **two weeks** (no missed run, the issue flow worked at least once, no job missing compared with the nightly). After that the nightly jobs are folded into `full-scheduled.yml` and the 02:00 cron is removed in a PR of lane A. Until then both run; the nightly is not report-only issue-driven. Owner has not answered this; it is a lane A proposal.

## 4. Selection rules (`draqen-ui`, equivalent PR later)

The UI repository gets its own PR with the same shape. The rules are:

| Changed path | Plan |
|---|---|
| Shared: `package.json`, lockfile, `vite.config.*`, `.size-limit.json`, `src/platform/**` base (store, router, http, i18n runtime, tokens), `.github/**`, `scripts/**`, `eslint-rules/**` | **FULL** |
| Files in `src/features/<x>/**` or `src/ui-kit/**` | unit tests of the changed directories plus the **importers** of the changed files (import graph from the bundler or a static scan), transitively |
| Stories | stories and visual regression (`stories-vrt`) of the changed components only |
| Playwright | only the **affected specs** (a spec is affected when it imports, or its route loads, a changed or impacted module), **Chromium only** on PRs |
| Docs or markdown only | lint only |
| Unmapped path or selector error | **FULL** |
| `ci:full`, `[ci full]`, `workflow_dispatch` | **FULL** |

The scheduled run in the UI repository runs all unit tests, all Playwright specs in **all browsers** (Chromium, Firefox, WebKit), the visual regression and the size budget. The required checks keep their names; a skipped suite reports success.

## 5. What is not selected away

- Contract, generation and lint checks that protect merged-tree correctness (the red-main lesson of Dec 10 2026: `contract`, `unit`, `generate-and-lint` stay fast and always run on code and contract PRs).
- The merge queue and push-to-main runs: until the shadow period ends (section 8), push to `main` runs the full pipeline as today.

## 6. Required check names stay stable

Branch protection and the merge queue (an open owner item, board section b item 23) will name checks. To keep them stable:

- the aggregate job names (`check`, `dbtest`, `lint`, `contract`, `unit`, `generate-and-lint`, and in the UI repo the equivalents) never change;
- a job whose suite is not selected still runs a tiny step that prints "skipped by impact selection: <rule>" and exits 0, so the check is present and green;
- `dbtest` is an aggregate job that depends on the four shard jobs (matrix) and succeeds when every shard succeeded or was skipped by the plan.

## 7. How to force a full run

| Way | Effect |
|---|---|
| Label `ci:full` on the PR | the next run of the PR is FULL |
| `[ci full]` in the PR title or in the head commit message | same |
| `workflow_dispatch` of `ci` with `full: true` (and of `full-scheduled`) | a full run on the chosen ref |
| Touch a shared-infra path | FULL by rule 1 |

Use `ci:full` when a change alters shared behaviour that the import graph cannot see: configuration read through the environment, SQL that other modules call by name, build tags, generated code inputs, testdata shared by several packages, or a change in how tests are started.

## 8. Shadow period (about one week)

Before the selector is allowed to skip anything:

1. Merge `tools/ci/impact` with `mode: shadow`. Every PR run still runs the full pipeline, and a job `impact-shadow` computes the plan and posts it to the job summary.
2. For each PR, compare the plan with the full run: a **miss** is a test that failed in the full run but belonged to a suite or package the plan skipped. Misses are logged in a table in the lane A handoff.
3. After about one week with **zero misses** over all merged PRs (and at least 30 PRs seen), Britani proposes the switch to `mode: select`. Any miss is fixed first by adding a rule, and the week restarts.
4. The owner is told before the switch (queue item, no gating decision is invented).

## 9. Scheduled full pipeline

- **File:** `.github/workflows/full-scheduled.yml` in `draqen-api` (and an equivalent in `draqen-ui`).
- **Cadence:** twice a day, at **03:00 and 18:00 UTC** (a 15 h gap and a 9 h gap, about 15 h on average; GitHub cron may delay a start by minutes). Also `workflow_dispatch`.
- **Content:** the full pipeline on the head of `main`: all lints, all unit tests, contract, all dbtest shards, race tests, security and the nightly integration-floci job; for the UI, all browsers.
- **Report-only.** It is not a required check and never blocks a merge or a queue entry. A red scheduled run is a signal for people, not a gate.
- **Issue.** On failure the workflow opens one issue titled `Scheduled full pipeline failing` (label `scheduled-full`), or adds a comment to the open one. It never creates a second open issue. On the next green run it comments "green again at <sha>" and closes the issue.
- **Issue body (format):**

```
Scheduled full pipeline failing

Run: <link to the workflow run>
Head: <sha> (main) at <UTC time>
Last green: <sha> at <UTC time>   (or "none found in the last 30 runs")

Failed jobs
- <job name>: <first failing test or step>, <link to the job>

Commits since the last green run (oldest first)
- <sha> <subject> (#<pr>, <author name>)
- ...

Suspects
- <sha> <subject>: touches <paths that match the failing package or suite>

How to reproduce
- <make target or go test command of the failed job>
```

- **Suspects** are the commits among "since last green" whose changed files are in, or are reverse dependents of, the failing package (the same `tools/ci/impact` graph). When the failing job has no package (a lint, a build), all commits are listed and none is named.
- **Who looks.** The owner asks a session to look at the issue. A red scheduled run is everyone's problem: a lane that sees its own commit named as a suspect checks it first, and says so in the issue.

## 10. Ownership

- **Lane A (Britani)** owns `tools/ci/impact`, `.github/workflows/full-scheduled.yml` and the selection rules (api). Other lanes request a rule through a lane A unit or a lane `DECISIONS.md` entry.
- **UI lane (Manish)** owns the UI equivalent.
- **Docs (Michael's docs syncs)** keep this note and the TESTING GUIDE in `docs/build/PARALLEL-LANES.md` section 14 in line with what is merged.
- Rules are code: a change to a selection rule is a normal reviewed PR with a test table (changed path in, plan out).

## 11. Risks and rollback

| Risk | Mitigation |
|---|---|
| The selector skips a test that would have failed (missed dependency: reflection, SQL by name, generated code, env config) | conservative rules, FULL fallback, shadow period with zero misses, scheduled full run catches the rest within ~15 h |
| A red `main` found up to ~15 h late | the issue names suspect commits; the merged-tree rule of PARALLEL-LANES section 10 stays |
| Branch protection waits for a check that never reports | skipped suites report success (section 6) |
| The selector itself breaks | rule 7: any error is FULL |
| Authors learn to ignore the issue | owner asks a session to look; board section g lists the issue |

**Rollback:** set the selector to always-full with one switch: the repository variable `CI_IMPACT_MODE=full` (or `mode: full` in `tools/ci/impact/config.yaml`). Then every PR run is as before the change. The scheduled workflow can be disabled in the Actions settings; nothing else depends on it.

## 12. Docs and plans stay current

The third part of the owner idea: plans and docs hold the decisions and the guides that make work smooth. The rule is the DOCS-CURRENCY RULE in `CLAUDE.md` and `docs/build/PARALLEL-LANES.md` section 15. In short: a PR that changes behaviour, a convention or a decision updates the doc that owns it (or its claim says why not); the docs sync lists decisions that lack doc text and fixes stale sections; every owner decision is recorded with its date, where it applies and the PR that implemented it.

## 13. Open questions

| # | Question | Status |
|---|---|---|
| 1 | Should the scheduled full run ever gate merges (for example by pausing the merge queue while the issue is open)? | **Decided for now: report-only.** Revisit after one month of data (how often it is red, how long it stays red). |
| 2 | Is the shadow period one week or a number of PRs? | Proposal: both (about one week and at least 30 PRs, zero misses). |
| 3 | Does the merge queue run the selected plan or FULL? | Proposal: the selected plan after the shadow period; FULL until then. |
| 4 | UI: which import-graph tool selects importers (bundler graph or a static scan)? | UI lane decides in the UI PR. |

Implementation status: not built when this note was written. API tooling PR: `tools/ci/impact` and `full-scheduled.yml` (in progress by another session); UI PR: later.
