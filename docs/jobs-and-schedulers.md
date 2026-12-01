# Jobs and schedulers: complete catalogue, timeline, chains, operations, cost (v0.1)

Status: derived inventory plus resolution record. **Nov 18: all gaps G1-G16 are resolved** (section 11 states how and where); the binding text is now in `data-model/06` 9.1, 9.8, 9.8a and 28.13, `features/F27` 4.3, 6.4, 12.4 and 16 (units I36-I40), `ci-cd.md` stack and alarm tables and `catalogs/addenda/Z2-events.md`. Sections 2-10 are the pre-resolution snapshot; whenever a row cites a gap number, section 11 gives the value that now applies. Ruling rule: the registry (06) and `catalogs/events.md` win over F-docs; F27 and `ci-cd.md` win for infrastructure; an F-doc security or correctness need wins over a looser cadence. Diagrams live in [`diagrams/jobs/`](diagrams/jobs/README.md).

Sources read: `data-model/06` (9.1 `jobs`, 9.2 `outbox`, 9.8 `job_kinds`, 9.9 `daily_job_runs`, 14.x retention, 24.2 job kinds, 28.9), the `Registry contributions` sections of `data-model/01..05`, `catalogs/events.md` sections 5 and 6, features F00, F01, F02, F05, F06, F10, F11, F12, F13, F14, F15, F16, F17, F18, F19, F20, F21, F22, F23, F24, F25, F27 (6.4, 12, 15) and `ci-cd.md`.

Inventory size: **240 job kinds and in-process tasks** (235 on Nov 18, plus five `archive.*` kinds on Nov 20) (section 4), **17 scheduler ticks** in `events.md` section 6 plus 2 extra ticks defined elsewhere (`tick-jobs`, `tick-synthetic`) (section 5). **Gaps: section 11 (all resolved).** After the resolution the registry holds 235 + 10 (28.13.1) + 15 purge kinds (28.13.2) = 260 kinds and in-process tasks.

---

## 1. Runtime model in one page

| Piece | What it is | Source |
|---|---|---|
| `outbox` + relay | business tx writes `outbox` rows; relay (`tick-outbox` sweeper + post-commit kick) publishes to topic queues, marks `relayed_at` | 06 9.2, F00 8.9 |
| Event queues (16) | `events-webhooks`, `events-notifications`, `notify-email`, `notify-slack`, `notify-teams`, `notify-push`, `events-rules`, `events-sla`, `events-analytics`, `events-sync`, `events-index`, `events-rollups`, `events-views`, `events-publish`, `events-config`, `events-audit-siem.fifo`. Consumer Lambda **`worker-events`** (512 MB, 120 s, reserved concurrency 42, one ESM per queue) | events.md 5.1, F27 6.4/6.5 |
| Job queues (7) | `jobs-import`, `jobs-export`, `jobs-reports`, `jobs-bulk`, `jobs-translate`, `jobs-index`, `jobs-maintenance`. Consumer Lambda **`worker-jobs`** (1536 MB, 900 s, reserved concurrency 5, visibility 960 s) | events.md 5.2, F27 |
| `scheduler` Lambda | EventBridge Scheduler group `dq-<stage>`, 8 schedules (F27 text says six; its table has eight) (`tick-1m`, `tick-5m`, `tick-10m`, `tick-15m`, `tick-1h`, `tick-daily-0200`, `tick-daily-0330`, `tick-weekly`); payload `{"ticks":[...]}`; 256 MB, 60 s, reserved 3; per-tick timeout 25 s; a failed tick never blocks others | F27 6.4 |
| `email-in` Lambda | SES inbound (async) and SES feedback SNS. Not a queue consumer, not a job kind; produces `email_message.*` | F27 6.8 |
| `stream` / `collab` Lambdas | SSE and WebSocket. Read-only on `change_log`; no jobs. Collab housekeeping is the job `doc.sweep_rooms` | F27 6.5 |
| `jobs` table | durable record of long jobs in all modes; **queue itself** in container mode (`cmd/worker`, `FOR UPDATE SKIP LOCKED`); `jobs.dispatched_at` + `tick-jobs` republish in SQS mode | 06 9.1 |
| Container / on-prem | same handlers; `scheduler.Run` = in-process ticker with advisory-lock leader election per tick name; Helm `CronJob scheduler`; Cloud Scheduler on GCP | F00 2.2, ci-cd |
| Timer pattern | **tick + indexed due column**, never one schedule per record. Timer events carry IK `T` (due time as `created_at`) so a double tick emits once. Accuracy about 60 s plus queue latency | events.md 6 |
| Workspace-local daily jobs | `system.daily` (hourly driver of `tick-daily`) acts only for workspaces whose local hour matches; idempotent through `daily_job_runs(job, day, workspace_id)` (60 d) | 06 9.9 |

**As built (batch 5, F00-U14, `draqen-api` `queue` and `jobs`):** container mode claims in one transaction: candidate select, `pg_advisory_xact_lock` over (queue, workspace or an explicit NULL marker, `group_key`), a gate re-check in a fresh statement, then the update; the lock lasts until the claim commits, so jobs of one `group_key` run one at a time and in commit order. The claim returns lifecycle columns only; the payload of a workspace job is read, and the job finished, as `draqen_app` under the workspace context, a system job (no workspace) reads its payload through `ops.system_job_payload(id, token)`. **Load failures:** a payload that cannot be read counts as an attempt with the retry back-off and the job goes `dead` after `max_attempts` (`last_error = load_failed`, DLQ event), so a poison row never starves a healthy one; infrastructure failures (connection, resource, privilege, cancellation) condemn no job. **Events:** `job.started`, `job.completed`, `job.failed` and `system.dlq_message_received` are written in the same transaction as the state change; system jobs have no tenant event stream (the dead row and `job_dead_total` are the record; a platform alert stream is an open owner decision). A handler of a group can still be running when its lease expires, so every handler must be idempotent and stop when its lease is lost (the row fence does not fence external effects). **Seeds:** the migration `20260101000310_platform_seeds.sql` seeds 248 `job_kinds` from this document (sections 4 and 11; this document names 260, the rest are in-process kinds or named only in prose); `timeout_s` is the visibility timeout of the queue (events.md 5.1 and 5.2), 25 s for inline scheduler kinds, `max_attempts` is 5 for every kind (the per-kind attempts below 5 of data-model 06 28.13 are not seeded), `schedule_slot`, `retention_key` and per-kind timeouts are not seeded because no source states them (owner domain `06` unless a number is stated, `sla.check` is `05`).

**As built (batch 6, F00-U16 scheduler, U13 relay, U58 grants; `draqen-api` main `a840573`):** a tick slot is one transaction on the leader (transaction-scoped advisory lock, no session lock, so it works behind the Neon pooler); the callback, its effect and the due-slot row of `daily_job_runs` (nil-UUID workspace only) commit together, a dead lock connection means the stale leader cannot commit, a lost lock returns `ErrLeaderBusy` and the loop retries until the slot ends (Lambda: the error makes EventBridge redeliver). Slot tolerance is 2 s (capped at cadence/4); the weekly cadence is anchored on Sunday; calendar, month and DST schedules and per-workspace schedules belong to F27-I36. Per tick the budget is 25 s and cancels in-flight SQL; a tick that blocks outside its context cannot be preempted (contract: honour the context; hard bound: process-level escalation in `cmd/scheduler`, U24); at most `PoolMax/2` leaders per `db.DB`, one `Scheduler` per `db.DB`, at most 20 loops per tick. `tick-outbox` sweeps unrelayed rows (relay as the system role: column-limited SELECT of metadata, UPDATE of `relayed_at`, `attempts`, `next_attempt_at`; envelopes of tenant rows are NOT readable by the system role and the loader is an open owner decision, W1B6-4; instance-event envelopes through `ops.system_outbox_envelope`). `tick-jobs` republishes `jobs` rows with `dispatched_at IS NULL` in batches of 200, oldest 2,000 candidates, round-robin over workspaces, a 5-failure breaker per workspace, a fence call before each send (a stale leader sends only its in-flight job); delivery is at-least-once and consumers dedupe by `jobs.id`; the scheduler role needs exactly `SELECT (created_at, dispatched_at)` and `UPDATE (dispatched_at)` on `jobs` (migration `20260101000515_scheduler_jobs_grants.sql`), the same columns that `queue.RoleContract` names. The relay's lag alert (an instance event of the relay's health tick) is a NULL-workspace `system.outbox_lag_alert` outbox row (the only outbox type the system role may insert); the usage flush (U88) writes `usage.limit_*` events in the flush transaction. The jobs of `tick-1m` and later ticks that fan out per tenant claim as the system role and re-enter each tenant with `app.set_context`; no tenant payload is read as the system role. Open (proposals awaiting owner): `scheduler.Register` as package function versus `New` plus methods (built: `New`), alert stream for system jobs (U14), U60 two-step claim overlap, the usage buffer in memory is lost on process death (06 13.7).

Diagram: [01 runtime topology](diagrams/jobs/01-runtime-topology.md).

### 1.1 Common envelope of every job (applies to all rows in section 4)

| Property | Value |
|---|---|
| Payload | `{v:1,...}` <= 64 KB, bigger goes to S3 pointer; outbox envelope <= 200 KB; SQS message 256 KB |
| Tenancy | system jobs run as `draqen_system`, then re-enter the tenant with `db.TxOptions{Workspace}`; never leave `app.workspace_id` unset |
| Handler contract | at-least-once, idempotent, resumable by cursor, heartbeat extends `locked_until`, cancel flag checked per batch |
| Priority | 1 high .. 9 low (default 5); F06 "interactive" kinds use priority 2 on `jobs-bulk` (no `jobs-interactive` queue) |
| Loop guard | `chain_id`, `chain_depth` propagate through jobs |
| Banned workspace | job not dispatched (`deferred`, reason `account_banned`) except platform jobs, retention, billing, lifecycle tick (28.8 H8) |
| Legal hold | every purge job skips a workspace with `workspaces.legal_hold` and ends `failed error='legal_hold'` (14.2) |

---

## 2. Job class profiles (the per-job attributes that are shared)

Each catalogue row carries a class code in column **Cls**. The class supplies the attributes that are identical for the whole class; a row repeats an attribute only when it deviates. "Documented" values come from the sources; **(proposal)** marks anything this doc adds.

| Cls | Meaning | Lambda / queue | Timeout and size | Retry and DLQ | Failure alert | Metrics emitted | Own-row cleanup | Admin visibility | Manual run / local test |
|---|---|---|---|---|---|---|---|---|---|
| **T** | tick: claims due rows with `UPDATE .. RETURNING` / `SKIP LOCKED`, emits events or enqueues work | `scheduler`, per-tick 25 s, batch <= 500 rows per claim, <= 20 loops | Lambda 60 s; SLA tick <= 10k timers per run | EventBridge target retry 2, max event age 300 s (1m/5m ticks) or 3600 s; DLQ `dq-<stage>-scheduler-dlq` | `SchedulerHeartbeatMissing` (crit), `SchedulerTargetErrors` (warn), tick lag > 3 intervals | `TickHeartbeat`, `SlaTickDurationMs`, `OutboxLagSeconds`, `JobDurationS` | none (timer events live in `outbox` 7 d) | Instance Health page (heartbeat) and **(proposal)** Jobs page | **(proposal)** `dq job run tick-<name> --due <ts>`; container: `scheduler.Handle(name, due)`; Floci `dq up` runs real EventBridge Scheduler |
| **E** | event consumer on an event queue | `worker-events`; handler soft deadline = queue visibility - 5 s | batch/visibility per events.md 5.1 (e.g. rules 1 / 120 s, webhooks 10 / 30 s) | `reportBatchItemFailures`; maxReceive 5 (rules 3, publish 3) then DLQ; on DLQ the adapter writes `system.dlq_message_received` once | `AnyDlqNonEmpty` (crit), `QueueAgeHigh` (events > 300 s; rules 120 s; notify-email 600 s), `WorkerErrors` | `QueueMessageLagMs`, `QueueHandlerFailures`, per-feature (`RuleRunDurationMs`, `WebhookDeliveryMs`, `NotificationSent`) | consumer tables follow own retention key; `consumer_inbox` 3 d | run history pages of the feature (rule runs, webhook deliveries, notification deliveries) | replay one outbox row: **(proposal)** `dq job run event.dispatch --outbox-id <id>`; local: `QUEUE_MODE=postgres` runs the same handlers |
| **N** | outbound send (email, Slack, Teams, push) | `worker-events`; concurrency email 3 (SES rate), chat 2 per queue, push 3 | email 10 / 60 s; chat 5 / 30 s; push 10 / 30 s | email/chat maxReceive 5, push 3; permanent errors ack + record; bounce -> `email_suppressions` | email `failed` ratio > 5 % (F17), push `410` ratio > 20 %, `SesBounceRate`, `SesComplaintRate` | `NotificationSent`, `EmailSent`, `EmailBounced`, `EmailComplaints` | `notification_deliveries` with parent notification retention | notification delivery status in inbox admin, `/admin/email` | local: Mailpit (dq dev); `email.Outbound` fake in testkit |
| **M** | maintenance sweep / purge / reconcile; resumable batches (5k rows typical) | `worker-jobs`, queue `jobs-maintenance` | visibility 960 s, Lambda 900 s; batch loop yields before 810 s (`JobsDurationNearLimit` alarm) | `jobs.max_attempts` 8 default (backoff 30 s doubling, cap 1 h) **vs** SQS maxReceive 5 (see gap G13); DLQ `dq-<stage>-jobs-maintenance-dlq` | `AnyDlqNonEmpty`, `QueueAgeHigh` (jobs > 1800 s), `WorkerErrors`; silent kinds emit no `job.*` event | `JobsRunning`, `JobDurationS`, `QueueHandlerFailures` | `jobs` row: succeeded 1 d, failed/dead 14 d (policy `jobs`) | silent: only instance Health and logs; **(proposal)** Jobs page | `dq job run <kind> --workspace <id>` **(proposal)**; today: enqueue by SQL insert into `jobs` in container mode |
| **B** | bulk / user-visible, resumable, cancellable, emits `job.started/progress/completed/failed` | `worker-jobs`, queue `jobs-bulk` (priority 2 for interactive kinds) | heartbeat; chunk 500; Lambda 900 s then self re-enqueue with cursor | same as M; `job.failed` after attempts exhausted notifies requester + admins (`system_notice`) | same plus `job.failed` notification | `JobsRunning`, `JobDurationS`, progress via `job:<id>` SSE channel | `jobs` row 1 d / 14 d; `job.completed/failed` event history 1 y | progress bar on the originating admin page; `job.*` toasts; **(proposal)** Jobs page | triggered by the admin action; tests call the handler with a fake `Run`; `dq job run <kind> --payload @file.json` **(proposal)** |
| **I** | import / export / sync data movement | `worker-jobs` queues `jobs-import`, `jobs-export`; sync on `events-sync` (`worker-events`, 120 s, concurrency 2) | visibility 15 min with heartbeat; import chunk 250 items; export size capped by plan (`export.max_bytes`) | `max_attempts` 8, import chunk 5; rate-limit aware pause (banner "waiting for Linear until ..."); sync errors in `sync_errors` | `ExportBytes`, `SyncLagSeconds`, `sync_connector.lag_alert`, `import_job.failed` notice | `ExportBytes`, `SyncLagSeconds`, `JobDurationS` | import logs 180 d, import source files 30 d, export files 7 d (S3 lifecycle 14 d backstop), `sync_log` 30 d | Settings > Data pages (import history, sync health, exports) | wizard / CLI `dq import`; `dq job run import.run_chunk --job <id> --chunk <n>` **(proposal)** |
| **X** | index, embeddings, translation, report render | `worker-jobs` queues `jobs-index`, `jobs-translate`, `jobs-reports`; `events-index` on `worker-events` | translate: provider budget cap, 20 000-char chunks; reports: render hard kill 90 s, global cap 20, per workspace 2 | as M; translation resumable through `translation_cache` | `report_run.failed`, translation `failures` metric, budget exhaustion `usage.limit_*` | `JobDurationS`, `UploadBytes`, usage meters (`translation_chars`, `report_renders`) | report files 30 d, `dashboard_schedule_runs` 90 d, `translation_cache` 90 d idle | dashboards schedule runs page, translation usage page | `dq job run translate.batch --payload ...` **(proposal)** |
| **S** | integration edge: git/chat/provider event handling and health | `worker-jobs` `jobs-maintenance`, `notify-slack`, `notify-teams`, `events-sync` | per-call timeouts; Slack 1 msg/s per channel | `max_attempts` 5 (refresh_token 4, expire_prev_secret and expiry_warn 3); Slack `429` honours `Retry-After`; health: none, next tick | `integration.status_changed`, `sync_connector.reauth_required`, `integration` health chips | `JobDurationS`, `QueueHandlerFailures` | `integration_event_receipts` 14 d, `channel_route_posts` 180 d | Admin > Integrations health states | webhooks replay via admin "redeliver"; local: provider fakes in testkit |
| **L** | billing, licence, trial, secrets lifecycle | `worker-jobs` `jobs-maintenance`, one workspace per job | Lambda 900 s | `max_attempts` 8; billing provider calls use provider idempotency keys | **(proposal)** `billing.reconcile` drift > 0 pages; `AuditAnchorStale`-style stale alarms for licence | `usage_counters` gauges, `billing_events` | `seat_snapshots` 25 months, `billing_events` append-only | `/admin/billing`, `/instance/*` console pages | `dq job run billing.reconcile --workspace <id> --dry-run` **(proposal)** |
| **P** | in-process task, **not a job row** | inside `api` / `worker-*` process | flush every 1 s .. 60 s or end of invocation | fail-open with alarm (`ratelimit_store_error`) | `ratelimit_store_error` | `RateLimited429`, usage counters | n/a | n/a | unit tests |

Unified retry facts: Postgres mode `jobs.backoff_s` 30 s exponential cap 1 h; permanent errors (`jobs.Permanent`) ack and write a DLQ record; a `dead` row or DLQ message emits `system.dlq_message_received` (once per message id, RULE-11 of F27).

---

## 3. How to read the catalogue

Columns: **Kind** (registry key; aliases in section 4.17) | **Owner** (data-model domain / feature doc) | **Trigger and schedule** | **Queue -> Lambda** (`WJ` = `worker-jobs`, `WE` = `worker-events`, `SCH` = `scheduler`) | **Does** (inputs, then steps) | **Idempotency / lock** | **Gate** (plan entitlement, flag; `-` = platform) | **Cls** | **Notes** (own-row retention or admin view when different from the class). User-visible kinds name their `job.started` kind in Notes as `ev:<kind>`.

Retention and cleanup of a job's **own rows** are the class default unless Notes says otherwise. "Admin view" defaults to the class entry; a dedicated Jobs page now exists (G11 resolved: section 8.2, F27 4.3).

---

## 4. The catalogue

### 4.1 Platform core (06, F00)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `event.dispatch` | 06/F00 | per outbox row and topic (Postgres mode wrapper) | topic queue -> WE | payload `{outbox_id}`; load envelope; run consumer for topic | `DedupeKey = outbox.id:topic`; per `ordering_key` serial | - | E | Postgres mode only; SQS mode delivers the message directly |
| `system.outbox_sweep` (F00 `platform.relay_sweep`, tick `tick-outbox`) | 06/F00 | 1 min (`tick-1m`) | SCH | select `relayed_at IS NULL AND created_at < now()-5 s`; `FOR UPDATE SKIP LOCKED LIMIT 100` ordered `(workspace_id, sync_id, seq)`; publish per topic; set `relayed_at`; on error `attempts++`, `next_attempt_at` backoff cap 5 min | `relayed_at`; `outbox_relay_state` lease (single relay per name); `DedupeKey id:topic` | - | T | emits `system.outbox_lag_alert` when oldest unrelayed > 10 min; pause switch `outbox_relay_state.paused` |
| `platform.republish_jobs` (tick `tick-jobs`) | F00 | 1 min | SCH | publish `jobs` rows `state='queued' AND dispatched_at IS NULL AND created_at < now()-30 s`; set `dispatched_at` | row state | - | T | **not in registry, not in F27 schedule table (gaps G1, G6)** |
| `system.jobs_reaper` (F00 `platform.reap_jobs`) | 06/F00 | 1 min; container mode only in `tick-1m` (SQS visibility timeout does the job on AWS) | SCH / worker | requeue `state='running' AND locked_until < now()` | row lock | - | T | |
| `platform.purge_jobs` | F00 | hourly (batch DELETE) | WJ `jobs-maintenance` | delete succeeded > 1 d, failed/dead > 14 d | batch of 5k | - | M | **not in registry (gap G1)** |
| `system.idempotency_purge` (F00 `platform.purge_idempotency`) | 06/F00 | 10 min (`tick-10m`) | WJ `jobs-maintenance` | `DELETE FROM idempotency_keys WHERE expires_at < now()` batches 5k | idempotent | - | M | |
| `ratelimit.purge_idle` (F00 `platform.purge_rate_limit_buckets`) | 06/F19 | hourly | WJ `jobs-maintenance` | delete buckets idle > 2 h | idempotent | - | M | |
| `system.partitions` (F00 `platform.maintain_partitions`) | 06/F00 | daily 02:00 UTC with `tick-retention` | WJ `jobs-maintenance` | for every `partition_registry` row: create 3 months (monthly) / 7 days (daily) ahead; drop expired (`outbox` 7 d after last relay, `change_log` > 60 d, `consumer_inbox` 3 d, `mcp_usage_log` 90 d, `rule_runs` 90 d); never drop a partition with unrelayed rows; emit `system.partition_maintained` | `(table, partition)` unique; `pg_advisory_lock` per table | - | M | owners' registrations: `issue_events.manage_partitions`, `planning.manage_partitions` delegate here |
| `system.retention` (tick `tick-retention`) | 06/F22 | daily 02:00 UTC | WJ `jobs-maintenance` | per workspace and `retention_targets` policy: batch deletes (5k), auto-archive closed issues, notification/rule-run/webhook-delivery/sync-log purge; write `purge_runs`; emit `retention.purge_completed`, `issue.purged`, `issue.archived`; skip when `legal_hold` | `purge_runs` per (ws, target, day); batch cursor | `retention` (policy edit); system rules always on | M | `purge_runs` 2 y (14.2); admin view: Admin > Data > Retention run history |
| `system.change_log_purge` | 06 | daily 02:00 UTC | WJ `jobs-maintenance` | batch DELETE `created_at < now()-30 d`; drop monthly partitions > 60 d | idempotent | - | M | clients with older `since` get `410 sync_expired` |
| `system.health` | 06/F25 | 1 min | SCH | probe DB, queues (depth, oldest age, DLQ), outbox, S3, email, realtime, partitions (next 2 months exist), licence, billing ping; write `instance_health_state`; emit `system.health_changed` | single writer; upsert | - | T | read by `GET /v1/instance/health` (cached 5 s) |
| `system.daily` | 06 | hourly (`tick-1h`) | SCH | driver: for each workspace whose local hour = setting, enqueue daily kinds guarded by `daily_job_runs` | `(job, day, workspace_id)` PK, written in the same tx as the effect | - | T | fans out all "daily (tick-daily)" kinds below |
| `system.audit_anchor` (tick `tick-audit-anchor`) | 06/F22 | hourly | WJ `jobs-maintenance` (S3 role of `worker-jobs`) | per workspace with new audit rows: compute head hash for `(from_seq,to_seq)`, `PutObject` to Object Lock bucket `anchors/<ws>/...`, insert `audit_anchors status='written'`; emit `audit_anchor.written` | unique `(ws, to_seq)`; S3 key deterministic | `audit_log` | M | `AuditAnchorAgeSeconds` > 5400 s -> `AuditAnchorStale` crit; `audit.delete_prefix` refuses without a written anchor |
| `system.audit_verify` (F22 `audit.verify`) | 06/F22 | on demand ("Verify chain") | WJ `jobs-maintenance` | walk hash chain, compare with anchors; write `audit_verifications`; emit `audit.verified` (notice to admins on broken) | one running per workspace | `audit_log` | B | ev: `audit.verified`; `audit_verifications` 2 y; VerifyPanel in Audit page |
| `license.verify` | 06/F25 | daily 03:30 | WJ `jobs-maintenance` | verify licence file signature, expiry; emit `license.expiring` at 30 and 7 days | `daily_job_runs` | licensed deployments | L | |
| `usage.rollover` | 06/F25 | daily (period roll-over day) | WJ `jobs-maintenance` | on new period: clear `plan_limit` rule pauses, emit `usage.limit_cleared` | `daily_job_runs`; event IK `usage:{resource}:{period}:clear` | - | L | |
| `usage.storage_recompute` | 06/D-auto-14 | nightly 03:30 | WJ `jobs-maintenance` | recompute `storage_bytes` gauge from `files` | idempotent gauge set | - | L | |
| `usage.gauges_recompute` | 06/F25 | nightly | WJ `jobs-maintenance` | recompute `issues_active` (archived counted, D-F25-9), seats, other gauges | idempotent | - | L | |
| `notifications.reconcile_counters` | 06/F17 | nightly 03:30 | WJ `jobs-maintenance` | recompute `inbox_counters`; alert on drift > 0.1 % | idempotent | - | M | |
| `retention.purge_not_important` | 06/F22 | admin action (estimate, then execute) | WJ `jobs-maintenance` | for items marked `importance <> 'keep'`: delete notifications, files, email raw per filter; skip `keep`; write `purge_runs`; ev:`retention_cleanup` | `purge_runs` id | `retention` | B | ack checkbox in UI; legal hold blocks |

### 4.2 Rules, webhooks, rate limits, API (06 F18, F19)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `rules.evaluate` | F18 | events with an RL mapping | `events-rules` -> WE (batch 1, 120 s, concurrency 5, receive 3) | load rules from 30 s cache; evaluate triggers and conditions; reserve `rule_evaluations` counter; run actions each in own domain tx; record `rule_runs`; loop guard `rule_chain_visits` | `rule_runs (rule_id, event_id)`; per `scope.issue_id` FIFO/advisory lock | `rules` + `rules.runs_per_month` quota; kill switch `rules.engine.enabled` | E | run history page; `rule_runs` 90 d, dry-runs 30 d |
| `rules.resume_delay` (tick `tick-rule-delays`) | F18 | 1 min | SCH -> `events-rules` | claim `rule_delays.resume_at <= now() AND state='pending'`; emit `rule_delay.fired` (condition re-check) | IK `T`; `SKIP LOCKED` | `rules.delays.enabled` | T | resolved rows purged 30 d |
| `rules.schedule_tick` (tick `tick-rule-schedules`) | F18 | 1 min | SCH -> `events-rules` | claim `rule_schedules.next_fire_at <= now()`; compute next from cron/relative expr in tz; emit `rule_schedule.fired` | IK `rule_schedule.fired:{rule_id}:{fire_epoch_s}` | `rules.schedules.enabled` | T | project-update reminder template is a rule schedule |
| `rules.expire_delays` | F18 | hourly | WJ `jobs-maintenance` | pending delays past max (default 30 d, cap 365) -> `expired`, emit `rule_delay.canceled reason=expired` | row state | - | M | |
| `rules.pause_for_limit` | F18 | on `usage.limit_reached` | `events-rules` -> WE | set `pause_reason='plan_limit'` on rules, notify admins | idempotent flag | `rules.runs_per_month` | E | |
| `rules.clear_limit_pause` | F18 | on period roll-over (`tick-daily`) and upgrade | `events-rules` -> WE | clear `plan_limit` pauses | idempotent | - | E | |
| `rules.reap_stuck_runs` | F18 | 5 min | WJ `jobs-maintenance` | `running` > 15 min -> `error run_abandoned` | row state | - | M | not in F27 tick groups (gap G7) |
| `rules.purge_dry_runs` | F18 | daily | WJ `jobs-maintenance` | delete `is_dry_run` rows > 30 d, batch 5k | idempotent | - | M | key `rules.dry_runs` |
| `rules.purge_chain_visits` | F18 | 10 min | WJ `jobs-maintenance` | delete `rule_chain_visits` > 1 h | idempotent | - | M | cadence 10 min is not in the `job_kinds.cadence` enum (G8) |
| `rules.flush_stats` | F18 | 5 s in-process | in `worker-events` | batched upsert `rule_stats_daily`, `rules.last_run_*` | upsert | - | P | not a job kind |
| `webhooks.dispatch` | F19 | events with WH mapping | `events-webhooks` -> WE (10 / 30 s, concurrency 5, 2 per webhook, receive 5) | build payload per visibility profile, sign HMAC, POST with timeout; write `webhook_deliveries` | `(webhook_id, event_id)` unique; `group_key webhook_id` | `webhooks`; `webhooks.max_count` | E | auto-disable after 5 exhausted deliveries (3-20 configurable); SSRF guard; `webhook_deliveries` 30 d |
| `webhooks.retry_sweep` (tick `tick-webhook-retries`) | F19 | 1 min | SCH -> `events-webhooks` | claim `next_attempt_at <= now()` (1 min, 1 h, 6 h after first failure); redeliver; emit `webhook_delivery.failed/succeeded/dead` | row `redelivery_seq`; `SKIP LOCKED` | `webhooks` | T | |
| `webhooks.suppressed_aggregate` | F19 | hourly | WJ `jobs-maintenance` | aggregate suppressed/skipped deliveries into counters | idempotent upsert | - | M | |
| `webhooks.cancel_stale` | F19 | daily | WJ `jobs-maintenance` | cancel pending deliveries of disabled hooks > 7 d | idempotent | - | M | |
| `oauth.purge` | F19 | daily | WJ `jobs-maintenance` | delete auth codes > 1 d, expired tokens > 30 d | idempotent | `oauth_apps` | M | `oauth_tokens` |
| `apikeys.flush_usage`, `ratelimit.flush_usage` | F19/F00 | 60 s / 1 s in-process | api, workers | multi-row upsert `api_usage_hourly`, `rate_limit_buckets`, `usage_counters` (5 s or 200 increments) | upsert | - | P | fail-open 5 min + alarm; `api_usage_hourly` 35 d |

### 4.3 Notifications and reminders (06 F17)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `notifications.fanout` | F17 | events with NT mapping | `events-notifications` -> WE (10 / 30 s, c=5, group `scope.issue_id`) | resolve recipients and prefs, security-level and customer visibility, write `notifications` + `notification_deliveries`, emit `notification.created` | `(user_id, event_id, type)` unique | chat channels need `chat_integrations` | E | retraction sources re-check queued deliveries |
| `notifications.snooze_wake` (tick `tick-snooze`) | F17/F09 | 1 min | SCH | claim 500 (`SKIP LOCKED`): `snoozed_until <= now()` -> set `surfaced_at`, bump counters, emit `notification.unsnoozed`; `reminders.remind_at` -> `reminder.due` + `reminder` notification; triage `snoozed_until` -> `issue.triage_unsnoozed` (kind `issues.unsnooze_triage`) | IK `T` | - | T | up to 5 batches per tick; reminders 90 d after fired |
| `notifications.digest` (tick `tick-digest`) | F17 | 15 min | SCH -> `notify-email` | pending `notification_digests.next_send_at <= now()`; build <= 50 items grouped by issue (query LIMIT 200); empty windows `status=empty`; enqueue template `notification_digest`; mark deliveries `sent`; emit `notification.digest_sent`; respects quiet hours | unique digest window key | flag `notify.digest_enabled` | T | digests 90 d |
| `notifications.purge` | F17/F22 | daily (`tick-retention`) | WJ `jobs-maintenance` | batch 5k delete: read > 60 d, unread > 365 d, keep `importance='keep'`; emit `notification.deleted reason=retention` per user batch | idempotent | - | M | keys `notifications_read`, `notifications_unread` |
| `notifications.send_email` / `send_slack` / `send_teams` / `send_push` | F17 | on `notification.created` per channel | `notify-email`, `notify-slack`, `notify-teams`, `notify-push` -> WE | claim delivery, render template, send via adapter (SES, Slack, Teams, Web Push), mark `sent/failed`, emit `notification.dispatched` | `notification_deliveries.id` status machine; chat group = channel id | chat: `chat_integrations`; push: flag `notify.push_enabled` | N | `f16.email_outbound=false` holds mail as `queued` |

### 4.4 Billing, plans, licence, lifecycle (06 F25, 28)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `billing.seat_snapshot` | F25 | daily (`tick-daily`) | WJ `jobs-maintenance` | call `identity.count_seats(ws)`; write `seat_snapshots`, gauges `seats_active`, `seats_billed`; emits via `seat.changed` consumer | `daily_job_runs`, PK `(ws, day)` | hosted billing | L | 25 months |
| `billing.sync_seat_quantity` | F25 | on `seat.changed` | WJ | push quantity to provider (idempotency key per member version) | provider idempotency key | `billing` | L | |
| `billing.proration_trueup` | F25 | monthly, day 1 per billing cycle | WJ | compute true-up lines; credit lines only when `billing.credit_removed_seats`; append `billing_events` | `(ws, cycle)` | `billing` | L | no monthly schedule exists (G8) |
| `billing.sync_subscription` | F25 | provider webhook | WJ | update `subscriptions` mirror, plan change | provider event id | `billing` | L | |
| `billing.invoice_sync` | F25 | provider webhook + daily | WJ | mirror `invoices` | provider invoice id | `billing` | L | |
| `billing.reconcile` | F25 | daily | WJ | compare mirror with provider, repair, alert drift | `daily_job_runs` | `billing` | L | |
| `billing.apply_discount` | F25 | voucher/discount event | WJ | apply coupon at provider | `workspace_discounts.id` | `billing` | L | |
| `billing.apply_downgrade` | F25 | at `cancel_effective_at` / period end | WJ | apply downgrade, set `lock_mode` effects, emit `plan.changed` | `(ws, target_plan, effective_at)` | `billing` | L | |
| `voucher.expire` | F25 | hourly | WJ | expire vouchers and discounts | idempotent | - | L | |
| `plan.expiring_timer` | F25 | daily | WJ | emit `plan.expiring` (trial/plan end warnings) | IK `T` | - | L | |
| `licence.lifecycle_tick` | 06 28.9 | daily | WJ | trial -> grace -> banned state machine over `workspace_account_state`; `ban_events`; `instance_alerts`; notify instance admins | `(ws, state, day)` | `licence.ban_enforced` instance config | L | on-prem profile: ban off |
| `licence.exception_expiry` | 06 28.9 | hourly | WJ | end read-only exceptions past `valid_until` | idempotent | - | L | |
| `trial_abuse.scan` | 06 28.9 | on event + nightly | WJ | match `account_identifiers` hashes against other workspaces, weight score >= 5 flag / 8 notify; write `trial_abuse_signals` | dedupe key per pair | hosted only | L | |
| `trial_abuse.purge` | 06 28.9 | daily | WJ | delete identifiers past `retain_until` (24 months), dismissed signals > 90 d | idempotent | - | M | |
| `automation.detections_purge` | 06 28.9 | daily | WJ | truncate IP after 30 d, delete rows past `retain_until` (180 d) | idempotent | - | M | |
| `secrets.rotate_due` | 06 | daily (`tick-daily`) | WJ | rotate secrets whose rotation is due; emit `secret.rotated` | `(secret_id, version)` | - | L | |
| `secrets.expiry_warn` | 06 | daily | WJ | `secret.expiring` at 60/30/7 days (`system_notice`) | IK `T` | - | L | |
| `secrets.refresh_idp_metadata` | 06/F01 | daily | WJ | refetch IdP metadata, update realm certs | idempotent | `auth_realms` | L | |
| `secrets.purge_retired` | 06 | daily | WJ | delete retired secret versions after grace | idempotent | - | M | |

### 4.5 Integrations, git, chat, search index (06 F20, F21)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `integrations.health_check` (F20 `integrations.health`, tick `tick-integrations`) | F20 | 5 min (`tick-integrations-health`) | SCH -> WJ | claim `integrations.next_check_at`; probe token/webhook/DNS; emit `integration.status_changed` | group `intg:{id}`; none on failure (next tick) | `integrations_git` / `chat_integrations` | S | |
| `integrations.process_event` | F20 | edge `/v1/integrations/{git,slack,teams}/events` | WJ `jobs-maintenance` | validate signature (done at edge), claim `integration_event_receipts`, dispatch git/chat handlers | `ext:<source>` idempotency key; group `git_pr:...` / `chat:{integration}:{channel}`; 5 attempts backoff 5 s..5 min | same | S | receipts 14 d |
| `integrations.refresh_token` | F20 | "scheduled per integration" (no due column named, G7) | WJ | OAuth refresh, store `config_enc` | group `intg:{id}`, 4 attempts | same | S | |
| `integrations.expire_prev_secret` | F20 | 24 h after rotation (delayed, > 15 min so needs a due column) | WJ | drop previous secret | 3 attempts | same | S | G7 |
| `integrations.rewrap` | F20/F27 | admin/ops (KMS KEK change) | WJ | re-encrypt `config_enc` with new KEK, resumable | cursor | - | S | |
| `integrations.expiry_warn` | F20 | daily | WJ | warn on `secret_expires_at` | 3 attempts | same | S | |
| `git.register_hooks` | F20 | connect/link | WJ | register provider webhooks per repo | group `repo:{id}`, 5 attempts | `integrations_git` | S | |
| `git.verify_hooks` | F20 | daily | WJ | check hooks still registered, repair | group `repo:{id}` | same | S | |
| `git.poll_checks` | F20 | 2 min | WJ | poll PR/check status where webhooks lag (`git_repo_links.last_pr_poll_at`) | group `repo:{id}` | same | S | cadence 2 min not in enum (G8) |
| `git.resync_issue` | F20 | manual / link | WJ | refetch PR state for one issue | group `repo:{id}` | same | S | |
| `chat.post` | F20 | route post from events | `notify-slack` / `notify-teams` -> WE | post message, 1 msg/s per channel, store `channel_route_posts` | group `{integration}:{channel}`, 5 attempts, Slack 429 `Retry-After` | `chat_integrations` | N | posts 180 d |
| `chat.outbound_comment`, `chat.send_dm`, `chat.unfurl`, `chat.inbound_event` | F20 | actions / link events / inbound Slack events | notify queues / WJ | outbound: mirror comment to thread; dm; unfurl link; inbound: tag parse (`#internal`, `#customer`, `#external`), create comment/issue via services | `chat_thread_messages` unique; group channel | `chat_integrations` | S | |
| `chat.audience_sweep` | F20 | 15 min | WJ | recheck audience (public/private channel) for targets used in last 24 h | group `intg:{id}` | same | S | not in F27 tick groups (G7) |
| `index.upsert` | 06/F00 | rollups, `file.text_extracted`, `kb_article.*`, `document.*`, `comment.*` | `events-index` -> WE (25 / 60 s, c=2, 10 s window) | upsert search/index rows with version guard | version guard | - | E | |
| `embeddings.upsert` / `embeddings.delete` | 06 | same events | `events-index` -> WE | enqueue/compute embedding, delete on source delete | `(entity, version)` | `ai` | E | |
| `embeddings.backfill` | 06 | admin action | WJ `jobs-index` | batch backfill all entities, low priority | cursor; one per workspace | `ai` | B | ev:`embedding_backfill` |
| `search.reindex` | 06/F07 | admin `POST /v1/search/reindex` | WJ `jobs-index` | `REINDEX INDEX CONCURRENTLY` for five GIN indexes + `ANALYZE issues, comments` | one running per instance | - | B | ev:`search_reindex` |

### 4.6 Import, sync, export, audit export (06 F21, F22)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `import.dry_run` | F21 | wizard | `jobs-import` -> WJ | scan source, simulate mapping, produce report | per `import_jobs.id` | `import` | I | |
| `import.run_chunk` | F21 | wizard / CLI | `jobs-import` -> WJ | process 250 items (private path): one `next_sync_id` per chunk; checkpoint in `import_jobs.checkpoint`; own `import_job.*` events | `import:<job>` scope in `idempotency_keys`; chunk key; max 5 attempts | `import`; banned scope refuses | I | rate-limit pause, resumable |
| `import.attachments` | F21 | after chunk | `jobs-import` -> WJ | 8 parallel blob workers copy attachments | `(job, source_file)` | `import` | I | |
| `import.rollback` | F21 | admin action | `jobs-import` -> WJ | delete created entities via `import_created_entities` (blocked list for edited) | job id | `import` | I | |
| `import.placeholder_claim` | F21 | on user claim | `jobs-import` -> WJ | merge placeholder into real user (01 `merge_members`) | `(placeholder, user)` | `import` | I | |
| `import.purge_logs` | F21 | daily | `jobs-import` -> WJ | delete import logs > 180 d; source files > 30 d | idempotent | - | M | keys `import_logs`, `import_source_files` |
| `sync.poll` (tick `tick-sync`) | F21 | 5 min (1 min polling fallback) | SCH -> `events-sync` -> WE | claim `sync_connectors.next_poll_at`; fetch changes by `updated_at`; emit `sync_event.received`, lag alerts | `sync:<connector>` cursor | `sync_connectors` | I | |
| `sync.push` | F21 | rollups of entities in connector scope, `comment.created`, `issue.deleted` | `events-sync` -> WE (5 / 120 s, c=2) | map fields, push to Linear/Jira/Salesforce/HubSpot, conflict policy | `external_refs.last_synced_hash`; FIFO by entity optional | `sync_connectors` | I | |
| `sync.initial_import` | F21 | connector activate | `jobs-import` -> WJ | first full pull | connector cursor | `sync_connectors` | I | |
| `sync.reconcile` | F21 | on drift / manual | `events-sync` -> WE | diff mappings, repair, emit `sync_connector.drift_detected` | connector id | same | I | |
| `sync.webhook_register`, `sync.unlink_all`, `sync.health` | F21 | connect / disable / `tick-sync` | WJ `jobs-maintenance` | register provider webhooks; unlink all synced issues; compute health | connector id | same | I | |
| `export.build` | F21 | `export_job.requested` | `jobs-export` -> WJ | build CSV/JSON/XLSX/compat to S3, size cap `export.max_bytes`, emit `export_job.completed` | `export_jobs.id` | `export`; `export_full` for workspace | I | files 7 d |
| `export.workspace_part` | F21 | workspace export | `jobs-export` -> WJ | one part (rows, attachments part n of m) | `(job, part)` | `export_full` | I | |
| `export.schedule_tick` (tick `tick-reports`) | F21 | 5 min | SCH -> `jobs-export` | claim `export_schedules.next_run_at`; enqueue `export.build` | IK per schedule+time | `scheduled_reports`; recipients allow-list | T | |
| `export.expire_files` (via `tick-expiry`) | F21 | 1 min | SCH | `export_jobs.expires_at` past: delete S3 object, mark `expired`, emit `export_job.expired` | row state | - | T | S3 lifecycle 14 d backstop |
| `audit.export` | F22 | admin export | `jobs-export` -> WJ | stream audit rows with filters (restricted rows omitted), CSV to S3, emit `audit.exported` | export id | `audit_log` | I | |
| `doc.export` | F12 | `export_job.requested kind=documents` | `jobs-export` -> WJ | zip build to S3 | export id | `documents` | I | |
| `siem.stream` (consumer, not a job kind) | F22 | rows written by audit | `events-audit-siem.fifo` -> WE (1 per workspace) | send to sink (S3, webhook, Splunk HEC, Syslog); `audit_sink.delivery_failed` | FIFO group `workspace_id` | `audit_siem` | E | listed for completeness |

### 4.7 Translation (06 F24)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `translate.batch` (event kind `translation_batch`, F24 `translation_batch`) | F24 | KB draft request; glossary warm | `jobs-translate` -> WJ | gate by workspace/customer/security-level switches; pin glossary versions; translate in 20 000-char chunks (cache hits skipped); write `kb.CreateTranslationDraft`; emit `kb_article.translation_linked` | cache key per segment; resumable | `translation`; `translation.chars_per_month` quota | X | ev:`translation_batch` |
| `translate.cache_purge` | F24 | daily | `jobs-maintenance` -> WJ | delete cache rows idle > 90 d and rows under a switched-off scope | idempotent | - | M | |

### 4.8 Identity and auth (01, F01, F02)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `identity.expire_members` | 01/F02 | hourly; warnings 7 d and 1 d daily 08:00 workspace tz | `jobs-maintenance` -> WJ (via `tick-expiry`) | expire guests (`members.guest_expires_at`), emit `member.guest_expiring/expired` | `(member, version)` | `guest_access` | M | |
| `identity.expire_assignments` | 01/F02 | `tick-expiry` 1 min (F02 says every 5 min) | WJ | revoke `role_assignments.expires_at`, `role_assignment.expired`, bump `authz_version` | row state | `custom_roles` | M | conflict G9 |
| `identity.expire_elevations` | 01/F02 | 1 min | WJ | revert elevations, `elevation.reverted` (lag <= 1 min) | row state | `access_tools` | M | |
| `identity.expire_invitations` | 01 | hourly | WJ | `invitation.expired` | row state | - | M | |
| `identity.expire_access_requests` | 01 | hourly (14 d) | WJ | `access_request.expired` | row state | `access_tools` | M | |
| `identity.expire_shares` | 01 | 15 min (F02) / 1 min tick-expiry | WJ | event only; predicates already enforce | row state | `share_links` | M | |
| `identity.expire_org_grants`, `identity.purge_recovery_links` | 01 | daily | WJ | expire cross-company grants; purge recovery links | row state | `cross_company` | M | |
| `identity.gc_challenges` | 01/F01 | hourly | WJ | delete expired challenges | idempotent | - | M | `auth.challenges` 1 d after expiry |
| `identity.gc_users` | 01 | daily | WJ | purge users past `identity.users_gc` 180 d | idempotent | - | M | |
| `identity.sweep_scopes` | 01/F02 | nightly + on `*.deleted` events | WJ | remove orphan overrides/assignments of deleted scopes | idempotent | - | M | |
| `identity.access_review_run` | 01/F02 | daily check per workspace cadence | WJ | generate review, emit `access_review.generated` | `(ws, cycle)` | `access_reviews` | M | |
| `identity.api_key_expiry_warning` | 01/F19 | daily | WJ | `api_key.expiring` at 7 d, `api_key.expired` | IK `T` | `api` | M | |
| `identity.sync_groups` | 01 | SCIM / realm sync | WJ | sync IdP groups to groups | realm cursor | `scim` | M | |
| `identity.merge_members` | 01 | admin action | `jobs-bulk` -> WJ | `reassign_user` across domains, resumable; actor columns `*_by_id` per 11.6 | `(from, to)` | - | B | |
| `identity.purge_workspace` | 01 | 30 d after deletion request | WJ | hard delete workspace data | workspace id | - | M | legal hold blocks |
| `identity.team_archive` | 01/F03 | admin action | `jobs-bulk` -> WJ | archive team and issue handling | team id | - | B | ev:`team_archive` |
| `auth.gc_sessions` | F01 | daily (06) / hourly (F01 says daily) | WJ | purge sessions/refresh tokens (90 d, 30 d after expiry); kill idle families | idempotent | - | M | conflict G9 |
| `auth.revoke_sessions_for_member` | F01 | events `member.suspended|removed|expired`, `app_user.updated`, `workspace.suspended` | WJ | revoke sessions, refresh families, OAuth tokens | `(member, version)` | - | M | |
| `auth.rotate_signing_keys` | F01 | daily check, rotate every 90 d | WJ | create `pending` key, promote after 24 h, retire old after token life + 1 h; `auth.signing_key_rotated` | key id | - | M | |
| `auth.purge_tokens` | F01 | daily (06) / hourly (F01) | WJ | expired auth codes and tokens; revoke grace-expired rotated API keys | idempotent | - | M | conflict G9 |
| `identity.saml_cert_rotate`, `identity.saml_cert_expiry_check`, `identity.saml_metadata_refresh` | F01 | per 01 | WJ | SAML cert lifecycle | - | `auth_realms` | M | **not in registry (G2)** |

### 4.9 Issues, files, security levels (02, F04, F05, F08)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `issues.purge_trash` | 02 | daily 03:30 (30 d) | WJ `jobs-maintenance` | purge `deleted_at` > `deleted_items` retention; emit `issue.purged`; cascades owners' rows | batch cursor; sets `app.security_override='on'` | - | M | legal hold; key `deleted_items` |
| `issues.expire_undo` | 02 | hourly | WJ | delete expired `issue_undo_entries`, close `issue_merges` windows | row state | - | M | 24 h |
| `issues.expire_drafts` | 02 | daily 03:30 | WJ | delete `issue_drafts` > 30 d | idempotent | - | M | |
| `issues.unsnooze_triage` | 02/F09 | 1 min inside `tick-snooze` | SCH / WJ | claim 500 due triage snoozes, loop <= 5 batches | `SKIP LOCKED` | `triage` | T | |
| `issues.thin_text_versions` | 02 | weekly Sun 04:00 | WJ | thin versions (1/day after 180 d, 1/month after 2 y) | idempotent | - | M | |
| `issues.reconcile_rollups` | 02 | nightly 03:30 | WJ | recompute time, points, child counts; repair drift | idempotent | - | M | |
| `issues.reconcile_team_counts` | 02 | daily, class W (local 02:00 + hash) | WJ `jobs-bulk` | recompute `team_issue_counts` (compare-and-set per row); drift = bug, metric `issues_team_counts_drift`; supports dry run (06 28.13.9, S8 H6) | `daily_job_runs(job, day, workspace_id)`; absolute recompute | - | M | registered Nov 19 |
| `issues.recompute_status_category` | 02 | on category change | `jobs-bulk` -> WJ | batch update denormalised `status_category` (could be 100k rows) | `(status_id, version)` | - | B | |
| `issues.bulk_apply` | 02 | admin bulk action > inline size | `jobs-bulk` -> WJ | batch of 250, one `sync_id` per chunk | job id | - | B | ev:`bulk_batch` |
| `issues.label_delete` | 02 | admin action | `jobs-bulk` -> WJ | remove label from issues in batches | `(label)` | - | B | ev:`label_delete` |
| `issues.delete_cascade` | 02/F04 | delete with `children=cascade` > 500 | `jobs-bulk` -> WJ | resumable keyset delete/archive of subtree | root id | `issue.delete` | B | |
| `issues.rebalance_sort_keys` | F08 | admin/ops when key gap runs out | `jobs-bulk` -> WJ | rewrite `sort_key` of a team scope | team id | - | B | |
| `issues.validate_sort_keys` | F08 | one-off, read-only | `jobs-bulk` -> WJ | report rows violating key invariant | - | - | B | |
| `issues.apply_security_level` | 02/F22 | level change, bulk set | `jobs-bulk` -> WJ | cascade to descendants, subscriber cleanup, `app.security_assign='on'`, emit `issue.security_level_changed` per issue | resumable by keyset id | `security_levels` | B | |
| `security.reconcile_levels` | 02/F22 | nightly | WJ | verify RLS guard and `issues_counters` vs recomputed rollups; alert on drift | idempotent | `security_levels` | M | |
| `issues.build_custom_indexes` | 02 | on demand | WJ | `CREATE INDEX CONCURRENTLY` | index name | - | M | |
| `issue_events.manage_partitions` | 02 | daily; delegates to `system.partitions` | WJ | create 3 months ahead | partition name | - | M | |
| `issues.purge_comment_bodies` | F05 | daily | WJ | blank bodies 30 d after delete | idempotent | - | M | |
| `issuecontent.strip_stale_anchors` | F05 | daily (06) / hourly (F05) | WJ | drop unattached comment anchors > 10 min | idempotent | - | M | conflict G9 |
| `files.reap_orphans` (F05 `files.purge_orphans`) | 02 | hourly | WJ | delete unattached uploads > 24 h | object key | - | M | F27 puts it in `tick-daily-0330` and `tick-1h` |
| `files.scan` | 02/F05 | on upload | WJ | virus/MIME scan, update `files.scan_status` | file id | - | M | queue |
| `files.extract_text` | 02 | Phase 2 | `jobs-index` -> WJ | extract text for search | file id | `search_attachments` | X | emits `file.text_extracted` |
| `files.purge_deleted` | F05 | daily | WJ | delete S3 objects 7 d after `deleted_at` | object key | - | M | |
| `files.backfill_refs` | F05 | one-off | WJ | backfill `rich_text_file_refs` | cursor | - | M | |
| `issues.reassign_open` | 02/F02 | offboarding action | `jobs-bulk` -> WJ | bulk reassign open issues 500 per batch, `via='offboard'` | `(user)` | - | B | **not in registry (G3)** |

### 4.9a Archive tiering (F30, `data-model/06` section 31; added Nov 20, batch 13)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `archive.tier_issues` | 06 / F30 | `system.daily` at the workspace-local 02:30 (before the 03:30 maintenance block) | WJ `jobs-maintenance` | for one workspace: select closed hot issues older than `archive.after_days` (index `ix_issues_archive_candidates`), batches of 500, group by month, build the JSONL zstd-frame object and sidecar index, upload, verify (read back, checksum, frame count), then in one transaction clear the hot payload and child rows and set the stub pointers; emits `issue.archived_to_cold` per batch (summary, not per issue) | `archive_runs(workspace_id, day)` unique; per-manifest state machine `writing -> verified -> live`; resumable cursor; advisory lock per workspace | `features.archive` | M | skips on `legal_hold`, banned, flag off, object store down (run `skipped`, retried next tick); never deletes before `verified`; Lambda 900 s, self re-enqueue with cursor |
| `archive.verify_object` | 06 / F30 | enqueued by `archive.tier_issues` and weekly sample (1% of live objects) | WJ `jobs-maintenance` | re-read the object, compare sha256 and frame sha256 list with the manifest and sidecar index; raise alarm on mismatch | read-only | `features.archive` | M | mismatch pages (`ArchiveVerifyFailed`) and blocks further tiering for that workspace |
| `archive.rewrite_object` | 06 / F30 | daily 04:15 for objects with pending `archive_tombstones`; on workspace purge | WJ `jobs-maintenance` | rewrite an object without the tombstoned frames (new object, verify, swap manifest, delete old), apply tombstones; delete the object when empty | state `rewriting`; tombstone `applied_at`; skipped under legal hold | `features.archive` | M | erasure completes within 30 days of the request; the issue is hidden at request time |
| `archive.janitor` | 06 / F30 | hourly | WJ `jobs-maintenance` | abort `writing` manifests older than 6 h (delete partial objects), list orphan objects not in any manifest (report only) | row state | - | M | |
| `archive.rebuild_stubs` | 06 / F30 | enqueued by a change of `archive.stub_search_fields` (once per `(workspace, version)`); admin "Rebuild" retry | WJ `jobs-maintenance` | walk `issue_archive_search` rows with `fields_version < version` by cursor; facet-only change: bump the version (no object read); excerpt enabled or `chars` raised: ranged GET and decrypt of each frame (same read path as restore-on-read, tombstones and legal hold respected), write the first N characters of `description_text`, recreate missing `issue_external_ids` rows from the frame; excerpt off or `chars` lowered: database-only update; 500 issues per transaction, yields before 810 s and re-enqueues | `(workspace, version, cursor)`; per-workspace advisory lock shared with `archive.tier_issues` | `features.archive` | M | cost for the admin: about 1 object GET per archived issue when the excerpt is touched (about 20,000 issues per invocation, 100,000 issues about 100,000 GETs, price unverified, S12 H9 measures); emits `archive.stub_rebuild_completed`; alarm `ArchiveStubRebuildFailed` |
| `archive.meter` | 06 / F30 | daily with `usage.rollup_daily` | WJ `jobs-maintenance` | write `usage_counters` `archive_bytes`, `archive_issues` per workspace | idempotent upsert | - | M | feeds storage billing and the cost model |

### 4.10 Workflow, fields, config, blueprints (03, F03, F06)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `status_deletion.run` | 03/F06 | admin action | `jobs-bulk` -> WJ | replace deleted status on issues in batches | plan id | - | B | ev:`status_replace` |
| `fields.convert` | F06 | admin action | `jobs-bulk` -> WJ | preview then run in batches of 500 with `field_change_backups`; swap type | `(job, cursor)` | `custom_fields` | B | ev:`field_convert`; backups until rollback window ends; `field_change_jobs` 1 y |
| `fields.backfill` | F06 | admin action | `jobs-bulk` -> WJ | set value or write exemptions (10k chunks) | `(job, cursor)` | `custom_fields` | B | ev:`field_backfill` |
| `fields.recompute` | F06 | on field change; priority 2 | `jobs-bulk` -> WJ | recompute derived fields | `(field, version)` | `custom_fields` | B | ev:`field_recompute` |
| `fields.index_build` | F06 | admin | `jobs-bulk` -> WJ | `CREATE INDEX CONCURRENTLY ix_icf_...` | index name | `custom_fields` | B | ev:`field_index_build` |
| `fields.suggest_index` | F06 | nightly | WJ | read query telemetry, suggest indexes | idempotent | - | M | |
| `fields.rollback_expire` | F06 | hourly | WJ | delete backups after `rollback_until` | row state | - | M | |
| `workflow.rebind_run` | F06 | publish with rebind | `jobs-bulk` -> WJ | rebind issues to workflow statuses | `(plan, cursor)` | `workflow_custom` | B | ev:`workflow_rebind` |
| `config.publish_continue` | F06/F03 | publish; priority 2 | `jobs-bulk` -> WJ | finish publish side effects | `(version)` | `draft_publish` | B | |
| `config.sweep_effective_cache` | F06 | after publish | `events-config` / WJ | rebuild effective config cache | epoch | - | M | |
| `config.validate_draft` | 03/F00 | on demand | WJ | validate draft diff | draft id | `draft_publish` | M | |
| `config.purge_drafts` (F03 `config.drafts_purge`) | 03 | daily | WJ | purge published/discarded drafts > 30 d; remind drafts idle 90 d | idempotent | - | M | |
| `config.prune_versions` (F03 `config.versions_prune`) | 03/F00 | daily | WJ | keep last 50 per subject + < 12 months | idempotent | - | M | |
| `domain.verify_poll` (F03 `config.domain_verify_poll`) | 03 | 5 min (`tick-integrations`) | WJ | poll ACM/DNS for custom domain, emit `workspace_domain.verified` | `domain id` | `custom_domain` | M | |
| `blueprint.check_updates` (F03 `config.blueprint_update_check`) | 03 | daily | WJ | compare applied vs latest blueprint versions, emit `blueprint.update_available` once per version | `(ws, blueprint, version)` | `blueprint_custom` | M | |
| `blueprint.apply` | 03 | admin action | `jobs-bulk` -> WJ | apply blueprint | `(ws, blueprint_version)` | - | B | ev:`blueprint_apply` |
| `settings.sync_registry` | 03 | deploy / daily | `events-config` -> WJ | sync settings registry rows | idempotent | - | M | |
| `config.team_archive_move` | F03 | team archive with move | `jobs-bulk` -> WJ | move issues in batches of 500 | `(team, cursor)` | - | B | calls 02 `MoveBatch` |
| `config.backfill_f03` | F03 | one-off | `jobs-bulk` -> WJ | backfill after migration | cursor | - | B | |

### 4.11 Planning, views, analytics, docs, KB, dashboards (04, F10, F11, F12, F13, F23)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `planning.cycles_tick` (tick `tick-cycles`) | F11 | hourly + on `cycles.*` settings change / team create | SCH -> WJ | per team (tz-local): create N cycles ahead, start, cooldown, complete (> 200 unfinished -> rollover job); emit `cycle.*` | per-team advisory lock; event IK | `roadmap`; kill `planning.tick.enabled`, `cycles.enabled` | T | F11 says EventBridge -> SQS `jobs-maintenance`, F27 says scheduler (G9) |
| `planning.cycle_rollover` | F11 | cycle complete > 200 unfinished | `jobs-bulk` -> WJ | chunks of 500, move unfinished to next cycle, progress events, `undo_until` +24 h | `cycle-complete:{cycle}:{completion}` | - | B | ev:`cycle_rollover` |
| `planning.snapshot_nightly` (F10 `planning.project_snapshots`) | F11/F10 | `tick-daily` local midnight | `events-rollups` | take cycle/project snapshots, emit `cycle.snapshot_taken` | `daily_job_runs(ws,'planning.snapshot',day)` | `roadmap` | M | `project_snapshots` 2 y |
| `planning.reconcile` (F10 `planning.counter_reconcile`) | F11/F10 | hourly | `events-rollups` | recompute counters touched 24 h + 5 % sample, emit `rollup.recomputed` | recompute | - | M | |
| `planning.release_move` | F11 | move unresolved > 100 | `jobs-bulk` -> WJ | per issue move, `release.issues_moved` | `release-move:{from}:{to}` | `releases` | B | ev:`release_move` |
| `planning.release_announce` | F11 | announce | `jobs-bulk` coordinator -> `notify-*` | send Slack/Teams/email; partial results in `jobs.result` | `release:{id}:{channel}:{route}:{publish_seq}` | `releases`; flag `f11.release_announce` | B | ev:`release_announce` |
| `planning.completion_items_purge` | F11 | daily | WJ | delete `cycle_completion_items` > 30 d | idempotent | - | M | |
| `planning.auto_health` | F10 | daily 02:00 workspace tz | WJ | RULE-16 project health | `daily_job_runs` | `projects_adv` | M | |
| `planning.purge_trash` (F10 `planning.purge_projects`) | 04 | daily 30 d | WJ | purge soft-deleted projects | idempotent | - | M | |
| `planning.share_cleanup` | F10 | daily | WJ | delete expired/revoked shares > 90 d | idempotent | - | M | |
| `planning.manage_partitions` | 04 | daily; delegates | WJ | `planning_events`, `mcp_usage_log` etc. | partition | - | M | |
| `share.expire` | 04 | `tick-expiry` | SCH | `share_link.expired` | row state | `share_links` | T | |
| `share.snapshot` | 04 | on share create | `events-publish` -> WE | render public snapshot to `site/share/` | `(resource, id)` | `public_snapshot` | E | |
| `views.poll_subscriptions` (tick `tick-views`) | 04/F07 | 5 min | SCH -> `events-views` | claim due `view_subscriptions`; run view query as subscriber | `last_checked_sync_id` | `triage` / views | T | |
| `views.match_tick` | F07 | event consumer batched 5 min / 1 min | `events-views` -> WE | `views.Match` batch; emit `view.new_match` | `(subscription, issue)` seen set | - | E | |
| `views.digest` | F07 | daily and weekly | WJ | group `notified_at is null` rows into one `view.new_match` | per subscription window | - | M | |
| `views.thin_versions` | 04 | daily | WJ | thin view versions (50 or 30 d) | idempotent | - | M | |
| `recents.prune` (F09 `me.prune_recents`, F07 `search.prune_recents`) | 04 | daily | WJ | keep newest 100 per user and 90 d; searches 20 | idempotent | - | M | |
| `analytics.rollup` | 04/F23 | dirty watermark, at most every 60 s per workspace | `events-rollups` -> WE (`draqen_rollup`) | recompute dirty `(date, team)` L0/L1/label/customer/level; never increments from payload | replay-safe recompute; per ws | `dashboards` | E | |
| `analytics.rebuild` | F23 | admin action | `events-rollups` -> WJ | rebuild rollups for a range | `(ws, range)` | `dashboards_adv` | B | ev:`analytics_rebuild` |
| `analytics.purge_cache` | 04/F23 | daily and on `security_level.*` | WJ | delete `analytics_cache`; rollups 800 d | idempotent | - | M | |
| `sla.rollup` | 04 | event / tick | `events-rollups` -> WE | fold `issue_sla.*` into `sla_stats_daily` | recompute | `sla` | E | |
| `dashboard.report` (tick `tick-reports`) | 04/F23 | 5 min claim (limit 200) | `jobs-reports` -> WJ container renderer | load as `run_as`, render PNG/PDF/CSV, store file 30 d, deliver email/Slack/Teams, `report_run.*` events | `report:<id>:<scheduled_for>` | `scheduled_reports`; `reports.snapshots` (render); `dashboards.reports_enabled` | X | ev:`report_render`; hard kill 90 s; renders cap 20 global, 2 per ws |
| `doc.compact` | F12 | 200 updates / 1 MB, idle room, on demand | WJ | compact `doc_updates` into snapshot | key = document id | `documents` | M | |
| `doc.sweep_rooms` | F12 | 1 min via `scheduler` | SCH | idle rooms, stale connections > 90 s, expired tickets/chunks | row state | `documents` | T | not in F27 tick groups (G7) |
| `doc.thin_versions` | F12 | daily | WJ | RULE-26 | idempotent | - | M | |
| `doc.purge_updates` | F12 | daily | WJ | drop `doc_updates` partitions older than all snapshots + 24 h | partition | - | M | |
| `kb.prerender` (F13 `kb.site_full_render`) | F13 | `kb_article.*`, `release.notes_*`, `share_link.*` events | `events-publish` -> WE (5 / 120 s, c=2) | render HTML to S3 `site/kb/`, invalidate CloudFront path (stale <= 60 s) | `(resource_type, resource_id)` | `kb_public`; flag `kb.public_site` | E | |
| `kb.publish_scheduled` (F13 `kb.publish_due`) | F13 | 1 min via `tick-expiry` | SCH | `kb_articles.publish_at <= now()` -> publish, emit `kb_article.published` | IK `T` | `kb` | T | |
| `kb.review_due` | F13 | daily | WJ | emit `kb_article.review_due` | IK | `kb` | M | |
| `kb.aggregate_stats` | F13 | daily | WJ | aggregate search log | idempotent | `kb` | M | `kb.search_log` 180 d |
| `kb.stats_flush` | F13 | 1 min | WJ | flush `kb_event_buffer` to stats | buffer rows | `kb` | M | G7 |
| `kb.deflection_sweep` | F13 | daily | WJ | compute deflections | idempotent | `kb` + `kb.deflection` | M | `kb.deflections` 365 d |
| `kb.counts_refresh` | F13 | debounced 30 s per category chain | WJ | recompute category counts | dedupe key | `kb` | M | |
| `views.reseed_system` | F07 | admin action for existing teams | WJ `jobs-bulk` | re-seed system views from blueprint | team id | - | B | **not in registry (G4)** |

### 4.12 Support desk, SLA, customers (05, F14, F15, F16)

| Kind | Owner | Trigger and schedule | Queue -> Lambda | Does | Idempotency / lock | Gate | Cls | Notes |
|---|---|---|---|---|---|---|---|---|
| `sla.tick` (tick `tick-sla`) | F15 | 1 min (container 30 s) | SCH -> `events-sla` | `sla.claim_due_sla(500, 30 s)` up to 20 batches (<= 10k timers); enqueue `sla.check` with `DelaySeconds` for imminent timers | `DedupeKey timer:next_check_at`; rows not locked, `CheckTimer` idempotent; skip workspace on kill switch `sla_engine` | `sla` | T | `sla-tick-lag` alarm (oldest due SLA > 2 min) |
| `sla.check` (message type of `sla.Apply`) | F15 | message from `sla.tick` and issue events | `events-sla` -> WE (10 / 30 s, c=3, group `scope.issue_id`) | `FOR UPDATE` timer; compute at_risk / escalation / breach with calendar; set next `next_check_at`; emit `issue_sla.*` | timer row lock | `sla` | E | |
| `sla.reevaluate_pause` | 05 | pause rule change | `jobs-maintenance` / `events-sla` | re-evaluate paused timers | timer id | `sla` | M | |
| `sla.rebase_customer` | F15 | `customer.tier_changed`, `customer.sla_binding_changed` | `jobs-bulk` | re-resolve open tickets in batches of 200 | `(customer, version)` | `sla` | B | |
| `sla.rebase_policy` | F15 | policy publish with recalc | `jobs-bulk` | batches of 500 by id, cursor in job row | `(policy_version)` | `sla` | B | ev:`sla_recalc` |
| `sla.rebase_calendar` | F15 | calendar/holiday change | `events-sla` | rebase timers | `(calendar, version)` | `sla` | B | ev:`sla_recalc` |
| `sla.reconcile` | F15 | nightly 02:30 workspace tz; on re-enable | `jobs-maintenance` | repair timers with null `next_check_at`, stale calendar, missing timers | `daily_job_runs` | `sla` | M | |
| `email.send` | F16 | composer, ack, csat, notification outbox | `notify-email` -> WE | status machine `queued -> sending -> sent` via adapter | `email_messages.id` | `email_channel`; `f16.email_outbound` | N | |
| `email.imap_poll` (tick `tick-integrations`) | F16 | 1 min | SCH -> WJ | pick `email_addresses` by oldest `inbound_last_polled_at`, advisory lock per address; produce `email_message.received` | advisory lock per address; Message-ID `ext:<source>` | `email_channel`; `f16.imap` | T | |
| `email.domain_verify` | F16 | 5 min via `email_domains.next_check_at` (15 min pending 72 h, then daily) | WJ | SES identity DKIM/MX check, emit `email_domain.verification_changed` | domain id | `email.custom_domains.max` | M | |
| `email.sweep_retries` | F16 | 1 min | WJ | `next_attempt_at <= now()` resend | row state | `email_channel` | M | |
| `email.loop_state_cleanup`, `email.suppression_expire` | F16 | hourly | WJ | purge loop state > 24 h; release suppressions | idempotent | `email_channel` | M | |
| `email.purge_quarantine` | F16 | daily | WJ | delete quarantine > 30 d | idempotent | - | M | |
| `csat.send` | F16 | `claim_due_csat` every minute + SQS delay | `notify-email` | send survey | survey id | `csat` | N | |
| `csat.expire` | F16 | `tick-expiry` | SCH | expire surveys | row state | `csat` | T | |
| `presence.sweep` | F16 | 60 s | WJ | delete expired presence rows | row state | `service_desk` | M | G7 |
| `queue.round_robin` | F16 | `issue.created` | `events-sla` | assign next agent in rotation | per team lock | `f16.round_robin` | E | |
| `desk.template_usage_fold` | F16 | 1 min | WJ | fold `canned_response.used`, `macro.executed` into `template_usage_daily` | upsert | `canned` | M | G7 |
| `customer.merge` | F14 | admin | `jobs-bulk` | batch 1000, resumable | `(from,to)` | `customers` | B | ev:`customer_merge` |
| `customer.merge_finalize` | F14 | delayed + `tick-expiry` | `jobs-bulk` | finalize after undo window | merge id | `customers` | B | |
| `customer.visibility_recompute` | F14 | `customer.visibility_changed` | `jobs-bulk` | 1000 issues/batch, <= 2000 events/s | `(customer, version)` | `customers` | B | ev:`visibility_recompute` |
| `customer.health_recompute` | F14 | nightly (`recompute_cron`), events (10 min debounce), manual | `jobs-bulk` | chunked recompute; `customer.health_changed` | `ws:customer` dedupe | `customers` | B | |
| `customer.demand_reconcile` | F14 | nightly 04:00 UTC, FX/ARR change | `jobs-bulk` | 2000 issues per statement | idempotent | `customers` | B | |
| `customer.counters_refresh` / `customer.counters_reconcile` | F14 | events (5 s coalescing) / nightly 04:30 UTC | `jobs-maintenance` / bulk | recompute counters | idempotent | `customers` | M | |
| `customer.domain_verify` | F14 | domain added; every 15 min for 72 h | `jobs-maintenance` | DNS verify | domain id | `customers` | M | |
| `customer.arr_rebase` | F14 | FX/ARR/currency change | `jobs-bulk` | skip rows at current `fx_version` | `fx_version` | `customers` | B | |
| `customer.import_apply` | F14/F21 | import engine | `jobs-bulk` | upsert customers | import chunk | `customers` | B | |
| `customer.purge` | F14 | daily | `jobs-bulk` | soft-deleted > 30 d, tombstone if referenced | idempotent | - | M | |

### 4.13 Scheduler ticks that are not job kinds

The 17 ticks of events.md section 6 are listed with their targets in section 5. `tick-jobs`, `tick-synthetic` and the split `tick-integrations-imap` / `tick-integrations-health` exist outside it.

### 4.14 Repo/CI scheduled jobs (not product runtime, listed for completeness)

| Task | Owner | Schedule | What | Source |
|---|---|---|---|---|
| Neon branch TTL reaper | CI | nightly | delete branches > 7 d | ci-cd |
| Preview stack reaper | CI | nightly | delete stacks older than 3 d | ci-cd |
| Drift detection | CI | nightly | `DetectStackDrift`, `cdk diff --fail`, schema drift (`atlas`) | ci-cd |
| Cost report | CI | nightly, weekly | Cost Explorer to Slack | ci-cd |
| Restore drill | F27 | quarterly | automated PITR restore test | F27 11.7 |
| `backfill_jobs` runner | ci-cd | on deploy | keyset backfills, 5 000 rows, pause when `db-cpu` > 70 % or replica lag > 10 s | ci-cd |

### 4.15 Aliases accepted (06 24.2 plus this review)

`config.domain_verify_poll` = `domain.verify_poll`; `config.blueprint_update_check` = `blueprint.check_updates`; `config.versions_prune` = `config.prune_versions`; `config.drafts_purge` = `config.purge_drafts`; `me.prune_recents`, `search.prune_recents` = `recents.prune`; `planning.project_snapshots` = `planning.snapshot_nightly`; `planning.counter_reconcile` = `planning.reconcile`; `planning.purge_projects` = `planning.purge_trash`; `kb.publish_due` = `kb.publish_scheduled`; `kb.review_due_scan` = `kb.review_due`; `kb.search_log_aggregate` = `kb.aggregate_stats`; `kb.site_full_render` = `kb.prerender`; `integrations.health` = `integrations.health_check`; `audit.verify` = `system.audit_verify`; `translation.cache_purge` = `translate.cache_purge`; `translation_batch` = `translate.batch`; `files.purge_orphans` = `files.reap_orphans`; queue spellings `dq-jobs-bulk`, `dq-jobs-default` = `jobs-bulk`, `jobs-maintenance`. **Proposed new aliases** (not yet in 06): `platform.relay_sweep` = `system.outbox_sweep`, `platform.reap_jobs` = `system.jobs_reaper`, `platform.purge_idempotency` = `system.idempotency_purge`, `platform.maintain_partitions` = `system.partitions`, `platform.purge_rate_limit_buckets` = `ratelimit.purge_idle`, `issues.reconcile_counters` (F04 test) = `issues.reconcile_rollups`, `sla.recompute` (F04/F15 span name) = `sla.rebase_*`, `search_reindex` (F07) = `search.reindex`.

---

## 5. Scheduler ticks (what EventBridge actually fires)

17 ticks of events.md section 6 and the six F27 schedules. "Owner" is the feature that owns the due column.

| Tick | Cadence | F27 schedule group | Due column / selects | Owner | Emits / enqueues |
|---|---|---|---|---|---|
| `tick-outbox` | 1 min | `tick-1m` | `outbox.relayed_at IS NULL AND created_at < now()-5 s` | F00 | relay only |
| `tick-sla` | 1 min | `tick-1m` | `issue_sla.next_check_at` | F15 | `issue_sla.*` via `events-sla` |
| `tick-rule-delays` | 1 min | `tick-1m` | `rule_delays.resume_at` | F18 | `rule_delay.fired/canceled` |
| `tick-rule-schedules` | 1 min | `tick-1m` | `rule_schedules.next_fire_at` | F18 | `rule_schedule.fired` |
| `tick-snooze` | 1 min | `tick-1m` | `notifications.snoozed_until`, `reminders.remind_at`, triage `snoozed_until` | F17 / F09 | `notification.unsnoozed`, `reminder.due`, `issue.triage_unsnoozed` |
| `tick-expiry` | 1 min | `tick-1m` | role assignments, elevations, guests, invitations, shares, api keys, access requests, export files, `kb_articles.publish_at`, csat | F02 / F13 / F16 / F21 | expiry events (list in events.md 6) |
| `tick-webhook-retries` | 1 min | `tick-1m` | `webhook_deliveries.next_attempt_at` | F19 | delivery events |
| `tick-health` | 1 min | `tick-1m` | outbox lag, queue ages | F25 / F27 | `system.outbox_lag_alert`, `system.health_changed` |
| `tick-integrations` (IMAP part) | 1 min | `tick-1m` as `tick-integrations-imap` | `email_addresses.inbound_last_polled_at` | F16 | `email_message.received` |
| `tick-reports` | 5 min | `tick-5m` | `dashboard_schedules.next_run_at`, `export_schedules.next_run_at` | F23 / F21 | `jobs-reports`, `jobs-export` |
| `tick-views` | 5 min | `tick-5m` | `view_subscriptions.last_checked_sync_id` | F07 | `view.new_match` |
| `tick-sync` | 5 min (1 min fallback) | `tick-5m` | `sync_connectors.next_poll_at` | F21 | `sync_event.received`, lag alerts |
| `tick-integrations` (health/DNS part) | 5 min | `tick-5m` as `tick-integrations-health` | `integrations.next_check_at`, `email_domains.next_check_at` | F20 / F16 | status events |
| `tick-synthetic` | 5 min | `tick-5m` | none | F27 | `SyntheticOk` metric |
| (no event tick) `system.idempotency_purge` | 10 min | `tick-10m` | `idempotency_keys.expires_at` | F00 | batch delete |
| `tick-digest` | 15 min | `tick-15m` | `notification_digests.next_send_at` | F17 | `notification.digest_sent` |
| `tick-cycles` | hourly | `tick-1h` | team-local cycle settings | F11 | `cycle.*` |
| `tick-daily` (via `system.daily`) | hourly, per workspace local hour | `tick-1h` | `daily_job_runs` | F00 driver, each kind its owner | `cycle.snapshot_taken`, `rollup.recomputed`, `customer.health_changed`, `kb_article.review_due`, `access_review.generated`, `blueprint.update_available`, `license.expiring`, `usage.limit_*` |
| `tick-audit-anchor` | hourly | `tick-1h` | new audit rows | F22 | `audit_anchor.written` |
| `tick-retention` | daily 02:00 UTC | `tick-daily-0200` | retention policies | F22 / F00 | `retention.purge_completed`, `system.partition_maintained`, purge events |
| 0330 batch | daily 03:30 UTC | `tick-daily-0330` | n/a | F00 | `usage.rollover`, `usage.storage_recompute`, `notifications.reconcile_counters`, `issues.reconcile_rollups`, `license.verify`, `issues.purge_trash`, `issues.expire_drafts`, `files.reap_orphans` |
| weekly | Sun 04:00 UTC | `tick-weekly` | n/a | 02 | `issues.thin_text_versions` |
| `tick-jobs` | 1 min | **missing in F27 table (G6)** | `jobs.dispatched_at IS NULL` | F00 | republish |

Tick timing rules: EventBridge minimum 1 min; Lambda default per-tick timeout 25 s; a tick that overruns is dropped next minute (idempotent due times make it safe). Container mode keeps one ticker per tick name under an advisory lock.

---

## 6. What runs when

### 6.1 24-hour timeline (UTC)

Gantt: [diagrams/jobs/02-timeline-24h.md](diagrams/jobs/02-timeline-24h.md). "Documented" = a clock time appears in a source; "proposal" = this doc assigns a slot because the source only says "daily".

| UTC time | What | Basis |
|---|---|---|
| every minute (24x7) | `tick-1m` group: outbox sweep, SLA, rule delays, rule schedules, snooze, expiry (incl. `kb.publish_scheduled`, export file expiry), webhook retries, health, IMAP poll, `tick-jobs`; plus `kb.stats_flush`, `desk.template_usage_fold`, `presence.sweep`, `doc.sweep_rooms`, `email.sweep_retries`, `csat.send` | documented + G7 |
| every 2 min | `git.poll_checks` | F20 |
| every 5 min | `tick-5m`: reports/exports schedules, view subscriptions, sync poll, integration health and DNS verify, synthetic probe; `rules.reap_stuck_runs`; `domain.verify_poll` | documented |
| every 10 min | `system.idempotency_purge`, `rules.purge_chain_visits` | documented |
| every 15 min | `tick-digest`, `chat.audience_sweep`, `identity.expire_shares` (F02) | documented |
| hourly :00 | `tick-1h`: cycles, `system.daily` driver, `system.audit_anchor`; hourly kinds `identity.expire_members/_invitations/_access_requests`, `issues.expire_undo`, `files.reap_orphans`, `fields.rollback_expire`, `rules.expire_delays`, `webhooks.suppressed_aggregate`, `ratelimit.purge_idle`, `voucher.expire`, `licence.exception_expiry`, `planning.reconcile`, `email.loop_state_cleanup`, `email.suppression_expire`, `identity.gc_challenges`, `auth.gc_sessions` or `auth.purge_tokens`, `platform.purge_jobs` | documented cadence, :00 placement proposal |
| 02:00 | `tick-retention`: `system.partitions`, `system.retention`, `system.change_log_purge`, `notifications.purge` | documented |
| 02:00 workspace tz | `planning.auto_health` | F10 |
| 02:30 workspace tz | `sla.reconcile` | F15 |
| 03:30 | usage rollover, storage recompute, notification counters, rollups reconcile, licence verify, purge trash, expire drafts | F27 |
| 04:00 | `customer.demand_reconcile`; Sunday: `issues.thin_text_versions` | F14, F27 |
| 04:30 | `customer.counters_reconcile` | F14 (overlaps RDS backup window 04:30-05:30, G9) |
| local midnight per workspace | `planning.snapshot_nightly` | F11 |
| local 08:00 per workspace | guest expiry warnings; digests honour user timezone | F02, F17 |
| remaining "daily"/"nightly" kinds (about 45) | **proposal**: dispatched by `system.daily` in the workspace-local hour 02:00-03:00; instance-wide ones at 03:45-04:25 so they do not overlap 02:00 and 03:30 peaks | proposal |

### 6.2 Monthly and longer cycle

Gantt: [diagrams/jobs/03-timeline-monthly.md](diagrams/jobs/03-timeline-monthly.md).

| When | What |
|---|---|
| Day 1 of billing cycle | `billing.proration_trueup`; `usage.rollover` (period roll: clear `plan_limit` pauses, `usage.limit_cleared`); new monthly partitions already created 3 months ahead by `system.partitions` |
| Sundays 04:00 | `issues.thin_text_versions` |
| Daily 02:00 | partitions: create ahead, drop `outbox` (7 d after relay), `change_log` monthly partitions older than 60 d, `consumer_inbox` 3 d |
| 30 d after request | `identity.purge_workspace`; trash purge windows (30 d); `files.purge_deleted` (7 d) |
| 60 d | `daily_job_runs` rows expire (no job named, G7) |
| 90 d | `auth.rotate_signing_keys` rotation; `mcp_usage_log` partition drop; `rule_runs` partition drop; rotated webhook/Origin-Verify secrets (`dq rotate origin-verify`) |
| Quarterly | restore drill (F27 11.7), audit anchor retention 365 d |
| Yearly | `purge_runs`, role assignments, `access_reviews` (2 y), `jobs` event history 1 y |
| 24-25 months | `trial_abuse.identifiers`, `usage_counters` 25 months |

---

## 7. Chains and dependencies

Diagrams: [04 SLA chain](diagrams/jobs/04-chain-sla-escalation.md) · [05 retention and partitions](diagrams/jobs/05-chain-retention-partitions.md) · [06 rollups](diagrams/jobs/06-chain-rollups.md) · [07 cycles and releases](diagrams/jobs/07-chain-cycles-releases.md) · [08 digests, reports, exports](diagrams/jobs/08-chain-digests-reports-exports.md) · [09 lifecycle, billing, seats](diagrams/jobs/09-chain-lifecycle-billing.md) · [10 audit anchor and verify](diagrams/jobs/10-chain-audit-anchor.md).

| Chain | Steps |
|---|---|
| SLA | `tick-sla` -> `events-sla` `sla.check` -> `issue_sla.at_risk/escalation_triggered/breached` outbox -> `rules.evaluate` (escalation rules), `notifications.fanout` (`sla_warning`/`sla_breach`) -> `notify-email/slack/push` -> `email.send`; also `webhooks.dispatch`, `analytics.append`, `sla.rollup` |
| Retention | `tick-retention` 02:00 -> `system.partitions` + `system.retention` (writes `purge_runs`) -> `issues.purge_trash` / `notifications.purge` / `rules` purges / `files.purge_deleted` -> `issue.purged` -> `index.upsert` delete, `embeddings.delete` -> `retention.purge_completed` (AU) |
| Rollups | issue events -> `events-rollups` (`rollups.Recompute`) and `events-analytics` (`analytics.Append` dirty keys) -> `analytics.rollup` (<= 1 per 60 s per workspace) -> `planning.reconcile` hourly repair -> nightly `issues.reconcile_rollups`; `analytics.rebuild` as manual repair |
| Cycle auto-create | `tick-cycles` hourly -> `cycle.created/started/cooldown_started/completed` -> `planning.cycle_rollover` (> 200 unfinished) -> `issue.cycle_changed` -> rollups; `planning.snapshot_nightly` snapshots |
| Digests | `notifications.fanout` marks `digested` -> `tick-digest` 15 min -> enqueue `notify-email` template -> `email.send` -> `notification.digest_sent`; `views.digest` -> `view.new_match` notification |
| Scheduled export / report | `tick-reports` 5 min -> `export.schedule_tick` / `dashboard.report` -> `jobs-export` / `jobs-reports` -> S3 file -> `export_job.completed` / `report_run.completed` -> notification + email/Slack with allow-listed recipients -> `export.expire_files` (7 d) |
| Trial / ban lifecycle | `system.daily` -> `licence.lifecycle_tick` -> `account.grace_started/banned` -> authorizer H1 deny, H8 jobs deferred, `export`/`import`/sync refuse; `licence.exception_expiry` hourly; `trial_abuse.scan` -> `instance_alerts` -> `system_notice` to instance admins |
| Seat snapshot | `member.*` events -> `seat.changed` -> `billing.sync_seat_quantity`; daily `billing.seat_snapshot` -> `usage_counters` -> `usage.limit_warning/reached` -> `rules.pause_for_limit`; month start `billing.proration_trueup` |
| Audit anchor | AU rows -> hourly `system.audit_anchor` -> S3 Object Lock -> `audit_anchor.written`; `system.audit_verify` compares chain; `audit.delete_prefix` (retention) refuses without anchor |
| Partition management | `tick-retention` -> `system.partitions` reads `partition_registry` (owners register: `issue_events`, `planning_events`, `rule_runs`, `mcp_usage_log`, `change_log`, `outbox`, `consumer_inbox`) -> create ahead -> drop expired -> `system.partition_maintained` |
| Outbox self-heal | commit -> post-commit kick -> relay; crash -> `tick-outbox` after 5 s; SQS send fail -> backoff; `jobs.dispatched_at` + `tick-jobs` for jobs |
| Webhook retry | `webhooks.dispatch` fail -> `next_attempt_at` (1 min, 1 h, 6 h) -> `tick-webhook-retries` -> `dead` -> `webhook.auto_disabled` after 5 |

---

## 8. Operations view

Diagram: [11 observability and kill switches](diagrams/jobs/11-ops-observability.md).

### 8.1 What exists today vs proposal

| Capability | Documented | Proposal in this doc |
|---|---|---|
| Instance health | `GET /v1/instance/health`, table `instance_health_state` (db, queue, storage, email, realtime, partitions, licence, billing), page `/instance/health` | add per-queue and per-tick rows |
| Queue depth, DLQ | CloudWatch SQS metrics, alarm `AnyDlqNonEmpty`, `system.dlq_message_received` | surface in Jobs page |
| Job history | `jobs` table: tenant admins see only import/export jobs via those APIs; `job.*` events 1 y | **instance Jobs page** |
| Run now / retry / pause | none before Nov 18 | resolved: endpoints and CLI of F27 4.3, units I37-I38 |
| Dashboards | `dq-<stage>-overview` row (3) async and (4) scheduler | add jobs row |

### 8.2 Admin > Instance > Jobs page (`/instance/jobs`; **resolved**, F27 4.3 and units I37-I39: view = `instance.health.read`, act = existing `instance.settings.manage`, no new atom)

| Area | Content |
|---|---|
| Queues | one row per queue (23): depth, oldest age, in flight, DLQ count, concurrency, paused toggle, last failure |
| Ticks | one row per tick: cadence, last heartbeat, last duration, last error, lag, enable toggle, **Run now** |
| Kinds | table from `job_kinds`: queue, cadence, attempts, p50/p95 duration, success rate 24 h, failures 24 h, enabled toggle |
| Runs | filterable `jobs` rows (kind, workspace, state, attempts, error, duration); actions Retry, Cancel, Re-queue from DLQ, Run now (with payload editor and dry-run for destructive purges) |
| Safety | every action requires a reason, writes `instance_audit_log`; blocked while `legal_hold` for purge kinds; banned workspaces show `deferred` |

API (final contract in F27 4.3; every act needs `reason` and writes the Z2 events): `GET /v1/instance/jobs`, `GET /v1/instance/queues`, `POST /v1/instance/jobs/{id}/retry|cancel`, `POST /v1/instance/jobs/run {kind, workspace_id?, payload?, dry_run}`, `POST /v1/instance/queues/{name}/pause|resume`, `POST /v1/instance/ticks/{name}/run|disable|enable`. CLI: `dq job list|run <kind>|retry <id>`, `dq tick run <name>`, `dq queue pause|resume|redrive <queue>`.

### 8.3 Alarms (documented from F27 12.4; thresholds copied) and job proposals

| # | Alarm | Threshold | Sev | Source |
|---|---|---|---|---|
| 14 | `AnyDlqNonEmpty` | any DLQ (22 + scheduler) >= 1 | crit | F27 |
| 15 | `QueueAgeHigh` | events > 300 s (rules 120 s, notify-email 600 s); jobs > 1800 s; 5 min | warn | F27 |
| 16 | `WorkerErrors` | >= 10 in 5 min | crit | F27 |
| 17 | `JobsDurationNearLimit` | worker-jobs Duration > 810 s | warn | F27 |
| 18 | `OutboxLagWarn/Crit` | > 120 s / > 600 s | warn / crit | F27 |
| 19 | `SchedulerHeartbeatMissing` | `TickHeartbeat` < 1 for 5 of 5 | crit | F27 |
| 20 | `SchedulerTargetErrors` | >= 3 in 10 min or DLQ | warn | F27 |
| 21 | `AuditAnchorStale` | > 5400 s | crit | F27 |
| - | `sla-tick-lag` | oldest due SLA > 2 min | P1 | ci-cd |
| - | `scheduler-missed` | no tick 5 min | P1 | ci-cd |
| 29 | `SyntheticFailing` | `SyntheticOk` < 1 for 3 of 5 | crit | F27 |
| J1 | `JobFailureRate` **(proposal)** | per kind failed/started > 10 % over 1 h, min 20 runs | warn | proposal |
| J2 | `TickHeartbeatPerTick` **(proposal)** | each tick name: no success in 3 x cadence (F17 already states "tick-* lag > 3 intervals") | warn | proposal + F17 |
| J3 | `JobStuckRunning` **(proposal)** | `jobs.state='running' AND heartbeat_at < now()-10 min` count > 0 | warn | proposal |
| J4 | `ConcurrencySaturation` **(proposal)** | `worker-jobs` ConcurrentExecutions = 5 for 10 min while jobs queue age > 5 min | warn | proposal |
| J5 | `DailyJobMissed` **(proposal)** | no `daily_job_runs` row for `system.daily` kinds by 06:00 UTC | crit | proposal |
| J6 | `PurgeVolumeAnomaly` **(proposal)** | `purge_runs` deleted rows > 10x trailing 7-day median | crit | proposal |
| J7 | `RetryStorm` **(proposal)** | SQS `NumberOfMessagesReceived` / `Sent` > 3 for 15 min | warn | proposal |
| J8 | `LegalHoldPurgeBlocked` **(proposal)** | purge job ends `legal_hold` (info, once per day) | info | proposal |

### 8.4 Kill switches (documented) and proposed generic switches

| Switch | Stops | Source |
|---|---|---|
| `rules.engine.enabled`, `rules.schedules.enabled`, `rules.delays.enabled`, `rules.incoming_webhooks.enabled` | rule consumer / schedule tick / delays / webhook-in | F18 |
| `sla_engine` (instance and per workspace) | SLA tick skips, hook no-ops; re-enable runs `sla.reconcile` | F15 |
| `planning.tick.enabled` (instance), `cycles.enabled` (team), `f11.release_announce` | cycle auto create/complete, announcements | F11 |
| `f16.email_outbound`, `f16.email_inbound`, `f16.imap`, `f16.csat`, `f16.round_robin`, `f16.queue` | mail send holds as `queued`, IMAP poll, CSAT | F16 |
| `dashboards.reports_enabled`, `analytics.live_fallback_enabled`, `bi.enabled`, `dashboards.enabled` | `dashboard.report` scheduling, live fallback | F23 |
| `kb.public_site`, `kb.enabled`, `kb.deflection` | public render/origin, deflection | F13 |
| `translation.enabled`, `translation.kb_drafts`, `translation.auto_mode` | translation endpoints and `translate.batch` | F24 |
| `notify.digest_enabled`, `notify.push_enabled`, `notify.chat_enabled` | digest tick, push, chat sends | F17 |
| `rt.push_enabled`, `rt.sse_enabled`, `rt.mode` | realtime push | F17/F27 |
| `docs.collab.enabled`, instance `collab=off` | collab rooms and `doc.sweep_rooms` | F12 |
| `f21.sync_two_way`, per-connector `paused` | sync push | 06 28.10 |
| `outbox_relay_state.paused` | relay | 06 9.3 |
| SSM `/draqen/<env>/maintenance=true` | API 503, workers pause ESMs, scheduler disabled | ci-cd |
| SSM `/draqen/<env>/backfill/<name>/enabled` | one backfill | ci-cd |
| Disable EventBridge schedule `tick-*` / SQS ESM | emergency only | F27 |
| **Proposal** `jobs.kind.<kind>.enabled`, `jobs.queue.<queue>.paused`, `jobs.tick.<tick>.enabled` in `instance_config` (cached 30 s), checked by `jobs.Run` and `scheduler.Handle` | any single kind, queue or tick without deploy | proposal |

Banned workspaces and `legal_hold` act as automatic per-workspace kill switches for destructive jobs.

---

## 9. Cost and scale

### 9.1 Assumptions (all estimates, unverified; replace after the first staging month)

200-user case = 1 workspace, 120 daily actives, 22 working days, 500 new issues per week, about 6 000 mutations/day (F27 15 base). 10k-user case = 50 workspaces of 200 users, same per-user behaviour (x50 event traffic, x50 per-workspace daily jobs, instance-wide jobs unchanged). Event routing averages 3 topics per event; about 1.6 events per mutation.

### 9.2 Invocations per day

| Source | 200 users | 10 000 users | How computed |
|---|---|---|---|
| `scheduler` Lambda (6 recurring schedules + 2 daily) | **1 994** (+1 weekly) | 1 994 | 1440 + 288 + 144 + 96 + 24 + 2; independent of users |
| Tick executions inside those | ~14 800 | ~14 800 + per-workspace local-hour fan-out | 9-10 ticks x 1440 + 5 x 288 + hourly/daily |
| Mostly-empty claim queries | ~14 800 | same | one indexed query per tick; scale only when rows are due |
| Outbox events | ~10 000 | ~500 000 | mutations x 1.6 |
| Queue messages | ~30 000 | ~1 500 000 | events x 3 topics |
| `worker-events` invocations | ~20 000 (batch ~1.5) | ~250 000 (batch ~6; analytics/index/rollups/views use 10 s windows) | messages / effective batch |
| Maintenance jobs on `jobs-maintenance` | ~250 | ~1 500 | ~140 instance-wide + ~25 per workspace-day (daily kinds) |
| Bulk, import, export, report jobs | ~5 | ~250 | about 1 per workspace per week at 200 users scaled; imports are one-off |
| `worker-jobs` invocations | ~300 | ~2 000 | chunks of long jobs multiply this on demand |
| Outbound email sends | ~700 | ~35 000 | 20 000/month at 200 users (F27) |
| Webhook deliveries | ~1 000 | ~50 000 | assumes 5 hooks |
| Lambda total | ~25 000/day (0.75 M/mo; F27 counts ~3 M "other" requests/mo including API-side) | ~290 000/day (~8.7 M/mo) | sum |
| SQS requests | ~100 000/day (F27: 3 M/mo) | ~5 M/day | 3 per message plus idle polling |
| EventBridge Scheduler invocations | ~60 000/mo (F27 counts 0.45 M when each tick is billed separately) | same | both far under the 14 M free tier |

### 9.3 Cost impact and limits that bite first

| Item | 200 users | 10 000 users |
|---|---|---|
| Scheduler + ticks | $0 (free tier); but a 1-minute DB wake-up means Neon scale-to-zero never sleeps | $0 |
| `worker-events` Lambda (512 MB arm64, ~150 ms) | ~$0.3 / month | ~$12 / month |
| `worker-jobs` (1536 MB, avg 20 s long jobs) | < $1 / month | ~$10-25 / month |
| SQS | ~$1 / month (F27) | ~$20 / month |
| Email (SES, $0.10 per 1 000) | ~$2 | ~$100 |
| First binding constraint | none | `worker-jobs` reserved concurrency 5 (imports, exports, purges queue behind each other); `worker-events` 42 shared; ESM caps (rules 5, notify-email 3 = SES rate); DB connection budget about 225 (F27 10.3); `outbox` relay (100 rows per claim, one relay leader); `tick-sla` 10k timers per run (20 loops of 500) |
| Mitigations | none needed | raise `worker-jobs` reserved concurrency and split `jobs-maintenance` onto its own function; shard relay by workspace hash; RDS Proxy (+$22); move `analytics.rollup` to a dedicated queue; per-workspace fairness cap on `jobs-bulk`; stagger tz-local daily jobs by hash offset within the hour |

The scale numbers are planning estimates, not measurements; no doc contains a load test of 50 workspaces; recommend one before 1k users.

---

## 10. Inventory summary

Counts of registry-defined kinds per owner (06 24.2 plus F-doc rows, aliases excluded), plus in-process tasks and gap kinds: see section 4 tables. Totals are generated by counting backticked first-column kinds: **241** rows (235 plus the six `archive.*` kinds of 4.9a), of which gap kinds not yet in the registry: **7**.

---

## 11. Gaps and inconsistencies: all resolved (Nov 18)

Where: 06 = `data-model/06-automation-integrations-platform.md` (28.13 unless stated), F27 = `features/F27-infra-deploy-observability.md`, Z2 = `catalogs/addenda/Z2-events.md`. Kinds with "alias" stay accepted spellings.

### 11.1 Jobs missing from the registry
| # | Status | How it was resolved |
|---|---|---|
| G1 | resolved | registered `system.republish_jobs` (alias `platform.republish_jobs`, tick `tick-jobs`, 1 min) and `system.purge_jobs` (alias `platform.purge_jobs`, hourly `:02`); owner 06 platform, implemented by F00 (06 28.13.1) |
| G1b | resolved | five `platform.*` spellings added as aliases of the existing `system.*` / `ratelimit.*` kinds (06 28.13.1) |
| G2 | resolved | registered `identity.saml_cert_rotate`, `identity.saml_cert_expiry_check`, `identity.saml_metadata_refresh` (owner 01, implemented by F01, daily class W). `secrets.refresh_idp_metadata` is an alias of `identity.saml_metadata_refresh`: one handler, no duplicate |
| G3 | resolved | registered `issues.reassign_open` (owner 02, queue `jobs-bulk`, `event_kind bulk_batch`, idempotent per offboarding) |
| G4 | resolved | registered `views.reseed_system` (owner 04, `jobs-bulk`, `event_kind bulk_batch`) |
| G5 | resolved | aliases `issues.reconcile_counters`, `sla.recompute` (span name), `search_reindex` (event kind) added (06 28.13.1) |
| G6 | resolved | `tick-jobs` is in the F27 `tick-1m` row (steps `system.republish_jobs`, `system.dispatch_due`); `tick-synthetic` is in `tick-5m` and registered as kind `system.synthetic_probe`; it is a platform probe, so it stays out of `events.md` section 6. F27 text now says eight schedules (it said six) |

### 11.2 Timers without an owner or slot
| # | Status | How it was resolved |
|---|---|---|
| G7a | resolved | fan-out design (06 28.13.4): **8 EventBridge schedules** (unchanged count) plus the tick `tick-jobs` that dispatches every other timed kind from the new due table `job_schedules` (`next_run_at`, 06 9.8a). Slots: 1-minute inline kinds (`kb.stats_flush`, `desk.template_usage_fold`, `presence.sweep`, `doc.sweep_rooms`, `email.sweep_retries`, `csat.send` in `tick-expiry-content`), 5-minute `rules.reap_stuck_runs` (`:02`) and `git.poll_checks` (`:03`), `domain.verify_poll` in `tick-integrations-health`, 10-minute `rules.purge_chain_visits` (`:03`), 15-minute `chat.audience_sweep` (`:07`) |
| G7b | resolved | 20 hourly kinds get minute offsets `:02` to `:58`, 3 minutes apart (06 28.13.3 B) |
| G7c | resolved | daily kinds: class I fixed UTC slots 02:44-04:27 (last slot before the RDS backup window 04:30), class W per-workspace local hour 02:00 plus a hash offset of 0-49 min; documented local times are kept (`planning.auto_health` 02:00, `sla.reconcile` 02:30, `planning.snapshot_nightly` midnight); `customer.counters_reconcile` moved from 04:30 to 04:15 |
| G7d | resolved | per-record long timers become due rows too: `integrations.refresh_token` and `integrations.expire_prev_secret` use `integrations.next_check_at` / the previous-secret expiry column swept hourly (`:58`) and by `tick-integrations-health`; `customer.merge_finalize` runs from `tick-expiry-content` (`customer_merges.undo_until`, 05); `customer.domain_verify` and `email.domain_verify` use `next_check_at` in `tick-integrations-health`; SQS delay stays capped at 15 min and is never used for these |
| G7e | resolved | one named purge job per retention key (06 28.13.2): 15 new kinds (`rules.purge_delays`, `webhooks.purge_deliveries`, `webhooks.purge_receipts`, `notifications.purge_reminders`, `notifications.purge_digests`, `usage.purge_counters`, `apikeys.purge_usage`, `audit.purge_verifications`, `integrations.purge_receipts`, `sync.purge_log`, `chat.purge_posts`, `dashboard.purge_runs`, `dashboard.purge_report_files`, `kb.purge_feedback`, `email.purge_raw`) plus `system.purge_job_markers` for the new key `daily_job_runs`. Each has `retention_key`, supports a dry run, writes `purge_runs`, and fails visibly with `job.failed` |
| G7f | resolved | monthly and 90-day kinds are rows with a far `next_run_at` in `job_schedules` (cadence `monthly` / daily check); no monthly EventBridge schedule |

### 11.3 Conflicts, one value each
| # | Status | Ruling (winner) |
|---|---|---|
| G8 | resolved | enum is `1m,5m,10m,15m,hourly,daily,nightly,weekly,monthly` (`10m` added); 2 min -> `5m`, 60 s and 30 s -> `1m` (06 9.8, 28.13.3) |
| G9 | resolved | `identity.expire_assignments` 1 min and `identity.expire_shares` 1 min (events.md 6 wins over F02 5 / 15 min); `auth.gc_sessions` hourly (06 wins over F01 daily); `auth.purge_tokens` hourly (F01 wins: key grace must end within an hour); `issuecontent.strip_stale_anchors` hourly (F05 wins); `files.reap_orphans` hourly only (removed from `tick-daily-0330`); `planning.snapshot_nightly` = class W local midnight; `tick-cycles` runs in the `scheduler` Lambda (events.md 6 and F27 win over F11); SLA is `1m` on AWS, the container ticker may use 30 s; `customer.counters_reconcile` 04:15 (F27 backup window wins) |
| G10 | resolved | queue topology: `events.md` 5.1/5.2 and F27 6.4 win; `ci-cd.md` stack table rewritten to 22 queues (+1 with `siemSink`), visibility = max(spec, function timeout) (960 s for jobs), `worker-jobs` 1536 MB default (3008 MB cap by config), 8 schedules |
| G11 | resolved | Jobs page and API (F27 4.3), permissions = existing `instance.health.read` (view) and `instance.settings.manage` (act), nine audit events in Z2, `dq job run|list|retry|cancel`, `dq tick run`, `dq queue pause|resume|redrive` (contract in F27 4.3), kill-switch keys `jobs.kind.<kind>.enabled`, `jobs.queue.<queue>.paused`, `jobs.tick.<tick>.enabled`; work units I36-I40 (F27 16) |
| G12 | resolved | nothing new needed: the missing `job.started.job.kind` values are already registered by addenda `F06-events` (`workflow_rebind`, `field_recompute`, `field_index_build`), `04-events`/`06-events` (`release_announce`), `F23-events` (`analytics_rebuild`), `06-events` (`retention_cleanup`) and `Z1-events` (`licence_lifecycle`); `audit.verified` is the event of `system.audit_verify` |
| G13 | resolved | **5 attempts everywhere** (events.md and F27 win): all `jobs-*` queues `maxReceiveCount` 5, event queues 5 (rules, publish, push 3); `jobs.max_attempts` default 8 -> 5; backoff 30 s doubling, cap 1 h; kinds may lower (`refresh_token` 4; `expire_prev_secret`, `expiry_warn` 3) but never raise; ticks retry 2 times (F27 6.4, 06 28.13.5) |
| G14 | resolved | `planning.cycles_tick` is a scheduler tick, not a `jobs-maintenance` message; `jobs-interactive` does not exist (priority 2 on `jobs-bulk`), the stale F06 8.9 wording loses to the 06 ruling |
| G15 | resolved | `jobs-reports` is one of the 7 ESMs of `worker-jobs`; PNG/PDF go to the `reports-renderer` container Lambda (F27 I32); with `reportsRenderer: off` the handler renders CSV only and PNG/PDF runs end `report_run.failed reason=renderer_off` |
| G16 | resolved | `tick-expiry` split into `tick-expiry-security` and `tick-expiry-content`, 10 s budget each, run concurrently, separate heartbeats in `job_schedules`; `events.md` 6 keeps `tick-expiry` as the umbrella name |

### 11.4 Alarms added (F27 12.4, numbers 33-40)
`JobKindsFailing`, `TicksLagging`, `JobsStuckRunning`, `WorkerJobsSaturated`, `DailyJobsMissing`, `PurgeVolumeAnomaly`, `RetryStorm`, `LegalHoldPurgeBlocked` (the old proposals J1-J8). They read gauges computed once a minute by `system.health` (unit I40), so there is no alarm per kind or per queue (about $0.8 per month). ci-cd.md gained `tick-lagging`, `jobs-failing`, `jobs-stuck`, `daily-job-missed`.

### 11.5 Still open (not gaps in this record)
Implementations of the 7 missing kinds and the 15 purge kinds belong to the units of F00, F01, F02, F07 and the owners of each retention key (requested in F27 2.3); the scale numbers of section 9 remain estimates until a load test with 50 workspaces exists.

### 11.6 `reassign_user` column list (Nov 20, batch 14, D-DB-3 b)
The job `identity.merge_members` (`reassign_user(workspace_id, from, to)`, resumable, batches of 5,000 rows) rewrites these actor columns after the one-scheme rename (human-only `<verb>_by_id`; polymorphic pairs `<verb>_by_type` + `<verb>_by_id` only when the type is `user`; `comments.author_id` and the other role columns stay as listed in each domain's R21 section; `audit_log` and `issue_events` are never rewritten). Old to new names: `ACTOR-COLUMN-RENAME.md` in `db/`. Columns: `access_requests`: decided_by_id; `access_review_items`: decided_by_id; `api_keys`: revoked_by_id, created_by_id; `app_users`: created_by_id; `archive_tombstones`: requested_by_id; `attachments`: created_by_id; `audit_verifications`: requested_by_id; `automation_detections`: reviewed_by_id; `bi_credentials`: created_by_id, revoked_by_id; `blueprint_versions`: created_by_id; `checklist_items`: done_by_id; `comments`: author_id, resolved_by_id, deleted_by_id; `config_drafts`: created_by_id, updated_by_id; `config_versions`: published_by_id; `control.fleet_migration_runs`: started_by_id; `control.tenant_limits`: updated_by_id; `control.tenant_moves`: requested_by_id, approved_by_id; `csat_responses`: answered_by_id; `custom_field_defs`: created_by_id; `customer_domains`: verified_by_id; `customer_merges`: performed_by_id, undone_by_id; `customer_notes`: author_id; `customer_projects`: linked_by_id; `customer_request_issues`: linked_by_id; `customer_requests`: created_by_id; `cycle_completions`: completed_by_id, undone_by_id; `cycles`: created_by_id; `dashboard_schedules`: created_by_id; `dashboard_shares`: created_by_id; `dashboards`: created_by_id; `doc_edit_requests`: resolved_by_id; `doc_snapshots`: created_by_id; `document_comments`: author_id, resolved_by_id, created_by_id; `document_templates`: created_by_id; `documents`: last_edited_by_id, created_by_id; `domain_join_rules`: verified_by_id, created_by_id; `elevations`: approved_by_id; `email_messages`: created_by_id, marked_by_id; `email_suppressions`: created_by_id; `export_allowed_recipients`: created_by_id; `export_jobs`: requested_by_id; `feature_flags`: updated_by_id; `field_change_jobs`: requested_by_id; `files`: uploaded_by_id, marked_by_id; `import_bypass_grants`: granted_by_id, revoked_by_id, created_by_id; `import_jobs`: started_by_id, rollback_requested_by_id; `import_mapping_presets`: created_by_id; `import_placeholder_users`: claimed_by_id; `instance_admins`: granted_by_id; `instance_config`: updated_by_id; `instance_operator_scopes`: granted_by_id; `integrations`: connected_by_id; `invitations`: invited_by_id, accepted_by_id; `issue_assignees`: added_by_id; `issue_labels`: created_by_id; `issue_merges`: merged_by_id; `issue_relations`: created_by_id; `issue_shares`: created_by_id, revoked_by_id; `issue_versions`: added_by_id; `issues`: created_by_id, triaged_by_id, archived_by_id, deleted_by_id; `jobs`: requested_by_id; `kb_article_versions`: author_id; `kb_articles`: created_by_id; `licenses`: installed_by_id; `managed_secret_versions`: created_by_id; `mcp_settings`: updated_by_id; `member_capacity`: set_by_id; `milestones`: created_by_id; `notification_prefs`: set_by_id; `notifications`: marked_by_id; `oauth_apps`: approved_by_id, created_by_id; `organization_grants`: granted_by_id, revoked_by_id; `project_dependencies`: created_by_id; `project_members`: added_by_id; `project_resources`: created_by_id; `project_templates`: created_by_id; `project_updates`: author_id, created_by_id; `projects`: created_by_id; `purge_runs`: requested_by_id; `releases`: published_by_id, created_by_id; `repo_review_settings`: ai_allowed_by_id; `retention_policies`: updated_by_id; `review_guides`: requested_by_id; `role_assignments`: granted_by_id, revoked_by_id; `role_permissions`: created_by_id; `rules`: managed_by_id; `saml_certificates`: created_by_id; `saved_view_shares`: created_by_id; `saved_view_versions`: changed_by_id; `saved_views`: created_by_id; `security_default_rules`: created_by_id; `security_level_members`: added_by_id; `security_level_owners`: created_by_id; `security_levels`: created_by_id; `settings`: locked_by_id, updated_by_id; `share_links`: revoked_by_id, created_by_id; `sla_policy_versions`: created_by_id; `status_deletion_plans`: requested_by_id; `support_access_grants`: requested_by_id, consent_by_id, cosigned_by_id, revoked_by_id; `sync_conflicts`: resolved_by_id; `sync_connectors`: paused_by_id; `team_key_aliases`: retired_by_id; `team_members`: added_by_id; `teams`: created_by_id; `terminology`: updated_by_id; `trial_abuse_signals`: reviewed_by_id; `ui_string_overrides`: created_by_id; `user_sessions`: revoked_by_id; `versions`: created_by_id; `voucher_redemptions`: redeemed_by_id; `vouchers`: created_by_id; `webhooks`: include_internal_enabled_by_id, include_restricted_enabled_by_id; `workflows`: created_by_id; `workspace_account_state`: granted_by_id, revoked_by_id; `workspace_addons`: enabled_by_id, disabled_by_id; `workspace_blueprint_applications`: applied_by_id; `workspace_discounts`: created_by_id; `workspace_entitlement_overrides`: created_by_id; `workspace_members`: invited_by_id, suspended_by_id, removed_by_id; `workspace_plans`: updated_by_id; `workspaces`: created_by_id.

---

## 12. How to test and run a job locally (today)

`dq dev` starts Postgres, MinIO, Mailpit, `cmd/server`, `cmd/worker` roles `events+jobs` and the in-process ticker (`QUEUE_MODE=postgres`). `dq up` runs Floci with real EventBridge Scheduler and SQS. testkit offers a fake clock, in-memory queue and `testdb`. There is **no** `dq job run <kind>` command in F00 8.13; the proposal is `dq job run <kind> [--workspace ID] [--payload @file] [--dry-run] [--as-tick --due RFC3339]`, which inserts a `jobs` row and runs the registered handler in-process (container mode) or invokes the queue (Floci/AWS).
