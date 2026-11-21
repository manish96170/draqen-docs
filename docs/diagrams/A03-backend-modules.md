# A03 Backend modules

One Go module (`draqen-api`), one modular monolith, several deployables (ADR-002, ADR-011, F00). Modules talk through **service interfaces and events**, never through each other's repositories (`18-parallel-build-plan.md` rule 4).

## 1. Deployables built from one codebase

```mermaid
flowchart LR
  code["internal/ packages<br/>platform kit + domain modules<br/>table-driven router from OpenAPI"]

  subgraph cmd["cmd/ entry points"]
    cserver["cmd/server<br/>net/http adapter"]
    clambda["cmd/lambda<br/>API Gateway v2 / Function URL"]
    cworker["cmd/worker<br/>--role=events|jobs"]
    csched["cmd/scheduler<br/>Lambda or container ticker"]
    cdq["cmd/dq<br/>developer CLI"]
  end

  subgraph run["Runtime"]
    r1["Lambda api, authorizer, stream, collab,<br/>email-in, migrate"]
    r2["Lambda worker-events, worker-jobs"]
    r3["Lambda scheduler"]
    r4["Containers: server, worker, collab<br/>on-prem, Cloud Run, dq dev"]
  end

  code --> cserver --> r4
  code --> clambda --> r1
  code --> cworker --> r2
  cworker --> r4
  code --> csched --> r3
  code --> cdq
```

## 2. Platform kit layers (F00, `internal/platform/`)

Everything above the kit imports only the interfaces; adapters decide the runtime.

```mermaid
flowchart TB
  subgraph l5["Layer 5: domain modules"]
    mods["issues, workflow, comments, planning, sla, rules,<br/>notify, integrations, billing, ... (section 3)"]
  end

  subgraph l4["Layer 4: request pipeline (router/)"]
    pipe["table lookup, auth, tenancy, ratelimit, entitlement,<br/>idempotency, OpenAPI validation, problem+json"]
  end

  subgraph l3["Layer 3: cross-cutting services"]
    authz["authz<br/>Can, Plan, SQL, gates"]
    vis["visibility<br/>L1 teams, L1c org, L2 member type, L3 plan"]
    ent["entitlements and usage<br/>flags, ratelimit"]
    cfg["settings and config engine<br/>draft / publish, config_versions"]
    ev["events<br/>Unit, outbox, change_log, sync_id"]
  end

  subgraph l2["Layer 2: data and async"]
    db["db<br/>WithTx, set_context GUCs, modes rds/proxy/neon"]
    mig["migrate<br/>goose runner, lint"]
    queue["queue and jobs<br/>Postgres or SQS adapter"]
    sched["scheduler<br/>tick table"]
    idem["idempotency, partition"]
  end

  subgraph l1["Layer 1: primitives"]
    prim["clock, ids UUIDv7, fracindex, sqlb,<br/>reqctx, apperr, obs, tenancy"]
  end

  subgraph ad["Adapters"]
    adp["apigw, sqs, eventbridge, http, lambdaenv"]
  end

  l5 --> l4
  l5 --> l3
  l4 --> l3
  l3 --> l2
  l2 --> l1
  l2 --> ad
  authz --> vis
```

## 3. Module map and ownership by feature

Backend sessions own `internal/<module>/` and `db/migrations/<module>/`. Names are the package roots from the feature docs.

```mermaid
flowchart TB
  kit["platform kit (F00)<br/>authz, db, events, queue, entitlements, settings, router"]

  subgraph s1["Identity and access"]
    auth["auth<br/>F01 realms, sessions, JWKS, SAML, bootstrap superadmin"]
    ident["identity<br/>F02 members, roles, groups, shares, org grants"]
    config["config<br/>F03 workspace, teams, blueprints, branding"]
  end

  subgraph s2["Issues and work"]
    issues["issues<br/>F04 issue core, keys, relations"]
    idetail["issuedetail, comments, richtext, timelog<br/>F05"]
    workflow["workflow, fields, fieldcfg<br/>F06 statuses, transitions, gates"]
    search["filter, views, search<br/>F07"]
    iviews["issueviews, sortkey, triage, navigation<br/>F08 F09"]
    planning["planning, cycles, releases<br/>F10 F11"]
  end

  subgraph s3["Content and desk"]
    docs["docs, collab<br/>F12 Yjs documents"]
    kb["kb<br/>F13 knowledge base"]
    customers["customers<br/>F14"]
    sla["sla<br/>F15 calendars, timers"]
    desk["desk, email<br/>F16 support desk, inbound mail"]
  end

  subgraph s4["Events, automation, integrations"]
    notify["notify, realtime, syncapi<br/>F17 inbox, push, delta"]
    rules["rules<br/>F18 engine, loop guard"]
    hooks["webhooks, apikeys, oauth, ratelimit<br/>F19"]
    integ["integrations<br/>F20 git, slack, teams"]
    data["importer, syncer, exporter<br/>F21"]
  end

  subgraph s5["Governance, insight, platform"]
    audit["audit, security, retention<br/>F22 levels, hash chain"]
    analytics["analytics, dashboards<br/>F23"]
    transl["translation<br/>F24 glossary"]
    billing["entitlements, usage, billing, licensing, instance<br/>F25"]
    shell["shell<br/>F26 server side of UI shell"]
    ops["version, tick, cost, health<br/>F27"]
    mcp["mcp, devplatform<br/>F28"]
  end

  s1 --> kit
  s2 --> kit
  s3 --> kit
  s4 --> kit
  s5 --> kit
```

## 4. Key service-interface dependencies

Simplified: only the edges other modules must code against. Every edge is a Go service interface merged ahead of the implementation (ready-unit rule).

```mermaid
flowchart LR
  issues["issues"]
  workflow["workflow<br/>gates registry"]
  fields["fields and fieldcfg"]
  comments["comments"]
  richtext["richtext<br/>JSON to text and markdown"]
  authz["authz.Can / Plan"]
  identity["identity<br/>roles, assignments"]
  config["config<br/>settings, teams"]
  customers["customers"]
  sla["sla"]
  rules["rules"]
  notify["notify"]
  search["search and filter"]
  planning["planning"]
  entitl["entitlements"]
  security["security<br/>levels, level_visible"]

  issues -->|"gate check in tx"| workflow
  issues --> fields
  issues --> security
  issues --> entitl
  comments --> richtext
  comments --> issues
  issues --> authz
  comments --> authz
  authz --> identity
  authz --> security
  authz --> config
  customers --> authz
  sla -->|"state, events"| issues
  sla --> customers
  rules --> issues
  rules --> comments
  notify --> identity
  search --> authz
  planning --> issues
```

Events are the other seam: modules publish to `outbox` and consume from queues (`events-rules`, `events-sla`, `events-notifications`, ...). See A07.

## 5. Request pipeline inside `api`

```mermaid
flowchart LR
  a["Lookup route<br/>radix tree from routes_gen"] --> b["Authenticate<br/>JWT realm, API key, OAuth"]
  b --> c["Tenancy.Resolve<br/>X-Draqen-Workspace, membership"]
  c --> d["Account state gate<br/>banned scope check"]
  d --> e["Limiter.Admit<br/>cost units"]
  e --> f["Entitlement check<br/>route.Entitlement"]
  f --> g["Idempotency.Begin<br/>Idempotency-Key"]
  g --> h["Validate vs OpenAPI"]
  h --> i["Handler<br/>authz.Require, db.WithTx, events.Unit"]
  i --> j["Settle limiter,<br/>write headers, flush usage"]
```

## Legend

| Shape | Meaning |
|---|---|
| Rectangle in a subgraph | Go package group, named as in the feature doc |
| Arrow `A --> B` | A depends on the interface of B |
| Layer stack (section 2) | Upper layers import lower layers only |

Rules: handler files are at most ~80 lines, shared files ~150 (lint `smallfiles`); `*pgxpool.Pool` is never exposed outside `platform/db`; handlers own the transaction (`db.WithTx`) and external calls go through `tx.OnCommit` or the outbox.
