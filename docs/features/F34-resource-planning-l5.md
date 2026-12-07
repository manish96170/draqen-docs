# F34 Resource planning (layer L5 of time tracking): availability, leave, allocation, utilisation, forecasting

Status: draft (written Dec 7 2026 from owner answers B44-17 and B50-5; docs only, nothing built; **outside the first release**, last of the new time layers)
Phase: 3     Priority: P3     Stream: S5 / U3
Depends on: F05 (L1 actuals), F32 (approved actuals), F11 (cycle capacity `member_capacity`, RULE-17), F15 (calendars and holidays, `data-model/05` 4.2 and 4.4), F10 (projects), F02 (members), F17 (notifications)     Blocks: none (F33 uses availability for utilisation when it exists)

Owner decisions: B44-17 (own document, order L2, L3, L4, L5), B50-5 (**Q-TT-9: leave is an internal Draqen record; the per-cycle `time_off_days` is kept and fed from it**; Q-TT-12: payroll and external timers are outside the five layers). Hand-over: `review/stage1/DECISION-REGISTER.md` CAP-TT-7, Q-TT-9.

## 1. Goal and scope
- A member's **availability** (working pattern, holidays) and **leave** (vacation, sick, other) are recorded in Draqen.
- **Allocation** of people to projects and teams over date ranges.
- **Utilisation** and **capacity** views for people, teams and projects; a simple **forecast** of whether open work fits the time left.
- The F11 per-cycle capacity keeps working and is fed from leave.
Out of scope: external HR or calendar integrations (the owner chose an internal record; connectors may come later as importers into the same table), payroll, shift scheduling, skills matching, approval workflows for leave beyond an optional single approval step.

As-built check (Dec 7 2026): nothing of L5 exists in code. `member_capacity` (`capacity`, `availability_pct`, `time_off_days`, unit) exists in the data model (04 6.3) and F11 RULE-17; `cycles.capacity_enabled` is off by default.

## 2. Dependencies
Consumed: `member_capacity` and `cycles` (F11); calendars and holidays (F15: working days and holidays by workspace calendar; holidays belong to calendars, not to people); `worklogs` (L1) and approved timesheets (F32); `issues` (`estimate_points`, `original_estimate_s`, remaining estimate, assignee, due or target dates); `workspace_members`.
Provided (Go):
```go
package capacity
// Available returns the working seconds of a user in [from, to): pattern x calendar minus leave.
type Reader interface {
    Available(ctx context.Context, ws, user uuid.UUID, from, to civil.Date) (Availability, error)
    LeaveDays(ctx context.Context, ws, user uuid.UUID, from, to civil.Date) (float64, error) // used by F11
}
```
`Availability{WorkingSeconds, LeaveSeconds, HolidaySeconds}`; the F11 capacity computation calls `LeaveDays` when leave is enabled.

## 3. Data (proposed tables, owner F34; migration unit F34-U01)
| Table | Columns |
|---|---|
| `leave_types` | id, workspace_id, name, color token, is_paid bool, counts_against_capacity bool (default true), requires_approval bool (default false), archived_at, version; seeded: Vacation, Sick, Public holiday (company), Other |
| `leave_entries` | id, workspace_id, user_id, leave_type_id, start_date, end_date (inclusive), start_half bool, end_half bool (half days), hours_per_day_override numeric null, note text null (private to user, manager and `leave.read.all`), state (`recorded`, `pending`, `approved`, `rejected`, `canceled`), decided_by_id null, decided_at null, version. Check `end_date >= start_date`; a user's non-canceled entries must not overlap (exclusion constraint on a daterange per user) |
| `availability_profiles` | id, workspace_id, user_id null (null = workspace default), weekday_hours numeric(4,2)[7] (Monday to Sunday), calendar_id null (holiday calendar, default workspace default calendar), effective_from date, effective_to date null; most specific wins (user over workspace); no overlap per subject |
| `allocations` | id, workspace_id, user_id, target_kind (`project`, `team`), target_id, start_date, end_date, hours_per_week numeric(5,2) (or `percent` smallint, one of the two), state (`tentative`, `confirmed`), created_by_id, version |
| `capacity_snapshots` (optional, after v1) | weekly materialised availability and logged hours per user for fast reports; not required for the first version of L5 |
Requests: `member_capacity.time_off_days` stays, with a new nullable `time_off_days_manual numeric` column (F11): when leave is enabled the displayed value is `max(derived, manual)`? No: derived **replaces** the stored value on recompute unless a manual override is set (D-F34-1). Settings: `leave.enabled` (b, false), `leave.approval_required` (b, false: sets `requires_approval` default of new types), `capacity.enabled` (b, false), `capacity.default_hours_per_day` reads `time_tracking.hours_per_day`. Entitlement `resource_planning` (plan placement PD-TIME-2).
Retention: leave notes are personal data: erased with the user (F22 erasure flow); entries older than 7 years are archived (F30), configurable.

## 4. Business rules
1. **Availability of a day** = `weekday_hours[dow]` of the effective profile, zero on holidays of the profile's calendar, minus leave hours of that day (`hours_per_day_override` or the weekday hours; a half day removes half), never below zero.
2. **Leave entry** by the member for themselves (`leave.record`), by a manager or admin for others (`leave.manage`). With `requires_approval` the entry is `pending` until a manager (`manager_id`, F32 request) or `leave.approve` holder decides; pending leave counts as **unavailable** in forecasts but is shown hatched; rejected and canceled entries count for nothing.
3. **Overlap** of two active entries of one user is refused (`leave.overlap`); a leave entry may not start more than 5 years in the past or end more than 2 years ahead.
4. **F11 feed.** For a cycle with `capacity_enabled`, `time_off_days` of each member is recomputed from `LeaveDays` over the cycle's working days (half days count 0.5) whenever a leave entry changes (job on `leave.*` events, coalesced per cycle, 25 events per 60 s like the F11 rollups) unless the member row has a manual override. RULE-17 of F11 is unchanged.
5. **Allocation** rows may overlap across targets (a person on two projects) but the sum of `hours_per_week` of a user's **confirmed** allocations over a week may exceed availability: the UI shows an over-allocation warning, the API does not refuse (`allocation.over_capacity` is informational).
6. **Utilisation** of a person in a period = approved logged seconds / available seconds (billable utilisation of F33 uses billable approved seconds). Before F32 is enabled, logged seconds from L1 are used and the report is labelled "unapproved time".
7. **Forecast** (simple, deterministic, labelled "estimate"): for a project or cycle, `remaining_work_s` = sum over open issues of `remaining_estimate_s` (or `original_estimate_s` when no remaining value, or `estimate_points` converted by the team's points-to-hours setting when time is unavailable; issues with neither are counted separately as "unestimated"); `available_s` = sum of availability of the assignees until the target date (unassigned work uses the allocated members' average); result `fits` when `remaining_work_s <= available_s`, else shows the shortfall hours and the first date by which it would fit at current availability. No Monte Carlo, no velocity model in v1 (D-F34-3).
8. **Visibility.** Leave **dates and type** are visible to members who share a team with the person (so teams can plan); the **note** only to the person, their manager and `leave.read.all`; sick leave type shows as "Away" to anyone without `leave.read.all`. Customers and guests see nothing. Hours of work on issues the viewer cannot read are excluded from utilisation of other people unless the viewer holds `utilisation.read.all` (then totals appear as "restricted issues N h", F32 rule 14 style).
9. **Time zones.** Dates are calendar dates without zone; weekday patterns follow the profile's calendar timezone (F15 calendars have a zone), logged time by `started_on`.
10. **Deactivated users** keep history; future leave and allocations are canceled by the deactivation job (event `leave.canceled`, `allocation.ended`).
11. **Privacy of aggregation:** any aggregate that covers fewer than 3 people (utilisation by role, leave counts) is shown only to `utilisation.read.all` holders, so a small group cannot be de-anonymised.

## 5. API contract (extension names per B48-1; fragment `contract/resource-planning.yaml`)
| Method and path | Atom | Purpose |
|---|---|---|
| `GET/POST/PATCH/DELETE /v1/leave-types` | `leave.manage` (write), `leave.read` (list) | |
| `GET /v1/leave?from&to&user_id&team_id&state` | `leave.read` (team scope) | calendar feed, cursor paginated |
| `POST /v1/leave`, `PATCH /v1/leave/{id}`, `DELETE /v1/leave/{id}` | `leave.record` (self) or `leave.manage` | create, change, cancel |
| `POST /v1/leave/{id}/approve` and `/reject` | `leave.approve` | `{note?}` |
| `GET/PUT /v1/availability/{user_id}` and `/v1/availability/default` | `availability.read`, `availability.manage` (own plus managers; default: admin) | profiles |
| `GET/POST/PATCH/DELETE /v1/allocations` | `allocation.read`, `allocation.manage` | |
| `GET /v1/capacity?team_id|project_id&from&to&step=week` | `utilisation.read` | per person per week: available, leave, allocated, logged |
| `GET /v1/utilisation?group_by=user|team|project&from&to` | `utilisation.read` | utilisation report |
| `GET /v1/forecast?project_id|cycle_id` | `utilisation.read` | section 4 rule 7 |
Errors: `leave.overlap`, `leave.range_invalid`, `leave.type_in_use`, `allocation.invalid_target`, `capacity.disabled` (409, as F11), `forbidden`, `validation_failed`. Idempotency-Key on POST. Rate cost 1 to 5 (capacity and utilisation 5).

## 6. Permissions, events
New atoms (proposed; `catalogs/addenda/F34-permissions.md` when confirmed): `leave.record` (own), `leave.read` (team scope), `leave.read.all`, `leave.manage`, `leave.approve`, `availability.read`, `availability.manage`, `allocation.read`, `allocation.manage`, `utilisation.read`, `utilisation.read.all`. Defaults: all internal members `leave.record`, `leave.read` for their teams, `availability.read`; Product manager, team leads: `allocation.manage` for their teams, `utilisation.read`; Admin and Owner: all. Audit: `log` for leave and allocation changes, `security` for `leave.read.all` exports.
Events: `leave.recorded`, `leave.approved`, `leave.rejected`, `leave.canceled`, `availability.changed`, `allocation.changed`, `allocation.ended`. Notifications: to the approver on a pending request, to the member on a decision, to a lead when a confirmed allocation makes someone over-allocated (daily digest, not per change).

## 7. UI design
Folder `src/features/resource-planning/`: `LeaveCalendar` (month grid by team with leave chips, own entry dialog), `LeaveDialog`, `AvailabilityEditor` (weekday hours, calendar choice, effective dates), `CapacityPlanner` (rows people, columns weeks; cells show available, leave hatching, allocated bars, logged overlay; drag to create or resize allocations; keyboard alternative: select a cell, `Enter` opens an allocation dialog), `UtilisationReport`, `ForecastCard` (on project and cycle pages), `LeaveAdmin` (types, approval switch). Routes `/time/leave`, `/time/capacity`, `/admin/leave-types`.
States: empty (feature off or no data: explains how to enable), loading, over-allocated (amber with text), pending (hatched), forbidden (rows absent), entitlement missing, error, offline (read-only cached). Accessibility: the planner is a `grid` with cell text equivalents ("Anna, week 49, available 32 h, allocated 40 h"); colours always paired with text or pattern; leave type names never rely on colour. i18n `capacity.*`, `leave.*`.
**Mobile and tablet:** leave entry and the own calendar are phone-first (a form and a month list); the planner is desktop and tablet landscape only, with a read-only list view on phones that shows per-person weekly summary; drag is replaced by dialogs on touch.

## 8. Backend design, SQL, performance
Package `internal/capacity/`: `availability.go` (day calculation with calendar and holidays; pure function with table tests across DST and half days), `leave_service.go`, `allocations.go`, `report_capacity.go`, `report_utilisation.go`, `forecast.go`, `jobs_feed_cycles.go`, `jobs_deactivate.go`. Capacity report query shape: one query for profiles and leave per person for the range, availability computed in Go per day (no per-day SQL), one grouped query for logged seconds:
```sql
SELECT w.user_id, date_trunc('week', w.started_on) AS wk, sum(w.seconds)
FROM worklogs w WHERE w.workspace_id=$1 AND w.user_id = ANY($2) AND w.started_on BETWEEN $3 AND $4 GROUP BY 1,2;
```
Targets (to measure): capacity planner for 100 people x 13 weeks p95 under 700 ms; availability for one person-year under 5 ms; forecast under 400 ms for 5,000 open issues. Observability: `leave_entries_total`, `capacity_report_seconds`, `allocation_over_capacity_total`, `cycle_feed_lag_seconds`.

## 9. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F34-U01 | Migration: leave, availability, allocations tables, settings, `time_off_days_manual` request applied by F11 | api | after | `db/migrations/time/<ts>_resource_planning.sql` | F00-U112 | exclusion constraints; RLS; grants | M | |
| F34-U02 | Availability calculator and leave service (record, approve, overlap, events) | api | after | `internal/capacity/{availability.go,leave_service.go}` | F34-U01 | rules 1 to 3, 9, 10; DST and half-day vectors | M | |
| F34-U03 | F11 feed: `LeaveDays`, job, manual override, RULE-17 parity tests | api | after | `internal/capacity/jobs_feed_cycles.go` | F34-U02 | rule 4; derived equals manual calculation on fixtures | S | |
| F34-U04 | Allocations API, capacity and utilisation reports, privacy threshold | api | after | `internal/capacity/{allocations.go,report_capacity.go,report_utilisation.go}` | F34-U02, F32-U02 | rules 5, 6, 8, 11; visibility tests; perf targets | L | |
| F34-U05 | Forecast service and card | api+ui | after | `internal/capacity/forecast.go, src/features/resource-planning/ForecastCard.tsx` | F34-U04 | rule 7 table tests | M | |
| F34-U06 | UI: leave calendar and dialogs, availability editor, mobile | ui | after | `src/features/resource-planning/{LeaveCalendar,LeaveDialog,AvailabilityEditor}.tsx` | F34-U02 | states; keyboard; phone | M | |
| F34-U07 | UI: capacity planner, utilisation report, admin pages | ui | after | `src/features/resource-planning/{CapacityPlanner,UtilisationReport}.tsx` | F34-U04 | grid accessibility; touch fallbacks | L | |

## 10. Test plan
Unit: availability vectors (weekday patterns, holidays, half days, DST), overlap constraint, forecast arithmetic, privacy threshold. Contract: all endpoints. Security: leave notes and types by viewer class; utilisation of restricted issues; IDOR on user ids; threshold of 3. Concurrency: simultaneous leave entries; feed job idempotency. Performance targets above. Accessibility and i18n: grid, pseudo-locale, RTL. E2E: record leave, see cycle capacity change, allocate, see over-allocation, forecast. Mobile: leave on phone, read-only planner. Errors: all codes.

## 11. Rollout
Flags `features.leave`, `features.capacity`; settings `leave.enabled`, `capacity.enabled`; entitlement `resource_planning`. Enabling: existing `member_capacity.time_off_days` values become manual overrides (so no number changes silently). Kill switch: flags; data kept. Docs to update when built: F11 (RULE-17 pointer), F05 1.2 (L5 row), F15 (calendar reuse).

## 12. DECISIONS-NEEDED
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F34-1 | Derived leave replaces `time_off_days` unless a manual override exists | yes; existing values become overrides on enabling | F11 numbers |
| D-F34-2 | Optional single-step leave approval (off by default) | yes | process load |
| D-F34-3 | Forecast method: deterministic remaining versus available only | yes | accuracy |
| D-F34-4 | Leave visible to teammates by dates and type, notes private | yes | privacy |
| D-F34-5 | Minimum group size 3 for aggregates | yes | small teams |
| D-F34-6 | External HR calendar importers | later, into `leave_entries` | integrations |

## 13. Definition of done
- [ ] F34-U01 to U07 built after owner confirmation and after F32.
- [ ] Cycle capacity equals the F11 formula with derived leave (parity test).
- [ ] No leave note, restricted-issue hour or small-group aggregate leaks (tests).
- [ ] Mobile leave flow verified; planner has a keyboard path.
- [ ] Contract paste check done.
