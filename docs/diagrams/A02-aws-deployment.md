# A02 AWS deployment

Production topology on AWS serverless (ADR-011, F27). Region and stage are configuration (`primaryRegion`, `secondaryRegions`); our own prod is `us-west-2` primary with `us-east-1` as DR and home of the edge stack.

## 1. Primary region: request path and compute

```mermaid
flowchart LR
  user["Browser / host dashboard / API client"]

  subgraph edge["Edge stack (always us-east-1)"]
    waf["WAF web ACL<br/>scope CLOUDFRONT, prod only"]
    cf["CloudFront distribution<br/>app.domain<br/>adds X-Origin-Verify"]
  end

  s3site[("S3 site bucket<br/>ui/sha, kb/, share/")]

  subgraph region["Primary region us-west-2"]
    apigw["API Gateway HTTP API<br/>custom domain origin.domain"]
    auth["Lambda authorizer<br/>cache TTL 60 s"]
    api["Lambda api<br/>router, authz, handlers<br/>512 MB, 29 s, reserved 40"]
  end

  subgraph optional["Optional, deployed only by CDK flags (default: none of these exist)"]
    collabapi["API Gateway WebSocket (collab)<br/>collab.domain<br/>only features.collab=apigw"]
    collab["Lambda collab<br/>docs Yjs rooms only<br/>only features.collab=apigw"]
    collabc["Fargate collab-server + ALB<br/>only features.collab=container<br/>about USD 51 per month, unverified"]
    pushapi["API Gateway WebSocket (push)<br/>push.domain, separate API<br/>only features.push=ws"]
    push["Lambda push<br/>subscribe, connect<br/>only features.push=ws"]
    stream["Lambda stream<br/>Function URL SSE<br/>only features.push=sse"]
  end

  user --> waf --> cf
  cf -->|"/ui /kb /share via OAC"| s3site
  cf -->|"/v1/* no cache"| apigw
  apigw --> auth
  apigw --> api
  user -.->|"collab ticket, only if advertised"| collabapi
  collabapi --> collab
  user -.->|"collab ticket, only if advertised"| collabc
  user -.->|"push ticket, only if advertised"| pushapi
  pushapi --> push
  user -.-> stream
```

With `features.collab=off` and `features.push=off` (the shipped defaults) the whole **Optional** box is absent: no WebSocket API, no `collab`, `push` or `stream` Lambda, no ALB or Fargate, no connection-table writes, and `GET /v1/version` advertises `transports: none/none`, so the browser polls and documents use the single-editor lock mode. The collab and push transports are independent: either, both or neither can exist (F27 6.11).

## 2. Async plane: queues, schedules, workers, storage

```mermaid
flowchart TB
  api["Lambda api"]
  emailin["Lambda email-in"]
  sched["Lambda scheduler<br/>alias live"]
  we["Lambda worker-events<br/>512 MB, 120 s, reserved 42"]
  wj["Lambda worker-jobs<br/>1536 MB, 900 s, reserved 5"]
  migrate["Lambda migrate<br/>direct invoke from pipeline"]
  render["Lambda reports renderer<br/>container image + Chromium<br/>reportsRenderer=lambda-container"]

  pg[("Postgres<br/>outbox, change_log, jobs")]

  subgraph sqs["SQS queues dq-stage-name + DLQ"]
    qe["events-webhooks, events-notifications,<br/>events-rules, events-sla, events-index,<br/>events-rollups, events-sync, events-config ..."]
    qn["notify-email, notify-slack,<br/>notify-teams, notify-push"]
    qj["jobs-import, jobs-export, jobs-reports,<br/>jobs-bulk, jobs-translate, jobs-index,<br/>jobs-maintenance"]
  end

  eb["EventBridge Scheduler<br/>group dq-stage<br/>tick-1m, 5m, 15m, 1h, daily, weekly"]

  subgraph s3["S3 buckets, SSE-KMS, RETAIN"]
    bfiles[("files<br/>presigned POST")]
    bexp[("exports<br/>expire 14 d")]
    bmail[("mail<br/>SES raw/")]
    baudit[("audit<br/>Object Lock")]
  end

  ses["Amazon SES<br/>send + receipt rule"]
  kms["KMS keys<br/>data, audit, app"]
  ssm["SSM Parameter Store<br/>/draqen/stage/*"]

  api -->|"tx: outbox row"| pg
  pg -->|"relay: kick + tick-outbox"| qe
  qe --> we
  qn --> we
  qj --> wj
  api --> qj
  eb --> sched
  sched --> pg
  sched --> qj
  ses -->|"inbound raw"| bmail
  ses -->|"receipt action"| emailin
  emailin --> pg
  we -->|"send"| ses
  api -->|"presign"| bfiles
  wj --> bexp
  wj -->|"anchors only"| baudit
  wj --> render
  kms -.-> s3
  ssm -.-> api
  ssm -.-> we
  migrate --> pg
```

## 3. Database access modes (`dbAccess`)

The code differs only in DSN and pool settings. Migrations always use a direct connection.

```mermaid
flowchart LR
  subgraph fn["Lambda functions"]
    f1["api + authorizer (+ collab, push when enabled)<br/>role draqen_app, RLS enforced"]
    f2["worker-events / worker-jobs / scheduler<br/>role draqen_system, draqen_rollup"]
    f3["migrate<br/>role draqen_owner"]
  end

  subgraph rds["dbAccess = rds"]
    r1[("RDS Postgres 16<br/>t4g.small, private subnet")]
  end

  subgraph proxy["dbAccess = rds-proxy"]
    px["RDS Proxy endpoint"] --> r2[("RDS Postgres 16")]
  end

  subgraph neon["dbAccess = neon (dev, staging, optional prod)"]
    np["Neon pooled endpoint<br/>pgbouncer, transaction mode"] --> n1[("Neon Postgres<br/>branch per PR")]
  end

  f1 -->|"pool 1-2 per instance"| r1
  f2 --> r1
  f1 -.-> px
  f1 -.-> np
  f3 -->|"direct DSN"| r1
  f3 -.->|"direct DSN"| n1
```

Neon mode attaches no VPC (no NAT cost). Prod `rds` mode uses a VPC with a NAT instance and an S3 gateway endpoint.

## 4. Multi-region and disaster recovery

```mermaid
flowchart TB
  dns["Route 53<br/>failover records origin.domain and ws.domain, TTL 60 s"]
  cf["CloudFront us-east-1<br/>origin group: primary API, then DR API<br/>S3 site origin group"]

  subgraph prim["Primary us-west-2 (active)"]
    pc["compute, messaging, mail stacks<br/>scheduler ENABLED"]
    pdb[("RDS primary<br/>PITR 7 d")]
    pbk[("S3 files, exports, mail, audit")]
    pkms["KMS multi-Region primary keys"]
  end

  subgraph sec["Secondary us-east-1 (pilot light)"]
    sc["dq-stage-dr-region stacks<br/>same code, no traffic<br/>scheduler DISABLED, queues empty"]
    sdb[("Cross-region backup copy<br/>optional haReplica read replica")]
    sbk[("S3 replicas, CRR")]
    skms["KMS replica keys"]
  end

  dns --> cf
  cf -->|"normal"| pc
  cf -.->|"failover on 5xx"| sc
  pdb -->|"automated backup replication<br/>RPO under 5 min"| sdb
  pbk -->|"S3 replication<br/>audit keeps Object Lock"| sbk
  pkms -.-> skms
  pc --> pdb
  sc -.-> sdb
```

| Setting | Values |
|---|---|
| `failover` | `manual` (default, RTO under 4 h) or `auto` (needs `haReplica`, health-checked promotion, fencing, 24 h cooldown) |
| `dbEngine` | `rds` now; `aurora-global` reserved |
| DR deploy | second pipeline stage `dq deploy prod-dr` after prod succeeds |

## 5. CDK stacks and order

```mermaid
flowchart LR
  security["security<br/>KMS, SSM tree, alarm topic,<br/>permission boundary, CI role"]
  network["network (optional)<br/>VPC, NAT instance, endpoints"]
  data["data<br/>RDS, proxy or Neon params"]
  storage["storage<br/>files, exports, mail, audit, site"]
  messaging["messaging<br/>22 queues + DLQs, schedules"]
  migrate["migrate<br/>Lambda migrate"]
  compute["compute<br/>Lambdas, aliases, CodeDeploy,<br/>HTTP API; WebSocket APIs, collab, push, stream,<br/>ALB and Fargate only when features.* are on"]
  mail["mail<br/>SES identity, receipt rules"]
  edge["edge (us-east-1)<br/>ACM, CloudFront, WAF, DNS"]
  obs["observability<br/>alarms, dashboard, budgets"]

  security --> network --> data --> migrate
  security --> storage
  security --> messaging
  data --> compute
  messaging --> compute
  storage --> compute
  storage --> mail
  compute --> mail
  compute --> edge --> obs
```

## 6. On-prem and self-host variant (docker compose)

Same binary and image. The Postgres `jobs` table replaces SQS, a ticker with advisory-lock leader election replaces EventBridge, in-process SSE replaces WebSocket push, MinIO replaces S3. The `collab` service is optional (compose profile `collab`, off by default).

```mermaid
flowchart LR
  user["Browser"]
  subgraph compose["docker compose project draqen"]
    proxy["ui-proxy<br/>Caddy + draqen-ui static bundle"]
    server["server<br/>cmd/server, same router as api Lambda"]
    worker["worker --role=events,jobs<br/>poll jobs table, in-process ticker"]
    collabc["collab (compose profile collab, off by default)<br/>document WebSocket"]
    migrate["migrate (one shot)<br/>migrate up"]
    pg[("postgres<br/>pgvector pg16")]
    minio[("minio<br/>files, exports, mail, audit lock")]
    init["minio-init (one shot)"]
  end
  smtp["SMTP / IMAP relay<br/>instead of SES"]

  user --> proxy
  proxy -->|"/v1"| server
  proxy -.-> collabc
  server --> pg
  worker --> pg
  collabc --> pg
  migrate --> pg
  server --> minio
  worker --> minio
  init --> minio
  worker --> smtp
```

## Legend

| Shape | Meaning |
|---|---|
| Cylinder | Data store (database or bucket) |
| Solid arrow | Synchronous call or event delivery |
| Dotted arrow | Optional, failover or low-volume path |
| Subgraph | Stack, region or runtime boundary |

Function sizes and reserved concurrency are from F27 6.5 (`worker-events` reserved 42 equals the sum of its SQS `maxConcurrency`). No WAF attaches to the HTTP API directly; WAF sits on CloudFront and the origin is protected by the `X-Origin-Verify` secret header.

## 7. Conditional resources (CDK context, Nov 19)
| Resource | Exists when | Default |
|---|---|---|
| API Gateway WebSocket API `collab`, route group `$connect`, `$disconnect`, `sync`, `update`, `awareness`, `ping`, `$default`, domain `collab.<domain>`, Lambda `collab` | `features.collab=apigw` | absent |
| ECS cluster, Fargate service `collab-server`, ALB with WebSocket target group | `features.collab=container` | absent |
| API Gateway WebSocket API `push`, Lambda `push`, fan-out hook in `worker-events`, domain `push.<domain>` | `features.push=ws` | absent |
| Lambda `stream` + Function URL (response streaming) | `features.push=sse` | absent |
| RDS Proxy | `dbAccess=rds-proxy` | absent |
| NAT instance, VPC | `networkMode=vpc-nat-instance` (not with `none`) | on only for prod RDS |
| WAF web ACL, KMS customer keys | `waf=true`, `kmsMode=cmk` | prod only |
| Provisioned concurrency, cross-region replication, read replica, Aurora Global | `provisionedConcurrency>0`, `secondaryRegions`, `haReplica`, `dbEngine` | absent |
Standing costs and the default-off checklist: F27 sections 6.12 and 6.13. The collab and push transports never share an API, route or Lambda.

## 8. Many companies on one deployment (pointer, Nov 20)
Everything in sections 1 to 7 is **shared** by all companies of a deployment (CloudFront, WAF, API Gateway, Lambda functions, SQS, Scheduler, S3 buckets). Only the database placement differs per company (`pooled`, `schema`, `silo`), together with per-company KMS data key, S3 prefix, limits and ring. The request path adds `TenantResolver` -> placement -> `db.Router` before the pool; the DB connection budget of F27 10.3 becomes one row set per database. Decision: `adr/013-multi-company-tenancy-tiers.md`; guide: `multi-company-deployment.md`; diagrams: `A11-multi-company-deployment.md`; lifecycle flows: `flows/FL16-company-lifecycle.md`.
