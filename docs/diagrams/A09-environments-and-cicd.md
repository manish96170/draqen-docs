# A09 Environments and CI/CD

Trunk-based delivery, one artifact promoted through all stacks (`ci-cd.md` is binding; `F27` section 8-9 maps it to `dq` commands).

## 1. Local development

```mermaid
flowchart LR
  dev["Developer or AI session<br/>only uses dq commands"]

  subgraph dqdev["dq dev (daily coding)"]
    air["cmd/server with air hot reload"]
    cpg[("compose Postgres 16")]
    cmin[("MinIO")]
    mh["mailhog"]
    vite["Vite dev server<br/>optional --ui"]
  end

  subgraph dqup["dq up (integration)"]
    floci["Floci :4566<br/>API Gateway v2, Lambda provided.al2023 arm64,<br/>SQS, SNS, S3, EventBridge Scheduler, SES, RDS"]
    cdkl["CDK stack dev-local<br/>endpoint override"]
    mig["migrate function + seed"]
  end

  mock["dq mock<br/>Prism mock server with testdata<br/>UI works without the API"]
  neon["dq neon branch<br/>per session or PR"]
  seed["dq seed tiny / small / large / xl"]

  dev -->|"dq dev"| air
  air --> cpg
  air --> cmin
  air --> mh
  dev --> vite
  vite -->|"real or mock API"| air
  dev -->|"dq up"| floci
  cdkl --> floci
  floci --> mig
  dev --> mock
  dev --> neon
  dev --> seed
  seed --> cpg
  seed --> floci
```

## 2. Environments

```mermaid
flowchart LR
  subgraph local["local"]
    l1["compose Postgres + MinIO or Floci<br/>no AWS account"]
  end
  subgraph envdev["dev (account draqen-dev)"]
    d1["Neon free, no VPC<br/>auto deploy on every merge to main<br/>AllAtOnce"]
    d2["optional PR preview stacks<br/>Neon branch pr-n, TTL 3 d"]
  end
  subgraph envstg["staging (account draqen-staging)"]
    s1["Neon or small RDS<br/>release candidates, load and chaos,<br/>migration rehearsal, restore drills<br/>Canary10Percent5Minutes"]
  end
  subgraph envprod["prod (account draqen-prod)"]
    p1["RDS t4g.small + VPC + NAT instance<br/>CMK x3, WAF, multi-region<br/>Canary10Percent10Minutes"]
  end

  local -->|"push PR"| envdev
  envdev -->|"nightly suites green, cut rc tag"| envstg
  envstg -->|"manual gate, 2 approvers"| envprod
```

| | local | dev | staging | prod |
|---|---|---|---|---|
| DB | compose PG or Floci RDS | Neon free | Neon (or RDS for load tests) | RDS `t4g.small`, 7 d PITR |
| Network | none | none | none | VPC + NAT instance |
| WAF | no | no | no | yes |
| KMS | local | AWS managed | AWS managed | CMK x3 |
| Canary | n/a | none | 10% / 5 min | 10% / 10 min |
| Observability | logs | minimal | standard | minimal, admin switch to standard |

Separate AWS accounts per stack; CI assumes roles through OIDC (`draqen-ci-deploy-<stack>`); the prod role is assumable only from the approved `release` environment job.

## 3. CI pipeline per PR and merge queue

```mermaid
flowchart TB
  pr["Pull request<br/>branch type/unit-id-slug<br/>conventional commits"] --> lint
  lint["1 Lint<br/>gofmt, vet, staticcheck, small-file rule,<br/>visibilitylint, spectral, oasdiff, migration lint, i18n lint"]
  lint --> unit["2 Unit<br/>go test -race, vitest"]
  unit --> contract["3 Contract<br/>codegen drift, schemathesis, UI against Prism"]
  contract --> intg["4 Integration Postgres<br/>testcontainers: RLS, migrations up/down,<br/>N-1 compat, authz and visibility matrix, outbox"]
  intg --> build["5 Build arm64 Go zips<br/>size budgets, reproducible build"]
  contract --> uib["6 UI build<br/>first load at most 180 KB gz,<br/>no document.body portal"]
  build --> sec["9 Security scans<br/>gitleaks, govulncheck, semgrep, trivy, cdk-nag"]
  uib --> sec
  sec --> lic["10-11 SBOM and licence check"]
  lic --> mq{"Merge queue<br/>rebased candidate"}
  mq --> floci["7 Integration Floci<br/>dq up, CDK deploy, Lambda tests"]
  mq --> e2e["8 E2E Playwright<br/>a11y, visual, pseudo-locale"]
  mq --> perf["12 Perf smoke k6, bundle delta"]
  floci --> pkg["13 Package<br/>image, compose bundle, Helm, CDK synth, SDKs"]
  e2e --> pkg
  perf --> pkg
  pkg --> main["Squash merge to main<br/>artifacts tagged sha-gitsha"]
```

Nightly adds: `large` perf, soak, chaos subset, property sequences, WebKit and Firefox, ZAP, migration rehearsal on `large`, drift detection, dependency PRs.

## 4. Release and promotion

```mermaid
sequenceDiagram
  autonumber
  participant M as main
  participant D as dev
  participant N as Nightly suites
  participant S as staging
  participant A as Approvers (2)
  participant P as prod
  participant R as DR region
  M->>D: auto deploy same artifact (AllAtOnce)
  M->>N: nightly on sha
  N-->>M: green
  M->>S: dq release cut: tag vX.Y.Z-rc.N, deploy with canary
  S->>S: bake at least 24 h, migration rehearsal, restore drill evidence
  S->>A: checklist rendered into approval request
  A->>P: approve production environment
  P->>P: tag vX.Y.Z, deploy same artifact with canary 10 percent
  P->>P: 30 min bake, then marked stable
  P->>R: dq deploy prod-dr (pilot light stacks)
  Note over R: failure raises P2 dr-stack-stale, does not roll back prod
```

## 5. Database migration pipeline (per environment deploy)

```mermaid
flowchart TB
  a["Pre-deploy checks in CI<br/>migration lint, ephemeral DB,<br/>Neon branch of staging data, N-1 tests"] --> b
  b["Migrate Lambda in VPC<br/>goose up, direct DSN, role draqen_owner<br/>pg_try_advisory_lock hashtext('draqen-migrate'), lock_timeout 3 s"] --> c{"Success?"}
  c -->|"no"| stop["Deploy fails before any traffic shift"]
  c -->|"yes"| d["Deploy new Lambda versions<br/>CodeDeploy canary on alias live"]
  d --> e["Backfill jobs on worker-jobs<br/>keyset batches, resumable, kill switch in SSM"]
  e --> f["Release N+1 or later:<br/>contract migration<br/>only if check query = 0 and one full release soak"]
```

| Phase header | Allowed content |
|---|---|
| `-- phase: expand` | CREATE TABLE, nullable ADD COLUMN, `CREATE INDEX CONCURRENTLY`, `ADD CONSTRAINT ... NOT VALID`, policies, partitions |
| `-- phase: backfill` | Batched data updates through `backfill_jobs` |
| `-- phase: contract` | DROP, RENAME, SET NOT NULL, only for objects unreferenced by the previous release |

Rollback is an alias flip (seconds); the schema stays expanded so the old code works. Prod migrations are forward-only; a bad migration is fixed forward or restored from PITR.

## 6. Canary and auto-rollback

```mermaid
stateDiagram-v2
  [*] --> Published: CDK publishes new Lambda versions
  Published --> PreTraffic: BeforeAllowTraffic hook
  PreTraffic --> Shifting: health, version sha, migrations version, authz self-test OK
  PreTraffic --> RolledBack: hook fails
  Shifting --> Bake: 10 percent shifted
  Bake --> AfterTraffic: wait window passes, rest shifted
  Bake --> RolledBack: alarm api-5xx, p95, authorizer, outbox-lag, DLQ
  AfterTraffic --> Stable: synthetic journey ok, 30 min bake
  AfterTraffic --> RolledBack: error rate regression
  RolledBack --> [*]: alias reverts, issue opened with alarm snapshot
  Stable --> [*]
```

## 7. Artifacts and repos

```mermaid
flowchart LR
  subgraph repos["Repositories"]
    api["draqen-api<br/>Go, contract/openapi.yaml, CDK, migrations"]
    ui["draqen-ui<br/>React, element, Playwright"]
    docs["docs<br/>ADRs, catalogs, feature docs"]
  end
  api --> za["Lambda zips arm64 + checksums"]
  api --> img["Container image multi-arch distroless"]
  api --> sdk["SDKs JS, Python, Go + dq CLI + MCP"]
  api --> cdk["CDK app, compose bundle, Helm chart"]
  ui --> bundle["draqen-ui.js bundle, npm @draqen/ui,<br/>S3 ui/sha immutable"]
  docs -->|"repository dispatch on catalog change"| api
  api -->|"pinned openapi tag"| ui
  za --> sbom["SBOM, cosign signatures, licence report"]
  img --> sbom
  bundle --> sbom
```

UI release is independent of the API while the contract minor is compatible: the API serves N and N-1 UI, the new UI works against the previous API minor (feature detect through `/v1/version`).

## Legend

| Item | Meaning |
|---|---|
| Numbers in section 3 | Stage numbers from `ci-cd.md` section 3 |
| Cylinder | Local data store |
| `rc` | Release candidate tag deployed to staging |
| `dq` | Developer CLI, the only entry point for AI sessions |
