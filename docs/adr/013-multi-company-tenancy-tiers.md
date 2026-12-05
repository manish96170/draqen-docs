# ADR-013: Multi-company deployment and tenancy tiers (pooled, schema, silo)

Status: **Accepted (Dec 5 2026, batch 46 B46-9)** on the conditions of `spikes/reports/S9-local-report.md` (recommendation): (1) the replica identity DDL rule, the role set (BYPASSRLS on both apply sides) and the outbox index are written into the data-model rules before the F01..F06 DDL freeze; (2) the "silo promise" stays worded as not verified for RDS, Neon, 1M issues and for rollback inside 5 s, until the AWS arms (RDS, Neon, 1M) are run and open items O1 and O2 are closed, and PG 15 and 17 are not claimed for the cut-over; (3) the drain compares database-clock times (F10) and the oracle of the report (exactly-once row counts plus commit-timestamp windows) becomes the acceptance check of F00 U51; (4) the `schema` tier and the `move.*` defaults other than the freeze number are unaffected by S9. The silo claim itself is not accepted by this status (RDS and 1M not run). D-MC-12 and D-MC-16 wait for S11. (Was: Proposed, Nov 20.)

**Stage 1 review note (Dec 4 2026, HISTORICAL: superseded by the Accepted status line above, batch 46):** the status word was unchanged then. This file has no section 8 (the review request names a section that does not exist). Owner-approved elsewhere: pooled default tier and schema-per-company deferred (batch 9), superadmin support access (batch 10), TIER-1 to TIER-4 (batch 27); the tenancy interfaces unit F00-U42 merged in Wave 1 batch 1 (batch 22) while this ADR was Proposed. (Awaiting owner at that time; resolved by batch 46.)

Detail and procedures: `multi-company-deployment.md`. Diagrams: `diagrams/A11-multi-company-deployment.md`, `diagrams/flows/FL16-company-lifecycle.md`. Builds on ADR-001 (Postgres, "shared schema with `workspace_id` + RLS to start; schema-per-tenant or dedicated DB for large/on-prem customers"), ADR-008 (RLS as safety net), ADR-011 (single `api` Lambda, `dbAccess` modes), data-model/01 (workspaces, organizations, `instance_admins`, R22 GUCs).

## 1. Context
The owner wants **one deployment that serves many companies** and is easy to operate, with the strongest isolation: no company can ever see another company's data. Compute (Lambda or containers), API Gateway, queues, schedulers and buckets are **shared**. The **database may differ per company**, chosen per company. A clear hierarchy is required: instance superadmin, deployment operators, companies (workspaces), company owner and admins, employees by role, and the company's customers and guests.

Today the plan has: tenant = workspace, `workspace_id` + `FORCE` RLS on every table, one `DB_MODE` per stack (one DSN), instance admins on a separate realm that cannot read tenant tables, and an optional `cross_company` mode (organisations inside one workspace). Nothing yet lets one company live in a different database, and no document defines the operating model for many companies (limits, fairness, fleet migrations, move, restore of one company).

## 2. Decision
1. **A company is a workspace** (`company = workspace`, default and recommended). Cross-company mode (organisations inside one workspace) stays an Enterprise special case for MSP/partner scenarios only (section 2 of the guide).
2. **Three tenancy tiers, chosen per company, one code path:**

| Tier | Where the data lives | Isolation primitive | Default for |
|---|---|---|---|
| `pooled` | shared Postgres database, shared schema | RLS on `workspace_id` (`FORCE`) + restrictive guards | every new company (cheapest) |
| `schema` | shared Postgres server/database, one schema per company, one DB role per company | schema + role grants + RLS (kept) | mid-size companies that need blast-radius reduction (built in wave 2) |
| `silo` | dedicated database or instance, optionally another region/account, optional own KMS key for storage | separate credentials, network path and storage key + RLS (kept) | large or regulated companies |

3. **One code path.** Every request passes `TenantResolver` -> `Placement` -> `db.Router` -> pool for that placement. Tiers differ only by DSN, `search_path`/role and limits, never by branching business code. All tenant tables keep `workspace_id` and `FORCE` RLS in every tier (the silo also gets RLS, so a placement mix-up still fails closed).
4. **Control plane / data plane split.** A small **control plane** (tables in schema `control`: placements, databases, realm and member indexes, fleet migration state, summaries) is the only thing that knows where a company lives. It sits in the primary database by default and can move to its own database. Data planes hold tenant data. Placement carries an `epoch`; every data database holds a `tenant_fence` row per hosted company, checked inside `app.set_context`, so a stale cache can never read or write the wrong database after a move.
5. **Per-company encryption.** Secrets, tokens and optional encrypted fields use envelope encryption with a per-company data key; the wrapping key is a shared KEK with `workspace_id` in the KMS encryption context (pooled/schema) or a dedicated CMK (silo, also encrypting storage). Deleting a company ends with crypto-shredding.
6. **Hierarchy** maps onto existing structures: instance superadmin (`instance_admins`, `tier='superadmin'`) -> deployment operators (`instance_admins`, `tier='operator'`, scoped by `instance_operator_scopes`) -> companies (`workspaces`) -> Owner/Admin (workspace roles) -> employees (built-in roles) -> customers and guests (member types `customer`, `guest`). Neither superadmin nor operators can read company content; the only path is an audited, expiring **support access grant** with company consent (section 4 of the guide).
7. **Shared-resource safety is mandatory, not optional:** per-company rate limits and concurrency caps, weighted queue dispatch, no tenant data in Lambda globals (lint), deploy rings (internal, small, large), per-company kill switches.
8. **Migrations are per placement** (expand/contract unchanged) with a **fleet runner**: ring order, bounded parallelism, failure isolation, version-skew rule.
9. **Tier moves** use logical replication into the target (pooled -> silo, write pause target 30 s) or copy under a short read-only window (pooled -> schema); the placement `epoch` and the fence make cut-over atomic.

## 3. Options considered
| Option | Verdict |
|---|---|
| Pooled only (status quo) | Simplest, but no answer for regulated or very large companies and for "restore one company". Kept as default tier. |
| Silo only (database per company) | Strongest isolation but expensive per small company and heavy to migrate and monitor at hundreds of companies. Kept as an option for the few that need it. |
| Separate full stack (Lambda + API + queues) per company | Rejected by the owner ("all compute shared") and multiplies operations. A named **lane** (dedicated function alias with its own reserved concurrency) is a later optional knob (D-MC-8). |
| Schema-per-company as the default | Catalogue bloat and slow fleet DDL at thousands of companies (unverified thresholds); kept as a mid tier with a cap per database (default 200 schemas). |
| Cross-company organisations as the multi-tenant model | Rejected: one workspace means one authz snapshot and one blast radius; separation relies on L1c only. Kept for MSP/partner scenarios (01 3.11). |

## 4. Consequences
- **New tables** (06 section 30): `control.tenant_databases`, `control.tenant_placements`, `control.tenant_limits`, `control.tenant_moves`, `control.fleet_migration_runs`, `control.fleet_migration_items`, `control.tenant_realm_index`, `control.tenant_member_index`, `control.tenant_summary`, `control.tenant_usage_rollup`, per-data-DB `app.tenant_fence`, tenant table `support_access_grants`, `instance_operator_scopes`.
- **Background work fans out per placement:** relay, scheduler ticks and sweeps must iterate placements with bounded parallelism (F00 unit `fleet`/`fanout`), because the outbox, jobs and counters live in the company's database.
- **Global identity:** `users` stay global conceptually; a `silo`/`schema` placement keeps a **projection** (`users` rows of its members, same UUID) refreshed by `user.profile_updated` events; the control plane holds the directory (`tenant_member_index`).
- **Cost:** each extra silo adds a database, a pool and probes (F27 cost sheet to be extended); a pooled company costs nothing extra. Per-company CMK costs about USD 1 per month (**unverified**).
- **Operations burden moves to the fleet runner and dashboards**, so those are built before the first silo goes live.
- Instance console stays tenant-blind: it reads `control.tenant_summary`/`tenant_usage_rollup`, never tenant tables.

## 5. Risks and mitigations (short; full list in the guide)
Connection exhaustion with many silos (pool set with LRU and per-instance caps; RDS Proxy/Neon pooler per database); schema skew across placements (rings plus `min_schema`/`requires_schema` rule); stale placement cache (epoch fence); noisy neighbour (limits, weighted dispatch, lanes); cross-contamination at restore (staging schema, `WITH CHECK`, tool refuses foreign `workspace_id`).

## 6. Not decided here
Pricing of tiers, Neon-specific silo behaviour (logical replication support is **unverified**), whether `schema` ships in the first release, legal wording of support access and deletion (needs legal review). See DECISIONS-NEEDED in the guide (D-MC-1..D-MC-14).

## 9. Addendum Nov 20 2026: Neon default and placement mapping (owner decision)
Owner (binding): **Neon is the default database for all environments including production; pooled is the default tier; AWS Lambda is the primary launch target.** Consequences for this ADR:
| Tier | Neon mapping (`dbAccess=neon`) |
|---|---|
| `pooled` | **one Neon project** (Scale plan in hosted production), database `draqen`, shared by all pooled companies; RLS as before; pooled endpoint for `api` and workers |
| `schema` | same project (or a second one when the 200-schema cap or blast radius says so), one schema and one role per company; deferred to wave 2 |
| `silo` | **one Neon project per company**, created through the Neon API by the provisioning flow (`NEON_API_KEY`, F25 placement), optionally in another Neon region, own roles and credentials (secret per silo), own history window and consumption limit |
- **Tier move pooled -> silo** uses Neon-to-Neon logical replication (V: documented; requires `wal_level=logical`, irreversible, and keeps compute awake during the move); unverified for our schema until S8 H14 / a move rehearsal. `schema` -> `silo` may use `pg_dump` of one schema.
- **Limits that cap the model (V):** Launch 100 projects, Scale 1,000 projects (more on request): a deployment with more than about 900 silo companies needs a limit increase or the Agent plan; branches 10/25 per project included.
- **Connection model:** every database in the PoolSet (F00 U44) uses its own pooler endpoint, so connection count per Lambda instance stays `PoolMax` per active placement (default 2, LRU `MaxPools`), and Neon's 10,000 client-connection ceiling is per compute.
- **Cost:** a silo costs about 20 to 60 per month idle (Launch 0.25 CU always awake, ticks) plus usage (`pricing-and-cost-model.md` 2.5c); pooled costs ~2.2 to 5.8 per ten-user company at C = 10 to 200 (Scale).
- Section 6 "Neon-specific silo behaviour (unverified)" is now partly verified from docs (logical replication, per-project isolation) and partly pending the Neon spike runs.

## Batch 27 addendum (Nov 24 2026)

- **Company layer: not now.** Company = workspace stays. A grouping of workspaces for billing and SSO templating only (`companies`, nullable `workspaces.company_id`) is a recorded later option with no new permission scope. Proposal awaiting owner.
- **Deferred (owner decision to defer; items tagged later, units `after`):** cross-company mode, operator tier (decision 6: superadmin only at launch), access reviews, role scopes `issue_type` and `label`. See `multi-company-deployment.md` 1.1.
- **Seats: owner-approved Nov 24:** a user in two workspaces counts as one seat in each workspace; seat policy is per workspace.
