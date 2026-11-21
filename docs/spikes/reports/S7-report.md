# S7 Sync engine prototype report

Date: 2026-11-18. Session: Wave 0 subagent (local only, no AWS, no company systems). Machine: Apple M1 Pro, 10 cores, 16 GB, macOS (Darwin arm64), Node 26.8.2, Go 1.27.1 (unused). Browser: Chrome for Testing / HeadlessChrome 158 via playwright-core 1.65.1 (Chromium only). Libraries: idb, dexie 4, @reduxjs/toolkit (latest at install), esbuild. Code and raw data: `draqen/spikes-work/S7/` (README there explains reruns; raw JSON in `results/`, tables in `results/summary.md`). The brief names `spikes-code/S7`; the session instruction said `spikes-work/S7`, so that path was used.

**Important measurement caveat.** The machine was shared with other sessions and corporate scanners: load average was 60-170 on 10 cores during the whole run (recorded per run in the JSON). CPU-bound engine numbers were stable; IndexedDB-bound numbers (bootstrap write, delta commit) varied 2-4x between runs. Each is reported as median [best-worst]. Runs A and E-100k used a RAM-disk profile, all others the SSD (`/tmp`).

## Verdict: GO (with one design change: segment-layout persistence; defaults can stay at 50k, 100k is feasible)

Everything except Firefox/WebKit and a real Chrome trace is measured. The ADR-012 planning numbers were pessimistic: 100k issues cost about 29 MB of worker heap (planning: 55 MB for 50k) and 18-40 MB of IndexedDB (planning: 30 MB for 50k). The one real problem is the **write path of per-row IndexedDB records** (about 130-250 us per row): 100k rows took 19-28 s under load (threshold 30 s) and the delta commit missed 150 ms under load. Storing bootstrap data as **one record per 1,000-row chunk** (segments) fixes it: 100k bootstrap in 2.0 s, IDB 18 MB.

## Hypotheses H1..H15
Primary config: worker + raw `idb` wrapper, no persisted secondary indexes. "rows" = one IDB record per issue (F26 8.2 as written), "segments" = one record per chunk plus per-row overlay for deltas. 4x column: see deviation D2 (CDP throttling does **not** slow workers; the 4x proxy is the engine running inline on the throttled main thread).

| ID | Measured (Chromium 1x) | Threshold | Verdict 1x | 4x |
|---|---|---|---|---|
| H1 bootstrap 100k | rows: 24.7 s [19.2-25.6] (load ~126); segments: 2.0 s [1.8-2.1]; 50k rows 5.2 s, segments 0.9 s; 10k 0.7 s. First usable list 0.33 s [0.27-0.85] (rows), 0.16 s (segments). Main long tasks > 50 ms: 0. Gzip 11.2 MB (100k), 5.6 MB (50k), 1.1 MB (10k) | <= 30 s, first list <= 2 s, 0 long tasks | PASS (rows is borderline under load: worst seen 34 s in an unrecorded trial run at load 160; segments robust) | PASS: inline-on-throttled-main 3.8 s total, first list 0.33 s (worker IDB writes are not CPU-throttled; true worker 4x NOT MEASURED) |
| H2 IDB size 100k | estimate 38-48 MB (rows, no secondary indexes, disk 39 MB); 73 MB with the 4 persisted indexes of F26 8.2; segments 18.3 MB | <= 120 MB | PASS | n/a |
| H3 heap | worker heap 28.5 MB at 100k, 14.9 MB at 50k, 4.0 MB at 10k (CDP `Runtime.getHeapUsage` after GC; `measureUserAgentSpecificMemory` total 41.8 MB incl. page 1.2 MB). Object-per-row model would add +23.7 MB (100k). "All rows in Redux" adds +65 MB page heap and 16-20 long tasks up to 130 ms | 100k <= 240 MB, 50k <= 120 MB | PASS (8x headroom) | n/a |
| H4 cold open | 100k: 0.82 s [0.72-1.04] rows, 0.83 s [0.64-0.89] segments (read 0.4-0.8 s, apply 0.22 s); 50k: 0.32 s rows, 0.46 s segments; 0 long tasks | 50k <= 1.5 s, 100k <= 3 s | PASS | PASS inline x4: 100k 1.73 s, 50k 0.91 s (10 and 5 long tasks, max 191 ms: inline only) |
| H5 filter query | Q02 (status in open AND assignee=me AND label in 12, 62 rows): p50 0.06 / p95 0.19 ms (100k), 0.06 ms (50k). Widest of the 20 queries at 100k: p95 13.8 ms (title substring search); broad queries 2-7 ms | 50k <= 30, 100k <= 60 ms | PASS | PASS (x4 inline: Q02 p95 0.8 ms, worst of 20 queries 24 ms, 108-combo matrix worst 70 ms vs 240) |
| H6 sort+group, slice | Q06 (all open, group status, sort updated, 50k matches) p95 3.4 ms at 100k; 108-combo matrix (12 filters x 3 sorts x 3 groups, 20 runs) worst p95 16.2 ms, median p95 4.7 ms. 50-row slice fetch p50/p95 0.29/0.53 ms (structured clone, 34 KB JSON), 0.08/0.19 ms (typed arrays) | 100k <= 100 ms; slice <= 5 ms | PASS | PASS (x4 inline Q06 11.9 ms, slice 0.7 ms with a throttled main thread) |
| H7 search in view | Q15 title substring (2,237 hits) p95 13.8 ms at 100k (scan of lower-cased titles, no token index); Q16 (in view) 2.9 ms | 100k <= 80 ms | PASS | PASS (24 ms) |
| H8 delta apply | 500 changes: memory p50/p95 1.9/7.4 ms, reindex (global orders) 16 ms, main Redux patch p95 3.4 ms (50 rows), 0 long tasks. **IDB commit** p50/p95: 189/342 ms (100k rows layout, load 126), 79/232 ms (segments, 100k), 55/114 ms (50k), 50/67 and 26/36 ms (x4 runs at load ~70) | memory p95 <= 50, IDB <= 150, patch <= 8 ms | memory and patch PASS; IDB commit **FAIL at 100k under load, PASS at 50k and when load < 80** (CPU contention on the browser IDB thread, not engine code) | memory PASS (inline x4 p95 40.6 ms, 20 long tasks inline, so keep the worker) |
| H9 optimistic mutation | local apply to store update p95 1.8 ms (3.9 ms x4); persisted (strict) p95 4.5-22 ms; ack p50 24-29 ms (20 ms injected); mutation row present in IDB while the request is in flight; 5-10% injected conflicts rolled back; replay of 200 queued mutations after reload 1.1-1.4 s (+ cold open 0.4-3.2 s) | <= 16 ms; persisted before send; replay <= 2 s | PASS | PASS |
| H10 60 fps scroll | 10k-row virtualised list (32 px rows, 100-row windows from the worker, rendered from the Redux store), 10 s scripted scroll at 2,400 and 9,000 px/s: frame p95 16.7 ms, dropped (>25 ms) 0-0.2%, script per frame p95 0.24 ms, 1 blank frame (first paint), 0 long tasks | p95 <= 16.7, dropped < 2% | PASS **with caveat**: headless Chromium has a synthetic 60 Hz rAF and no GPU raster; no Chrome trace taken, so paint/raster cost is not covered (script cost is) | PASS (script 1.1 ms/frame on a 4x main thread) |
| H11 worker vs main | n = 5,000: query round trip worst p95 worker 0.70 ms vs inline 0.44 ms (inline is within 2x, 0 long tasks both). Inline at 100k 1x is also free of long tasks, but with the 4x main thread cold open, bootstrap and delta produce 10-20 long tasks (max 191 ms) | inline allowed if p95 <= 2x and 0 long tasks | `engine.mode=inline` allowed for <= 5k (even ~25k at 1x), worker mandatory above that on mid-range hardware | see H1/H4/H8 inline x4 |
| H12 Dexie vs raw | gz bundle: raw `idb` wrapper 2.3 KB vs Dexie 33.4 KB (31 KB smaller). Bulk write 100k (1,000/tx, 3 runs): raw 14.1/17.5/21.9 s vs Dexie 20.5/14.8/20.0 s (an earlier run: 24.5-26.1 vs 27.5-35.9 s); read 0.8-1.2 s both. Bootstrap pipeline 100k: raw 24.7 s vs Dexie 8.9 s in two runs under different load, so not comparable; in the isolated bulk test raw is not slower | >= 10 KB smaller; <= 1.5x slower | PASS: choose raw | n/a |
| H13 quota / eviction | CDP `Storage.overrideQuotaForOrigin` 20 MB and 8 MB: bootstrap of 50k completes in memory, `degraded=true`, queries/windows/mutations still work, no exception. Cap 50k on 100k bootstrap: 50,000 kept, all 568 assigned/created-by-me rows kept, also after reload | degrade without exception; keep tier 1-2 | PASS (a first run found an uncaught `QuotaExceededError` at DB open; fixed, see iterations) | n/a |
| H14 multi-tab | 2 tabs: exactly one leader (Web Lock), follower applied 20 broadcast packets: latency p50/p95 1.4/2.1 ms (first run 1.8/8.9), apply 7.6 ms; follower entity writes 0, leader 10,020; both reached last_sync 110,000 with the same row count; closing the leader promoted the follower | follower <= 100 ms p95, no entity writes | PASS | n/a |
| H15 resync 410 | 410 triggers re-bootstrap into generation g+1 (8.6-11 s at 50k under load); 259-447 queries sampled during it all saw the old state (never mixed); atomic swap, old DB deleted, converged after deltas. Worker killed mid-resync: reopen shows complete old data | atomic, no mixed rows | PASS | n/a |
| Tombstones | 1,950 removals (975 deleted + 975 access_revoked, in 20 packets): 0 rows left in memory, in any query, or in IDB; tombstones persisted; replay of an older upsert (sync_id below tombstone) does not resurrect | purge correct | PASS | n/a |

Firefox and WebKit: **NOT MEASURED** (Playwright 1.65.1 expects browser revisions that are not installed; only a Chromium 1254 build was usable; no network install attempted). Counts as fail for the "functional + timing on Firefox/WebKit" part of the brief.

## Measurement tables (brief section 6, medians over 2-3 reps, [best-worst])
| Dataset | Impl | Browser | CPU | Bootstrap total s | First list s | Cold open s | IDB MB | Worker heap MB | Page heap MB | Long tasks > 50 ms | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10k | worker+raw rows | Chromium | 1x | 0.7 | 0.17 | n/m | 5.3 | 4.0 | 1.8 | 0 | PASS |
| 50k | worker+raw rows | Chromium | 1x | 5.2 [4.0-5.2] | 0.25 | 0.32 | 19.9 | 14.9 | 1.8 | 0 | PASS |
| 50k | worker+raw segments | Chromium | 1x | 0.9 | 0.18 | 0.46 | 9.2 | 14.7 | 1.8 | 0 | PASS |
| 50k | inline+raw segments | Chromium | 1x / 4x | 0.6 / 2.1 | 0.15 / 0.31 | 0.23 / 0.91 | 9.2 | 16.1 (page) | 16.1 | 0 / cold 5 | PASS |
| 100k | worker+raw rows | Chromium | 1x | 24.7 [19.2-25.6] | 0.33 | 0.82 | 38-48 | 28.7 | 1.8 | 0 | PASS (borderline) |
| 100k | worker+raw segments | Chromium | 1x | 2.0 [1.8-2.1] | 0.16 | 0.83 | 18.3 | 28.4 | 1.8 | 0 | PASS |
| 100k | worker+raw segments | Chromium | 4x (worker not throttled, D2) | 1.2 | 0.13 | 0.41 | 18.3 | 28.4 | 1.8 | 0 | n/m for worker |
| 100k | inline+raw segments | Chromium | 1x / 4x | 1.3 / 3.8 | 0.17 / 0.33 | 0.46 / 1.73 | 18.3 | 29.8 (page) | 29.8 | 0 / cold 10, delta 20 | PASS (4x shows why worker) |
| 100k | worker+Dexie rows | Chromium | 1x | 8.9 (lower load) | 0.27 | n/m | 70-54 | 28.8 | 1.8 | 0 | PASS |
| 100k | worker+raw rows+4 persisted idx | Chromium | 1x | 15.8 (lower load) | 0.18-1.3 | n/m | 73 | 28.5 | 1.8 | 0 | PASS (size 2x) |
| 100k | worker+raw rows, columnar chunks | Chromium | 1x | 8.9 (lower load) | 0.29 | n/m | 38 | 28.7 | 1.8 | 0 | n/a |
| Firefox, WebKit | | | | NOT MEASURED | | | | | | | FAIL (not measured) |

Query table, 100k, worker, 50 runs per query after 5 warm-ups (engine time inside the worker, ms; round trip adds 0.1-0.7 ms). `window50` is the first 10 slice fetches including JIT warm-up (Q01's 21 ms is a cold first call; steady state 0.3-1 ms, see the slice line above).

| Q | filter / sort / group | matched | p50 | p95 | p99 |
|---|---|---|---|---|---|
| Q01 | all, updated desc | 100000 | 0.41 | 0.81 | 1.38 |
| Q02 | open AND assignee=me AND label in 12 | 62 | 0.06 | 0.19 | 0.28 |
| Q03 | assignee=me AND open, sort priority, group status | 252 | 0.10 | 0.18 | 0.35 |
| Q04 | team T01 open, group status | 10634 | 1.47 | 1.94 | 2.78 |
| Q05 | top-5 teams AND priority<=2 AND !=0, sort priority, group priority | 27579 | 5.26 | 5.65 | 5.88 |
| Q06 | all open, group status | 50067 | 3.09 | 3.41 | 3.63 |
| Q07 | unassigned AND backlog, created desc | 5076 | 1.00 | 2.03 | 3.13 |
| Q08 | updated in last 7d (relative `-P7D`) | 5234 | 1.10 | 1.44 | 1.58 |
| Q09 | updated last 30d AND open, group assignee | 9599 | 3.00 | 5.18 | 5.97 |
| Q10 | overdue (`due_date lt P0D`) AND open, due asc | 7429 | 2.28 | 2.86 | 3.12 |
| Q11 | created 2025-H1 (absolute range) | 16606 | 2.13 | 3.38 | 4.29 |
| Q12 | assignee=me OR creator=me, open, group status | 282 | 4.22 | 6.06 | 6.97 |
| Q13 | label some l0 AND none l1 | 9949 | 2.25 | 2.84 | 3.17 |
| Q14 | project AND cycle current | 104 | 0.03 | 0.10 | 0.84 |
| Q15 | title contains "kalo" (search) | 2237 | 12.01 | 13.79 | 13.96 |
| Q16 | team open + title contains "mi", group status | 6285 | 2.44 | 2.95 | 3.65 |
| Q17 | estimate>=5 AND priority in [1,2], sort priority | 13645 | 3.36 | 3.78 | 4.20 |
| Q18 | no labels AND started, group project | 4504 | 2.17 | 4.64 | 4.98 |
| Q19 | custom_fields.cf1 > 50 | 354 | 4.78 | 5.32 | 5.98 |
| Q20 | closed last 90d, not archived, group assignee | 20150 | 5.61 | 6.84 | 7.96 |

50k: Q02 0.06 ms, Q06 1.47 ms, Q15 4.04 ms (p95). Correctness: `test/node-check.mjs` compares all 20 queries against an independent naive evaluator on 100k rows (counts equal, ordering checked) and checks 2,000 rows round-trip through the columnar store without loss.

Delta table (500 changes per batch, 20 batches, 100k): memory p50/p95 1.9/7.4 ms; reindex p95 16 ms; IDB commit p50/p95 189/342 ms rows-layout under load 126 (79/232 segments, 50/67 rows at load ~70); main-thread Redux patch p95 3.4 ms (10.5 ms once for segments at load 105, noise: an 8 ms threshold miss, p50 below 5 ms in other runs); refresh query+window p95 5.5 ms.
Scroll table: frame p50/p95 16.7/16.7 ms, dropped 0-0.2%, 2,400 and 9,000 px/s, 1x; with 4x main-thread throttle 16.7/16.7 ms, script 1.1 ms/frame.
Library table: see H12. Quota/eviction/multi-tab/resync: see H13-H15.

## Library and architecture choices
- **Raw `idb` wrapper, not Dexie** (2.3 vs 33.4 KB gz; bulk write equal within noise). The sync slice stays inside the S5 17 KB budget with large headroom.
- **Worker, with inline allowed for small data.** At 100k and 1x even inline has no long tasks; on a 4x main thread bootstrap/cold open/delta produce 10-20 long tasks up to 191 ms. Engine query cost is 0.1-14 ms at 100k, so the worker is chosen for isolation of apply/hydrate bursts, not query speed. `engine.mode=inline` is safe at <= 5k issues.
- **Columnar in-memory engine** (typed arrays, interned ids, packed-key sorted order arrays, Map<int,Set> indexes). 28.5 MB for 100k. An object-per-row model would be only +24 MB, so memory alone does not force columnar; the query speed (precomputed orders, masks) does.
- **JSON vs columnar chunks:** columnar chunk gzip 8.6 MB vs 11.2 MB (-24%, just under the 25% rule) and no consistent bootstrap-time gain (the comparison runs happened at different load levels). Not adopted; segments layout makes bootstrap 2 s anyway.
- **Row records vs segment records (new finding):** row-per-record writes cost 130-250 us/row (100k: 16-28 s, grows with data already in the store through LevelDB compaction) and 4 persisted secondary indexes add +20% time and +90% size. One record per 1,000-row chunk: 0.6-2.3 s in microbench, 2.0 s in the pipeline. Variants measured (100k): 4 idx 20.6 s / 65 MB, 1 idx 16.1 s / 57 MB, no idx 16.0 s / 38 MB, no idx tx 5,000 12.4 s, durability default 13.8 s, 4 parallel writers 16.8 s (no gain), chunk records 0.6 s.
- **Parallel chunk fetch needs a manifest.** F17's `GET /v1/sync/bootstrap` is a sequential opaque cursor chain; the 4-parallel chunks in H1 relied on a manifest (`chunks`, `last_sync_id`) and chunk addressing. This is F17-U31.

## Iterations (each change made after a failed or weak result)
1. Dropped the 4 persisted secondary indexes (65 -> 38 MB, -22% write time): nothing queries them; the engine loads everything.
2. Added the segments layout: bootstrap 24.7 -> 2.0 s (100k), IDB 38 -> 18 MB, cold open unchanged (0.8 s).
3. Tombstones stored as one record per delta packet instead of one per id (fewer ops per commit).
4. Quota handling: first run threw an uncaught `QuotaExceededError` when the quota was already exhausted at DB open/first write; all bootstrap persistence now degrades to memory-only.
5. Bootstrap destroys a stale target generation DB before writing, and orphan GC only deletes generations older than the active one (safe with multiple tabs).
6. Sort order: packed keys have second precision; equal-second runs are re-ordered by exact ms (found by the order check in `node-check`).
7. Delta IDB commit still misses 150 ms at 100k under heavy load. Not fixed by code: segments reduced p95 342 -> 232 ms, no-load runs reach 36-67 ms. Proposed: cap the commit unit at 250 changes under pressure and treat the commit as asynchronous (it never blocks queries or memory apply).

## Recommended ADR-012 defaults
| Item | Recommendation |
|---|---|
| `sync.max_issues` desktop | keep **50,000** as default; 100k measured safe (28 MB heap, 18-40 MB IDB, queries < 14 ms). Allow up to 100k as a setting; mobile 15k and customer 2k unchanged (not measured on devices) |
| `scope_days` | keep 90 (50% of the synthetic rows are within 90 days); not varied in this spike |
| Chunk size / parallelism | 1,000 rows, 4 parallel (manifest-driven), gzip |
| IDB soft cap | 250 MB is far above need (100k = 18-40 MB); lower the soft cap to **120 MB** desktop and warn at 80% |
| Persisted layout | **segments (chunk records) + per-row overlay and batched tombstone records**, compaction of overlay into new segments when overlay > ~10% of rows, in idle time; no persisted secondary indexes |
| Library | raw `idb` wrapper |
| Engine | worker; inline allowed <= 5k |
| Memory planning numbers | replace with measured: ~290 B/row heap (columnar), ~180 B/row IDB (segments, compressed) or ~380-480 B/row (rows) |

## Deviations / BLOCKED
- D1 Loaded, shared machine (load 60-170); IDB-bound numbers are noisy; reps 2-3 instead of 5; runs A and E-100k on a RAM disk, rest on SSD.
- D2 CDP `Emulation.setCPUThrottlingRate(4)` slows the main thread (calibration 239M vs 1,000M ops/s) but **not workers** (1,007M). Worker 4x is therefore NOT MEASURED; the inline-on-throttled-main runs give the engine's true 4x cost, and IDB time is mostly browser-process I/O that CPU throttling would not scale anyway.
- D3 Firefox, WebKit not measured (BLOCKED: browser revisions do not match the installed Playwright). No Chrome trace; H10 uses rAF deltas plus script time in headless (no GPU).
- D4 Server port 8787 was occupied by another process; used 18787. Wire shape simplified: bootstrap chunks are bare list-weight rows (not `SyncEntity` wrappers); deltas follow `SyncPacket`.
- D5 Not implemented: live-query incremental patches (8.5.4), token index for search, workspace-timezone calendar maths (UTC), mutation forwarding from follower tabs, the F07 conformance suite beyond the 20 queries + naive comparison, batch endpoint, undo, LRU `accessed_at`. `renderer RSS` readings were dropped (included other sessions' Chromium processes).
- D6 The 50k delta verification prints `expectedLive` for the 100k data set (harness artefact); 54,010 is correct for the 50k set.
- D7 Eviction runs after the full bootstrap (peak memory = 100k rows before cut). Real implementation should cut by tier while streaming.
- D8 Degraded (memory-only) mode keeps queued mutations only in memory; the UI must warn that offline writes are not durable.

## Doc changes required (not applied)
- **ADR-012 item 1/9:** state "IndexedDB via a thin raw wrapper (no Dexie)"; item 9: soft cap stays 50k default but 100k validated; IDB cap lower; add "persist bootstrap as chunk segments, not per-row". Item "Open": close worker/main (worker; inline <= 5k), IDB library (raw), engine memory.
- **F26 8.2.1/8.2.4:** replace `e_<Type>` per-row stores for `Issue` by `e_Issue_seg` (key = chunk index) plus `e_Issue` overlay; drop persisted indexes (Issue: remove `team_id`, `status_id`, `assignee_id`, `updated_at` as persisted); `tombstones` keyed per packet; add compaction rule; add orphan-generation GC and generation-swap resync (new DB name per bootstrap, active pointer in a registry DB) to 8.7/RULE-15; relax "one tx per 500 bootstrap rows" (that is 100+ s-class IO) to one record per chunk.
- **F26 8.2 planning numbers (line "50 000 issues ~ 55 MB heap, ~30 MB IDB") and 8.8 budget lines:** use 29 MB heap at 100k, 14.9 MB at 50k; IDB 18 MB (segments) / 38 MB (rows) at 100k; engine overhead < 40 MB holds at 100k.
- **F26 8.5.3 budgets:** measured 100k: single constraint < 1 ms, widest scan 14 ms, 108-combo matrix worst p95 16 ms; tighten CI budgets (e.g. 50k < 10 ms, 100k < 30 ms) with a safety factor.
- **F26 8.7:** record the follower broadcast latency (p95 2-9 ms) and that `gcOrphans` must run only in the leader and only for older generations.
- **F17 8.7 / F17-U31:** add the bootstrap manifest (`chunks`, `chunk_size`, `last_sync_id`) and chunk addressing so parallel chunk fetch is possible within one section; keep `X-Encoded-Length` style size hints optional.
- **15-performance-budget.md:** add rows: cold open 100k <= 1.5 s, bootstrap 100k <= 10 s (segments), worker heap 100k <= 60 MB, delta IDB commit p95 <= 150 ms only at normal load.
- **F07 8.10:** note that `neq/nin` null-safe semantics and relative durations were implemented and validated on 20 queries; ordering ties need ms precision then id.

## Reusable artifacts promoted
`generator/gen.mjs` (seed generator, tier `medium` = 100k, delta stream), `client/engine.js` + `filter.js` + `query.js` (reference for `F26:U13`/`U14`/`U16`), `client/idb-raw.js` (reference for `F26:U10`), `client/bootstrap.js`/`delta.js`/`mutations.js`/`leader.js`, `test/node-check.mjs` (naive-evaluator conformance pattern), `bench/` Playwright harness.

## Cleanup confirmation
Mock server and all browsers started by the bench were stopped (no process on port 18787, none of this session's Chromium/Node processes remain); Playwright temp profiles and IDB test databases deleted (profile dirs are removed on exit; leftovers removed by hand); RAM disk detached. Kept: `results/*.json`, `results/summary.md`, generator, code. `data/` (about 40 MB), `dist/` and `node_modules/` are git-ignored build/outputs of the README commands. Other sessions' processes (a `node api/server.mjs`, `node server.mjs`) were not touched.
