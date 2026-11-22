# ADR-001: Database

Status: **Accepted** for PostgreSQL; **Neon is the default hosting for Postgres in all environments including production (owner decision Nov 20 2026, see appendix and `001-addendum-neon.md`)**

## Decision
PostgreSQL (with `pgvector`, JSONB, built-in full-text search). Not DynamoDB.

## Why not DynamoDB (as primary)
- Issue trackers are ad-hoc query workloads: filter by any mix of status/assignee/label/project/cycle/custom fields, sort, group, count. DynamoDB needs a pre-designed access pattern per query, so every new saved view or custom filter means new GSIs or scans.
- No joins and weak aggregations; insights/dashboards (I1, I2) become painful.
- Full-text and vector search are not built in; needs OpenSearch or similar (extra cost and ops).
- AWS only. It cannot run on-prem, which breaks goal 3 and the bridge story (A8).
- Per-tenant isolation and transactions across issue + history + counters are simpler in SQL.

DynamoDB remains a good fit for narrow side uses: webhook delivery queue, rate-limit counters, idempotency keys. Optional, later.

## Why Postgres
- One engine gives relational data, JSONB custom fields (D1), full-text (F5), vectors (K1, F6), row level security (A7), LISTEN/NOTIFY for realtime fan-out (container mode only; not through the Neon pooler, Lambda mode uses polling/outbox).
- Runs everywhere: laptop docker, AWS, other clouds, customer on-prem.
- Cheap: Neon from about 20 USD/month for an always-awake 0.25 CU database, pay per CU-hour (Launch 0.106, Scale 0.222, V Nov 20 2026); RDS `t4g.micro/small` roughly 12-30 USD/month stays a selectable mode.
- Mature tooling; AI agents write good SQL.

## Stack-based environments
One Postgres instance or cluster per stack (dev, staging, prod). Locally: docker compose. Per-tenant: shared schema with `workspace_id` + RLS to start; schema-per-tenant or dedicated DB for large/on-prem customers.

## Open questions
- ~~Aurora Serverless v2 vs RDS vs Neon for our hosted stacks~~ **Decided Nov 20: Neon** (RDS, RDS Proxy stay selectable; Aurora reserved).
- Dedicated vector DB only if pgvector hits limits (unlikely below tens of millions of vectors).

## Appendix (Spike patch (Nov 19), S8 report): measured visibility and index facts on Postgres 16 (1M issues)
Source: S8 (`pgvector/pgvector:pg16`, 2 vCPU / 4 GB container, RLS forced, full visibility predicate; Neon NOT measured, see Open below).
- The visibility predicate (L1 + L1b + L2 + L3) and forced RLS meet the list/get/delta/bootstrap budgets (list p95 1.2-8 ms at c=1, <= 40 ms at c=8; get p95 0.6-2.2 ms; RLS overhead max 0.07 ms p50) **only with** three new `issues` indexes (`ix_issues_team_status_updated`, `ix_issues_team_assignee_updated`, `ix_issues_ws_sync`, data-model/02 3.6.1 items 43-45), the two-branch UNION shape for customer/guest lists (data-model/01 4.4, 05 7.2), exact counters `team_issue_counts` for team/sidebar counts (02 3.1b), FTS prefix title search instead of trigram, and a constant `workspace_id = $ws` in every subquery of the compiled fragment (workers on `BYPASSRLS` ran 17 ms instead of 1 ms without it).
- Index budget: 60 indexes on `issues` = 1.34x the heap, **1.48x with the three new ones** (limit of the spike 1.2x: FAIL, accepted; D-issues-10 review stays the gate for dropping). Insert rate 5.4k rows/s with all indexes (10k/s with a 14-index core, 28k/s PK only); a 175k-row bulk update with 63 indexes took 200 s. Imports and backfills create secondary indexes after load or use the core subset.
- `sync_id` allocation: the one-row counter has p99 263 ms at 200 tx/s (p95 18 ms); mitigation in F00/F17 (batch per chunk, allocate last in the transaction); sequences are not commit-ordered (delta reads could miss a change) and are not adopted.
- Open: **Neon parity (S8 H14) is REQUIRED and PENDING**: no Neon project or key exists yet, so every number above is Postgres 16 in a container and the Neon-default behaviour (same query plans on Neon storage, cold cache, pooler) is UNMEASURED. S8 H14 runs as soon as the owner exports `NEON_API_KEY` / `NEON_DATABASE_URL` (laptop or EC2 harness in the Neon region). Real RDS cold-cache numbers (S8 R4) stay a comparison arm.

## Appendix B (Nov 20 2026): Neon as the default database
Source: owner decision batch 9; Neon docs fetched Nov 20 2026 (V), see ADR-011 section 5 for the rule table.
- **Default:** `dbAccess=neon` for dev, staging and production; plan Launch for dev/staging/small dedicated, **Scale for hosted production** (SLA, SOC 2, HIPAA, IP Allow, Private Networking, 30-day instant restore). `rds` and `rds-proxy` remain modes; `pg` covers any other Postgres.
- **Limits that shape the design (V):** pooled endpoint is PgBouncer in transaction mode (no session `SET`, no `LISTEN/NOTIFY`, no session advisory locks, protocol-level prepared statements supported); roles made in console/API get BYPASSRLS, so application roles are created with SQL and **no runtime role has BYPASSRLS** (round 3 DEC-1: `draqen_system` is NOINHERIT with column grants, tenant work after `SET LOCAL ROLE draqen_app`, matrix in `data-model/01` 4.5); `max_connections` 112 to 4,000 by compute size; no ap-south-1 region; region fixed per project; autoscaling max 16 CU on Launch/Scale (fixed sizes to 56 CU on Scale); Free plan 100 CU-h and 1 GB per project.
- **Exit plan:** no Neon-only SQL in migrations (lint), nightly dump to S3, logical replication or `pg_dump`/`pg_restore` to RDS or any Postgres, `DB_MODE` switch per environment or per silo (`pricing-and-cost-model.md` R12).
- **Unmeasured until the Neon run:** cold wake p95, pooler overhead per query, burst at 500 concurrent, RLS leak suite through the pooler, `SET LOCAL ROLE draqen_app` through the pooler (replaces the earlier `draqen_system` BYPASSRLS creation check), partitioned `issues` behaviour on Neon storage.
