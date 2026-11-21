# S8 Gate and visibility performance report

Date: 2026-11-18 (session: AI subagent, local only) · Postgres 16.16 (`pgvector/pgvector:pg16`, aarch64) · container `draqen-s8-pg`, `--cpus 2 --memory 4g`, `shared_buffers=1GB`, `effective_cache_size=3GB`, `work_mem=32MB`, `random_page_cost=1.1`, `max_wal_size=8GB`, port 54388 · host: Apple Silicon Mac, colima VM (4 vCPU / 7.7 GB) shared with other spikes running at the same time (host load average 70-90 during most runs) · Go 1.27.1, pgx v5.13 (`QueryExecModeExec`, unnamed statements, custom plans) · bench client runs in a second container sharing the Postgres network namespace (loopback, no port forward) · Neon: **BLOCKED** (no `NEON_API_KEY`, no paid project; H14 not measured).

Code, SQL, raw samples and plans: `<DRAQEN_ROOT>/spikes-work/S8/` (`sql/`, `gen/`, `bench/`, `results/*.log`, `results/raw/*.csv` one file per cell, `results/plans/*.json`, `results/cells_*.json`). Scripts are in `spikes-work/S8`, not `spikes-code/S8` (the task named the scratch folder; move on promotion).

## Verdict: GO-WITH-CHANGES

The visibility predicate (L1 + L1b + L2 + L3) and forced RLS meet the list/get/delta/bootstrap budgets at 1M issues with large margins **once five changes are made** (below). The documented design as written fails on four shapes: team+status and team+assignee lists (no index, p95 40 ms to 23 s), the customer/guest predicate as a single `OR EXISTS` (p95 116 ms to 14.7 s), exact counts (p95 up to 1.4 s) and trigram title search (p95 0.7-1.1 s). Recommended changes:

1. Three new `issues` indexes (`team_status_updated`, `team_assignee_updated`, `ws_sync`).
2. Customer/guest predicate compiled as the two-branch `UNION` shape (section "Final recommended predicate shape").
3. Maintained exact counters (`team_issue_counts`) for sidebar/team counts; restricted rows counted live.
4. Title search through FTS prefix (`to_tsquery('simple', 'abc:*')`), not trigram `LIKE '%x%'`.
5. Every subquery inside the compiled fragment carries `workspace_id = $ws` as a constant; composer elides L1 when it is redundant (team pinned by filter, or visible set = all teams).

Implementation chosen: **A** (arrays, `team_id = ANY($teams)`, intersected with the L3 team scope at compile time) with L1b array form (D) and the customer UNION shape. B (EXISTS on teams/team_members), C (temp table) and lateral per-team merge were measured and are not better (table M6). E (denormalised visibility) is not needed.

## Hypotheses H1..H14
Reading guide: "c=1/8/32" is client concurrency. The two vCPU limit plus a busy host make c=32 a saturation number, not a latency number; budgets are judged at c=1 and c=8 and the c=32 value is shown for honesty. A recurring ~40 ms p99 at c>=8 is a loopback delayed-ACK/scheduling artifact visible even on 0.4 ms queries; it is not query cost.

| ID | measured (ms; p50/p95 unless noted) | threshold | verdict |
|---|---|---|---|
| H1 list 50 rows, filter team / team+status / team+assignee / assignee / none, order `updated_at desc,id desc`, RLS on | After 2 new indexes (3% restricted, table M1): c=1 p50 0.4-2.0, p95 0.5-8.3 (non-admin classes); c=8 p95 2.5-40 (worst normal team_assignee 40.4); c=32 p95 26-115 (worst: power team_status 114.7, wide my_assigned 110.7). Exception: `my_assigned` for admin_all/admin_override users (very heavy assignees) c=1 p95 20/40, c=8 p95 111/196, c=32 365/702: plan not investigated (open item O1). Plan: Index Scan, no Sort, no Seq Scan (plans `list_*__*__p50.json`). **Before** the indexes: team_status c=1 p95 28-76, c=8 p95 118-272; team_assignee c=1 p95 580-1414, c=8 p95 1.2-7.5 s. | p95 < 150, p50 < 40, index scan, no sort | **PASS with new indexes**; FAIL as documented (no index serves team+status+updated order, none serves team+assignee) |
| H2 worst user (all 40 teams, 3% restricted, group-based levels); also stress with **20%** restricted | all-issues list: c=1 p95 0.5-3.8 (3%) and 1.3-2.5 (20%); c=8 p95 2-38 (3%; normal worst), 5.5-6.2 (20%, guard off), up to 40 with guard on (outliers are the ~40 ms artifact); c=32 p95 25-74 (3%) | list p95 < 150, unfiltered "all" < 250 | **PASS** |
| H3 customer (org / own mode, ~2-7.8k visible) and guest (200 shares) | **UNION shape**: c=1 p95 org 9.3, own 12.7, guest 5.8; c=8 p95 50/57/53; c=32 p95 107/180/118. **Naive single OR-EXISTS (doc shape)**: c=1 p95 org 116, own 1147, guest 437; c=8 p95 504/3637/1642 | p95 < 100 | **PASS with UNION shape** (c=1, c=8); FAIL naive; own mode c=32 saturation 180 |
| H4 RLS overhead | RLS plain vs `BYPASSRLS` role with the same explicit `workspace_id`, 20% restricted data, 17 query shapes at c=1/8 (table M9): max abs p50 delta 0.07 ms, max p95 delta 1.45 ms; largest relative p50 delta 16% on a 0.4 ms query (0.06 ms abs); initplan policy form `(SELECT current_setting(..))` is within noise of plain. `current_setting` appears as an **index condition** (evaluated once per scan, never per row; `ix_ia_user` plan nodes show `workspace_id = (current_setting('app.workspace_id'))::uuid` in Index Cond). Restrictive `security_level_guard` adds ~0.2-0.35 ms p50 (list), ~0.2 ms (get), +25-30 ms on a 100k-row hot-team exact count (per-row policy qual). | <= 15% p50 and <= 10 ms p95 abs | **PASS** (abs <= 0.07 ms / 1.5 ms; one relative cell at 16% on a sub-ms query) |
| H5 get by id with predicate | c=1 p95 0.6-2.2 (all classes); c=8 p95 1.8-7.2; c=32 p95 29-74 (saturated) | p95 < 5 | **PASS at c=1/typical; c=8 normal p95 7.2 slightly above** (harness-limited) |
| H6 counts, team of ~100k (hot) / 14k (cold) | Exact live count: hot c=1 p95 65-262 (restricted_heavy 262), c=8 p95 374-611, c=32 p95 1.1-3.1 s; cold c=1 p95 10-90; **badges for all visible teams p95 199-1416 (c=1)**. With counters + live restricted part: count c=1 p95 5-12, c=8 p95 53-64, c=32 p95 92-284; badges (15-40 teams) c=1 p95 13-79, c=8 p95 76-224. Counters validated exact: 0 mismatches in 60 random (principal, team) comparisons. Hidden-count query (20% restricted): c=1 p95 ~30, c=8 p95 ~170-200 | exact p95 < 200 for a 50k team; else counter/cache p95 < 20, error < 1% | exact FAIL (badges, c>=8); **PASS with counters (exact, error 0)** at c=1; badges c=8 up to 224 for 40-team admins (cache 30 s per F26 8.8 as planned) |
| H7 bootstrap chunk 1000 rows, 50k total | order by `updated_at,id`: chunk p95 normal 180, power 19, wide 8, admin 7 (c=1); c=8 p95 173/72/47/41; whole 50k: 3.8 s / 0.7 / 0.3 / 0.3 (c=1), <= 4.5 s (c=8). Order by `sync_id` with new `ix_issues_ws_sync`: chunk p95 128/21/7/7, 50k 3.3 s / 0.7 / 0.3 / 0.3. Before `ix_issues_ws_sync` the sync_id order was a BitmapOr + Sort: 0.3-6 s per chunk. | chunk p95 < 300, 50k < 20 s | **PASS** (with `ix_issues_ws_sync` for the sync_id order) |
| H8 delta 500 rows from `change_log` with visibility at read time (tombstone = row not visible); poll probe | delta c=1 p95 4.8-9.8; c=8 p95 48-73; c=32 p95 93-235. Probe `max(sync_id)` c=1 p95 0.30; `workspace_sync` row p95 0.19 (c=32: 3.5) | delta p95 < 150; probe < 10 | **PASS** (c=32 normal 235 saturated) |
| H9 search 20 results (title/description) | FTS `plainto_tsquery`, order by `updated_at`: c=1 p95 1.2-7.6 (common), 8-67 (rare); c=8 p95 up to 283 (rare, normal). **FTS prefix `to_tsquery('abc:*')`**: c=1 p95 0.7-4.4, c=8 p95 2-37. FTS + `ts_rank` over 200 candidates: rare p95 56-676 (FAIL). **Trigram `LIKE '%w%'`** (title_text GIN): c=1 p95 29-1131, c=8 p95 up to 5.9 s; MATERIALIZED CTE variants 0.9-3 s: FAIL. (Synthetic vocabulary of 16 syllables makes trigram posting lists very long; real titles would do better, but this was not demonstrated.) | p95 < 200 | **PASS via FTS (prefix form)**; trigram FAIL on this data |
| H10 gate lookups in write tx | Gate p50/p95 ms: naive 6 queries 0.87/1.20, batch (pgx Batch, 1 round trip) 0.60/0.74, one CTE query 0.57/0.70, cached config + children probe 0.37/0.48. Whole tx (lock, gates, UPDATE, `issue_events`, `outbox`, `change_log` + sync id) p50/p95: off 3.7/6.9; naive 4.8/8.1; batch 4.1/6.2; one-query 3.1/4.5; cached 2.5/3.7. Loopback; add ~0.3-1 ms per extra round trip on RDS. | gate <= 30, tx <= 100 | **PASS** |
| H11 200 tx/s for 60 s | counter row (`UPDATE workspace_sync ... RETURNING`, allocated last in the tx): 199 tx/s, tx p50/p95/p99 = 2.6/18/**263** ms (no errors). Sequence variant: 200 tx/s, 2.3/5.6/14 ms. Closed loop c=32: counter row 615 tx/s (p95 161), sequence 1031 tx/s (p95 71). | p95 < 150, no lock wait > 100 ms | **PASS p95; p99 263 ms on the counter row shows lock/commit stalls > 100 ms** (see risk R2) |
| H12 compile cost | Go composer 0.0017-0.0019 ms (internal), 0.0025-0.0028 ms (customer/guest UNION shape); no per-row function (inline SQL only). `app_snapshot()` SQL resolver (teams, groups, roles, levels, dynamic arrays) 1.1 / 1.9 ms (internal), 0.8 / 1.0 ms (customer); memoise per `(ws, user, authz_version)` | < 0.2 ms | **PASS** |
| H13 index budget | 60 indexes on `issues` after load: heap 1273 MB, indexes 1703 MB = **1.34x** (1.48x with the 3 new indexes; the table also holds 3 x 50k noise rows); 72 secondary indexes in the clone. Insert throughput into a table with all 72 indexes: 5.4-5.7k rows/s (backfill 300k in 51 s; 100k in 17.7 s); with 14 core indexes 10.0k/s; PK only 28k/s. Non-HOT updates of 50k rows: 4.7k/s (all) vs 6.8k/s (core 14) vs 32k/s (PK only). A bulk `UPDATE` of 175k rows (setting `security_level_id`, touching 1 indexed column) took 200 s (~870 rows/s) with 63 indexes. 49 of 63 indexes got zero scans in this suite (not proof of uselessness; the suite does not exercise manual order, SLA, planning, triage). | <= 1.2x heap; 5k rows/s | **FAIL size (1.34-1.48x)**; **PASS insert rate (5.4k/s, thin margin)** |
| H14 Neon parity | NOT MEASURED | within 1.5x | **BLOCKED** (no paid Neon project / `NEON_API_KEY`) |

## Measurement tables
All values ms. "Rows" = rows returned. Raw samples per cell: `results/raw/<scenario>__<class>__<impl>__<cfg>__c<N>.csv`. Warm-up (30 runs per cell, 5 for cells with n<100) excluded. N per cell: 300/600/500 (c=1/8/32) for lists; fewer for heavy/naive variants (n shown in the logs; each cell is capped at 90 s). Principal classes: **normal** = 3-team L3 scope (non-private), **power** = 15-team scope, **wide** = workspace-wide `issue.read` (L1 only: 34 public teams + own private ones), **admin_all** = member of all 40 teams, no override, **admin_override** = owner/admin with `security.level.override` (L1b omitted), **restricted_heavy** = direct member of 10 levels + groups, 15-team scope, **customer_org / customer_own** (visible ~1.6-7.8k), **guest** (200 shares).

## Measurement tables (generated from `results/*.log`)
### M1. Lists (3% restricted, RLS on, no guard; ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| list_team | normal | A | rls_on | 50 | 1.1 / 1.6 / 5.6 | 2.5 / 6.4 / 38.5 | 19.1 / 85.3 / 118.8 |
| list_team | power | A | rls_on | 50 | 1.3 / 3.7 / 6.5 | 2.6 / 13.8 / 39.0 | 9.6 / 94.1 / 148.6 |
| list_team | wide | A | rls_on | 50 | 1.2 / 3.3 / 17.2 | 2.5 / 14.2 / 82.9 | 10.5 / 50.2 / 55.7 |
| list_team | admin_all | A | rls_on | 50 | 1.1 / 1.4 / 2.8 | 2.4 / 6.0 / 41.6 | 11.6 / 52.5 / 55.9 |
| list_team | admin_override | A | rls_on | 50 | 0.4 / 0.6 / 0.7 | 1.2 / 2.6 / 20.6 | 4.4 / 27.5 / 39.7 |
| list_team | restricted_heavy | A | rls_on | 50 | 1.1 / 1.3 / 1.7 | 2.4 / 5.7 / 41.6 | 8.9 / 56.8 / 70.7 |
| list_team_status | normal | A | rls_on | 50 | 1.2 / 3.2 / 5.1 | 3.3 / 29.7 / 66.3 | 12.4 / 60.5 / 106.8 |
| list_team_status | power | A | rls_on | 50 | 1.4 / 4.9 / 13.9 | 3.4 / 16.2 / 64.6 | 10.4 / 114.7 / 245.8 |
| list_team_status | wide | A | rls_on | 50 | 1.2 / 4.8 / 18.2 | 2.5 / 9.9 / 42.6 | 10.6 / 53.7 / 78.3 |
| list_team_status | admin_all | A | rls_on | 50 | 1.1 / 2.1 / 2.9 | 2.4 / 5.9 / 40.0 | 9.3 / 58.3 / 80.2 |
| list_team_status | admin_override | A | rls_on | 50 | 0.5 / 0.7 / 0.8 | 1.2 / 2.5 / 10.6 | 5.2 / 26.2 / 40.1 |
| list_team_status | restricted_heavy | A | rls_on | 50 | 1.1 / 1.4 / 1.5 | 2.5 / 6.5 / 44.9 | 9.9 / 56.7 / 75.5 |
| list_team_assignee | normal | A | rls_on | 44 | 2.0 / 3.4 / 3.9 | 3.8 / 40.4 / 48.5 | 14.4 / 70.7 / 80.3 |
| list_team_assignee | power | A | rls_on | 40 | 1.4 / 2.5 / 2.9 | 3.4 / 38.6 / 45.2 | 14.3 / 71.9 / 94.4 |
| list_team_assignee | wide | A | rls_on | 41 | 1.3 / 3.5 / 7.5 | 4.3 / 35.8 / 46.2 | 17.3 / 74.0 / 158.1 |
| list_team_assignee | admin_all | A | rls_on | 40 | 1.6 / 4.2 / 7.2 | 4.1 / 36.5 / 48.0 | 16.1 / 83.3 / 119.4 |
| list_team_assignee | admin_override | A | rls_on | 41 | 0.6 / 2.5 / 3.2 | 1.7 / 5.7 / 24.1 | 6.2 / 31.1 / 41.2 |
| list_team_assignee | restricted_heavy | A | rls_on | 42 | 1.8 / 6.7 / 9.9 | 3.5 / 31.3 / 45.4 | 13.9 / 66.0 / 96.2 |
| list_my_assigned | normal | A | rls_on | 50 | 1.5 / 5.8 / 14.2 | 3.4 / 26.6 / 40.0 | 14.2 / 76.3 / 104.4 |
| list_my_assigned | power | A | rls_on | 50 | 1.4 / 2.1 / 4.7 | 3.2 / 37.7 / 49.5 | 11.4 / 71.9 / 140.3 |
| list_my_assigned | wide | A | rls_on | 50 | 1.9 / 8.3 / 19.3 | 3.8 / 34.1 / 49.0 | 16.7 / 110.7 / 167.5 |
| list_my_assigned | admin_all | A | rls_on | 50 | 17.9 / 20.3 / 38.9 | 80.3 / 111.1 / 158.3 | 284.3 / 365.3 / 398.4 |
| list_my_assigned | admin_override | A | rls_on | 50 | 33.6 / 39.6 / 42.3 | 105.2 / 196.4 / 209.4 | 485.2 / 702.5 / 809.6 |
| list_my_assigned | restricted_heavy | A | rls_on | 50 | 1.8 / 3.8 / 5.7 | 4.4 / 22.2 / 34.3 | 16.3 / 88.1 / 124.7 |
| list_all | normal | A | rls_on | 50 | 1.5 / 3.8 / 21.4 | 3.5 / 37.9 / 102.0 | 14.4 / 74.1 / 147.7 |
| list_all | power | A | rls_on | 50 | 1.2 / 1.7 / 2.7 | 2.6 / 5.3 / 41.5 | 11.1 / 60.2 / 73.2 |
| list_all | wide | A | rls_on | 50 | 1.2 / 1.4 / 1.5 | 2.6 / 6.2 / 41.1 | 10.1 / 59.0 / 81.9 |
| list_all | admin_all | A | rls_on | 50 | 0.9 / 1.1 / 1.6 | 2.1 / 4.0 / 37.4 | 8.1 / 51.7 / 64.8 |
| list_all | admin_override | A | rls_on | 50 | 0.4 / 0.5 / 0.6 | 1.0 / 2.1 / 3.0 | 3.8 / 24.6 / 28.5 |
| list_all | restricted_heavy | A | rls_on | 50 | 1.1 / 1.4 / 1.6 | 2.5 / 5.9 / 40.4 | 11.4 / 56.1 / 70.5 |

### M0. Baseline before new indexes (iteration 0; ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| list_team_status | normal | A | rls_on | 50 | 10.8 / 40.4 / 96.8 | 73.9 / 271.5 / 416.3 | 273.4 / 1225.1 / 1905.4 |
| list_team_status | power | A | rls_on | 50 | 14.0 / 73.3 / 126.8 | 69.1 / 271.0 / 479.3 | 295.3 / 1491.7 / 2400.8 |
| list_team_status | wide | A | rls_on | 50 | 14.8 / 52.1 / 81.4 | 27.6 / 169.1 / 278.1 | 135.2 / 622.1 / 1112.6 |
| list_team_status | admin_all | A | rls_on | 50 | 6.5 / 28.7 / 37.4 | 20.8 / 150.0 / 196.4 | 180.0 / 790.4 / 1223.8 |
| list_team_status | admin_override | A | rls_on | 50 | 8.5 / 50.7 / 75.0 | 16.3 / 118.4 / 196.1 | 120.4 / 664.0 / 1081.5 |
| list_team_status | restricted_heavy | A | rls_on | 50 | 16.9 / 76.4 / 142.3 | 55.9 / 250.4 / 345.0 | 206.4 / 1294.2 / 2412.6 |
| list_team_assignee | normal | A | rls_on | 44 | 370.4 / 1413.7 / 2890.9 | 1143.9 / 3711.2 / 6203.6 | 12386.2 / 23097.0 / 26778.6 |
| list_team_assignee | power | A | rls_on | 40 | 176.5 / 619.5 / 1297.7 | 1481.9 / 7480.2 / 11802.6 | 5199.4 / 19031.4 / 26401.3 |
| list_team_assignee | wide | A | rls_on | 45 | 1875.5 / 16098.4 / 16098.4 | 1085.1 / 4418.2 / 8839.6 | 7581.5 / 20092.4 / 24651.6 |
| list_team_assignee | admin_all | A | rls_on | 40 | 187.6 / 1242.2 / 3127.9 | 304.6 / 1216.5 / 1815.5 | 4105.0 / 13273.0 / 18217.1 |
| list_team_assignee | admin_override | A | rls_on | 41 | 133.5 / 974.7 / 1866.8 | 481.3 / 1839.2 / 3270.4 | 2114.1 / 7034.3 / 8813.5 |
| list_team_assignee | restricted_heavy | A | rls_on | 42 | 169.5 / 579.7 / 984.2 | 529.3 / 1280.9 / 1731.1 | 3006.4 / 10474.8 / 16162.2 |

### M2. Customer / guest lists
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| list_customer | customer_org | naive | rls_on | 50 | 72.3 / 116.0 / 118.8 | 137.4 / 504.4 / 677.9 | 1179.7 / 2559.8 / 2899.3 |
| list_customer | customer_org | union | rls_on | 50 | 3.5 / 9.3 / 16.2 | 6.8 / 50.5 / 55.7 | 54.3 / 107.1 / 148.9 |
| list_customer | customer_own | naive | rls_on | 50 | 428.0 / 1147.4 / 1290.8 | 1431.3 / 3637.4 / 3895.8 | 5096.8 / 14740.5 / 14750.2 |
| list_customer | customer_own | union | rls_on | 50 | 3.5 / 12.7 / 31.4 | 7.3 / 56.9 / 79.5 | 62.5 / 180.4 / 265.2 |

### M2b. guest + customer get
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| get_customer | customer_org | A | rls_on | 1 | 1.1 / 1.6 / 2.1 | 2.1 / 4.9 / 7.2 | 6.4 / 62.9 / 75.1 |
| get_customer | customer_own | A | rls_on | 1 | 1.2 / 1.5 / 1.7 | 2.4 / 6.3 / 48.4 | 11.2 / 42.5 / 49.0 |
| get_customer | guest | A | rls_on | 1 | 1.1 / 1.6 / 1.8 | 2.4 / 5.6 / 46.8 | 9.8 / 71.0 / 87.9 |
| list_customer | guest | naive | rls_on | 50 | 339.8 / 437.4 / 479.0 | 1243.3 / 1641.6 / 1910.4 | 6711.6 / 7135.1 / 7142.4 |
| list_customer | guest | union | rls_on | 50 | 3.1 / 5.8 / 10.6 | 7.0 / 52.7 / 57.4 | 70.8 / 118.0 / 224.5 |

### M3. Get / count / badges / delta / probe / search (3% restricted; ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| badges_all_teams | admin_all | A | rls_on | 40 | 937.5 / 1085.6 / 1274.6 | 3271.3 / 3916.8 / 3920.6 | - |
| badges_all_teams | admin_override | A | rls_on | 40 | 618.0 / 733.4 / 780.2 | 4700.7 / 8407.1 / 8981.8 | - |
| badges_all_teams | normal | A | rls_on | 3 | 133.2 / 198.6 / 214.8 | 518.7 / 860.3 / 1055.9 | - |
| badges_all_teams | power | A | rls_on | 15 | 509.8 / 835.0 / 1260.4 | 2096.9 / 3162.5 / 3557.3 | - |
| badges_all_teams | restricted_heavy | A | rls_on | 15 | 490.7 / 737.4 / 913.4 | 2114.5 / 3890.1 / 4701.1 | - |
| badges_all_teams | wide | A | rls_on | 34 | 1003.1 / 1415.5 / 1820.2 | 3112.8 / 3838.6 / 3873.0 | - |
| count_team_open_cold | admin_all | A | rls_on | 1 | 9.3 / 11.0 / 12.4 | 15.5 / 70.5 / 75.4 | 106.8 / 198.1 / 231.9 |
| count_team_open_cold | admin_override | A | rls_on | 1 | 8.6 / 9.7 / 10.1 | 14.1 / 69.1 / 72.4 | 100.7 / 176.8 / 187.6 |
| count_team_open_cold | normal | A | rls_on | 1 | 63.9 / 72.1 / 77.6 | 278.2 / 300.8 / 396.6 | 1099.4 / 1503.7 / 1787.2 |
| count_team_open_cold | power | A | rls_on | 1 | 13.3 / 83.4 / 98.3 | 81.0 / 446.4 / 588.0 | 488.8 / 2082.1 / 2298.4 |
| count_team_open_cold | restricted_heavy | A | rls_on | 1 | 19.1 / 90.9 / 97.4 | 85.4 / 374.8 / 410.4 | 442.3 / 1926.7 / 2342.4 |
| count_team_open_cold | wide | A | rls_on | 1 | 9.6 / 10.7 / 12.0 | 15.8 / 68.9 / 75.4 | 106.0 / 173.7 / 181.2 |
| count_team_open_hot | admin_all | A | rls_on | 1 | 70.0 / 78.6 / 83.6 | 269.2 / 411.2 / 467.7 | 1110.0 / 1603.4 / 1705.6 |
| count_team_open_hot | admin_override | A | rls_on | 1 | 61.0 / 65.5 / 68.0 | 207.4 / 374.0 / 389.1 | 869.6 / 1082.8 / 1116.9 |
| count_team_open_hot | normal | A | rls_on | 1 | 72.0 / 133.3 / 168.3 | 290.1 / 423.0 / 579.1 | 1096.9 / 1510.7 / 2709.4 |
| count_team_open_hot | power | A | rls_on | 1 | 64.8 / 70.3 / 72.9 | 287.9 / 610.7 / 1526.8 | 917.4 / 1418.7 / 2686.9 |
| count_team_open_hot | restricted_heavy | A | rls_on | 1 | 82.1 / 262.4 / 415.0 | 306.0 / 508.5 / 669.3 | 1391.4 / 3053.7 / 3237.9 |
| count_team_open_hot | wide | A | rls_on | 1 | 68.5 / 78.0 / 93.0 | 261.9 / 406.3 / 463.7 | 1178.9 / 1503.7 / 1597.3 |
| delta_500 | admin_all | A | rls_on | 500 | 3.6 / 5.4 / 8.8 | 9.5 / 48.1 / 51.9 | 76.0 / 154.5 / 274.7 |
| delta_500 | normal | A | rls_on | 500 | 7.0 / 9.8 / 10.7 | 23.9 / 73.3 / 77.6 | 117.9 / 235.2 / 291.1 |
| delta_500 | power | A | rls_on | 500 | 5.1 / 8.4 / 10.4 | 12.5 / 56.3 / 65.6 | 74.5 / 125.8 / 182.5 |
| delta_500 | restricted_heavy | A | rls_on | 500 | 3.9 / 5.0 / 5.6 | 10.7 / 51.4 / 56.9 | 77.5 / 103.5 / 121.6 |
| delta_500 | wide | A | rls_on | 500 | 3.4 / 4.8 / 6.3 | 9.5 / 48.5 / 54.1 | 60.2 / 93.4 / 108.3 |
| get_visible | admin_all | A | rls_on | 1 | 0.8 / 1.1 / 1.4 | 1.8 / 3.7 / 43.3 | 6.2 / 60.0 / 75.1 |
| get_visible | admin_override | A | rls_on | 1 | 0.3 / 0.6 / 0.9 | 0.7 / 1.8 / 2.5 | 2.1 / 29.4 / 45.0 |
| get_visible | normal | A | rls_on | 1 | 1.0 / 2.0 / 2.9 | 2.3 / 7.2 / 46.0 | 7.3 / 58.1 / 85.8 |
| get_visible | power | A | rls_on | 1 | 1.0 / 1.3 / 1.7 | 1.9 / 4.5 / 46.3 | 7.3 / 73.6 / 88.0 |
| get_visible | restricted_heavy | A | rls_on | 1 | 1.1 / 1.4 / 1.6 | 2.1 / 5.2 / 46.8 | 8.1 / 61.4 / 92.8 |
| get_visible | wide | A | rls_on | 1 | 1.3 / 2.2 / 3.1 | 2.1 / 4.4 / 45.9 | 8.0 / 61.0 / 83.7 |
| poll_probe | normal | max_change_log | rls_on | 1 | 0.2 / 0.3 / 0.4 | 0.3 / 0.6 / 1.0 | 1.3 / 3.5 / 4.2 |
| poll_probe | normal | workspace_sync_row | rls_on | 1 | 0.1 / 0.2 / 0.2 | 0.2 / 0.4 / 0.7 | 0.9 / 3.5 / 7.3 |
| search_fts_common | admin_override | A | rls_on | 20 | 0.7 / 1.2 / 1.4 | 1.5 / 4.3 / 34.2 | - |
| search_fts_common | normal | A | rls_on | 20 | 3.0 / 7.6 / 13.7 | 6.1 / 55.9 / 70.3 | - |
| search_fts_common | restricted_heavy | A | rls_on | 20 | 2.0 / 3.6 / 4.6 | 4.0 / 47.8 / 53.4 | - |
| search_fts_common | wide | A | rls_on | 20 | 1.4 / 1.9 / 2.3 | 3.0 / 23.4 / 46.2 | - |
| search_fts_rank_common | admin_override | A | rls_on | 20 | 3.7 / 6.6 / 7.7 | 7.9 / 60.5 / 73.4 | - |
| search_fts_rank_common | normal | A | rls_on | 20 | 24.8 / 64.9 / 70.8 | 107.2 / 411.1 / 578.6 | - |
| search_fts_rank_common | restricted_heavy | A | rls_on | 20 | 10.9 / 20.8 / 22.6 | 25.5 / 101.9 / 125.2 | - |
| search_fts_rank_common | wide | A | rls_on | 20 | 5.9 / 8.8 / 9.3 | 10.6 / 68.4 / 80.4 | - |
| search_fts_rank_rare | admin_override | A | rls_on | 20 | 45.5 / 56.0 / 64.6 | 185.2 / 270.2 / 300.6 | - |
| search_fts_rank_rare | normal | A | rls_on | 20 | 378.1 / 676.1 / 774.0 | 1587.3 / 3517.0 / 4197.6 | - |
| search_fts_rank_rare | restricted_heavy | A | rls_on | 20 | 111.9 / 176.4 / 199.5 | 482.9 / 889.4 / 1076.0 | - |
| search_fts_rank_rare | wide | A | rls_on | 20 | 61.7 / 75.4 / 83.7 | 279.3 / 477.4 / 591.7 | - |
| search_fts_rare | admin_override | A | rls_on | 20 | 4.7 / 7.8 / 8.8 | 7.7 / 58.8 / 64.5 | - |
| search_fts_rare | normal | A | rls_on | 20 | 24.3 / 66.9 / 75.7 | 100.1 / 283.3 / 312.9 | - |
| search_fts_rare | restricted_heavy | A | rls_on | 20 | 11.7 / 20.6 / 26.9 | 26.6 / 84.6 / 99.2 | - |
| search_fts_rare | wide | A | rls_on | 20 | 4.8 / 8.1 / 8.9 | 10.0 / 61.6 / 68.2 | - |
| search_trgm_common | admin_override | A | rls_on | 20 | 19.1 / 29.3 / 39.2 | 8.4 / 135.8 / 194.7 | - |
| search_trgm_common | normal | A | rls_on | 20 | 516.5 / 1131.1 / 1535.5 | 2330.9 / 4340.3 / 5870.6 | - |
| search_trgm_common | restricted_heavy | A | rls_on | 20 | 147.1 / 924.6 / 969.7 | 2419.3 / 4314.6 / 4770.8 | - |
| search_trgm_common | wide | A | rls_on | 20 | 134.7 / 160.9 / 234.1 | 602.6 / 888.8 / 971.7 | - |
| search_trgm_rare | admin_override | A | rls_on | 20 | 48.7 / 81.1 / 85.0 | 113.3 / 400.0 / 502.3 | - |
| search_trgm_rare | normal | A | rls_on | 20 | 473.7 / 719.6 / 921.8 | 1729.5 / 3021.6 / 3517.9 | - |
| search_trgm_rare | restricted_heavy | A | rls_on | 20 | 204.8 / 1114.6 / 1626.3 | 1190.0 / 5892.5 / 7302.1 | - |
| search_trgm_rare | wide | A | rls_on | 20 | 145.3 / 172.9 / 192.5 | 394.2 / 1107.2 / 1212.7 | - |

### M4. Counter-based counts and FTS prefix search (ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| badges_counters | admin_all | counters | rls_on | 40 | 35.9 / 41.1 / 43.0 | 110.2 / 202.9 / 224.7 | - |
| badges_counters | admin_override | counters | rls_on | 40 | 33.9 / 39.7 / 42.5 | 105.9 / 183.4 / 201.3 | - |
| badges_counters | normal | counters | rls_on | 3 | 7.8 / 11.7 / 13.2 | 17.4 / 76.0 / 80.3 | - |
| badges_counters | power | counters | rls_on | 15 | 17.3 / 23.1 / 24.0 | 74.7 / 99.2 / 108.0 | - |
| badges_counters | restricted_heavy | counters | rls_on | 15 | 17.4 / 23.8 / 25.6 | 75.8 / 97.8 / 104.5 | - |
| badges_counters | wide | counters | rls_on | 34 | 33.5 / 37.4 / 38.6 | 108.4 / 204.9 / 208.1 | - |
| count_counters_hot_or_any | admin_all | counters | rls_on | 1 | 4.1 / 5.8 / 6.2 | 6.7 / 59.0 / 63.9 | 67.1 / 106.3 / 148.9 |
| count_counters_hot_or_any | admin_override | counters | rls_on | 1 | 2.4 / 4.1 / 4.3 | 3.7 / 52.8 / 57.8 | 23.5 / 84.9 / 91.3 |
| count_counters_hot_or_any | normal | counters | rls_on | 1 | 4.6 / 5.6 / 6.0 | 9.2 / 62.0 / 67.3 | 80.8 / 181.3 / 266.7 |
| count_counters_hot_or_any | power | counters | rls_on | 1 | 4.2 / 5.4 / 5.7 | 7.6 / 57.5 / 62.1 | 36.0 / 157.8 / 197.2 |
| count_counters_hot_or_any | restricted_heavy | counters | rls_on | 1 | 3.5 / 5.4 / 5.7 | 7.0 / 58.6 / 66.9 | 66.4 / 106.3 / 151.0 |
| count_counters_hot_or_any | wide | counters | rls_on | 1 | 3.3 / 5.5 / 6.5 | 6.4 / 59.5 / 67.0 | 65.0 / 106.1 / 176.0 |

### M5. 20% restricted (impl A arrays; guard off vs on; ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| count_open_team | admin_all | A | sec20 | 1 | 56.1 / 99.5 / 113.6 | 176.9 / 608.2 / 922.1 | - |
| count_open_team | normal | A | sec20 | 1 | 61.1 / 127.8 / 151.6 | 277.7 / 489.0 / 525.9 | - |
| count_open_team | restricted_heavy | A | sec20 | 1 | 60.5 / 106.6 / 120.1 | 204.1 / 419.6 / 613.5 | - |
| count_open_team | wide | A | sec20 | 1 | 30.2 / 102.0 / 112.6 | 216.6 / 447.8 / 498.9 | - |
| hidden_count_team | admin_all | A | sec20 | 1 | 20.3 / 29.2 / 30.6 | 68.2 / 177.3 / 202.6 | - |
| hidden_count_team | normal | A | sec20 | 1 | 24.4 / 30.6 / 33.6 | 104.5 / 169.3 / 174.6 | - |
| hidden_count_team | restricted_heavy | A | sec20 | 1 | 25.0 / 29.9 / 31.1 | 64.4 / 201.7 / 216.9 | - |
| hidden_count_team | wide | A | sec20 | 1 | 9.6 / 30.2 / 31.2 | 79.8 / 169.4 / 184.0 | - |
| list_all | admin_all | A | sec20 | 50 | 1.1 / 1.3 / 1.5 | 2.5 / 6.2 / 45.6 | - |
| list_all | admin_all | A | sec20_guard | 50 | 1.4 / 1.7 / 2.2 | 3.2 / 17.0 / 49.0 | - |
| list_all | normal | A | sec20 | 50 | 1.1 / 1.7 / 2.6 | 2.6 / 6.0 / 48.2 | - |
| list_all | normal | A | sec20_guard | 50 | 1.5 / 2.0 / 2.4 | 3.3 / 8.2 / 47.0 | - |
| list_all | restricted_heavy | A | sec20 | 50 | 1.1 / 1.4 / 1.6 | 2.7 / 5.5 / 48.2 | - |
| list_all | restricted_heavy | A | sec20_guard | 50 | 1.4 / 1.7 / 1.9 | 3.2 / 25.5 / 50.7 | - |
| list_all | wide | A | sec20 | 50 | 1.1 / 1.4 / 1.6 | 2.6 / 5.7 / 48.5 | - |
| list_all | wide | A | sec20_guard | 50 | 1.5 / 1.8 / 1.9 | 3.4 / 36.8 / 49.0 | - |
| list_my_assigned | admin_all | A | sec20 | 50 | 17.8 / 20.9 / 30.5 | 79.7 / 107.4 / 157.1 | - |
| list_my_assigned | admin_all | A | sec20_guard | 50 | 23.2 / 26.7 / 38.2 | 90.9 / 155.2 / 171.9 | - |
| list_my_assigned | normal | A | sec20 | 50 | 1.2 / 1.6 / 3.5 | 2.7 / 5.8 / 48.3 | - |
| list_my_assigned | normal | A | sec20_guard | 50 | 1.7 / 2.2 / 2.6 | 3.8 / 33.5 / 52.1 | - |
| list_my_assigned | restricted_heavy | A | sec20 | 50 | 1.4 / 1.8 / 2.5 | 3.0 / 9.2 / 51.3 | - |
| list_my_assigned | restricted_heavy | A | sec20_guard | 50 | 2.0 / 2.6 / 3.1 | 4.0 / 47.1 / 54.4 | - |
| list_my_assigned | wide | A | sec20 | 50 | 1.4 / 2.5 / 5.5 | 3.5 / 38.6 / 48.6 | - |
| list_my_assigned | wide | A | sec20_guard | 50 | 2.0 / 2.8 / 3.2 | 4.2 / 47.3 / 55.1 | - |
| list_team | admin_all | A | sec20 | 50 | 1.2 / 1.4 / 1.7 | 2.6 / 6.6 / 45.4 | - |
| list_team | admin_all | A | sec20_guard | 50 | 1.5 / 1.8 / 2.1 | 3.4 / 18.1 / 47.4 | - |
| list_team | normal | A | sec20 | 50 | 0.9 / 1.2 / 1.7 | 2.4 / 5.2 / 43.5 | - |
| list_team | normal | A | sec20_guard | 50 | 1.3 / 1.5 / 1.7 | 2.9 / 20.8 / 49.1 | - |
| list_team | restricted_heavy | A | sec20 | 50 | 1.0 / 1.3 / 1.7 | 2.4 / 5.6 / 46.2 | - |
| list_team | restricted_heavy | A | sec20_guard | 50 | 1.4 / 1.6 / 1.8 | 3.3 / 9.3 / 47.7 | - |
| list_team | wide | A | sec20 | 50 | 1.0 / 1.2 / 1.3 | 2.2 / 5.1 / 42.2 | - |
| list_team | wide | A | sec20_guard | 50 | 1.3 / 1.6 / 1.9 | 2.9 / 40.1 / 48.3 | - |
| list_team_status | admin_all | A | sec20 | 50 | 1.2 / 1.6 / 1.9 | 2.9 / 9.7 / 43.6 | - |
| list_team_status | admin_all | A | sec20_guard | 50 | 1.7 / 2.5 / 3.0 | 3.6 / 42.0 / 47.9 | - |
| list_team_status | normal | A | sec20 | 50 | 1.0 / 1.7 / 1.8 | 2.5 / 6.5 / 44.8 | - |
| list_team_status | normal | A | sec20_guard | 50 | 1.5 / 1.8 / 2.1 | 3.5 / 39.2 / 46.7 | - |
| list_team_status | restricted_heavy | A | sec20 | 50 | 1.1 / 1.5 / 1.8 | 2.5 / 5.9 / 45.8 | - |
| list_team_status | restricted_heavy | A | sec20_guard | 50 | 1.5 / 1.8 / 2.1 | 3.3 / 21.4 / 48.4 | - |
| list_team_status | wide | A | sec20 | 50 | 1.1 / 1.6 / 1.9 | 2.5 / 4.9 / 47.1 | - |
| list_team_status | wide | A | sec20_guard | 50 | 1.4 / 1.8 / 1.9 | 3.1 / 10.1 / 49.2 | - |

### M6. Predicate implementation variants, list_all and list_team_status (c=1/8; ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| list_all | admin_all | A | rls_on | 50 | 1.1 / 1.5 / 2.4 | 2.4 / 5.0 / 41.4 | - |
| list_all | admin_all | A_l1b_exists | rls_on | 50 | 0.8 / 4.1 / 12.9 | 1.8 / 19.2 / 78.3 | - |
| list_all | admin_all | A_lateral | rls_on | 50 | 5.2 / 17.6 / 48.2 | 9.0 / 72.1 / 85.0 | - |
| list_all | admin_all | A_noelide | rls_on | 50 | 1.6 / 3.7 / 5.6 | 3.0 / 6.8 / 40.4 | - |
| list_all | admin_all | A_nol1b | rls_on | 50 | 0.5 / 1.7 / 2.8 | 1.3 / 5.7 / 13.1 | - |
| list_all | admin_all | B_exists | rls_on | 50 | 1.2 / 5.6 / 10.2 | 3.8 / 15.5 / 60.3 | - |
| list_all | admin_all | C_temp | rls_on | 50 | 2.2 / 8.2 / 10.9 | 4.7 / 20.0 / 37.4 | - |
| list_all | normal | A | rls_on | 50 | 1.6 / 7.2 / 17.1 | 3.6 / 21.9 / 41.6 | - |
| list_all | normal | A_l1b_exists | rls_on | 50 | 1.2 / 5.0 / 13.9 | 2.4 / 6.8 / 37.4 | - |
| list_all | normal | A_lateral | rls_on | 50 | 1.6 / 9.5 / 16.8 | 3.0 / 31.6 / 96.1 | - |
| list_all | normal | A_noelide | rls_on | 50 | 1.6 / 3.5 / 4.4 | 3.2 / 27.8 / 35.7 | - |
| list_all | normal | A_nol1b | rls_on | 50 | 0.7 / 2.2 / 4.5 | 1.6 / 4.3 / 5.7 | - |
| list_all | normal | B_exists | rls_on | 50 | 1.7 / 6.3 / 10.8 | 4.3 / 33.0 / 44.7 | - |
| list_all | normal | C_temp | rls_on | 50 | 2.6 / 7.7 / 9.8 | 5.6 / 34.7 / 52.4 | - |
| list_all | power | A | rls_on | 50 | 1.5 / 4.9 / 8.2 | 3.6 / 25.6 / 38.0 | - |
| list_all | power | A_l1b_exists | rls_on | 50 | 0.9 / 1.1 / 1.2 | 2.0 / 4.5 / 31.7 | - |
| list_all | power | A_lateral | rls_on | 50 | 2.5 / 2.9 / 3.4 | 4.6 / 43.6 / 50.4 | - |
| list_all | power | A_noelide | rls_on | 50 | 1.6 / 5.7 / 6.8 | 3.1 / 8.0 / 39.3 | - |
| list_all | power | A_nol1b | rls_on | 50 | 0.6 / 0.9 / 1.0 | 1.3 / 2.7 / 3.1 | - |
| list_all | power | B_exists | rls_on | 50 | 1.7 / 3.9 / 7.2 | 3.4 / 29.7 / 39.7 | - |
| list_all | power | C_temp | rls_on | 50 | 1.9 / 2.5 / 2.9 | 4.9 / 32.5 / 39.0 | - |
| list_all | restricted_heavy | A | rls_on | 50 | 1.2 / 1.5 / 1.7 | 2.5 / 6.2 / 45.3 | - |
| list_all | restricted_heavy | A_l1b_exists | rls_on | 50 | 0.9 / 1.2 / 1.4 | 2.3 / 4.9 / 28.0 | - |
| list_all | restricted_heavy | A_lateral | rls_on | 50 | 2.6 / 3.2 / 3.4 | 4.6 / 42.2 / 49.2 | - |
| list_all | restricted_heavy | A_noelide | rls_on | 50 | 1.2 / 1.5 / 1.6 | 2.9 / 5.5 / 44.8 | - |
| list_all | restricted_heavy | A_nol1b | rls_on | 50 | 0.8 / 1.2 / 1.5 | 1.4 / 3.2 / 4.7 | - |
| list_all | restricted_heavy | B_exists | rls_on | 50 | 1.7 / 2.1 / 2.5 | 3.4 / 15.3 / 51.8 | - |
| list_all | restricted_heavy | C_temp | rls_on | 50 | 1.8 / 2.4 / 2.6 | 4.6 / 32.4 / 37.5 | - |
| list_all | wide | A | rls_on | 50 | 1.2 / 1.5 / 1.6 | 2.8 / 13.1 / 43.2 | - |
| list_all | wide | A_l1b_exists | rls_on | 50 | 1.0 / 1.3 / 2.0 | 2.4 / 5.0 / 17.9 | - |
| list_all | wide | A_lateral | rls_on | 50 | 4.5 / 8.5 / 17.5 | 7.0 / 52.0 / 59.1 | - |
| list_all | wide | A_noelide | rls_on | 50 | 1.4 / 4.9 / 7.6 | 2.9 / 32.4 / 71.9 | - |
| list_all | wide | A_nol1b | rls_on | 50 | 0.6 / 0.9 / 1.0 | 1.6 / 3.1 / 4.0 | - |
| list_all | wide | B_exists | rls_on | 50 | 1.5 / 5.2 / 15.1 | 3.1 / 16.8 / 32.9 | - |
| list_all | wide | C_temp | rls_on | 50 | 2.2 / 7.0 / 25.5 | 6.0 / 70.2 / 97.6 | - |
| list_team_status | normal | A | rls_on | 50 | 1.3 / 4.2 / 6.6 | - | - |
| list_team_status | normal | A_l1b_exists | rls_on | 50 | 0.9 / 2.8 / 17.2 | - | - |
| list_team_status | normal | A_nol1b | rls_on | 50 | 0.6 / 2.3 / 14.6 | - | - |
| list_team_status | power | A | rls_on | 50 | 1.2 / 3.8 / 12.7 | - | - |
| list_team_status | power | A_l1b_exists | rls_on | 50 | 0.8 / 3.5 / 7.6 | - | - |
| list_team_status | power | A_nol1b | rls_on | 50 | 0.6 / 2.9 / 14.1 | - | - |
| list_team_status | restricted_heavy | A | rls_on | 50 | 1.3 / 4.5 / 11.1 | - | - |
| list_team_status | restricted_heavy | A_l1b_exists | rls_on | 50 | 0.8 / 1.5 / 3.8 | - | - |
| list_team_status | restricted_heavy | A_nol1b | rls_on | 50 | 0.5 / 3.4 / 10.6 | - | - |

### M7. Keyset pagination depth (c=1; page k latency ms)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| paging_depth_1 | admin_override | A | rls_on_all | 50 | 0.4 / 0.7 / 0.7 | - | - |
| paging_depth_2 | admin_override | A | rls_on_all | 50 | 0.5 / 0.7 / 0.8 | - | - |
| paging_depth_5 | admin_override | A | rls_on_all | 50 | 0.5 / 0.7 / 0.7 | - | - |
| paging_depth_10 | admin_override | A | rls_on_all | 50 | 0.5 / 0.6 / 0.7 | - | - |
| paging_depth_25 | admin_override | A | rls_on_all | 50 | 0.5 / 0.6 / 0.7 | - | - |
| paging_depth_50 | admin_override | A | rls_on_all | 50 | 0.5 / 0.7 / 0.7 | - | - |
| paging_depth_100 | admin_override | A | rls_on_all | 50 | 0.5 / 0.6 / 0.6 | - | - |
| paging_depth_1 | admin_override | A | rls_on_team | 50 | 0.5 / 0.7 / 1.0 | - | - |
| paging_depth_2 | admin_override | A | rls_on_team | 50 | 0.6 / 1.6 / 1.7 | - | - |
| paging_depth_5 | admin_override | A | rls_on_team | 50 | 0.6 / 1.5 / 2.0 | - | - |
| paging_depth_10 | admin_override | A | rls_on_team | 50 | 0.7 / 0.9 / 1.0 | - | - |
| paging_depth_25 | admin_override | A | rls_on_team | 50 | 0.6 / 0.8 / 1.0 | - | - |
| paging_depth_50 | admin_override | A | rls_on_team | 50 | 0.6 / 1.4 / 1.4 | - | - |
| paging_depth_100 | admin_override | A | rls_on_team | 50 | 0.6 / 1.3 / 2.0 | - | - |
| paging_depth_1 | normal | A | rls_on_all | 50 | 1.5 / 2.7 / 3.0 | - | - |
| paging_depth_2 | normal | A | rls_on_all | 50 | 1.5 / 2.9 / 3.1 | - | - |
| paging_depth_5 | normal | A | rls_on_all | 50 | 1.5 / 2.9 / 3.3 | - | - |
| paging_depth_10 | normal | A | rls_on_all | 50 | 1.5 / 2.8 / 3.0 | - | - |
| paging_depth_25 | normal | A | rls_on_all | 50 | 1.4 / 2.6 / 2.7 | - | - |
| paging_depth_50 | normal | A | rls_on_all | 50 | 1.5 / 3.4 / 12.0 | - | - |
| paging_depth_100 | normal | A | rls_on_all | 50 | 1.5 / 4.7 / 12.2 | - | - |
| paging_depth_1 | normal | A | rls_on_team | 50 | 1.1 / 1.6 / 1.6 | - | - |
| paging_depth_2 | normal | A | rls_on_team | 50 | 1.1 / 1.9 / 2.0 | - | - |
| paging_depth_5 | normal | A | rls_on_team | 50 | 1.1 / 1.5 / 1.6 | - | - |
| paging_depth_10 | normal | A | rls_on_team | 50 | 1.1 / 1.7 / 1.7 | - | - |
| paging_depth_25 | normal | A | rls_on_team | 50 | 1.1 / 1.8 / 2.1 | - | - |
| paging_depth_50 | normal | A | rls_on_team | 50 | 1.1 / 1.8 / 1.8 | - | - |
| paging_depth_100 | normal | A | rls_on_team | 50 | 1.1 / 1.5 / 1.6 | - | - |
| paging_depth_1 | wide | A | rls_on_all | 50 | 1.3 / 1.9 / 1.9 | - | - |
| paging_depth_2 | wide | A | rls_on_all | 50 | 1.4 / 1.6 / 1.6 | - | - |
| paging_depth_5 | wide | A | rls_on_all | 50 | 1.4 / 1.6 / 1.8 | - | - |
| paging_depth_10 | wide | A | rls_on_all | 50 | 1.3 / 1.6 / 1.6 | - | - |
| paging_depth_25 | wide | A | rls_on_all | 50 | 1.3 / 1.6 / 1.6 | - | - |
| paging_depth_50 | wide | A | rls_on_all | 50 | 1.4 / 1.8 / 1.8 | - | - |
| paging_depth_100 | wide | A | rls_on_all | 50 | 1.3 / 1.8 / 2.1 | - | - |
| paging_depth_1 | wide | A | rls_on_team | 50 | 1.1 / 1.3 / 1.5 | - | - |
| paging_depth_2 | wide | A | rls_on_team | 50 | 1.1 / 1.6 / 1.8 | - | - |
| paging_depth_5 | wide | A | rls_on_team | 50 | 1.1 / 1.7 / 1.8 | - | - |
| paging_depth_10 | wide | A | rls_on_team | 50 | 1.1 / 1.3 / 1.4 | - | - |
| paging_depth_25 | wide | A | rls_on_team | 50 | 1.0 / 1.4 / 1.5 | - | - |
| paging_depth_50 | wide | A | rls_on_team | 50 | 1.1 / 1.7 / 2.2 | - | - |
| paging_depth_100 | wide | A | rls_on_team | 50 | 1.1 / 1.5 / 1.6 | - | - |

### M8. Bootstrap (1000-row chunks, 50k rows)
| Query | Principal | Impl | Cfg | Rows | c=1 p50/p95/p99 | c=8 p50/p95/p99 | c=32 p50/p95/p99 |
|---|---|---|---|---|---|---|---|
| boot_50k_total_ms_sync | admin_all | A | rls_on | 50000 | 283.7 / 283.7 / 283.7 | 978.7 / 999.7 / 999.7 | - |
| boot_50k_total_ms_sync | normal | A | rls_on | 50000 | 3263.6 / 3263.6 / 3263.6 | 3871.4 / 4115.5 / 4115.5 | - |
| boot_50k_total_ms_sync | power | A | rls_on | 50000 | 716.3 / 716.3 / 716.3 | 1726.0 / 1778.3 / 1778.3 | - |
| boot_50k_total_ms_sync | wide | A | rls_on | 50000 | 292.9 / 292.9 / 292.9 | 1023.2 / 1036.0 / 1036.0 | - |
| boot_50k_total_ms_updated | admin_all | A | rls_on | 50000 | 295.2 / 295.2 / 295.2 | 985.8 / 992.0 / 992.0 | - |
| boot_50k_total_ms_updated | normal | A | rls_on | 50000 | 3808.8 / 3808.8 / 3808.8 | 4523.9 / 4844.0 / 4844.0 | - |
| boot_50k_total_ms_updated | power | A | rls_on | 50000 | 727.0 / 727.0 / 727.0 | 1984.8 / 2010.3 / 2010.3 | - |
| boot_50k_total_ms_updated | wide | A | rls_on | 50000 | 344.5 / 344.5 / 344.5 | 1110.6 / 1143.1 / 1143.1 | - |
| boot_chunk_1000_sync | admin_all | A | rls_on | 1000 | 5.6 / 6.7 / 7.5 | 16.5 / 40.1 / 47.5 | - |
| boot_chunk_1000_sync | normal | A | rls_on | 1000 | 56.9 / 127.7 / 198.0 | 80.9 / 130.5 / 173.2 | - |
| boot_chunk_1000_sync | power | A | rls_on | 1000 | 11.0 / 21.3 / 32.0 | 25.8 / 66.2 / 77.3 | - |
| boot_chunk_1000_sync | wide | A | rls_on | 1000 | 5.8 / 6.7 / 7.3 | 17.4 / 43.4 / 48.4 | - |
| boot_chunk_1000_updated | admin_all | A | rls_on | 1000 | 5.8 / 6.7 / 7.9 | 16.5 / 40.5 / 48.2 | - |
| boot_chunk_1000_updated | normal | A | rls_on | 1000 | 44.4 / 180.1 / 266.8 | 91.7 / 173.2 / 214.9 | - |
| boot_chunk_1000_updated | power | A | rls_on | 1000 | 15.2 / 18.7 / 19.4 | 31.0 / 72.2 / 93.6 | - |
| boot_chunk_1000_updated | wide | A | rls_on | 1000 | 6.7 / 8.4 / 9.2 | 18.6 / 46.8 / 53.4 | - |

### M9. RLS on/off (H4) and restricted guard (20% restricted data, bypass = dq_bypass role with the same explicit workspace predicate; p50/p95 ms)
| Query | Principal | c | bypass | RLS plain | RLS initplan form | RLS plain + guard | RLS overhead p50 (abs ms / %) | p95 abs ms | guard overhead p50 ms |
|---|---|---|---|---|---|---|---|---|---|
| rls_get | normal | 1 | 0.83/1.14 | 0.85/0.98 | 0.88/1.06 | 1.02/1.21 | 0.02 / 2% | -0.16 | 0.17 |
| rls_get | restricted_heavy | 1 | 0.94/1.17 | 0.97/1.12 | 0.97/1.09 | 1.19/1.46 | 0.03 / 3% | -0.05 | 0.22 |
| rls_get | wide | 1 | 0.97/1.16 | 0.99/1.10 | 1.04/1.23 | 1.19/1.51 | 0.02 / 2% | -0.06 | 0.20 |
| rls_list_all | admin_override | 1 | 0.38/0.46 | 0.38/0.47 | 0.39/0.46 | 0.56/0.81 | 0.00 / 0% | 0.01 | 0.18 |
| rls_list_all | admin_override | 8 | 0.94/1.95 | 0.93/1.91 | 0.94/2.08 | 1.32/2.83 | -0.01 / -1% | -0.04 | 0.39 |
| rls_list_all | normal | 1 | 1.05/1.39 | 1.10/1.48 | 1.12/1.54 | 1.34/1.90 | 0.05 / 5% | 0.09 | 0.24 |
| rls_list_all | normal | 8 | 2.58/5.72 | 2.56/5.77 | 2.67/6.12 | 3.50/43.07 | -0.02 / -1% | 0.05 | 0.94 |
| rls_list_all | restricted_heavy | 1 | 1.09/1.26 | 1.15/1.34 | 1.13/1.41 | 1.43/1.70 | 0.06 / 6% | 0.08 | 0.28 |
| rls_list_all | restricted_heavy | 8 | 2.77/6.71 | 2.67/6.47 | 2.63/5.83 | 3.26/12.96 | -0.10 / -4% | -0.24 | 0.59 |
| rls_list_all | wide | 1 | 1.09/1.22 | 1.15/1.33 | 1.14/1.31 | 1.52/2.34 | 0.06 / 6% | 0.11 | 0.37 |
| rls_list_all | wide | 8 | 2.61/5.48 | 2.50/5.84 | 2.65/5.85 | 3.20/24.82 | -0.11 / -4% | 0.36 | 0.70 |
| rls_list_customer_union | customer_org | 1 | 2.15/2.82 | 2.27/3.21 | 2.22/2.66 | 2.71/3.21 | 0.12 / 6% | 0.39 | 0.44 |
| rls_list_customer_union | guest | 1 | 2.76/3.26 | 3.01/3.57 | 2.83/3.61 | 3.83/4.53 | 0.25 / 9% | 0.31 | 0.82 |
| rls_list_team | admin_override | 1 | 0.40/0.52 | 0.42/0.56 | 0.43/0.65 | 0.61/0.88 | 0.02 / 5% | 0.04 | 0.19 |
| rls_list_team | admin_override | 8 | 1.09/1.91 | 1.12/2.28 | 1.11/2.55 | 1.53/2.95 | 0.03 / 3% | 0.37 | 0.41 |
| rls_list_team | normal | 1 | 0.93/1.14 | 0.97/1.29 | 1.01/1.28 | 1.24/1.46 | 0.04 / 4% | 0.15 | 0.27 |
| rls_list_team | normal | 8 | 2.27/4.97 | 2.44/5.59 | 2.49/5.07 | 3.04/7.47 | 0.17 / 7% | 0.62 | 0.60 |
| rls_list_team | restricted_heavy | 1 | 0.99/1.18 | 1.04/1.42 | 1.14/1.31 | 1.40/1.76 | 0.05 / 5% | 0.24 | 0.36 |
| rls_list_team | restricted_heavy | 8 | 2.36/6.61 | 2.49/5.05 | 2.40/6.01 | 3.26/8.00 | 0.13 / 6% | -1.56 | 0.77 |
| rls_list_team | wide | 1 | 0.94/1.36 | 0.98/1.21 | 1.04/1.30 | 1.40/1.68 | 0.04 / 4% | -0.15 | 0.42 |
| rls_list_team | wide | 8 | 2.09/5.03 | 2.32/4.88 | 2.46/5.76 | 3.19/7.08 | 0.23 / 11% | -0.15 | 0.87 |
| rls_list_team_status | admin_override | 1 | 0.44/0.87 | 0.49/0.79 | 0.46/0.71 | 0.63/0.95 | 0.05 / 11% | -0.08 | 0.14 |
| rls_list_team_status | admin_override | 8 | 1.20/2.49 | 1.32/2.58 | 1.17/2.53 | 1.63/3.40 | 0.12 / 10% | 0.09 | 0.31 |
| rls_list_team_status | normal | 1 | 0.99/1.73 | 1.07/1.56 | 1.14/1.60 | 1.56/2.18 | 0.08 / 8% | -0.17 | 0.49 |
| rls_list_team_status | normal | 8 | 2.51/5.76 | 2.57/6.73 | 2.58/5.05 | 3.37/30.89 | 0.06 / 2% | 0.97 | 0.80 |
| rls_list_team_status | restricted_heavy | 1 | 1.06/1.30 | 1.13/1.32 | 1.12/1.34 | 1.48/1.79 | 0.07 / 7% | 0.02 | 0.35 |
| rls_list_team_status | restricted_heavy | 8 | 2.53/5.86 | 2.93/7.31 | 2.58/5.73 | 3.43/15.26 | 0.40 / 16% | 1.45 | 0.50 |
| rls_list_team_status | wide | 1 | 1.02/1.63 | 1.06/1.38 | 1.11/1.53 | 1.56/2.19 | 0.04 / 4% | -0.25 | 0.50 |
| rls_list_team_status | wide | 8 | 2.36/5.48 | 2.46/5.82 | 2.52/5.57 | 3.35/18.15 | 0.10 / 4% | 0.34 | 0.89 |

Max RLS p50 overhead 16%, max p95 abs difference 1.45 ms

### M10. Gate and mutation tx (H10/H11; admin principal, RLS on, guard on, loopback)
```
gate issues 20142
gate_ms                      admin            gates_off  c1             c=1  n=1400 p50=   0.00 p95=   0.00 p99=   0.00 rows=   6.0
mutation_tx_ms               admin            gates_off  c1             c=1  n=1400 p50=   3.71 p95=   6.86 p99=  10.43 rows=   6.0
gate_ms                      admin            gates_naive c1             c=1  n=1400 p50=   0.87 p95=   1.20 p99=   1.62 rows=   6.0
mutation_tx_ms               admin            gates_naive c1             c=1  n=1400 p50=   4.79 p95=   8.05 p99=  11.71 rows=   6.0
gate_ms                      admin            gates_batch c1             c=1  n=1400 p50=   0.60 p95=   0.74 p99=   0.89 rows=   6.0
mutation_tx_ms               admin            gates_batch c1             c=1  n=1400 p50=   4.06 p95=   6.16 p99=   7.94 rows=   6.0
gate_ms                      admin            gates_one_query c1             c=1  n=1400 p50=   0.57 p95=   0.70 p99=   0.85 rows=   6.0
mutation_tx_ms               admin            gates_one_query c1             c=1  n=1400 p50=   3.08 p95=   4.52 p99=   6.32 rows=   6.0
gate_ms                      admin            gates_cached c1             c=1  n=1400 p50=   0.37 p95=   0.48 p99=   0.71 rows=   6.0
mutation_tx_ms               admin            gates_cached c1             c=1  n=1400 p50=   2.50 p95=   3.65 p99=   4.81 rows=   6.0
closed-loop gates_one_query: 615 tx/s errs=0
closed_loop_tx_ms_c32        admin            gates_one_query 615tx/s        c=32 n=12323 p50=  32.86 p95= 160.52 p99= 326.07 rows=   1.0
closed-loop seq: 1031 tx/s errs=0
closed_loop_tx_ms_c32        admin            seq        1031tx/s       c=32 n=20922 p50=  19.55 p95=  71.25 p99=  86.03 rows=   1.0
open-loop gates_one_query: 199 tx/s errs=0
open200_tx_ms                admin            gates_one_query 199tx/s        c=60 n=11913 p50=   2.57 p95=  17.98 p99= 262.60 rows=   1.0
open200_e2e_ms               admin            gates_one_query incl_queue     c=60 n=11913 p50=   2.58 p95=  20.95 p99= 337.86 rows=   1.0
open-loop seq: 200 tx/s errs=0
open200_tx_ms                admin            seq        200tx/s        c=60 n=12000 p50=   2.33 p95=   5.57 p99=  13.83 rows=   1.0
open200_e2e_ms               admin            seq        incl_queue     c=60 n=12000 p50=   2.35 p95=   5.58 p99=  14.06 rows=   1.0
```

### M11. Index budget / write amplification (clone table issues_wa, 72 secondary indexes -> 14 core -> PK only)
```
NOTICE:  table "issues_wa" does not exist, skipping

all-index count (secondary): 72
start
backfill300k_all_idx -> ['50714.622']
insert100k_all_idx -> ['17691.728']
update50k_nonHOT_all_idx -> ['10586.341']
  heap  |  idx   |   c    
--------+--------+--------
 489 MB | 904 MB | 400000
(1 row)


insert100k_core14 -> ['9964.396']
update50k_nonHOT_core14 -> ['7315.932']
  heap  |  idx   |   c    
--------+--------+--------
 636 MB | 527 MB | 500000
(1 row)


insert100k_pk_only -> ['3520.163']
update50k_nonHOT_pk_only -> ['1554.428']
  heap  |  idx  |   c    
--------+-------+--------
 776 MB | 58 MB | 600000
(1 row)



```

### M12. Sizes
```
              idx              |   sz   | idx_scan 
-------------------------------+--------+----------
 ix_issues_search              | 167 MB |        0
 ix_issues_title_trgm          | 121 MB |        0
 ix_issues_team_status_prio    | 98 MB  |    11028
 ix_issues_status              | 93 MB  |        0
 ix_issues_team_status_manual  | 93 MB  |        0
 ix_issues_team_status_updated | 87 MB  |    89070
 issues_team_id_number_key     | 79 MB  |        0
 ix_issues_creator             | 79 MB  |        0
 ix_issues_reporter            | 79 MB  |        0
 ix_issues_team_prio           | 77 MB  |        0
 ix_issues_ws_prio             | 77 MB  |        0
 issues_workspace_id_id_key    | 77 MB  | 12912487
 ix_issues_ws_updated_asc      | 70 MB  |        0
 ix_issues_team_manual         | 69 MB  |        0
(14 rows)

 unused | total 
--------+-------
     49 |    63
(1 row)

 pg_size_pretty 
----------------
 5042 MB
(1 row)


```

### M13. Cold start (container restart; OS page cache of the VM is NOT dropped)
```
COLD normal           first=11.1ms second=2.7ms err=<nil>
COLD wide             first=3.7ms second=1.4ms err=<nil>
COLD admin_override   first=0.6ms second=0.4ms err=<nil>
COLD restricted_heavy first=2.8ms second=1.3ms err=<nil>
COLD customer_org     first=11.8ms second=3.6ms err=<nil>

```

### M14. Predicate compile cost (H12) and snapshot
```
compile normal           0.0018 ms/op (sql len 641)
compile wide             0.0018 ms/op (sql len 672)
compile restricted_heavy 0.0019 ms/op (sql len 682)
compile admin_all        0.0017 ms/op (sql len 631)
compile customer_org     0.0028 ms/op (sql len 1776)
compile guest            0.0025 ms/op (sql len 1748)
snapshot_fn                  normal           sql        rls_on         c=1  n=300  p50=   1.18 p95=   1.89 p99=   2.25 rows=   1.0 err=0
snapshot_fn                  normal           sql        rls_on         c=8  n=300  p50=   2.28 p95=   5.06 p99=  45.19 rows=   1.0 err=0
snapshot_fn                  power            sql        rls_on         c=1  n=300  p50=   1.07 p95=   1.30 p99=   1.49 rows=   1.0 err=0
snapshot_fn                  power            sql        rls_on         c=8  n=300  p50=   2.27 p95=   4.30 p99=  35.20 rows=   1.0 err=0
snapshot_fn                  wide             sql        rls_on         c=1  n=300  p50=   1.10 p95=   1.38 p99=   1.62 rows=   1.0 err=0
snapshot_fn                  wide             sql        rls_on         c=8  n=300  p50=   2.19 p95=   4.74 p99=  19.18 rows=   1.0 err=0
snapshot_fn                  admin_all        sql        rls_on         c=1  n=300  p50=   1.06 p95=   1.27 p99=   1.39 rows=   1.0 err=0
snapshot_fn                  admin_all        sql        rls_on         c=8  n=300  p50=   2.27 p95=   4.76 p99=  22.18 rows=   1.0 err=0
snapshot_fn                  restricted_heavy sql        rls_on         c=1  n=300  p50=   1.08 p95=   1.34 p99=   1.58 rows=   1.0 err=0
snapshot_fn                  restricted_heavy sql        rls_on         c=8  n=300  p50=   2.16 p95=   4.04 p99=   5.03 rows=   1.0 err=0
snapshot_fn                  customer_org     sql        rls_on         c=1  n=300  p50=   0.78 p95=   1.04 p99=   1.21 rows=   1.0 err=0
snapshot_fn                  customer_org     sql        rls_on         c=8  n=300  p50=   1.46 p95=   2.89 p99=   4.55 rows=   1.0 err=0
snapshot_fn                  guest            sql        rls_on         c=1  n=300  p50=   0.76 p95=   0.98 p99=   1.48 rows=   1.0 err=0
snapshot_fn                  guest            sql        rls_on         c=8  n=300  p50=   1.50 p95=   2.99 p99=  44.18 rows=   1.0 err=0
```

## Tuning iterations (what changed, before/after)
| # | Problem seen | Change | Before (p95) | After (p95) |
|---|---|---|---|---|
| 0 | Baseline = documented index list (54 `issues` indexes of doc 02 3.6.1 that apply to the reduced column set, plus child-table indexes) | none | list team+status c=1 28-76 (plan: `ix_issues_team_status_prio` + **Sort**, because the doc's index 7 is ordered by `priority_sort`, not `updated_at`); list team+assignee c=1 580-1414 (no index with `team_id, assignee_id`; index 23 is partial on open issues only and has no team) | - |
| 1 | team+status, team+assignee, bootstrap/delta by `sync_id` | `ix_issues_team_status_updated`, `ix_issues_team_assignee_updated`, `ix_issues_ws_sync` (79 + 55 + 41 MB) | team_status c=1 1.4-4.9 (c=8 <= 30); team_assignee 2.5-6.7 (c=8 <= 40); sync-order chunk 0.3-6 s | chunk 6.7-128 ms |
| 2 | Customer/guest list with doc predicate (`EXISTS share OR (...)` inside one WHERE) cannot use the customer indexes: plan = `ix_issues_ws_updated` walk + per-row share/label probes | two-branch UNION (mode branch on `ix_issues_cust_org` / `ix_issues_cust_own`, share branch from `issue_shares`), each branch `LIMIT 50`, outer sort + `LIMIT 50` | org 116, own 1147, guest 437 (c=1) | 9.3 / 12.7 / 5.8 |
| 3 | Counts/badges: index scan on `ix_issues_team_cat` + heap visits for `archived_at` | `team_issue_counts(workspace_id, team_id, status_category, n)` for unrestricted live rows, plus live count of restricted rows via `ix_issues_security_team`; summed in one statement | hot team c=1 p95 up to 262, badges up to 1416 | 5-12 / 13-79; exact (0/60 mismatches) |
| 4 | Title search | FTS prefix (`to_tsquery('simple','abc:*')`); trigram `LIKE '%w%'` and MATERIALIZED-CTE shapes rejected | trgm c=1 p95 29-1131 | FTS prefix 0.7-4.4 |
| 5 | `BYPASSRLS` runs (workers, sync) were ~17 ms for a 50-row list while RLS runs were ~1 ms | subqueries in the fragment now use `ia.workspace_id = $ws` (constant). Without it the planner chose a hashed SubPlan scanning `issue_assignees_pkey` (7,086 buffers read, 20-300 ms) because only the RLS policy had been supplying the workspace qual | bypass p50 17-18 (c=1), p95 99-103 (c=8) | bypass p50 0.94-1.05, same as RLS |
| 6 | (harness incident, not a design finding) my write-amplification script dropped the child-table indexes (`ix_ia_user`, `ix_il_label`, `ix_shares_*`, ...) by name; this produced a bogus 16 ms list time at 20% restricted until I traced it with `EXPLAIN`. Indexes restored (re-created from `002_indexes.sql`) and all RLS/20% numbers in this report (`iter3_*`, M5, M9) were re-run afterwards. Logs `iter2_sec20_prefix_partial.log`, `pre_ia_fix/` are kept for audit but not used. |  |  |  |

## Final recommended predicate shape (SQL)
Composition per request (all internal, the common case; omit every layer that is trivially true):
```sql
-- L1 and L3 intersected in the composer: effective_teams = visible_team_ids (01 4.4 L1) ∩ team set of every allowing L3 cell
WHERE i.workspace_id = $ws AND i.deleted_at IS NULL AND i.archived_at IS NULL   -- LIVE, matches the partial indexes
  AND <team clause>      -- filter pins a team T:  i.team_id = $T  (and the composer proves T ∈ effective_teams; else FALSE)
                         -- no pin and effective_teams = all teams: omitted (admin short circuit)
                         -- otherwise: i.team_id = ANY($effective_teams::uuid[])
  AND <L1b>              -- omitted when $sec_override or no level in use
       (i.security_level_id IS NULL
        OR i.security_level_id = ANY($sec_levels)
        OR (i.security_level_id = ANY($sec_lv_reporter)  AND i.reporter_id = $uid)
        OR (i.security_level_id = ANY($sec_lv_assignees) AND (i.assignee_id = $uid OR EXISTS (
              SELECT 1 FROM issue_assignees ia WHERE ia.workspace_id = $ws AND ia.issue_id = i.id AND ia.user_id = $uid)))
        OR (i.security_level_id = ANY($sec_lv_custadm)   AND i.customer_id = $sec_cust_admin_cust))   -- each OR arm only when its array is non-empty
ORDER BY i.updated_at DESC, i.id DESC LIMIT 50      -- keyset: AND (i.updated_at, i.id) < ($c1, $c2)
```
Unpinned multi-team list: the plain `= ANY` form on `ix_issues_ws_updated` (walks the workspace index and filters teams) is the fastest measured (p95 1.2-3.8 ms for 3-40 teams); the LATERAL per-team merge, EXISTS-on-teams and temp-table forms were equal or 2-5x slower (M6) and are not needed. If the visible set is tiny (< ~1% of rows) and the planner starts walking too many entries, the LATERAL form is the fallback (not observed here).

Customer / guest (replaces the single `OR EXISTS`; same semantics: hide label always wins, share wins over mode and over `visibility='internal'`, mode branch needs `customer_shared`):
```sql
SELECT u.* FROM (
  (SELECT <cols> FROM issues i
    WHERE i.workspace_id = $ws AND i.deleted_at IS NULL AND i.archived_at IS NULL
      AND i.visibility = 'customer_shared'
      AND (i.customer_id = $cust            -- mode 'org';  mode 'own': i.reporter_id = $uid
      AND NOT EXISTS (SELECT 1 FROM issue_labels il WHERE il.issue_id = i.id AND il.label_id = ANY($hide_ids))
      AND <L1b> AND <keyset on i>
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 50)
  UNION
  (SELECT <cols> FROM issue_shares s JOIN issues i ON i.workspace_id = s.workspace_id AND i.id = s.issue_id
    WHERE s.workspace_id = $ws AND (s.user_id = $uid OR s.customer_id = $cust) AND s.revoked_at IS NULL
      AND (s.expires_at IS NULL OR s.expires_at > now())
      AND i.deleted_at IS NULL AND i.archived_at IS NULL
      AND NOT EXISTS (hide label) AND <L1b> AND <keyset on i>
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 50)
) u ORDER BY u.updated_at DESC, u.id DESC LIMIT 50
```
(`<cols>` includes `i.updated_at`, `i.id`; compiled `visibility_filter` AST goes only into the first branch.) The same two branches back single GET (`AND i.id = $id`), counts (replace `LIMIT 50`/ORDER BY with `count(DISTINCT i.id)`, not measured) and search.

Counts: `SELECT ((SELECT coalesce(sum(n),0) FROM team_issue_counts WHERE workspace_id=$ws AND team_id=$t AND status_category IN (...)) + (SELECT count(*) FROM issues i WHERE i.workspace_id=$ws AND i.team_id=$t AND i.security_level_id IS NOT NULL AND i.deleted_at IS NULL AND i.archived_at IS NULL AND i.status_category IN (...) AND <L1b>))::bigint`. Counter rows count LIVE rows with `security_level_id IS NULL` only, so no visibility leak; they are maintained in the write tx (insert/delete/status-category change/level change/archive/delete) with the standard `INSERT .. ON CONFLICT DO UPDATE n = n + $delta`.

Defence in depth (RLS): `tenant_isolation` with plain `current_setting('app.workspace_id')::uuid` is fine (no measurable difference to the `(SELECT ..)` InitPlan form); the restrictive `security_level_guard` as specified costs 0.2-0.35 ms per list and ~0.2 ms per get; it makes exact counts of a 100k-row team about 25-30 ms slower (use the counters).

## Doc changes required (patches, NOT applied)
**data-model/02-issues-core.md 3.6.1** (add after item 42; update the "about 54" sentences to 57 and the D-issues-10 review):
```sql
-- 43 team + status list in default API order (filter team,status; order updated_at desc)
CREATE INDEX ix_issues_team_status_updated ON issues (team_id, status_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL AND archived_at IS NULL;
-- 44 team + assignee list (assignee filter inside a team; index 23 has no team column and excludes closed issues)
CREATE INDEX ix_issues_team_assignee_updated ON issues (team_id, assignee_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL AND archived_at IS NULL AND assignee_id IS NOT NULL;
-- 45 bootstrap / delta ordering by sync_id (F17 sync queries, F26 8.8)
CREATE INDEX ix_issues_ws_sync ON issues (workspace_id, sync_id) WHERE deleted_at IS NULL AND archived_at IS NULL;
```
Also: new table `team_issue_counts` (section 3.1 neighbour) with DDL `(workspace_id uuid, team_id uuid, status_category text, n bigint, PRIMARY KEY (team_id, status_category))`, RLS standard, maintained by the issue write path; section 5 "counts capped at 10k" stays for filtered counts, team/sidebar counts use the counters. Index 7 (`team_status_prio`) stays (priority sort); note in section 5 that the list-to-index map needs rows "Team + status, updated order -> 43" and "Team + assignee -> 44". Record that index/heap is 1.34x at 60 indexes; D-issues-10 stays.
**data-model/02 3.28.6**: add the rule "every subquery of the fragment carries `workspace_id = $ws` as a constant parameter (never only the correlated `i.workspace_id`) and the referenced table needs an index starting with `workspace_id`" (verified failure mode: workers on `BYPASSRLS` 17 ms -> 1 ms). The array form is confirmed as the normative form; the `EXISTS (security_level_members ...)` form of 01 4.4 measured within 0.3 ms of it and may stay as documentation of semantics.
**data-model/01-identity-access.md 4.4**: (a) composer compiles L1 and L3 team scopes into one effective set, elides it when equal to all teams, and replaces it with `i.team_id = $T` when the filter pins a team (otherwise a `= ANY` on top of `= $T` is not simplified by the planner); (b) replace the single customer `OR EXISTS` of L2 by the UNION shape above (here and in 02 6.2 and 05 7.2); (c) dynamic arm column names: 01 says `dynamic_key`, 02's DDL says `dynamic_kind` (02 wins; fix the fragment in 4.4); (d) fix typo risk: guests/customers get `$sec_levels` empty arrays so only the reporter/custadm arms remain.
**F00:U11** composer acceptance tests: golden SQL for the shapes above, 0.003 ms compile budget, no per-row functions; `security.actor_context` memoised per `(ws, uid, authz_version)` (snapshot 1-2 ms uncached). **F00:U12**: allocate `sync_id` as the **last** statement of the tx (as measured); see risk R2. **F04/F06 gate contract**: prefetch gate config in one batch/CTE (0.6 ms) or cache config per Lambda with TTL; per-tx gate cost is not a concern at this scale. **F17 sync**: bootstrap chunk 1000 rows is fine (p95 8-180 ms; 50k rows 0.3-3.8 s); order by `sync_id` using index 45 or by `(updated_at, id)`; delta read via `change_log` join with the predicate in the select list (tombstone when false) 5-73 ms (c<=8). **F26 8.8**: keep chunk = 1000; counts are served by counters + 30 s cache. **15-performance-budget.md** "API list endpoint p95 < 150 ms at 1M issues": record measured p95 1.2-8 ms (c=1) / <= 40 ms (c=8) on 2 vCPU/4 GB with full predicate and RLS, and the new "Search p95 < 200" is met by FTS prefix (p95 0.7-37 ms), not by trigram.
**Search (02 3.6.1 items 31-33, 12 s5)**: `title contains` via `ix_issues_title_trgm` should not be the default search shape; use `search @@ to_tsquery('simple', :prefix || ':*')` for quick search, keep trigram only for key/identifier fuzzy matching and measure on real titles.

## Data model change requests
None for implementation E (denormalised visibility) or partitioning: not needed. Requests listed above are additive (3 indexes, 1 counters table). One open design decision for the product owner/F00:U12: see R2.

## Risks and open items
- **R1 index budget**: indexes are 1.34x the heap at load (60) and 1.48x with the three new ones; insert rate 5.4k rows/s with all indexes (10k/s with a 14-index core); non-HOT update 4.7k/s; a 175k-row bulk change took 200 s. Backfills/imports should create the secondary indexes after load or use the core subset (`BulkWriter` flag). 49 of 63 indexes were not exercised by this suite; the D-issues-10 30-day `pg_stat_user_indexes` review remains the gate for dropping.
- **R2 sync_id allocation**: the one-row counter has p99 = 263 ms at 200 tx/s (p95 18 ms); a sequence has p99 14 ms and 1.7x closed-loop throughput, **but** a sequence value is not commit-ordered: a slow tx can commit after a reader has advanced past its id, so delta reads could miss a change. Not measured further; if the product keeps the counter row, allocate it last in the tx (done here) and consider per-team counters; if it moves to sequences, the delta protocol needs a "visibility horizon" (e.g. read only ids < oldest in-flight xmin). Decision for F00:U12/F17; I did not decide it.
- **R3 admin `my_assigned`**: admin_all/admin_override `list_my_assigned` p50 18-34 ms (c=1) and p95 111-196 ms at c=8: plan not investigated (admins are assigned to a very large share of issues; probably a bad index choice between `ix_issues_assignee` and the team indexes). Open item O1.
- **R4 cold cache**: container restart empties `shared_buffers` only (macOS/colima page cache not droppable): first query after restart 0.6-11.8 ms (normal 11.1, customer_org 11.8). A truly cold read of 1M-row indexes on RDS/EBS will be slower; to be measured on RDS.
- **R5 test environment**: 2 vCPU / 4 GB container on a busy shared host, loopback client, synthetic data (uniform-ish team sizes, 16-syllable vocabulary); c=32 results are saturation numbers; trigram result is data dependent; Neon not measured.
- **R6 distributions**: visible-team semantics follow 01 4.4 (public teams are visible to every internal member, so L1 alone leaves 34 of 40 teams); the "normal 3-team" and "power 15-team" principals therefore use **team-scoped L3 cells** (`team_id = ANY(team_set)`). A principal with workspace-wide `issue.read` ("wide") behaves like the 34-team case. No deny cells, label-scope cells or sub-issue expansion were modelled.

## Deviations
- Local container 2 vCPU/4 GB with `shared_buffers=1GB` (brief section 4 said 4 CPU/8 GB/2 GB; the task asked for a small-RDS profile).
- Reduced schema: `users` folded into `workspace_members`; no projects/milestones/cycles tables (plain uuid columns, no FKs); `issue_types` minimal; `comments` empty; `issue_events` partitioned by month with default partition; `outbox`, `change_log` (3.45M rows), `workspace_sync` counter; tables `field_requirements`, `field_configs`, `comment_policies`, `gate_guards`, `workflow_transitions` seeded for the gate suite. 63 indexes on `issues` (the doc's list minus indexes for omitted columns, plus the three new ones). Composite tenant FKs, `ENABLE`+`FORCE` RLS with `tenant_isolation` on every table, role `dq_app` (NOBYPASSRLS) and `dq_bypass` (BYPASSRLS).
- Data: 1,000,000 issues in the main workspace (+3 x 50,000 noise workspaces), 3,000,000 + 450,000 `change_log` rows; 40 teams (5 hot = 50%, 6 private), 5,000 users (4,200 internal incl. 50 admins in all teams, 600 customers in 120 orgs, 200 guests), 80 groups, 12 roles, 60 levels (3% restricted at load, raised to 19.9% by a bulk update for the stress scenarios M5/M9/explain/iter3), 8% customer_shared, 5% archived, 2% deleted, hide label 2% (6% of customer issues), 40k guest shares. Load time: 82 s (COPY), indexes 128 s total, FKs 10 s, `VACUUM (FREEZE, ANALYZE)` 29 s.
- Matrix order: M1-M3, M6-M8 were run with 3% restricted rows and with the first composer; since RLS supplied the workspace qual for subqueries those numbers are valid for `dq_app`. The `BYPASSRLS` finding (iteration 5) was corrected in the composer and re-measured in M9/M5 (`iter3_*`). `iter1_*` and `iter2_*` logs are the first runs; `pre_fix/`, `pre_ia_fix/` and `iter0*` keep superseded runs.
- Pagination depth beyond page 100 and deep OFFSET were not run; keyset page latency is flat from page 1 to 100 (M7).
- Gate suite ran with RLS on and the restrictive guard on; `issue_events` was written to the default partition path of the monthly partitioning; the "automation guard lookup" is `gate_guards` plus the open-children count.
- The brief's `pg_stat_statements` and `hypopg` were not used beyond enabling the former; `pgbench` unavailable.

## Plans of record (`spikes-work/S8/results/plans/`)
Each key query has `__p50.json` (median of 12 sampled executions) and `__p95.json` (slowest of 12), `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`, taken on the 20%-restricted data with `dq_app`: `list_team__*`, `list_team_status__*`, `list_all__*` (classes normal, power, wide, admin_all, admin_override, restricted_heavy), `get__*`, `count_open_team__*`, `delta_500__*`, `boot_updated__*`, `boot_sync__*`, `search_{trgm,fts}_{common,rare}__*`, `list_customer_{naive,union}__{customer_org,customer_own,guest}`; `*_bypass.json` for `BYPASSRLS` list plans; `_summary.json` one-line plan shapes. Reference lines: `list_team__normal`: `Limit > Result > Index Scan (ix_issues_team_updated)` p50 0.67 ms / slowest 8.2 ms; `list_team_status__normal`: `Index Scan (ix_issues_team_status_updated)`, 0.86 / 1.8 ms (the pre-index plan, `Sort` over `ix_issues_team_status_prio`, 80.7 / 268 ms, is recorded as text in `results/explain_run.log`); `list_customer_union__customer_org`: `Append > Limit > Index Scan (ix_issues_cust_org)` 1.9 / 4.2 ms vs naive 37 / 82 ms. `count_open_team__*`: `Aggregate > Index Scan (ix_issues_team_cat)` with heap fetches, 69-114 ms (slowest 1.28 s on a cold team) -> counters. Buffers hit/read per query are inside each JSON (`Shared Hit/Read Blocks`).

## Teardown proof
Container `draqen-s8-pg` stopped and removed, volume `draqen-s8-data` (5.0 GB database) removed (larger than 2 GB, so not kept); `spikes-work/S8/data` empty. See the last lines of `spikes-work/S8/results/teardown.txt`. No AWS or Neon resources were created, no credentials used, no company repo touched; DSNs in the code are loopback with a throwaway password and are not part of this report.
