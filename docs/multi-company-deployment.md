# Multi-company deployment: many companies on one deployment

Status: **Proposed** (Nov 20). Decision record: `adr/013-multi-company-tenancy-tiers.md`. Diagrams: `diagrams/A11-multi-company-deployment.md`. Lifecycle flows: `diagrams/flows/FL16-company-lifecycle.md`. Implementation: `features/F00-platform-kit.md` section 16 (mechanism) and `features/F25-billing-plans-instance-admin.md` section 16 (console and lifecycle). Tables: `data-model/06-automation-integrations-platform.md` section 30. Atoms and events: `catalogs/addenda/Z6-permissions.md`, `Z6-events.md`.

Claims that were not checked against provider documentation or a spike are marked **(unverified)**; section 15 lists them.

## 0. Summary (one page)
| Question | Answer |
|---|---|
| What is a "company"? | A **workspace** (`company = workspace`). Cross-company mode (organisations inside one workspace) is only for MSP/partner cases. |
| What is shared? | CloudFront/WAF, API Gateway, Lambda functions (`api`, `worker-*`, `scheduler`, `authorizer`, ...) or containers, SQS queues, EventBridge Scheduler, S3 buckets, SES, observability stack. |
| What can differ per company? | The **database placement**: tier `pooled` (shared DB, RLS), `schema` (shared server, own schema and DB role), `silo` (own database/instance, optionally other region/account, own KMS key). Also: KMS key, S3 prefix (or bucket for silo), limits, ring, feature flags. |
| How does one code path serve all tiers? | `TenantResolver` -> `Placement` (cached, epoch-fenced) -> `db.Router` (pool per database, LRU, capped) -> `WithTx` sets `app.set_context(...)` (+ `search_path`/role for `schema`). Every tenant table keeps `workspace_id` + FORCE RLS in every tier. |
| How is the isolation proven? | Layers (section 7) plus a negative test suite (section 7.1): cross-tenant IDOR matrix, confused deputy via shared workers, cache poisoning, SQL injection blast radius, noisy neighbour, restore cross-contamination. |
| Who can see company data? | Company members according to roles. **Not** the instance superadmin and **not** deployment operators, except through an audited, expiring, consent-based **support access grant** (section 4.4). |
| Default for a new company | `pooled`, ring `standard`, shared KEK + per-company data key, `limits` from its plan. Operator can place a company in another tier at creation or later (move, section 9.2). |

## 1. Hierarchy and vocabulary

### 1.1 Levels

**Batch 27 (Nov 24 2026; the deferrals are an owner decision, the tier wording is a proposal awaiting owner):** (1) there is **no Company layer above workspaces** and no new permission scope: company = workspace stays. A `companies` grouping of workspaces for billing and SSO only is a recorded later option (about 4 to 5 units: `companies` table, nullable `workspaces.company_id`, one invoice and seat pool view, "copy my realm"), never a permission or data scope. (2) **Deferred, tagged later / after the first release:** cross-company mode (organisations, `organization_grants`, layer L1c), the operator tier (L1 below, `instance_operator_scopes`), access reviews, and the role scopes `issue_type` and `label`. Launch ships the superadmin (L0) only, the four role scopes `workspace`, `team`, `project`, `customer`, and four visibility layers. (3) Project roles are *Project lead* and *Project member* through the existing `role_assignments` engine (F10-U42). (4) **One company with two products = one workspace with two top-level teams**; use two workspaces only when you need separate admins, SSO, billing or isolation. (5) **Seats (owner-approved Nov 24): a user in two workspaces counts as one seat in each workspace**; SSO is configured per workspace, and there is no cross-workspace notification, search or project.
| # | Level | What it is in the data model | Realm / how it signs in |
|---|---|---|---|
| L0 | **Instance superadmin** | `instance_admins` row, new column `tier='superadmin'` (request to 01); bootstrap admin (01 P3) is the first | `instance_auth_realms`, audience `draqen-instance`, MFA mandatory, 8 h session |
| L1 | **Deployment operator / admin** | `instance_admins` row with `tier='operator'` plus `instance_operator_scopes` (atom subset, optional company/ring scope; 06 section 30) | same instance realm |
| L2 | **Company** | `workspaces` row (placement in `control.tenant_placements`), `workspaces.mode='single_company'` | n/a |
| L3 | **Company owner / admin** | workspace roles Owner, Admin (`workspace_members`, `role_assignments`) | company realm(s) (`auth_realms` per workspace) |
| L4 | **Employees** (member type `internal`) | roles Developer, Developer lead, QA, Product manager, Support agent, Support lead, Viewer (+ custom roles) | company realm |
| L5 | **Customers and guests** | member types `customer` (roles Customer admin, Customer user) and `guest` (role Guest, share levels) | company realm; customers may use magic link |

An instance user can also be an ordinary member of a company (separate session, 01 3.28); that does not give instance powers inside the company and does not give company data to the instance session.

### 1.2 Who can see and do what (explicit)
Legend: **Y** yes by role; **M** metadata only (names, counts, status, sizes, no content); **G** only with an active support access grant (4.4), within its scope; **-** never.

| Information or action | Superadmin L0 | Operator L1 (scoped) | Company Owner | Company Admin | Employee (per role) | Customer admin | Customer user / guest |
|---|---|---|---|---|---|---|---|
| Issues, comments, files, documents of the company | - (G) | - (G) | Y | Y | Y by role, visibility predicates L1/L1b/L2/L3 | own organisation's shared items only | items shared with them, external comments only |
| Member list and emails | M (owner email only) | M (owner email only) | Y | Y | Y by role | own organisation | -|
| Roles, security policy, realms (config) | - | - | Y | Y (not owner transfer) | read if `role.read` | - | - |
| Secrets, API keys, tokens, webhook secrets, KMS data key | - (never shown to anyone after creation) | - | - (shown once at creation) | - | - | - | - |
| Plan, entitlements, usage, seats | Y | Y if scope + atom | read (`billing.read` Owner; `plan.usage.read` Admin) | `plan.usage.read` | - | - | - |
| Company audit log | M via `instance_audit_log` mirror of operator actions only | M (same) | Y (`audit.read`) | Y if granted | - | - | - |
| Placement facts (tier, region, DB engine, version, migration state) | Y | Y | read: tier and region (`workspace.placement.read`) | read: tier and region | - | - | - |
| Create/suspend/ban company, set plan | Y | create/suspend if scope + atom; ban and plan: superadmin only | - | - | - | - | - |
| Move company between tiers, fleet migrations | Y | Y if atom `instance.tenant.move` | - (can request) | - | - | - | - |
| Export of all company data | G + Owner approval | G + Owner approval | Y (`export.workspace`) | Y if granted | - | - | - |
| Delete the company | Y (after owner request and retention) | request only | Y (request, `workspace.delete`) | - | - | - | - |
| Grant support access | - | - | Y (`workspace.support_access.manage`) | Y if granted | - | - | - |
| Instance configuration, licences, vouchers, instance users | Y | read only (atoms) | - | - | - | - | - |

Hard rules: (1) the DB role used by the instance console (`draqen_instance`) has no grant on any tenant business table in any placement; control-plane tables carry metadata only (01 3.28 barred-from-tenant-data rules are unchanged and are extended to every placement). (2) A support grant gives a **support session** (section 4.4), never a copy of a member's identity. (3) Operator actions that target a company are written twice: `instance_audit_log` and the company's `audit_log` (visible to company admins as "Draqen operator").

### 1.3 Company-level admin delegation
- **Owner** (at least one, last-owner protection) holds everything including `workspace.owner.transfer`, `workspace.delete`, `billing.*`, `workspace.support_access.manage`.
- **Admin** holds all configuration except those four families (01 5.3).
- Delegation without full Admin: custom roles composed of narrower atoms (`member.invite`, `role.manage`, `security_policy.manage`, `integration.*.manage`, `workspace.support_access.manage`), team-scoped assignments (team owner, Developer lead approvals are team-scoped by default, 01 1.2 #9), and `customer_admin_policy` for customer organisations.
- **No privilege escalation**: a member may create or edit a role or assignment only up to atoms they themselves hold at that scope (`member.role.assign` plus `member.admin.manage`/`member.owner.manage` gates). **(unverified: confirm the exact gate wording in 01 4.2 and F02 during F02 review; the rule is required by this design.)**
- Time-boxed delegation: `elevations` (approval always required, 01 D-perm-11) and `role_assignments.expires_at`.

## 2. Company per workspace versus cross-company mode
| Criterion | Company = workspace (default) | Cross-company mode (organisations in one workspace) |
|---|---|---|
| Data separation | Strongest: separate workspace id, placement, KMS key, S3 prefix, limits, optional separate DB | One workspace; separation by team scope L1 and organisation layer L1c; shared roles snapshot, shared audit, one DB |
| Separate SSO, security policy, branding, roles per company | Yes (per workspace) | One policy; per-organisation realms are not separate |
| Per-company limits, billing, ban, export, delete, restore | Yes | No (all organisations share one workspace's plan and lifecycle) |
| Can companies collaborate on items? | Not at all (no cross-tenant sharing; guests can be invited to another company by email, as a separate membership) | Yes: `organization_grants` (view/comment), shared teams |
| Plan gate | none (hosted: operator creates companies) | Enterprise `cross_company` and instance setting `cross_company_workspaces` |
| Blast radius of a bug in authz | One company | All organisations of the workspace |
| Use it for | Every normal customer company, resellers' customers, subsidiaries that must be separate | **MSP/partner**: one operator running service desk for many client companies who must see parts of each other's work; joint ventures sharing a project |

**Recommendation.** Default **company = workspace**. Use cross-company mode only when the product requirement is *selective sharing between companies inside one tracker*. If the requirement is merely "one vendor, many customers, no sharing", it is multi-company deployment (this guide), not cross-company mode. A workspace in `cross_company` mode is still **one** company for placement, limits, ban and restore. Both modes can coexist: an MSP workspace (cross-company) is just another company on the deployment.

## 3. Tenancy tiers and placement model

### 3.1 Tier definitions
| | `pooled` (default) | `schema` (bridge) | `silo` |
|---|---|---|---|
| Physical | shared database `primary` (or any pooled database `database_ref`) | shared database, schema `t_<12 hex of workspace_id>` | dedicated database `database_ref` (own RDS instance/cluster or Neon project; any region/account) |
| Row security | RLS `FORCE` on `workspace_id` | RLS kept + schema + role | RLS kept + separate credentials |
| DB role used by the app | `draqen_app` | login `draqen_app`, `SET LOCAL ROLE t_<id>` inside the transaction (role owns only its schema) | `draqen_app` of that database (own credentials) |
| `search_path` | `public` | `t_<id>, public` (transaction-local via `set_config('search_path', ..., true)`) | `public` |
| Shared tables in same DB | all | extension and instance tables in `public` only | none other than its own |
| Backups / PITR | whole database; one-company restore is logical (10.6) | same as pooled; one-schema restore via `pg_dump -n` from side instance | per database PITR; whole-instance restore equals one company |
| Storage encryption key | shared | shared | dedicated CMK (optional) |
| Move cost in | provisioning is a row insert | `CREATE SCHEMA` + migrations (seconds) | provision infra (minutes, IaC) |
| Typical size | up to roughly 10k users and 1M issues per company (the sizing of 00-conventions), many companies per DB | mid companies, at most `maxSchemasPerDatabase` (default 200, **unverified**: catalogue growth and DDL time) | large, regulated, data-residency, "own database" contracts |
| Plan gate (entitlement) | included | `tenancy.schema` (Enterprise) | `tenancy.silo` (Enterprise), `tenancy.region_choice`, `tenancy.dedicated_kms` |
| Who can choose | operator at creation/move; company can *request* | same | same |

The tier is **never** self-serve: workspace creation is already superadmin-only (HANDOFF section 4); placement is an operator decision recorded in `control.tenant_placements`.

### 3.2 Control plane and data plane
```
control plane (schema `control`, role draqen_control)        data planes (one or many databases)
  tenant_databases      what databases exist                   database `primary`  : many pooled companies (+ control schema by default)
  tenant_placements     workspace -> database_ref, tier,       database `pool-2`   : more pooled companies when primary is full
                        schema, region, epoch, status, ring    database `silo-acme`: one company
  tenant_limits         per company caps                      each data DB: `app.tenant_fence` (workspace_id, epoch, state)
  tenant_realm_index    (issuer, audience) -> workspace        each data DB: the complete tenant schema (01..06) incl. users projection
  tenant_member_index   user -> workspaces (switcher, login)
  tenant_summary / tenant_usage_rollup   what the console reads
  fleet_migration_*     schema versions per placement
```
Default deployment (`tenancy.mode=single_db`): control plane and `primary` data plane are the same database; nothing else exists; code paths are identical (resolver returns `primary`). Larger deployments set `controlDatabase` to a separate small database (D-MC-3).

### 3.3 What is global and where it lives
| Global thing today | In multi-DB mode |
|---|---|
| `workspaces.slug` uniqueness, resolve workspace by slug | `control.tenant_placements.slug` unique; slug reserved at provisioning before the workspace row is created |
| `auth.resolve_realm(iss, aud, hint)` | first `control.tenant_realm_index` (cached) to find candidate workspaces, then the placement's own `auth.resolve_realm` for the realm row; index maintained by realm create/update/delete (event `realm.updated`) |
| `users`, `auth_identities`, `local_credentials` (global) | canonical rows live in the **identity home** (the primary database). Each other placement holds a **projection** `users` row (same UUID, display name, email, avatar, kind, status) for members of that company, plus `auth_identities` only for realms of that company. `user.profile_updated`/`user.disabled` fan out to the placements listed in `tenant_member_index` (consumer `identity.project_user`). GDPR erasure of a user fans out the same way (job `tenant.user_erase`). (D-MC-7, request to 01.) |
| Workspace switcher (`GET /v1/me` lists my workspaces) | `control.tenant_member_index` (user_id, workspace_id, status), written by membership events; the switcher reads names from `tenant_summary` |
| `organizations` (instance-level) | stays in the placement of the workspace that owns it (cross-company mode only) |
| `plans`, `feature_registry`, `plan_entitlements`, languages, built-in blueprints (instance tables) | replicated by migration seeds to every data DB (they are code-owned seeds; same version as code). Instance console edits go through `instance.*` functions that write the control copy and fan a version bump to placements (F25 section 16) |
| `workspace_plans`, `usage_counters`, entitlements overrides | tenant tables in the company's placement (RLS-STD). Console writes through audited functions on that placement (system role) |
| `instance_config`, `instance_admins`, `instance_audit_log`, vouchers | control plane (primary), never copied to tenant DBs except public config via `instance_config_public` seed refreshed on change |

### 3.4 Tenant lifecycle states (summary; diagram A11 section 5)
`provisioning -> active -> (read_only | suspended) -> active`, `active -> moving -> active`, `active -> exporting -> active`, `active -> pending_deletion -> deleted`, `failed` (provisioning/move failed, resumable). **Ban** is the licence account state (06 section 28, `workspace_account_state`) and overlays `active`/`suspended`; it is enforced by the same authorizer gate. The placement status is the *infrastructure* state; `workspaces.status` is the *product* state and they are kept consistent by the lifecycle orchestrator (F25 section 16).

## 4. One code path: resolution, fences, pools

### 4.1 Request path
1. **Edge**: CloudFront + WAF (rate rule by IP; rate rule aggregated by header `X-Draqen-Workspace` as a coarse outer fence, **unverified** custom aggregation keys).
2. **Authorizer** (shared Lambda): verify token (JWKS cache), resolve realm through `tenant_realm_index`, determine workspace (header, token claim, API key row), call `TenantResolver.ByID/BySlug`. Result in the authorizer context: `workspace_id`, `placement_epoch`, `tier`, `ring`. Unknown or `deleted` workspace: 401/404 with the same shape as a wrong slug (no existence oracle).
3. **`api` Lambda**: `Resolve` again (in-process cache), compare epoch with the authorizer's (mismatch: re-resolve; still mismatch: 503 `placement_changing`, `Retry-After: 2`), check `status` (suspended/read_only/moving/pending_deletion rules, 4.5), admission (limits, concurrency, 8.1), then `db.Router.For(placement)` returns the pool.
4. **`WithTx`**: first statement `SELECT app.set_context(ws, user, member_type, actor_type, view_as, is_admin, placement_epoch)`. The function (a) validates inputs as today, (b) calls `app.assert_fence(ws, epoch)` which raises SQLSTATE `DQ001 placement_stale` unless `tenant_fence(workspace_id, epoch)` is `active` (or `read_only` for read-only transactions), (c) sets GUCs and, for `schema` tier, `search_path` and `SET LOCAL ROLE`. A `DQ001` error invalidates the cache entry and retries the transaction once on the new placement.
5. Handler SQL runs with RLS, predicates (L1..L3) as today. The placement can change between steps 3 and 4 only inside the move cut-over window; the fence turns that race into a retry, never into a wrong-database read or write.

### 4.2 Go surface (frozen by F00 unit U42; code in F00 section 16)
- `tenancy.Resolver` (`Resolve`, `BySlug`, `Invalidate`, `Epoch`) with a TTL cache (default 30 s, jitter), singleflight, negative cache 5 s, **fail-static**: if the control plane is down, cached active placements keep serving up to `staleIfError` (default 10 min); unknown tenants fail closed.
- `db.Router` (`For(ctx, Placement, Role) (DB, error)`, `Stats`, `Evict`), `db.PoolSet` (section 5), `db.Config` gains `Placement` fields instead of a single DSN; `DB_MODE` stays per placement (`rds`, `rds-proxy`, `neon` per `tenant_databases.access_mode`), so a deployment can mix modes (a pooled RDS primary, a Neon silo).
- `tenantkms.Provider` (data key per company, encryption context), `tenantcache.Key` (cache key helper), `admission.Gate`, `fleet.Runner`, `tenantctx` (lint support).

### 4.3 Placement cache and invalidation
| Event | Effect |
|---|---|
| TTL expiry (30 s) | refetch from control plane |
| `tenant.placement_changed` (outbox -> SQS fan-out consumer `events-config`) | accelerator: instances that receive it evict (not all will) |
| `DQ001 placement_stale` from the fence | immediate evict + one retry (authoritative) |
| Resolver `Epoch` carried in queue message attributes | consumer compares with its resolved epoch; mismatch re-resolves before work |
Correctness depends only on the fence, not on the cache. Moves set `epoch` strictly increasing; the old database fence goes to `moved` and rejects every new transaction for that company.

### 4.4 Support access (how operators or the superadmin may ever touch company data)
1. **Default: none.** `draqen_instance` has no grants on tenant data; no impersonation.
2. A **support access grant** (`support_access_grants`, tenant table, 06 section 30) is created by (a) a company Owner/Admin with `workspace.support_access.manage` (consent implicit), or (b) an operator with `instance.tenant.support_access.request` who files a request with reason and ticket reference; it becomes active only after the company's Owner approves (`consent_state='approved'`), unless the company contract sets `support_access_policy='operator_emergency'` (off by default) in which case a second instance admin must co-approve and all Owners are notified at once.
3. Fields: `access_level` in `diagnostics` (config, logs, counters, no content), `read` (content read-only), `write`; `expires_at` (default 4 h, max 72 h, hard max 8 h for `write`); `scope` (whole company or teams); `customer_consent` boolean (true when approved by Owner); `ticket_ref`; revoke at any time by the Owner or by superadmin.
4. While active, the operator uses a **support session**: instance realm token + grant id; the API sets `app.actor_type='support'`, role template `support_access` (atoms limited by `access_level`), `app.user_id` = the operator's `users.id`; every request is audited in the company `audit_log` (visible to admins) and in `instance_audit_log`, security level; exports and secrets reveal stay denied. Customers and guests can never be accessed by `write`; their PII stays masked at `diagnostics`.
5. Expiry is evaluated at use and by a sweeper (`support_access.expire`), emits `support_access.expired`. Every use samples an audit row per 5 minutes plus every write.

### 4.5 What each placement status does to requests
| `tenant_placements.status` | Reads | Writes | Jobs and relay | Notes |
|---|---|---|---|---|
| `provisioning` | 404 (tenant not announced) | no | no | resolver hides it |
| `active` | yes | yes | yes | |
| `read_only` | yes | 503 `tenant_read_only` | paused except export | used during moves, restore, legal hold |
| `suspended` | owner billing paths only | no | paused (rules pause_reason `workspace_suspended`) | maps to `workspaces.status='suspended'` |
| `moving` | yes (source) | blocked for at most the cut-over window | outbox drains to completion before cut-over | write pause visible to users as a banner |
| `exporting` | yes | yes (default) or read_only if requested | yes | export runs against a snapshot |
| `pending_deletion` | owner export paths only | no | paused | 30-day soft window (01 3.1) |
| `deleted` | 404 | no | none | keys scheduled for deletion |
| `failed` | 503 `placement_failed` | no | none | pages operators |

## 5. Connection management at scale (Lambda and containers)
Problem: `n` Lambda instances times `k` databases times pool size can exceed `max_connections` of every database. Rules (all configurable, defaults shown):
| Control | Default | Effect |
|---|---|---|
| `PoolSet.MaxPools` per runtime instance | 4 (Lambda), 16 (container) | LRU of open pools keyed by `database_ref`; evicting closes idle connections first |
| `PoolSet.MaxConnsTotal` per instance | 4 (Lambda `api`), 2 (workers) | sum of `PoolMax` of all open pools; a request needing a new pool when the cap is hit evicts the least recently used idle pool, or waits up to `ConnectTimeout` then 503 `tenant_busy` |
| `PoolMax` per pool | 2 (pooled primary), 1 (silo), 1 (schema) | silo pools are small because Lambda concurrency per silo is capped |
| Idle/lifetime | `ConnMaxIdle` 30 s, `ConnMaxLife` 5 m | Lambda freeze safety; `Ping` before first use after thaw |
| Lazy dial | pools created on first query | cold start stays no-DB (U24 acceptance preserved) |
| RDS Proxy per database | optional per `tenant_databases.access_mode='rds-proxy'` | proxy multiplexes; `CacheDescribe` exec mode as F00 rules |
| Neon (**default access mode since Nov 20 2026**) | pooled endpoint (`-pooler`) per project; client ceiling 10,000 per compute, `default_pool_size` 90 % of `max_connections` per role and database (V) | `CacheDescribe` exec mode, transaction pooling, per-transaction `set_config(...,true)`; Neon wake after scale-to-zero is a few hundred ms (V), `ConnectTimeout` 5 s with 3 jittered retries (F00); **UNMEASURED until S4 Neon arm** |
| Concurrency per placement | `tenant_databases.max_client_connections` and `tenant_limits.max_concurrency` | enforced by `admission.Gate` (8.1) so that `concurrency x PoolMax <= 0.8 x max_connections` is true per database, not only for the primary (F27 10.3 table gets one row per database; synth fails if exceeded) |
| Workers | fan-out per placement with bounded parallelism (default 8 placements at once) | a sweep never opens more than `MaxPools` connections per worker instance |
| IAM auth option | `auth_method='iam'` | no static DSN secret; token per 15 min (**unverified** RDS Proxy + IAM token reuse timings) |
| Dsn in tables | never | `dsn_secret_ref` holds an ARN or SSM path; the secret value is read by the runtime role only (policy prefix `draqen/<stage>/db/*`), cached per cold start, rotated with Secrets Manager rotation |
Per-tier concurrency caps (initial values, tune by measurement): pooled company 25% of `api` reserved concurrency, silo 15% each (their own DB is the limit), "priority lane" companies a dedicated reservation (lanes, 8.1). Spike S4 (real AWS) must measure PoolSet behaviour with 10 and 50 databases before the silo tier is announced.

## 6. Migrations per placement (fleet runner)
Rules (extend F00 8.6, ci-cd stage list):
1. **Expand/contract unchanged**: every migration is expand-only until the contract gate. Code version `V` declares `min_schema` (oldest schema it tolerates) and `requires_schema` per feature.
2. **A placement stores its schema version** (`control.tenant_databases.schema_head` map per module, `tenant_placements.schema_epoch`); the fleet runner updates it after each migration.
3. **Fleet run** (`dq migrate fleet`, also Lambda `migrate` invoked by pipeline): plan = ordered list of items (placement, module, migration), computed from `control` and each target's `platform.schema_migrations`. Order by **ring**: `internal` placements first, then `early`, `standard`, `late`; `schema` tier items of one database serialised (one DDL stream per database), `pooled` databases serialised per database, silos in parallel.
4. **Parallelism**: default 4 databases at once, 1 per database; per-item statement timeout, `lock_timeout` 3 s with retry/backoff (migrations that cannot take locks fail fast rather than queue behind traffic). Long `CREATE INDEX CONCURRENTLY` items are `-- +notx` as today.
5. **Failure isolation**: an item failure marks only that placement `migration_state='failed'` (item row with error, SQLSTATE, step), halts the **ring** (no later ring starts) but not other placements in the same ring unless `--fail-fast`; the failed placement keeps serving with the old schema because migrations are expand-only; the dashboard shows it red; a re-run resumes at the failed item.
6. **Version skew rule** (deploy gate, `dq deploy check`): the new code version may roll out only if **every placement in `status in (active,read_only,moving)` has `schema_head >= code.min_schema`**; a feature that `requires_schema = N+1` is gated behind a flag evaluated **per workspace** against its placement's `schema_head` (flag key `requires.schema.<N+1>`), so lagging placements keep the old behaviour. Contract migrations run only when 100% of placements have deployed code `>= V` for the soak time (default 7 days) and every placement is at `expand N`; the existing contract gate (F27 9.3) now reads the fleet table.
7. **New placement** is created at the current head by replaying the full chain on an empty database (provisioning step 3), then verified (`schema_head == fleet head`) before its status becomes `active`.
8. **Template optimisation for `schema` tier**: migrations are applied per schema in the database; `maxSchemasPerDatabase` keeps fleet time bounded (measure; **unverified**).
9. Rollback: forward-only fixes; backups taken before contract runs (pre-deploy snapshot per silo and for pooled databases, tag `dq-purpose=predeploy`).

## 7. Isolation guarantees (layers)
Each layer is independent; a bug in one must not expose data because the next one fails closed. Stack (diagram A11 section 4):
| # | Layer | Mechanism | Fails closed because |
|---|---|---|---|
| 1 | **Token realm** | token verified against the realm of the company (`iss`, `aud`) from `tenant_realm_index`; tokens of company A are not valid for realm B | unknown realm = 401; a realm belongs to exactly one workspace (unique index) |
| 2 | **Workspace resolution** | header/claim/API-key row; mismatch between token workspace and header = 403 `workspace_mismatch` | no default workspace |
| 3 | **Placement** | `Resolve` + epoch + fence in `app.set_context` | stale or wrong database raises `DQ001`; the old database rejects every transaction of a moved company |
| 4 | **RLS FORCE + restrictive guards** | `workspace_id = current_setting('app.workspace_id')::uuid`, no `missing_ok`; restrictive policies for customers/guests | no context = error; foreign workspace insert fails `WITH CHECK` |
| 5 | **Visibility predicates** | L1 teams, L1b security levels, L1c organisations (cross-company), L2 member type, L3 permission plan, constant `workspace_id` in every subquery | counts and pages cannot leak |
| 6 | **Per-company KMS data key** | secrets, tokens, webhook secrets, integration credentials, optional field encryption: envelope `GenerateDataKey` with encryption context `{workspace_id, purpose}`; shared KEK for pooled/schema, dedicated CMK for silo | decrypt with another company's context fails in KMS itself |
| 7 | **S3** | key prefix `files/<workspace_id>/...` (silo: own bucket or dedicated prefix + bucket policy), server-side check that every key starts with the resolved prefix, presigned URLs scoped to one key, `content-length-range`, short expiry; optional STS session policy per company (`s3Scope=session-policy`, silo/regulated) | wrong prefix is a 404/403 before signing; session policy makes a code bug unable to sign for another prefix |
| 8 | **Queues** | message attributes `workspace_id`, `placement_epoch`, `tier`, `ring`; consumer re-resolves, re-validates that payload workspace equals attribute and that the loaded outbox/job row's `workspace_id` equals both, then `set_context` from the attribute only | any mismatch = reject to DLQ + `security` alert; RLS blocks row loads under the wrong context |
| 9 | **Caches** | key helper `tenantcache.Key(ws, kind, parts...)` is the only constructor; authz snapshot, entitlements, settings, rate limits, idempotency scoped by workspace; lint `cachekeylint` rejects raw string keys; no shared process-level maps of tenant data (`tenantctx` lint) | key without workspace does not compile |
| 10 | **Logs and metrics** | fields `workspace_id`, `tier`, `placement` (hash), `ring` on every line; no emails, names, titles, content (PII rules F27 12.2); EMF metrics use `workspace_id` as a **property** (not dimension; dimensions by tier/ring only, cardinality and cost control), per-company cost attribution via usage counters | log access is operator-only; PII redaction tests |
| 11 | **Search and embeddings** | `embeddings` and FTS indexes live in the company's placement with `workspace_id` + RLS; pgvector queries always filter `workspace_id` (**unverified**: filtered HNSW recall for small tenants in a big pooled table; large companies go to silo or partial index) | partitioning follows placement |
| 12 | **Webhooks and email** | per-webhook secret stored encrypted under the company data key; signature `HMAC(secret, timestamp.body)`; outgoing payload carries only the company's events; inbound webhooks resolve integration by path token **and** verify per-integration secret before parsing; SES identities and email addresses are per company | cross-company replay needs the other secret |
| 13 | **Operators** | no tenant grants for `draqen_instance`; support grants (4.4) | see 4.4 |

### 7.1 Negative test suite (release blockers; extends F00 U29 and F25 U25)
| # | Test | Method | Pass |
|---|---|---|---|
| N1 | **Cross-tenant IDOR matrix** | for every route in the OpenAPI table x {GET, PATCH, DELETE, list filters, includes, search, export} x 3 tiers: actor of company A with every id of company B (issue, comment, file, view, webhook, API key, attachment, notification, share link) | 404 (never 403 that proves existence), zero rows, no side effect |
| N2 | **Placement confusion** | forge `X-Draqen-Workspace`; replay an authorizer context against another workspace; stale cache after a move; call old database after cut-over | `DQ001`/403; old DB writes rejected |
| N3 | **Confused deputy via shared workers** | enqueue messages with attributes of A and payload ids of B; job rows of A referencing B's ids; relay re-publish after epoch change; scheduler tick for a deleted company | rejected to DLQ, alert, no cross read |
| N4 | **Cache poisoning** | two companies with equal user ids/slugs/keys; cache key collisions fuzz (`tenantcache`); idempotency keys reused across companies; entitlement cache after plan change | no hit across companies |
| N5 | **SQL injection blast radius** | run the injection corpus with a deliberately injectable test endpoint under each tier's role | pooled: only own rows (RLS); schema: only own schema (role); silo: only own DB; no `BYPASSRLS` role reachable; `set_config` of `app.workspace_id` rejected by lint and by a DB-level trigger test where feasible |
| N6 | **Noisy neighbour DoS** | company A floods API, jobs, webhooks, imports, search, exports | company B p95 within budget (SLO), A throttled with 429/`tenant_busy`; fairness tests on queues |
| N7 | **Backup/restore cross-contamination** | restore a pooled backup into a side DB; run `restore-tenant` for A with B's ids in the dump; restore a silo into the wrong placement | tool refuses (workspace mismatch), `WITH CHECK` blocks, fence mismatch |
| N8 | **KMS context** | decrypt company A's ciphertext with company B's context; stolen ciphertext replay | KMS error |
| N9 | **S3 prefix escape** | `../`, double slashes, other company's key in presign request, URL with other company's prefix | 400/404; session-policy mode also denied by IAM |
| N10 | **Log/metric PII** | seeded PII strings through every route; scan logs and EMF | none present |
| N11 | **Support access** | no grant, expired grant, revoked grant, wrong scope, level `diagnostics` reading content | 403 + audit |
| N12 | **Memory reuse** | invoke Lambda alternately for two companies on one warm instance with sentinel data; heap and global scan | no sentinel of A in any response for B; `tenantctx` lint clean |
| N13 | **Lifecycle** | suspended/banned/deleted company traffic; reuse of a deleted slug by a new company; user of deleted company logs in | per 4.5; slug reuse delayed (quarantine 30 days) |
| N14 | **Fleet** | one placement fails migration; version-skew gate; ring order | other placements unaffected; gate blocks deploy |

## 8. Shared-resource risks and mitigations
### 8.1 Noisy neighbour
| Resource | Control |
|---|---|
| API | per-company token bucket (the existing leaky bucket extended with `subject_kind='workspace'` and `tenant_limits.rate_*`), per-user limits unchanged; edge WAF aggregate rule; `admission.Gate` caps in-flight requests per company (tier defaults in section 5); a company cannot hold more than its share of `api` reserved concurrency; `429`/`503 tenant_busy` with `Retry-After` |
| DB | per-placement `statement_timeout`, `idle_in_transaction_session_timeout`, per-role `CONNECTION LIMIT` for `schema` roles, pooled heavy queries (export, import, report) run on `worker-jobs` with `SET LOCAL statement_timeout` and a per-company max parallel jobs; silo isolates by construction |
| Queues | per-company **weighted dispatch**: relay assigns each message a group key `workspace_id` and publishes through a weighted round-robin (weights from tier/plan) with a per-company publish budget per minute; SQS fair queue behaviour for standard queues **(unverified; adopt if confirmed)**; consumers cap per-company share of a batch (default 50%) and return the remainder with a visibility delay; DLQ per queue is shared but messages carry the company id for triage |
| Jobs | `tenant_limits.jobs_max_running`, `jobs_per_minute`, import/export size caps per plan, usage quota (06 13.7) |
| Scheduler ticks | fan-out per placement with bounded parallelism; one stuck placement cannot delay others (per-item timeout, circuit breaker per placement, section 10.4) |
| Storage/egress | S3 usage gauge per company (`storage_bytes`), upload caps (`limits.*`), export bandwidth shaping |
| Email (SES) | per-company sending quota and bounce/complaint circuit breaker; SES configuration set per company **(unverified: set count limits)** |
| Webhooks | per-company delivery concurrency and retry budget; slow endpoints isolated by per-endpoint circuit breaker |
| Lanes (optional, off) | `lane=standard|priority|isolated`: dedicated function alias with its own reserved concurrency, reached through the company's custom domain mapping **(unverified: API Gateway custom domain per lane)** (D-MC-8) |

### 8.2 Shared Lambda memory reuse
No tenant data in package-level variables, `sync.Pool` of buffers is cleared, per-invocation `RequestContext` carries tenant data; caches only through `tenantcache` (keys include workspace). Lint `tenantctxlint` (F00 U25 extension) flags package-level variables of non-immutable types and `init()` writes; golden test N12 on the real handler chain.

### 8.3 Blast radius of a bug in shared code: rings
- Each company has a `ring`: `internal` (our own and employee test companies), `early` (small, volunteer), `standard`, `late` (largest, regulated).
- **Binary canary** stays the existing CodeDeploy alias shift (ADR-011 section 7) with alarms. **Behaviour canary** is ring-gated flags: `feature_flags.rings text[]` (request to 06) so a change can be enabled for `internal`, then `early`, then everyone; flag evaluation is per workspace and cached by `tenantcache`.
- Optional **ring routing at the edge** (CloudFront function + key-value store mapping slug to ring, origin group to a canary stage) **(unverified)**; off by default.
- Fleet migrations follow the same ring order (section 6).
- Alarm dimensions include `ring`; auto-rollback on error-rate rise in `internal`/`early` before `standard` gets the version.

### 8.4 Per-company feature flags and kill switches
`feature_flags.workspace_id` already exists (06 17.1). Additional **kill switches** (instance console, per company): `tenant.kill.api_writes`, `tenant.kill.webhooks_out`, `tenant.kill.email_out`, `tenant.kill.rules`, `tenant.kill.imports`, `tenant.kill.exports`, `tenant.kill.ai`, `tenant.kill.push_realtime`. Stored in `tenant_limits.kill_switches jsonb` (control plane, cached 15 s), checked by middleware/consumers, audited, notifies the company Owner. Every feature stays off by default and enabled per company (HANDOFF owner rule).

## 9. Lifecycle procedures

### 9.1 Provisioning from a blueprint (job `tenant.provision`, idempotent per step)
1. Operator calls `POST /v1/instance/companies` (name, slug, owner email, blueprint key, plan key, tier, region, ring). Preconditions: slug free and not in quarantine, plan valid, tier allowed (entitlement or operator override), capacity of the chosen database.
2. **Reserve** `control.tenant_placements` row (`status='provisioning'`, `epoch=1`), `tenant_limits` from plan defaults.
3. **Prepare database**: `pooled`: choose `database_ref` (least loaded pooled database with `accepting_new=true`); `schema`: `CREATE SCHEMA` + role + grants + run migrations; `silo`: with `dbAccess=neon` (default) the job calls the **Neon API** (section 10a.1); with `rds`/`rds-proxy` IaC creates the database (CDK/CloudFormation stack from the `silo` construct; engine, size, region, account, KMS CMK, backups, proxy); either way it stores `dsn_secret_ref` and runs migrations from empty to head.
4. **Keys and storage**: create/allocate KMS key reference (CMK for silo, per-company data key wrapped by the shared KEK otherwise), S3 prefix (and bucket for silo if requested), SES identity namespace.
5. `app.tenant_fence` row (`active`, epoch 1) in the target; `identity.bootstrap_workspace(slug, name, owner_email, blueprint, plan)` as `draqen_auth` in the target (existing function, runs inside the placement).
6. **Verify**: smoke transaction as `draqen_app` reads its own workspace and fails to read a sibling workspace (pooled: canary row); schema head equals fleet head; KMS encrypt/decrypt round trip; S3 put/delete round trip.
7. Insert `tenant_member_index` (owner), `tenant_realm_index`, `tenant_summary`; `status='active'`; emit `tenant.provisioned` and `workspace.created`; owner invitation email. Failure at any step: `status='failed'` with `failed_step`; retry resumes; **teardown** is separate and explicit.

### 9.2 Moving a company between tiers (job `tenant.move`; flow FL16 section 2)
Supported: `pooled -> silo`, `silo -> pooled`, `pooled -> schema`, `schema -> pooled`, `schema -> silo`, `silo -> silo` (region/account change), pooled database to another pooled database.

**Pooled (or schema) -> silo, zero-downtime target** (writes paused at most `move.write_pause_target_s` = 30 s, hard cap 120 s then abort and unfreeze; reads never stop):
1. Provision the target as in 9.1 steps 2-4 but **without** `bootstrap_workspace` (empty schema at head, fence state `target`).
2. **Initial copy and change capture** with logical replication: on the source a publication `pub_move_<ws8>` with **row filters** `WHERE workspace_id = '<ws>'` on every tenant table (list generated from the registry of tenant tables; partitioned tables with `publish_via_partition_root`), on the target a subscription (`copy_data=true`). Requires PostgreSQL 15+ for row filters, `wal_level=logical` and replication slot capacity **(unverified for RDS, Aurora and Neon; spike required; fallback below)**. The users projection rows and the instance seed tables are copied by the same job.
3. **Verify while live**: lag below threshold; per-table row counts and keyset-range checksums (`md5` of ordered `id, updated_at, version` chunks) compare source and target for the company; sequence-like counters (`team_counters`, `workspace_sync`) are copied as data (UUIDv7 ids avoid sequence conflicts).
4. **Cut-over** (single orchestrated step): (a) source fence -> `read_only` (writes of this company get `503 tenant_read_only`, banner shown), (b) outbox of the company drained and relayed, (c) wait for replication to reach the source LSN, (d) final checksums, (e) target fence -> `active`, `tenant_placements.database_ref/tier/schema_name`, `epoch = epoch + 1` in one control-plane transaction, source fence -> `moved`, (f) publish `tenant.placement_changed`; clients retry through `placement_changing` and see the new placement within one TTL; stale instances hit `DQ001` and re-resolve.
5. **Soak**: reverse replication (target -> source) for `move.soak_hours` (default 48) so an emergency **rollback** can flip back without data loss **(unverified; reverse subscription with the same row filter on target)**; after soak, drop publications/slots.
6. **Source cleanup**: delete the company rows from the source in batches (job `tenant.purge_source`, advisory throttled), `VACUUM`; backups of the source keep the data until they expire (documented; crypto-shred does not apply to the source copy, section 9.6).
7. Per-company jobs, rules schedules and the relay switch automatically (they resolve through the placement).
**Dual-write** was rejected (divergence, double complexity). **Fallback without logical replication** (managed DB lacks support): copy with a snapshot under `read_only` for the full copy duration (size-dependent; announced maintenance window), same verification and cut-over.

**Pooled -> schema** (same server): short read-only window while rows are copied with `INSERT ... SELECT` (per table, FK order, `postgres_fdw` not needed when same DB), proportional to size (estimate before starting; refuse above `move.max_readonly_s`, then use silo procedure instead), verify, flip epoch, delete source rows. **Silo -> pooled**: reverse of the silo procedure with a pooled database as target and row-filtered publication on the silo (all rows are the company's).

### 9.3 Suspend and ban
Suspend (billing, abuse, admin): `identity.set_workspace_status`, placement `suspended`, rules and jobs paused with reason, sessions kept so a notice page renders, Owner billing paths open. Ban (licence state machine 06 section 28): unchanged enforcement point (authorizer gate and `authz.Can` step 0), plus placement `read_only` for the data plane so even a bypassing worker cannot write; read-only exceptions per 01 P4 apply. Unsuspend restores `active`. All transitions audited both logs; events `workspace.suspended`, `account.banned`, `tenant.status_changed`.

### 9.4 Export
Owner-initiated `export.workspace` (existing F23 export job), against a snapshot (`REPEATABLE READ` read-only transaction on the company's placement; files copied by manifest into the exports bucket under `exports/<workspace_id>/`), encrypted with the company data key, presigned GET for the Owner only, TTL 14 days (F27 6.3). Operator-initiated export (offboarding, legal request) requires a support grant of level `read` with consent flag. A silo may additionally be handed over as a `pg_dump`/snapshot copy to the customer's account (operator procedure `docs/runbooks/tenant-handover.md`, new).

### 9.5 Deletion with retention and crypto-shredding (job chain `tenant.delete`)
1. Owner (or operator on contract end) requests deletion: `workspaces.status='pending_deletion'`, placement `pending_deletion`, export offered, 30-day soft window (01 3.1; configurable `tenant.delete_grace_days`, D-MC-10).
2. After the window: final export stored if contractually required; `tenant.purge`:
   - `pooled`/`schema`: delete rows in dependency order by `workspace_id` in batches (no table scans; partition detach for partitioned tables; `DROP SCHEMA ... CASCADE` for `schema` tier), S3 prefix delete (versions included), SES identities, queues need nothing (messages for the company are rejected as `deleted`), search/embeddings rows.
   - `silo`: take the **final snapshot** (kept per contract, encrypted with the company CMK), delete the instance/project, delete S3 bucket.
3. **Crypto-shredding**: schedule deletion of the company's KMS key (CMK for silo; for pooled/schema delete the wrapped **data key** record and the key-version rows so the shared KEK can no longer unwrap them) after the retention end; KMS minimum waiting period is 7 days **(unverified: confirm current AWS minimum)**.
4. Residual data: **pooled backups/PITR** still contain the company's rows until backup retention expires (7/14 days, F27 11.1); this is documented to the customer ("erased from live systems immediately, from backups within the retention window"); only encrypted fields (secrets, tokens, optionally content fields) are unreadable immediately. A **silo** with a dedicated storage CMK is fully shredded when the CMK is deleted (snapshots included) **(unverified: KMS key deletion makes encrypted RDS snapshots unrecoverable; this is the documented behaviour of encrypted resources)**.
5. Control plane keeps a tombstone (`tenant_placements.status='deleted'`, hash of slug, `deleted_at`, reason) for 30 days to block slug reuse, then deletes the row; `instance_audit_log` keeps the lifecycle events 7 years (no content). Customer/guest accounts exist in other companies unaffected; users with no remaining membership are handled by the global user retention rules (01).

### 9.6 Restore one company
| Case | Procedure |
|---|---|
| **Silo** | PITR the silo instance into a side instance (`dq tenant restore --workspace <id> --time T --mode side`), verify, then either swap placement (epoch bump, same as a move) or run the row-level repair tool for part of the data |
| **Pooled / schema, accidental deletion of part of the company's data** | extends F27 Runbook A: PITR side instance of the shared database; `dq tenant restore-rows --workspace <id> --tables ... --where ...` reads the side instance with `workspace_id` pinned, writes through the **bulk path** with origin `restore` (rows are written under `set_context(ws)` with FORCE RLS so any foreign `workspace_id` fails `WITH CHECK`; the tool also asserts each row's `workspace_id` equals the target and refuses otherwise) |
| **Pooled, whole company wiped or corrupted** | logical restore of one tenant: (1) set placement `read_only`, (2) PITR side instance, (3) `dq tenant extract --workspace <id>` runs `COPY (SELECT ... WHERE workspace_id=$1)` for every table of the generated tenant-table registry in FK order into a **staging schema** of the target (not directly into live tables), (4) validation (counts, FK integrity, foreign `workspace_id` scan = 0), (5) swap: delete live rows of the company and insert from staging inside batches under the fence at a bumped `epoch` (or restore into a new workspace id as a copy, safest option offered first), (6) rebuild derived data (FTS, embeddings, counters, sync ids raised so clients refetch), (7) `active` |
| Cross-contamination guards | side instance is never reachable by the app roles; restore tool runs as `draqen_restore` (NOLOGIN base role, no BYPASSRLS), fence of the target in `read_only` during the operation, every step audited, N7 test |

## 10. Operations

### 10.1 Metering and cost attribution
- **Usage counters** are per company (`usage_counters`, existing). New metrics (06 24.5 additions): `db_bytes` (nightly, per company; pooled via `pg_total_relation_size` by workspace sampling **(unverified cost)** or per-table row-count estimates, silo via instance metrics), `api_requests`, `api_cost`, `lambda_ms` (per request billed-duration share, estimated from request time), `queue_messages`, `egress_bytes`, `email_sent`, `ai_tokens`.
- Rolled up by job `tenant.usage_rollup` into `control.tenant_usage_rollup` (day, workspace, metrics jsonb); the console and finance exports read only that.
- **Cost allocation**: silo = AWS cost allocation tags `draqen:company=<workspace_id>`, `draqen:tier`, `draqen:ring` on database, proxy, KMS key, buckets, snapshots (tag-based Cost Explorer reports, **(unverified)** tag activation lag); shared resources are attributed by usage-weighted shares (requests, `lambda_ms`, storage, messages) in a monthly report `cost_by_company` (F25 section 16).
- Pooled companies pay a share of the pooled databases; reports show margin per company (internal use).

### 10.2 Per-company limits (`control.tenant_limits`, edited in the console)
`rate_rps` / `rate_burst` / `rate_cost_per_hour` (extends 06 13.8 for the company as a whole), `max_concurrency`, `jobs_max_running`, `jobs_per_minute`, `max_upload_bytes`, `max_db_bytes` (soft/hard), `max_storage_bytes` (also the plan entitlement), `max_members` (also plan), `kill_switches`, `ring`, `strict_concurrency`. Defaults come from the plan (06 `plan_entitlements` + `instance_config` keys `tenancy.limits.<tier>.*`); a change takes effect in 15 s (cache TTL) and is audited. Reaching a hard limit pauses and notifies, never silently drops (existing rule, D-F25-12).

### 10.3 Support access
Section 4.4. Console: Company detail > Support access (request, status, active sessions with revoke). Company UI: Admin > Workspace security > Support access (grant, history). Operators work from health, logs (tagged by company, no content), counters, and the company's own screen-share; never from data.

### 10.4 Incident isolation
- **Per-company kill switches** (8.4) and `suspend` / `read_only` for one company.
- **Quarantine placement**: set `tenant_databases.accepting_new=false`, put a database in `read_only` (all companies), or fail one silo (its own alarm and runbook) without touching others.
- **Per-company circuit breakers**: repeated 5xx or timeouts for one placement open a breaker (30 s) that returns `503 tenant_degraded` for that company only; breakers are in-memory plus a control-plane flag for operator-forced state.
- **Blast-radius views**: dashboard filters by ring, tier, database, company. Alarm names carry `database_ref` and `ring`.
- Security incident for one company: rotate its data key (re-wrap), revoke sessions and API keys, rotate realm secrets, set placement `read_only`, snapshot, support grant to responders if consented.

### 10.5 Fleet dashboards (F27 12.5 addition `dashboard-fleet.ts`)
Panels: placements by tier/ring/status; schema head versus fleet head per database; fleet migration run (progress, failures); connections used/limit per database and PoolSet evictions; per-database CPU/IOPS/storage/replication lag; requests, p95, 5xx by ring and tier; queue age by queue and top-N companies by messages (from logs insights, **(unverified cost)**); jobs backlog per placement; noisy-neighbour list (companies above 50% of their cap); support access active; tenant lifecycle jobs; KMS errors per company; cost by company. Alarms: placement in `failed`, migration item failed, fence rejections spike (`DQ001`), `tenant_busy` ratio, lag above threshold during a move, orphan placement (row without database), database `max_connections` above 80%.

## 10a. Neon placement mapping (owner decision Nov 20 2026: Neon is the default database)
Facts read from neon.com on Nov 20 2026 are **V**; the rest is **U** and is exercised by spikes S4 (Neon arm) and S8 H14, both PENDING until the owner supplies a Neon project and `NEON_API_KEY` / `NEON_DATABASE_URL` as environment variables.
| Tier | Neon object | Role model | Pooler / pool | Plan, limits (V) | Notes |
|---|---|---|---|---|---|
| `pooled` (default) | one **project** `dq-<stage>` (hosted prod: Scale plan), root branch `main`, database `draqen`; a second pooled project only when `tenant_databases.accepting_new=false` (capacity or blast radius) | `draqen_owner` (migrations), `draqen_app`, `draqen_system`, `draqen_reporting`, others created by SQL; all `NOBYPASSRLS` except `draqen_owner` and `draqen_system` | pooled host, one pool per role and database | Scale: 1,000 projects, 25 branches, 30-day history, autoscaling to 16 CU, 10,000 client connections | cost per ten-user company about 2.2 to 5.8 per month for C = 10 to 200 (`pricing-and-cost-model.md` 2.5b) |
| `schema` | same project as its pooled neighbours (or its own), schema `t_<12 hex>`, role per company with `search_path` set per transaction with `SET LOCAL` | per-company role (SQL) | same pool, `SET LOCAL ROLE` inside the transaction only | catalog size cap 200 schemas per database (ADR-013) | wave 2 |
| `silo` | **one Neon project per company** `dq-<stage>-<slug>` created by the Neon API in the chosen region (`aws-us-west-2`, `aws-us-east-2`, `aws-us-east-1`, `aws-eu-central-1`, `aws-eu-west-2`, `aws-ap-southeast-1`, `aws-ap-southeast-2`, `aws-sa-east-1`; not `ap-south-1`), own roles and passwords, own history window and consumption limit, optional PrivateLink | same role set, separate credentials | own pooler endpoint, own `PoolMax` 1 to 2 | Launch 100 projects, Scale 1,000 (increase on request); the Agent plan exists for platforms that provision thousands (V) | cost 20 to 60 per month idle plus usage (2.5c); no per-project fee (V) |
**Region rule.** A Neon project's region is fixed at creation (V) and the Lambda runs in the same region: pooled project in the deployment's `primaryRegion`; a silo in another region than the Lambda pays cross-region latency (about 60 to 80 ms between US coasts, U) unless the silo is routed to a compute in its region (the `region` field of the placement; ADR-013 allows another account/region). DR: standby or dump per F27 11.1, per project.

### 10a.1 Provisioning a silo company through the Neon API (extends 9.1 step 3; `NEON_API_KEY` handling)
1. The provisioning job (`tenant.provision`, runs in `worker-jobs`) reads `NEON_API_KEY` from SSM SecureString `/draqen/<stage>/neon/api-key` into process memory only (never logged, never in `tenant_databases` or any table; the table holds only the project id and `dsn_secret_ref` paths). The same job type is available from `dq neon bootstrap` for the base project.
2. `POST /projects` with `{name: dq-<stage>-<slug>, region_id, pg_version, branch: {role_name: "draqen_owner", database_name: "draqen"}, history_retention_seconds, default_endpoint_settings: {autoscaling_limit_min_cu, autoscaling_limit_max_cu, suspend_timeout_seconds}}`; idempotency by project name tag; the returned connection URIs are written straight to SSM (`.../db/<slug>/dsn-direct`, `.../dsn-pooled-*`), never returned to the caller. (Endpoint and field names are from memory of the Neon API, **U**: the API client is generated from Neon's OpenAPI at build time and tested against a fake.)
3. On the direct host as `draqen_owner`: create roles with SQL (`NOBYPASSRLS`; `draqen_system` BYPASSRLS if Neon allows it from SQL, U), `CREATE EXTENSION` list, `GRANT`s, then the migration runner from empty to head, then `tenant_fence` and the blueprint bootstrap (9.1 steps 5 to 7).
4. Set the project **consumption limits** (compute, storage, transfer) from `tenant_limits`, and a Neon spending notification at the organization level.
5. Teardown (9.5 deletion): crypto-shred first, then `DELETE /projects/{id}` after the retention period; the project's backups and history go with it (Neon deletes the history with the project, U: confirm retention behaviour).
6. **Tier move pooled -> silo** (9.2): the target project is created as above, the source publishes with row filters, the target subscribes (Neon-to-Neon logical replication is documented; requires `wal_level=logical` on the source project, an **irreversible** setting that restarts its computes, and the subscriber/publisher computes stay awake; replication traffic counts as public network transfer, V). Plan the one-time `wal_level` change for the pooled project before the first move, in a maintenance window; verify row-filter and slot limits on Neon in S9/S8 (U).
7. Limits: Neon projects per organization (100 Launch, 1,000 Scale) bound the number of silo companies per Neon organization; the control plane stores `neon_org_id` per database so that a second organization can host more.

## 11. Requests to other docs
| To | Request |
|---|---|
| 01 identity | (1) `instance_admins.tier text not null default 'superadmin' check in ('superadmin','operator')`; (2) `app.set_context(..., placement_epoch bigint default null)` and the `app.assert_fence` call; (3) `workspaces.slug` uniqueness delegated to `control.tenant_placements` in multi-DB mode (the unique index stays as local check); (4) `users`/`auth_identities` projection semantics in non-home placements (flag `users.is_projection boolean`), consumer `identity.project_user`; (5) `auth.resolve_realm` reads `tenant_realm_index` first; (6) role template `support_access` and actor type `support` (add to the `app.actor_type` vocabulary, S9 list); (7) `workspace_members` events feed `tenant_member_index` |
| 02..05 | none: no table changes. They must not use cross-workspace queries; tenant-table registry (generated from migrations) is used by move/restore tools: every tenant table must be listed (migrationlint rule already requires `workspace_id` + RLS) |
| 06 | Section 30 tables, `feature_flags.rings text[]`, `usage_counters` metrics, entitlement keys `tenancy.schema`, `tenancy.silo`, `tenancy.region_choice`, `tenancy.dedicated_kms` (registry additions: Enterprise = true, others false; operator override allowed), `instance_config` keys `tenancy.mode`, `tenancy.max_schemas_per_database`, `tenancy.limits.<tier>.*`, `tenancy.default_ring`, `tenancy.support_access.default_hours`, `tenancy.move.*`, view `instance.workspace_summary` redefined over `control.tenant_summary` |
| F00 | section 16 (interfaces and units) |
| F25 | section 16 (console, lifecycle orchestrator, support access, units) |
| F27 | `storage-stack.ts`: per-company prefix policies and optional per-company bucket construct; `data-stack.ts`: one construct per `tenant_databases` row (silo construct); `function-policies.ts`: `secretsmanager` prefix and `kms:Decrypt` with `kms:EncryptionContext:workspace_id` condition; connection budget table per database; `dashboard-fleet.ts`; cost sheet rows for silo; runbooks in `docs/runbooks/` (`tenant-move.md`, `tenant-restore.md`, `tenant-handover.md`, `fleet-migrate.md`) |
| `jobs-and-schedulers.md` | new job kinds (section 12) and the rule that every `W`-class job fans out per placement |
| `testing-strategy.md` | negative suite N1-N14 in the security stage |

## 12. Jobs added (registered in `job_kinds`, owner 06; class I = instance, W = per workspace)
`tenant.provision` (I), `tenant.move` (I), `tenant.verify` (I), `tenant.purge_source` (I), `tenant.delete` (I), `tenant.purge` (I), `tenant.restore` (I), `tenant.usage_rollup` (I, daily), `tenant.summary_sync` (I, 5 min), `tenant.user_erase` (I), `fleet.migrate` (I), `fleet.deploy_check` (I), `placement.probe` (I, 1 min, per database), `support_access.expire` (I, 1 min), `tenant.key_rotate` (W, on demand).

## 13. Work units (index; full rows are in F00 section 10 and F25 section 10)
F00: U42 interfaces freeze, U43 resolver+cache, U44 db router and PoolSet, U45 fence and `set_context` extension, U46 fleet migration runner, U47 admission gate and fairness, U48 tenant KMS and cachekey, U49 per-placement fan-out for relay/scheduler/workers, U50 tenant-table registry generator and move/restore tooling, U51 isolation negative suite N1-N14, U52 tenantctx and cachekey lints, U53 tenant observability fields. F25: U45 control-plane migrations, U46 provisioning orchestrator, U47 move orchestrator, U48 lifecycle (suspend/export/delete/shred), U49 support access (API), U50 operator tier and scopes, U51 summary and usage rollup, U52 console API, U53 console UI placement pages, U54 console UI support access and fleet pages, U55 lifecycle e2e and runbooks.

## 14. DECISIONS-NEEDED (defaults are used in the docs; never block)
| ID | Question | Options | Recommended default | Impact if wrong |
|---|---|---|---|---|
| D-MC-1 | Default tier for new companies | pooled / schema / silo | **pooled** | cost vs isolation; change by move |
| D-MC-2 | Ship `schema` tier in the first release? | yes / later / never | **later (wave 2)**; first release = pooled + silo | owner expects three tiers at launch: schedule slips by U-schema units |
| D-MC-3 | Control plane location | in primary DB / own DB | **in primary DB** (schema `control`); own DB when more than 50 companies or any silo | control-plane outage coupled to pooled primary |
| D-MC-4 | Who may choose silo | operator only / company self-serve | **operator only** | self-serve needs provisioning guardrails and billing |
| D-MC-5 | Operator emergency support access without consent | allowed / off | **off** (consent always required) | slower incident response vs customer trust; legal review |
| D-MC-6 | Per-company key model | CMK per company / shared KEK + per-company data key | **shared KEK + per-company data key** (encryption context binds company); CMK for silo only | CMK-per-company cost (about USD 1 per month each, unverified) and API quotas at hundreds of companies |
| D-MC-7 | Users in non-home placements | projection copy / FK-free references / fully per-company users | **projection copy** | fan-out of profile/erasure events; alternative is a global users service call per request (latency) |
| D-MC-8 | Dedicated lanes (function alias per large company) | off / on | **off**, designed only | noisy neighbour on very large companies handled by silo instead |
| D-MC-9 | Edge ring routing | off / CloudFront KVS | **off**; ring-gated flags plus Lambda alias canary | blast radius of a bad deploy hits all rings on binary canary until alarms fire |
| D-MC-10 | Soft deletion window and backup residue | 30 d / 14 d / 90 d | **30 days** (01 3.1) | contract/legal; backup residue <= backup retention |
| D-MC-11 | S3 session-policy scoping | all / silo+regulated / none | **silo and regulated only** | extra STS latency (cached per company up to 15 min) on every company if "all" |
| D-MC-12 | Max schemas per database | 100 / 200 / 500 | **200** (**unverified**; measure in spike S11 (brief to be written)) | DDL fleet time and catalogue size |
| D-MC-13 | Operator tier modelling | `instance_admins.tier` + scope table / separate table | **column + `instance_operator_scopes`** | 01 owner may prefer a separate table; names only |
| D-MC-14 | Move write pause | 10 s / 30 s / 120 s target | **30 s target, 120 s hard cap** | too long for busy companies; too short aborts moves |
| D-MC-15 | Per-company metric dimension | property only / dimension for top N | **property only** (CloudWatch dimension cost and cardinality, unverified) | slower per-company alarms (use Logs Insights) |
| D-MC-16 | New spikes | S11 fleet+PoolSet (brief not written yet), S9 logical-replication move, S10 fair queueing | **yes, both before any silo is sold** | silo promises without measurements |

## 15. Unverified claims (to confirm by spike or provider docs)
1. Logical replication with row filters from Neon (default; docs say Neon-to-Neon is supported, V) and from RDS PostgreSQL / Aurora (versions, slot limits, partitioned tables with `publish_via_partition_root`, row-filter support on Neon: U). Spike S9 / S8 H14.
2. Reverse replication for the soak window.
3. Catalogue and DDL cost of 200 schemas per database; fleet migration time. Spike S11 (brief to be written).
4. SQS fair queues for standard queues with `MessageGroupId`.
5. WAF rate-based rules aggregated by a custom header key; custom domain per lane on API Gateway; CloudFront KeyValueStore ring routing.
6. KMS: price per key (about USD 1 per month), minimum deletion window 7 days, encrypted RDS snapshots unrecoverable after key deletion, encryption context condition keys in IAM for `kms:Decrypt`.
7. RDS IAM authentication through RDS Proxy; Secrets Manager rotation for many databases.
8. Neon cold wake latency and pooler behaviour with `SET LOCAL ROLE`/`search_path` in transaction mode (V: Neon docs recommend `SET LOCAL` inside a transaction for exactly this; still UNMEASURED until S4 Neon arm; original note: PgBouncer transaction mode allows `SET LOCAL` inside a transaction; confirm with the Neon pooler).
9. pgvector filtered search recall for small tenants in large pooled tables.
10. Cost Explorer tag activation lag and per-company cost attribution accuracy.
11. Exact privilege-escalation gate wording in 01 4.2 / F02 (1.3).
12. SES per-company configuration set limits.
13. Per-company DB size measurement cost in pooled databases.
