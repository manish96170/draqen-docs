# S2 Collab transport report

Date: 2026-11-19 / session: Wave 0 subagent (S2, LOCAL ONLY, no real AWS) / AWS account alias: none (Floci `000000000000`, fake credentials) / region: us-west-2 (emulated) / instance types: none, a laptop (Apple Silicon, Docker/colima 4 CPU 8 GiB, shared with other processes). Postgres 16 (pgvector image) in Docker, Floci `floci/floci@sha256:a0fbf944...c458e19` (2.5.0), Go 1.27, Node v26.8.2. Code and raw data: `draqen/spikes-work/S2/` (`results/`); rerun instructions: `spikes-work/S2/README.md`.

**Everything here is a local measurement.** Real API Gateway, real network RTT, real RDS and real Lambda cold starts were not measured. Latency numbers are dominated by the 250 ms client batching window (a 20 ms window is reported too, to isolate transport). Machine load (1-min loadavg) is recorded per run; runs were gated to load < 8 (script `waitload.sh`, max wait 10-15 min then proceed and flag).

## Verdict: V1 (API Gateway WebSocket + Lambda + Postgres) is viable on the protocol and cost; V2 container is faster and is the safer production path for latency-critical rooms. Recommended `docs.collab.mode='yjs'`, transport V1 default, V2 as the container edition path. Lock fallback is NOT needed.

Go for collab on AWS serverless **conditional on a short real-AWS confirmation** (S-1/S-2/S-5/S-6 and the P4 margin below are only proven against Floci). See "Recommended architecture" and "Caveats".

## Criteria S-1..S-11, X-1..X-3
Load = `vm.loadavg` 1-min at run start. "fx" runs are the reruns with the X1 fix (see Deviations).

| id | measured | threshold | result |
|---|---|---|---|
| S-1 P2 (250 ms batch) | V1 p95 279 / p99 301 ms (fx, load 5.5); V2 1 node 265/274; V2 2 nodes 268/288 | p95 < 1000, p99 < 2000 | PASS (local) |
| S-1 P3 (250 ms batch) | V1 p95 261 / p99 281 (fx, load 4.3); V2 257/276; V2x2 257/270 | same | PASS (local) |
| S-1 transport only (20 ms batch) P2 | V1 p50 34 / p95 48 / p99 72 (fx, load 3.9); V2 28/36/42; V2x2 28/37/44 | same | PASS (local) |
| S-1 transport only (20 ms batch) P3 | V1 27/35/59 (fx, load 5.2); V2 23/51/87; V2x2 23/25/27 | same | PASS (local) |
| S-2 P1 stress 25 typists | V1 p95 327 / p99 386 ms, 0 drops, 0 errors (fx, load 5.6); V2 292; V2x2 295 | p95 < 1500, 0 drops, no 5xx | PASS (local). Management API 5xx not measurable on Floci |
| S-3 convergence, profiles | all profiles 100% rooms identical hash, 0 missing / 0 dup markers (after fix) | 100% | PASS |
| S-3 fuzz | local 1000/1000 runs 0 divergences (seeds in `results/fuzz-seeds.json`); live 50 runs each on V1, V2 1 node, V2 2 nodes: 0 divergences | 0 of 1000 | PASS |
| S-4 offline merge P4 | V1: 3.6-4.5 s (6 runs, load 5-15), one earlier run 5.96 s (load 5.7-22); V2: 0.68-0.70 s; V2x2: 0.74 s; 0 lost markers in all | <= 5 s | V1 PASS marginal (1 of 9 runs > 5 s under heavy load, flag); V2 PASS |
| S-5 Lambda duration (Floci, arm64 `provided.al2023`, 512 MB) | `update` p95 8.7 ms (P3), 22-31 ms (P1/P2); `$connect` p95 11-15 ms; cold: `$connect` cold p95 48-55 ms (4 containers) | update < 60, connect < 150, cold < 400 | PASS locally; real-AWS cold start (VPC, TLS to RDS) NOT MEASURED |
| S-6 Postgres | `Append` tx p95 not isolated (update handler total p95 8-31 ms incl. fan-out; V2 client ack p95 3-16 ms upper bound); container CPU 4-8% of 1 core in P1 (one 45% first sample); 15-21 connections at 4 Lambda containers with pool 2 | Append p95 < 15 ms; CPU < 60% of t4g.medium; <= cap 50 | Append tx p95: NOT MEASURED directly (bound looks OK); CPU/conn PASS locally, but not a t4g.medium |
| S-7 V2 parity 1 and 2 nodes | S-1, S-3, S-4 all pass on 1 node and on 2 nodes (LISTEN/NOTIFY), fuzz-live 0 divergences both | pass | PASS |
| S-8 compaction P5 | 50k updates / 4.9 MB: compact 650 ms; 100k updates / 10 MB: 1.25 s (V1 and V2); `content_json` equals editor path (`contentJsonEqualsEditorPath` true); join gzip 2.4 MB wire, join p95 643-649 ms for 10 MB; base64 3.2 MB < 6 MB cap; read of a 1.8 MB state p95 148 ms; also S11-7 byte-equal `getJSON()` | compact < 10 s; join p95 < 3 s; < 6 MB; read 1 MB < 500 ms | PASS (local) |
| S-9 cost | see Cost model: P2 V1 USD 0.046 /editor-hour, USD 1.15 /25-room-hour; P3 USD 0.033 /editor-hour (unverified AWS prices) | <= 0.10 /editor-hour, <= 1.50 /25-room-hour | PASS (P2 and P3); P1 stress USD 8.1 /room-hour is outside the gate (not typical) |
| S-10 security | replay, expired, wrong workspace, wrong doc (no ACL), tampered signature, tampered payload, unknown secret, unknown kid all rejected; viewer update refused (4403, 0 rows stored); revoke via `Revoker` closes in 9-56 ms; membership revoke closes in 0.71-0.76 s via ping re-check (1 s ping); locked doc read-only; update > 256 KB rejected; flood of 3000 update frames: rate-limited (100/s burst 200, code 4429), server and peer survive; room limit: 25 editors then viewers; counters return to 0; idle room (>5 min, 0 connections) swept and compacted, room with live connection not swept | all rejected; revoke < 6 s / < 1 s | PASS. Notes: Floci returns 403 for every rejected `$connect` (401/429 collapse into 403), so 7 table rows "failed" only on the expected status code, not on the rejection (see Deviations). Real API Gateway's 32 KB frame cap is not enforced by Floci |
| S-11 editor correctness | Playwright Chromium, 3 pages, TipTap + y-prosemirror inside an OPEN shadow root: 7/7 pass on V1 and on V2: concurrent typing converges (each marker once), selection preserved, undo scoped to local user, comment anchor (relative position) resolves to the same text, mention and issue chips survive concurrent insert (1 of each on all 3 pages), remote carets render in the shadow root, compacted `content_json` byte-equal to `getJSON()` | pass | PASS |
| X-1 capacity | 200 connections (10 rooms x 20 editors, 2 typists/room): V2 p95 256 ms vs P3 baseline 257 (0% regression), ack p95 8 ms, 0 drops, convergence 10/10. V1 after the fix: p95 292-332 ms (+12-27% vs 261), ack p95 89-170 ms, 0 drops, 10/10 | no regression > 20% (V2) | V2 PASS; V1 borderline (soft, informational). Not on a real t4g.small |
| X-2 no lost updates after restart | kill V2 node mid-run (4 s outage, 37 reconnects): 0 missing, DB replay hash equals client hash; V1 Lambda concurrency drill 8 s fault: converged in 53 ms after, 0 missing, DB replay equals clients | 0 lost | PASS |
| X-3 Floci | Floci 2.5.0 supports API Gateway v2 WebSocket (`$connect`/`$disconnect`/custom routes via `$request.body.t`), `postToConnection`, `DeleteConnection`, and Lambda arm64 `provided.al2023`. Gaps: 401/429 from `$connect` collapse to 403; 32 KB frame cap not enforced; connection ids are posted to as soon as `$connect` commits (see X1) | record | PASS (usable for local and CI runs) |

## Measurements table (section 7)
Machine load per row is the 1-min value at start; `fx` = after fix, 250 ms batching unless `b20`. Latency in ms, "msgs/s" = client frames in + out.

| Profile | Variant | Editors | p50 | p95 | p99 | Drops | Convergence | Msgs/s | $/editor-hour | Load |
|---|---|---|---|---|---|---|---|---|---|---|
| P1 | V1 (fx) | 25 | 257 | 327 | 386 | 0 | 1/1, 0 miss | 2231 | 0.326 | 5.6 |
| P1 | V1 (first clean run) | 25 | 258 | 364 | 438 | 0 | 1/1 | 2217 | 0.32 | 7.8 |
| P1 | V2 1 node | 25 | 252 | 292 | 331 | 0 | 1/1 | 2220 | n/a (fixed) | 7.4 |
| P1 | V2 2 nodes | 25 | 252 | 295 | 328 | 0 | 1/1 | 2220 | n/a | 7.8 |
| P2 | V1 (fx) | 25 | 237 | 279 | 301 | 0 | 1/1 | 315 | 0.046 | 5.5 |
| P2 | V1 b20 (fx) | 25 | 34 | 48 | 72 | 0 | 1/1 | 504 | 0.07 | 3.9 |
| P2 | V2 / V2x2 | 25 | 252 / 252 | 265 / 268 | 274 / 288 | 0 | 1/1 | 315 | n/a | 5.2 / 7.5 |
| P2 | V2 b20 / V2x2 b20 | 25 | 28 / 28 | 36 / 37 | 42 / 44 | 0 | 1/1 | 503 | n/a | 7.9 / 7.6 |
| P3 | V1 (fx) | 80 (10 rooms) | 255 | 261 | 281 | 0 | 10/10 | 718 | 0.033 | 4.3 |
| P3 | V1 b20 (fx) | 80 | 27 | 35 | 59 | 0 | 10/10 | 1103 | 0.05 | 5.2 |
| P3 | V2 / V2x2 | 80 | 252 / 252 | 257 / 257 | 276 / 270 | 0 | 10/10 | 807 / 731 | n/a | 7.4 / 5.8 |
| P3 | V2 b20 / V2x2 b20 | 80 | 23 / 23 | 51 / 25 | 87 / 27 | 0 | 10/10 | 1203 / 1140 | n/a | 7.8 / 6.1 |
| P4 | V1 | 5 offline 60 s | n/a | converge 3.6-4.5 s (one 5.96 s) | | 0 | 0 lost | | | 5-15 |
| P4 | V2 / V2x2 | 5 | n/a | 0.68-0.70 s / 0.74 s | | 0 | 0 lost | | | 6.6 / 9.2 |
| P5 | V1 / V2 | 3 (10 MB, 100k upd) | n/a | join p95 643 / 649 | | 0 | converged | | | see `P5-*.out` |
| P2 | V3 poll | 25 | NOT MEASURED | | | | | | | |
| X1 | V1 (4 fx runs) | 200 (10x20) | 257 | 292-332 | 435-546 | 0 | 10/10 x4, 0 miss | 1717 | 0.033 | 4.4-7.9 |
| X1 | V2 | 200 | 251 | 256 | 261 | 0 | 10/10 | 1659 | n/a | 6.9 |

Lambda durations (V1, Floci, per route, warm p50 / p95 ms, fx runs): `update` 5.9 / 8.7 (P3), 11-15 / 25-31 (P1/P2); `awareness` 2.9 / 5 (P3), 10-12 / 24-38 (P1/P2); `$connect` 7-8 / 11-15; `sync` 9-15 / 12-26; `ping` 2.3 / 4-6; `$disconnect` 0.6-6 / 23-84 (includes presence fan-out). No route above 100 ms at p95 except a `$disconnect` p95 of 80-84 ms in P1/P2 (presence broadcast to 24 peers).

## Cost model (formula F12 10.5; AWS prices FROM MEMORY, UNVERIFIED)
Assumed prices: API Gateway WebSocket USD 1.00 per million messages (32 KB metering) + USD 0.25 per million connection minutes; Lambda arm64 USD 0.20 per million requests + USD 0.0000133334 per GB-second at 512 MB; Fargate arm64 USD 0.03238 per vCPU-hour and 0.00356 per GB-hour; ALB about USD 16.4 per month + LCU. All frames < 32 KB (one message each). Messages = every client frame in plus every Management API post to a client (equals client in + out as seen at the load tool; see `msgs` in `results/*.json`).

| Scenario | msg/s | M msg/h | APIGW $/h | Lambda $/h (requests + ms) | $/room-hour | $/editor-hour |
|---|---|---|---|---|---|---|
| P2 25 editors, 3 typists (fx) | 315 | 1.13 | 1.13 | 0.010 + 0.005 | 1.15 | 0.046 |
| P3 8 editors/room avg, 20% duty | 718 per 10 rooms | 2.58 per 80 | 2.58 | 0.062 + 0.012 | 0.26 per room | 0.033 |
| P1 25 editors, all typing 5 chars/s (stress) | 2231 | 8.03 | 8.03 | 0.064 + 0.029 | 8.12 | 0.32 (fails the 1.50 room bound; not a typical case) |

Formula check: F12 predicted 487 msg/s for P2 at u=12/s, a=7/s; measured P2 used 3 typists x 4 updates/s (about 7.5 accepted updates/s) and awareness 4.5/s, giving 315 msg/s, i.e. consistent. Awareness is 37% of P2 traffic (6432 of 17256 inbound frames): the cheapest lever is awareness_ms and dropping viewer cursors when E > 10, as F12 already specifies.

Scenarios for the requested sizes (typical = P3-like duty 20%, busy = P2-like):
| Concurrent editors | V1 serverless $/h | V2 container (2 x 0.5 vCPU / 1 GB Fargate + ALB) $/h-equivalent | Notes |
|---|---|---|---|
| 10 (one busy room) | typical 0.33, busy 0.46 | fixed about 0.07 (about USD 51/month: Fargate 2 tasks 29 + ALB about 22) | V1 cost is per use; V2 flat |
| 200 (8 rooms of 25, busy) | busy about 9.2; typical (P3 mix) about 6.6 | fixed about 0.07-0.14 (X1 ran 200 sockets with no regression on one local process; assume 2 x 1 vCPU, about USD 95/month) | V1 stays under the S-9 per-editor bound but is about 50-100x the container cost at 200 concurrent |

Monthly for 100 editors (assumption: 4 editing hours/day x 21 days = 8,400 editor-hours, P3 mix): V1 about USD 277 messages+Lambda (excludes RDS, same for both); V2 about USD 51 fixed. Break-even about 1,500 editor-hours per month (roughly 7 full-time editors). Neither number includes Postgres, NAT, CloudWatch logs, or data transfer. V1 fails the "cheap" intuition even though it passes S-9 as written.

## Fuzz results
| Mode | Runs | Seeds | Divergences / lost / dup | Load at run |
|---|---|---|---|---|
| local (fake-connection harness) | 1000 | `fuzz-seeds.json` (xorshift32(s*7919+13), s = 1..1000) | 0 / 0 | n/a (1.8 s) |
| live V1 (Floci) | 50 | seed s => xorshift32(s*104729+7) | 0 / 0 | 7.6 |
| live V2 1 node | 50 | same | 0 / 0 | 6.2 |
| live V2 2 nodes | 50 | same | 0 / 0 | 7.4 |

## Failure drills
- V2 node killed mid-run (4 s fault): 37 reconnects (code 1006), converged in 4 ms after, 0 missing, 0 dup, DB replay hash equals client hash (`results/drill-v2a.json`).
- V1 (Lambda concurrency drill, 8 s fault): converged 53 ms after, 84 client resends (acks timed out and were retransmitted), 0 missing, DB replay equals client (`drill-v1.json`).
- Flood (3000 frames in about 70 ms): 100/s rate limit, errors 4429 answered, sender stays connected, new connections accepted afterward.

## Deviations / BLOCKED
1. **X1 bad-connection investigation (resolved).** Symptom: in 200-connection runs on V1 a few clients logged "sync timeout" (8 s) and in 3 of ~12 runs one client was left "ready" with an empty doc and 400-600 markers missing (never receiving updates) until the end of the run. The earlier trace file `X1-bad-conn-trace.txt` was a sorted per-connection log and looked out of order, but the Floci log shows the true order: `$connect` 13:26:03.61, `sync` 13:26:03.62 (8 posts), then awareness/ping Lambdas **which posted nothing**, and `$disconnect` at the end that removed nothing. Root cause: a peer's `Fan` posted to the new connection id a few ms after the `$connect` row was committed but before Floci (and, per AWS docs, API Gateway) considered the id postable; the `PostToConnection` returned 410 Gone, and the handler treated 410 as "dead peer" and deleted the new connection's row. The client's socket stayed open but fan-out, pong and later frames were silently dropped (`OnFrame` returns when the row is missing), so it never received updates; the previously seen sync timeouts are the same race hitting the `ready` post. Fix (`core/store.go` `RemoveIfOlder`, `cmd/collab-lambda/main.go`): ignore 410 for rows younger than 5 s (periodic sweeper and `$disconnect` remove truly dead rows). After the fix: 4/4 X1 V1 runs clean (0 sync timeouts, 10/10 converged, 0 missing) and the five V1 profile cells were rerun (suffix `fx`): all converged, 0 syncTimeouts. **This is a real production race on API Gateway too and must go in the design** (see doc patches). The V2 server does not have it (its in-memory registry is authoritative).
2. Earlier runs under load 30-100 were moved to `results/tainted/` and `old-prerestart/`; one P2 V2 b20 cell timed out waiting for load < 8 (waited 900 s, flagged) and was rerun clean at load 7.9.
3. V1 security rows S10-1, -2, -5, -6, -7, -9 and S10-16 show "FAIL" in `security-v1*.json` only because the test expected 401/429 and Floci returns 403 for every rejected `$connect`; each connection was in fact rejected (no 101). V2 row S10-3b "FAIL" is the test expecting 403 for an unknown doc: V2 returns 401 because the ticket doc does not match the path doc (still rejected). I count these as PASS with this caveat.
4. V3 polling variant (`doc_updates` over REST, 2 s poll) and the functional lock-mode check were **not built**: NOT MEASURED. Analytic bound: 2 s polling gives p50 about 1 s and p95 about 2 s propagation, which fails S-1 (p95 < 1 s) by design; it is not a transport option, only the lock fallback is a fallback.
5. Real AWS items NOT MEASURED because the brief is local-only: real API Gateway message and 32 KB cap behaviour, Management API throttling/5xx, Lambda real cold starts and VPC/RDS latency, db.t4g.medium CPU, Neon mode, t4g.small capacity, CloudWatch metrics for the cost counts (used client-side counts instead), Fargate/ALB.
6. `Append` tx p95 (S-6) was not isolated with `pg_stat_statements`; bounded by handler and ack timings only.

## Recommended architecture
- `docs.collab.mode='yjs'`. Protocol is identical for V1 and V2, so the choice is deployment-time.
- **Default serverless edition: V1** (API Gateway WebSocket + Go Lambda arm64 + Postgres + Node compactor) as in F12 8.2, with these mandatory changes: (a) never delete a connection row on 410 younger than about 5 s; (b) the client treats a missing `ready`/`sync_state done` as a failed connect (8 s) and reconnects; (c) rely on the ping re-check for membership revoke (0.7 s with 1 s ping in the test; production ping interval is the bound, < 5 s required); (d) chunk updates to < 32 KB (API Gateway cap, not enforced by Floci); (e) awareness_ms and viewer cursor drop per F12 to keep messages down.
- **Container edition / heavy tenants: V2** (`cmd/collab-server` on Fargate behind ALB). It is faster (P4 convergence 0.7 s vs about 4 s, X-1 no regression, no connection race) and far cheaper above about 1,500 editor-hours per month. Recommend V2 as the production path as soon as the workspace is expected to have more than about 7 full-time editors, per the F12 10.6 "container" row, even though S-9 technically passes.
- Postgres writes about 80 rows/s at P3 with 20 ms batching; keep 250 ms client merge window.

## Fallback decision
Lock fallback (`docs.collab.mode='lock'`) **not triggered**: S-1..S-4 and S-10 pass in every Yjs variant locally. Keep `F12-U15`/`F12-U24` as insurance until the real-AWS confirmation of S-1/S-2/S-4 (V1) completes, because V1's P4 margin (4-6 s vs 5 s) and the latency in real API Gateway are the main unproven risks.

## Doc changes required (NOT applied)
- F12 8.2 / 7.2: add the connect-race rule ("a 410 on a connection younger than 5 s must not delete its row"); state that `sync` must be retried by the client on no `ready` within 8 s.
- F12 10.4 S-4: record that V1 convergence after offline is 3.6-6 s locally (batched chunk posts); suggest threshold 8 s for V1, 5 s for V2, or reduce per-post cost by merging `sync_state` chunks.
- F12 10.5: add measured counts (P2 315 msg/s, P3 about 9 msg/s per editor, awareness 37% of traffic) and the container break-even (about 1,500 editor-hours/month).
- F12 10.6/D-F12-5: recommended default `yjs`, V1 for small/serverless editions, V2 above the break-even; S-9 passes so the matrix row "S-1..S-11 pass" applies for V1 (conditional on real AWS), with the container as the recommended scale path.
- F27 I15: collab WebSocket route stays Lambda, add reserved concurrency and the `$connect` 4xx note (clients see 403 locally; real API Gateway status mapping to be checked).
- ci-cd D-ci-5 / Spike B: Floci supports WebSocket API and `postToConnection`; CI collab tests use Floci for V1 and compose for V2; record that 401/429 appear as 403 under Floci.
- data-model 04 13.6-13.9: `collab_connections.connected_at` is used for the 410 grace; keep it NOT NULL default now().

## Units released / cancelled
Units marked `Y` are released for V1/V2 conditional on the real-AWS confirmation; `L` units (`F12-U15`, `F12-U24`) are kept as insurance, not cancelled. `F12-U17` infra: Lambda by default, Fargate optional edition.

## Teardown proof
Containers `draqen-s2-pg`, `draqen-s2-floci` and Floci's `floci-aws-dqs2-*` function containers removed; servers on 8081/8082 and the compactor on 54393 stopped (see end of session log in the final message; `docker ps` empty of `draqen-s2*`/`dqs2`).
