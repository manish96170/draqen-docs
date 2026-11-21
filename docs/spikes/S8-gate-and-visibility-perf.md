# S8: Gate and visibility performance at 1M issues (Postgres / Neon)

Wave 0 addition. Time box 3 days. Read `README.md` "Common rules" first. Sources: `data-model/00-conventions.md` (RLS, composite FKs), `data-model/02-issues-core.md` (GUCs R22, RLS policy, 3.28 security levels, predicate L1b, index list), `data-model/01-identity-access.md` section 4.4 (central visibility function: L1 team visibility AND L1b security level AND L2 member type AND L3 permission plan), `11-data-model.md` 3.8 (gates run in the write transaction), `features/F04` (gate contract `Evaluate` inside create/update tx, `422 gate_failed`), F06 gates, `15-performance-budget.md` (list p95 < 150 ms at 1M, search < 200 ms, confirm < 300 ms p95, poll probe < 60 ms), ADR-001 addendum (Neon), ADR-012 (delta/bootstrap with visibility-filtered packets).

## 1. Goal
Measure the real cost, at 1,000,000 issues, of (a) the central visibility predicate (L1, L1b, L2, L3) on list, single get, count, bootstrap chunk, delta (`change_log`) and search-candidate queries, (b) forced row level security with `current_setting('app.workspace_id')`, and (c) workflow gate evaluation inside the write transaction. Find the index and query shapes that meet the budgets.

## 2. Why it matters
Every list, count, search, export, notification and sync packet is compiled through this predicate "no post-filtering anywhere" (data-model/02 rule 25); if it cannot meet p95 < 150 ms at 1M issues the visibility design (or the index plan) must change before F00 builds the composer. Gate cost lives in every mutation that must confirm in < 300 ms p95. Blocks `F00:U11` (visibility composer), `F00:U10` (authz engine), `F00:U12` (change_log, sync id), `F04:F04-U05`, F06 gate units, `F26:F26-U13` (bootstrap chunk size/ordering), `F17:F17-U14`.

## 3. Hypotheses and thresholds
All timings are server-side query/transaction time measured via `EXPLAIN (ANALYZE, BUFFERS)` and client-side with `pgx`/`psql` at the DB host (no network), on warm cache (second to fifth run; also one cold-cache run recorded), unless stated. N >= 200 executions per query shape, varying parameters (users, teams, filters). Reference instances: local Docker Postgres 16 (8 GB shared_buffers 2 GB, 4 vCPU) and Neon (see section 4).
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Issue list, keyset-paginated 50 rows, filter by team/status/assignee, order `updated_at desc, id desc`, full predicate (L1+L1b+L2+L3) + RLS | p95 < 150 ms at 1M issues for the p95 user; p50 < 40 ms; plan uses an index scan with no sort node and no seq scan |
| H2 | Worst-case user: member of all 40 teams, plus 3% restricted issues (security levels), plus group-based level membership | p95 < 150 ms for list; p95 < 250 ms for the unfiltered "all issues" list |
| H3 | Customer/guest member type (L2) for a customer with 5,000 visible issues | p95 < 100 ms |
| H4 | RLS overhead | (query with `FORCE ROW LEVEL SECURITY` + policy) vs (same query as superuser/`BYPASSRLS`, same explicit `workspace_id` predicate): <= 15% p50 and <= 10 ms absolute difference at p95; `current_setting` evaluated once per statement (InitPlan, not per row: verify in plan) |
| H5 | Single issue GET by id with predicate | p95 < 5 ms |
| H6 | Counts: count of open issues per team and sidebar badge counts with predicate | p95 < 200 ms exact for a team of 50k issues; if exceeded, an approximate/cached count must show p95 < 20 ms with error < 1% (record both) |
| H7 | Bootstrap chunk query (1,000 rows, keyset on `(updated_at, id)` or `sync_id`, scope = member teams, open or updated in 90 days, predicate applied) | p95 < 300 ms per chunk; whole 50k-row bootstrap < 20 s server time sequential |
| H8 | Delta read from `change_log` since `sync_id` (500 changes), visibility-filtered at read time (join `issues` + predicate, tombstone rows for `access_revoked`) | p95 < 150 ms; poll probe (`max(sync_id)` for workspace, 204 path) p95 < 10 ms DB time (budget 60 ms server side) |
| H9 | Search candidate query (trigram/FTS on title + predicate), 20 results | p95 < 200 ms at 1M (budget `Search results`) |
| H10 | Gate evaluation inside write tx (F04/F06): update status of an issue with 1 transition rule, 3 field requirements, 2 comment policies, one automation guard lookup; tables `field_requirements`, `field_configs`, `comment_policies`, workflow edges | gate lookup adds p95 <= 30 ms (queries <= 6 round trips, prefer 1-2 batched), total mutation tx (issue update + `issue_events` + outbox + `change_log` + sync id increment) p95 <= 100 ms so end-to-end confirm < 300 ms |
| H11 | Write throughput with RLS + triggers/outbox | 200 concurrent updates/s sustained for 60 s with p95 < 150 ms tx time, no lock waits > 100 ms on `team_counters` / sync id sequence |
| H12 | Predicate compile cost | the Go (or SQL) composer producing the predicate fragment: < 0.2 ms per request using the per-request snapshot; no per-row function call (inline SQL only, no PL/pgSQL per row) |
| H13 | Index cost | total index size <= 1.2x table heap; insert rate of 5,000 rows/s into the indexed table during backfill (informational) |
| H14 | Neon parity | the same H1/H5/H7/H8 on Neon pooled endpoint within 1.5x of local p95; scale-to-zero wake and cold-cache first-query times recorded |

## 4. Environment
- Local: Docker `pgvector/pgvector:pg16` (or `postgres:16` + `pg_trgm`), `shared_buffers=2GB`, `work_mem=32MB`, `random_page_cost=1.1`, 4 CPU, 8 GB; volume 20 GB. Tools: Go >= 1.23 (loader and bench), `psql`, `pgbench`, `pg_stat_statements`, `hypopg` optional.
- Neon: **paid project** is required (free tier 0.5 GB storage cannot hold 1M issues with indexes, estimate 2.5-4 GB). Use env `NEON_API_KEY`, create project `dqspike-s8` in `aws-us-west-2`, branch `s8-main`, autoscaling 0.25-2 CU (cap 2 CU), restore point/scale-to-zero 5 min. If no paid plan or key: mark H14 `BLOCKED` and run local only (do not use a company-owned Neon project; use a standalone one tagged `draqen-spike=S8` and a project name prefix).
- AWS not required.

## 5. Procedure
1. `spikes-code/S8/{sql,gen,bench,results}`. Schema `sql/001_schema.sql` copies (reduced but faithful) the DDL from data-model/00, 01 and 02 for: `workspaces`, `users`, `memberships(member_type)`, `teams` (privacy: open/private), `team_members`, `groups`, `group_members`, `roles`, `role_assignments`, `statuses`, `workflows`, `workflow_transitions`, `issues` (full column list from 02 section for `issues` used by lists: ids, team, status, assignee, priority, project, cycle, parent, `security_level_id`, `visibility` (internal/customer_shared), `reporter_customer_id`, titles, timestamps, `version`, `sync_id`, `archived_at`/`deleted_at`), `issue_labels`, `labels`, `security_levels`, `security_level_members`, `field_requirements`, `field_configs`, `comment_policies`, `comments` (counts only), `issue_events`, `outbox`, `change_log`, `team_counters`. Include composite tenant FKs, `ENABLE`+`FORCE ROW LEVEL SECURITY` and `tenant_isolation` policies on every table, non-owner role `dq_app`, GUCs `app.workspace_id`, `app.user_id`, `app.member_type`, `app.actor_type`.
2. Indexes: start with the index list in data-model/02 (e.g. `ix_issues_security (workspace_id, security_level_id) WHERE security_level_id IS NOT NULL`, team/status/assignee/updated indexes); record each addition made by this spike as a "proposed index" with its measured benefit. Add `pg_trgm` GIN on title for H9.
3. **Data generator** (`gen/main.go`, seeded; uses `COPY` via pgx `CopyFrom`; 1M issues in < 30 min):
   - 1 main workspace (1M issues) + 3 small noise workspaces (50k each) to prove tenant filtering and RLS plan stability.
   - Main workspace: 40 teams (5 hot teams hold 50%; 6 of 40 teams `private`), 5,000 users (4,200 internal, 600 customer members from 120 customer orgs, 200 guests), 80 groups, 12 roles, team memberships: internal users in 2-6 teams (Zipf), 50 admin users in all teams. 1,000,000 issues: statuses per team workflow, 50% in done categories, `updated_at` over 3 years skewed recent (20% in the last 90 days), assignee 70%, labels 0-4, 3% with `security_level_id` among 60 levels (members mix of users/groups/roles + dynamic subjects reporter/assignee), 8% `visibility='customer_shared'` with `reporter_customer_id`, 5% archived, 2% soft-deleted. `change_log`: 3,000,000 rows (retention 30 days emulated), `sync_id` bigserial per workspace via a counter table pattern as in F00:U12 (use the same allocation technique as the doc; if unspecified use a per-workspace sequence table `workspace_sync(next_id)` with `UPDATE ... RETURNING` and measure lock contention in H11).
   - Test principals: 20 sampled users per class: normal (3 teams), power (15 teams), admin-all, restricted-heavy (member of 10 levels), customer (5k visible), guest (200 visible).
4. Load the data, `ANALYZE`, `VACUUM (FREEZE)`, record table/index sizes (`pg_total_relation_size`), `pg_stat_statements` reset.
5. **Predicate implementation** `sql/predicate.sql` plus `bench/predicate.go`: the composition `L1 AND L1b AND L2 AND L3` as inline SQL fragments built from a per-request snapshot (user's team ids array, admin flag, group/role ids, level ids the user can see; `= ANY($teams)` style, never per-row functions). Alternative implementations to compare in H1/H2: (A) arrays in params `team_id = ANY($1)`; (B) `EXISTS` on `team_members`; (C) materialised per-request temp table for power users; (D) security level check as `security_level_id IS NULL OR security_level_id = ANY($levels)`; (E) denormalised `visible_team_set` bitmap (only if A-D fail).
6. **Query suite** (`bench/queries/*.sql`, parameterised, run via Go with `pgx` using the `dq_app` role and `SET LOCAL` GUCs in a tx to mimic production): list (H1/H2/H3), single get (H5), counts (H6), bootstrap chunk (H7), delta + probe (H8), search (H9), plus the same list with RLS bypass for H4 (use a role with `BYPASSRLS` and the explicit workspace predicate). Run each with 200 samples across the principals; capture `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` for p50 and p95 representatives into `results/plans/`.
7. **Gate suite**: seed 40 workflows x 6 transitions, 5-8 `field_requirements` per team, `comment_policies`, then run the write tx: `BEGIN; SET LOCAL ...; SELECT issue FOR UPDATE; gate lookups (batched); UPDATE issue; INSERT issue_events, outbox, change_log (+ sync id); COMMIT`. Variants: gates off (baseline), gates on with N+1 queries (naive), gates on batched in 1-2 queries. 5,000 tx per variant, then concurrency 50/200 tx/s for 60 s (H11).
8. Run everything locally, then on Neon (pooled endpoint `-pooler` with `SimpleProtocol`/`Exec` mode per D-F00-3, and direct for loading). Record cold-cache times (restart local Postgres and `echo 3 > drop_caches` is not possible on macOS: use container restart plus `pg_prewarm` off; note limitation).
9. Index and query tuning loop: for each failing hypothesis try the fixes in section 8, recording before/after p95 and index size.
10. Report with the **final recommended index list and predicate shape** as an appendix, ready to merge into data-model/02 and 01 section 4.4 by the integrator.

## 6. Measurements to record
| Query | Principal class | Impl (A-E) | DB | p50 ms | p95 ms | p99 ms | Rows | Buffers hit/read | Plan notes | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| list team+status | normal | A | local | | | | | | | |
| list all issues | admin-all | | | | | | | | | |
| list restricted-heavy | | | | | | | | | | |
| customer list | | | | | | | | | | |
| single get | | | | | | | | | | |
| counts | | | | | | | | | | |
| bootstrap chunk | | | | | | | | | | |
| delta 500 | | | | | | | | | | |
| poll probe | | | | | | | | | | |
| search | | | | | | | | | | |
RLS on/off table (H4). Gate table: variant, queries per tx, gate ms p50/p95, tx ms p50/p95, throughput. Sizes: table, each index, total. Neon vs local ratio table. Load times.

## 7. Time box and deliverables
3 days: d1 schema + generator + load + baseline queries; d2 predicate variants, RLS comparison, bootstrap/delta/search, tuning; d3 gate suite, write throughput, Neon runs, report. Deliverables: `reports/S8-report.md`, `spikes-code/S8/` (generator reusable as the `large` seed tier in `ci-cd.md` seed generator), final index list + predicate shape, `results/plans/*.json`.

## 8. Decisions per outcome
| Outcome | Decision and doc changes |
|---|---|
| H1-H9 pass with impl A or B | Adopt that shape as the F00:U11 composer output; paste final index list into data-model/02 (indexes) and predicate guidance into 01 section 4.4; keep "no post-filtering". Record p95s in 15-performance-budget as measured. |
| H1/H2 fail only for power/admin users | Add per-request materialisation for users with > N teams (impl C) or admin short-circuit (admin-all skips L1); document threshold N in F00. |
| H1/H2 fail for all users | Introduce denormalised visibility (impl E): `issues.visible_team_id` bitmap/`access_class`, or partition `issues` by workspace hash (64 partitions) and keep team-ordered indexes; requires data-model/02 and 01 change requests (list in report) before F00:U11 starts; re-run H1. |
| H4 fails (RLS overhead) | Ensure policy uses `(select current_setting(...))` InitPlan pattern; if still > 15%, keep RLS as defense in depth but have the repo layer add an explicit `workspace_id = $1` and use the leading `workspace_id` index column (already planned); consider `BYPASSRLS` for read-heavy sync paths only with a lint rule (security decision for product owner: report as risk, do not decide). |
| H6 fails | Counts come from maintained counters (`team_counters`-style, updated in tx) or cached 30 s (`useCount` already server-cached 30 s in F26 8.8); define which counters are exact; update 02 and F26. |
| H7/H8 fail | Reduce chunk size to 500, order by `sync_id` rather than `updated_at`, add covering index `(workspace_id, team_id, sync_id)`, or snapshot materialised per-team bootstrap tables; update F26 8.8 chunk size and F17 `sync` queries. |
| H8 poll probe fails | Cache `max(sync_id)` per workspace in a one-row table updated in tx (hot-row contention measured in H11) or in memory with 1 s TTL; update F17 U13. |
| H9 fails | Move to `pg_trgm` + limit candidate count before predicate, or dedicated search index (OpenSearch is out of scope: record only as an option for the product owner). |
| H10 fails (gate cost) | Batch gate lookups into one CTE or cache workflow/field config per Lambda instance with 30-60 s TTL (as ADR-011 section 7 entitlements); update F04/F06 gate contract to require a single prefetch call. |
| H11 fails | Per-team shard counters, `sync_id` allocation via batched ranges or sequences with gaps allowed (clients must tolerate gaps; update F00:U12 and F17 delta semantics). |
| H14 fails (Neon > 1.5x) | Keep Neon for dev/staging only; recommend RDS for prod load tests; update ADR-001 addendum and ADR-011 section 5. |

## 9. Cost cap, cleanup, safety
- **Cost cap USD 20** (Neon paid project, compute up to 2 CU for <= 2 days plus ~4 GB storage ~ $5-10). Local is free. Set autoscale max 2 CU; delete the project at the end.
- Cleanup: `docker compose down -v` and remove the volume; delete Neon project `dqspike-s8` through the API; remove generated CSV/COPY files (keep `results/`).
- Safety: synthetic data only; never connect to production, staging or any existing Neon project; connection strings only via env, never written to `results/` or the report; the generator must refuse to run if `DATABASE_URL` host does not contain `localhost`, `127.0.0.1`, or a Neon host with project name prefix `dqspike-s8`; disable `pg_stat_statements` data export to shared locations.

## 10. Report template (`reports/S8-report.md`)
```
# S8 Gate and visibility performance report
Date / session / Postgres version / settings / machine / Neon plan and CU:
## Verdict: GO (impl <A..E>) | GO-WITH-CHANGES (list) | NO-GO
## Hypotheses H1..H14          id | measured | threshold | PASS/FAIL/NOT MEASURED
## Measurement tables (section 6), RLS on/off, gate variants, sizes, Neon vs local
## Final recommended predicate shape (SQL) and index list (DDL)
## Plans of record (file refs under results/plans)
## Deviations / BLOCKED (e.g. no paid Neon)
## Doc changes required (data-model/01 4.4, data-model/02 indexes, F00:U11/U12, F04/F06 gate contract, F17 sync queries, F26 8.8 chunk size, 15-performance-budget)
## Data model change requests (if impl E or partitioning)
## Teardown proof
```
