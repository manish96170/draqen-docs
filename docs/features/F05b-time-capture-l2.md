# F05b Time capture (layer L2 of time tracking): timers, sessions, idle handling, recovery, correction

Status: draft (written Dec 7 2026 from owner answers B44-17 and B50-5; docs only, nothing built; **outside the first release**, first of the new time layers)
Phase: 3     Priority: P3     Stream: S5 / U3
Depends on: F05 (L1 worklogs: slice b, RULE-50 to RULE-53, `worklogs`, `issue_stats`), F26 (sync store, offline queue), F17 (notifications), F23 (time widgets read worklogs)     Blocks: F32 (timesheets may use timer origin), F33

Owner decision B44-17: L2 **extends F05**; this addendum is that extension, written as a separate file in the style of `F06b` so that F05 keeps its section numbers. It does not change any L1 rule. Hand-over source: `review/stage1/DECISION-REGISTER.md` CAP-TT-4, Q-TT-5, Q-TT-10.

## 1. Goal and scope
- Start and stop a timer on an issue; the stopped timer becomes one L1 worklog through the **same write path** as manual entry (no second path).
- Several timers may run at once (B50-5, Q-TT-5).
- Idle detection is on the **client** with a **server timeout** (B50-5).
- An overnight session uses the **workspace timezone at its start** (B50-5).
- Timer history and correction; recovery after crash, offline and lost heartbeat.
- Q-TT-10 (as owner-answered): the **worklog export** and a **worklog audit view** belong to L2 (section 9); initiative and ancestor rollups come after launch.
Out of scope: timesheets and approvals (F32), rates and cost (F33), leave and capacity (F34), browser extension, desktop and mobile native timers and payroll (outside the five layers, B50-5 Q-TT-12), SLA clocks (F15: unrelated "timers").

As-built check (Dec 7 2026): nothing of L1 or L2 is built on `draqen-api` main (no worklog package); this document only extends the F05 and `data-model/02` text.

## 2. Dependencies
Consumed: `worklog.Create` service function of F05 (RULE-50: seconds 1 to 604,800; `started_at` at most one day in the future; billable default; remaining mode), atoms `worklog.create`, `worklog.edit`, `worklog.delete`, `worklog.read`; settings `time_tracking.*`; the sync store and offline queue (F26); the clock port.
Provided: `timer.Service` (Go) and the `/v1/me/timers` endpoints (section 5).
```go
package timer
type State string // "running" | "paused" | "stale" | "stopped" | "discarded" | "expired"
type Service interface {
    Start(ctx context.Context, a authz.Actor, r StartReq) (Timer, error)
    Pause(ctx context.Context, a authz.Actor, id uuid.UUID) (Timer, error)
    Resume(ctx context.Context, a authz.Actor, id uuid.UUID) (Timer, error)
    Heartbeat(ctx context.Context, a authz.Actor, id uuid.UUID, h Heartbeat) (Timer, error)
    Stop(ctx context.Context, a authz.Actor, id uuid.UUID, r StopReq) (Timer, worklog.Worklog, error) // creates the worklog in the same transaction
    Discard(ctx context.Context, a authz.Actor, id uuid.UUID) error
    List(ctx context.Context, a authz.Actor, f ListFilter) ([]Timer, error)
}
```

## 3. Data (requests to `data-model/02`; a new table owned by F05)
`worklog_timers` (tier GA, tenant table with the standard columns and RLS like every tenant table):
| Column | Type | Notes |
|---|---|---|
| id, workspace_id | uuid | PK, tenant |
| user_id | uuid | composite FK `workspace_members` |
| issue_id | uuid | composite FK `issues` |
| state | text | check in the six states above |
| started_at | timestamptz | instant the timer first started |
| started_on | date | day of `started_at` in the **workspace timezone** (B50-5) |
| paused_total_s | int | seconds paused so far |
| paused_at | timestamptz null | set while paused |
| last_heartbeat_at | timestamptz | server time of the last heartbeat |
| idle_discard_s | int | idle seconds the user chose to discard (0 default) |
| description | text null | carried to the worklog |
| is_billable | boolean null | null = use the default at stop |
| worklog_id | uuid null | set when stopped |
| client_id | text | device or tab id (diagnostics, recovery) |
| version, created_at, updated_at | | optimistic concurrency |
Indexes: `(workspace_id, user_id, state)` for the active list; `(workspace_id, user_id, started_at DESC)` for history; partial `(last_heartbeat_at) WHERE state IN ('running')` for the staleness job.
Request to `worklogs`: nullable `timer_id uuid` (set by L2 so the history can show "from timer"), and `origin_source = 'timer'` or `'timer_auto'` (existing columns `origin`, `origin_source`; the `origin` value stays `native`).
Settings (request to `data-model/03` 3.29): `time_tracking.timers_enabled` (b, true), `time_tracking.max_running_timers` (i 1..10, default 5), `time_tracking.idle_minutes` (i 0..120, default 10, 0 = off), `time_tracking.timer_stale_minutes` (i 5..120, default 15), `time_tracking.timer_expire_hours` (i 1..72, default 16). Entitlement: the existing `time_tracking` (a separate key is a plan decision, PD-TIME-2, D-F05b-2).
Retention: stopped and discarded timer rows are deleted 90 days after the end; the worklog and `issue_events` keep the history.

## 4. States and rules
1. **Start** needs `issue.read` on the issue and `worklog.create` on it (so a timer cannot target an issue the user could not log time on). Over `max_running_timers` running or paused timers: `timer.too_many` (409). Starting a second timer does not pause the first (B50-5: several at once); the UI asks "Pause the other timer?" and remembers the answer per user.
2. **Elapsed seconds** = `now - started_at - paused_total_s (- current pause) - idle_discard_s`, computed on the server at stop; the client shows a ticking display from a monotonic clock plus the server offset and never reports elapsed time itself.
3. **Heartbeat** every 60 s from the open client (`POST .../heartbeat {idle_since?}`). A running timer without a heartbeat for `timer_stale_minutes` becomes `stale` (job every minute). Stale timers keep their `last_heartbeat_at`.
4. **Idle (client).** After `idle_minutes` without input or visibility, the client records `idle_since` and, on return, offers: **Keep** the idle time; **Discard idle time and continue** (adds `now - idle_since` to `idle_discard_s`); **Discard idle time and stop** (stops with `ended_at = idle_since`). The server enforces only bounds: `idle_discard_s` cannot exceed the elapsed time and a client cannot discard more than `now - last_heartbeat_at + 60 s` unless the timer is stale.
5. **Server timeout.** A stale timer is auto-stopped after `timer_expire_hours` since its last heartbeat: the worklog uses `last_heartbeat_at` as the end (never now), `origin_source = 'timer_auto'`, description gets the suffix "(auto-stopped)", the user is notified (F17 `timer.expired`), and the row state is `expired`. A user who returns earlier sees the **recovery prompt**: stop at last seen, stop now (only if the gap is under 12 h), or discard.
6. **Stop** creates exactly one worklog with `started_at = timer.started_at`, `seconds = elapsed` (rounded down to whole seconds; minimum 1 s; below 60 s the UI asks to confirm), `started_on` from the **workspace timezone** at start (B50-5). This differs from the L1 rule (RULE-50: day bucket in the user's timezone for manual entries); both rules stand and the difference is flagged to the owner (D-F05b-1). A session that crosses midnight is **one** worklog on its start day (no split). More than 604,800 s: stop is refused with `timer.too_long` and the user can edit the end.
7. **Pause and resume** add to `paused_total_s`; a paused timer is never stale.
8. **Overlap.** Parallel timers produce overlapping worklogs and a person's daily total can exceed 24 hours. L2 does not reject this; it warns at stop when the user's total for the day exceeds 24 h (`timer.overlap_warning`, informational) and F32 validates at submission.
9. **Correction.** A stopped timer is corrected by editing its worklog (L1 `worklog.edit`: seconds, started_at, description, billable); the timer row keeps the original values for audit. Deleting the worklog does not resurrect the timer.
10. **Permissions on others' timers.** Only the owner starts, pauses and stops a timer. `timer.manage` (admin, team lead) can stop-and-discard another user's timer when the user lost access or left; it never creates a worklog for someone else.
11. **Issue becomes unreadable** (security level change, move to a private team): the timer stays; stop fails with 403 until access returns; the owner can discard it; the issue is shown as "Restricted issue".
12. **Locked periods** (F32): stop is refused with `timesheet.period_locked` when the start day is in a locked period; the user can discard or move the end. Until F32 ships the check is a no-op.
13. **Deleted issue**: running timers on it are discarded by the issue-delete transaction (event `timer.discarded`, reason `issue_deleted`).
14. **Concurrency**: all timer writes use `version` (409 `timer.conflict` on mismatch); two devices stopping the same timer: the first wins, the second gets `timer.already_stopped` with the worklog id.
15. **Offline.** Start, pause, resume and stop are queued with client timestamps; on sync the server clamps a future `started_at` to now and rejects starts older than 7 days (`timer.too_old`); a queued stop that arrives after auto-expiry returns `timer.expired` with the expiry worklog id, so nothing is double-counted. Timers started offline show a "not synced" badge.

## 5. API contract (extension names per B48-1)
| Method and path | Atom | Purpose |
|---|---|---|
| `POST /v1/me/timers` | `timer.use` + `worklog.create` | start `{issue_id, started_at?, description?, is_billable?}` |
| `GET /v1/me/timers?state=&limit=` | `timer.use` | active timers (default) or history (30 days) |
| `POST /v1/me/timers/{id}/pause` and `/resume` | `timer.use` | |
| `POST /v1/me/timers/{id}/heartbeat` | `timer.use` | `{idle_since?}`, returns server time and timer |
| `POST /v1/me/timers/{id}/stop` | `timer.use` + `worklog.create` | `{description?, is_billable?, ended_at?, discard_idle_s?, remaining_estimate_after_s?}` returns timer and worklog |
| `DELETE /v1/me/timers/{id}` | `timer.use` | discard |
| `POST /v1/timers/{id}/discard` | `timer.manage` | admin discard of another user's timer |
| `GET /v1/me/worklogs/export.csv` | `worklog.read` (own) | export own worklogs (section 9) |
Request and response schemas follow the `Timer` shape of section 3; errors: `timer.too_many`, `timer.too_long`, `timer.too_old`, `timer.conflict`, `timer.already_stopped`, `timer.expired`, `timesheet.period_locked`, `validation_failed`, `forbidden`. Idempotency: `Idempotency-Key` on start and stop. Cost: 1 per call (heartbeat 0.2, rate-limited to 2 per minute per timer). A full OpenAPI fragment goes into `contract/issue-detail.yaml` when the units are written (the F05 fragment file).

## 6. Events and permissions
Events (catalogue addendum to be added with the units): `timer.started`, `timer.stopped` (carries `worklog_id`), `timer.discarded`, `timer.expired`. Not webhook topics in v1; `worklog.created` still fires on stop (existing event), with `origin_source`.
Atoms proposed (new, to `catalogs/addenda/F05b-permissions.md` when the owner confirms): `timer.use` (own timers; all internal member types that have `worklog.create`), `timer.manage` (Owner, Admin, team leads). No customer or guest access. Audit: none for own timers (the worklog is audited), `log` for `timer.manage`.

## 7. UI design
Folder `src/features/timers/`. Components: `TimerButton` (issue header and detail: Start, Pause, Stop, elapsed), `ActiveTimersBar` (top bar chip; list of running timers with elapsed, jump to issue, stop all), `IdlePrompt`, `RecoveryPrompt`, `StopDialog` (description, billable, remaining estimate when `remaining_mode = manual`, preview of the worklog), `TimerHistory` (page "My time", 30 days, correction link opens the worklog editor), `TimerSettingsPanel` (admin).
States: idle, running, paused, stale (amber), syncing, offline (badge), error, forbidden (button absent), entitlement missing (upgrade card), disabled by setting. Keyboard: `W` (L1: log time) stays; the timer toggle shortcut is **not assigned** here (D-F05b-3: needs a free key in `08-keyboard-shortcuts.md`; start via command menu "Start timer" meanwhile). Accessibility: the elapsed display is not a live region (it would chatter); state changes are announced politely; the idle prompt traps focus and is dismissible only by choosing an option. Shadow DOM: dialogs use the shared portal root.
**Mobile and tablet:** a persistent bottom chip shows the first running timer and a count; tapping opens a sheet with all timers; no background timing guarantees on phones: the timer is a server-side start time, so a closed app does not lose time, and the stale rule covers a dead session.
i18n namespace `timer.*` (`timer.start`, `timer.idle.keep`, `timer.recover.stopAtLastSeen`, `timer.error.tooMany`, ...).

## 8. Backend design, performance, observability
Package `internal/timers/` (handlers under 80 lines each): `start.go`, `pause.go`, `heartbeat.go`, `stop.go` (calls `worklog.Create` in one transaction with the timer row update and the outbox events), `discard.go`, `list.go`, `jobs_stale.go` (every minute: mark stale; every 5 minutes: auto-stop expired; both idempotent and tenant-scoped through the scheduler), `jobs_purge.go` (daily). Heartbeat is a single-row update by primary key; at 10,000 concurrent running timers the load is about 170 writes per second (10,000 per 60 s), so heartbeats are batched on the client per tab and coalesced server-side per user (one UPDATE with `WHERE id = ANY($ids)`). Targets (to measure): heartbeat p95 under 40 ms; stop p95 under 120 ms; stale job under 2 s for 100,000 timers with the partial index. Metrics `timer_running`, `timer_started_total`, `timer_auto_stopped_total`, `timer_recovery_prompt_total`.

## 9. Worklog export and audit view (Q-TT-10 as answered)
- **Export:** `GET /v1/worklogs/export.csv?from&to&user_id&project_id&issue_id` (atom `worklog.read` with the scope the caller holds; own worklogs by default; billable and customer-visible columns only with the matching atoms); streams, at most 100,000 rows per request, then the F21 export job; columns: date, user, issue key, issue title (only if readable), project, hours (decimal, 2 places), seconds, billable, customer visible, description, origin, timer flag. Viewer's visibility predicate applies; restricted issues are excluded without a count.
- **Audit view:** the worklog tab of F05 gains "History" (create, edit, delete with before and after of seconds, started_at, billable, who) reading `issue_events` (`worklog.*`); admin page "Time audit" lists changes across the workspace with filters (`worklog.read` at workspace scope plus `audit.read`).
Initiative and ancestor rollups: **after launch** (owner B50-5); the F05 RULE-53 versus `data-model/02` 3.6b conflict is settled as "after launch" and F05 RULE-53 is read accordingly (an edit of RULE-53's text is a separate follow-up, flagged in the open points of the batch).

## 10. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F05-U38 | API: `worklog_timers` migration, `timer.Service`, start, pause, resume, stop, discard, list, one transaction with `worklog.Create` | api | after | `internal/timers/{service.go,start.go,pause.go,stop.go,discard.go,list.go}, db/migrations/issues/<ts>_worklog_timers.sql` | F05-U10, F05-U21 | rules 1 to 3, 6, 7, 10, 14; stop equals manual entry (same rollups); RLS and tenant tests | M | |
| F05-U39 | API: heartbeat, stale and expire jobs, recovery endpoints, purge, overlap warning, offline clamp rules | api | after | `internal/timers/{heartbeat.go,jobs_stale.go,jobs_purge.go,recovery.go}` | F05-U38, F00-U16 | rules 3, 5, 8, 15 with a fake clock; job idempotency; auto-stop at last heartbeat | M | |
| F05-U40 | UI: timer button, active timers bar, stop dialog, history page, mobile chip and sheet | ui | after | `src/features/timers/{TimerButton,ActiveTimersBar,StopDialog,TimerHistory}.tsx` | F05-U38, F26-U13 | all states; keyboard and screen reader; phone and tablet | M | |
| F05-U41 | UI: idle prompt, recovery prompt, offline queue and badges | ui | after | `src/features/timers/{IdlePrompt,RecoveryPrompt,offlineQueue}.tsx` | F05-U39 | rules 4, 5, 15 with a fake idle source; no double count after offline stop | M | |
| F05-U42 | Export CSV and worklog audit view | api+ui | after | `internal/worklogs/{export_csv.go,audit_view.go}, src/features/timers/TimeAudit.tsx` | F05-U10 | section 9; restricted fixtures; 100,000 row cap | S | |
Unit ids F05-U38 to U42 are free in the CSV on Dec 7 2026 (F05-U37 is the last).

## 11. Test plan
Unit: elapsed arithmetic, pause math, idle bounds, clamp rules, overnight day bucket in the workspace timezone (DST day included), state machine table. Contract: all endpoints incl. 403, 409, 422. Security: tenant isolation, IDOR on timer ids, `timer.manage` limits, restricted issue, `worklog.create` check at start and stop, export visibility. Performance: heartbeat batching, stale job, history list (targets above). Accessibility and i18n: prompts, pseudo-locale, RTL. E2E: start two timers, idle return, close tab and recover, offline stop, auto-expiry after a fake 16 h, correction through the worklog editor. Mobile: sheet and chip. Error cases: all codes of section 5.

## 12. Rollout
Flag `features.timers` (default off), setting `time_tracking.timers_enabled`, entitlement `time_tracking`. No backfill. Kill switch: flag; running timers are auto-stopped at last heartbeat when the flag turns off. Docs to update when built: F05 1.2 (L2 row), `08-keyboard-shortcuts.md`, `ui/issue-detail.md`.

## 13. DECISIONS-NEEDED
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F05b-1 | Timer worklogs use the workspace timezone for the day bucket (owner B50-5) while manual entries use the user's timezone (RULE-50) | both stand | a user in another timezone sees two bucket rules; align later if wanted |
| D-F05b-2 | Separate entitlement key for timers | existing `time_tracking` | plan matrix |
| D-F05b-3 | Shortcut for the timer toggle | none assigned | UI |
| D-F05b-4 | Split sessions that cross midnight into two worklogs | no | daily totals of overnight work |
| D-F05b-5 | `max_running_timers` default 5, stale 15 min, expire 16 h | as stated | tuning |

## 14. Definition of done
- [ ] F05-U38 to U42 built after owner confirmation and after the first release.
- [ ] Stop and manual entry produce identical rollups (test).
- [ ] No double count after crash, offline or expiry (model test).
- [ ] Mobile recovery and idle flows verified.
- [ ] Contract paste check done.
