# S2: Collaborative editing transport (Wave 0, Spike B = F12 unit `F12:F12-U00`, 6 days)

Read `README.md` "Common rules" first. Authoritative sources: `features/F12-documents-collab-editing.md` sections 8, 10, 12; `ci-cd.md` Spike B and D-ci-5; ADR-007. Where F12 and ci-cd differ, the **stricter** threshold applies (called out below).

## 1. Goal
Prove (or disprove) that Yjs collaborative documents run on our infrastructure within the realtime budget and cost: API Gateway WebSocket + Go Lambda + Postgres, vs a container collab server, vs polling/lock fallback. Select the variant and set `docs.collab.mode`.

## 2. Why it matters
Gates every F12 unit marked `Y`; decides D-F12-5 and D-ci-5, whether `F12-U17` infra is Lambda or Fargate, and whether F27 provisions a collab WebSocket API (`F27:I15`). Wrong path wastes a sprint.

## 3. Variants under test
- **V1** API Gateway WebSocket + Go Lambda (`$connect`, `$disconnect`, `sync`, `update`, `awareness`, `ping`) + Postgres (tables from data-model 04 sections 13.6-13.9, UNLOGGED connection store) + Node compactor.
- **V2** `cmd/collab-server`: single Go process (`github.com/coder/websocket`, `/collab/{docId}`), in-memory rooms, Postgres persistence, LISTEN/NOTIFY for 2 nodes; on Fargate/ECS behind ALB (or local compose for functional tests).
- **V3** Polling fallback: Yjs updates over REST (`doc_updates`), and the **lock** mode check (single editor, last-save-wins) functionally only.

## 4. Hypotheses and thresholds (F12 10.4, all must hold for V1; ci-cd extras added)
| ID | Hypothesis | Pass threshold |
|---|---|---|
| S-1 | Propagation P2 and P3 | p95 < 1.0 s, p99 < 2.0 s |
| S-2 | Propagation P1 stress (25 typists) | p95 < 1.5 s, zero dropped connections, no 5xx from Management API after retry |
| S-3 | Convergence | 100% identical state (`Y.encodeStateAsUpdate` hash) and every typed marker exactly once; **1,000 randomized partition runs** (ci-cd) with 0 divergences |
| S-4 | Offline merge P4 | converge <= 5 s after reconnect, 0 lost markers |
| S-5 | Lambda duration (arm64) | `update` p95 < 60 ms, `$connect` p95 < 150 ms, cold p95 < 400 ms |
| S-6 | Postgres | `Append` tx p95 < 15 ms; CPU < 60% of db.t4g.medium in P3; connections within `rds` cap (collab concurrency limit 50) |
| S-7 | V2 parity | V2 passes S-1/S-3/S-4 on 1 node and 2 nodes |
| S-8 | Compaction P5 | compact < 10 s; `content_json` byte-equal to editor `getJSON()`; join (gzip 5 MB) < 3 s p95; response under 6 MB Lambda cap; **read 1 MB doc < 500 ms** (ci-cd) |
| S-9 | Cost | <= USD 0.10 per active editor-hour, <= USD 1.50 per active 25-editor room-hour (formula F12 10.5) |
| S-10 | Security | replayed, expired, wrong-doc, wrong-workspace, tampered tickets rejected; revoke closes connection < 6 s (ping) and < 1 s via `Revoker`; viewer cannot write; **membership revoke disconnect < 5 s** (ci-cd, stricter) |
| S-11 | Editor correctness | Playwright 3 pages TipTap: concurrent typing, selection, local undo, comment anchors survive, mention/issue chips survive merge |
| X-1 | Capacity (ci-cd) | 20 editors/doc and 200 concurrent connections sustained on t4g.small-equivalent (V2) with no latency regression > 20% |
| X-2 | No lost updates after restart | kill server/Lambda env mid-run, replay from `doc_updates`: 0 lost updates |
| X-3 | Floci | record whether Floci supports API Gateway WebSocket + `postToConnection` (if not, local runs use V2 server) |

## 5. Environment
- AWS dev account via `awsquery` (stage `spike`, `us-west-2`): API Gateway WebSocket API, Lambda arm64, RDS `db.t4g.medium` (S-6 reference) and a Neon branch for `neon` mode check, optional Fargate (V2) 0.5 vCPU / 1 GB x 2 tasks.
- Local: Docker (Postgres 16), Go >= 1.23, Node >= 20 (`yjs`, `y-protocols`, `y-prosemirror`, `ws`, `@tiptap/*`), Playwright.
- Load generator host: a laptop is acceptable for <= 200 sockets; for P1/P3 and fleet use an EC2 `c7g.large` in the same region (tagged, teardown).

## 6. Procedure
1. Scaffold `spikes-code/S2/{core,cmd/collab-lambda,cmd/collab-server,compactor,load,deploy,results}`. Core protocol per F12 8.2: binary Yjs sync + awareness frames, HMAC ticket (`docId`, `workspaceId`, `userId`, `exp`, nonce), `Append`/`Load` store interface.
2. Migrate tables from data-model 04 (13.6-13.9): `doc_updates` (partitioned), `doc_snapshots`, `doc_rooms`, `collab_connections` UNLOGGED. Use plain SQL files in `deploy/sql/`.
3. Build V1 (Lambda handlers + CDK or SAM template `deploy/v1.yaml`), V2 (`cmd/collab-server`, Dockerfile, compose, optional Fargate service), V3 (REST `POST /docs/{id}/updates`, `GET ...?since=`, 2 s polling) and the Node compactor (merge updates, produce `content_json` via `y-prosemirror` headless, write snapshot every 100 updates).
4. Load tool `load/`: Node `ws` + real Yjs. Each virtual editor types realistic text (5 chars/s, 250 ms batching), moves cursor, reconnects, goes offline. Latency: embed `[[t=<epoch_ms>;id=<n>]]` markers in the text; peers observe via `Y.Text.observe` and compute delta with NTP-checked same-host clock (single load host) so clock skew is zero. Run profiles P1..P5 (F12 10.3) exactly as written there.
5. Convergence fuzz: `load/fuzz.ts` generates 1,000 seeded runs: 3-5 clients, random ops, random partitions/reconnects, final assertion of identical state hash and marker multiset. Seeds saved to `results/fuzz-seeds.json`. Run V1 locally against a fake-connection harness for speed, then 50 of the 1,000 against the deployed V1 and V2.
6. Security tests S-10 as a table-driven test; revoke via `Revoker` and via membership removal (measure close time).
7. Cost model: record counted messages from API Gateway metrics (`MessageCount`, `ConnectCount`) and CloudWatch Lambda billed ms during P2/P3; plug into the F12 10.5 formula; add Lambda cost; compute per editor-hour and per room-hour. For V2 take Fargate monthly cost / active editor-hours at 100 editors.
8. Editor correctness S-11: Playwright script with 3 pages on the shared-editor spike (reuse S3 harness if it exists; otherwise plain TipTap in light DOM) hitting V1.
9. Floci check X-3 (S1 report if present, else 30-minute test).
10. Failure drills: kill the V1 environment (update Lambda concurrency to 0 for 30 s) and kill V2 task mid-P2; verify X-2.
11. Fill the decision matrix (section 8), write the report and the pointer file `docs/spikes/F12-collab-spike-report.md`. Teardown.

## 7. Measurements to record
| Profile | Variant | Editors | p50 ms | p95 ms | p99 ms | Drops | Convergence | Msgs/s | $/editor-hour |
|---|---|---|---|---|---|---|---|---|---|
| P1 | V1 | 25 | | | | | | | |
| P2 | V1 | 25 | | | | | | | |
| P3 | V1 | 10 rooms | | | | | | | |
| P4 | V1 | 5 offline | | | | | | | |
| P5 | V1 | 3 (5 MB) | | | | | | | |
| P2 | V2 1 node / 2 nodes | 25 | | | | | | | |
| P2 | V3 poll | 25 | | | | | | | |
Plus: Lambda `update`/`$connect`/cold durations, Append tx p95, DB CPU, connection count, compaction time, join time, fuzz divergences (n/1000), revoke close times.

## 8. Time box, deliverables, decisions
Time box **6 working days** (F12 10.1; ci-cd's 3 days was the first estimate). Day plan: d1 core + SQL, d2 V1, d3 load tool + fuzz, d4 AWS runs P1-P5, d5 V2 + security + cost, d6 editor test, report. Deliverables: `reports/S2-report.md`, `spikes-code/S2/` (promotable pieces named `core`, `cmd/collab-server`, `compactor`, `load`), cost model sheet in the report.

| Result | Decision (F12 10.6) |
|---|---|
| S-1..S-11 pass | **V1** default; release `Y` units; `docs.collab.mode='yjs'`; F27 I15 collab WebSocket route stays Lambda. |
| S-1..S-8, S-10, S-11 pass, S-9 fails | **V2 container** is the AWS production path (Fargate + ALB, ~USD 30-60/mo for 2 tasks); keep all units; `F12-U17` infra becomes Fargate; D-ci-5 = container optional by edition. |
| S-1, S-2, S-3, S-4 or S-10 fail and not fixable in +3 days | **Lock fallback**: `docs.collab.mode='lock'`; cancel `Y` units, keep `L` units (`F12-U15`, `F12-U24`); update F12 sections 8, 12, D-F12-5, `ci-cd.md` D-ci-5 (default polling). |
| Only S-8 fails | Doc cap 2 MB and snapshot cadence; docs above cap read-only with banner. |
| Only S-5 or S-6 fails | Add RDS Proxy / reserved concurrency / Neon pooled; re-run affected profile once (1 day max). |
| V1 fails latency but V2 passes (S-1 only) | Treat as the container row above regardless of cost. |

## 9. Cost cap, cleanup, safety
- **Cost cap USD 60** total (RDS t4g.medium ~$2/day, EC2 load host ~$3/day, Fargate ~$2/day, API GW messages ~$1 per million: P1 at 25 editors costs about $1.75/h per room, so total load hours <= 12). Alarm at $48.
- Cleanup: delete WebSocket API/stages, Lambdas, log groups (set retention 3 days during the spike), RDS instance (skip final snapshot; `--delete-automated-backups`), Fargate service + ALB, EC2 load host, Neon branch; verify with tag query.
- Safety: dev account only; ticket secret is a random spike secret in SSM `/dqspike-s2/ticket-secret`, deleted at teardown; no real user data; WebSocket API must require the ticket (no open endpoint left up after hours: teardown nightly if the spike pauses).

## 10. Report template (`reports/S2-report.md`)
```
# S2 Collab transport report
Date / session / AWS account alias (no ids) / region / instance types:
## Verdict: V1 | V2 | V3-lock | other      (maps to docs.collab.mode)
## Criteria S-1..S-11, X-1..X-3    id | measured | threshold | PASS/FAIL/NOT MEASURED
## Measurements table (section 7)
## Cost model (messages, formula inputs, $/editor-hour, $/room-hour, monthly for 100 editors per variant)
## Fuzz results (runs, seeds, divergences)
## Failure drills
## Deviations / BLOCKED
## Doc changes required (F12, F27, ci-cd D-ci-5, data-model 04)
## Units released / cancelled (F12 Y and L units)
## Teardown proof
```
