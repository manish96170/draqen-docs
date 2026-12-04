# S12: Archive tiering restore latency, frame size and cost (1.75 days, brief only, not run)

Created Nov 20 from owner decision batch 13 (archive tiering, `features/F30-archive-tiering.md`). Read `README.md` "Common rules" first. Environment follows `HANDOFF.md` section 6 (account and region for AWS parts); the local part uses Docker (Postgres 16) and Floci or MinIO and costs nothing. Code goes under `spikes-work/S12/`. Budget for the AWS part: USD 3.

## 1. Goal
Replace the assumptions of F30 section 11 and `pricing-and-cost-model.md` 2.6 with measurements: how fast one archived issue can be restored on read, how big a frame is, how fast the daily job can backfill, and what Neon and S3 really cost per issue.

## 2. Hypotheses and gates
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Cold restore-on-read (Lambda, S3 ranged GET, KMS unwrap, decrypt, decode, merge hot children) | p95 < 800 ms at 30 KB frames, same region; warm (cached data key, process cache) p95 < 150 ms |
| H2 | Frame size per issue (issue, 12 comments, 40 history events, worklogs) with zstd level 3 | median <= 4 KB, p95 <= 30 KB; compression ratio >= 3.5x versus the hot row plus children |
| H3 | Hot size per issue including indexes measured on the S8 dataset | measured value replaces the 12 KB assumption in cost model 2.6 |
| H4 | Backfill throughput of `archive.tier_issues` | >= 20,000 issues per 15-minute Lambda invocation; Neon CPU on a 0.25 CU endpoint stays < 70% |
| H5 | Planner effect of 70% stubs in the `issues` table (S8 queries: list, sync chunk, count) at 1M issues | p95 within +10% of the S8 baseline; no plan change that needs a new index |
| H6 | `VACUUM` and table size after clearing 700k rows (bloat) | table size recoverable by `pg_repack` or plain reuse; autovacuum finishes within 2 h; document the effect on `pg_dump` time |
| H7 | Failure injection: object store timeout, 503, partial upload, missing object, wrong checksum | no hot row cleared before `verified`; the run ends `skipped` or `partial`; the reader returns 503 or 500 with the documented codes |
| H8 | Concurrency: 50 parallel reads of one frame | singleflight collapses to one GET; no thundering herd on KMS |
| H9 | **Stub search latency** (D-F30-3, Nov 20): search with `include_archived=true` on 700,000 stubs and 1.2M `issue_external_ids` rows (Jira key, Linear identifier and uuid, GitHub ref; 30% of issues with two sources): lookup by exact source id, by prefix (`ix_iei_trgm`), by title word prefix, and with the optional excerpt enabled (N=200, partial GIN `ix_ias_search`); plus `archive.rebuild_stubs` for the excerpt (object reads and wall time on 100,000 stubs) | exact source-id lookup p95 < 20 ms; prefix and title p95 < 100 ms at c=8; excerpt query p95 < 150 ms; hot-list S8 queries unchanged (+10% limit, same as H5); rebuild >= 20,000 issues per 15-minute invocation, measured GET count equals the issue count; if the trigram index bloats or exceeds 3 GB per million rows, fall back to the btree prefix index only |

## 3. Method
1. Seed the S8 generator with 1M issues, 12 comments and 40 events on average, 70% closed older than a year (reuse `spikes-work/S8`).
2. Implement the frame codec and the tier job as a throwaway Go program following F30 section 8; run against Postgres 16 and MinIO (local), then against Neon and S3 in the spike account.
3. Measure H1 with a Lambda (arm64, 512 MB) reading random frames, cold and warm, 1,000 reads each; record p50, p95, p99 and the S3 and KMS shares.
4. Run H4 and H6 on the local DB, then H4 against a Neon branch of 0.25 CU.
5. Inject faults for H7 with Toxiproxy in front of MinIO.
5b. H9: generate `issue_external_ids` for every stub (two sources for 30%), build `ix_iei_lookup`, `ix_iei_trgm` and `ix_ias_search`; run 1,000 queries each of exact, prefix, title and excerpt at c=1 and c=8 with `pgbench`; run `archive.rebuild_stubs` on 100,000 stubs against MinIO and count GETs; record index sizes.
6. Compute cost per issue with listed prices (Neon 0.35 per GB-month storage, history 0.20; S3 Standard 0.023) and update the table in cost model 2.6.

## 4. Decision rule
GO if H1, H2, H4, H5, H7 and H9 (the lookup rows) pass. If H1 fails only on cold p95, accept up to 1.5 s with a loading state and mark D-F30-7 (shared cache) for decision. If H5 fails, add the `storage_tier = 'hot'` predicate to the affected partial indexes (F30-U02). If H6 shows heavy bloat, specify a post-backfill `pg_repack` step in the runbook.

## 5. Doc changes
F30 sections 7 (RULE-11, RULE-22), 11 and 14 (D-F30-3 stays resolved; the owner may revisit it with the H9 numbers); `pricing-and-cost-model.md` 2.6 (per-issue sizes); `jobs-and-schedulers.md` 4.9a (batch size, timing); `browser-database.md` if H5 changes the sync query; `spikes/README.md` go/no-go table.

## 6. Report
`reports/S12-report.md`: numbers per gate, GO or NO-GO, patches applied (recorded in `PATCH-LOG.md`).
