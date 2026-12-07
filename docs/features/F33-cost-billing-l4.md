# F33 Cost and billing (layer L4 of time tracking): rates, budgets, actual versus estimated cost, exports, customer time statements

Status: draft (written Dec 7 2026 from owner answers B44-17 and B50-5; docs only, nothing built; **outside the first release**, third of the new time layers)
Phase: 3     Priority: P3     Stream: S5 / U3
Depends on: F32 (approved timesheets; billing uses approved time only), F05 (worklogs), F10 (projects), F14 (customers), F21 (export job), F23 (reports), F22 (audit)     Blocks: F34 (cost-based forecasts, optional)

Owner decisions: B44-17 (own document, billing uses approved time only), B50-5 (Q-TT-3 closed; Q-TT-8 rates per user and role with effective dates, one currency per workspace, CSV export first; Q-TT-11 customer time statements belong to L4). Not to be confused with F25 (Draqen's own subscription billing). Hand-over: `review/stage1/DECISION-REGISTER.md` CAP-TT-6, Q-TT-3, Q-TT-8, Q-TT-11.

## 1. Goal and scope
In scope: billing rates and internal cost rates (per user, per role, optionally per project or customer, with effective dates); amounts computed **only from approved time**; project and customer budgets with thresholds; actual versus estimated cost; billable utilisation; **CSV export first**; customer-visible time statements. Out of scope: invoices, taxes, payment, accounting-system connectors and invoice formats (after CSV, a later step, D-F33-3), payroll, multi-currency (one currency per workspace), F25 subscription billing.

As-built check (Dec 7 2026): nothing of L1 to L4 exists in code; `worklogs.is_billable` and the setting `time_tracking.billable_default` are specified only. The workspace currency is the existing setting `customers.currency` (ISO 4217, default `USD`, `data-model/03`), reused here.

## 2. Principles
1. **Approved time only** (B44-17, closes Q-TT-3). An hour that is not in an `approved` timesheet (F32) has no amount. Therefore L4 requires F32; a workspace without timesheets has no priced time (D-F33-1: owner may want a "no approval" mode later; none is designed).
2. **Snapshots, not recomputation.** At approval, each worklog gets an immutable cost row; changing a rate later never rewrites history; a reopened sheet invalidates its rows.
3. **Money is integer minor units** (`bigint`) with an ISO currency code; rounding is per worklog, half up, then summed.
4. **Rates are sensitive.** Cost rates and amounts are visible only with `rates.read` or `billing.read`; everybody else sees hours.

## 3. Data (proposed tables, owner F33; migration unit F33-U01)
| Table | Columns |
|---|---|
| `time_rates` | id, workspace_id, kind (`bill`, `cost`), subject_kind (`user`, `role`, `workspace_default`), subject_id uuid null (user id or role id), project_id null, customer_id null, amount_minor bigint check >= 0 (per hour), currency char(3) (must equal `customers.currency`), effective_from date, effective_to date null, created_by_id, version. Exclusion constraint: no overlap for the same `(kind, subject_kind, subject_id, project_id, customer_id)` |
| `worklog_costs` | worklog_id PK, workspace_id, timesheet_id, user_id, started_on, seconds, is_billable, bill_rate_id null, cost_rate_id null, bill_minor bigint null, cost_minor bigint null, currency, approved_at, invalidated_at null |
| `time_budgets` | id, workspace_id, target_kind (`project`, `customer`), target_id, period (`total`, `month`), hours_limit numeric(10,2) null, amount_limit_minor bigint null, warn_pct smallint[] default `{80,100}`, created_by_id, version |
| `time_budget_alerts` | id, budget_id, period_start, pct smallint, raised_at (one row per threshold per period; unique) |
Requests: setting `billing.show_amounts_to_customers` (b, false), `billing.round_minutes` (i 0, 1, 5, 6, 10, 15, default 0 = no rounding of durations before pricing; applied per worklog before multiplication), entitlement `time_billing` (plan placement PD-TIME-2). Changing `customers.currency` after the first rate is refused (`billing.currency_locked`); a currency change would be a migration job (not designed, D-F33-2).
Indexes: `worklog_costs (workspace_id, started_on)`, `(workspace_id, user_id, started_on)`, partial `WHERE invalidated_at IS NULL`; `time_rates` by `(workspace_id, kind, subject_kind, subject_id, effective_from DESC)`.

## 4. Rate resolution (testable)
For a worklog of user U on day D (`started_on`), issue in project P of customer C (via issue or project customer link), kind K:
1. `user` rate with project P; 2. `user` rate with customer C; 3. `user` rate with no scope; 4. `role` rate (the user's role as held at the snapshot, from `role_assignments`; the data model keeps no role history, so the rate follows the role at approval time unless a user rate exists, D-F33-7) with project P; 5. role with customer C; 6. role with no scope; 7. workspace default. First match whose `[effective_from, effective_to]` contains D wins; ties in the same level cannot exist (exclusion constraint). No rate: amount is `null` and the line counts as "unpriced" in reports (never zero silently).
Amount: `round_half_up(seconds_rounded * amount_minor / 3600)`. `is_billable = false` worklogs get a cost amount (cost rate) but no bill amount.

## 5. Snapshot lifecycle
- On event `timesheet.approved` (F32) the worker `billing-snapshot` writes `worklog_costs` for each worklog of that week in one transaction (idempotent by worklog id; partial failure retried).
- On `timesheet.reopened` or `entries_changed`, rows of that week get `invalidated_at`; a new approval creates fresh rows (history kept).
- Worklogs edited or deleted after approval cannot happen while locked (F32 rule 6); the hash check (F32 rule 10) keeps this honest.
- Rate edits apply only to future snapshots; an admin "Reprice approved period" action (atom `rates.reprice`, audit `security`) re-snapshots a chosen range explicitly (preview first: shows old and new totals).

## 6. API contract (extension names per B48-1; fragment `contract/time.yaml`)
| Method and path | Atom | Purpose |
|---|---|---|
| `GET/POST/PATCH/DELETE /v1/billing/rates` | `rates.read` / `rates.manage` | list with filters, create (overlap check), end-date, delete only if never used |
| `GET /v1/billing/rates/resolve?user_id&project_id&customer_id&date&kind` | `rates.read` | explain which rate applies (UI "why this rate") |
| `GET/POST/PATCH/DELETE /v1/billing/budgets` | `budget.read` / `budget.manage` | budgets |
| `GET /v1/billing/report?group_by=project|customer|user|month&from&to&…` | `billing.read` | actual hours and amounts, unpriced count |
| `GET /v1/billing/report/estimate-vs-actual?project_id` | `billing.read` | estimated versus actual cost |
| `GET /v1/billing/utilisation?from&to&user_id|team_id` | `billing.read` | billable utilisation (section 8) |
| `GET /v1/billing/time.csv?from&to&customer_id&project_id&user_id` | `billing.export` | CSV export (section 9) |
| `POST /v1/billing/reprice` | `rates.reprice` | `{from, to, preview: bool}` |
| `GET /v1/customers/{id}/time-statement?from&to` | `billing.read` or portal `worklog.read.customer` | customer statement (section 10) |
Errors: `billing.currency_mismatch`, `billing.currency_locked`, `billing.rate_overlap`, `billing.rate_in_use`, `billing.no_approved_time`, `forbidden`, `validation_failed`. Pagination: cursor; report endpoints cap at 5,000 groups. Idempotency-Key on writes. Rate cost 2 (reports 5).

## 7. Permissions and visibility
New atoms (proposed; `catalogs/addenda/F33-permissions.md` when confirmed): `rates.read`, `rates.manage`, `rates.reprice`, `budget.read`, `budget.manage`, `billing.read`, `billing.export`. Default holders: Owner, Admin; project leads get `budget.read` and `billing.read` for their projects; Product manager `billing.read` per project; nobody else. Customers: only the statement through the portal and only if allowed by the customer-visibility rules of L1 (`worklog.read.customer`) and the setting `billing.show_amounts_to_customers`. Guests none. Cost amounts of issues the viewer cannot read are excluded from any total shown to that viewer; totals of restricted issues are never disclosed (reports use the visibility predicate on the issue; a viewer with `billing.read` but no read access to an issue's project sees its hours only through the "restricted" line of F32 rule 14 for approval, not in billing reports). Audit: `security` for rate and reprice changes, `log` for budgets and exports.

## 8. Reports and definitions
- **Actual** = sum of `bill_minor` (billing view) or `cost_minor` (cost view) over non-invalidated rows in the range; **hours** from `seconds`.
- **Estimated cost** of a project = `sum(original_estimate_s)` of its issues x the resolved cost rate of the assignee at today's date (or the workspace default when unassigned) / 3600; reported as an estimate with the rate basis shown; **actual versus estimated** = actual cost / estimated cost with variance. Issues without estimate are listed as "unestimated".
- **Billable utilisation** = approved billable seconds / available seconds. Until F34 provides availability, available seconds = `time_tracking.hours_per_day` x working days of the default calendar (F15) in the range, minus approved leave once F34 exists. A member with partial availability is shown with the basis.
- **Budgets**: `hours_limit` and `amount_limit_minor` compare to actuals of the target in the budget period; thresholds raise a `time_budget_alerts` row once per period and a notification (F17) to the budget's project lead and `budget.manage` holders; hitting 100 percent never blocks logging (D-F33-4).

## 9. CSV export (first export format, B50-5)
`GET /v1/billing/time.csv` streams UTF-8 CSV with a header row: `date, user, user_email (only with billing.export), customer, project, issue_key, issue_title (only if readable), hours, seconds, billable, bill_rate, bill_amount, cost_rate, cost_amount, currency, timesheet_period, approved_at, description`. Values that start with `=`, `+`, `-` or `@` are prefixed with a single quote (CSV injection rule, shared with F21). Locale-independent decimals (dot), ISO dates. Up to 100,000 rows per request, larger ranges go through the F21 export job and a signed file. Unpriced rows have empty amounts. Only approved, non-invalidated rows. Invoice and accounting-package formats are later (D-F33-3).

## 10. Customer time statements (Q-TT-11)
A statement is a read model for one customer and period: customer-visible worklogs (`is_customer_visible = true`, approved) grouped by project and issue with hours, optionally amounts. Internal staff with `billing.read` get it from the customer page (F14 hook, new tab "Time"); the customer portal shows it only when the workspace enabled `billing.show_statements_to_customers` and the user has `worklog.read.customer`; amounts are shown only with `billing.show_amounts_to_customers`. The statement is generated on demand from the same rows; PDF is out of scope.

## 11. UI design
Folders `src/features/billing/`: `RatesAdmin` (table, effective-date timeline per subject, overlap errors inline, "why this rate" dialog), `BudgetsAdmin`, `BillingReports` (group-by control, table, bar chart with table equivalent, unpriced badge), `EstimateVsActual`, `UtilisationPage`, `ExportDialog`, `CustomerTimeTab`. Routes `/billing/rates`, `/billing/reports`, `/billing/budgets`. States: empty (no approved time yet: explains that approval is required), loading, unpriced warning, forbidden (pages absent), entitlement missing, error. Keyboard: tables as `grid`, dialogs trap focus. Mobile and tablet: reports collapse to cards, rates editing is desktop-first (read-only on phones with an explanation); export is available (download). i18n `billing.*` including currency formatting by `Intl` with the workspace currency.

## 12. Backend design and performance
Package `internal/billing/`: `rates_service.go`, `resolve.go` (pure function with table tests), `snapshot_worker.go`, `reports_*.go`, `export_csv.go`, `statements.go`, `budgets.go`, `jobs_alerts.go`. Report SQL groups `worklog_costs` by the requested dimension with the viewer's issue predicate joined through `worklogs`; a covering index serves date ranges. Targets (to measure): rate resolution under 1 ms (cached per `(workspace, subject, day)`); snapshot of 10,000 worklogs under 5 s; report over 1M cost rows p95 under 800 ms; CSV streams at least 20 MB/s. Observability: `billing_snapshot_lag_seconds`, `billing_unpriced_total`, `billing_export_rows_total`, `budget_alert_total`.

## 13. Rules and edge cases
- **RULE-1.** Overlapping rate ranges are refused at write time and by the exclusion constraint.
- **RULE-2.** A rate used by a snapshot cannot be deleted (`billing.rate_in_use`); it can be end-dated.
- **RULE-3.** A user who changes role mid-week is priced with the role held at approval time (the model keeps no role history); per-day pricing by role needs a role history request to F02 (D-F33-7). User rates are unaffected.
- **RULE-4.** Currency of a rate must equal the workspace currency (`billing.currency_mismatch`).
- **RULE-5.** Deleted issues and users: cost rows stay (`worklog_costs` keeps denormalised fields); reports label them "deleted".
- **RULE-6.** Rounding uses the setting `billing.round_minutes` per worklog; the export shows both exact seconds and rounded hours.
- **RULE-7.** Time zones: dates come from `started_on`; a statement period is a closed date range.
- **RULE-8.** A reopened and re-approved week replaces its rows; reports taken earlier are not recomputed (each report shows `as_of`).
- **RULE-9.** Cost data never goes into webhooks, search, AI context or the public share links.

## 14. Test plan
Unit: resolution table (all seven levels, boundaries of effective dates, overlap), rounding vectors, currency guard. Contract: all endpoints. Security: members without `billing.read` get 403 and no amounts anywhere (list responses, exports, search, webhooks); restricted issue exclusion; customer statement leakage matrix (internal, customer admin, customer user, guest); CSV injection corpus. Concurrency: approve while a rate changes; reprice preview equals applied. Performance targets above. Accessibility and i18n: currency formats, pseudo-locale, RTL. E2E: set rates, approve a sheet, see amounts, reopen and see them disappear, export. Errors: all codes.

## 15. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F33-U01 | Migration: `time_rates`, `worklog_costs`, `time_budgets`, `time_budget_alerts`, settings | api | after | `db/migrations/time/<ts>_billing_rates.sql` | F32-U01 | exclusion constraint; RLS; grants | M | |
| F33-U02 | Rates service, resolution, "why this rate", reprice with preview | api | after | `internal/billing/{rates_service.go,resolve.go}` | F33-U01 | section 4 table tests; RULE-1 to 4 | M | |
| F33-U03 | Snapshot worker on `timesheet.approved` and `reopened` | api | after | `internal/billing/snapshot_worker.go` | F33-U02, F32-U02 | idempotency; invalidation; partial failure retry | M | |
| F33-U04 | Reports, estimate versus actual, utilisation, budgets and alerts | api | after | `internal/billing/{reports_actual.go,reports_estimate.go,utilisation.go,budgets.go,jobs_alerts.go}` | F33-U03 | section 8 definitions; visibility predicate; perf targets | L | |
| F33-U05 | CSV export and customer time statements | api | after | `internal/billing/{export_csv.go,statements.go}` | F33-U03 | section 9 and 10; injection corpus; portal matrix | M | |
| F33-U06 | UI: rates, budgets, reports, utilisation, export, customer tab, mobile | ui | after | `src/features/billing/{RatesAdmin,BudgetsAdmin,BillingReports,UtilisationPage,ExportDialog,CustomerTimeTab}.tsx` | F33-U02, F33-U04, F33-U05 | all states; keyboard; phone and tablet | L | |

## 16. DECISIONS-NEEDED
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F33-1 | A mode that prices unapproved time (no timesheets) | none; approved time only | workspaces that do not want approval cannot price time |
| D-F33-2 | Changing the workspace currency after rates exist | refused | a migration job later |
| D-F33-3 | Invoice and accounting export formats | after the CSV | integrations |
| D-F33-4 | Budgets never block logging | yes | hard stops would need a gate |
| D-F33-5 | Rate dimensions: user and role, optional project or customer scope | as stated; no per-issue-type rates | rate matrix size |
| D-F33-6 | Cost rate of "unassigned" estimates uses the workspace default | yes | estimate accuracy |
| D-F33-7 | Ask F02 for role assignment history (valid from and to) so that role rates apply per day | no; role at approval time | accuracy for mid-week role changes |

## 17. Definition of done
- [ ] F33-U01 to U06 built after owner confirmation and after F32.
- [ ] No amount exists for time outside an approved sheet (test).
- [ ] No amount reaches a viewer without the atoms (response, export, search, webhook tests).
- [ ] Contract paste check done.
