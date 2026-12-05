# Wave 0 spikes: index, order, gates

Ten time-boxed spikes (S1-S10; SL1-SL3 are one-day local UI library spikes added and run Nov 20) answer the open technical questions that block Wave 1 (`19-build-order.md`, `ci-cd.md` section 18, `18-parallel-build-plan.md`). Each brief in this folder is written so an autonomous AI session can run it end to end without asking questions. Sources: `ci-cd.md` sections 17-18 (S1, S4, S6 = Spikes A, C, D), `features/F12` section 10 (S2 = Spike B, unit `F12:F12-U00`), `design-system.md` D-ds-4 / D-ds-8 (S5, S3), ADR-011/012, `15-performance-budget.md`. S7 and S8 are new (sync engine and gate/visibility cost; they prove ADR-012 and the central visibility function before F26/F04/F17 build on them). S9 and S10 (Nov 20) answer the multi-company questions of ADR-013: tier move by logical replication and fair queueing on shared workers. **Environment note:** S9 and S10 follow `HANDOFF.md` section 6 (account `<SPIKE_AWS_ACCOUNT_ID>`, profile `default`, region `us-east-2`, never `us-west-2`, resources `dqspike-*`, code in `spikes-work/`); where the common rules below say `us-west-2`, `awsquery` or `spikes-code/`, HANDOFF section 6 wins.

| Brief | Spike | Time box | Report |
|---|---|---|---|
| [S1-floci-verification.md](S1-floci-verification.md) | Floci as CI integration backbone | 2 d | `reports/S1-report.md` |
| [S2-collab-websocket.md](S2-collab-websocket.md) | Yjs collab transport (Lambda WS / container / lock) | 6 d | `reports/S2-report.md` |
| [S3-tiptap-shadow-dom.md](S3-tiptap-shadow-dom.md) | TipTap/ProseMirror inside Shadow DOM | 3 d | `reports/S3-report.md` |
| [S4-lambda-coldstart-db.md](S4-lambda-coldstart-db.md) | Go Lambda cold start + DB modes | 2 d | `reports/S4-report.md` |
| [S5-bundle-size-180kb.md](S5-bundle-size-180kb.md) | First-load JS <= 180 KB gz | 2 d | `reports/S5-report.md` |
| [S6-hybrid-realtime-push.md](S6-hybrid-realtime-push.md) | WebSocket push half of hybrid realtime | 2 d | `reports/S6-report.md` |
| [S7-sync-engine-prototype.md](S7-sync-engine-prototype.md) | Bootstrap + delta + local query worker, 100k issues | 4 d | `reports/S7-report.md` |
| [S8-gate-and-visibility-perf.md](S8-gate-and-visibility-perf.md) | Visibility predicate + RLS + gate cost at 1M issues | 3 d | `reports/S8-report.md` |
| [S9-tier-move-logical-replication.md](S9-tier-move-logical-replication.md) | Pooled to silo move with logical replication (row filters), freeze < 5 s | 3 d | `reports/S9-report.md` |
| [S10-fair-queueing.md](S10-fair-queueing.md) | Per-tenant fairness on shared SQS + Lambda workers | 3 d | `reports/S10-report.md` |
| [S12-archive-restore-latency.md](S12-archive-restore-latency.md) | Archive tiering: restore-on-read latency, frame size, backfill throughput, cost (F30; brief only, not run) | 1.75 d | `reports/S12-report.md` |
| [S13-aes-gcm-segment-overhead.md](S13-aes-gcm-segment-overhead.md) | AES-GCM cost on the browser database segments in a worker, Chromium, Firefox and WebKit (strict data rules, D-BDB-8; brief only, not run) | 1 d | `reports/S13-report.md` |
| S14 to S21 (proposals only, no brief file) | Evidence spikes of the simplification ledger (Dec 2 2026, owner rule D-B): issue_support/issue_stats inline, planning snapshots, settings registry, planning updates, merge equivalence harness, code catalogues, delivery telemetry, queue classes; briefs are in `review/simplification-evidence-ledger.md` section 6 | 18.5 d total | `reports/S14-report.md` .. `S21-report.md` |
| [SL1-dnd-library.md](SL1-dnd-library.md) | Drag-and-drop library inside the Shadow DOM (N11; run Nov 20: NO-GO, own engine) | 1 d | `reports/SL1-report.md` |
| [SL2-charts-library.md](SL2-charts-library.md) | Chart and graph-layout libraries (N11; run Nov 20: GO-WITH-FALLBACK charts, NO-GO graph libs) | 1 d | `reports/SL2-report.md` |
| [SL3-diff-library.md](SL3-diff-library.md) | Diff engine and viewer library (N11; run Nov 20: jsdiff GO, own viewer) | 1 d | `reports/SL3-report.md` |

Reports live in `docs/spikes/reports/` (create the folder). Existing docs name older paths (`docs/spikes/floci.md`, `docs/spikes/lambda-db.md`, `docs/spikes/F12-collab-spike-report.md`): the session also writes a one-line pointer file at that path to the new report so no link breaks. Throwaway code goes in `<DRAQEN_ROOT>/spikes-code/<Sx>/` (a sibling of `docs/`, never inside `draqen-api` or `draqen-ui`). Only reusable pieces named in the brief are later promoted by their build unit.

## Common rules (apply to every brief)

1. **Read-only on docs except**: new files under `docs/spikes/` and `docs/spikes/reports/`. Do not edit ADRs, F-docs or `98-decisions-register.md`; the report states the proposed edits ("Doc changes required") and the integrator applies them.
2. **No questions**: when the brief is silent, choose the cheaper option, record the choice under "Deviations" in the report, and continue. If a hard blocker appears (missing credentials, tool not installable), record it as `BLOCKED` with the exact error and run every part that does not need it.
3. **AWS** (S1 partial, S2, S4, S6): use the account, profile and region fixed in `HANDOFF.md` section 6 (the `awsquery` skill is no longer available). Allowed only in a **dev/sandbox account, `stage=spike`**, region `us-east-2` (ADR-011 section 9). If `awsquery` cannot establish a non-production account, do not deploy: mark the AWS parts `BLOCKED`. Never touch resources not created by the spike.
4. **Tags on every AWS/Neon resource**: `draqen-spike=<Sx>`, `draqen-owner=ai-session`, `draqen-ttl=<YYYY-MM-DD, start date + time box + 2 days>`. Resource names carry the prefix `dqspike-<sx>-`. Teardown is part of the brief; run it even when the spike fails, and list the teardown proof (final tag query returns zero resources) in the report.
5. **Cost caps** are hard: track spend (`aws ce get-cost-and-usage` filtered by the tag, or the service estimate); at 80% of the cap stop load generation, at 100% tear down immediately and report what was not measured.
6. **Measure properly**: each latency number needs N >= the stated sample count, p50/p95/p99, the machine/instance type, tool versions, and the raw data file in `spikes-code/<Sx>/results/` (CSV/JSON). Warm-up runs are excluded and said so. A criterion without data is `NOT MEASURED` and counts as fail for gates.
7. **Verdict vocabulary** for every criterion: `PASS`, `FAIL`, `NOT MEASURED`. Overall: `GO`, `GO-WITH-FALLBACK (name)`, `NO-GO`.
8. **Commits**: do not commit to company repos from a spike. Spike code stays in `spikes-code/`; the report and brief edits are the only tracked output in `docs/`. Git branch if committing docs: `spike/w0-<sx>-<slug>`.
9. **Secrets**: no credentials, DSNs or tokens in the report or code; read from env or SSM; Neon connection strings only from `NEON_API_KEY` / `NEON_DATABASE_URL` env vars.
10. Report template is at the end of each brief; copy it to `reports/Sx-report.md` and fill it in. Final chat reply of the session: verdict, 3 key numbers, report path (under 80 words).

## Dependencies and what each spike blocks

Unit IDs refer to `19-build-order.md` / `tools/work-units/work-units.json`.

| Spike | Needs (inputs) | Blocks (decision consumers) | Blocked build units |
|---|---|---|---|
| S1 Floci | none (Docker; AWS only for the real-AWS comparison, optional) | CI stage 7 (`ci-cd.md` section 3), `dq up`, test layer plan (`testing-strategy.md`, D-test-9), D-ci decisions on emulator | `F27:I22` (Floci stack and spike suite), `F00:U30` (Floci e2e), `F00:U26` (`dq` CLI up/dev), `F01:F01-U29` (Playwright on Floci), every "integration (Floci)" test unit |
| S2 Collab | S1 helps (Floci WebSocket API check) but not required; AWS dev account; Neon or RDS | `docs.collab.mode` (yjs vs lock), D-F12-5, D-ci-5, F27 collab WebSocket route | `F12:F12-U00` is the spike itself; all F12 units marked `Y`; `F27:I15` collab half; `F12:F12-U17` infra variant (Lambda vs Fargate) |
| S3 TipTap Shadow DOM | none (browsers via Playwright) | D-ds-8, ADR-003 gotchas, ADR-007 editor wrapper, editor placement (shadow / slot / iframe) | `F12:F12-U17` (shared editor package), F04 composer and issue detail UI, F26 shell Shadow DOM strategy for portals (`F26:F26-U02`) |
| S4 Lambda + DB | AWS dev account (RDS arms first); **Neon arm PENDING (owner creates a Neon project and exports `NEON_API_KEY` / `NEON_DATABASE_URL`)**; S1 only for parity run | default `dbAccess` per env (ADR-011 section 5), pool settings in `F00` config defaults, D-F00-3 pgx exec mode, provisioned concurrency decision, `api` memory | `F00:U05` (DB layer defaults), `F27:I70`-`I72` (Neon default stack, `dq neon`, DR), `F27:I05`/`F27:I06` (RDS, Proxy comparison modes), `F27:I13` (api memory), `F27:I02` |
| S5 Bundle 180 KB | none | D-ds-4 actuals, allocation table (design-system 7.5), `size-limit` config, shell dependency choices | `F26:F26-U01` (repo scaffold + size-limit), `F26:F26-U02`, `F26:F26-U09` (store/RTK), every UI-kit component unit that consumes the 35 KB core budget |
| S6 Hybrid push | AWS dev account; S2 shares the WebSocket construct knowledge (not required) | `pushTransport` default (ws vs sse), `rt.mode`, F17 RULE-42/43, F27 6.7 cost line | `F17:F17-U32`, `F17:F17-U33`, `F27:I35`, `F27:I15` stream half, `F26:F26-U14` (hybrid transport) |
| S7 Sync engine | S5 numbers (17 KB sync slice) soft; S8 data shape soft; none hard | ADR-012 defaults (50k cap, worker vs main, Dexie vs raw IDB, 90-day scope), F26 8.2/8.8 | `F26:F26-U10`..`U16` (IDB wrapper, engine host, bootstrap, delta, query-engine host), `F26:F26-U15`, `F17:F17-U14`/`U15`/`U31` (delta, bootstrap, manifest), `F04:F04-U33` |
| S8 Gate + visibility | Docker Postgres 16; Neon parity (H14) **REQUIRED but PENDING the owner's Neon project/key**, run later; data-model docs 01/02 | central visibility function (01 section 4.4), index plan in data-model/02, `/v1/issues` list p95, bootstrap chunk size, gate-in-tx contract (F04/F06) | `F00:U11` (visibility composer), `F00:U10` (authz engine), `F00:U12` (change_log/sync id), `F04:F04-U05`, F06 gate units, `F26:F26-U13` chunk size |
| S9 Tier move | Docker Postgres 15/16/17 (core); AWS RDS in `us-east-2` (timing, parameter group); Neon key optional (PENDING); S8 generator and schema subset | `tenant_moves.method` default, `move.write_pause_target_s` (30 s to 5 s?), replica identity DDL rule for every tenant table, silo construct, replication roles | `F00:U42`..`U54` acceptance, `F25-U45`..`U55` (move wizard, `tenant.move`/`tenant.verify`), F27 `silo` construct, DDL freeze of tenant tables (F01..F06) |
| S10 Fair queueing | Docker (Postgres 16, Floci) for logic; AWS `us-east-2` SQS + Lambda + small RDS for fairness numbers; S1 Floci config | fairness mechanism (SQS fair queue / FIFO group / table dispatcher), ESM `maxConcurrency` and reserved concurrency per tier, relay publish budget, DLQ and retry rules, consumer share-cap decision | `F00` `Queue.Publish`/relay units, F27 queue and worker constructs and 10.3, `F17:F17-U32`, F25 limits fields (`queue_weight`, `jobs_max_running`), jobs.md alarms |

Everything in Wave 1 other than `F00:U00` waits for the **Wave 0 exit gate** (`ci-cd.md` end of section 18): S1, S2, S4, S6 reports merged (A-D). S3, S5, S7, S8 are added to the gate by this README; they do not block `F00:U00` but they block the units in the table above.

## Launch order and parallelism

```
Day 0  ──┬─ S1 Floci (2d)            [Docker only]            ┐
         ├─ S3 TipTap Shadow (3d)    [browsers]                │ all independent: start together
         ├─ S5 Bundle 180 KB (2d)    [node]                    │ (3 sessions on a laptop is fine,
         └─ S8 Gate+visibility (3d)  [Docker PG + Neon]        ┘  S8 is the heaviest on CPU/disk)
Day 0-1  ── get AWS dev account verified once with `awsquery` (shared by S2, S4, S6)
Day 1  ──┬─ S4 Lambda+DB (2d)        [AWS + Neon]             start as soon as AWS is verified
         └─ S2 Collab (6d)           [AWS + Neon/RDS]         longest; start first among AWS spikes
Day 2  ──── S6 Hybrid push (2d)      [AWS]                    after S4 finishes its DB-heavy bursts
Day 3  ──── S7 Sync engine (4d)      [browsers, node]         after S5 reports actual React/RTK sizes (soft);
                                                              reuse S8's generator spec for field shapes
Day 4  ──┬─ S9 Tier move (3d)        [Docker PG, then RDS us-east-2]  local part can start on Day 0 (no cost)
         └─ S10 Fair queueing (3d)   [Docker/Floci, then SQS+Lambda us-east-2]  local part can start on Day 0
Day 6  ──── Wave 0 exit gate review
```

**Batch 46 note (Dec 5 2026):** after the S9 local report the owner accepted ADR-014 and ADR-013 (status lines edited, conditions copied from the report recommendation); D-MC-12 and D-MC-16 still wait for S11; the S9 AWS arm and open items O1, O2 remain needed for the silo promise.

**Owner decisions of Dec 5 2026 (`features/DECISIONS-ANSWERED.md` batch 44):** (1) run the **local part of S9 first** (Docker Postgres, no cost, B44-5); after it ADR-014 and then ADR-013 are to be accepted, and the D-MC defaults except D-MC-12 and D-MC-16 (those wait for S11); the S10 and S9 AWS arms are still needed for the silo promises (the ADR-013 wording of what the S9 and S10 results must show is Not verified here). (2) The AWS ceiling of USD 98 is approved **only after the `cdk diff` and the cost estimate are shown to the owner**, and **one spike at a time** (B44-7); this replaces the parallel-session rule below for the AWS-deploying spikes. Rules for parallel sessions (superseded for AWS-deploying spikes by the one-at-a-time rule above): at most **two AWS-deploying sessions at once** (S2 + one of S4/S6) to keep spend attributable and avoid RDS connection/account quota contention; S4 and S6 must not run load simultaneously against the same API Gateway account quota (they use separate stages, region quota check in each brief). S2/S4 share one Neon project only through separate branches. Critical path: S2 (6 d) in parallel with `F00:U00`; every other spike finishes inside it. S9 and S10 are not part of the Wave 0 exit gate (they gate the multi-company/silo units, ADR-013); their AWS parts are two further AWS-deploying sessions: do not run them together with S2 plus S4/S6 (rule above), run them after, or one at a time. Total spike effort 30 session-days; wall clock about 6-7 days with 3-4 concurrent sessions.

## Go/no-go checklist

Fill the Result column from each report's overall verdict. The gate passes when every `Required` row is `GO` or `GO-WITH-FALLBACK` with the fallback's doc changes merged. **Status Nov 19:** S1, S2, S2b, S3, S5, S7 and S8 are reported and their doc patches applied (`PATCH-LOG.md`); S4 and S6 need real AWS and are scheduled for the Saturday sandbox run (section below). Local-only verdicts (S1, S2, S2b, S7, S8) carry an explicit real-AWS or real-browser confirmation item.

| # | Spike | Required for | Pass criterion (summary; exact numbers in brief) | Fallback if fail | Result (final verdict) | Report |
|---|---|---|---|---|---|---|
| 1 | S1 Floci | Wave 0 gate, CI stage 7 | >= 80% checklist, Go arm64 Lambda + API GW v2 authorizer + SQS + Scheduler pass, full stack up <= 90 s, 20 green runs, flake < 5% | `sam local` + testcontainers + nightly real-AWS CI account smoke | **GO-WITH-FALLBACK**: Floci adopted for CI stage 7 with tuned config (scoreboard 9 pass / 8 partial / 1 fail of 18; authorizer cache, streaming abort, SES inbound, RDS Proxy, CodeDeploy canary covered by the nightly real-AWS smoke); adoption-rule override "proposed, owner to confirm" | `reports/S1-report.md` |
| 2 | S2 Collab | Wave 0 gate, F12 `Y` units | S-1..S-11 of F12 10.4: p95 < 1 s, 100% convergence, cost <= $0.10/editor-hour | container server (cost fail only) / `docs.collab.mode=lock` | **GO (optional collab)**: V1 (API Gateway WebSocket + Lambda + Postgres) viable on protocol and cost, V2 container for latency-critical rooms; conditional on a real-AWS confirmation of S-1/S-2/S-5/S-6 (PENDING, Saturday); collab is the optional upgrade, not the default (owner decision Nov 19, see S2b) | `reports/S2-report.md` |
| 2b | S2b Lock default + polling | F12 lock mode (default path), F27 polling cost | 45 scripted and browser checks: one acquire winner in 100, crash freed <= expiry, takeover, stale-save rejection, crash recovery, partition, polling p95 <= interval + 0.3 s, 1,000 clients at 5 s < 50% core | n/a (this is the default path) | **GO**: single-editor lock is the default document mode with the measured defaults (heartbeat 30 s, expiry 90 s, takeover 60 s, autosave 5 s, poll 5 s). Three conditions applied in F12 12.15: draft cap/compression/delta (U40), worker heartbeat + visibility + expiry banner (U41), real-AWS polling confirmation PENDING (Saturday) | `reports/S2b-report.md` |
| 3 | S3 TipTap | Phase 1 UI (composer, issue detail) | 100% P0 cases pass in Chromium, Firefox, WebKit inside shadow root | light-DOM slot, then same-origin iframe | **GO: open shadow root** (`injectCSS:false`, 13/13 P0 in all three engines; closed root NO-GO for Safari; slot and iframe not needed, iframe kept as documented fallback) | `reports/S3-report.md` |
| 4 | S4 Lambda+DB | Wave 0 gate, F00:U05 defaults | cold p50 < 150 / p95 < 300 / p99 < 500 ms; first query p95 < 500 ms (rds) / < 600 ms (neon, wake reported separately); zero connection errors at burst 500 | provisioned concurrency, RDS Proxy, Neon pooled, smaller binary | **PENDING (Saturday AWS sandbox: RDS and Lambda arms first; Neon arm PENDING the owner's Neon key, UNMEASURED; Neon is the DEFAULT database, owner decision Nov 20)** | `reports/S4-report.md` (not yet written) |
| 5 | S5 Bundle | `F26:F26-U01` size-limit config | first-load gz <= 180 KB with real React 19 + RTK + router + shell stubs; slices within allocation | drop/replace libs per ladder in brief; waiver needs product owner | **PASS (<= 160 target)**: skeleton 107.8 KB gz / 92.6 KB brotli; allocation re-based (React 66, RTK 10) with caveats; Preact alias not adopted | `reports/S5-report.md` |
| 6 | S6 Hybrid push | Wave 0 gate, F17-U32/F27-I35 | push p95 < 1 s at 200 conns, poll p95 < 5 s at 500 pollers, no lost invalidation, cost within +-50% | `pushTransport: sse` or `rt.mode=poll` | **PENDING (Saturday AWS sandbox)**; default deployments already ship `features.push=off` (poll every 5 s), so push is not on the critical path | `reports/S6-report.md` (not yet written) |
| 7 | S7 Sync engine | F26 UI units, ADR-012 defaults | 100k issues: heap <= 240 MB, IDB <= 120 MB, filter+sort p95 <= 100 ms, bootstrap apply <= 30 s, no long task > 50 ms on main | lower `max_issues`, main-thread engine for small data, raw IDB instead of Dexie, server-driven lists | **GO with one design change**: segment-layout IDB persistence; defaults stay 50k (100k feasible); Firefox/WebKit, real device and Chrome trace remain acceptance gates | `reports/S7-report.md` |
| 8 | S8 Gate+visibility | F00:U11, F04, F06, F26 chunking | list p95 < 150 ms at 1M with full predicate + RLS; RLS overhead <= 15%; gate cost <= 30 ms p95 | index/materialisation changes (see brief), predicate caching per request, team-partition fallback | **GO-WITH-CHANGES** (applied): three new indexes, customer predicate as UNION, exact `team_issue_counts`, FTS prefix title search; `sync_id` counter row decided (events 1.4); Neon parity (H14), admin `list_my_assigned`, cold-cache RDS numbers still PENDING | `reports/S8-report.md` |
| 9 | S9 Tier move | ADR-013 silo tier, F25 move wizard, DDL rule for tenant tables | H1-H13 of brief: row-filter publication copies only the tenant, replica identity variant works, cut-over write freeze p95 < 5 s at 200 tx/s (10k/100k/1M issues, pool of 50 tenants), lag p95 < 2 s, 0 lost/duplicate/wrong-DB writes, 8/8 injected faults detected, rollback without loss, RDS parameter group works | `copy_readonly` window, or `outbox_replay` (per-tenant COPY + change_log catch-up); silo at creation only for big companies | **LOCAL PART RUN (Dec 5 2026, revision 2)**: GO-WITH-CHANGES for `logical_replication`, cut-over and reverse replication verified on **Docker PG 16 only** (PG 15 and 17: filtered copy only); freeze 0.13 to 1.7 s at 10k, 1.2 to 2.2 s at 100k; 0 lost, 0 duplicate-row, 0 out-of-window writes by a commit-timestamp oracle in 21 cut-overs; 8/8 injected faults detected; replica identity `FULL`, BYPASSRLS roles needed; open: rollback flip-back 17 s in 2 of 15 runs, transient partial-tx visibility after sync (3 probes), tail verify 1.16 s at 100k, H13 fallback FAIL. **NOT RUN, PENDING AWS**: RDS pair, 1M size, authoritative timings; Neon PENDING key | `reports/S9-local-report.md` (`reports/S9-report.md` after the AWS arm) |
| 10 | S10 Fair queueing | ADR-013 noisy-neighbour control, F27 queue/worker constructs | quiet-tenant queue latency p95 < 5 s (p99 < 10 s) at 100 msg/s total while one tenant enqueues 100k; 0 healthy messages in DLQ; fairness cost <= +25% per million messages; priority-lane p95 < 2 s unchanged | FIFO groups on hot queues, or table dispatcher with per-company publish budget (`jobs` table, `SKIP LOCKED`) | **NOT RUN** (AWS sandbox run; local logic on Docker/Floci) | `reports/S10-report.md` (not yet written) |
| SL1 | SL1 DnD library | F26-U45, design-system 4.4 | H1-H7: shadow root in 3 engines, <= 12 KB gz lazy, no body nodes, keyboard, 10k rows | own pointer-events engine | **NO-GO (all libraries; own engine kept; repeated runs N=10 confirm)**: dnd-kit rewrite 31.9 KB gz and `document.body`/document listeners, Pragmatic no drag in shadow root, SortableJS board drop off by one; own engine passes H1-H6 at 1 to 2 KB gz; real touch/pen on Firefox/WebKit synthetic only | `reports/SL1-report.md` |
| SL2 | SL2 Charts and graph layout | F23-U21, design-system 5.35, 5.24 | H1-H7: 8 chart types, hover p95 < 16 ms, <= 20 KB gz lazy, 500-node layout < 500 ms | own primitives; own layered layout | **GO-WITH-FALLBACK (own prims)** charts: `d3-shape` + `d3-array` + own scales 12.2 KB gz, hover p95 0.2 ms Chromium / 3.3 ms Firefox at 100k x 8; **NO-GO** uPlot, Chart.js, ECharts, Plot, Lightweight Charts, `d3-scale` stack (20.87 KB); graph: dagre 536 ms p95 Firefox and elkjs licence/size NO-GO, own layout 1.4 ms; open: real-pointer p95, screen-reader check | `reports/SL2-report.md` |
| SL3 | SL3 Diff library | F29 9.4, design-system 5.36, 5.37 | H1-H6: 5,000-line diff p95 < 150 ms, 20 fixtures, 60 fps on 20k rows, axe clean, <= 15 KB gz | own Myers engine (2.4 KB gz, also passes) | **GO (engine only)**: jsdiff 9.0.0 worker 4.6 KB + own viewer 4.8 KB = 9.4 KB gz, p95 5 to 18 ms, 20/20 fixtures, axe 0; viewer libraries NO-GO (CodeMirror merge 84.5, `@pierre/diffs` 78.7, Monaco 683, react-diff-view 17.4 KB gz); needs `maxEditLength` guard; Shiki cold start 1.5 s in WebKit (F29 follow-up SL3b) | `reports/SL3-report.md` |
| SL3b | SL3b Shiki cold start | F29 9.4 highlighting | cold 100-line viewport <= 120 ms, cached <= 40 ms | highlight.js core (12 to 21 ms cold) | **GO, conditional**: `createJavaScriptRegexEngine({target:'ES2018'})` (WebKit cold TS 1,484 to 115 ms), idle warm-up >= 90 lines, plain text first; precompiled grammars rejected; Firefox cold TS 343 ms / Go 163 ms stays behind plain text; chunk 71.5 KB gz for first TS | `reports/SL3b-report.md` |

**SL verdict summary (Nov 20, batch 16):** SL1 NO-GO (own pointer-events engine); SL2 charts GO-with-fallback (`d3-shape` + `d3-array`, own scales); SL2 graph NO-GO (own layered layout with cycle handling); SL3 jsdiff engine GO with `maxEditLength` guard (own viewer); SL3b Shiki GO conditional (ES2018 regex target, idle warm-up, plain text first; F29 keeps Shiki). JSON diff default `keyOrder: 'ignore'`. Final chart palette in design-system 2.4. **Follow-up proposals (not decisions):** (1) incremental chart update, because resize and legend toggle are full remounts of 10 to 35 ms at 100k x 8, over one frame in Firefox; (2) the SL2 "newer chart options" research (SL2 report section 8) is UNVERIFIED because web search failed (HTTP 402); redo it; (3) real-device and screen-reader checks pending by the owner: iPhone 14 Plus touch, VoiceOver on Mac Safari, colour filters (`MANUAL-CHECKS.md` section 4).



> **OWNER OVERRIDE (Nov 20):** the sandbox below was written for a dedicated new account in us-west-2. The owner decided instead: company default dev account `<SPIKE_AWS_ACCOUNT_ID>` (profile `default`), region **us-east-2** (never us-west-2), create and destroy ONLY `dqspike-*` resources, never touch existing resources, Neon rows PENDING until the owner provides a key. `HANDOFF.md` section 6 is authoritative; region strings and ARNs in this section were switched to us-east-2 and the IAM JSON must be adapted to the existing IAM user (read-only permission check first).

## AWS sandbox plan for Saturday (S4, S6 and the S2/S2b real-AWS confirmations)

Nothing below has been created: no AWS resource, role, budget or Neon project exists yet. This section is the plan to approve before the run. It follows the repo guidance (`/<WORKSPACE>/CLAUDE.md`): infrastructure as code (CDK, TypeScript), the AWS MCP server or the AWS CLI profile `agent-toolkit` (browser-authenticated with `aws login`, region `us-east-2`), no static keys, no secret in chat, files or logs.

### What must be measured (the only things that need real AWS)
| Spike | Needs real AWS for | Brief reference | Cap |
|---|---|---|---|
| S4 | cold start of the Go `api` Lambda (>= 500 cold starts per memory size 256/512/1024/1769 MB, `rds`, `rds-proxy` first; **`neon` is the primary mode but runs later, as soon as the key exists**), first DB query, burst 100 to 500 concurrent with reserved concurrency 40 (no SQLSTATE 53300), RDS Proxy pinning, RLS through the pooler, freeze/thaw, Neon wake, factor sweep (binary size, VPC, parallel SSM) | `S4-lambda-coldstart-db.md` | USD 40 |
| S6 | API Gateway WebSocket push at 200 connections (p95 < 1 s), poll p95 < 5 s at 500 pollers, reconnect storms, 2 h cap soak (10 clients), kill switch, cost per million messages, visibility leak test | `S6-hybrid-realtime-push.md` | USD 25 |
| S2 confirmation | collab V1 on API Gateway WebSocket + Lambda + RDS: S-1, S-2, S-5, S-6 and the P4 margin (only proven against Floci), 401/429 status mapping on `$connect` | `reports/S2-report.md` "Recommended architecture", F12 10.4 | USD 8 |
| S2b confirmation | HTTP API + Lambda + RDS (Proxy) p50/p95/p99 of `GET /v1/changes` and `GET .../content` conditional polls at 200 and 1,000 clients and 1, 2, 5, 10 s; lock acquire burst of 100; heartbeat and draft PUT latency (100 editors x 20 KB and 100 KB); Lambda billed duration (assumed 15 ms at 256 MB); real request cost per hour; manual Chrome background-tab throttling check of the worker heartbeat (F12 12.15) | `reports/S2b-report.md`, F12 12.15 condition 3 | USD 7 |
| S9 | RDS PostgreSQL 16 pair with `rds.logical_replication=1`: row-filter publication/subscription between two instances, freeze, lag and copy time at 100k and 1M issues, roles and parameter reboot (region `us-east-2`, account `<SPIKE_AWS_ACCOUNT_ID>`, profile `default`) | `S9-tier-move-logical-replication.md` | USD 10 |
| S10 | SQS fair queue vs FIFO groups vs table dispatcher with Lambda consumers: quiet-tenant dwell time under a 100k-message burst, DLQ and retry storms, priority lane, cost per million (region `us-east-2`) | `S10-fair-queueing.md` | USD 8 |
| Neon (not AWS), **owner action pending** | S8 H14 parity run of the visibility suite and the S4 Neon arm (primary mode, run second); needs a Neon project in the chosen AWS region and `NEON_API_KEY` / `NEON_DATABASE_URL` as environment variables | `S8`/`S4` briefs, ADR-001 appendix | within the S4 cap, Neon plan fee separate |

The S2b polling run shares the S4 harness host and the S4 RDS instance (separate schema `dqspike_s2b`), and the S2 confirmation shares the S6 WebSocket construct knowledge; this is why the combined cap is lower than the sum of the briefs.

### Account and safety rules
1. **Account:** a dedicated sandbox account (alias to be named by the owner; not production). The session must show `aws sts get-caller-identity` and the alias to the owner before any deploy; a mismatch stops the run.
2. **Region:** `us-east-2` only (ADR-011 section 9); an SCP or the explicit-deny guard below blocks every other region. Global services used (IAM, CloudFront not used) are allowed through `NotAction` exceptions only where needed.
3. **Prefix and tags:** every resource is named `dqspike-<sx>-...` and tagged `draqen-spike=<Sx>`, `draqen-owner=ai-session`, `draqen-ttl=<YYYY-MM-DD>` (start date + time box + 2 days); applied by a CDK `Tags` aspect at app level, not by hand.
4. **Credentials:** `aws login` profile `agent-toolkit` (short-lived); the CDK deploy role is the spike role below. DB passwords are generated by Secrets Manager (CDK `Credentials.fromGeneratedSecret`); the session never reads secret values (no `get-secret-value`); Neon DSNs only from the environment variables `NEON_API_KEY`, `NEON_DATABASE_URL`.
5. **Load generators run inside the sandbox region** (EC2 `c7g.medium` for S4/S2b, a second one for S6) to avoid laptop latency in the numbers; security groups never open `0.0.0.0/0` on 5432.
6. **At most two AWS-deploying sessions at once** (README rule); S4 and S6 do not generate load at the same time (API Gateway account quota).
7. **Hard stop:** budget alarm at 50% and 80% of the cap, stop all load at 80%, destroy at 100% (see budget guard).

### IAM proposal: spike role limited to a prefix and tag (to be validated with IAM Access Analyzer before use)
Two layers. (1) `dqspike-deployer`, the identity the session assumes (permission boundary attached), may only drive CloudFormation for stacks named `dqspike-*` and pass one execution role. (2) `dqspike-cfn-exec`, the CloudFormation service role, holds the service permissions, each limited by resource name prefix, request tag or condition where the service supports it. Resource-level tag conditions are not available for every API (for example `ec2:RunInstances` conditions by request tag only on create), so the guard policy also denies by region, instance class and a short list of expensive services. Placeholders: `<ACCOUNT_ID>` is replaced when the sandbox account exists.
Deployer policy (identity policy on `dqspike-deployer`):
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CfnOnSpikeStacksOnly",
      "Effect": "Allow",
      "Action": ["cloudformation:CreateStack", "cloudformation:UpdateStack", "cloudformation:DeleteStack", "cloudformation:CreateChangeSet", "cloudformation:ExecuteChangeSet", "cloudformation:DeleteChangeSet", "cloudformation:DescribeStacks", "cloudformation:DescribeStackEvents", "cloudformation:DescribeStackResources", "cloudformation:DescribeChangeSet", "cloudformation:GetTemplate", "cloudformation:ListStackResources"],
      "Resource": "arn:aws:cloudformation:us-east-2:<ACCOUNT_ID>:stack/dqspike-*/*"
    },
    {
      "Sid": "CfnValidateAndList",
      "Effect": "Allow",
      "Action": ["cloudformation:ValidateTemplate", "cloudformation:ListStacks", "cloudformation:GetTemplateSummary"],
      "Resource": "*"
    },
    {
      "Sid": "PassOnlyTheSpikeExecutionRole",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": "arn:aws:iam::<ACCOUNT_ID>:role/dqspike-cfn-exec",
      "Condition": {"StringEquals": {"iam:PassedToService": "cloudformation.amazonaws.com"}}
    },
    {
      "Sid": "CdkBootstrapArtifactsOnly",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket", "s3:GetBucketLocation"],
      "Resource": ["arn:aws:s3:::cdk-dqspike-assets-<ACCOUNT_ID>-us-east-2", "arn:aws:s3:::cdk-dqspike-assets-<ACCOUNT_ID>-us-east-2/*"]
    },
    {
      "Sid": "ObserveSpikeResourcesReadOnly",
      "Effect": "Allow",
      "Action": ["tag:GetResources", "ce:GetCostAndUsage", "budgets:ViewBudget", "cloudwatch:GetMetricData", "cloudwatch:GetMetricStatistics", "cloudwatch:ListMetrics", "logs:StartQuery", "logs:GetQueryResults", "logs:FilterLogEvents", "logs:DescribeLogGroups", "rds:DescribeDBInstances", "rds:DescribeDBProxies", "lambda:GetFunction", "lambda:GetFunctionConfiguration", "lambda:InvokeFunction", "apigateway:GET", "ec2:DescribeInstances", "sts:GetCallerIdentity"],
      "Resource": "*",
      "Condition": {"StringEquals": {"aws:RequestedRegion": "us-east-2"}}
    },
    {
      "Sid": "SsmSessionToLoadHostsOnly",
      "Effect": "Allow",
      "Action": ["ssm:StartSession", "ssm:SendCommand", "ssm:GetCommandInvocation"],
      "Resource": ["arn:aws:ec2:us-east-2:<ACCOUNT_ID>:instance/*", "arn:aws:ssm:us-east-2::document/AWS-RunShellScript", "arn:aws:ssm:us-east-2::document/AWS-StartSSHSession"],
      "Condition": {"StringEquals": {"aws:ResourceTag/draqen-owner": "ai-session"}}
    },
    {
      "Sid": "DenyOutsideRegion",
      "Effect": "Deny",
      "NotAction": ["iam:*", "organizations:*", "sts:*", "budgets:*", "ce:*", "tag:*", "support:*", "cloudformation:ValidateTemplate"],
      "Resource": "*",
      "Condition": {"StringNotEquals": {"aws:RequestedRegion": "us-east-2"}}
    },
    {
      "Sid": "DenySecretValueReads",
      "Effect": "Deny",
      "Action": ["secretsmanager:GetSecretValue", "secretsmanager:BatchGetSecretValue"],
      "Resource": "*"
    }
  ]
}
```
Execution role policy (identity policy on `dqspike-cfn-exec`, trusted by `cloudformation.amazonaws.com`, same permission boundary):
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CreateOnlyWithSpikeTags",
      "Effect": "Allow",
      "Action": ["ec2:RunInstances", "ec2:CreateSecurityGroup", "ec2:CreateVpc", "ec2:CreateSubnet", "ec2:CreateRouteTable", "ec2:CreateInternetGateway", "ec2:CreateVpcEndpoint", "ec2:CreateTags", "rds:CreateDBInstance", "rds:CreateDBSubnetGroup", "rds:CreateDBParameterGroup", "rds:CreateDBProxy", "rds:AddTagsToResource", "lambda:CreateFunction", "lambda:TagResource", "sqs:CreateQueue", "sqs:TagQueue", "logs:CreateLogGroup", "logs:TagResource"],
      "Resource": "*",
      "Condition": {"StringEquals": {"aws:RequestTag/draqen-owner": "ai-session", "aws:RequestedRegion": "us-east-2"}, "ForAllValues:StringEquals": {"aws:TagKeys": ["draqen-spike", "draqen-owner", "draqen-ttl"]}}
    },
    {
      "Sid": "ManageResourcesCarryingSpikeTag",
      "Effect": "Allow",
      "Action": ["ec2:*", "rds:*", "lambda:*", "apigateway:*", "execute-api:ManageConnections", "sqs:*", "logs:*", "cloudwatch:PutMetricAlarm", "cloudwatch:DeleteAlarms", "secretsmanager:CreateSecret", "secretsmanager:DeleteSecret", "secretsmanager:TagResource", "secretsmanager:PutResourcePolicy", "ssm:PutParameter", "ssm:DeleteParameter", "ssm:AddTagsToResource"],
      "Resource": "*",
      "Condition": {"StringEquals": {"aws:ResourceTag/draqen-owner": "ai-session"}}
    },
    {
      "Sid": "PrefixedNamesWhereTagConditionsAreUnavailable",
      "Effect": "Allow",
      "Action": ["iam:CreateRole", "iam:DeleteRole", "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy", "iam:GetRole", "iam:PassRole", "iam:TagRole", "iam:CreateInstanceProfile", "iam:DeleteInstanceProfile", "iam:AddRoleToInstanceProfile", "iam:RemoveRoleFromInstanceProfile"],
      "Resource": ["arn:aws:iam::<ACCOUNT_ID>:role/dqspike-*", "arn:aws:iam::<ACCOUNT_ID>:instance-profile/dqspike-*"],
      "Condition": {"StringEquals": {"iam:PermissionsBoundary": "arn:aws:iam::<ACCOUNT_ID>:policy/dqspike-boundary"}}
    },
    {
      "Sid": "LogsSsmSecretsByPrefix",
      "Effect": "Allow",
      "Action": ["ssm:GetParameter*", "ssm:PutParameter", "ssm:DeleteParameter", "logs:*", "secretsmanager:CreateSecret", "secretsmanager:DeleteSecret", "secretsmanager:TagResource"],
      "Resource": ["arn:aws:ssm:us-east-2:<ACCOUNT_ID>:parameter/dqspike-*", "arn:aws:logs:us-east-2:<ACCOUNT_ID>:log-group:/aws/lambda/dqspike-*", "arn:aws:logs:us-east-2:<ACCOUNT_ID>:log-group:/dqspike-*", "arn:aws:secretsmanager:us-east-2:<ACCOUNT_ID>:secret:dqspike-*"]
    },
    {
      "Sid": "DenyExpensiveOrOutOfScope",
      "Effect": "Deny",
      "Action": ["ec2:RunInstances"],
      "Resource": "arn:aws:ec2:us-east-2:<ACCOUNT_ID>:instance/*",
      "Condition": {"StringNotLike": {"ec2:InstanceType": ["t4g.*", "c7g.medium", "c7g.large"]}}
    },
    {
      "Sid": "DenyRdsClassesAboveSpikeNeed",
      "Effect": "Deny",
      "Action": ["rds:CreateDBInstance", "rds:ModifyDBInstance"],
      "Resource": "*",
      "Condition": {"StringNotLike": {"rds:DatabaseClass": ["db.t4g.small", "db.t4g.medium"]}}
    },
    {
      "Sid": "DenyServicesNotNeeded",
      "Effect": "Deny",
      "Action": ["ec2:CreateNatGateway", "ec2:AllocateAddress", "redshift:*", "sagemaker:*", "bedrock:*", "elasticache:*", "opensearch:*", "es:*", "kafka:*", "emr:*", "eks:*", "dax:*", "iam:CreateUser", "iam:CreateAccessKey", "organizations:*"],
      "Resource": "*"
    }
  ]
}
```
Permission boundary `dqspike-boundary`: the intersection of the two policies above plus the explicit denies (it is attached to both roles and to every role the stacks create, which is why the `iam:PermissionsBoundary` condition appears). Notes: NAT gateways are denied on purpose (use VPC endpoints for SSM and Secrets Manager; NAT instance `t4g.nano` only if unavoidable); `ec2:*`, `rds:*`, `lambda:*`, `apigateway:*` on tag-carrying resources is wide but bounded by the tag; CloudFormation creates new resources before they carry tags, which the "create only with spike tags" statement covers where the API supports request tags (API Gateway v2 and RDS Proxy sub-resources may need a prefix condition added when Access Analyzer or the first dry run reports `AccessDenied`). Treat this JSON as a proposal: validate with `aws accessanalyzer validate-policy` (read-only), run `cdk synth` and a `cloudformation validate-template`, and do a first deploy of the budget guard stack alone.

### Infrastructure as code and teardown plan (no AWS commands run yet)
- **Layout:** `spikes-code/sandbox/` (CDK, TypeScript, outside `draqen-api` and `draqen-ui`): `bin/sandbox.ts`, `lib/guard-stack.ts` (stack `dqspike-guard`), `lib/s4-stack.ts` (VPC with endpoints, RDS `db.t4g.small` single AZ, `deletionProtection:false`, RDS Proxy, Lambda arm64 `provided.al2023`, HTTP API), `lib/s6-stack.ts` (WebSocket API, fan-out Lambda, connection store on the shared RDS or `UNLOGGED` table, SQS), `lib/s2-stack.ts` (collab WebSocket route and Lambda from the S2 code), `lib/s2b-stack.ts` (HTTP API routes `GET /v1/changes`, lock and draft endpoints on the same Lambda), `lib/loadhost-stack.ts` (EC2 `c7g.medium`, SSM only, no key pair, no inbound). All stacks use `RemovalPolicy.DESTROY`, `autoDeleteObjects`, no termination protection; `Tags.of(app)` applies the three tags; a CDK `Aspect` fails synth when a resource lacks the `dqspike-` prefix or a retained removal policy appears.
- **Guard stack first (`dqspike-guard`):** AWS Budget `dqspike-total` USD 80 with e-mail alerts at 50%, 80% and 100% of actual spend and 100% forecast, filtered by cost allocation tag `draqen-owner=ai-session` (the tag must be activated once in Billing, which can take up to 24 h: do it on the Friday before), plus a Budgets action at 100% that attaches an explicit deny-all policy to `dqspike-deployer`.
- **Teardown script `spikes-code/sandbox/teardown.sh` (written with the stacks, run even when a spike fails):** (1) `cdk destroy --all --force` in reverse dependency order, loadhost first; (2) if a Neon arm ran: delete branch `spike-s4` and the project through the Neon API with `NEON_API_KEY` (otherwise skip, nothing exists); (3) wait for stack deletion; (4) verify: `aws resourcegroupstaggingapi get-resources --tag-filters Key=draqen-spike --region us-east-2` returns zero resources, `aws rds describe-db-instances` and `describe-db-proxies` show none with the prefix, no log groups `/aws/lambda/dqspike-*` remain (delete them when `RemovalPolicy` left any); (5) write the final `aws ce get-cost-and-usage` figure filtered by tag into each report's teardown proof. A stack stuck in `DELETE_FAILED` is a stop: report it and fix manually before closing the day.
- **Evidence:** raw results go to `spikes-code/<Sx>/results/` as CSV/JSON (README rule 6); reports `reports/S4-report.md`, `reports/S6-report.md` and addenda to `S2-report.md`/`S2b-report.md` (section "Real-AWS confirmation"), then the doc patches listed in each brief's section 8 and the F27 6.7a replacement.

### Saturday checklist
Before (Friday): owner confirms account alias and the cost cap; sandbox account exists; `aws login --profile agent-toolkit` works and `sts get-caller-identity` is the sandbox; activate the cost allocation tags (24 h); create `dqspike-boundary`, `dqspike-deployer`, `dqspike-cfn-exec` (IaC bootstrap in the sandbox, reviewed by the owner); `cdk bootstrap` with a custom qualifier `dqspike`; Neon project and `NEON_API_KEY` in the environment (not in a file) **only if the owner has created them; otherwise the Neon arms stay PENDING and the run goes ahead without them**; service quotas checked (Lambda concurrent executions >= 1,000, API Gateway WebSocket connections, RDS Proxy per account); spike code present in `spikes-code/S4`, `S6`, `S2`, `S2b` and building; local Floci parity runs green.
S9 and S10 run in a second window (Sunday or the following week, owner decides) after S4/S6 teardown, local parts first (no cost, any day); run order for them: guard budget, S10 H0 (fair-queue availability check, minutes), S9 RDS arm (deploy, reboot for `rds.logical_replication`, run, destroy), S10 runs, teardown with tag queries `draqen-spike=S9` and `S10` in `us-east-2`. Saturday run order: (1) deploy `dqspike-guard`, confirm budget and alerts; (2) deploy `s4`, `s2b` (shared RDS) and `loadhost`; (3) S4: factor sweep, cold-start loops, burst, RLS suite, freeze/thaw, Neon wake (target 5 h); (4) S2b: polling matrix, lock burst, heartbeat/draft latency, Chrome throttling manual check (2 h); (5) deploy `s6`, `s2`; S6 profiles A-D and S2 confirmation S-1/S-2/S-5/S-6 (4 h); (6) start the 2 h 24 min soak (profile E) and use it for the cost read-out; (7) teardown, tag query, cost figure. Do not run S4 bursts and S6 load at the same time.
After: reports written; PATCH-LOG items "S4/S6/S2/S2b real-AWS" closed; F27 6.7a and F12 12.15 condition 3 updated with measured numbers; ADR-011 section 5 and F00 D-F00-3 defaults frozen; the S8 Neon parity run (when it happens) recorded in `adr/001-database.md`.

### Expected cost and cap
| Item | Estimate (USD, list prices from memory, UNVERIFIED) | Cap |
|---|---|---|
| RDS `db.t4g.small` single AZ, up to 48 h | 2 | |
| RDS Proxy, up to 48 h | 2 | |
| EC2 load hosts (2 x `c7g.medium`, about 14 h) | 1 | |
| Lambda + API Gateway (S4 ~150k invocations, S2b ~10M polls in short bursts, S2 and S6 about 10M WebSocket messages) | 20 | |
| CloudWatch Logs and Insights queries | 3 | |
| VPC endpoints (interface, about 24 h) | 2 | |
| Neon (Launch pay-as-you-go: ~0.25 to 2 CU for a few hours + a few GB, V rates 0.106 per CU-hour, 0.35 per GB-month; Scale trial only if PrivateLink is measured) | about 1-5 | outside the AWS cap; set a Neon consumption limit and spending notification |
| **Expected AWS total** | **about 30-35** | **USD 80 hard cap for the whole Saturday** (per spike caps stay: S4 40, S6 25, S2 8, S2b 7; the sum 80 is a ceiling, expected spend is less than half) |
| S9 and S10 (own window, own tags) | RDS pair about 2.5, EC2 0.5, SQS/Lambda about 4, small RDS 0.4, logs 2 | **USD 10 (S9) + USD 8 (S10) = USD 18**, separate from the 80 above (proposal: owner to confirm the combined ceiling of USD 98); stop at 80% of each cap, destroy at 100% |
Stop rule: at 80% of a spike cap stop its load; at the total cap destroy immediately and record what was not measured (verdict vocabulary `NOT MEASURED` counts as fail for gates).

Gate sign-off line (filled by the integrator): `Wave 0 gate: ______ (date) by ______`.

## Neon arms: PENDING plan (owner decision Nov 20 2026: Neon is the DEFAULT database; the owner has not created a project or key yet)
**Order of work.** (1) Run the AWS spikes first with the **RDS and RDS Proxy arms** and every Lambda / WebSocket / API Gateway part of S4, S6, S2, S2b (nothing in them needs Neon). (2) The Neon arms are marked **PENDING** in every report (rows `neon`: `NOT MEASURED, PENDING owner Neon key`) and run as soon as the key exists, from a laptop **or** from the same EC2 `c7g.medium` harness in the Neon region; the S4 Neon arm needs the deployed S4 Lambda stack (or its CDK re-deployed for a few hours, no RDS), the S8 H14 run needs only a Go/psql client and the S8 generator. (3) Until then every design document states that Neon-default numbers (cold wake, pooler behaviour, burst 500, RLS leak suite through the pooler, `draqen_system` BYPASSRLS creation, CU sizing for the cost model) are **UNMEASURED**.

**What the owner must do (nothing is done yet; never paste secrets into chat):**
1. Create (or confirm) a Neon organization (Launch plan is enough for the spikes; Scale only if PrivateLink or IP Allow is to be measured, a trial is available from the project's Network Security page, V).
2. Create **one Neon project in the AWS region where the spike Lambda runs**: `aws-us-east-2` for the Ohio sandbox decided in HANDOFF section 6 (Neon region list V Nov 20 2026: us-east-1, us-east-2, us-east-2, eu-central-1, eu-west-2, ap-southeast-1, ap-southeast-2, sa-east-1; there is **no ap-south-1**). Postgres 16 or 17, role name `draqen_owner`, database `draqen`, autoscaling 0.25 to 2 CU, suspend after 5 minutes.
3. Create an **API key** in the Neon console and export it only as an environment variable of the session that runs the spikes: `NEON_API_KEY`; also export `NEON_DATABASE_URL` (the **direct** connection string of `draqen_owner`; the session derives the pooled host by adding `-pooler`). Do not put either in a file, a chat message or a commit; the session reads them from the environment only.
4. Optional but recommended: set a Neon **spending notification** and a per-project **consumption limit** (compute 40 CU-hours, transfer 20 GB) so a runaway test cannot cost more than a few dollars.
5. Tell the session which region/project name to use; the session creates the spike branch `spike-s4` (child of `main`, TTL 3 days) and deletes it at teardown; it never touches other projects.

**How the Neon arms run (when the key exists):** S4 steps 1-3 reuse the same Go binary with `DB_MODE=neon`, DSN from the environment; the order is: wake test (let compute suspend, measure first query), cold-start sweep per memory, pooler micro-benchmark per exec mode (`CacheDescribe`, `Exec`, `SimpleProtocol`, `CacheStatement`), RLS and GUC leak suite on a pool of 1, burst 100 to 500 with reserved concurrency 40, freeze/thaw, role-model check (`draqen_app` NOBYPASSRLS, `draqen_system` BYPASSRLS creation attempt, owner role), extension check (`CREATE EXTENSION vector, pg_trgm, pgcrypto, citext, btree_gin, btree_gist, unaccent, uuid-ossp`), logical-replication smoke between two Neon projects/branches (feeds ADR-013 tier move), PITR restore of a branch, `pg_dump` exit rehearsal into RDS or a container. S8 H14 runs the visibility suite on a Neon branch seeded at 1M issues (pg_dump/COPY from the S8 generator), compares plans and latencies against the local numbers and records the CU size used.
