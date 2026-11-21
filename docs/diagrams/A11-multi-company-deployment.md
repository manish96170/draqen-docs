# A11 Multi-company deployment

Many companies (workspaces) on **one** deployment: shared compute, API, queues, schedulers and buckets; the database placement is chosen per company (pooled, schema, silo). Sources: `adr/013-multi-company-tenancy-tiers.md`, `multi-company-deployment.md`, `features/F00` section 16, `features/F25` section 16, `data-model/06` section 30, `data-model/01` (3.1, 3.11, 3.28, 4.4, P1, P3, P4), A02, A06, A10.

## 1. Hierarchy: from instance superadmin to customers and guests

```mermaid
flowchart TB
  sa["L0 Instance superadmin<br/>instance_admins tier superadmin<br/>instance realm, MFA, ban, plans, licences, operators"]
  op["L1 Deployment operators<br/>instance_admins tier operator<br/>atoms and scope by ring, company or database"]
  subgraph deploy["One deployment"]
    direction TB
    c1["Company A = workspace<br/>placement: pooled"]
    c2["Company B = workspace<br/>placement: schema"]
    c3["Company C = workspace<br/>placement: silo"]
  end
  own["L3 Company Owner and Admin<br/>billing, security policy, roles, support access consent"]
  emp["L4 Employees, member type internal<br/>Developer, Developer lead, QA, Product manager,<br/>Support agent, Support lead, Viewer, custom roles"]
  cust["L5 Customers, member type customer<br/>Customer admin, Customer user"]
  gst["L5 Guests, member type guest<br/>shared issues only"]
  sa --> op
  sa -->|"creates, bans, assigns plan"| deploy
  op -->|"provision, move, limits, fleet<br/>no content access"| deploy
  c1 --> own
  own --> emp
  own --> cust
  own --> gst
  op -.->|"only with audited, expiring,<br/>consent-based support grant"| emp
```

**Reading guide.** Solid arrows are authority; the dotted arrow is the only way an operator or superadmin can ever see company content: a support access grant (diagnostics, read or write) approved by the company Owner, with expiry and audit in both logs. Cross-company mode (organisations inside one workspace) is not a level here; it exists inside one company for MSP/partner scenarios (01 3.11).

## 2. Request flow: tenant resolution, placement lookup, pool, database

```mermaid
sequenceDiagram
  autonumber
  participant U as Client
  participant E as CloudFront and WAF
  participant Z as Authorizer
  participant A as api Lambda
  participant R as TenantResolver
  participant CP as Control plane
  participant G as Admission gate
  participant P as PoolSet and Router
  participant D as Data database
  U->>E: request with bearer token and X-Draqen-Workspace
  E->>E: rate rules by IP and workspace header
  E->>Z: forward
  Z->>CP: realm lookup in tenant_realm_index, cached
  Z->>R: resolve workspace id from header or token
  R-->>Z: placement id, epoch, tier, ring
  Z-->>A: allow with workspace id and epoch in context
  A->>R: Resolve workspace, in-process cache
  R->>CP: refetch on TTL expiry or epoch mismatch
  CP-->>R: placement row and limits
  A->>G: Enter company limits, kill switches, concurrency
  G-->>A: release handle or tenant_busy 429
  A->>P: For placement
  P-->>A: pool of database_ref, LRU and caps applied
  A->>D: BEGIN then app.set_context with workspace id and epoch
  D->>D: assert_fence workspace id and epoch, set GUCs, set search_path for schema tier
  alt fence rejects, stale placement
    D-->>A: DQ001 placement_stale
    A->>R: evict and resolve again
    A->>D: retry once on the new placement
  else fence ok
    D-->>A: handler SQL under FORCE RLS and visibility predicates
  end
  A-->>U: response with request id
```

## 3. Shared versus per-company resources

```mermaid
flowchart LR
  subgraph shared["Shared by every company"]
    cf["CloudFront and WAF"]
    apigw["API Gateway"]
    lam["Lambda: api, authorizer,<br/>worker-events, worker-jobs, scheduler"]
    sqs["SQS queues and DLQs"]
    sch["EventBridge Scheduler ticks"]
    s3shared["S3 files bucket<br/>prefix per company"]
    ses["SES"]
    obs["Logs and metrics<br/>tagged by company"]
    kek["Shared KEK in KMS"]
    cp[("Control plane<br/>placements, limits, indexes")]
  end
  subgraph perco["Per company, chosen at placement"]
    pl["Placement row and epoch"]
    lim["Limits, ring, kill switches"]
    dk["Data key wrapped under KEK<br/>or dedicated CMK"]
    pre["S3 prefix, or dedicated bucket for silo"]
    wh["Webhook and integration secrets<br/>encrypted with the company key"]
  end
  subgraph dbs["Databases (tier per company)"]
    pooled[("Pooled database<br/>RLS on workspace_id")]
    schema[("Schema tier<br/>schema and DB role per company")]
    silo[("Silo database<br/>own credentials, region, CMK")]
  end
  cf --> apigw --> lam
  lam --> sqs
  sch --> lam
  lam --> cp
  cp --> pl
  pl -->|"database_ref and tier"| pooled
  pl --> schema
  pl --> silo
  lam --> s3shared
  lam --> ses
  lam --> obs
  kek --> dk
  dk --> wh
  lim --> lam
  pre --> s3shared
```

## 4. Isolation layers stack

```mermaid
flowchart TB
  l1["1 Token realm<br/>issuer and audience map to exactly one company"]
  l2["2 Workspace resolution<br/>header, claim, key row must agree"]
  l3["3 Placement and fence<br/>resolver epoch checked inside set_context"]
  l4["4 Account state and status<br/>suspended, banned, read only, deleted"]
  l5["5 Authz.Can<br/>entitlements, roles, deny wins"]
  l6["6 RLS FORCE and restrictive guards<br/>no context means error"]
  l7["7 Visibility predicates<br/>L1 teams, L1b levels, L1c organisations, L2 member type, L3 permission plan"]
  l8["8 Company key<br/>envelope encryption with workspace id in context"]
  l9["9 Object storage<br/>prefix check, scoped presigned URL, optional session policy"]
  l10["10 Queues and workers<br/>attributes verified against payload and row"]
  l11["11 Caches and logs<br/>keys include workspace id, PII rules"]
  l12["12 Search and webhooks<br/>per placement indexes, per company signing"]
  l13["13 Operators<br/>no tenant grants, support grant only"]
  l1 --> l2 --> l3 --> l4 --> l5 --> l6 --> l7
  l7 --> l8
  l7 --> l9
  l7 --> l10
  l7 --> l11
  l7 --> l12
  l13 -.-> l3
```

## 5. Tenant lifecycle state machine

```mermaid
stateDiagram-v2
  [*] --> provisioning: operator creates company
  provisioning --> active: all steps verified
  provisioning --> failed: step failed
  failed --> provisioning: resume
  failed --> deleted: teardown
  active --> read_only: restore, legal hold or move prepare
  read_only --> active: released
  active --> suspended: billing, abuse, admin
  suspended --> active: unsuspend
  active --> banned: licence ban, account state
  suspended --> banned: licence ban
  banned --> active: unban
  banned --> suspended: unban to suspended
  active --> moving: move approved
  moving --> active: cut-over done or aborted
  moving --> failed: unrecoverable error
  active --> exporting: export started
  exporting --> active: export finished
  active --> pending_deletion: owner or operator requests deletion
  suspended --> pending_deletion: contract end
  pending_deletion --> active: cancelled within grace window
  pending_deletion --> deleted: grace over, purge, keys shredded
  deleted --> [*]: tombstone expires, slug released
```

Ban is the licence account state of 06 section 28 and overlays the infrastructure placement state: a banned company keeps its placement `active` or `read_only` and the authorizer gate blocks data routes; the diagram shows it as a state for readability.

## 6. Noisy-neighbour controls

```mermaid
flowchart LR
  req["Requests of company X"]
  waf["WAF aggregate rate rule<br/>by workspace header"]
  tb["Company token bucket<br/>rate, burst, cost per hour"]
  gate["Admission gate<br/>in-flight cap, share of reserved concurrency"]
  ks["Kill switches<br/>writes, webhooks, email, rules, imports, exports, AI"]
  db["Per placement limits<br/>statement timeout, role connection limit, PoolSet caps"]
  api["api Lambda"]
  relay["Relay and scheduler fan-out<br/>per placement, bounded parallelism, breaker"]
  q["Queues<br/>weighted dispatch, group key workspace id,<br/>max share per batch"]
  w["Workers<br/>per company running jobs and jobs per minute"]
  res["Shared resources keep serving other companies"]
  req --> waf --> tb --> gate --> ks --> api --> db
  api --> relay --> q --> w
  w --> db
  db --> res
  gate -.->|"429 or 503 tenant_busy with Retry-After"| req
  tb -.->|"429 with rate headers"| req
```

## 7. Move a company from pooled to silo

```mermaid
sequenceDiagram
  autonumber
  participant O as Operators, two admins
  participant M as Move orchestrator
  participant CP as Control plane
  participant S as Source database
  participant T as Target silo database
  participant C as Clients
  O->>M: request and approve move
  M->>T: provision empty database at schema head, fence state target
  M->>S: create publication with workspace row filter
  M->>T: create subscription, initial copy
  S-->>T: stream changes, company stays fully writable
  M->>M: verify counts and keyset checksums while live
  M->>S: fence read_only, writes pause
  M->>S: drain outbox of the company
  S-->>T: replication catches up to source LSN
  M->>M: final checksums
  M->>T: fence active at epoch plus one
  M->>CP: set_placement, epoch plus one, new database_ref and tier
  M->>S: fence moved
  C->>CP: next request resolves new placement, or DQ001 then resolve
  M->>T: reverse replication during soak for rollback
  M->>S: purge company rows after soak
```

## 8. Fleet migration across placements

```mermaid
flowchart TB
  plan["Plan: list placements, heads vs target head,<br/>order by ring: internal, early, standard, late"]
  gate{"Skew gate:<br/>every active placement at or above<br/>the new code min_schema?"}
  r1["Ring internal<br/>one DDL stream per database, parallel across databases"]
  v1{"Any item failed?"}
  r2["Next ring"]
  halt["Halt ring order<br/>failed placement marked failed<br/>others in the ring finish, old schema still serves"]
  fix["Fix and resume at the failed item"]
  done["Fleet head reached<br/>contract allowed after soak and code rollout"]
  plan --> gate
  gate -->|"yes"| r1
  gate -->|"no"| halt
  r1 --> v1
  v1 -->|"no"| r2 --> done
  v1 -->|"yes"| halt --> fix --> r1
```

## 9. Choosing a tier

```mermaid
flowchart TB
  start["New company"]
  q1{"Contract demands own database,<br/>data residency, own key or very large data?"}
  q2{"Needs blast radius smaller than pooled<br/>but shared server is fine?"}
  silo["silo: dedicated database, own credentials,<br/>optional region, account and CMK"]
  schema["schema: shared server, own schema and DB role<br/>(built in wave 2)"]
  pooled["pooled: shared database, RLS on workspace_id<br/>default and cheapest"]
  start --> q1
  q1 -->|"yes"| silo
  q1 -->|"no"| q2
  q2 -->|"yes"| schema
  q2 -->|"no"| pooled
  pooled -.->|"move when needs change"| silo
  schema -.-> silo
```

## Legend
| Item | Meaning |
|---|---|
| Solid arrow | Request or data flow |
| Dotted arrow | Optional, audited or feedback path |
| Cylinder | Database |
| `DQ001` | SQLSTATE raised by the placement fence |
| Ring | Deploy and migration order: internal, early, standard, late |
