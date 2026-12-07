# F32 Timesheets (layer L3 of time tracking): weekly periods, submission, approval, locking

Status: draft (written Dec 7 2026 from owner answers B44-17 and B50-5; docs only, nothing built; **outside the first release**, second of the new time layers)
Phase: 3     Priority: P3     Stream: S5 / U3
Depends on: F05 (L1 worklogs and bulk writers F05-U26), F05b (timers, optional), F02 (members, roles), F10 (project leads), F17 (notifications), F21 (imports), F22 (audit)     Blocks: F33 (billing uses approved time only)

Owner decision B44-17: L3 has its own feature document, the order is L2, L3, L4, L5, billing uses **approved time only**. B50-5 answers Q-TT-6 and Q-TT-7 (below). Hand-over: `review/stage1/DECISION-REGISTER.md` CAP-TT-5, Q-TT-6, Q-TT-7.

## 1. Goal and scope
- A member's time for a week becomes a **timesheet** that is submitted, approved or rejected, corrected and resubmitted; approved time is the only time L4 may price.
- Period locking and reopening; imports and bulk writers respect locks.
- Audit trail of every state change.
Decided (B50-5): **weekly periods are required**, daily and monthly are optional; the approver is the member's **manager or the project lead**; an **owner-role member** may reopen a locked period; locked periods **block manual edits and bulk writers**, **imports land in a pending state**.
Reading of "daily and monthly optional" (assistant, D-F32-1): only the **weekly** period has a workflow. Daily and monthly timesheet **views** are optional switches that show the same worklogs grouped by day or month, read-only, with the status of the weeks they cover. If the owner wants a separate monthly approval, it is a new period kind and a small extension of section 3.
Out of scope: timers (F05b), rates (F33), leave and capacity (F34), payroll export (outside the five layers).

As-built check (Dec 7 2026): no worklog or timesheet code exists on `draqen-api` main.

## 2. Dependencies
Consumed: `worklogs` (`user_id`, `started_on`, `seconds`, `is_billable`) and the L1 write functions; `workspace_members`; roles; project `lead_id` (F10); notification service; the import and bulk writer framework (F05-U26, F21).
Provided: `timesheet.Locks` interface, called by every writer of `worklogs`:
```go
package timesheet
// Covers reports whether a day of a user is inside a submitted, approved or locked period.
type Locks interface {
    Covers(ctx context.Context, tx pgx.Tx, workspace, user uuid.UUID, day civil.Date) (Cover, error)
}
type Cover struct { Locked bool; State string; PeriodStart civil.Date; Reason string } // reason: "submitted" | "approved" | "locked"
```
The worklog service calls `Covers` inside the write transaction (`SELECT ... FOR SHARE` on the period row) so a lock cannot appear between check and write.

## 3. Data (proposed new tables, owner F32; migration unit F32-U01)
| Table | Columns (all tenant tables with `workspace_id`, RLS like every table) |
|---|---|
| `timesheets` | id, user_id, period_start date (week start), period_end date, state (`open`, `submitted`, `approved`, `rejected`, `locked`), total_s int (snapshot at submission), entries_hash text (hash of the worklog ids and seconds at submission), submitted_at, decided_by_id null, decided_at null, decision_note text null, approver_ids uuid[] (resolved at submission), version. Unique `(workspace_id, user_id, period_start)` |
| `timesheet_events` | id, timesheet_id, kind (`submitted`, `approved`, `rejected`, `resubmitted`, `reopened`, `locked`, `unlocked`, `entries_changed`), actor_id, note, at; append-only |
| `time_period_locks` | id, period_start, period_end, scope (`workspace`), reason text, locked_by_id, locked_at, unlocked_at null; an administrative lock of all members for a date range (month close) |
| `worklog_import_pending` | id, import_job_id, user_id, started_on, payload jsonb (the worklog as the import produced it), reason (`period_locked`), created_at, resolved_at null, resolution (`applied`, `discarded`) |
Requests to other domains: `workspace_members.manager_id uuid null` (F02, composite FK, no cycles; set by admins and SCIM), setting `time_tracking.week_start` (e `mon`..`sun`, default `mon`, W), settings `timesheets.show_daily` (b, false), `timesheets.show_monthly` (b, false), `timesheets.enabled` (b, false), `timesheets.reminder_day` (e, default `fri`), entitlement `timesheets` (plan placement PD-TIME-2). Index: `timesheets (workspace_id, state, period_start)` for the approval inbox; `timesheets` PK-adjacent index `(workspace_id, approver…)` through a GIN on `approver_ids`.
Tier: GA (after the first release). A timesheet row is created lazily when a week gets its first worklog, or when the user opens it.

## 4. State machine and rules
States: `open` → `submitted` → `approved` (→ `locked` by the admin lock) or `rejected` → (edit) → `submitted` again. `reopen` moves `approved` or `locked` back to `open`.
1. **Submit** (own timesheet, weeks that have ended or the current week): checks that every worklog in the week has seconds in range, the daily total does not exceed 24 h (`timesheet.day_over_24h`), and the week has at least one entry (an empty week may be "submitted as no time", setting `timesheets.allow_empty`, default true). It stores `total_s` and `entries_hash`, resolves approvers, sets `submitted`.
2. **Approvers (D-F32-2).** At submission: the member's `manager_id` if set; otherwise the **leads of the projects that have entries in the week** (any one of them approves the whole sheet); otherwise users holding `timesheet.approve` at workspace scope. A user never approves their own sheet; if they are the only candidate, admins with workspace scope are used.
3. **Approve** needs `timesheet.approve` in scope of the approver set; sets `approved`, `decided_by_id`, `decided_at`. L4 reads this event (section 8).
4. **Reject** requires a note (1 to 2,000 chars); sets `rejected`; the member's own edits are allowed again; the audit event keeps the note.
5. **Resubmit** after changes: new `entries_hash`; event `resubmitted`; approvers resolved again.
6. **Locking effect on L1 and L2 (B50-5, Q-TT-7).** While a timesheet is `submitted`, `approved` or `locked`, or when the day lies in an administrative lock range, **creating, editing and deleting** a worklog on those days for that user is refused with `409 timesheet.period_locked` (with `period_start` and `state`). This covers manual entries, timers' stop (F05b), the bulk writers of F05-U26, sync from other tools and **rules actions** that create worklogs; each writer reports the failure per item. A `rejected` or `open` sheet is editable.
7. **Imports (B50-5).** An import that would write a worklog into a locked period writes it to `worklog_import_pending` instead (no failure of the whole job); the import summary counts pending items. A user with `timesheet.reopen` or an admin resolves each: **Apply** (only if the period is open, after a reopen), or **Discard**. Pending rows older than 90 days are purged with a notification.
8. **Reopen.** `timesheet.reopen` is held by the **Owner role only** by default (B50-5); it moves a locked or approved sheet to `open`, writes `reopened` with a mandatory note, notifies the member, and invalidates the L4 snapshot of that week (F33 section 5).
9. **Administrative lock** (`timesheet.lock`, Admin and Owner): locks a date range for all members (month close); no state change of individual sheets. Unlock is `timesheet.reopen`.
10. **Entries changed after submission.** Can only happen via an admin writer that bypasses locks (none exists); a nightly check compares `entries_hash`; a mismatch writes `entries_changed` and moves the sheet to `rejected` with the system note, so billing never prices unreviewed time.
11. **Optional views.** With `timesheets.show_daily` the sheet page shows a day tab per day with totals and a "day complete" indicator (no workflow). With `timesheets.show_monthly` a read-only month view shows the weeks it covers and their states; hours of a week spanning two months are attributed by `started_on` day.
12. **Time zone.** A week is `period_start` to `period_end` as dates; a worklog belongs by `started_on` (L1 day bucket; for timer worklogs the workspace timezone, F05b D-F05b-1).
13. **Deactivated members:** open sheets are kept; managers can approve until the next period locks; reminders stop.
14. **Issue security levels (S1):** timesheet totals include all the member's worklogs; the approver sees the lines of issues they can read and a line "restricted issues N h" for those they cannot (hours only, no key, no title). This is intended and disclosed in the admin help, because approval needs totals; it is the only hidden-count exception of this document (D-F32-3).

## 5. API contract (extension names per B48-1; fragment goes to a new `contract/time.yaml`, F28 file list to be updated)
| Method and path | Atom | Purpose |
|---|---|---|
| `GET /v1/me/timesheets?from&to` | `timesheet.read` (own) | list weeks with state and totals |
| `GET /v1/timesheets/{user_id}/{period_start}` | `timesheet.read` own, or `timesheet.read.team` | one week with entries grouped by day, project, issue |
| `POST /v1/me/timesheets/{period_start}/submit` | `timesheet.submit` | `{expected_version}` |
| `POST /v1/timesheets/{id}/approve` | `timesheet.approve` | `{expected_version, note?}` |
| `POST /v1/timesheets/{id}/reject` | `timesheet.approve` | `{expected_version, note}` |
| `POST /v1/timesheets/{id}/reopen` | `timesheet.reopen` | `{note}` |
| `GET /v1/timesheets/approvals?state=submitted` | `timesheet.approve` | inbox for the caller (cursor pagination) |
| `POST /v1/time-period-locks` and `DELETE /v1/time-period-locks/{id}` | `timesheet.lock` / `timesheet.reopen` | administrative locks |
| `GET /v1/time/import-pending` and `POST /v1/time/import-pending/{id}/apply|discard` | `timesheet.reopen` or Admin | pending imports |
Errors: `timesheet.period_locked`, `timesheet.day_over_24h`, `timesheet.not_submittable`, `timesheet.conflict` (409 version), `timesheet.note_required`, `timesheet.self_approval`, `forbidden`, `validation_failed`. Idempotency-Key on every POST. Rate cost 1 (reads), 2 (state changes).

## 6. Permissions, events, notifications
Atoms proposed (new; catalogue addendum `F32-permissions.md` when confirmed): `timesheet.read` (own, all internal), `timesheet.read.team` (managers and leads for their reports and projects, Admin, Owner), `timesheet.submit` (own), `timesheet.approve` (scope workspace, team, project; default Admin, Owner, project leads), `timesheet.reopen` (Owner), `timesheet.lock` (Admin, Owner). Customers and guests: none. Audit: `log` for approve, reject; `security` for reopen and lock.
Events: `timesheet.submitted`, `timesheet.approved`, `timesheet.rejected`, `timesheet.resubmitted`, `timesheet.reopened`, `timesheet.period_locked`. Notifications (F17): to approvers on submit (inbox and email digest), to the member on approve or reject, reminder to members with an open past week (`timesheets.reminder_day`), to approvers with sheets older than 3 days.

## 7. UI design, mobile, states
Folder `src/features/timesheets/`: `MyTimesheetPage` (week grid: rows issues or projects, columns days, totals, daily over-24 warnings, Submit), `TimesheetStatusBar` (state, approvers, note), `ApprovalInbox` (list, bulk approve for sheets without warnings, detail drawer with lines, Approve and Reject with note), `PeriodLocksAdmin` (ranges, reason, unlock), `ImportPendingList`. Route `/time/sheet`, `/time/approvals`, `/admin/time-periods` (admin routes follow the F22 style).
States: empty week, loading, open, submitted (read-only banner), approved, rejected (note shown), locked (reason), forbidden (page absent), entitlement missing, offline (read-only cached week). Keyboard: arrow navigation in the grid (`role=grid`), `Enter` edits a cell (opens the L1 worklog editor, not inline free text), `Mod+Enter` submits after confirmation. Accessibility: state is text plus icon; decisions announced politely. i18n `timesheet.*`.
**Mobile and tablet:** week shown as day cards with totals; approval inbox as a list with swipe actions disabled for Approve (explicit button to avoid accidental approval); rejection note in a full-screen sheet.

## 8. Backend design, SQL, performance
Package `internal/timesheets/` with `service_submit.go`, `service_decide.go`, `approvers.go`, `locks.go` (`Covers`), `pending.go`, `jobs_reminders.go`, `jobs_hashcheck.go`. Week totals:
```sql
SELECT w.started_on, i.project_id, sum(w.seconds) AS s
FROM worklogs w JOIN issues i ON i.id = w.issue_id
WHERE w.workspace_id = $1 AND w.user_id = $2 AND w.started_on BETWEEN $3 AND $4
GROUP BY w.started_on, i.project_id;      -- index (workspace_id, user_id, started_at DESC) plus started_on bucket; verify with EXPLAIN
```
Restricted lines are summed separately through the visibility predicate (rule 14). The approval inbox uses `timesheets (workspace_id, state, period_start)` and `approver_ids && ARRAY[$user]`. Hash check job: weekly batches of 1,000 sheets. Targets (to measure): week page p95 under 150 ms for 60 entries; approval inbox p95 under 100 ms for 500 pending sheets; `Covers` under 3 ms inside the write transaction (one indexed lookup of `timesheets` plus one of `time_period_locks`). Observability: `timesheet_submitted_total`, `timesheet_pending_age_seconds`, `timesheet_lock_conflicts_total{writer}`, `import_pending_total`.
**Interface to F33:** event `timesheet.approved` carries `timesheet_id`, `user_id`, `period_start`; F33 snapshots costs for the week's worklogs; `timesheet.reopened` invalidates the snapshot (section F33 5).

## 9. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F32-U01 | Migration: `timesheets`, `timesheet_events`, `time_period_locks`, `worklog_import_pending`, settings keys, `manager_id` request applied by F02 | api | after | `db/migrations/time/<ts>_timesheets.sql` | F05-U10 | RLS, indexes, grants per `data-model` rules; migration lints pass | M | |
| F32-U02 | API and service: submit, decide, reopen, approvers resolution, events, notifications, hash check | api | after | `internal/timesheets/{service_submit.go,service_decide.go,approvers.go,jobs_hashcheck.go}` | F32-U01 | rules 1 to 5, 8, 10, 13, 14; state machine table tests; audit | L | |
| F32-U03 | `Locks.Covers` and integration into worklog create, edit, delete, timer stop, bulk writers and rules actions; imports to pending | api | after | `internal/timesheets/{locks.go,pending.go}` | F32-U01, F05-U26 | rules 6, 7, 9; per-item failure reporting; lock race test | M | |
| F32-U04 | UI: My timesheet, status bar, approval inbox, admin locks, pending imports, mobile | ui | after | `src/features/timesheets/{MyTimesheetPage,ApprovalInbox,PeriodLocksAdmin,ImportPendingList}.tsx` | F32-U02 | all states; keyboard and screen reader; phone and tablet | L | |
| F32-U05 | Tests: state machine model test, lock race, restricted-lines disclosure, import pending e2e | infra | after | `internal/timesheets/model_test.go, e2e/timesheets/flow.spec.ts` | F32-U02, F32-U03 | no double submit; no write inside a lock under concurrency; restricted hours shown without keys | M | |

## 10. Test plan (summary)
Unit: state machine, approver resolution, week arithmetic across DST and week start settings, 24 h rule. Contract: every endpoint and error code. Security: tenant isolation, self-approval blocked, scope of `timesheet.approve`, restricted-issue lines, IDOR on `user_id`. Concurrency: submit versus edit, two approvers, lock versus write (barrier test). Performance targets above. Accessibility and i18n: grid, pseudo-locale. E2E: weekly flow reject and resubmit, month-close lock then import to pending then reopen and apply. Mobile: day cards, approval sheet. Errors: all codes.

## 11. Rollout
Flag `features.timesheets`, setting `timesheets.enabled`, entitlement `timesheets`. Enabling on a workspace with history: existing weeks start `open`; an admin may bulk-lock past ranges (`time_period_locks`). Disabling: locks stay honoured until removed. Docs to update when built: F05 1.2 (L3 row), `ui/README-ui-set.md`.

## 12. DECISIONS-NEEDED
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F32-1 | Daily and monthly "optional": read-only views, workflow only weekly | yes | a monthly approval would add a period kind |
| D-F32-2 | Approver set: manager, else project leads (any one), else workspace approvers | yes | approver UX |
| D-F32-3 | Restricted lines shown as hours only to approvers | yes | S1 disclosure for approval |
| D-F32-4 | `time_tracking.week_start` default Monday | yes | week boundaries |
| D-F32-5 | Empty weeks may be submitted as "no time" | yes | reminder noise |

## 13. Definition of done
- [ ] F32-U01 to U05 built after owner confirmation.
- [ ] No writer can create, edit or delete a worklog inside a submitted, approved or locked period (race test).
- [ ] Imports land pending; no failed job because of a lock.
- [ ] Approval audit trail complete; L4 receives the event.
- [ ] Contract paste check done.
