# CI/CD, environments and delivery (binding for F1 and every unit)

**Nov 20 2026 owner decision: Neon is the default database in ALL environments including production (`dbAccess=neon`); RDS and RDS Proxy remain selectable. Neon facts were read on neon.com on Nov 20 2026; Neon behaviour in this pipeline is UNMEASURED until spike S4 (Neon arm) and S8 H14 run.**

Sources: ADR-001 (+Neon addendum), 002, 004, 005, 011 (Floci, canary, `dbAccess`, `apiShape`, `observability.level`), 003, 012, `15-performance-budget.md`, `18-parallel-build-plan.md`, `16-editions-and-plans.md`, `testing-strategy.md`. Where a number is an estimate it is marked (verify).

## 1. Repositories

| Repo | Contents | Deployables |
|---|---|---|
| `draqen-api` | Go modular monolith, `contract/` (per-module OpenAPI fragments, the source of truth; the merged `openapi.yaml` is generated in CI and not committed, D-14), `db/migrations/<module>/`, `db/queries/` (sqlc), `cmd/{server,lambda-api,worker-events,worker-jobs,scheduler,email-in,stream,authorizer,worker}`, `deploy/cdk/`, `deploy/gcp/` (OpenTofu), `deploy/compose/`, `deploy/helm/`, `internal/testkit/`, `perf/` (k6), generated SDKs under `sdk/{js,python,go}` (or published from here) | Lambda zips (arm64), container image (`ghcr`/ECR), CDK app, SDK packages, `dq` CLI binary |
| `draqen-ui` | React 19 + RTK + sync engine, `<draqen-app>` custom element, Vite library build, Playwright e2e, visual baselines config, `size-limit.json` | `draqen-ui.js` bundle + `index.html` standalone, npm package `@draqen/ui`, S3/CloudFront assets, docker static image |
| `docs` (this repo: `draqen/docs`) | Markdown specs, ADRs, catalogs, feature docs | Published docs site (static); docs CI checks links, YAML fragments valid, catalogue parsers (`permissions.json`, `events.json`) |
Cross-repo contract: `draqen-ui` pins the **contract version tag** of `draqen-api` and downloads the merged `openapi.yaml` published by CI as a release artefact (`openapi.yaml` is not committed, D-14, R2-X4), then regenerates its client; UI release job fails if pinned contract is older than API's deployed minor by more than 1 minor. `docs` changes to catalogs trigger an API CI job via repository dispatch (parsers must still pass).

## 2. Trunk-based flow

- `main` is always releasable. Short-lived branches (< 2 days target, < 400 changed lines excluding generated). No long-lived `develop`. Incomplete features hide behind entitlement/feature flags (data-model `feature flags`), never behind branches.
- PR required (CODEOWNERS review for owned paths: `authz`, `visibility`, `contract`, `db/migrations`, `deploy`), squash merge via **merge queue** (GitHub merge queue or GitLab merge train): queue re-runs integration + e2e (Floci) on the rebased candidate. This is the "daily merge train" of `18-parallel-build-plan.md`; AI sessions never push to `main`.
- One work unit = one branch = one PR (unit IDs from feature docs).
- Release via tags on `main` (section 9); hotfix = branch from the release tag, cherry-pick fix through the same pipeline, tag patch.

### Branch naming
`<type>/<unit-id>-<slug>`; examples: `feat/F02-U07-issue-update-handler`, `fix/F05-U12-keyset-tie-break`, `docs/F26-sync-bootstrap`, `chore/ci-arm64-cache`, `spike/w0-floci`. Jira/Linear ticket form (e.g. `DQ-123`) allowed as prefix when a ticket exists: `feat/DQ-123-...`. Allowed chars `[a-z0-9-/]`, <= 60 chars. Neon branch names derive from this (`pr-<number>`).

### Commit conventions
Conventional Commits: `<type>(<scope>): <summary>` with type in `feat fix perf refactor test docs build ci chore revert`, scope = module (`issues`, `authz`, `sla`, `ui-list`, ...). Summary <= 72 chars, imperative. Footer lines: `Unit: F02-U07`, `Refs: DQ-123`, `BREAKING CHANGE:` only with API-break label; `Co-authored-by` for AI sessions allowed (`Co-authored-by: AI-session <id>`). Commit-lint in CI on PR title (squash message). The changelog is generated from these (section 9). Migration commits use `feat(db-<module>)` and must contain the migration only plus its tests.

## 3. CI stages

All stages are pipeline jobs (GitHub Actions or GitLab CI; runner arm64 where possible to match Lambda). Stage order and parallelism below; blocking = PR cannot merge.

| # | Stage | What | Blocking | Target time |
|---|---|---|---|---|
| 0 | Setup | checkout, Go/Node cache (`go mod`, `~/.cache/go-build`, npm), tool versions pinned in `.tool-versions`; **Go toolchain 1.26** (`go 1.26.0` in `go.mod`, module `github.com/manish96170/draqen-api`; CI Go version and `.tool-versions` must equal it) | - | 1 min |
| 1 | **Lint** | `gofmt`, `go vet`, `staticcheck`, `golangci-lint` (errcheck, gosec subset), `sqlc vet`, **small-file rule**, `visibilitylint`, `spectral` OpenAPI lint, `oasdiff breaking`, `sqlfluff`/migration lint, `commitlint`, `eslint` + `prettier`, i18n lint (no hard-coded strings, key parity), `markdownlint` + link check for docs | yes | 2 min |
| 2 | **Unit** | `go test -race -shuffle=on ./... -short` ; `vitest run` with coverage | yes | 3 min |
| 3 | **Contract** | codegen drift (`oapi-codegen`, SDKs, sqlc) `git diff --exit-code`; response conformance; schemathesis (seeded); UI against Prism | yes | 4 min |
| 4 | **Integration (Postgres)** | testcontainers Postgres 16: RLS suite, migrations up/down, N-1 compat, tenancy/visibility matrix (`small`, fast mode), authz matrix, outbox, idempotency, SLA/DST, rules loop-guard | yes | 8 min |
| 5 | **Build arm64 Go** | `GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o bootstrap ./cmd/<name>` (the output file `bootstrap` is gitignored by the anchored rule `/bootstrap`; the Go package `internal/platform/bootstrap` is source and stays tracked) for each function; zip; record size (budget table below); `go version -m` embedded; reproducible build check (build twice, same sha) | yes | 3 min |
| 6 | **UI build** | `vite build` library + standalone; `size-limit` bundle budget (**first-load entry + core + sync worker <= 180 KB gz, 165 KB soft warning, 160 KB target; measured skeleton 107.8 KB**, Spike patch (Nov 19), S5; also `scripts/check-lazy.mjs`: route pages, command menu, editor, charts, diff must not appear in the static entry graph; raised from 150 KB Nov 17; per-chunk and per-component limits from design-system 7.5; hard fail above 180 KB, warning above 160 KB; any use of the unallocated 10 KB headroom needs a `size-waiver` label and a design-system 7.5 update); source maps uploaded separately; Shadow DOM CSS inlined check; no `document.body` portal lint | yes | 3 min |
| 7 | **Integration (Floci)** | `dq up` (Floci image pinned by digest), CDK deploy to endpoint override `http://localhost:4566` (stack `dev-local`), run Lambda `provided.al2023` arm64 tests: API GW routes + authorizer (annotate-only; the result cache is NOT emulated), SQS relay, Scheduler tick, SES inbound -> `email-in` (**not emulated: POST raw MIME to `email-in` through the local SMTP/inbound test harness**), S3 presign, Function URL streaming (own streaming helper, Go `lambdaurl` is broken locally; abort untested) (skipped with recorded reason where Floci has a documented gap, using the fallback; Spike patch (Nov 19), S1). Floci env: pinned digest `sha256:a0fbf944d7f338cc0856f1ef83831ea749ff2be71956eb7a7fce08fc21458e19` (2.5.0), `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1`, `FLOCI_DOCKER_RESOURCE_NAMESPACE=dqci`, `FLOCI_BASE_URL`; database = `pgvector/pgvector:pg16` testcontainer, never Floci RDS | merge queue + nightly (PR: smoke subset 5 min; start+deploy about 1 min, tests about 30 s measured) | 12 min |
| 8 | **E2E** | Playwright smoke (PR: 5 journeys, Chromium) / full (merge queue) against `dq up` stack with `small` seed; a11y (axe), pseudo-locale smoke, visual regression | smoke on PR, full on queue | 10 min |
| 9 | **Security scans** | `gitleaks` (history + diff), `govulncheck`, `npm audit --omit=dev` + `osv-scanner`, `semgrep` (Go, JS, custom rules: no `time.Now()`, no raw string SQL, no `http.DefaultClient` outside egress package), `gosec`, `trivy fs` and `trivy image`, `checkov`/`cdk-nag` on synthesized templates, `hadolint`; ZAP API scan nightly | yes (High/Critical) | 4 min |
| 10 | **SBOM** | `syft` -> CycloneDX JSON per artifact (Lambda zip contents, container image, UI bundle with npm lock); `cosign attest`; stored with release | on release/queue | 1 min |
| 11 | **License check** | `go-licenses check` and `license-checker`/`licensee`: allow-list MIT, BSD-2/3, Apache-2.0, ISC, MPL-2.0 (file-level), 0BSD, CC0, Unlicense; deny GPL/AGPL/SSPL/BUSL/unknown (on-prem redistribution requires clean licences); report attached to release | yes | 1 min |
| 12 | **Perf smoke** | k6 `small` seed relative thresholds (+-20% of main baseline) on list/search/PATCH; bundle size (same `size-limit` gate, reported as a PR comment with the delta against main) | PR: advisory; queue: blocking | 4 min |
| 13 | **Package** | Docker image (multi-arch, distroless/static, non-root), compose bundle, Helm chart `helm lint` + `helm template` + `kubeconform`, CDK synth, SDK packages (dry-run publish) | queue | 5 min |
Nightly additionally: `large` perf, soak, chaos subset, 20k property sequences, timing tests, WebKit/Firefox, ZAP, migration rehearsal on `large`, drift detection (section 12), dependency update PRs (renovate).

### Small-file rule (lint script `tools/lint/smallfiles`)
- Counts non-blank, non-comment-only lines per `.go` file. Limits: `handler_*.go` <= 80, other files <= 150, `*_test.go` <= 150; `internal/gen/**`, `*.pb.go`, sqlc output and `testdata/**` excluded (allow-list file `tools/lint/smallfiles.allow` requires `reason:` and CODEOWNER approval; list must shrink over time).
- Also: one exported handler per `handler_<op>.go`; file name must match `handler_|service_|repo_|<op>_test` pattern for `internal/<module>`; no `util.go`/`helpers.go` dumping grounds (> 3 funcs fails); function length > 60 lines warns, > 100 fails.
- UI equivalent: components <= 150 lines, hooks <= 100, one component per file, `src/features/<name>/` ownership enforced by CODEOWNERS.

### Wave 1 CI as built (batch 5, F00-U77 and the lint rework; `draqen-api` main `bb3ce00`)
- **Catalogue snapshot, no secret.** The generators (`eventcat`, `permcat`, `registries`, `routes`) read `catalogs-snapshot/`, a vendored copy of the whole `docs/catalogs` (merged YAML, Markdown sources, `addenda/`, `tools/merge.py`) with `MANIFEST.json` (docs commit and a SHA-256 per file). CI does not check out the docs repository, holds no token and no cross-repository credential. `make catalog-sync DOCS=<docs checkout>` refreshes it (it refuses uncommitted changes under `docs/catalogs`; the sync lands in a reviewed PR whose diff shows the catalogue change), `make catalog-check` fails only when manifest and files disagree and never because docs moved ahead; staleness is `docs_commit` against the docs head. Procedure: `tools/catsnap/README.md`. Owner decision pending: whether a docs-side job opens the sync PR automatically (needs a cross-repository credential; recommendation: manual). `DRAQEN_CATALOGS` must be an absolute path.
- **Lints fail closed.** `tenantctxlint`, `cachekeylint`, `lockorderlint` and `neonlint` exit 2 when they cannot load or type-check what they are meant to scan (bad `GOFLAGS`, unusable `GOCACHE`, compile error in a scanned package or dependency, missing or corrupt export data, missing source directory, zero Go files); a clean run with an unscanned package is not possible. `lockorderlint` also reports `unanalysed` items (exit 1) unless a reviewed row in `tools/lint/lockorderlint/unanalysed.allow` acknowledges them (two rows today, for the uncommitted generated `internal/gen/eventcat`; remove them once CI generates before linting, follow-up U99). Lints load packages once per run with no package-level state (module roots, build tags and GOOS/GOARCH are never shared). Repository scan: `cachekeylint` 36 s cold and 2.9 s warm, `tenantctxlint` 8 s and 4.7 s (about 3 minutes each before); the wall-clock budget test is opt-in (`LINT_PERF_BUDGET=<seconds>`, a dedicated perf job), correctness stays in the repo-clean tests. Lock-order semantics: see F00 2.2 `platform/pgtx`.
- **Failing-fixture job.** `tools/ci/lint-fixtures.sh` builds each lint and needs exit 1 plus the expected rule on a bad fixture and exit 0 on a clean one; a build failure, a tool error or a missing diagnostic fails the job (mutations checked: clean fixture as bad, bad toolchain, nonexistent root). It covers `tenantctxlint` and `cachekeylint`; adding `lockorderlint` and `neonlint` is U99.
- **Make targets.** `make lint-platform` runs every platform lint including `lockorderlint` and `neonlint`; `make test-db` runs `-tags dbtest,eventcat` with `-p 2` (without it five database packages hit "postgres did not become ready" under load); CI also runs `go test -race -tags eventcat ./internal/platform/events/...`. The `dbtest` job has no `continue-on-error`; the repository setting that makes it a required check is an owner action.
- **Docker in CI and on shared machines.** With `DRAQEN_TEST_REQUIRE_DOCKER=1` (set in CI) a missing or broken Docker fails the dbtest helpers (`testkit/dockerreq.Unavailable`); without it they print a loud SKIPPED line and the suite is not counted as passed. Container hygiene rules are in testing-strategy.md section 26. `tools/ci/docker-clean.sh` removes every `dq-*` container and every dangling 64-hex volume above 80 percent disk use: use it only on a CI runner, never on a developer or agent machine with a shared daemon (the hotfix #39, merged Nov 25, added `tools/ci/docker-clean-volumes.sh`: dangling volumes that carry Docker's anonymous-volume label only, a dry run unless `CONFIRM=1`, no prune, tested with a fake docker so a 64-hex named volume survives; `docker-clean.sh` and the Makefile use it, and the cleanup was never run for real).
- Not verified: a real GitHub Actions run and branch protection. The pre-existing `ci.yml` failures are repaired in batch 6 (next subsection).

### Wave 1 CI as built, update (batch 6, `draqen-api` main `a840573`, Dec 1 2026)
Pull request #50 (`fix/ci-pr-baseline`, merged Dec 1) repaired the pipeline after the first real PR runs; the first four items were red on every PR before it.
- **Path filter.** The workflow has `permissions: {contents: read, pull-requests: read}` because `dorny/paths-filter` reads the pull request files; without `pull-requests: read` the `changes` job failed and skipped everything behind it.
- **Security scan.** `aquasecurity/trivy-action` is pinned to `v0.36.0` (was `0.28.0`); the filesystem scan still blocks on HIGH and CRITICAL (`exit-code: 1`). Not verified here: a green scan run.
- **golangci-lint removed from the PR job (decision pending the owner).** The legacy job reported 101 issues on the existing tree (number from batch 5). Three intermediate commits tried a self-maintained baseline (`.ci/golangci-baseline.json` plus a comparison script); it was rejected as a suppression list that nobody reviews, and the last commit deleted both. `platform-checks` (`make lint-platform`, all lints fail closed) is the required full-tree lint gate. A dedicated zero-baseline hygiene unit (proposal awaiting owner, not numbered yet) fixes the 101 findings and then re-enables `golangci-lint` without a baseline file. Until then `go vet`, `lint-lines` and the platform lints are the Go lint gate.
- **PgBouncer in CI.** The Neon pooler suite and the queue process test start PgBouncer and Postgres on a user-defined docker network (`testkit/dockerargs/bridge.go`, container-to-container by name) instead of `host.docker.internal`: Postgres is published on 127.0.0.1 only, which a sidecar cannot reach through that name on Linux CI (`Bridge` creates a private network and removes only that network, never a prune); containers keep the own prefix, label and `--rm`.
- **Go floor.** `go.mod` says `go 1.26.11` (the security floor; the `go-version-file` of every job and the README follow it).
- **Tests that depended on the calendar or the clock.** the `usage` rule tests read a fixed period while `AddRulesInTx` keys its row on the database's current UTC month, so they passed only in the month they were written (November) and failed after the rollover to December; they now read the current UTC month (`totalNow`); the lock-order barrier is shorter than `lock_timeout`, so a slow runner cannot turn a barrier wait into a 55P03.
- **Generators write nowhere in the tree under test (#48, Dec 1).** The permcat and typedkit generator tests used fixed temporary directories inside the source tree (`internal/gen/permcattmp001`), which made `flaglint TestRepoClean` flake when another `go` run walked the repository (seen on #44 and #46 merges). Fix: tests build in an overlay or `t.TempDir()`, `lintkit.Stable` reruns the whole analysis once when a path seen in the first pass vanished and fails (exit 2) when it is still missing, and the tree guard skips only root-level build directories. Open (proposals awaiting owner): the guard is a leak detector with design limits (cleanup-hidden writes, blame for foreign writers); recommend keeping it as such plus a CI check that every package with generator tests has the `TestMain` guard.
- **Docker volumes (#39).** See the previous section; `docker system df` and `df -h` are recorded before and after every merge job.
- Not verified here: a green GitHub Actions run of the whole pipeline on `a840573` and the branch-protection settings (owner action: require `platform-checks`, `dbtest`, `smallfiles`).

### Wave 1 CI as built, update (Dec 10 to 11 2026, `draqen-api` main `3010c9f9`)
- **dbtest is sharded (api #169).** `tools/dbshard` assigns every package with the `dbtest` tag to exactly one of N shards. `platform-checks` runs `dbtest-shard` as a matrix of **4** jobs (40 minutes each); the job named **`dbtest`** aggregates them, so the required check `platform-checks / dbtest` keeps its name. `make test-db SHARDS=4 SHARD=0` runs one shard locally. The two heaviest packages (`testkit/security` about 32 minutes, `tests/roles` about 23 minutes) each fill a shard, so more shards would not shorten the run until those two are split. `tools/dbshard` is shared infra: a change to it runs the full pipeline.
- **Scheduled and merge-queue jobs (api #170).** The nightly `security` job (gitleaks no longer flags the fake AWS key in `internal/platform/obs/redact_test.go`, which is assembled at run time) and `integration-floci` (`make up` falls back to an empty `.env`) were repaired. Not verified end to end: the floci job runs on the merge queue and nightly only.
- **Contract merge test (api #167).** The fail-fast test of `tools/contract/merge` counts work instead of wall time, and fragment tests share one merged contract (the package had grown to about 120 s).
- **Toolchain (api #181).** `go.mod` says `go 1.26.12` (clears five stdlib `govulncheck` findings of go1.26.11: GO-2026-7037, 7039, 7049, 7051, 7052). The "Go floor" bullet above (1.26.11) is superseded.
- **Merged-tree rule (red main of Dec 10).** Before merging a contract or migration PR, merge current `main` and re-run the merged-tree checks; after a merge check `contract`, `unit` and `generate-and-lint` on `main` (`docs/build/PARALLEL-LANES.md` section 10).
- **Owner idea of Dec 11 2026, built in `draqen-api` and switched on (`CI_IMPACT_MODE=select`, FULL on every push to `main` and merge group):** impact-based test selection on PRs (`tools/ci/impact`) and a scheduled full pipeline on `main` twice a day, report-only, with one issue `Scheduled full pipeline failing`. Design, rules, post-merge full verification and rollback: `docs/build/CI-IMPACT-AND-SCHEDULED-FULL.md`. Required check names, including `dbtest`, stay as they are; a skipped suite reports success.

### Lambda artifact size budgets (CI fails above)
`api` <= 25 MB zipped (ADR-011 says ~15-25 MB binary), `worker-events` <= 20 MB, `worker-jobs` <= 25 MB, `scheduler` <= 10 MB, `email-in` <= 12 MB, `stream` <= 12 MB, `authorizer` <= 8 MB. Large deps (e.g. AWS SDK modules, pgx) imported per function only (build tags / separate `cmd` main packages) so small functions stay small. UI entry chunk <= 150 KB gz.

### CI caching and speed rules
- Go build cache + module cache keyed by `go.sum`; Docker layer cache; Playwright browsers cached; Postgres template DB image built nightly with schema (`ghcr.io/draqen/pg-test:<hash of migrations>`).
- Path filters: docs-only changes run docs jobs only; `contract/**` triggers SDK and UI contract jobs; `deploy/**` runs CDK synth/tests; UI-only changes skip Go integration.
- Total PR critical path target <= 15 min; merge queue <= 30 min. If > 30 min for 3 consecutive days: throttle signal (stop adding sessions), split suites.

## 4. Environments and stacks

| Stack | Purpose | Account | Notes |
|---|---|---|---|
| `local` | `dq dev` (compose Postgres+MinIO) / `dq up` (Floci) | none | no AWS account needed |
| `dev` | shared integration, auto-deploy from `main` on every merge | AWS account `draqen-dev` | Neon (Free plan project or a Launch child branch), `observability.level=standard` while debugging; ephemeral **PR preview stacks** optional (`stack=dev-pr-<n>`, API only, Neon branch with TTL 3 days, torn down on close) |
| `staging` | release candidates, load/chaos, migration rehearsal, restore drills | account `draqen-staging` | Neon Launch project (`rds` only as a comparison arm of load tests, per context flag), prod-like config, nightly data refresh from synthetic seed |
| `prod` | production | account `draqen-prod` (separate; org SCPs) | **Neon Scale** (decided Nov 20; D-ci-1 answered), manual approval gate |
Separate AWS accounts per stack (blast radius, billing, budgets). CI assumes roles via OIDC (no long-lived keys): role `draqen-ci-deploy-<stack>` with permissions boundary; prod role only assumable from `release` environment job after approval.

## 5. CDK stacks

CDK app `deploy/cdk` (TypeScript or Go CDK; default TypeScript for ecosystem) with stacks per environment, split for independent lifecycle and small blast radius:

| Stack | Resources | Notes |
|---|---|---|
| `Draqen-<env>-Network` (optional; **absent in the default Neon stack**) | VPC (2 AZ, private subnets, no NAT gateway; NAT instance only when a fixed egress IP is needed; interface endpoints for Neon PrivateLink only in `networkMode: vpc-privatelink`) | Created only for `rds`/`rds-proxy` or the hardened Neon profile; the default needs no VPC (no ENI cold-start penalty, no NAT cost) |
| `Draqen-<env>-Data` | **default `dbAccess=neon`:** SSM parameters (pooled and direct DSN per role, Neon project/branch ids), no AWS database resource; the Neon project, branches and roles are created by `dq neon bootstrap` (idempotent, uses `NEON_API_KEY` from the CI secret store, never printed); **or** `dbAccess=rds`/`rds-proxy`: RDS Postgres 16 (`t4g.small` single-AZ; Multi-AZ in profile `ha`), parameter group, RDS Proxy, subnet group, SG, backups, Performance Insights, secret | Neon project is never deleted by a stack destroy; RDS: `RemovalPolicy.RETAIN`, termination and deletion protection |
| `Draqen-<env>-Storage` | S3 buckets: `files` (private, versioned, SSE-KMS, lifecycle, CORS for presigned PUT, block public access), `ui` (CloudFront origin, OAC), `exports`, `inbound-email` (SES), `logs-audit` (object lock optional); CloudFront distribution for UI (+ optional `/files` behind separate domain/origin `files.<domain>`, never same origin as API/UI) | Stateful retain |
| `Draqen-<env>-Messaging` | SQS: 22 queues + DLQ each (23 with `siemSink`): 15 event queues (`events-*`, `notify-*`) and 7 job queues (`jobs-import`, `jobs-export`, `jobs-reports`, `jobs-bulk`, `jobs-translate`, `jobs-index`, `jobs-maintenance`), names and batch sizes from `catalogs/events.md` 5.1/5.2 and `features/F27` 6.4 (these win over the earlier three-pair layout `events`/`jobs`/`webhooks`); visibility = max(spec visibility, function timeout), 960 s for job queues; redrive `maxReceiveCount` 5 (`events-rules`, `events-publish`, `notify-push` 3) and job backoff 30 s doubling (cap 1 h); scheduler DLQ `dq-<env>-scheduler-dlq`; EventBridge Scheduler group `dq-<env>` with exactly 8 schedules (`tick-1m`, `tick-5m`, `tick-10m`, `tick-15m`, `tick-1h`, `tick-daily-0200`, `tick-daily-0330`, `tick-weekly`; every other timed job is dispatched by `tick-jobs` from `job_schedules`, F27 6.4), scheduler role; EventBridge bus (optional) for Pipes; SNS alarm topic | |
| `Draqen-<env>-Edge` | WAF web ACL (managed rule groups: Core, KnownBadInputs, IP reputation; rate-based rule per IP; body-size rule 1 MB except `/files`), attached to API Gateway stage and CloudFront; Route53/ACM certs; API Gateway HTTP API (routes from generated route table, JWT/Lambda authorizer, access logs, throttling defaults, CORS handled by app per workspace) | |
| `Draqen-<env>-Compute` | Lambda functions (arm64, `provided.al2023`, `bootstrap`): `api`, `worker-events` (15 SQS ESMs, 512 MB, 120 s, reserved concurrency 42), `worker-jobs` (7 SQS ESMs, 15 min, 1536 MB default, up to 3008 MB by config, reserved concurrency 5), `scheduler` (Scheduler targets), `email-in` (S3 event from SES), `stream` (Function URL, `RESPONSE_STREAM`, IAM/JWT-validated in code), `authorizer` (cached 60 s); aliases `live` + versions per function; CodeDeploy application + deployment groups (canary); log groups with retention; reserved concurrency (`api` cap 40 default for `rds`); env vars from context; IAM roles per function (least privilege, no `*`) | `apiShape: single|module|route` here |
| `Draqen-<env>-Secrets` | KMS CMKs (`data`, `secrets`, `files`; key rotation on, aliases, key policy separating admin/use), SSM Parameter Store (config, free tier) and Secrets Manager only for DB credentials requiring rotation and third-party OAuth client secrets (verify cost per secret) | |
| `Draqen-<env>-Email` | SES identity (domain, DKIM, MAIL FROM), configuration set (bounce/complaint -> SNS -> SQS), receipt rule set (inbound -> S3 -> `email-in`), suppression list | SES sandbox exit is a manual prerequisite (checklist) |
| `Draqen-<env>-Observability` | CloudWatch log groups/metric filters/dashboards, alarms (below), SNS -> Slack/PagerDuty webhook, X-Ray / ADOT layer when `observability.level >= standard`, Synthetics canary (`/v1/health`) when `full` | |
| `Draqen-<env>-Budget` | AWS Budgets + Cost Anomaly Detection + billing alarm (section 11) | in prod/management account |
| `Draqen-<env>-Pipeline` (optional) | CodePipeline/CodeBuild if CI is not GitHub/GitLab-hosted; default: CI-hosted pipelines assume OIDC role | |
Dependency order: Network -> Secrets (KMS) -> Data -> Storage -> Messaging -> Email -> Compute -> Edge -> Observability. Cross-stack references via SSM parameters (not CFN exports) to keep stacks independently deployable.

### Alarms (all `Draqen-<env>-*`, to SNS; severity P1 pages, P2 notifies)
| Alarm | Metric / condition | Sev | Used as canary rollback |
|---|---|---|---|
| `api-5xx-rate` | Lambda `api` Errors + API GW 5XX > 1% over 3 x 1 min | P1 | **yes** |
| `api-latency-p95` | API GW `Latency` p95 > 1.5x budget (list endpoints 150 ms => alarm 400 ms over 5 min; overall 800 ms) | P2 | yes (CodeDeploy) |
| `api-throttles` | Lambda Throttles > 0 sustained 5 min / `ratelimited` spike | P2 | |
| `api-init-duration` | cold-start `InitDuration` p99 > 500 ms | P2 | no |
| `authorizer-errors` | errors > 1% | P1 | yes |
| `db-connections` | `DatabaseConnections` > 80% max | P1 | |
| `db-cpu` / `db-free-storage` / `db-replica-lag` | CPU > 80% 10 min; storage < 20%; lag > 30 s | P2/P1 | |
| `db-lock-wait` | custom metric from `db.Prober` (long locks > 5 s) | P2 | |
| `outbox-lag` | custom metric: age of oldest unrelayed outbox row > 60 s (realtime budget: < 1 s propagation for pushed objects, < 5 s for polled lists; page > 5 min) | P1 > 5 min | |
| `sqs-dlq-depth` | any DLQ visible messages > 0 | P1 | |
| `sqs-age-oldest` | `ApproximateAgeOfOldestMessage` > 5 min (events), > 30 min (jobs) | P2 | |
| `webhook-failure-rate` | custom: failures/attempts > 20% 15 min | P2 | |
| `scheduler-missed` | custom heartbeat metric from `scheduler`; no tick 5 min | P1 | |
| `tick-lagging` | any single tick without success for 3 x its cadence (`job_schedules.last_success_at`, F27 12.4 #34) | P2 | |
| `jobs-failing`, `jobs-stuck`, `daily-job-missed` | gauges from `system.health` (F27 12.4 #33, #35, #37); a daily kind not run by 06:00 UTC is P1 | P2 / P1 | |
| `sla-tick-lag` | oldest due SLA event unprocessed > 2 min | P1 | |
| `email-in-errors`, `ses-bounce-rate > 5%`, `ses-complaint-rate > 0.1%` | | P2 | |
| `waf-blocked-spike` | blocked requests 10x baseline | P2 | |
| `rls-violation` | log metric filter on `rls_denied`/`cross_tenant_attempt` | P1 | |
| `auth-failure-spike` | 401/403 rate x5 baseline | P2 | |
| `cost-anomaly`, `budget-80/100%` | section 11 | P2 | |
| `backup-failed`, `restore-test-failed` | | P1 | |
| `config-drift` | CloudFormation drift detected (section 12) | P2 | |
| `cert-expiry` | ACM/DKIM/SAML cert < 30 days | P2 | |
Alarm definitions live in CDK, with unit tests (CDK assertions) that every function has an error alarm and every queue a DLQ alarm.

## 6. CDK context flags and environment/config matrix

Context keys (CDK `-c key=value` or `cdk.json` per env; runtime env mirrors in parentheses):

| Flag | Values | Effect |
|---|---|---|
| `dbAccess` (`DB_MODE`) | **`neon`** (default) \| `rds` \| `rds-proxy` \| `pg` | `neon`: pooled DSN from SSM (transaction mode: `SET LOCAL` only, `CacheDescribe`), no VPC; `rds`: direct pgx, pool 1-2, `api` reserved concurrency cap; `rds-proxy`: adds Proxy. Migrations always use the direct DSN (`DB_MIGRATE_DSN`) |
| `apiShape` | `single` (default) \| `module` \| `route` | how many Lambda functions serve the API; routing table-driven from OpenAPI; pinned routes list `pinnedRoutes` |
| `observability.level` (`OBS_LEVEL`) | `minimal` (default) \| `standard` \| `full` | `minimal`: structured logs (slog JSON), 14-day retention, core alarms only, no tracing. `standard`: + Embedded Metric Format custom metrics, dashboards, 30-day retention, X-Ray sampled 5%. `full`: + OTel/ADOT, Synthetics canary, per-route metrics, 90-day retention, RUM optional |
| `backup.profile` (F27 key `backupProfile`; DR is now controlled separately by `secondaryRegions`/`haReplica`/`failover`) | `basic` \| `standard` \| `ha` | `basic`: automated backups 7 d (dev/staging; Neon history window); `standard`: RDS 14 d PITR + weekly snapshot copy to second region, S3 versioning; `ha`: Multi-AZ, 35 d PITR, daily snapshots, cross-region copy + replica, S3 CRR for `files`, restore drills monthly |
| `primaryRegion` (`AWS_REGION`) | any AWS region; our prod `us-west-2` | region of compute, DB, storage, SES (D-F27-2 answered Nov 17). Edge resources (CloudFront ACM, WAF CLOUDFRONT scope) are always in `us-east-1`. Same key set as F27 4.2 |
| `secondaryRegions` | `[]` default; our prod `[us-east-1]` | DR regions: cross-region backup copy, S3 replication, KMS multi-Region keys, pilot-light stack (`prod-dr`), regional ACM certs; data stays within these regions (data-residency note in the privacy statement) |
| `haReplica` | `false` \| `true` | cross-region read replica; prerequisite of `failover: auto` |
| `failover` | `manual` (default) \| `auto` | switchable DR profile (D-F27-10 / D-ci-7 answered Nov 17); `auto` = health-checked promote + DNS switch with fencing and 24 h cooldown (F27 11.5a) |
| `realtimeMode` / `pushTransport` | `hybrid` (default) \| `poll` \| `push-all` / `ws` \| `sse` | hybrid realtime: push for open issue, inbox, comment thread; poll for the rest (F27 6.7) |
| `reportsRenderer` | `off` (default) \| `lambda-container` | PNG/PDF renderer (headless Chromium container Lambda), built but off; CI builds and tests the image on every release regardless, deploys it only where enabled (F27-I32) |
| `edition` | `hosted` \| `internal` | entitlement defaults (`internal` = Enterprise-internal) |
| `domain`, `uiDomain`, `filesDomain` | hostnames | certificates, CORS defaults |
| `provisionedConcurrency` | 0 default | only after measured p99 cold start fails budget |
| `canary` | `all-at-once` (dev) \| `canary10pct5min` (staging) \| `canary10pct10min` (prod) | CodeDeploy config |
| `wafMode` | `count` (dev) \| `block` | |
| `alarmTarget` | SNS/Slack | |

Matrix (defaults; each overridable per context):

| Setting | local | dev | staging | prod |
|---|---|---|---|---|
| DB | compose Postgres | Neon (Free plan or Launch branches per PR/session) | Neon Launch (prod-like; `rds` arm for comparison load tests) | **Neon Scale** (SLA, SOC 2, 30-day history; hosted prod), region = Lambda region; nightly `pg_dump` to S3 |
| `dbAccess` | n/a | `neon` | `neon` | `neon` (switchable to `rds`/`rds-proxy` per deployment) |
| `apiShape` | server | `single` | `single` | `single` |
| `observability.level` | logs | `standard` | `standard` | `minimal` by default; raise per incident (D-ci-4) |
| `backup.profile` | none | `basic` | `basic` | `standard` (`ha` when HA profile adopted, Wave 2+) |
| API memory / timeout | n/a | 512 MB / 29 s | 1024 / 29 s | 1024 / 29 s |
| `api` reserved concurrency | n/a | 10 | 20 | 40 (`rds`), higher with proxy |
| Canary | n/a | all-at-once | 10%/5 min | 10%/10 min + auto rollback |
| WAF | n/a | count | block | block |
| Retention logs | n/a | 7 d | 14 d | 14 d (`minimal`), audit log in DB per workspace policy |
| SES | MailHog/Floci | sandbox | sandbox + verified test addresses | production access |
| Deletion protection | n/a | off | on | on, termination protection |
| Data | seed `small` | seed `small`/`large` | seed `large`; `xl` on demand | real |
| Budget (monthly, verify) | 0 | $30 | $60 | $150 initial alarm (D-ci-6) |
| Translation/AI providers | fakes | fakes + free tier | sandbox keys | real, with caps |
Config is only via env vars (ADR-005); same artifact in all stacks; the CDK writes non-secret config to SSM `/draqen/<env>/...` and secrets by reference (ARN) only. A `config` package validates required env at startup (fail fast with a clear list), and `GET /v1/version` returns build sha, semver and `db_mode`.

## 7. Database migration pipeline

Tooling: `goose` (SQL migrations) or `atlas` (D-ci-8 default `goose`), files `db/migrations/<module>/<timestamp>_<name>.sql`; merged files are immutable (`migrations.lock` hash manifest checked in CI).

### Pipeline order (per environment deploy)
1. **Pre-deploy checks** (CI, before artifact promotion): migration lint (below), apply to ephemeral DB, apply to a Neon child branch of staging data (copy-on-write, seconds), N-1 compat tests.
2. **Migrate job** (before shifting traffic): dedicated one-shot Lambda `migrate` (or CodeBuild/ECS task in VPC when DB is private) runs `goose up` with the **direct** DSN and role `draqen_migrate` (DEC-1; the F27 migrate Lambda connects as `draqen_owner`, ADR-011; the runner accepts exactly these two names and refuses any other login); takes advisory lock `pg_try_advisory_lock(hashtext('draqen-migrate'))` as built by `internal/platform/migrate` (an earlier text said `727274`: every entry point must use the same key or two runs do not serialize; unification is a proposal awaiting owner) (session lock, allowed only because the **direct** Neon host is used; never the pooler) so concurrent runs serialize; logs each statement duration; fails the deploy on error.
3. **Deploy new version** with canary (section 8). Expand migrations only are allowed to run before the code that needs them; contract migrations run in a **later release** after backfill verified.
4. **Backfill jobs** (if any) run as `worker-jobs` tasks after code deploy, resumable.
5. **Contract migration** (drop/rename/set not null) only in release N+1 or later, gated by check query = 0 and a minimum soak (>= 1 full release in prod, D-ci-9).
6. **DR stacks** (only when `secondaryRegions` is set): after prod succeeds, `dq deploy prod-dr` updates the pilot-light stack in each secondary region (Lambda zips copied to a per-region artifact bucket first, migrations not run there, scheduler stays disabled). A failing DR deploy does not roll back prod but raises P2 `dr-stack-stale` (the DR stack must be within one release of prod). The DB in the DR region is a replica/restored backup, so it receives migrations through replication, never through the `migrate` job.

### Release-cut checklist line (contract files)
- For every merged contract file (for example api #206, `kb/20261213120000_snapshot_fk_dup_drop.contract.sql`, `+depends: kb@20261210120400`): at the release cut, raise `min_compatible_release` to a release AFTER the one that introduced the dependent expand migrations (strictly greater, per F00 RULE-21), once no running release needs the old schema, so nothing runs early. Contract files run only with `up` and `allow_contract` (F27-I19 runner) and only when `min_compatible_release` is strictly greater than the release that introduced the dependent expand (F00 RULE-21). Which release that is gets decided at the next release cut (owner, Option A, Dec 15 2026, B73-MINREL1).

### Expand/contract checks (script `tools/lint/migrations`)
Each migration file must declare header `-- phase: expand|backfill|contract` and `-- module: <module>`; phase `expand` may contain only:
- `CREATE TABLE`, `ADD COLUMN` nullable or with constant default (PG 11+ fast default), `CREATE INDEX CONCURRENTLY` (outside transaction: `-- +goose NO TRANSACTION`), `ADD CONSTRAINT ... NOT VALID` then separate `VALIDATE CONSTRAINT` migration, `CREATE POLICY`, new partitions, new triggers/functions that are backward compatible.
Rejected in `expand`: `DROP`, `RENAME`, `ALTER COLUMN TYPE`, `SET NOT NULL` (use `CHECK (...) NOT VALID` + validate, then set not null in a contract file; as built by `migrationlint`, `SET NOT NULL` is allowed only in a contract file or on a table created in the same file), `ADD COLUMN ... DEFAULT <volatile>`, plain `CREATE INDEX`, `TRUNCATE`, data updates over > N rows (belongs to backfill), `LOCK TABLE`. Phase `contract` may drop only objects that are unreferenced by the previous release's code (checked by running previous release's suite = N-1 test) and not referenced in `db/queries`.
Also checks: every new tenant table has `workspace_id`, composite FK, unique `(workspace_id,id)`, RLS enabled + forced + policy, FK indexes; partitioned tables declare partition key `created_at`; module tag matches folder; timestamp strictly greater than latest on `main`.

### Lock-timeout rules
Every migration begins with `SET lock_timeout = '3s'; SET statement_timeout = '30s';` (backfill/index exceptions: `statement_timeout = 0` only with `CONCURRENTLY`, declared `-- long-running: reason`). The runner wraps in retry (3 attempts, exponential 5/15/45 s) on `lock_not_available`; after that fail deploy (no traffic shift). Never take `ACCESS EXCLUSIVE` on `issues`, `comments`, `issue_events`, `workspaces`. Table rewrites forbidden on tables > 100k rows (checked by comparing `relfilenode` in rehearsal). Hot-table migrations run off-peak window (config `migrationWindow`, default any time for expand; contract in low-traffic window).

### Backfill jobs
Table `backfill_jobs(id, name, cursor, batch_size, status, updated_at)`; processes in keyset batches (default 5,000 rows, sleep 100 ms between batches, pause when `db-cpu` > 70% or replica lag > 10 s); idempotent; resumable across Lambda timeouts (checkpoint cursor each batch, self re-enqueue); progress metric and completion check query stored in job; concurrency 1 per job; per-workspace slicing for fairness; kill switch parameter `/draqen/<env>/backfill/<name>/enabled`.

### Rollback
App rollback = flip alias to previous version (seconds); schema remains expanded so old code works. Migrations are forward-only in prod; a bad migration is fixed forward or restored from PITR (section 12). `down` scripts exist for dev/staging only.

### Neon (default database): branching, secrets and provisioning
- Plans (V Nov 20 2026): dev on Free (100 CU-h, 1 GB, 10 branches per project) or Launch; staging Launch (10 branches included, extra 1.50 per branch-month, history up to 7 days); prod Scale (25 branches, history up to 30 days, SLA, SOC 2, IP Allow, PrivateLink). Branches are copy-on-write; PITR only from root branches.
- Each PR/session/preview gets a child branch of `staging-seed`: `pr-<n>` / `session-<id>`, migrations applied, **TTL 3 days via the branch-expiration setting**, deleted on PR close, nightly sweep for the rest. If limits stall parallel sessions (D-ci-2) CI falls back to testcontainers Postgres, which unit/integration use anyway.
- Staging migration rehearsal = new branch of the staging project (large seed) -> run pending migrations -> measure -> delete. Prod rehearsal = child branch of `main` (no PII copy leaves Neon; approval still required to read data).
- Pooled DSN (`-pooler`, PgBouncer transaction mode) for the app roles; direct DSN for `draqen_owner` migrations and dumps. Request context is set with `set_config(..., true)` inside each transaction in all modes (tested; Neon docs: session `SET` leaks between pooled clients).
- CI/CD uses `NEON_API_KEY` only from the CI secret store (OIDC covers AWS, not Neon); the pipeline job `neon-bootstrap` is the only consumer, and the key is never echoed (log scrubber test). Without the key, Neon-dependent stages are **skipped with a visible `PENDING` annotation**, not failed, until the owner supplies it.
- Nightly `nightly-neon` job: RLS suite and GUC leak suite against a throwaway Neon branch (marks PENDING until the key exists), plus a restore-from-dump rehearsal into a plain Postgres container (exit-plan proof).

### Secrets
- Inventory file `docs/secrets-inventory.md` (name, owner, rotation, store, consumers). No secret in git or env of CI logs (`gitleaks` blocks; masked).
- Stores: **SSM Parameter Store SecureString** (KMS CMK) for static config secrets (free tier); **Secrets Manager** only where rotation or cross-account sharing is needed (DB credentials: rotation 30 d with Lambda rotator, or Neon API-rotated; OAuth client secrets for Slack/GitHub apps; SAML SP signing key + cert; webhook signing secrets are per-webhook and stored encrypted in DB with envelope encryption (KMS data key), not in Secrets Manager).
- Lambdas read secrets at init and cache in memory with TTL 5 min (Parameters and Secrets Lambda extension optional); never log; IAM grants per function per path (`/draqen/<env>/<function>/*`).
- Encryption: KMS CMKs per purpose, rotation yearly, key policy with separate admin and usage; RDS/S3/SQS/SNS/CloudWatch logs encrypted.
- CI: OIDC to AWS (no static keys); GitHub/GitLab secrets only for non-AWS tokens (Neon API key, registry), scoped per environment; secrets rotation calendar; break-glass role with MFA and CloudTrail alarm on use.
- Customer-held secrets (BYO AI key, SMTP provider keys, webhook secrets, API keys): stored encrypted (envelope), shown once, hashed where verification-only (API keys with argon2id/sha256+pepper).
- Rotation runbook items: JWKS caches, Firebase service account, SES SMTP creds, Neon, signing keys, with overlap period support (two valid keys).

### Cost guardrails (numbers to verify against current AWS pricing)
- AWS Budgets per account: 50/80/100% actual and 100% forecast alerts to SNS (email + Slack): dev $30, staging $60, prod initial $150/month (D-ci-6); Cost Anomaly Detection monitor per service with $20 absolute threshold; cost allocation tags enforced by CDK aspect (`app=draqen`, `env`, `module` per function, `owner`), tag-policy check in CI (fails if untagged resource in synthesized template).
- Hard limits as code: Lambda reserved concurrency caps per function, SQS max receive count 5 -> DLQ (3 for `events-rules`, `events-publish`, `notify-push`), `worker-jobs` max concurrency 5, API GW and WAF rate limits, log retention set (never "never expire"), S3 lifecycle (exports 30 d, temp uploads 1 d, noncurrent versions 30 d), CloudWatch log ingestion alarm (> 2 GB/day in minimal), no NAT gateway by default (fails `cdk-nag` unless flag `allowNat`), RDS storage autoscaling max cap, Neon plan caps, translation/AI monthly char/token caps from DB settings, rate limits by plan.
- CI cost guard: PR preview stacks TTL 3 d + nightly reaper; `xl` environment created on demand and destroyed in workflow `finally`; Floci instead of real AWS for most CI; nightly job posts cost of last 24 h per stack (Cost Explorer API) to Slack; weekly report with top 5 drivers.
- Cost per request metrics (Lambda GB-s, DB cpu) from perf runs recorded per release; > 15% regression on same scenario fails the nightly (advisory first, blocking after baseline stable).
- Expected steady-state estimate (verify): prod ~ $30 DB + Lambda/API GW/SQS/S3/CloudFront within free tier + small SES, KMS ($1/key/month), WAF (about $5 + rules, verify) => under $60/month at 50 concurrent users.

## 12. Drift detection, DR and restore runbook skeleton

### Drift detection
- Nightly job per stack: CloudFormation `DetectStackDrift` + `cdk diff --fail` against deployed context (using the release tag recorded in stack output `ReleaseTag`); also compares Lambda alias->version with CodeDeploy record, WAF/SG manual edits, SSM parameters vs repo-defined schema, IAM Access Analyzer findings. Drift => alarm `config-drift` (P2) and auto-opened issue; manual console changes are not allowed (console editing dropped, ADR-011) except break-glass with CloudTrail evidence.
- DB schema drift: nightly `atlas schema diff` / `pg_dump --schema-only` vs migrations applied in a temp DB; any diff fails (catches manual DDL). `migrations.lock` vs `goose_db_version` check in prod via `migrate` job `--verify`.
- OpenTofu (GCP) uses `tofu plan -detailed-exitcode` nightly.

### DR / restore runbook skeleton (`docs/runbooks/dr-restore.md`, rehearsed monthly in staging)
Targets (**D-ci-7 answered Nov 17**): standard **RPO <= 5 min** (Neon: instant-restore history in the primary plus a standby project with logical replication when `haReplica: true`; the dump-only path is RPO <= 24 h, F27 11.1; RDS: PITR plus cross-region automated backup replication), **RTO <= 4 h** with manual failover. **Automatic failover is a switchable profile** (`failover: auto`, needs `haReplica: true`): RPO seconds, RTO ~10-15 min **(unverified, proven by drills)**; flipping the key is a normal deploy, runbook in F27 11.5a, `dq failover test --dry-run` before relying on it.
1. Declare incident, assign commander, freeze deploys (`freeze.yaml`).
2. Classify: (a) bad deploy -> alias rollback (minutes); (b) bad migration/data corruption -> PITR; (c) AZ/DB loss -> failover / restore; (d) region loss -> cross-region failover to `secondaryRegions[0]`: replicated backup restore or replica promote, manual by runbook C (F27 11.5; `dq failover prod --to <region>`) or automatic when `failover: auto`; failback is always a planned maintenance (F27 11.5 step 7); (e) credential compromise -> rotate (section 11), revoke tokens/API keys, invalidate JWKS caches.
3. Stop writes: set maintenance flag parameter `/draqen/<env>/maintenance=true` (API returns `503` with `Retry-After`, workers pause SQS event source mappings, scheduler disabled).
4. Restore DB: Neon: instant restore of `main` to a timestamp or a new branch at a timestamp (default path); RDS: `restore-db-instance-to-point-in-time` to new instance (`<name>-restore-<ts>`); verify with `db verify` (row counts per tenant table, `change_log` max id, outbox state, RLS flags); choose cut-over: swap DSN in SSM + restart Lambdas (env refresh) or rename.
5. Reconcile: outbox replay (events after restore point re-derived from `change_log`; webhooks may duplicate: consumers idempotent), SQS purge or redrive DLQ, S3 object versions reconcile for files (orphan scanner), clients with newer `sync_id` get `410 sync_expired` and re-bootstrap (test covers this).
6. Resume: unset maintenance, enable event sources, run smoke + k6 smoke, monitor 1 h.
7. Post-incident: timeline, RPO/RTO measured, action items, update runbook.
Monthly automated drill (staging): restore latest backup to a temporary instance, run `db verify` + a read-only API smoke against it, record duration and fail alarm `restore-test-failed` on breach. Evidence stored in `s3://draqen-<env>-logs-audit/dr/`.
Backups: RDS automated + manual snapshots before each contract migration; encrypted KMS; S3 versioning + CRR whenever `secondaryRegions` is set; export of config (`config-as-code`) per workspace nightly for fast tenant-level recovery; tenant-level export/import tool (`dq tenant export|restore`) to restore one workspace without full DB restore (D-ci-10).

## 13. Observability profiles

| Aspect | `minimal` (default) | `standard` | `full` |
|---|---|---|---|
| Logs | JSON `slog` with `request_id`, `workspace_id`, `actor_id`, `route`, `status`, `duration_ms`, `db_ms`, `cost`, `sampled` ; INFO; 14 d | same + DEBUG sampling 1% | same + request/response size, 30-90 d |
| Metrics | Lambda/API GW/SQS/RDS built-ins only | + EMF custom: `outbox_lag`, `webhook_attempts`, `sla_tick_lag`, `rule_runs`, `rate_limited`, per-route latency | + per-workspace dimensions (capped cardinality), business KPIs |
| Traces | none (request_id correlation) | X-Ray 5% sample | OTel/ADOT all 100% in staging, 10% prod |
| Dashboards | 1 (health) | + per module | + SLO dashboards |
| Alarms | critical set only (marked P1 above) | all in section 5 | + synthetic canaries, SLO burn-rate |
| Cost | ~free tier | low | measurable (verify) |
Switching level = CDK context change + redeploy (no code change); `OBS_LEVEL` read at init. SLOs defined for `standard+`: availability 99.9% (API non-5xx), p95 latency per budget, outbox lag < 60 s p99.

## 14. On-prem, docker compose, Helm packaging pipeline

- **Compose** (`deploy/compose`): services `api` (`cmd/server`), `worker` (`cmd/worker`, Postgres `SKIP LOCKED` queue adapter), `postgres` (16 + pgvector), `minio`, `ui` (static nginx or served by api), optional `mailhog`, `caddy` (TLS). `docker compose config` validated and smoke-started in CI (`dq up --compose` -> health -> `dq seed tiny` -> API smoke). Env via `.env.example`; volumes documented; `draqen upgrade --check`.
- **Image build**: multi-arch (`linux/amd64`, `linux/arm64`) with buildx, distroless static non-root, `HEALTHCHECK`, SBOM + cosign signature, scanned by trivy (fail High/Critical with fix), tags `vX.Y.Z`, `X.Y`, `sha-<sha>` (no `latest` in docs). Registry: GHCR/ECR public mirror (D-ci-11).
- **Helm chart** (`deploy/helm/draqen`): Deployments api/worker, Job `migrate` (pre-upgrade hook, advisory lock), CronJob `scheduler` (SLA ticks, cycles, retention) replacing EventBridge, HPA, PDB, NetworkPolicy, ConfigMap/Secret refs (support external secrets), Ingress, ServiceAccount, optional bundled Postgres subchart (dev only), values schema `values.schema.json`; `helm lint`, `kubeconform`, `ct lint-and-install` on a `kind` cluster in nightly (install, upgrade from previous release, rollback, smoke).
- **Licensing**: signed licence file mounted/secret; test: expired/invalid licence degrades per policy (read-only after grace), plan keys same as hosted.
- **Offline/air-gap bundle**: `dq bundle` creates tarball (images, chart, migrations, docs, SBOM); CI builds on release and verifies checksum and a load into `kind` w/o internet (nightly).
- **Realtime on-prem**: API holds SSE (LISTEN/NOTIFY), tested in compose e2e.
- **Upgrade test**: pipeline installs previous release, seeds, upgrades to candidate (with migrations), runs smoke + data integrity check; then downgrades the app (not schema) to verify N-1 tolerance.

## 15. GCP / OpenTofu notes

- Same handlers via `http` adapter on **Cloud Run** (`cmd/server` image), workers on Cloud Run jobs/services fed by Cloud Tasks or Pub/Sub (outbox relay adapter), Cloud Scheduler for scheduler, Cloud SQL Postgres or Neon (`dbAccess=neon` unchanged), GCS for files with signed URLs, Secret Manager, Artifact Registry, Cloud Armor (WAF equivalent), Cloud Build or the same CI via Workload Identity Federation.
- IaC with **OpenTofu** in `deploy/gcp/` (modules: `network`, `sql`, `run-api`, `run-worker`, `tasks`, `scheduler`, `storage`, `secrets`, `monitoring`), state in GCS with locking; CI: `tofu fmt -check`, `tofu validate`, `tflint`, `checkov`, `tofu plan` on PR (comment), apply on release with the same manual gate; drift via nightly plan.
- Equivalence tests: the integration + e2e suite runs against compose (same `http` adapter) as a proxy for Cloud Run; a monthly real GCP deploy to a sandbox project runs the smoke suite (D-ci-12: GCP is "supported, not first-class" until a customer needs it).
- Differences to document: no Lambda aliases (use Cloud Run revisions + traffic split for canary), streaming SSE natively supported (no Function URL), cold-start differences, connection pooling via Cloud SQL connector or Neon pooler.

## 16. Local dev commands (`dq` CLI; Go binary in `draqen-api/cmd/dq`)

| Command | Does |
|---|---|
| `dq dev` | compose Postgres + MinIO (+ mailhog), applies migrations, seeds `tiny`, runs `cmd/server` with air hot reload; `--ui` also starts Vite dev server for `draqen-ui` with mock or real API; port map printed |
| `dq up` | starts **Floci** (pinned digest, port 4566), CDK-bootstraps/deploys `dev-local` stack with endpoint overrides, applies migrations via `migrate` function, seeds, prints endpoints; `dq up --down` tears down; `--persist` keeps state |
| `dq down` / `dq reset` | stop / wipe volumes and re-seed |
| `dq seed <tiny|small|large|xl> [--seed N] [--workspace slug]` | deterministic seed (testing-strategy section 4) |
| `dq test [module] [--unit|--int|--contract|--floci|--matrix|--perf small]` | wrapper over go test with proper tags/containers; `--ui` runs Vitest/Playwright |
| `dq lint` | all lint incl. small-file rule and migration lint (same as CI stage 1) |
| `dq gen` | codegen: oapi-codegen, sqlc, SDKs, route table, permissions.json/events.json from catalogs |
| `dq migrate up|down|status|new <module> <name> --phase expand` | scaffolds migration with required header |
| `dq neon branch <name>` / `dq neon rm <name>` | Neon branch per session/PR, prints DSN |
| `dq mock` | contract mock server (Prism) with `testdata/` fixtures for UI sessions |
| `dq rulecov <feature>` | maps `RULE-n` in feature doc to tests |
| `dq release cut|status|rollback <env>` | release tooling (section 9, 8) |
| `dq upgrade --check` | self-hoster upgrade check |
| `dq doctor` | verifies tool versions, Docker, ports, env |
All commands work offline after first pull and need no AWS account. AI sessions use only these entry points (documented in repo `AGENTS.md`).

## 17. Floci spike checklist (Wave 0, F1)

Goal: decide whether Floci is the CI integration backbone (ADR-011 section 6). Time-box 2 days. Output: `docs/spikes/floci.md` with results table and decision.

**Spike result (Spike patch (Nov 19), S1 report, non-F27 parts; the integrator records the decision in the register).** The checklist has **18** lines (the brief said 19). Scoreboard: PASS 9, PARTIAL 8, NOT TESTED 1 (Go testcontainers module "in progress"; generic container + `/_floci/health` wait is used). Verdict **GO-WITH-FALLBACK**. The strict decision rule below is NOT met (50% PASS; the Lambda authorizer result cache is not implemented, and SQS throughput and Scheduler accuracy pass only with two environment settings), so the rule is **overridden: adopt Floci for stage 7 with tuned config**. **Proposed, owner to confirm (integrator and product owner):** override of the strict rule, because every FAIL is either a documented Floci setting or a feature our design already routes elsewhere, the three load-bearing paths work end to end (Go arm64 `provided.al2023` behind API GW v2 p95 15 ms; SQS to worker with partial batch response and DLQ at 993 msg/s with zero loss when tuned; Scheduler within 3.2 s with a 1 s tick; CDK bootstrap + deploy in 51 s; WebSocket API with `postToConnection`), and `sam local` has none of API GW v2 + SQS ESM + Scheduler + CDK deploy in one place. Required settings (compose, pinned digest): `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5` (default gives about 10 msg/s), `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1` (default 10 s tick: lag up to 12.6 s), `FLOCI_DOCKER_RESOURCE_NAMESPACE=dqci`, `FLOCI_BASE_URL` set to the mapped port (queue URLs, presigned URLs, function URL hosts embed it). Measured: start median 0.90 s, idle 24-25 MiB, pull 74.8 MB (391 MB unpacked), Lambda cold p50 268 ms / warm p95 2.4 ms, `dq up` 51 s, reset 0.77 s, 0 failures in 20 CI-shaped runs (local host, not a 2 vCPU runner), MIT licence, 6 releases in 11 weeks.

**Documented gaps (skips with recorded reason; fallback; covering layer):**
| Gap | Fallback | Covered by |
|---|---|---|
| Lambda authorizer result cache (HTTP API v2) not implemented (5 identical calls = 5 invocations) | unit-test the authorizer in process; no local test may assert "second call skips the authorizer" | nightly real-AWS smoke (F01 8.6, testing-strategy D-test-9) |
| 6 MB Lambda payload and API GW body limits not enforced | `httptest` unit test of the router body cap | unit + nightly AWS |
| Function URL streaming: Go `aws-lambda-go/lambdaurl` returns empty 200; client abort not propagated | own ~40-line streaming helper (custom runtime loop) in `dev-local`; official helper in prod | nightly AWS (helper and abort) |
| SES inbound inert (receipt rules stored only); `AWS::SES::ReceiptRuleSet` unsupported but reported created | POST raw MIME to `email-in`; create the rule set with `aws ses create-receipt-rule-set` in `dq up` | integration (parser) + nightly AWS or manual (SES -> S3) |
| SQS ESM default poll 1 s, serial per ESM; `MaximumConcurrency` ignored | `FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`; no concurrency-limit tests | concurrency caps on AWS |
| Scheduler default tick 10 s, rate drift, first `rate()` fire at creation, flexible window ignored, DST untestable | tick 1 s; assert +-5 s only with that setting; never assert the exact next fire | cron/DST/flex on AWS |
| RDS: no pgvector, RDS Proxy control-plane only | testcontainers `pgvector/pgvector:pg16`; proxy pinning only on AWS (spike S4) | integration (testcontainers) |
| CodeDeploy canary steps, hooks and alarm rollback not emulated | staging AWS canary | staging |
| `POST /_floci/state/reset` leaves spawned Lambda containers running | teardown removes containers of namespace `dqci` | CI scripts |
| WebSocket documented path form returns 403 | host form `ws://{apiId}.execute-api.localhost.floci.io:{port}/{stage}` | S2/S6 harness |
| Go testcontainers module "in progress" | generic container + HTTP wait on `/_floci/health` | |
Upstream issues to file at floci-io/floci: 10 listed in the S1 report (lambdaurl trailers, HTTP API authorizer TTL, SQS ESM poll, Scheduler drift/first fire/flex window, WebSocket path docs, SES ReceiptRuleSet phantom, stream abort, reset leaves containers, 6 MB limit, x86_64 function image is arm64).
- [ ] Pull pinned `floci/floci` image; start time, idle memory, disk (record vs claims: ~24 ms, ~13 MiB, ~90 MB)
- [ ] CDK deploy of minimal stack with endpoint override: Lambda (Go `provided.al2023` **arm64**), API Gateway v2 HTTP API, SQS + DLQ, S3, EventBridge Scheduler, SES, SSM, KMS, Secrets Manager, CloudWatch Logs
- [ ] Lambda runs real arm64 Go `bootstrap` on the CI runner architecture (arm64 runner and amd64 emulation (qemu) cases); cold/warm timings; env vars; reserved concurrency honoured
- [ ] API Gateway v2: routes from generated route table (`ANY /v1/{proxy+}` and explicit routes), JWT authorizer (Firebase JWKS) and Lambda authorizer with caching, payload format 2.0, CORS, body limits, headers (`X-Request-Id`)
- [ ] Lambda Function URL with `RESPONSE_STREAM` (SSE): chunks arrive incrementally, client disconnect, 1 min+ duration
- [ ] SQS event source mapping: batch, partial batch response, visibility timeout, DLQ redrive, FIFO not needed; throughput 1k msg/s
- [ ] EventBridge Scheduler: one-time and rate/cron schedules fire within +-5 s (record accuracy), target Lambda, flexible window, retries; timezone support
- [ ] SES: send (capture), inbound receipt rule -> S3 -> Lambda (or documented gap and fallback: post MIME to `email-in` directly)
- [ ] S3 presigned PUT/GET incl. CORS and checksum, multipart, S3 event -> Lambda
- [ ] RDS Postgres via Floci (version 16, pgvector available?) vs testcontainers (decide: testcontainers for DB regardless)
- [ ] Lambda in VPC with RDS reachable; RDS Proxy (likely gap: document)
- [ ] CodeDeploy/aliases (likely gap): if missing, canary tested only in staging AWS
- [ ] CloudFormation features used by CDK (custom resources, `AWS::Lambda::Alias`, outputs, SSM parameter refs)
- [ ] Persistence modes and reset speed between test suites; parallel test isolation (multiple stacks/prefixes)
- [ ] Testcontainers: Go module status (in progress per README); fallback using `testcontainers-go` generic container with wait strategy
- [ ] Resource limits in CI (2 vCPU/7 GB runner): full stack up in < 60 s; memory < 1.5 GB
- [ ] Gaps matrix: each emulator gap -> fallback (SAM CLI `sam local`, in-process `httptest` via `cmd/server`, dedicated CI AWS account smoke) and the test layer that covers it
- [ ] Licence (MIT) and release cadence check; pin by digest; plan for upstream bug reports
**Decision rule** (original; strict reading NOT met, see the spike result above and the override marked proposed, owner to confirm): adopt Floci if >= 80% of checklist items pass without custom patches, including Go arm64 Lambda, API GW v2 authorizer, SQS and Scheduler; otherwise use `sam local` + testcontainers + nightly real-AWS CI account smoke. **Nightly real-AWS smoke contents** (small dedicated `ci` account, D-test-9): authorizer cache TTL and revocation lag, 6 MB payload and body limits, streaming helper and client abort, SES inbound to S3 to Lambda, RDS Proxy pinning, CodeDeploy canary and rollback, cron DST and flexible window.

## 18. Wave 0 spike plans

### Spike A: Floci verification (F1, 2 days)
As section 17. **Success criteria**: (1) `dq up` brings the full dev-local stack in <= 90 s on a CI runner; (2) `api` Lambda (Go arm64) serves `/v1/health` through API GW v2 with p95 < 100 ms warm; (3) SQS->`worker-events`, Scheduler->`scheduler`, S3 presign, SES inbound path each pass an automated test; (4) Function URL streaming gap known; (5) written gap matrix with fallbacks; (6) CI job `integration-floci` green 20 consecutive runs (flake < 5%). **Result (Spike patch (Nov 19), S1): (1) 51 s measured locally (not yet on a 2 vCPU runner), (2) p95 15 ms, (3) SQS, Scheduler (tick 1 s) and S3 pass, SES inbound is a documented gap with the MIME-POST fallback, (4) known (Go `lambdaurl` broken, abort not propagated), (5) written (section 17), (6) 0 failures in 20 runs on the spike host; re-run on a CI runner remains open.**

### Spike B: collaborative-editing WebSocket test (Documents only, ADR-007; F4/Stream 4, 3 days)
Question: can Yjs collaborative docs run on our infra (Lambda has no long WebSockets)?
Variants to test: (1) API Gateway WebSocket API + Lambda + DynamoDB/Postgres for connection and update fanout; (2) a small always-on container (Fargate/ECS or the compose service) running a `y-websocket`-style server (Node or Go port) fronted by CloudFront/ALB; (3) polling/HTTP long-poll fallback with Yjs updates via REST (`doc_updates` table, partitioned).
Method: Go/Node harness with 2, 5, 20 simulated clients per doc, 50 docs, random edits at 5 ops/s/client, network partitions, reconnect, offline edits for 60 s; persistence to `doc_updates` + snapshot compaction every 100 updates; auth via JWT checked on connect and re-checked on membership change.
**Success criteria**: p95 update propagation < 300 ms (target < 1 s hard, budget `Realtime propagation`); convergence 100% across 1,000 randomized partition runs; no lost updates after server restart (replay from `doc_updates`); revoked member disconnected < 5 s; 20 editors/doc and 200 concurrent connections sustained on t4g.small-equivalent; cost estimate per 100 active editors/month under $10 (verify) for chosen variant; document read at 1 MB size < 500 ms. Output: decision doc selecting variant, with default **variant 3 as fallback + variant 2 when `edition` supports always-on component** (D-ci-5).

### Spike C: Lambda cold start + DB connection test (F3, 2 days)
Build the minimal `api` binary (router, pgx pool size 1-2, authz stub, `db.Prober`) and test in a real AWS dev account (and Floci for functional parity) with `dbAccess` = `neon` (**primary mode to measure**, owner decision Nov 20; arm PENDING until the owner provides a Neon project and `NEON_API_KEY`/`NEON_DATABASE_URL` as environment variables), `rds` and `rds-proxy` (comparison arms, run first).
Measure: `InitDuration` and first-request latency p50/p95/p99 over 500 cold starts (alias republish forces), memory 256/512/1024/1769 MB, binary size 10/20/25 MB, with/without VPC, with SSM/Secrets fetch at init (parallelised), TLS handshake to DB, JWKS fetch at init vs lazy; connection behaviour: concurrent burst 100 -> 500 requests, connections used (`pg_stat_activity`), reserved-concurrency cap effect, `too many connections` incidence, recycling of stale connections after freeze/thaw (verify `pgx` health check/`MaxConnLifetime`), `SET LOCAL app.workspace_id` per tx with Neon pooled endpoint (transaction pooling) and with RDS Proxy (pinning check: no session-state pinning), RLS correctness through pooler, prepared statements mode (`simple protocol` needed for pgbouncer).
**Success criteria**: `api` cold start (init + first handler) p50 < 150 ms, p95 < 300 ms, p99 < 500 ms excluding DB connect; first DB query on cold instance p95 < 500 ms total (`rds` in VPC), < 600 ms (`neon`); warm request overhead (router+authz) p50 < 5 ms; zero `too many connections` at burst 500 with cap 40 on `db.t4g.small` (max ~ 400? record actual `max_connections`) ; RLS test suite passes in all modes (Neon pooled endpoint with transaction mode is the primary); RDS Proxy shows no pinning from our query pattern (`DatabaseConnectionsCurrentlyBorrowed`, pin metrics) ; memory choice with best cost/latency recorded; decision on provisioned concurrency (needed only if p99 > 500 ms). Output: `docs/spikes/lambda-db.md`, default `dbAccess` per env confirmed, pool settings (`MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`) fixed in config defaults.

### Spike D: hybrid realtime push (S-RT; F17-U32, F27-I35; 2 days)
Question: is the WebSocket events route (API Gateway WebSocket + fan-out in `worker-events`) good enough for the push half of hybrid realtime, or must `pushTransport` stay `sse`?
Method: 200 simulated clients (each: 1 inbox + 1 open issue subscription), commits at 20/s, filter applied, reconnect storm (all clients drop), 2 h connection cap, measure cost per million messages in a real AWS dev account; poll side: 500 pollers at 4 s.
**Success criteria**: push propagation p95 < 1 s at 200 connections; poll list propagation p95 < 5 s at 500 pollers; no lost invalidation across reconnect (resume by `Last-Event-ID`/delta); cost within the F27 6.7 estimate (~$1.3/mo for 200 users) +-50%. Fallback: `pushTransport: sse` (~$210/mo at 200 users, so also consider `rt.mode=poll` for a cost-sensitive tenant).

### Wave 0 exit gate
Spikes A, B, C, D documents merged; CI pipeline stages 1-6 and 9-11 live; `dq dev`/`dq up` documented; seed generator `tiny` + `small` available; merge queue active; alarms skeleton deployed in `dev`. Nothing in Wave 1 starts before this (matches `18-parallel-build-plan.md`: F2 and F3 interfaces merged).

## 19. Pipeline definition checklist (F1 deliverable)

- [ ] `.github/workflows` (or `.gitlab-ci.yml`) for api, ui, docs with path filters, concurrency groups (cancel superseded PR runs), required checks list matching section 3
- [ ] Reusable workflows: `build-lambda`, `deploy-cdk` (env input, OIDC), `run-migrations`, `canary-verify`, `release`
- [ ] Branch protection: require PR, 1+ review (2 for CODEOWNER paths), status checks, merge queue, linear history, signed commits optional, force-push blocked
- [ ] Renovate/Dependabot: weekly grouped updates, auto-merge patch for dev deps after green
- [ ] Secrets/variables per environment documented in `docs/secrets-inventory.md`
- [ ] `AGENTS.md` per repo: commands (`dq ...`), small-file rule, test requirements (testing-strategy section 24), branch/commit conventions
- [ ] Pipeline timing dashboard (duration p50/p95 per stage, flaky rate, merge-queue wait) feeding the throttle signals
- [ ] (Spike patch (Nov 19), S1/S5) Floci service in the integration compose file: image pinned by digest, the four settings of section 17 (`FLOCI_SERVICES_LAMBDA_POLL_INTERVAL_MS=5`, `FLOCI_SERVICES_SCHEDULER_TICK_INTERVAL_SECONDS=1`, `FLOCI_DOCKER_RESOURCE_NAMESPACE=dqci`, `FLOCI_BASE_URL`), persistent volume for the CDK bootstrap (saves 38 s), teardown removes spawned Lambda containers; the SES receipt rule set is created outside CDK
- [ ] (S1) nightly real-AWS smoke job (`ci` account) with the gap list of section 17; gaps are named skips in `integration-floci`, never silent
- [ ] (S5) `size-limit` gates from `spikes-work/S5` (`.size-limit.json`, `scripts/size.mjs`, `scripts/check-lazy.mjs`) wired in stage 6 and PR comment with the delta against main

## DECISIONS-NEEDED

| ID | Question | Options | Default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-ci-1 | Prod database | RDS single-AZ / Aurora Serverless v2 / Neon paid | **ANSWERED Nov 20 (owner): Neon (Scale) for prod, all environments; RDS and RDS Proxy stay selectable.** Previous default was: RDS `t4g.small` single-AZ, `dbAccess=rds`, switchable | Cost vs ops; mode switch is config-only |
| D-ci-2 | Neon dependence for dev/staging/PR branches | Neon free / compose Postgres only in CI | Neon branches for dev/staging/previews (now also prod);  CI unit/integration uses testcontainers | Free-tier limits could stall parallel AI sessions |
| D-ci-3 | CI host | GitHub Actions / GitLab CI / CodeBuild | GitHub Actions with OIDC (repos are Git-hosted; merge queue available) | Pipeline rewrite; stages are tool-agnostic |
| D-ci-4 | Prod `observability.level` | minimal / standard | `minimal` default (cost), auto-raise to `standard` by flag during incidents | Slower debugging if too low |
| D-ci-5 | Collaborative editing transport | API GW WebSocket / always-on container / polling | Decide after Spike B; default polling fallback + optional container | Docs collab UX and extra infra |
| D-ci-6 | Monthly budgets | dev $30, staging $60, prod $150 | as listed | False alarms or missed overspend |
| D-ci-7 | RPO/RTO | RPO 5 min, RTO 4 h (standard); switchable automatic failover | **ANSWERED Nov 17: RPO 5 min, RTO 4 h standard; `failover: manual\|auto` profile available whenever wanted** (cost per profile in F27 15) | Backup/replica cost; auto failover split-brain guards in F27 11.5a |
| D-ci-8 | Migration tool | goose / atlas | goose (simple SQL files, matches ADR-002 text) | Atlas offers declarative diffs/lint; switch cost moderate |
| D-ci-9 | Soak time before contract migrations | 1 release / 2 releases / 14 days | At least one full prod release and 7 days | Slower cleanup vs rollback risk |
| D-ci-10 | Tenant-level export/restore tool before launch | yes / later | yes (`dq tenant export|restore`), Wave 2 | Full-DB restore only if absent |
| D-ci-11 | Public image registry for on-prem | GHCR / ECR Public / Docker Hub | GHCR (+ ECR mirror for AWS users) | Pull limits/availability |
| D-ci-12 | GCP support level at launch | first-class / supported with monthly smoke / docs only | Supported with monthly smoke (OpenTofu modules + Cloud Run) | Effort vs customer demand |
| D-ci-13 | Separate AWS accounts per stack | yes / single account with prefixes | Separate accounts (dev/staging/prod) via AWS Organizations | Setup effort; safer billing and blast radius **Superseded Dec 7 2026 (owner B50-2):** accounts are configurable (map of environments to accounts); default one account with separate stacks. |
| D-ci-14 | PR preview stacks | per PR / on label only | On label `preview` only (cost control) | More AWS spend if always on |
| D-ci-15 | **Proposed (Spike patch (Nov 19), S1; owner to confirm)**: Floci adoption despite the strict 80% rule not being met | adopt with the settings of section 17 and nightly real-AWS smoke / fall back to `sam local` + testcontainers + nightly AWS | adopt (GO-WITH-FALLBACK) | Gaps hide behaviours that only real AWS shows; the nightly smoke bounds the risk; re-evaluate after the first 20 CI-runner runs |

## Portability CI matrix (added Nov 20 2026; ADR-014, `portability.md` section 7, units F27 I49, I59, I65)

Every port has one conformance suite (`internal/platform/ports/conformance`); each adapter runs the cases its declared capabilities enable. The lint `providerimports` (no provider SDK outside `internal/platform/adapters/<provider>/` and the allow list) runs in stage 1 for every PR.

| Lane | Trigger | Adapters and emulators | Budget |
|---|---|---|---|
| PR | every push | Postgres queue (testcontainers), localfs, s3compat on MinIO (object lock on), SMTP on Mailpit, IMAP on GreenMail, inproc scheduler, `http` tick, localkey, fakes of KMS/Vault, lint | < 6 min |
| Nightly | schedule | + Floci (`aws`: sqs, s3, ses, kms, ssm, eventbridge), Pub/Sub emulator, fake-gcs-server, Vault dev container, `kind` (Helm), VM profile install on a container image (systemd in Docker) | < 40 min |
| Monthly | schedule + manual | real sandboxes: AWS (existing nightly smoke), **GCP Cloud Run** project, **OCI Always Free** tenancy (costs nothing), each runs `dq smoke` and the sandbox part of the conformance suites (Secret Manager, KMS, Vault, Object Storage S3 compat); results recorded in `docs/runbooks/provider-sandbox-smoke.md` | quota respected (OCI Object Storage 50 000 requests/month: smoke uses < 2 000) |

Matrix of required results per release:
| Port \ adapter | postgres | sqs | pubsub | s3compat (MinIO) | s3compat (AWS) | localfs | smtp | ses | imap | localkey | aws-kms | gcp-kms | oci-vault | vault |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Queue | PR | nightly | monthly (post-launch) | | | | | | | | | | | |
| ObjectStore | | | | PR | nightly | PR | | | | | | | | |
| Email out | | | | | | | PR | nightly | | | | | | |
| Email in | | | | | | | | nightly | PR | | | | | |
| Keybox | | | | | | | | | | PR | nightly | monthly | monthly | nightly |
OCI has no known emulator (UNVERIFIED): the OCI wire protocol for storage is covered by MinIO plus the monthly real run. A failing monthly lane opens an issue and does not block releases unless the failing adapter is marked `launch`.

