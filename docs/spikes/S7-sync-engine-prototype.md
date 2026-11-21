# S7: Sync engine prototype (bootstrap + delta + local query worker, 100k issues)

Wave 0 addition. Time box 4 days. Read `README.md` "Common rules" first. Sources: ADR-012 (all items), `features/F26` sections 2.3 (tiers), 8.2 (IndexedDB schema, store sizes), 8.3-8.8 (pipeline, hybrid transport, partial scope), RULE-13, RULE-22, RULE-23, `features/F17` (bootstrap/delta protocol, `GET /v1/sync/bootstrap`, `GET /v1/sync`), `15-performance-budget.md`.

## 1. Goal
Prove the local-first sync design performs at scale in a real browser: a bootstrap of 100,000 synthetic issues (plus metadata) stored in IndexedDB and held in worker memory, incremental delta apply, and a Web Worker query engine evaluating filter/sort/group over the local data with windowed results for a virtualised list. Measure memory, IndexedDB size and query latency; choose worker vs main thread and Dexie vs raw IndexedDB.

## 2. Why it matters
ADR-012 promises "no spinner for local data", open-issue < 100 ms and 60 fps lists, with planning numbers (~1.1 KB/issue memory, ~600 B JSON, 50k issues ~ 55 MB heap, ~30 MB IDB, cap `max_issues` 50k, 250 MB IDB, 120 MB engine heap). Those numbers are untested and the default cap, tier design and library choices (open items in ADR-012 "Open") depend on them. Blocks `F26:F26-U10`..`U16` (IDB wrapper, engine host, adapters, bootstrap, delta, query-engine host), `F26:F26-U15`, `F17:F17-U14`/`U15`/`U31`, `F04:F04-U33`.

## 3. Hypotheses and thresholds
Dataset: 100,000 issues (and the 50,000-issue desktop cap config run), generator spec in section 5. Browsers: Chromium (primary, CI), Firefox and WebKit (functional + timing, relaxed x2 thresholds). Hardware reference: the session's machine; also run Chromium with CPU throttling 4x (CDP `Emulation.setCPUThrottlingRate`) as a "mid-range laptop" proxy.
| ID | Hypothesis | Pass threshold (Chromium, unthrottled) | 4x throttled |
|---|---|---|---|
| H1 | Bootstrap download + decode + apply of 100k issues (gzip NDJSON chunks of 1,000, 4 parallel) from a local mock server with 20 ms RTT | wall <= 30 s total; first usable list (first 5 chunks) <= 2 s; main-thread long tasks > 50 ms: 0 | <= 90 s; first list <= 6 s |
| H2 | IndexedDB size for 100k issues + metadata | <= 120 MB (planning 60 MB; cap 250 MB) | n/a |
| H3 | Worker heap (engine in-memory issues + indexes) | 100k: <= 240 MB; 50k: <= 120 MB (ADR-012 item 9, F26 8.8); measured with `performance.measureUserAgentSpecificMemory()` or CDP `HeapProfiler`/`Performance.getMetrics` | n/a |
| H4 | Cold open from IDB (no network), 50k issues | worker hydrated and first list painted <= 1.5 s; 100k <= 3 s | <= 6 s; <= 12 s |
| H5 | Query latency in worker, filter AST (status in {...} AND assignee = me AND label in {...}) | 50k: p95 <= 30 ms; 100k: p95 <= 60 ms; (selective filter returning ~200 rows) | x4 |
| H6 | Sort + group (group by status, sort by updated desc) producing a windowed slice of 50 rows + group counts | 100k: p95 <= 100 ms; slice fetch for scroll (rows N..N+50) p95 <= 5 ms | x4 |
| H7 | Free-text "search in view" over title (substring/prefix) | 100k: p95 <= 80 ms | x4 |
| H8 | Delta apply | 500 changes (mix create/update/delete/tombstone) applied in one transaction: p95 <= 50 ms to memory, IDB commit <= 150 ms; no long task > 50 ms on main; main-thread patch (Redux batch) <= 8 ms | x4 |
| H9 | Optimistic mutation round trip | local apply to visible store update <= 16 ms (next frame); mutation row persisted before send; replay of 200 queued mutations after reload <= 2 s | x4 |
| H10 | 60 fps scroll | 10k-row virtualised list fed by worker windows: p95 frame time <= 16.7 ms, dropped frames < 2% over a 10 s scripted scroll (Chrome trace) | <= 33 ms, < 10% |
| H11 | Worker vs main thread | report the break-even; ADR-012 open item: for <= 5k issues main-thread engine allowed if its query p95 is within 2x of worker and long tasks 0 | |
| H12 | Dexie vs raw IDB wrapper | raw wrapper at least 10 KB gz smaller; bulk write of 100k rows no more than 1.5x slower than Dexie; pick the one that meets H1/H2 with the smaller bundle (cross-check S5 17 KB slice) | |
| H13 | Quota and eviction | simulated quota error (fill via a big blob / `navigator.storage` estimate stub) switches to `degraded` memory-only without exception; LRU eviction at `max_issues` keeps tier 1-2 rows; behaviour per RULE-22/23 | |
| H14 | Multi-tab | two tabs: exactly one leader (Web Lock), follower applies broadcast deltas within 100 ms p95 and does not write entities to IDB | |
| H15 | Resync | server returns `410 sync_expired`: re-bootstrap path completes and replaces local data atomically; no mixed old/new rows visible | |

## 4. Environment
Node >= 20, pnpm, Vite, TypeScript, Playwright (chromium, firefox, webkit), a mock server (Node `fastify` or Go) serving `/v1/sync/bootstrap` and `/v1/sync` from generated data on localhost with injected 20 ms latency and gzip. Optional libs: `dexie`. No AWS, no Docker, no Neon. Disk 2 GB. Machine RAM >= 16 GB; close other heavy apps during runs; run each measurement 5 times and report median and worst.

## 5. Procedure
1. `spikes-code/S7/{generator,server,client,bench,results}`.
2. **Data generator** (`generator/gen.ts`, seeded PRNG `mulberry32(seed=7)`; output NDJSON gzip chunks of 1,000 rows plus `meta.json`):
   - Workspace: 40 teams (each 10-30 statuses grouped in 5 categories, via 6 workflows), 2,000 users, 300 labels, 12 issue types, 150 projects, 60 cycles, 25 custom fields (10% of issues have 1-3 custom values).
   - 100,000 issues: `id` uuid (v7-like sortable), `identifier` (`TEAM-123`), `team_id` (Zipf weights: top 5 teams hold 50%), `status_id`, `priority` 0-4 (10/15/40/25/10%), `assignee_id` (70% assigned; Zipf over 400 active users), `creator_id`, `project_id` (60%), `cycle_id` (30%), `parent_id` (10%), `labels` 0-4 (mean 1.3), `title` (4-12 words from a 5,000-word synthetic vocabulary, mean 62 chars), `estimate`, `due_date` (30%), `created_at` over 3 years, `updated_at` skewed recent (30% in last 90 days), `version`, `sync_id` monotonic, `completed_at` for done statuses (50% done), `archived` 5%, plus list-weight fields only (no description body; description is lazy). Target JSON ~600 B/row as in F26 8.2.
   - Delta stream: generator also emits 20 batches of 500 changes (60% update status/assignee/priority, 20% create, 10% delete, 10% tombstone `access_revoked`) with increasing `sync_id`.
3. **Server** `server/`: `GET /v1/sync/bootstrap?scope=...&cursor=` (chunk manifest then chunk fetch, `Content-Encoding: gzip`), `GET /v1/sync?since=` (batch deltas), `POST /v1/issues/mutate` (accepts, echoes with `sync_id`, 5% injected conflicts), configurable 20 ms latency, `410` on request.
4. **Client engine** `client/` (implement per F26 8.2-8.8, minimal but real): `idb.ts` (two implementations: Dexie and raw IDB wrapper behind one interface; stores `meta`, `issues`, `teams`, `statuses`, ..., `mutations`), `worker.ts` (engine: entity maps, indexes by team/status/assignee/project/cycle/label as `Map<id, Set<issueIdx>>` or typed arrays with bitsets, filter AST evaluator, sort (precomputed sort keys for `updated_at`, `priority`, `created_at`), group + counts, windowed result API `query(filter, sort, group) -> {handle, total, groups}` and `window(handle, start, end) -> rows`), `bootstrap.ts` (chunk fetch with 4 parallel, `DecompressionStream` where available, apply batches of 1,000 per IDB transaction with `last_sync_id`), `delta.ts`, `mutations.ts` (queue persistence, `Idempotency-Key`, overlay), `leader.ts` (Web Locks + BroadcastChannel), `store.ts` (RTK `createEntityAdapter` slice receiving windowed rows only, plus a naive "all in Redux" variant for comparison in H3/H10).
   Same-file-size discipline is not required in the spike; keep each module <= 300 lines.
5. **Bench harness** `bench/` with Playwright: scenarios B1 bootstrap, B2 cold open, B3 queries (list of 12 canned filters x 3 sorts x 3 groupings, 50 runs each, in worker via `performance.now()` inside worker), B4 delta apply (20 batches), B5 optimistic mutation, B6 scroll (10k-row virtual list fed by `window()`, trace with `page.tracing`), B7 quota, B8 multi-tab, B9 410 resync. Memory: after each phase call `performance.measureUserAgentSpecificMemory()` (requires cross-origin isolation: serve with COOP/COEP) and also Chromium `--enable-precise-memory-info`; record heap of worker and page separately. IDB size: `navigator.storage.estimate()` and Chromium `Storage.getUsageAndQuota` via CDP, minus Cache Storage.
6. Run matrix: datasets {50k, 100k} x implementations {worker+Dexie, worker+rawIDB, main-thread+rawIDB} x browsers (Chromium full; Firefox/WebKit B1-B4 only) x CPU {1x, 4x} for Chromium.
7. Vary serialization: JSON rows vs columnar arrays per chunk (record IDB size and apply time; adopt columnar only if it improves H1 or H2 by >= 25%).
8. Note the exact worker postMessage payload sizes for windows (structured clone vs `Transferable` typed arrays) and the cost per 50-row window.
9. Report; promote `idb.ts`, `worker.ts` query evaluator and generator spec as references for `F26:F26-U10`, `U13`, `U14`, `U16`.

## 6. Measurements to record
| Dataset | Impl | Browser | CPU | Bootstrap total s | First list s | Cold open s | IDB MB | Worker heap MB | Page heap MB | Long tasks > 50 ms | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 50k | | | | | | | | | | | |
| 100k | | | | | | | | | | | |
Query latency table: query id, filter, sort, group, rows matched, p50, p95, p99 ms (50k and 100k). Delta table (batch size, memory ms, IDB ms, main patch ms). Scroll table (p50/p95 frame ms, dropped %). Library table (Dexie vs raw: gz KB, bulk write ms, read ms). Quota/eviction/multi-tab/resync pass-fail.

## 7. Time box and deliverables
4 days: d1 generator + server + IDB layers + bootstrap (H1, H2), d2 worker query engine (H5-H7, H11), d3 delta, mutations, leader, scroll, quota (H8-H10, H13-H15), d4 matrix runs, Firefox/WebKit, report. Deliverables: `reports/S7-report.md`, `spikes-code/S7/` with generator and bench harness (promoted as the seed generator tier `medium` for F27/testing), recommendations block for ADR-012 defaults.

## 8. Decisions per outcome
| Outcome | Decision and doc changes |
|---|---|
| H1-H10 pass at 100k | Keep ADR-012 defaults (`max_issues` 50k desktop, 250 MB IDB); optionally raise desktop cap to the measured safe point (e.g. 100k) as a setting default; replace planning numbers in F26 8.2/8.8 with measured ones. |
| H3 or H2 fails at 100k, passes at 50k | Keep cap 50k; set `sync.max_issues` desktop 50k firm, mobile 15k, adjust mobile cap if 4x-throttled results fail; document that 100k is server-driven beyond tiers (already F26 8.8). |
| H3 fails at 50k | Reduce per-issue footprint: columnar typed arrays for indexed fields, drop persisted denormalised strings, lazy title index; if still failing cap = 25k and note in F26 8.8, F17 manifest tiers. Re-run once. |
| H1 fails (bootstrap too slow) | Raise chunk parallelism/size, columnar format, server-side pre-gzipped chunk cache; drop default `scope_days` 90 -> 30 (setting) so first-run is smaller; progressive tiers T1-T3 first (already designed). Update F17 `bootstrap` manifest and F26 8.8. |
| H5-H7 fail | Add bitset indexes/precomputed sort keys; for search-in-view use a trigram or prefix index built lazily; if still failing, fall back to server query above 25k issues for that operation (documented partial-merge policy 8.5.6). |
| H10 fails | Move materialisation to windows only, `Transferable` typed arrays, `content-visibility`; if still failing keep rows to <= 5 fields per cell render. |
| H11 shows main thread within 2x for <= 5k | Allow `engine.mode=inline` for small workspaces and customers (F26 U11 already has inline engine); otherwise worker only. |
| H12 | Choose the library per rule; update S5 sync slice (17 KB) and F26-U10. |
| H13-H15 fail | Blockers: fix in the engine design before `F26:F26-U10` starts; record in F26 RULE-13/22/23/25. |
| Whole design fails H3 + H5 even after fixes | ADR-012 downgrades to "server-driven lists with a local cache of recent items" (scope cut, product owner decision): set `sync.max_issues` 10k, rely on server queries; list in report as NO-GO for local query at scale. |

## 9. Cost cap, cleanup, safety
- Cost $0 (local). Disk: generator output < 600 MB; browser profiles in temp dirs.
- Cleanup: delete Playwright user-data dirs and IDB test databases (`indexedDB.deleteDatabase`), keep `results/*.json` and the generator; stop the mock server.
- Safety: synthetic data only (no real names; generated placeholders), never import real Linear/Jira exports; run browsers headless on temp profiles, not on the user's profile; do not write into `draqen-ui`.

## 10. Report template (`reports/S7-report.md`)
```
# S7 Sync engine prototype report
Date / session / machine (CPU, RAM, OS) / browser versions / library versions:
## Verdict: GO | GO-WITH-LOWER-CAP (<n>) | NO-GO(local query)
## Hypotheses H1..H15         id | measured | threshold | PASS/FAIL/NOT MEASURED (1x and 4x)
## Measurement tables (section 6)
## Library and architecture choices (Dexie vs raw, worker vs main, JSON vs columnar) with numbers
## Recommended ADR-012 defaults (max_issues, scope_days, chunk size, parallelism, IDB cap)
## Deviations / BLOCKED
## Doc changes required (ADR-012, F26 8.2/8.8, F17 bootstrap, 15-performance-budget)
## Reusable artifacts promoted (generator, query evaluator, bench)
## Cleanup confirmation
```
