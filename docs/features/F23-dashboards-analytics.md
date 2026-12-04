# F23 Dashboards, analytics and reporting (feature doc v2)

Status: draft for review (Nov 17 2026). Feature IDs: I1-I6, I2/I4 of `02-feature-catalog.md`; S1 dashboard contract. Sources: `ui/dashboards.md`, `data-model/04-planning-views-content.md` sections 8, 11, 12 (12.1-12.10), 14a, 15-19, `data-model/99-reconciliation.md` (S1, S2, S15, S16), `catalogs/permissions.md` 2.9 + `addenda/04-permissions.md`, `catalogs/events.md` 3.12 + `addenda/04-events.md` + `addenda/F23-events.md`, `12-api-conventions.md`, `15-performance-budget.md`, `16-editions-and-plans.md`, ADR-001/004/008/011/012, `features/S1-issue-security-levels.md`. Stream 10 of `18-parallel-build-plan.md`.

## 1. Summary and scope

**What.** A dashboards product on top of a rollup-backed `Analytics` service: grid editor, 10 widget types, global filters, drill-down, auto refresh, TV mode, share and TV tokens, scheduled PNG/PDF/CSV reports, role templates, per-widget CSV, a read-only BI path (`reporting` schema, role `draqen_reporting`), and the S1 hidden-count envelope on every number. Target: dashboard of 8 widgets at 1M issues, server time p95 <= 1.2 s, end-to-end first useful paint < 1.5 s (stale-while-revalidate paints cached data at 0 ms).

**In scope (launch).**
- `internal/analytics`: `Analytics` interface, Postgres rollup adapter, planner, widget registry, cache, live-query fallback, `Store` adapter contract plus conformance suite for a future ClickHouse/DuckDB adapter.
- Rollup writers and jobs (the tables are defined in 04 12.1-12.7; this doc owns the algorithms): `daily_issue_stats` (L0), `daily_issue_stats_team` (L1), `_by_label`, `_by_customer`, `daily_issue_level_counts`, `sla_stats_daily`, `daily_time_stats`, `cycle_snapshots`, `project_snapshots`, `analytics_watermarks`, `analytics_cache`.
- `internal/dashboards`: CRUD, widgets, layout, shares, share/TV links (target `dashboard`), schedules + report render, role templates, built-ins, presets.
- `internal/reporting`: BI credentials and `reporting` views.
- UI `src/features/dashboards/` (list, viewer, editor, widgets, TV mode, share dialog, schedule dialog, admin: templates, data freshness, BI access).

**Out of scope.** Initiatives as a dashboard source, dimension or group-by (initiatives are built, counted and owned by F10; the initiative rollup of F10 RULE-67 and RULE-74 is computed by the viewer at read time over `initiative_projects` and is not built on the rollup tables above; whether dashboards need an `initiative` dimension or global filter is a **Missing specification**, noted in the Stage 1 review Dec 4 2026, not a decision); customer-portal dashboards (customer-org share targets are rejected at launch, D-F23-4); cross-workspace analytics; ad-hoc SQL; AI insights; ClickHouse/DuckDB adapter implementation (only the contract + conformance suite); issue export (`/v1/exports`, F-export owns it); `POST /v1/views/temp` (F5 owns; consumed for drill-down).

**Launch limits.** 30 widgets/dashboard (`dashboards.max_widgets`), 50 dashboards/user (`dashboards.max_per_user`), 12-col grid, 10 playlist entries per TV token, 10 active share links per dashboard, 50 report recipients, 20 schedules per dashboard.

## 2. Dependencies

### 2.1 Consumed

| Module / owner | Interface (assumed signature) | Used for |
|---|---|---|
| core kit (F3) | `authz.Can(ctx, actor, atom, scope) (bool, error)`; `authz.PermittedTeams(ctx, actor, atom) ([]TeamID, bool allTeams)`; `entitlements.Has(ctx, ws, key) bool`; `settings.Get[T](ctx, ws, key, teamID?)`; `outbox.Emit(tx, Event)`; `jobs.Enqueue(tx, kind, payload, idemKey, runAt)`; `db.WithTenant(ctx, ws, user, memberType, fn)` (sets `app.*` GUCs per R22) | everything |
| 01 identity | `security.ViewerScope(ctx, ws, user) (SecurityScope{Override bool; FullLevels, MixedLevels []LevelID})`; SQL predicate `security.Predicate(alias)` (01 4.4); `auth.resolve_share(token_hash)` (draqen_auth); `members.IsActiveInternal(user)`; render-token verification (request R-F23-9) | visibility, links, schedules |
| 02 issues | tables `issues`, `issue_events` (`team_id`, `payload.ctx`), `worklogs`; indexes `ix_issues_*`; `issue.security_level_changed` | live queries, rollup sources |
| 03 config | `settings`, `statuses.category`, `workspace_regional.timezone/week_start`, language packs (`analytics.hidden.*`), `user_prefs.default_home*`, blueprints calling `dashboards.ApplyPreset` | |
| 04 (this domain, data-model) | all tables of section 3 | |
| 05 service desk | `customers.NamesByIDs(ctx, viewer, ids) map[CustomerID]string`; `customers.HealthDistribution(ctx, viewer, filter) []KV`; `csat.Summary(ctx, viewer, range, filter) CsatSummary`; tables `issue_sla`, `sla_policies` | customer + sla widgets |
| 06 platform | `jobs` (kinds `analytics.rollup`, `analytics.rebuild`, `analytics.purge_cache`, `sla.rollup`, `dashboard.report`, `planning.snapshot_nightly`), `tick-reports`, `channel_routes` delivery, email sender, `files` (purpose `dashboard_report`), partition manager, `retention_policies` (`analytics.rollups`), role `draqen_reporting`, migration `0001` | |
| F5 views/search | `filter.Compile(ast FilterAST, v Viewer) (Predicate, error)`; `issuelist.Query(ctx, v, ast, order, limit) (Rows, error)`; `views.CreateTemp(ctx, v, ast) (TempViewID, error)` (`POST /v1/views/temp`) | filter AST, live widgets, drill-down |
| F26 sync engine | entity adapters for `dashboard`, `dashboard_widget`, `favorite` | UI store |

### 2.2 Provided (Go, other units code against these)

```go
package analytics // internal/analytics/api.go

type Analytics interface {
    Query(ctx context.Context, q QuerySpec, v Viewer) (Result, error)
    QueryBatch(ctx context.Context, qs []QuerySpec, v Viewer) []ResultOrError // concurrent, max 8 in flight, per-spec timeout
    Capabilities() Caps
    Freshness(ctx context.Context, ws WorkspaceID) []Freshness
    Rebuild(ctx context.Context, ws WorkspaceID, rollups []string, from, to civil.Date, by UserID) (JobID, error)
}

type Viewer struct {
    WorkspaceID WorkspaceID; UserID *UserID; MemberType string // internal|customer|guest
    ActorType string; TZ *time.Location; Lang string
    PermittedTeams []TeamID; AllTeams bool
    SLATeams []TeamID               // teams where sla.report.read is held
    CustomerScope bool              // analytics.query at scope customer
    Security SecurityScope          // S1
    ShowHiddenCounts bool          // setting security.show_hidden_counts
    LinkID *LinkID; RestrictCustomerID *CustomerID // share-link principal
}

type QuerySpec struct {
    V int; Source string // issues|cycles|sla|time|customers
    Widget string        // distribution|trend|... (registry key; selects planner template)
    Kind string          // widget sub-kind (flow.cfd, sla.compliance ...)
    Metric Metric; Series []Series; GroupBy []string
    Filter FilterAST; GlobalFilters GlobalFilters; BindGlobal []string
    DateRange DateRange; Granularity string; Compare Compare
    Cycle *CycleRef; Limit int; TimeoutMS int; CacheTTLS int
    Options map[string]any
}

type Result struct {
    V int; AsOf time.Time; Stale bool
    Series []SeriesOut; Groups []GroupOut; Table *TableOut; Scalar *ScalarOut
    VisibleCount int64; HiddenCount *int64; Hidden HiddenInfo
    Approximate bool; Meta Meta
}
type HiddenInfo struct{ State string /*shown|off|unavailable|not_applicable*/; Reason *string; Basis HiddenBasis }

// Adapter contract (section 8.9): engine-agnostic plan IR executed by a Store.
type Store interface {
    Name() string
    Run(ctx context.Context, p Plan) (RowSet, error)
    Freshness(ctx context.Context, ws WorkspaceID) ([]Freshness, error)
    Caps() Caps
}
```

```go
package dashboards // internal/dashboards/service.go
type Service interface {
    List(ctx, v Viewer, f ListFilter, page Page) ([]Dashboard, PageInfo, error)
    Get(ctx, v Viewer, id DashboardID) (Dashboard, []Widget, error)
    Create(ctx, v Viewer, in CreateInput) (Dashboard, error)
    Clone(ctx, v Viewer, src DashboardID, via string) (Dashboard, error)
    ApplyPreset(ctx, ws WorkspaceID, key string) error                 // called by 03 blueprint apply; idempotent
    ProvisionTemplates(ctx, ws WorkspaceID, user UserID, roleIDs []RoleID) error // idempotent; first sign-in + role_assignment.created
    Data(ctx, v Viewer, id DashboardID, g GlobalFilters, only []WidgetID) (DashboardData, error)
}
```

REST: section 4. Events/webhooks: section 5. Store entities: `dashboard`, `dashboard_widget` (sync store, section 9).

## 3. Data

### 3.1 Tables used (all defined in `data-model/04-planning-views-content.md`; none redefined here)

| Table | Section | Use |
|---|---|---|
| `dashboards`, `dashboard_widgets`, `dashboard_shares`, `dashboard_schedules`, `dashboard_schedule_runs`, `dashboard_role_templates` | 11.1-11.4, 11.7 | CRUD, schedules, templates |
| `share_links` | 8.1 | `target_type='dashboard'`, `purpose in ('share','tv')` |
| `daily_issue_stats`, `daily_issue_stats_team`, `daily_issue_stats_by_label`, `daily_issue_stats_by_customer`, `daily_issue_level_counts`, `sla_stats_daily`, `daily_time_stats`, `cycle_snapshots`, `project_snapshots`, `analytics_watermarks`, `analytics_cache` | 5.10, 6.2, 12.1-12.10 | rollups |
| `planning_events` (`entity_kind='dashboard'`) | 14a | history |
| `favorites`, `user_prefs` | 10.1 / 03 3.34 | favorite, set as home |
| read-only: `issues`, `issue_events`, `issue_sla`, `worklogs`, `cycles`, `customers`, `statuses` | 02/03/05 | rollup sources, live queries |

Roles: `draqen_app` (reads rollups, full CRUD on dashboard tables), `draqen_rollup` (sole writer of rollup tables, section 8.3), `draqen_system` (`planning.claim_due_schedules`), `draqen_reporting` + per-credential login roles (section 8.8).

**R2-S11 (and R3B-S5: scheduled dashboards follow scheduled exports, restricted figures excluded):** `security.show_hidden_counts` defaults to **false** at launch; the hidden envelope therefore reports `state='off'` and `hidden_count=null` on every widget, KPI tile and CSV export, and no widget renders a "restricted (not visible to you)" annotation.

Settings consumed (04 section 4 + 03): `dashboards.max_widgets`, `dashboards.max_per_user`, `analytics.today_refresh_s`, `security.show_hidden_counts`, `share.default_expiry_days`, `share.max_expiry_days`, `customers.currency`, `customers.fx_rates`, `workspace_regional.timezone`.

### 3.2 Requests (new columns, indexes, tables; owners must accept, defaults used meanwhile)

| ID | Owner | Request | Reason |
|---|---|---|---|
| R-F23-1 | 04 | New table `bi_credentials` (full DDL in 8.8): `id, workspace_id, label, role_name, created_by_id, expires_at, allowed_cidrs cidr[], include_restricted bool, revoked_at, last_used_at, ...` | BI credentials list/rotate/revoke; not in 04 today |
| R-F23-2 | 04 | `dashboard_schedules` add `lang text null` (render language, null = run-as user's), `consecutive_failures int not null default 0`, `last_status text null` | auto-disable after 3 failures, localized renders |
| R-F23-3 | 04 | `dashboard_schedule_runs` add `scheduled_for timestamptz not null`, `bytes int null`, `widgets_total int not null default 0`, `hidden_state text null` (idempotency uniqueness is carried by `jobs.idempotency_key`, a unique index cannot include the partition key) | run history UI, event payload |
| R-F23-4 | 04 | Index `dashboards (workspace_id, system_key) where kind in ('builtin','template')` already unique; add partial index `dashboard_role_templates (workspace_id, dashboard_id)` for delete cascade | template delete |
| R-F23-5 | 02 | Partial index `ix_issues_started_age (workspace_id, team_id, started_at) where status_category = 'started' and deleted_at is null and archived_at is null` | `flow.aging` live query |
| R-F23-6 | 03 | Register settings: `dashboards.min_refresh_s` (int, default 30, workspace), `dashboards.link_min_refresh_s` (int, default 60), `dashboards.link_cache_ttl_s` (int, default 60, per-token result cache, N15 a), `dashboards.link_widget_timeout_ms` (int, default 5000), `reports.allow_external_emails` (bool, default false), `reports.max_recipients` (int, default 50), `bi.expose_user_names` (bool, default false), `bi.max_credentials` (int, default 5) | limits |
| R-F23-7 | 06 | Job kind `analytics_rebuild` added to `job.started.kind` enum (`report_render` exists); role `draqen_bi_admin` (CREATEROLE, NOLOGIN, no superuser) owning `reporting` schema; function grants of 8.8 | BI provisioning |
| R-F23-8 | 05 | Service interfaces `customers.NamesByIDs`, `customers.HealthDistribution`, `csat.Summary` (signatures in 2.1) | customer widget |
| R-F23-9 | 01 | Token kind `render` (JWT signed by API, claims `{ws, sub=run_as_user, dashboard_id, jti, exp<=5m, scope:'dashboard.render'}`), valid only on `GET /v1/dashboards/{id}`, `POST /v1/dashboards/{id}/data`, `GET /v1/analytics/capabilities`; single use per `jti`; `app.actor_type='user'` with `source='report_render'` in logs | headless render without cookies |
| R-F23-10 | 06 | `retention_policies` keys already exist (`planning.dashboard_schedule_runs` 90 d, `planning.report_files` 30 d, `analytics.rollups` 800 d); add `planning.bi_credentials` (revoked rows 180 d) | |

### 3.3 Migration ordering note
Applies after 04 migrations 001-095 and S1 migration 064 (rollup `security_level_id` columns). New: `planning/096_bi_credentials.sql` (R-F23-1), `planning/097_reporting_schema.sql` (views, `role_workspace`, grants), `planning/098_dashboards_schedule_cols.sql` (R-F23-2/3). Rollup table creation, partitions and RLS are 04's (`planning/05x`-`06x`); this feature adds no change to them. Builtin and template dashboard rows are seeded by `ApplyPreset` at blueprint application, never by migration.

## 4. API contract

Rules for all operations: JSON snake_case, errors `application/problem+json` (12 section 7), `X-Request-Id`. Pagination `first/after` (max 250) on lists. `Idempotency-Key` honoured 24 h on POST. Optimistic concurrency: `expected_version` in body or `If-Match: <version>` on PATCH/PUT; mismatch returns `409 conflict` with current object. **`gate_failed` is never returned** (no issue transitions). Extra codes: `entitlement_required` (402, `feature`), `widget_limit_exceeded` (422), `dashboard_limit_exceeded` (422), `invalid_spec` (400, `fields[]`), `analytics_timeout` (504), `cost_exceeded` (429), `dashboard_not_link_safe` (422, `widget_ids[]`), `feature_not_enabled` (422), `unsafe_recipient` (422), `use_export` (422). Rate-limit cost points: CRUD 5, list 1 + 0.1/row, analytics query 40, batch/dashboard data 40 per widget (cap 10,000), CSV 200, BI credential ops 20. Filters use the AST of `12-api-conventions.md` section 5.

Permissions summary: read `dashboard.read`; create `dashboard.create`; edit/layout/widgets `dashboard.edit` (non-owner needs edit share or non-`own_only` grant: Owner, Admin); delete `dashboard.delete`; shares `dashboard.share`; links/TV `dashboard.share_link.manage` + entitlement `share_links`; schedules `dashboard.schedule.manage` + `scheduled_reports`; query `analytics.query`; CSV `export.view` + `dashboard.read`; rebuild `analytics.rebuild`; templates `dashboard.template.manage`; BI `bi.access.manage` + `bi_access`. Widget types `flow`, `sla`, `customer`, `time` need entitlement `dashboards_adv`.

```yaml
# contract/dashboards.yaml  (module: dashboards + analytics + bi)
openapi: 3.1.0
info: {title: Draqen dashboards and analytics, version: 1.0.0}
paths:
  /v1/dashboards:
    get:
      operationId: listDashboards
      summary: Dashboards visible to the caller (own, shared, builtin, team/workspace scope)
      x-permission: dashboard.read
      x-entitlement: dashboards
      x-rate-cost: "1 + 0.1/row"
      parameters:
        - {name: scope, in: query, schema: {type: string, enum: [mine, shared, team, workspace, builtin]}}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: q, in: query, schema: {type: string, maxLength: 120}}
        - {name: favorite, in: query, schema: {type: boolean}}
        - {name: include_archived, in: query, schema: {type: boolean}}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
        - {name: after, in: query, schema: {type: string}}
        - {name: order_by, in: query, schema: {type: string, enum: [sort_key, updated_at, name], default: sort_key}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardPage'}}}}
        "403": {$ref: 'common.yaml#/components/responses/Forbidden'}
    post:
      operationId: createDashboard
      x-permission: dashboard.create
      x-entitlement: dashboards
      x-rate-cost: 5
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/DashboardCreate'}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardEnvelope'}}}}
        "422": {description: dashboard_limit_exceeded or validation_failed, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/dashboards/{id}:
    parameters: [{$ref: '#/components/parameters/DashboardId'}]
    get:
      operationId: getDashboard
      summary: Dashboard with its widgets (definitions only, no data)
      x-permission: dashboard.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardDetail'}}}}
        "404": {$ref: 'common.yaml#/components/responses/NotFound'}
    patch:
      operationId: updateDashboard
      summary: Rename, scope, global filter defaults, refresh_s, tv flag. Builtin rows are read-only (403 builtin_readonly)
      x-permission: dashboard.edit
      x-rate-cost: 5
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/DashboardPatch'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardEnvelope'}}}}
        "409": {$ref: 'common.yaml#/components/responses/Conflict'}
    delete:
      operationId: deleteDashboard
      summary: Soft delete (30 d trash); revokes its share links and disables its schedules
      x-permission: dashboard.delete
      responses:
        "204": {description: deleted}
  /v1/dashboards/{id}/restore:
    post:
      operationId: restoreDashboard
      x-permission: dashboard.delete
      parameters: [{$ref: '#/components/parameters/DashboardId'}]
      responses:
        "200": {description: restored (links stay revoked, schedules stay disabled), content: {application/json: {schema: {$ref: '#/components/schemas/DashboardEnvelope'}}}}
  /v1/dashboards/{id}/duplicate:
    post:
      operationId: duplicateDashboard
      x-permission: dashboard.create
      parameters: [{$ref: '#/components/parameters/DashboardId'}]
      requestBody:
        content: {application/json: {schema: {type: object, properties: {name: {type: string}, copy_again: {type: boolean, default: false}}}}}
      responses:
        "201": {description: created clone (or the existing clone of a builtin/template, status 200 with header X-Existing-Clone true), content: {application/json: {schema: {$ref: '#/components/schemas/DashboardEnvelope'}}}}
  /v1/dashboards/{id}/layout:
    put:
      operationId: putDashboardLayout
      summary: Move/resize many widgets atomically (editor save)
      x-permission: dashboard.edit
      parameters: [{$ref: '#/components/parameters/DashboardId'}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/LayoutUpdate'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardDetail'}}}}
        "409": {$ref: 'common.yaml#/components/responses/Conflict'}
        "422": {description: overlap or bounds, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/dashboards/{id}/widgets:
    parameters: [{$ref: '#/components/parameters/DashboardId'}]
    get:
      operationId: listWidgets
      x-permission: dashboard.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Widget'}}}}}}}
    post:
      operationId: createWidget
      x-permission: dashboard.edit
      x-entitlement: "dashboards (types distribution,trend,burndown,velocity,filter_list,kpi); dashboards_adv (flow,sla,customer,time)"
      x-rate-cost: 5
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/WidgetCreate'}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Widget'}}}}
        "402": {$ref: 'common.yaml#/components/responses/EntitlementRequired'}
        "422": {description: widget_limit_exceeded, invalid_spec, validation_failed, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/dashboards/{id}/widgets/{widget_id}:
    parameters: [{$ref: '#/components/parameters/DashboardId'}, {$ref: '#/components/parameters/WidgetId'}]
    patch:
      operationId: updateWidget
      x-permission: dashboard.edit
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/WidgetPatch'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Widget'}}}}
        "409": {$ref: 'common.yaml#/components/responses/Conflict'}
    delete:
      operationId: deleteWidget
      x-permission: dashboard.edit
      responses:
        "204": {description: deleted}
  /v1/dashboards/{id}/data:
    post:
      operationId: getDashboardData
      summary: Evaluate all (or selected) widgets in one round trip with the given global filters
      x-permission: analytics.query
      x-rate-cost: "40 per widget, cap 10000"
      parameters: [{$ref: '#/components/parameters/DashboardId'}, {name: If-None-Match, in: header, schema: {type: string}}]
      requestBody:
        content: {application/json: {schema: {$ref: '#/components/schemas/DashboardDataRequest'}}}
      responses:
        "200": {description: per-widget results; widget errors are inline, never fail the whole call, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardData'}}}}
        "304": {description: nothing changed since ETag}
  /v1/dashboards/{id}/widgets/{widget_id}/csv:
    get:
      operationId: exportWidgetCsv
      summary: CSV of one widget (visible rows only). include=totals returns the totals file; Accept text/csv returns X-Visible-Count / X-Hidden-Count headers
      x-permission: export.view
      x-rate-cost: 200
      parameters:
        - {$ref: '#/components/parameters/DashboardId'}
        - {$ref: '#/components/parameters/WidgetId'}
        - {name: include, in: query, schema: {type: string, enum: [totals]}}
        - {name: global_filters, in: query, schema: {type: string, description: url-encoded JSON GlobalFilters}}
        - {name: bom, in: query, schema: {type: boolean, default: false}}
        - {name: limit, in: query, schema: {type: integer, maximum: 10000, default: 10000}}
      responses:
        "200": {description: csv, content: {text/csv: {schema: {type: string}}, application/zip: {schema: {type: string, format: binary}}}}
        "422": {description: use_export when more than 10000 rows are requested, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/dashboards/{id}/share:
    parameters: [{$ref: '#/components/parameters/DashboardId'}]
    get:
      operationId: listDashboardShares
      x-permission: dashboard.share
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DashboardShare'}}}}}}}
    put:
      operationId: putDashboardShares
      summary: Replace the grant set (diff emits dashboard.shared). target_type customer is rejected with feature_not_enabled (D-F23-4)
      x-permission: dashboard.share
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [grants], properties: {grants: {type: array, maxItems: 200, items: {$ref: '#/components/schemas/ShareGrant'}}, expected_version: {type: integer}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DashboardShare'}}}}}}}
  /v1/dashboards/{id}/share-links:
    parameters: [{$ref: '#/components/parameters/DashboardId'}]
    get:
      operationId: listDashboardShareLinks
      x-permission: dashboard.share_link.manage
      responses:
        "200": {description: ok (token never returned again; prefix only), content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ShareLink'}}}}}}}
    post:
      operationId: createDashboardShareLink
      summary: Create a share link or a TV token (purpose=tv). Token is returned once in `url`
      x-permission: dashboard.share_link.manage
      x-entitlement: share_links (mode public_snapshot also public_snapshot)
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ShareLinkCreate'}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/ShareLinkCreated'}}}}
        "422": {description: dashboard_not_link_safe or limit, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/dashboards/{id}/share-links/{link_id}:
    delete:
      operationId: revokeDashboardShareLink
      x-permission: dashboard.share_link.manage
      parameters: [{$ref: '#/components/parameters/DashboardId'}, {name: link_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "204": {description: revoked}
  /v1/share/{token}/dashboard:
    get:
      operationId: getSharedDashboard
      summary: Edge, no Authorization. Guest principal; definitions of the dashboard (or the TV playlist) with widgets the guest may see
      security: []
      x-rate-limit: "60/min per token, unauthenticated 600/h per IP"
      parameters: [{name: token, in: path, required: true, schema: {type: string}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/SharedDashboard'}}}}
        "404": {$ref: 'common.yaml#/components/responses/NotFound'}
  /v1/share/{token}/data:
    post:
      operationId: getSharedDashboardData
      security: []
      x-rate-limit: "60/min per token"
      parameters: [{name: token, in: path, required: true, schema: {type: string}}, {name: If-None-Match, in: header, schema: {type: string}}]
      requestBody:
        content: {application/json: {schema: {$ref: '#/components/schemas/DashboardDataRequest'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DashboardData'}}}}
        "304": {description: unchanged}
        "404": {$ref: 'common.yaml#/components/responses/NotFound'}
  /v1/dashboards/{id}/schedules:
    parameters: [{$ref: '#/components/parameters/DashboardId'}]
    get:
      operationId: listSchedules
      x-permission: dashboard.schedule.manage
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Schedule'}}}}}}}
    post:
      operationId: createSchedule
      x-permission: dashboard.schedule.manage
      x-entitlement: scheduled_reports
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ScheduleCreate'}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Schedule'}}}}
        "422": {description: unsafe_recipient, invalid cron, interval under 1 h, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/dashboards/{id}/schedules/{schedule_id}:
    parameters: [{$ref: '#/components/parameters/DashboardId'}, {name: schedule_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      operationId: updateSchedule
      x-permission: dashboard.schedule.manage
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/SchedulePatch'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Schedule'}}}}
        "409": {$ref: 'common.yaml#/components/responses/Conflict'}
    delete:
      operationId: deleteSchedule
      x-permission: dashboard.schedule.manage
      responses:
        "204": {description: deleted}
  /v1/dashboards/{id}/schedules/{schedule_id}/run:
    post:
      operationId: runScheduleNow
      summary: Enqueue an immediate run (counts toward the 1/min per schedule limit)
      x-permission: dashboard.schedule.manage
      x-rate-cost: 50
      parameters: [{$ref: '#/components/parameters/DashboardId'}, {name: schedule_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "202": {description: queued, content: {application/json: {schema: {$ref: '#/components/schemas/ScheduleRun'}}}}
  /v1/dashboards/{id}/schedules/{schedule_id}/runs:
    get:
      operationId: listScheduleRuns
      x-permission: dashboard.schedule.manage
      parameters:
        - {$ref: '#/components/parameters/DashboardId'}
        - {name: schedule_id, in: path, required: true, schema: {type: string, format: uuid}}
        - {name: first, in: query, schema: {type: integer, maximum: 250, default: 50}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ScheduleRun'}}, page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}}}}}}
  /v1/dashboard-templates:
    get:
      operationId: listDashboardTemplates
      x-permission: dashboard.template.manage
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/RoleTemplate'}}}}}}}
    post:
      operationId: createDashboardTemplate
      summary: Promote a dashboard to a role template (kind=template clone) and map roles
      x-permission: dashboard.template.manage
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/RoleTemplateCreate'}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/RoleTemplate'}}}}
  /v1/dashboard-templates/{id}:
    patch:
      operationId: updateDashboardTemplate
      summary: Change role mapping, auto_provision, set_as_home; widget edits go through the dashboard endpoints
      x-permission: dashboard.template.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/RoleTemplatePatch'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/RoleTemplate'}}}}
    delete:
      operationId: deleteDashboardTemplate
      x-permission: dashboard.template.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "204": {description: deleted; already provisioned copies stay}
  /v1/analytics/query:
    post:
      operationId: analyticsQuery
      x-permission: analytics.query
      x-entitlement: dashboards
      x-rate-cost: 40
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/QuerySpec'}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/QueryResult'}}}}
        "400": {description: invalid_spec, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
        "402": {$ref: 'common.yaml#/components/responses/EntitlementRequired'}
        "504": {description: analytics_timeout, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/analytics/query/batch:
    post:
      operationId: analyticsQueryBatch
      x-permission: analytics.query
      x-rate-cost: "40 per spec, max 30 specs"
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [queries], properties: {queries: {type: array, minItems: 1, maxItems: 30, items: {$ref: '#/components/schemas/QuerySpec'}}}}}}
      responses:
        "200": {description: results in order; errors inline, content: {application/json: {schema: {type: object, properties: {results: {type: array, items: {$ref: '#/components/schemas/QueryResultOrError'}}}}}}}
  /v1/analytics/capabilities:
    get:
      operationId: analyticsCapabilities
      summary: Widget registry (types, JSON Schemas of config, dimensions per source, aggs, entitlement flags) for the editor
      x-permission: dashboard.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Capabilities'}}}}
  /v1/analytics/freshness:
    get:
      operationId: analyticsFreshness
      x-permission: dashboard.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Freshness'}}}}}}}
  /v1/analytics/rebuild:
    post:
      operationId: analyticsRebuild
      summary: Rebuild rollups for a date range (chunked 7 days, resumable). Max range 800 days; one active rebuild per workspace
      x-permission: analytics.rebuild
      x-rate-cost: 500
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/RebuildRequest'}}}
      responses:
        "202": {description: queued, content: {application/json: {schema: {type: object, properties: {job_id: {type: string, format: uuid}}}}}}
        "409": {description: rebuild already running}
  /v1/bi/credentials:
    get:
      operationId: listBiCredentials
      x-permission: bi.access.manage
      x-entitlement: bi_access
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {endpoint: {$ref: '#/components/schemas/BiEndpoint'}, nodes: {type: array, items: {$ref: '#/components/schemas/BiCredential'}}}}}}}
    post:
      operationId: createBiCredential
      summary: Create a login role bound to this workspace. Password returned once
      x-permission: bi.access.manage
      x-entitlement: bi_access
      x-rate-cost: 20
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/BiCredentialCreate'}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/BiCredentialCreated'}}}}
        "422": {description: bi.max_credentials reached, include_restricted without security.level.override, content: {application/problem+json: {schema: {$ref: 'common.yaml#/components/schemas/Problem'}}}}
  /v1/bi/credentials/{id}/rotate:
    post:
      operationId: rotateBiCredential
      x-permission: bi.access.manage
      x-entitlement: bi_access
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "200": {description: new password returned once; old password invalid at once, content: {application/json: {schema: {$ref: '#/components/schemas/BiCredentialCreated'}}}}
  /v1/bi/credentials/{id}:
    delete:
      operationId: revokeBiCredential
      summary: NOLOGIN the role and terminate its sessions
      x-permission: bi.access.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "204": {description: revoked}
  /v1/bi/schema:
    get:
      operationId: getBiSchema
      summary: Documented views and columns of the reporting schema (for the admin page and docs)
      x-permission: bi.access.manage
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {views: {type: array, items: {type: object, properties: {name: {type: string}, description: {type: string}, columns: {type: array, items: {type: object, properties: {name: {type: string}, type: {type: string}, description: {type: string}}}}}}}}}}}}
components:
  parameters:
    DashboardId: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    WidgetId: {name: widget_id, in: path, required: true, schema: {type: string, format: uuid}}
  schemas:
    GlobalFilters:
      type: object
      additionalProperties: false
      properties:
        v: {type: integer, const: 1}
        team: {type: array, maxItems: 50, items: {type: string, format: uuid}}
        project: {type: array, maxItems: 50, items: {type: string, format: uuid}}
        assignee: {type: array, maxItems: 50, items: {type: string, description: "uuid or the literal me"}}
        customer: {type: array, maxItems: 50, items: {type: string, format: uuid}}
        label: {type: array, maxItems: 50, items: {type: string, format: uuid}}
        date_range: {$ref: '#/components/schemas/DateRange'}
    DateRange:
      oneOf:
        - type: object
          required: [preset]
          properties: {preset: {type: string, enum: [last_7d, last_30d, last_90d, this_week, this_month, this_cycle, last_cycle, ytd, last_12m]}}
        - type: object
          required: [from, to]
          properties: {from: {type: string, format: date}, to: {type: string, format: date}}
    Dashboard:
      type: object
      required: [id, name, kind, scope, version, widget_count, refresh_s, created_at, updated_at]
      properties:
        id: {type: string, format: uuid}
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: [string, "null"]}
        kind: {type: string, enum: [builtin, custom, template]}
        system_key: {type: [string, "null"]}
        scope: {type: string, enum: [personal, team, workspace]}
        team_id: {type: [string, "null"], format: uuid}
        owner_id: {type: [string, "null"], format: uuid}
        cloned_from_id: {type: [string, "null"], format: uuid}
        layout: {type: object, properties: {v: {const: 1}, cols: {const: 12}, row_height: {type: integer}, compact: {type: string, enum: [vertical, none]}}}
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        refresh_s: {type: integer, enum: [0, 30, 60, 300]}
        widget_count: {type: integer}
        is_tv_ready: {type: boolean}
        is_favorite: {type: boolean}
        my_permission: {type: string, enum: [view, edit, owner]}
        version: {type: integer}
        archived_at: {type: [string, "null"], format: date-time}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    DashboardCreate:
      type: object
      required: [name]
      properties:
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: string}
        scope: {type: string, enum: [personal, team, workspace], default: personal}
        team_id: {type: string, format: uuid}
        from_preset: {type: string, description: "system_key of a builtin or template to copy widgets from"}
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        refresh_s: {type: integer, enum: [0, 30, 60, 300], default: 300}
    DashboardPatch:
      type: object
      properties:
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: [string, "null"]}
        scope: {type: string, enum: [personal, team, workspace]}
        team_id: {type: [string, "null"], format: uuid}
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        refresh_s: {type: integer, enum: [0, 30, 60, 300]}
        is_tv_ready: {type: boolean}
        sort_key: {type: string}
        expected_version: {type: integer}
    DashboardEnvelope:
      type: object
      properties: {success: {type: boolean}, dashboard: {$ref: '#/components/schemas/Dashboard'}, last_sync_id: {type: integer}}
    DashboardDetail:
      type: object
      properties:
        dashboard: {$ref: '#/components/schemas/Dashboard'}
        widgets: {type: array, items: {$ref: '#/components/schemas/Widget'}}
        last_sync_id: {type: integer}
    DashboardPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Dashboard'}}, page_info: {$ref: 'common.yaml#/components/schemas/PageInfo'}}
    Widget:
      type: object
      required: [id, dashboard_id, type, x, y, w, h, config, version]
      properties:
        id: {type: string, format: uuid}
        dashboard_id: {type: string, format: uuid}
        type: {type: string, enum: [distribution, trend, burndown, velocity, flow, sla, filter_list, customer, time, kpi]}
        title: {type: [string, "null"], maxLength: 120}
        x: {type: integer, minimum: 0, maximum: 11}
        y: {type: integer, minimum: 0}
        w: {type: integer, minimum: 1, maximum: 12}
        h: {type: integer, minimum: 1, maximum: 24}
        config: {type: object, description: "schema per type in /v1/analytics/capabilities; always carries v"}
        config_schema_version: {type: integer}
        cache_ttl_s: {type: integer, minimum: 0, maximum: 3600, default: 60}
        timeout_ms: {type: integer, minimum: 500, maximum: 10000, default: 4000}
        locked: {type: [string, "null"], enum: [entitlement, permission, null], description: "set on read when the caller cannot see data for this widget"}
        version: {type: integer}
    WidgetCreate:
      type: object
      required: [type, x, y, w, h, config]
      properties:
        type: {type: string, enum: [distribution, trend, burndown, velocity, flow, sla, filter_list, customer, time, kpi]}
        title: {type: string, maxLength: 120}
        x: {type: integer}
        y: {type: integer}
        w: {type: integer}
        h: {type: integer}
        config: {type: object}
        cache_ttl_s: {type: integer}
        timeout_ms: {type: integer}
        expected_dashboard_version: {type: integer}
    WidgetPatch:
      type: object
      properties:
        title: {type: [string, "null"]}
        config: {type: object}
        cache_ttl_s: {type: integer}
        timeout_ms: {type: integer}
        x: {type: integer}
        y: {type: integer}
        w: {type: integer}
        h: {type: integer}
        expected_version: {type: integer}
    LayoutUpdate:
      type: object
      required: [items, expected_version]
      properties:
        expected_version: {type: integer, description: dashboard version}
        items: {type: array, maxItems: 30, items: {type: object, required: [widget_id, x, y, w, h], properties: {widget_id: {type: string, format: uuid}, x: {type: integer}, y: {type: integer}, w: {type: integer}, h: {type: integer}}}}
    DashboardDataRequest:
      type: object
      properties:
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        widget_ids: {type: array, maxItems: 30, items: {type: string, format: uuid}}
        playlist_index: {type: integer, description: "share/TV tokens only"}
        force: {type: boolean, default: false, description: "bypass cache; rate-limited to 1 per 10 s per dashboard per user"}
    DashboardData:
      type: object
      properties:
        etag: {type: string}
        as_of: {type: string, format: date-time}
        widgets: {type: array, items: {type: object, required: [widget_id, status], properties: {widget_id: {type: string, format: uuid}, status: {type: string, enum: [ok, error, locked]}, result: {$ref: '#/components/schemas/QueryResult'}, error: {type: object, properties: {code: {type: string}, message: {type: string}}}}}}
        freshness: {type: array, items: {$ref: '#/components/schemas/Freshness'}}
    QuerySpec:
      type: object
      required: [v, source]
      properties:
        v: {type: integer, const: 1}
        source: {type: string, enum: [issues, cycles, sla, time, customers]}
        widget: {type: string}
        kind: {type: string}
        metric:
          type: object
          properties:
            agg: {type: string, enum: [count, sum, avg, p50, p85, p90, p95, min, max]}
            field: {type: [string, "null"], enum: [estimate, lead_time, cycle_time, logged_s, elapsed_s, null]}
        series: {type: array, maxItems: 4, items: {type: object, required: [key], properties: {key: {type: string, enum: [open, stock, created, started, completed, canceled, reopened]}}}}
        group_by: {type: array, maxItems: 2, items: {type: string}}
        filter: {type: object, description: filter AST v1}
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        bind_global: {type: array, items: {type: string, enum: [team, project, assignee, customer, label, date_range]}}
        date_range: {$ref: '#/components/schemas/DateRange'}
        granularity: {type: string, enum: [day, week, month]}
        timezone: {type: string}
        compare: {type: object, properties: {mode: {type: string, enum: [none, previous_period, previous_year]}}}
        cycle: {type: string, description: "current | last | <uuid>"}
        limit: {type: integer, minimum: 1, maximum: 1000, default: 50}
        timeout_ms: {type: integer, minimum: 500, maximum: 10000, default: 4000}
        options: {type: object}
    Hidden:
      type: object
      required: [state]
      properties:
        state: {type: string, enum: [shown, off, unavailable, not_applicable]}
        reason: {type: [string, "null"], enum: [sensitive_dimension, cost, null]}
        basis: {type: object, properties: {measure: {type: string}, as_of: {type: string, format: date}}}
    QueryResult:
      type: object
      required: [v, as_of, stale, visible_count, hidden_count, hidden]
      properties:
        v: {const: 1}
        as_of: {type: string, format: date-time}
        stale: {type: boolean}
        approximate: {type: boolean}
        series: {type: array, items: {type: object, properties: {key: {type: string}, points: {type: array, items: {type: object, properties: {t: {type: string}, v: {type: number}}}}, compare: {type: array, items: {type: object, properties: {t: {type: string}, v: {type: number}}}}}}}
        groups: {type: array, items: {type: object, properties: {key: {type: string}, label: {type: string}, v: {type: number}, compare: {type: number}, drill: {type: object, description: "filter AST fragment for drill-down"}}}}
        table: {type: object, properties: {columns: {type: array, items: {type: object, properties: {key: {type: string}, type: {type: string}}}}, rows: {type: array, items: {type: array, items: {}}}}}
        scalar: {type: object, properties: {value: {type: number}, compare: {type: number}, unit: {type: string}}}
        visible_count: {type: integer, format: int64}
        hidden_count: {type: [integer, "null"], format: int64}
        hidden: {$ref: '#/components/schemas/Hidden'}
        meta: {type: object, properties: {rollup: {type: string}, cache: {type: string, enum: [hit, miss, bypass, stale]}, rows_scanned: {type: integer}, exec_ms: {type: integer}, live_levels: {type: integer}}}
    QueryResultOrError:
      oneOf:
        - {$ref: '#/components/schemas/QueryResult'}
        - type: object
          required: [error]
          properties: {error: {type: object, properties: {code: {type: string}, message: {type: string}}}}
    Capabilities:
      type: object
      properties:
        adapter: {type: string}
        widget_types: {type: array, items: {type: object, properties: {type: {type: string}, entitlement: {type: string}, requires: {type: array, items: {type: string}}, guest_safe: {type: boolean}, config_schema: {type: object}, sources: {type: array, items: {type: string}}, bind_global: {type: array, items: {type: string}}, default_size: {type: object, properties: {w: {type: integer}, h: {type: integer}}}, csv_columns: {type: array, items: {type: string}}}}}
        dimensions: {type: object, additionalProperties: {type: array, items: {type: string}}}
    Freshness:
      type: object
      properties: {rollup: {type: string}, last_ok_at: {type: [string, "null"], format: date-time}, lag_s: {type: [integer, "null"]}, status: {type: string, enum: [idle, running, error]}, stale: {type: boolean}}
    RebuildRequest:
      type: object
      required: [from, to]
      properties:
        rollups: {type: array, items: {type: string, enum: [daily_issue_stats, daily_issue_stats_team, daily_issue_stats_by_label, daily_issue_stats_by_customer, daily_issue_level_counts, daily_time_stats, sla_stats_daily, cycle_snapshots, project_snapshots]}}
        from: {type: string, format: date}
        to: {type: string, format: date}
    ShareGrant:
      type: object
      required: [target_type, permission]
      properties:
        target_type: {type: string, enum: [user, group, role, team, workspace, customer]}
        target_id: {type: [string, "null"], format: uuid}
        permission: {type: string, enum: [view, edit]}
    DashboardShare:
      allOf:
        - {$ref: '#/components/schemas/ShareGrant'}
        - type: object
          properties: {id: {type: string, format: uuid}, created_at: {type: string, format: date-time}}
    ShareLinkCreate:
      type: object
      required: [expires_at]
      properties:
        purpose: {type: string, enum: [share, tv], default: share}
        mode: {type: string, enum: [live, public_snapshot], default: live}
        expires_at: {type: string, format: date-time}
        restrict_customer_id: {type: [string, "null"], format: uuid}
        restrict_mode: {type: string, enum: [visibility, login], default: visibility}
        snapshot_refresh_interval_s: {type: [integer, "null"], minimum: 300}
        config:
          type: object
          additionalProperties: false
          properties:
            v: {const: 1}
            playlist: {type: array, maxItems: 10, items: {type: object, required: [dashboard_id, seconds], properties: {dashboard_id: {type: string, format: uuid}, seconds: {type: integer, minimum: 10, maximum: 600}}}}
            large_type: {type: boolean}
            global_filters: {$ref: '#/components/schemas/GlobalFilters'}
            skip_unsafe_widgets: {type: boolean, default: false}
            hide_fields: {type: array, items: {type: string}}
    ShareLink:
      type: object
      properties: {id: {type: string, format: uuid}, purpose: {type: string}, mode: {type: string}, token_prefix: {type: string}, expires_at: {type: string, format: date-time}, revoked_at: {type: [string, "null"], format: date-time}, restrict_customer_id: {type: [string, "null"]}, access_count: {type: integer}, last_accessed_at: {type: [string, "null"], format: date-time}, config: {type: object}, created_by_id: {type: string, format: uuid}, created_at: {type: string, format: date-time}}
    ShareLinkCreated:
      allOf:
        - {$ref: '#/components/schemas/ShareLink'}
        - type: object
          properties: {url: {type: string, description: "shown once; /s/<token> or /tv/<token>"}}
    SharedDashboard:
      type: object
      properties: {purpose: {type: string}, refresh_s: {type: integer}, playlist: {type: array, items: {type: object, properties: {dashboard: {$ref: '#/components/schemas/Dashboard'}, widgets: {type: array, items: {$ref: '#/components/schemas/Widget'}}, seconds: {type: integer}}}}, large_type: {type: boolean}, expires_at: {type: string, format: date-time}}
    Recipients:
      type: object
      properties:
        v: {const: 1}
        users: {type: array, items: {type: string, format: uuid}}
        groups: {type: array, items: {type: string, format: uuid}}
        emails: {type: array, items: {type: string, format: email}}
        slack_channel_route_ids: {type: array, items: {type: string, format: uuid}}
        teams_channel_route_ids: {type: array, items: {type: string, format: uuid}}
    ScheduleCreate:
      type: object
      required: [cron, timezone, format, recipients]
      properties:
        name: {type: string, maxLength: 120}
        cron: {type: string, description: "5-field, min interval 1 h"}
        timezone: {type: string}
        format: {type: string, enum: [png, pdf, csv]}
        recipients: {$ref: '#/components/schemas/Recipients'}
        widget_ids: {type: [array, "null"], items: {type: string, format: uuid}}
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        run_as_user_id: {type: string, format: uuid, description: "default caller; changing to another user requires dashboard.schedule.manage at workspace scope"}
        lang: {type: [string, "null"]}
        is_enabled: {type: boolean, default: true}
    SchedulePatch:
      type: object
      properties:
        name: {type: string}
        cron: {type: string}
        timezone: {type: string}
        format: {type: string, enum: [png, pdf, csv]}
        recipients: {$ref: '#/components/schemas/Recipients'}
        widget_ids: {type: [array, "null"], items: {type: string, format: uuid}}
        global_filters: {$ref: '#/components/schemas/GlobalFilters'}
        run_as_user_id: {type: string, format: uuid}
        lang: {type: [string, "null"]}
        is_enabled: {type: boolean}
        expected_version: {type: integer}
    Schedule:
      allOf:
        - {$ref: '#/components/schemas/ScheduleCreate'}
        - type: object
          properties: {id: {type: string, format: uuid}, dashboard_id: {type: string, format: uuid}, next_run_at: {type: string, format: date-time}, last_run_at: {type: [string, "null"], format: date-time}, last_status: {type: [string, "null"]}, consecutive_failures: {type: integer}, version: {type: integer}, warnings: {type: array, items: {type: string, enum: [recipients_see_run_as_data, run_as_lacks_access]}}}
    ScheduleRun:
      type: object
      properties: {id: {type: string, format: uuid}, schedule_id: {type: string, format: uuid}, status: {type: string, enum: [queued, rendering, sent, failed, skipped]}, scheduled_for: {type: string, format: date-time}, file_id: {type: [string, "null"], format: uuid}, error: {type: [string, "null"]}, duration_ms: {type: [integer, "null"]}, bytes: {type: [integer, "null"]}, created_at: {type: string, format: date-time}}
    RoleTemplateCreate:
      type: object
      required: [dashboard_id, role_ids]
      properties: {dashboard_id: {type: string, format: uuid}, role_ids: {type: array, items: {type: string, format: uuid}}, auto_provision: {type: boolean, default: true}, set_as_home: {type: boolean, default: false}}
    RoleTemplatePatch:
      type: object
      properties: {role_ids: {type: array, items: {type: string, format: uuid}}, auto_provision: {type: boolean}, set_as_home: {type: boolean}, backfill: {type: boolean, description: "provision now to existing holders of the roles"}}
    RoleTemplate:
      type: object
      properties: {id: {type: string, format: uuid}, dashboard: {$ref: '#/components/schemas/Dashboard'}, role_ids: {type: array, items: {type: string, format: uuid}}, auto_provision: {type: boolean}, set_as_home: {type: boolean}, provisioned_count: {type: integer}}
    BiEndpoint:
      type: object
      properties: {host: {type: string}, port: {type: integer}, database: {type: string}, sslmode: {type: string, const: verify-full}, ca_url: {type: string, format: uri}}
    BiCredentialCreate:
      type: object
      required: [label, expires_at]
      properties: {label: {type: string, maxLength: 80}, expires_at: {type: string, format: date-time, description: "max 365 d"}, allowed_cidrs: {type: array, maxItems: 20, items: {type: string}}, include_restricted: {type: boolean, default: false}}
    BiCredential:
      type: object
      properties: {id: {type: string, format: uuid}, label: {type: string}, role_name: {type: string}, expires_at: {type: string, format: date-time}, allowed_cidrs: {type: array, items: {type: string}}, include_restricted: {type: boolean}, revoked_at: {type: [string, "null"], format: date-time}, last_used_at: {type: [string, "null"], format: date-time}, created_by_id: {type: string, format: uuid}, created_at: {type: string, format: date-time}}
    BiCredentialCreated:
      allOf:
        - {$ref: '#/components/schemas/BiCredential'}
        - type: object
          properties: {password: {type: string, description: shown once}, connection_uri: {type: string, description: "postgresql://role:***@host/db?sslmode=verify-full; password placeholder"}}
```

## 5. Events, notifications, webhooks, realtime

**Emitted (catalogue names, `events.md` 3.12 + `addenda/04-events.md`):** `dashboard.created`, `dashboard.updated` (rename, scope, global filters, refresh, **and** layout saves; `changed:["layout"]`, debounced: one event per 60 s per dashboard per actor), `dashboard.deleted`, `dashboard.shared`, `dashboard.cloned`, `dashboard_widget.created|updated|deleted`, `dashboard_schedule.created|updated|deleted`, `report_run.completed`, `report_run.failed`, `share_link.created|revoked|expired|accessed` (resource_type `dashboard`, `tv` = purpose), `rollup.recomputed`, `rollup.failed`.
**New (`addenda/F23-events.md`):** `dashboard.restored`, `report_run.skipped`, `bi_credential.created|rotated|revoked|expired`, `analytics.rebuild_requested`; enum extension `job.started.kind += analytics_rebuild`.
**Consumed:** outbox topic `analytics` (consumer `events-analytics`): `issue.created`, `issue.status_changed`, `issue.deleted`, `issue.restored`, `issue.moved`, `issue.priority_changed`, `issue.type_changed`, `issue.project_changed`, `issue.cycle_changed`, `issue.estimate_changed`, `issue.customer_changed`, `issue.primary_assignee_changed`, `issue.label_added|label_removed`, `issue.security_level_changed`, `issue_sla.set|met|breached|at_risk|stopped|due_changed`, `worklog.created|updated|deleted`, `cycle.started|completed|completion_undone`, `capacity.updated` (consumer `events-rollups`), `security_level.member_added|member_removed|archived` (cache purge). Role: `role_assignment.created`, `member.joined` (template provisioning), `role.deleted`, `group.deleted`, `team.archived`, `member.removed`, `member.deactivated` (cleanup of shares, schedules whose `run_as` left: schedule is disabled and owner notified), `file.deleted` (report files).
**Webhooks:** none (catalogue: Dashboard has no webhook model). **Notifications:** `report_run.failed` -> `system_notice` to schedule creator; `rollup.failed` -> `system_notice` to admins; report delivery email uses the email template `report` (not a notification type). **Realtime:** `dashboard.*` and `dashboard_widget.*` travel on the `ws`/`user` channels as sync invalidations so open editors see "changed by X"; analytics results are **never** pushed. Data freshness chip polls `GET /v1/analytics/freshness` every 60 s only while the Data freshness panel is open.

## 6. Permissions and visibility

| Operation | Atom (scope) | Notes |
|---|---|---|
| List/open/TV (logged in) | `dashboard.read` (workspace/team) | rows: own personal + scope `workspace` + scope `team` where member + `dashboard_shares` match (user/group/role/team/workspace) + builtins; templates hidden |
| Create / duplicate | `dashboard.create` (workspace) | limit 50 per user |
| Edit dashboard, widgets, layout | `dashboard.edit` | `own_only`: owner, or share permission `edit`; Owner/Admin unconditional. Builtins/templates: not editable (templates only via `dashboard.template.manage`) |
| Delete / restore | `dashboard.delete` | owner or Owner/Admin |
| Share grants | `dashboard.share` | granter must hold `dashboard.read` on every team/role target scope they grant; `workspace` target needs `dashboard.share` at workspace scope |
| Share link / TV token | `dashboard.share_link.manage` + `share_links` | audit `security` |
| Schedules | `dashboard.schedule.manage` + `scheduled_reports` | `own_only` (own schedules); changing `run_as_user_id` to someone else requires workspace scope |
| Widget data | `analytics.query` | teams intersected with permitted teams (planner rule 4); `sla` also `sla.report.read` (teams intersect); `customer` needs `analytics.query` at scope `customer`; missing right => widget `status:"locked"` (UI "not available to you"), never a whole-dashboard 403 |
| CSV | `export.view` | includes `<widget>.totals.csv`; audit `log` |
| Rebuild | `analytics.rebuild` | Owner, Admin |
| Templates | `dashboard.template.manage` | |
| BI | `bi.access.manage` + `bi_access` | `include_restricted` additionally needs `security.level.override` |

**Member types.** Internal only for editing. Guests only via share/TV links (read), principal `member_type='guest'`, `actor_type='share_link'`, data restricted per 04 8.1 and 12.10: rollups are not used (planner rule 3 forces live evaluation under the guest predicate), `hidden.state='not_applicable'`, `hidden_count=null`, restricted issues are excluded and never counted. Customers (`CA`,`CU`) hold no `dashboard.read` by default and customer share targets are rejected (D-F23-4).
**Visibility invariants.** (1) Permission, customer-visibility and security-level predicates are appended inside the query layer and cannot be supplied or removed by the spec; (2) `filter` supplied by a widget or global filter is AND-ed, never OR-ed with them; (3) dimension values returned in `groups` for rollup queries are intersected with permitted team/project ids so names of private teams/projects never appear; (4) the drill-down AST is re-evaluated by F5 with the viewer's own predicates (never the dashboard owner's); (5) a dashboard shared to a viewer shows data of the **viewer**, not the owner (except scheduled runs which use `run_as_user_id`, with the warning of rule 38).
**Audit level:** create/edit/delete `log`; share links and BI credentials `security`; CSV exports `log`; queries `none`.

## 7. Business rules and edge cases

Numbered; each is a test case id (`RULE-n`).

*Dashboards and widgets*
1. A user may own at most `dashboards.max_per_user` (50) non-deleted `kind='custom'` dashboards; the 51st create/duplicate returns 422 `dashboard_limit_exceeded` (i18n `dashboards.error.limit_dashboards`). Counted under `pg_advisory_xact_lock(hashtextextended(owner_id::text,0))`; soft-deleted rows do not count; restore past the limit returns the same error.
2. A dashboard holds at most `dashboards.max_widgets` (30, hard cap 30 by trigger) widgets; the 31st is 422 `widget_limit_exceeded`. Duplicate copies all widgets in one transaction.
3. Builtin (`kind='builtin'`) and template rows are read-only: PATCH/DELETE return 403 `builtin_readonly`. "Customize" clones with `cloned_from_id`; if the caller already owns a clone of that source the existing clone is returned (200, `X-Existing-Clone: true`) unless `copy_again=true`, in which case the new copy has `cloned_from_id=null` (the unique index `(owner_id, cloned_from_id)` is not violated).
4. Duplicate of a custom dashboard sets `cloned_from_id=null`, name `"<name> (copy)"` (numbered if taken), scope `personal`, owner = caller, no shares, no links, no schedules.
5. Layout: `0<=x<12`, `x+w<=12`, `1<=w<=12`, `1<=h<=24`; widgets must not overlap (server validates with a sweep line over y then x; 422 `layout_overlap` listing pairs). `PUT /layout` is atomic, requires `expected_version` equal to the dashboard version, and increments it once; stale -> 409 with current layout. Minimum widget sizes from the registry (`kpi` 2x2, `distribution` 3x3, `trend` 4x3, `burndown/velocity/flow/sla/time/customer` 4x4, `filter_list` 4x4); smaller sizes return 422.
6. Widget `config` is validated against the registry JSON Schema for its `type` and `config_schema_version`; unknown keys rejected (`invalid_spec`, `fields[]` carry JSON pointers). `config.filter` must compile with `filter.Compile` as the **creator**; a filter referencing a field the creator cannot see is rejected.
7. Editing `refresh_s` accepts only `0,30,60,300`; workspace setting `dashboards.min_refresh_s` (default 30) raises the floor (values below are rejected). Share/TV links floor at `dashboards.link_min_refresh_s` (60 s).
8. Moving scope `personal -> team|workspace` requires `dashboard.share` at that scope; `workspace -> personal` keeps existing shares removed (event `dashboard.shared` with `grants_removed`). Changing `team_id` requires membership of the target team.
9. Delete is soft (30 d). It revokes the dashboard's share links (`share_link.revoked`, reason `target_deleted`), disables its schedules, nulls `user_prefs.default_home_ref_id` pointing at it (falls back to My issues), removes favorites (consumer), removes the row from role templates. Restore re-enables nothing automatically (links stay revoked, schedules stay disabled; UI offers "re-enable").
10. Undo: delete shows a toast with Undo (`POST /restore`, 30 s UI window, 30 d API window). Widget delete undo re-creates the widget with the same id and config via `POST widgets` with `id` omitted (a new id is acceptable; the UI undo stack stores the config).
11. Optimistic concurrency: every PATCH/PUT carries `expected_version`; two editors saving layout concurrently: first wins, second gets 409 and the UI shows "Dashboard changed by <name>. Reload / Keep my layout" (keep = re-apply local layout on top of the fresh widgets set by widget id; widgets deleted meanwhile are dropped).
12. Plan downgrade: widgets whose type needs `dashboards_adv` stay stored and render as locked tiles (`locked:"entitlement"`, CTA to admins); they are not deleted. New creation of such types returns 402 `entitlement_required` (`feature: dashboards_adv`). `scheduled_reports` lapse: schedules are skipped (run status `skipped`, reason `entitlement`) and kept.
13. Role-template provisioning: on `member.joined` and `role_assignment.created`, for every `dashboard_role_templates` row with `auto_provision` whose role the user holds, insert a personal clone with `ON CONFLICT (owner_id, cloned_from_id) WHERE cloned_from_id IS NOT NULL AND kind='custom' DO NOTHING`; emits `dashboard.cloned (via=role_template)` only when a row was inserted. Provisioned clones are the user's own and are never updated when the template changes (templates are one-time copies, like blueprints). `set_as_home` writes `user_prefs.default_home='dashboard'` only when the user has no explicit default home. Users at the 50 limit: provisioning is skipped (no error) and logged.
14. `ApplyPreset(key)` is idempotent on `system_key` and `workspace_id`; keys: builtin `team_health`, `cycle`, `sla`, `support`, `customer`, `time`; templates `tpl_developer`, `tpl_product`, `tpl_support_lead`, `tpl_ops`; alias `support_overview` = `support`+`sla`+`customer`. Existing rows are left untouched (admin edits to a builtin's widget set are impossible; builtins are code-defined and re-synced by `ApplyPreset` when `preset_version` in `layout` is older than the code's).

*Analytics semantics*
15. Day boundaries are the workspace timezone at write time (04 12 principle 3); relative presets (`last_7d` etc.) resolve in the **viewer's** `tz` for the end date `today` and in the workspace timezone for rollup `stat_date`; the response `meta` returns the resolved `{from,to}`. `last_7d` = today and the 6 previous days; `this_week` starts on `workspace_regional.week_start`.
16. A range is at most 800 days (retention) and at most 366 points are returned per series; larger ranges force `granularity` up (day -> week -> month) and set `meta.coarsened=true`.
17. Any filter key outside the rollup dimension set (custom fields, text, `due_date`, `cycle`, `milestone`, `version`, `sla_state`, relations) or a range touching `today` for flow measures not yet final forces a live query (planner rule 2). Live queries cap at 250k scanned rows then return `approximate:true`; the UI shows "~" before totals.
18. Stock series for dates before the workspace's first rollup day are empty (no zero fill). Missing days inside the range are filled with the previous value for stock series and zero for flow series (documented per series in `meta.fill`).
19. `compare.previous_period` shifts the range back by its own length; `previous_year` by 12 months (same weekday alignment not applied). `hidden_count` is always for the current period only.
20. Percentiles on `lead_time`/`cycle_time`/`elapsed_s` come from merged log2 histograms with linear interpolation inside the bucket (error up to ~20% worst case); response `meta.percentile_method="histogram"`; exact percentiles are used only for live queries (`percentile_cont`).
21. Money (`customer` widgets, `top_requested` revenue) is converted to workspace currency with `customers.fx_rates` as of the query date; no mixed currency sums.
22. Cache entries are shared only between viewers with equal `visibility_hash` (04 12.9); a viewer with non-empty `MixedLevels` is cached per user for 15 s. A security level change purges the workspace's cache.
23. Stale handling: when `now - last_ok_at > 3x interval` for a rollup used, the result carries `stale:true`; the UI shows a banner. When a rollup is in `error` the last good data is served; if no data exists at all the widget shows the `error` state (`analytics_timeout` or `rollup_unavailable`).
24. Timeout: each spec has `timeout_ms` (widget default 4000, max 10000); the adapter sets `SET LOCAL statement_timeout`. On timeout: serve a stale cache entry if one exists (`stale:true`), else 504 `analytics_timeout` for single queries and an inline widget error for dashboard data.
25. `hidden_count` follows 04 12.10 exactly (visible/hidden envelope, allowlist D-plan-14, `unavailable` reasons, `off` setting, `not_applicable` for customers, guests, links, TV and override users). It is never part of drill-down, never clickable, never broken down.

*Sharing, TV, reports, BI*
26. Share link creation validates every widget of the dashboard (and every playlist dashboard) against `guest_safe` (types `kpi`, `distribution`, `trend`, `filter_list`, source `issues`, no group by project/assignee/label/customer); otherwise 422 `dashboard_not_link_safe` with `widget_ids` unless `config.skip_unsafe_widgets=true` (then they are omitted). Playlist ids are re-authorised on every read: a playlist dashboard deleted or no longer link-safe is skipped; if none remain the token returns 404.
27. A link/TV token is shown once (`url`), stored hashed (04 8.1). Expiry <= `share.max_expiry_days`; default `share.default_expiry_days`. At most 10 active links per dashboard. Token requests do not extend sessions or create users; every request re-resolves `auth.resolve_share` (expiry/revocation effective within 1 s; no caching of resolution longer than 5 s).
28. Link data is live with the guest predicate (`customer_shared` issues only, `restrict_customer_id` honoured per `restrict_mode`); results are cached per token (per link id and widget, shared by all viewers of the token) for `dashboards.link_cache_ttl_s` (default 60 s), with a per-widget evaluation timeout (`dashboards.link_widget_timeout_ms`, default 5000, partial result on timeout) and a rate limit per token (60 requests/min, 429 `rate_limited` with `Retry-After`) plus a per-IP limit at the edge (owner decision N15 a, Nov 20: live evaluation for launch; a second rollup series from `customer_shared` data is deferred until a customer uses TV mode at scale, and would double guest rollup storage and add a conformance test) (TV 30 s floor is not applied to links: the floor is `dashboards.link_min_refresh_s`). `mode='public_snapshot'` pre-renders widget results as JSON (job `share.snapshot`) at `snapshot_refresh_interval_s` (min 300 s), served from the file; Enterprise.
29. Internal wall displays use a logged-in kiosk session (a Viewer member), not a token (D-F23-1). TV route for logged-in users: `/dashboards/tv?ids=a:30,b:45`.
30. Auto-refresh timers pause while the tab is hidden or offline, resume with an immediate refresh when visible, add +-10% jitter, back off x2 up to 5 min on errors, and send `If-None-Match` so unchanged results return 304.
31. Drill-down: clicking a point/segment calls `views.CreateTemp(ast)`; `ast = widget.filter AND global filters AND drill fragment` (dimension value + date bucket interpreted in the workspace timezone). Hidden captions and KPI tiles without a dimension drill to the widget's whole filter. Drill is disabled (no pointer) for `sla` percentile points, `customer.health`, and approximated stock-at-date points older than today for dimensions the issue list cannot reproduce (`stock` at past dates: drills to the *current* state with a tooltip "current issues"; explicit rule: past-stock points drill to issues currently matching the dimension, not a time-travel list).
32. CSV: `<widget>.csv` visible rows, columns from the registry entry, RFC 4180, UTF-8 (BOM only with `bom=true`), ISO dates, dot decimals, numbers raw (no units), cells starting with `= + - @ \t \r` are prefixed with `'`; header names localised from `dashboards.csv.*`; limit 10,000 rows else 422 `use_export`. Totals file `<widget>.totals.csv` per 04 11.5. Multi-file response is a zip.
33. Schedules: cron 5-field, interval >= 60 min (validated by simulating the next 5 fire times), IANA tz; DST gap fires at the next valid instant, DST overlap fires once. `next_run_at` is computed at claim time; missed runs after an outage are collapsed into one run (never replayed in bulk). Scheduler tick is every 5 min (`tick-reports`), so a run starts at most 5 min late. At most 20 schedules per dashboard, 1 manual run/min per schedule.
34. Run pipeline status order `queued -> rendering -> sent|failed|skipped`; retries 3x with delays 1 min, 5 min, 25 min for transient errors (render crash, delivery 5xx); permanent errors (dashboard deleted, run-as user inactive, entitlement lapsed, no recipients) end `skipped`/`failed` without retry. Three consecutive failed runs set `is_enabled=false`, `last_status='auto_disabled'` and notify the creator.
35. A run evaluates everything as `run_as_user_id` (internal, active, still holds `dashboard.read` + the widget rights; for csv also `export.view`). If the run-as user lost access the run is `skipped` (`error='run_as_lacks_access'`) and the creator is notified.
36. Recipients: `users` and `groups` expanded at run time (deactivated users and customers dropped); `emails` only if `reports.allow_external_emails` (else 422 `unsafe_recipient`); max `reports.max_recipients` (50) after expansion; Slack/Teams via `channel_routes` the creator can use. External recipients receive the file as a 7-day signed link, never an attachment of CSV with restricted data.
37. Report files: `files.purpose='dashboard_report'`, expire 30 d (retention `planning.report_files`), signed URL TTL 7 d. PNG width 1600 px at device scale 2; PDF A4 landscape; both embed header (dashboard name, filters, generated-at in schedule tz, "Data as of") and the hidden caption of each widget.
38. Hidden counts in reports are the **run-as user's**; the schedule editor shows a blocking-acknowledge warning `dashboards.schedule.warn_run_as` (recipients see the run-as user's data and counts). `report_run.completed.hidden` carries only state and the number of widgets with a count, never the counts.
39. Rendering: widgets that errored render an inline error tile in the file (run still `sent` with `widgets_failed` in the run row's `error` JSON summary `{"failed":2}`); if more than half the widgets failed the run is `failed` (retry).
40. BI: credentials list max `bi.max_credentials` (5) active; expiry <= 365 d; password >= 32 chars random, shown once, stored nowhere (only the Postgres SCRAM verifier); rotate invalidates at once; revoke = `ALTER ROLE ... NOLOGIN` + `pg_terminate_backend` of its sessions + `reporting.role_workspace` row delete. An expired credential is revoked by `tick-expiry`. A workspace without plan `bi_access` has all its credentials disabled (NOLOGIN) by the entitlement consumer within 5 min; reactivation on plan return.
41. BI views expose no issue text, titles, comments, emails or names (names of users only when `bi.expose_user_names`), only rollup measures and dimension ids/names of teams, projects, statuses, issue types, labels, customers, SLA policies. Restricted data: unrestricted rows only (`security_level_id = NIL`) unless the credential has `include_restricted` (set only by a user with `security.level.override`), which also unlocks `reporting.daily_issue_level_counts`.
42. Tenant isolation: a BI role sees only rows of its own `workspace_id` (join to `reporting.role_workspace` on `session_user`); cross-tenant probes return zero rows, not errors.
43. Soft-deleted issues are excluded from live queries and from rollup recompute; rollup rows of a day are corrected by the dirty-marker path or rebuild, so a deleted issue disappears from stock within the freshness SLO and from flow history only for days recomputed.
44. Import/sync origin: imported issues carry historical `completed_at`/`created_at`; rollups for those dates are not automatically rewritten: the importer (06) emits `import_job.completed` and this feature enqueues `analytics.rebuild` for `[min(created_at), max(updated_at)]` of the job (chunked, low priority), flagging `meta.rebuilding=true` on affected widgets (banner `analytics.rebuilding`).
45. Tenant isolation: every statement runs inside `db.WithTenant` (RLS GUCs); rollup writers set `app.workspace_id` per batch; cache keys include `workspace_id` as the PK prefix; the render token carries `ws`.
46. Idempotency: `POST` create dashboard/widget/schedule/link honours `Idempotency-Key`; duplicates within 24 h return the original response; job enqueue idempotency keys: `report:<schedule_id>:<scheduled_for_epoch>`, `rebuild:<ws>:<from>:<to>`.
47. Renderer is built but **default OFF** (D-F23-5/D-F27-13, answered Nov 17). Infra switch `reportsRenderer: off|lambda-container` (F27 4.2) is surfaced to the app as instance config `reports.renderer` (`off` default). PNG/PDF need both `reports.renderer=lambda-container` (or container mode on-prem) **and** the workspace entitlement `reports.snapshots` (boolean, Enterprise by default, sold separately; Plus keeps CSV). When either is missing: creating/patching a schedule with `format` png/pdf returns 422 `renderer_unavailable` (`details.reason: instance_off | not_entitled`) with CTA to admins; existing png/pdf schedules are set `skipped` with `error='renderer_off'` (no retries, no auto-disable count) and CSV schedules are unaffected; the UI hides PNG/PDF in the format picker (shows a locked option with the reason). Each successful render increments the usage meter `reports.snapshot_renders` in `usage_counters` (one per rendered file, not per widget; failed renders are not counted); the admin usage page and F25 billing read it; optional quota `reports.snapshot_renders_per_month` (setting, default unlimited) -> 429 `quota_exceeded` and run `skipped`.

## 8. Backend design

### 8.1 Package layout (`internal/`, one handler per file, <= ~80 lines per file)

```
internal/analytics/
  api.go                 // Analytics, Store, Viewer, QuerySpec, Result types (2.2)
  service.go             // Query/QueryBatch/Freshness, limiter (errgroup, sem 8)
  spec_validate.go       // schema validation, global filter merge, preset date resolve
  planner.go             // choose rollup, build Plan IR (8.4)
  plan_ir.go             // Plan, Scan, Live, Measure, Dim, Filter nodes
  viewer.go              // Viewer assembly from request ctx
  hidden.go              // hidden envelope (8.6)
  cache.go               // analytics_cache + in-process LRU + singleflight
  merge.go               // additive merge of rollup + live partial results, histogram percentiles
  csv.go                 // result -> csv/totals
  store/pg/              // Postgres adapter
    store.go, compile_scan.go, compile_live.go, exec.go, tz.go
  store/conformance/     // golden dataset + expected outputs (any adapter must pass)
  widgets/               // registry (one file per type)
    registry.go, kpi.go, distribution.go, trend.go, burndown.go, velocity.go,
    flow.go, sla.go, filterlist.go, customer.go, time.go, drill.go, schema/*.json
  rollup/                // writers (role draqen_rollup)
    consumer.go          // events-analytics batching + dirty markers
    watermark.go, flow_l0.go, stock.go, level_counts.go, l1.go, by_label.go,
    by_customer.go, sla.go, time.go, cycle_snapshots.go, project_snapshots.go,
    rebuild.go, purge_cache.go, health.go
internal/dashboards/
  service.go, repo.go, list.go, create.go, update.go, delete.go, clone.go, layout.go,
  widgets_create.go, widgets_update.go, widgets_delete.go, data.go, shares.go, links.go,
  schedules.go, schedule_cron.go, report_job.go, report_render.go, report_deliver.go,
  templates.go, presets/*.yaml, provision.go, csv_handler.go
internal/reporting/
  credentials.go, provision_sql.go, views_doc.go, usage_sample.go
cmd/renderer/            // container image entrypoint (Playwright), section 8.7
db/migrations/planning/096_bi_credentials.sql 097_reporting_schema.sql 098_dashboards_schedule_cols.sql
```
HTTP handlers live in `internal/http/dashboards/*.go` (one per operation) and `internal/http/analytics/*.go`, generated stubs from `contract/dashboards.yaml`.

### 8.2 Query flow

```
HTTP -> authn -> viewer := ViewerFrom(ctx)            // permitted teams, security scope, setting, tz
      -> spec_validate(spec, widgetSchema)
      -> spec := mergeGlobalFilters(spec, bind_global) // global filter dims -> filter AST keys
      -> key  := sha256(canonical({spec, viewer.visibilityHash}))
      -> cache.Get(key) hit & fresh -> return (meta.cache=hit)
      -> singleflight(key): plan := planner.Plan(spec, viewer)   // rule 1-5
                            rows := store.Run(ctx, plan)          // timeout from spec
                            res  := assemble(rows) + hidden.Compute(...)
                            cache.Put(key, res, ttl)
```
Planner decision (pseudo):

```go
func (p *Planner) Plan(s QuerySpec, v Viewer) (Plan, error) {
    w := registry[s.Widget]                       // widget template knows measures/dims
    if v.MemberType != "internal" { return p.liveGuest(s, v) }            // rule 3 (customer/guest/link)
    dims := rollupDims(s.GroupBy) ∪ rollupDimsOfFilter(s.Filter)            // team,project,assignee,type,priority,status,state.type,labels,customer
    if filterHasNonRollupKey(s.Filter) || w.ForceLive(s) { return p.live(s, v) }                  // rule 2
    if viewerHasNonDimPredicate(v) { return p.live(s, v) }   // private team inside team, hidden label, own mode, customer visibility filter
    table := coarsest(w.Source, dims, s.Metric)    // L1 -> L0 -> by_label -> by_customer -> sla -> time -> cycle_snapshots
    scan := Scan{Table: table, Measures: w.Measures(s), Group: dims, Range: resolveRange(s, v.TZ),
                 Teams: v.PermittedTeams /*nil if AllTeams*/, Levels: levelSet(v.Security)}   // rule 4 + S1
    plan := Plan{Scan: &scan}
    if len(v.Security.MixedLevels) > 0 { plan.LiveSide = liveMixed(s, v) }                  // 12.10 dynamic part
    if w.TouchesToday(s) && w.FlowMeasure { plan.Live = todayLive(s, v) }                   // only for flow measures of today not final
    plan.Hidden = hidden.Plan(w.Basis(s), s, v)
    return plan, nil
}
```
`viewerHasNonDimPredicate` is true when the visibility function (01 4.4) reports any of: team privacy rules not expressed by team ids, `own` visibility mode, hidden-label rule for the viewer, `customers.visibility_filter` (customers only). Internal viewers with ordinary workspace/team grants stay on rollups.

### 8.3 Rollup writers (jobs, tables 04 12)

Consumer `events-analytics` (topic `analytics`, every 15 s, batch <= 2,000 events, ordered by `sync_id`):
```
for batch in outbox.claim(topic='analytics', after=wm.last_sync_id, limit=2000):
    group by workspace_id
    for each ws: tz := regional(ws).timezone
        for ev in events:
            d  := civil.DateIn(instantOf(ev), tz)   // set: started_at; met: met_at; breached: breached_at; else event time
            team := ev.payload.ctx.team_id ?? ev.team_id; (skip when null)
            dirty.add(rollup=L0|L1|label|customer|level_counts, key={date:d, team})        // flow measures
            dirty.add(sla_stats_daily, {date:d, metric})                                   // sla markers
            dirty.add(daily_time_stats, {date: worklog.started_on, user})                  // worklog.*
            dimension-change events add BOTH old and new dates (old from updated_from)
        cap: >5000 keys => collapse to {date}
    UPDATE analytics_watermarks SET dirty = dirty || $keys, last_sync_id = $max WHERE (ws,rollup) ...  -- one tx per ws
    if event is issue.security_level_changed or security_level.* : DELETE FROM analytics_cache WHERE workspace_id=$ws
```
Never increments from payload values: recompute only (replay-safe).

Worker `analytics.rollup` (role `draqen_rollup`, one job per dirty workspace, run at most every 60 s; dates < today every `analytics.today_refresh_s`), per dirty `(date, team)`, single transaction with `SET LOCAL app.workspace_id`:

1. Flow recompute for L0 (flow columns only). The window is the workspace-timezone day.
```sql
-- :ws :team :date :tz  ; NIL = '00000000-0000-0000-0000-000000000000'
WITH win AS (SELECT (:date::timestamp AT TIME ZONE :tz) AS t0, ((:date + 1)::timestamp AT TIME ZONE :tz) AS t1),
ev AS (
  SELECT e.issue_id, e.type, e.created_at,
         e.payload->>'from_category' AS from_cat, e.payload->>'to_category' AS to_cat,
         coalesce((e.payload->'ctx'->>'project_id')::uuid, :NIL)     AS project_id,
         coalesce((e.payload->'ctx'->>'assignee_id')::uuid, :NIL)    AS assignee_id,
         (e.payload->'ctx'->>'issue_type_id')::uuid                   AS issue_type_id,
         coalesce((e.payload->'ctx'->>'priority')::smallint, 0)       AS priority,
         coalesce((e.payload->'ctx'->>'status_id')::uuid, :NIL)       AS status_id,
         coalesce(e.payload->'ctx'->>'status_category','backlog')     AS status_category,
         coalesce((e.payload->'ctx'->>'security_level_id')::uuid, :NIL) AS security_level_id
  FROM issue_events e, win
  WHERE e.workspace_id = :ws AND e.team_id = :team AND e.created_at >= win.t0 AND e.created_at < win.t1
    AND e.type IN ('issue.created','issue.status_changed')
),
done AS (    -- lead/cycle time of issues completed in the window
  SELECT ev.*, i.estimate,
         extract(epoch FROM ev.created_at - i.created_at)  AS lead_s,
         CASE WHEN i.started_at IS NOT NULL THEN extract(epoch FROM ev.created_at - i.started_at) END AS cycle_s
  FROM ev JOIN issues i ON i.workspace_id = :ws AND i.id = ev.issue_id
  WHERE ev.type = 'issue.status_changed' AND ev.to_cat = 'completed'
),
agg AS (
  SELECT :team::uuid AS team_id, project_id, assignee_id, issue_type_id, priority, status_id, security_level_id, status_category,
    count(*) FILTER (WHERE type='issue.created')                                        AS created_count,
    count(*) FILTER (WHERE type='issue.status_changed' AND to_cat='started' AND from_cat <> 'started') AS started_count,
    count(*) FILTER (WHERE type='issue.status_changed' AND to_cat='completed')          AS completed_count,
    count(*) FILTER (WHERE type='issue.status_changed' AND to_cat='canceled')           AS canceled_count,
    count(*) FILTER (WHERE type='issue.status_changed' AND from_cat IN ('completed','canceled') AND to_cat NOT IN ('completed','canceled')) AS reopened_count
  FROM ev GROUP BY project_id, assignee_id, issue_type_id, priority, status_id, security_level_id, status_category
)
-- lead/cycle sums and 16-bucket log2 histograms come from `done` with a second grouped query merged by the same keys:
--   bucket(h) = CASE WHEN h < 1 THEN 0 ELSE least(15, floor(log(2, h))::int + 1) END   (h = seconds/3600.0)
--   hist      = array_agg over generate_series(0,15) of count(*) FILTER (WHERE bucket = k)
INSERT INTO daily_issue_stats (workspace_id, stat_date, team_id, project_id, assignee_id, issue_type_id, priority, status_id,
        security_level_id, status_category, created_count, started_count, completed_count, canceled_count, reopened_count,
        completed_estimate, lead_time_sum_s, cycle_time_sum_s, lead_time_hist, cycle_time_hist, computed_at)
SELECT ... FROM agg LEFT JOIN done_agg USING (<keys>)
ON CONFLICT (workspace_id, stat_date, team_id, project_id, assignee_id, issue_type_id, priority, status_id, security_level_id)
DO UPDATE SET created_count = EXCLUDED.created_count, started_count = EXCLUDED.started_count, completed_count = EXCLUDED.completed_count,
              canceled_count = EXCLUDED.canceled_count, reopened_count = EXCLUDED.reopened_count,
              completed_estimate = EXCLUDED.completed_estimate, lead_time_sum_s = EXCLUDED.lead_time_sum_s,
              cycle_time_sum_s = EXCLUDED.cycle_time_sum_s, lead_time_hist = EXCLUDED.lead_time_hist,
              cycle_time_hist = EXCLUDED.cycle_time_hist, computed_at = now();
-- flow combos that vanished (events reclassified): UPDATE ... SET created_count=0,... WHERE (date,team) AND key NOT IN agg; then DELETE rows where all measures are 0.
```
Index used: `issue_events (workspace_id, team_id, created_at) WHERE team_id IS NOT NULL` (partition-local); one team-day slice is typically < 50k events.

2. Stock for today (and `stock_final` for yesterday, 00:01 workspace tz, drift <= 60 s accepted):
```sql
UPDATE daily_issue_stats SET stock_count = 0, stock_estimate = 0
 WHERE workspace_id=:ws AND stat_date=:d AND team_id=:team AND stock_count <> 0;
INSERT INTO daily_issue_stats (workspace_id, stat_date, team_id, project_id, assignee_id, issue_type_id, priority, status_id,
        security_level_id, status_category, stock_count, stock_estimate, lead_time_hist, cycle_time_hist, computed_at)
SELECT :ws, :d, i.team_id, coalesce(i.project_id,:NIL), coalesce(i.assignee_id,:NIL), i.issue_type_id, i.priority, i.status_id,
       coalesce(i.security_level_id,:NIL), i.status_category, count(*), coalesce(sum(i.estimate),0),
       array_fill(0,ARRAY[16]), array_fill(0,ARRAY[16]), now()
FROM issues i
WHERE i.workspace_id = :ws AND i.team_id = :team AND i.deleted_at IS NULL AND i.archived_at IS NULL
  AND (i.status_category NOT IN ('completed','canceled')
       OR coalesce(i.completed_at, i.canceled_at) >= now() - interval '90 days')
GROUP BY 1,2,3,4,5,6,7,8,9,10,11
ON CONFLICT (<pk>) DO UPDATE SET stock_count = EXCLUDED.stock_count, stock_estimate = EXCLUDED.stock_estimate, computed_at = now();
DELETE FROM daily_issue_stats WHERE workspace_id=:ws AND stat_date=:d AND team_id=:team
  AND stock_count=0 AND created_count=0 AND started_count=0 AND completed_count=0 AND canceled_count=0 AND reopened_count=0;
```
Index: 02's partial indexes on open issues (`ix_issues_team_active_prio` family) for the open part; closed-last-90-days part uses `(workspace_id, team_id, completed_at)` if present, otherwise bounded by the 90-day rule (R-F23-5 note: verify with 02). Cost at 1M issues / 100k open / 20 teams: <= 1.5 s per large team; only dirty teams run; at most once per `today_refresh_s`.
3. L1 re-aggregation of the touched `(date, team)` from L0 in the same transaction:
```sql
DELETE FROM daily_issue_stats_team WHERE workspace_id=:ws AND stat_date=:d AND team_id=:team;
INSERT INTO daily_issue_stats_team (workspace_id, stat_date, team_id, issue_type_id, priority, status_category, security_level_id,
       stock_count, stock_estimate, created_count, started_count, completed_count, canceled_count, reopened_count,
       completed_estimate, lead_time_sum_s, cycle_time_sum_s, lead_time_hist, cycle_time_hist, computed_at)
SELECT workspace_id, stat_date, team_id, issue_type_id, priority, status_category, security_level_id,
       sum(stock_count), sum(stock_estimate), sum(created_count), sum(started_count), sum(completed_count), sum(canceled_count),
       sum(reopened_count), sum(completed_estimate), sum(lead_time_sum_s), sum(cycle_time_sum_s),
       array_sum16(lead_time_hist), array_sum16(cycle_time_hist), now()   -- array_sum16 = SQL aggregate over int[16] (migration helper)
FROM daily_issue_stats WHERE workspace_id=:ws AND stat_date=:d AND team_id=:team
GROUP BY workspace_id, stat_date, team_id, issue_type_id, priority, status_category, security_level_id;
```
4. `daily_issue_level_counts` (S1): `DELETE ... WHERE (ws,date,team)`; `INSERT ... SELECT` of the `security_level_id <> NIL` rows of L1 grouped by `(security_level_id, team_id, issue_type_id, priority, status_category)` (same transaction).
5. `_by_label`: stock + flow per label from `issue_labels` for the team/date:
```sql
SELECT :ws,:d,i.team_id,il.label_id,i.status_category,i.priority,coalesce(i.security_level_id,:NIL), count(*) ...
FROM issues i JOIN issue_labels il ON il.workspace_id=i.workspace_id AND il.issue_id=i.id ...   -- stock (today)
```
flow by label: created/completed/canceled events joined to `issue_labels` as of recompute time (documented attribution limit). `_by_customer`: from `issues.customer_id <> NULL` the same way as L1 with `customer_id` in the key and `lead_time_*`.
6. Commit, then `analytics_watermarks` upsert (`last_ok_at=now()`, remove processed dirty keys by value so keys added meanwhile survive), `rollup.recomputed` event (one per rollup per run), `analytics_cache` rows of dirty teams are not purged (TTL expiry is enough; freshness SLO of 12.8 holds).

`sla_stats_daily`: algorithm exactly as 04 12.5 (delete + re-insert per date in one transaction, job `sla.rollup`); this feature ships the SQL below.
```sql
WITH win AS (SELECT :d::timestamp AT TIME ZONE :tz AS t0, (:d + 1)::timestamp AT TIME ZONE :tz AS t1),
t AS (  -- one row per (timer, measure) with the dimensions taken from issues
  SELECT s.metric, i.team_id, s.policy_id, i.priority, coalesce(i.customer_id,:NIL) AS customer_id,
         coalesce(i.assignee_id,:NIL) AS assignee_id, coalesce(i.security_level_id,:NIL) AS security_level_id,
         s.id AS sla_id, s.started_at, s.stopped_at, s.breached_at, s.state, s.elapsed_s, s.target_s, s.extension_s, s.paused_total_s
  FROM issue_sla s JOIN issues i ON i.workspace_id = s.workspace_id AND i.id = s.issue_id AND i.deleted_at IS NULL
  WHERE s.workspace_id = :ws AND s.started_at < (SELECT t1 FROM win)
    AND (s.stopped_at IS NULL OR s.stopped_at >= (SELECT t0 FROM win) OR s.breached_at >= (SELECT t0 FROM win))
),
m AS (
  SELECT metric, team_id, policy_id, priority, customer_id, assignee_id, security_level_id,
    count(*) FILTER (WHERE started_at >= w.t0 AND started_at < w.t1)                                         AS started_count,
    count(*) FILTER (WHERE state='met' AND stopped_at >= w.t0 AND stopped_at < w.t1)                         AS met_count,
    count(*) FILTER (WHERE state='met' AND breached_at IS NOT NULL AND stopped_at >= w.t0 AND stopped_at < w.t1) AS met_late_count,
    count(*) FILTER (WHERE breached_at >= w.t0 AND breached_at < w.t1)                                       AS breached_count,
    count(*) FILTER (WHERE state='stopped' AND stopped_at >= w.t0 AND stopped_at < w.t1)                     AS stopped_count,
    coalesce(sum(elapsed_s) FILTER (WHERE state='met' AND stopped_at >= w.t0 AND stopped_at < w.t1),0)        AS elapsed_sum_s,
    coalesce(sum(target_s + extension_s) FILTER (WHERE state='met' AND stopped_at >= w.t0 AND stopped_at < w.t1),0) AS target_sum_s,
    coalesce(sum(paused_total_s) FILTER (WHERE state='met' AND stopped_at >= w.t0 AND stopped_at < w.t1),0)  AS paused_sum_s
  FROM t, win w GROUP BY 1,2,3,4,5,6,7
)
-- at_risk_count: count(DISTINCT payload->>'sla_id') from issue_events WHERE type='issue_sla.at_risk' AND team_id = ... AND created_at in window, joined to t on sla_id for dims.
-- elapsed_hist (32 half-octave buckets of minutes): bucket(m) = CASE WHEN m<1 THEN 0 ELSE least(31, floor(2*log(2,m))::int + 1) END, array via generate_series(0,31).
DELETE FROM sla_stats_daily WHERE workspace_id=:ws AND stat_date=:d;
INSERT INTO sla_stats_daily (...) SELECT ... FROM m FULL JOIN at_risk USING (<dims>) FULL JOIN hist USING (<dims>);
```
(The `t` predicate relies on 05's indexes on `issue_sla (workspace_id, state)` and `(workspace_id, started_at)`; verify with 05 4.12.)

`daily_time_stats`: per dirty `(date, user)`:
```sql
DELETE FROM daily_time_stats WHERE workspace_id=:ws AND stat_date=:d AND user_id=:u;
INSERT INTO daily_time_stats (workspace_id, stat_date, user_id, team_id, project_id, issue_type_id, customer_id, is_billable, security_level_id, logged_s, entry_count)
SELECT w.workspace_id, w.started_on, w.user_id, i.team_id, coalesce(i.project_id,:NIL), i.issue_type_id, coalesce(i.customer_id,:NIL),
       w.is_billable, coalesce(i.security_level_id,:NIL), sum(w.seconds), count(*)
FROM worklogs w JOIN issues i ON i.workspace_id = w.workspace_id AND i.id = w.issue_id AND i.deleted_at IS NULL
WHERE w.workspace_id=:ws AND w.started_on=:d AND w.user_id=:u AND w.deleted_at IS NULL
GROUP BY 1,2,3,4,5,6,7,8,9;
```
`cycle_snapshots` (job `planning.snapshot_nightly`, on `cycle.completed`, and on demand for today):
```sql
WITH base AS (
  SELECT coalesce(i.security_level_id,:NIL) AS lvl, i.status_category, i.status_id, i.estimate
  FROM issues i WHERE i.workspace_id=:ws AND i.cycle_id=:cycle AND i.deleted_at IS NULL)
INSERT INTO cycle_snapshots (workspace_id, cycle_id, snapshot_date, security_level_id, scope_count, unstarted_count, started_count,
       completed_count, canceled_count, scope_estimate, started_estimate, completed_estimate, scope_added_count, scope_removed_count,
       capacity_total, by_status, is_final, computed_at)
SELECT :ws,:cycle,:d, lvl, count(*),
       count(*) FILTER (WHERE status_category IN ('triage','backlog','unstarted')), count(*) FILTER (WHERE status_category='started'),
       count(*) FILTER (WHERE status_category='completed'), count(*) FILTER (WHERE status_category='canceled'),
       coalesce(sum(estimate),0), coalesce(sum(estimate) FILTER (WHERE status_category='started'),0),
       coalesce(sum(estimate) FILTER (WHERE status_category='completed'),0),
       :added, :removed,                                   -- computed once from issue_events cycle_changed since starts_at; same on every level row, stored on NIL row only
       CASE WHEN lvl = :NIL THEN :capacity ELSE 0 END, :by_status_json /* per level: jsonb_object_agg(status_id, jsonb_build_object('n',n,'est',est)) */,
       :final, now()
FROM base GROUP BY lvl
ON CONFLICT (cycle_id, snapshot_date, security_level_id) DO UPDATE SET <all measures> = EXCLUDED.<...>, computed_at = now()
WHERE NOT cycle_snapshots.is_final;
```
`scope_added/removed`: `SELECT count(*) FILTER (WHERE payload->>'to_cycle_id' = :cycle), count(*) FILTER (WHERE payload->>'from_cycle_id' = :cycle) FROM issue_events WHERE workspace_id=:ws AND type='issue.cycle_changed' AND created_at >= :starts_at AND created_at < :day_end AND (payload->>'to_cycle_id' = :cycle OR payload->>'from_cycle_id' = :cycle)`; issues present at start are not scope creep. `project_snapshots` is the same shape keyed by project (`issues.project_id`, `ix_issues_project_cat`).
Rebuild (`analytics.rebuild`, chunks of 7 days, resumable via `analytics_watermarks.dirty`/`status`): replays `issue_events` flow per day (above), reconstructs stock per day by starting from the issue snapshot at `from` (state as of `from` derived from `updated_from` of later events, reverse replay), SLA and time per day as above, `cycle_snapshots` per cycle from events (`issue.status_changed`, `issue.cycle_changed`, `issue.estimate_changed`). One rebuild per workspace; low priority queue; emits `analytics.rebuild_requested`, then `rollup.recomputed` per rollup; progress in `analytics_watermarks.error`-free JSON `status='running'` plus job progress. Retention job drops partitions older than 800 days (`planning.manage_partitions`); closed-category stock rows older than 90 days are not carried.

### 8.4 Widget registry and exact data strategy per widget

Registry entry (Go): `type Widget interface { Type() string; Schema() []byte; Sources() []string; Entitlement() string; Requires() []string; GuestSafe() bool; Measures(QuerySpec) []Measure; Basis(QuerySpec) HiddenBasis; Build(QuerySpec, Viewer) (Plan, error); Assemble(RowSet) Result; Drill(point) FilterAST; CSVColumns() []string; DefaultSize() (w,h int) }`. Common conventions for the SQL below: `$ws`; `$from,$to` resolved dates (workspace tz); `$teams` = permitted team ids (clause omitted when `AllTeams` and no team filter); `$vis` = `{NIL} ∪ FullLevels` (clause omitted when `Override`); `F(...)` = spec filter keys expressed on rollup dimensions (`team_id = ANY`, `project_id = ANY`, `assignee_id = ANY`, `issue_type_id = ANY`, `priority = ANY`, `status_category = ANY`, `status_id = ANY`, label/customer through their own tables); `OPEN = ('triage','backlog','unstarted','started')`. All statements run `SET LOCAL statement_timeout = <spec.timeout_ms>` and read from the reader endpoint when configured. When the S1 hidden state can be `shown`, every visible-side statement adds `(security_level_id <> NIL) AS restricted` to the select and group by (section 8.6).

| Widget / kind | Source rollup | Exact query | Cost bound (1M issues) |
|---|---|---|---|
| **kpi** `open` / `count` stock | L1 `daily_issue_stats_team` | `SELECT sum(stock_count) v, sum(stock_estimate) est FROM daily_issue_stats_team WHERE workspace_id=$ws AND stat_date=$to AND status_category = ANY(OPEN) AND team_id = ANY($teams) AND security_level_id = ANY($vis) AND F` ; compare: same with `$to_prev`; sparkline: `... AND stat_date BETWEEN $from AND $to GROUP BY stat_date ORDER BY stat_date` | one day = ~100 rows/team; <= 20 ms |
| **kpi** flow count (`created`, `completed`, `canceled`) | L1 | `SELECT sum(created_count) FROM daily_issue_stats_team WHERE workspace_id=$ws AND stat_date BETWEEN $from AND $to AND ...` (+compare range) | <= 9k rows/team/90 d; <= 40 ms |
| **kpi** avg/median lead or cycle time | L1 | avg: `sum(lead_time_sum_s)::float / nullif(sum(completed_count),0)`; p50/p90/p95: histogram query of `flow` below, one percentile | same as flow |
| **kpi** from other sources (`sla` compliance, `time` hours, `cycle` velocity) | the source of that kind | delegated to the corresponding widget's query with `scalar` assembly | per widget |
| **distribution** by `status_category`, `team`, `issue_type`, `priority` (stock) | L1 | `SELECT <dim>, sum(stock_count) v FROM daily_issue_stats_team WHERE workspace_id=$ws AND stat_date=$to AND team_id = ANY($teams) AND security_level_id = ANY($vis) AND F GROUP BY <dim> ORDER BY v DESC LIMIT $limit` (2 dims: `GROUP BY d1,d2`, only when both in L1) | <= 100 rows/team; <= 30 ms |
| **distribution** by `status`, `assignee`, `project` | L0 | same SQL on `daily_issue_stats` (PK `(ws, stat_date, team_id, project_id, assignee_id, ...)` prefix `(ws, stat_date)`); filter on `status_category` pushed down | <= 3k rows/day; <= 60 ms |
| **distribution** by `label` | `daily_issue_stats_by_label` | `SELECT label_id, sum(stock_count) FROM daily_issue_stats_by_label WHERE workspace_id=$ws AND stat_date=$to AND ... GROUP BY label_id` (never sum across labels, `meta.multi_count=true`) | <= 50 ms |
| **distribution** by `customer` | `daily_issue_stats_by_customer` | same pattern; names via `customers.NamesByIDs` for ids the viewer may see | <= 50 ms |
| **distribution** flow measure (`created|completed|canceled` by dim over range) | L1/L0/label/customer | same SQL, `sum(<flow>_count)` over `stat_date BETWEEN $from AND $to` | <= 9k rows/team/90 d |
| **distribution** `estimate` metric | same tables | `sum(stock_estimate)` / `sum(completed_estimate)`; `created`-by-estimate not stored => planner goes live (rule 2) | |
| **trend** `created`/`completed`/`canceled` series | L1 | `SELECT b.t, sum(s.created_count) created, sum(s.completed_count) completed FROM unnest($starts::date[], $ends::date[]) AS b(t,e) JOIN daily_issue_stats_team s ON s.workspace_id=$ws AND s.stat_date BETWEEN b.t AND b.e AND s.team_id = ANY($teams) AND s.security_level_id = ANY($vis) AND F GROUP BY b.t ORDER BY b.t` (`$starts/$ends` computed in Go from granularity and `week_start`) | 90 days single team ~9k rows; workspace-wide 20 teams ~180k rows (<= 100 ms warm; see 8.10 L2 fallback) |
| **trend** `open` series | L1 | same join with `s.stat_date = b.e` (last day of bucket) and `status_category = ANY(OPEN)`, `sum(stock_count)` | one day per bucket |
| **trend** compare | same | second statement with shifted range, run concurrently, merged by index position | |
| **burndown** | `cycle_snapshots` + live today | `SELECT snapshot_date, sum(scope_count) scope, sum(completed_count) done, sum(canceled_count) cancelled, sum(scope_estimate) scope_e, sum(completed_estimate) done_e, sum(scope_added_count) added FROM cycle_snapshots WHERE workspace_id=$ws AND cycle_id=$cycle AND security_level_id = ANY($vis) GROUP BY snapshot_date ORDER BY snapshot_date`; remaining = `scope - done - cancelled` (or estimate); burnup lines = done and scope; ideal line computed in Go (linear from first-day scope to 0 across cycle days, D-F23-7). Today's point (no stored row yet): `SELECT coalesce(security_level_id,NIL), status_category, count(*), sum(estimate) FROM issues WHERE workspace_id=$ws AND cycle_id=$cycle AND deleted_at IS NULL GROUP BY 1,2` using `ix_issues_cycle` (<= 50k rows/cycle), cached 60 s; restricted by `$vis` + mixed live side | <= 15 rows + one indexed aggregate; <= 40 ms |
| **velocity** | `cycle_snapshots` | `WITH c AS (SELECT id, number, name, starts_at FROM cycles WHERE workspace_id=$ws AND team_id = ANY($teams) AND completed_at IS NOT NULL AND deleted_at IS NULL ORDER BY starts_at DESC LIMIT $n) SELECT c.number, c.name, (SELECT sum(scope_estimate) FROM cycle_snapshots f WHERE f.workspace_id=$ws AND f.cycle_id=c.id AND f.snapshot_date=(SELECT min(snapshot_date) FROM cycle_snapshots m WHERE m.workspace_id=$ws AND m.cycle_id=c.id) AND f.security_level_id = ANY($vis)) AS committed, (SELECT sum(completed_estimate) FROM cycle_snapshots l WHERE l.workspace_id=$ws AND l.cycle_id=c.id AND l.is_final AND l.snapshot_date=(SELECT max(snapshot_date) FROM cycle_snapshots x WHERE x.workspace_id=$ws AND x.cycle_id=c.id AND x.is_final) AND l.security_level_id = ANY($vis)) AS completed FROM c ORDER BY c.starts_at`; unit `count` swaps the columns; average velocity line in Go | `n <= 12` cycles; <= 30 ms |
| **flow** `cfd` | L1 | `SELECT stat_date, status_category, sum(stock_count) FROM daily_issue_stats_team WHERE workspace_id=$ws AND stat_date BETWEEN $from AND $to AND ... GROUP BY 1,2 ORDER BY 1` stacked area, series order triage/backlog/unstarted/started/completed (canceled excluded unless `options.include_canceled`) | 90 d x 5 cats |
| **flow** `throughput` | L1 | trend query on `completed_count`, weekly | |
| **flow** `lead_time` / `cycle_time` (distribution) | L1 | `SELECT u.i AS bucket, sum(u.h)::bigint n FROM daily_issue_stats_team s, LATERAL unnest(s.lead_time_hist) WITH ORDINALITY AS u(h,i) WHERE s.workspace_id=$ws AND s.stat_date BETWEEN $from AND $to AND ... GROUP BY u.i ORDER BY u.i` (swap column for cycle time); Go interpolates percentiles `p` inside the bucket `[2^(k-1)h, 2^k h)`: `x = lo + (hi-lo)*(target - cumBefore)/n_k` | <= 9k rows x 16 unnest; <= 60 ms |
| **flow** `cycle_time` trend (p50/p85/p95 per week) | L1 | same with `JOIN` to the bucket array and `GROUP BY b.t, u.i`; percentiles per bucket in Go | <= 90 ms |
| **flow** `aging` (WIP age) | live | `SELECT width_bucket(extract(epoch FROM now() - i.started_at)/86400, ARRAY[1,3,7,14,30,60]) b, i.status_id, count(*) FROM issues i WHERE i.workspace_id=$ws AND i.status_category='started' AND i.deleted_at IS NULL AND i.archived_at IS NULL AND <viewer predicate incl. security> AND <compiled spec filter> GROUP BY 1,2` using `ix_issues_started_age` (R-F23-5); ceiling 250k | ~30k started rows; <= 80 ms |
| **sla** `compliance` | `sla_stats_daily` | `SELECT b.t, sum(met_count - met_late_count) ontime, sum(breached_count) breached FROM unnest($starts,$ends) b(t,e) JOIN sla_stats_daily s ON s.workspace_id=$ws AND s.stat_date BETWEEN b.t AND b.e AND s.metric=$metric AND s.team_id = ANY($sla_teams) AND s.security_level_id = ANY($vis) AND (policy/priority/customer/assignee filters) GROUP BY b.t`; compliance = `ontime/(ontime+breached)`, null when 0 | <= 45k rows/90 d |
| **sla** `breaches` | `sla_stats_daily` | `sum(breached_count)` grouped by `policy_id|priority|customer_id|assignee_id` (bar) or by bucket (trend) | |
| **sla** `response_time` | `sla_stats_daily` | avg `sum(elapsed_sum_s)::float/nullif(sum(met_count),0)`; percentiles via `unnest(elapsed_hist) WITH ORDINALITY` grouped by bucket (32 half-octave buckets), interpolated in Go; `metric` `first_response` or `resolution` | |
| **sla** `at_risk` | `sla_stats_daily` + live | series: `sum(at_risk_count)` per bucket; live panel: `issuelist.Query` with AST `{"sla_state":{"in":["at_risk","breached"]}}` ordered `sla_due`, limit 10, viewer predicates | live <= 50 ms |
| **filter_list** | live | `issuelist.Query(v, ast = widget.filter AND global filters, order_by, limit<=50)` -> `table.rows`; `visible_count` = `SELECT count(*) FROM (SELECT 1 FROM issues WHERE <predicate> LIMIT 250001) t`; hidden: 8.6 filter_list row | index-backed list query p95 <= 150 ms (budget 15) |
| **customer** `top_by_open` | `daily_issue_stats_by_customer` | `SELECT customer_id, sum(stock_count) v FROM daily_issue_stats_by_customer WHERE workspace_id=$ws AND stat_date=$to AND status_category = ANY(OPEN) AND customer_id <> $NIL AND team_id = ANY($teams) AND security_level_id = ANY($vis) GROUP BY customer_id ORDER BY v DESC, customer_id LIMIT $limit`; names resolved by 05 service | <= 60 ms |
| **customer** `requests_trend` | by_customer | trend of `created_count` for customer-linked issues | |
| **customer** `health` / `csat` | 05 | `customers.HealthDistribution`, `csat.Summary` (live, cached 5 min) | |
| **customer** `top_requested` | live | `issuelist.Query` with order `demand_customer_count desc` (or `demand_revenue_cents desc`) using `ix_issues_team_demand` / `ix_issues_ws_demand_rev`; money in workspace currency | index scan, limit 10 |
| **time** `logged_by_user` | `daily_time_stats` | `SELECT user_id, sum(logged_s) FROM daily_time_stats WHERE workspace_id=$ws AND stat_date BETWEEN $from AND $to AND team_id = ANY($teams) AND security_level_id = ANY($vis) AND F GROUP BY user_id ORDER BY 2 DESC LIMIT $limit` | |
| **time** `by_project` / `billable_split` | `daily_time_stats` | group by `project_id` (index `(ws, project_id, stat_date) WHERE project_id <> NIL`) / by `is_billable`; hours = `logged_s/3600.0` | |

Pointer (Stage 1 follow-up, Dec 4 2026): the time widgets report logged hours (per project, per person, billable split) from `daily_time_stats`: Layer 1 reporting of the owner-confirmed five-layer time tracking direction (`features/F05-issue-detail-collaboration.md` section 1.2). Timesheet, approved-time, cost and rate-based, budget and utilization reports (L3 to L5) are Missing specification; no widget or rollup for them is decided here.

Drill-down fragments (`registry.Drill`): `status_category=x` -> `{"state":{"type":{"eq":x}}}`; `team` -> `{"team":{"id":{"eq":id}}}`; `priority`, `issue_type`, `project`, `assignee`, `label`, `customer` -> analogous; created bucket -> `{"created_at":{"gte":start,"lt":end}}`; completed bucket -> `{"completed_at":...}`; canceled -> `canceled_at`; open at date (past) -> current open filter (rule 31); burndown point -> `{"cycle":{"id":{"eq":cycle}}}` + state; velocity bar -> cycle id + `completed`; SLA breached bucket -> `{"sla_breached_at":{...}}` + policy/priority; time bar -> `{"worklog":{"user":{"id":{"eq":u}},"started_on":{...}}}`.

### 8.5 Global filters mapping

`mergeGlobalFilters(spec)` maps each dimension present in `bind_global` ∩ source dimensions: `team -> team.id in`, `project -> project.id in`, `assignee -> assignee.id in` (`me` resolved to viewer id; for guests `me` is dropped), `customer -> customer.id in`, `label -> labels.id in` (rollup: `by_label`; not combinable with `group_by` of another table: planner then goes live), `date_range` replaces `spec.date_range` (not `compare`). Dimensions not supported by the widget source are reported in `meta.unfiltered=[...]` so the UI can show the "not filtered" icon (registry `sources` x `dimensions` table in `/v1/analytics/capabilities`). Intersection rule: global `team` ids are intersected with `PermittedTeams` (unknown/forbidden ids are silently dropped and must not change timing).

### 8.6 Hidden-count envelope (S1) implementation

`hidden.Compute` runs after the visible side, only when `Viewer.MemberType=='internal' && !Override && ShowHiddenCounts`; otherwise state `not_applicable` (guest/customer/link/TV, override) or `off` and **no query is issued**.
```
if effective filter references a dimension outside {team, issue_type, priority, state.type, date}  -> state=unavailable, reason=sensitive_dimension (no query)
basis := widget.Basis(spec)             // table + measure + date predicate (04 12.10 table)
one statement (hidden-safe dims only; allowed teams = $teams):
WITH vis AS (
  SELECT (security_level_id <> $NIL) AS restricted, sum(<basis measure>) v
  FROM <basis table> WHERE workspace_id=$ws AND <basis date predicate> AND team_id = ANY($teams)
    AND security_level_id = ANY($vis) AND <hidden-safe filters> GROUP BY 1),
tot AS (
  SELECT coalesce(sum(<basis measure>),0) t FROM daily_issue_level_counts
  WHERE workspace_id=$ws AND <basis date predicate> AND team_id = ANY($teams) AND <hidden-safe filters>)
SELECT coalesce(sum(v) FILTER (WHERE restricted),0) AS restricted_visible, coalesce(sum(v),0) AS visible_total, (SELECT t FROM tot) AS restricted_total FROM vis;
-- plus live mixed-level count (MixedLevels non-empty): count(*) of issues in MixedLevels matching 01 4.4 predicate and safe filters, limit 250k else state=unavailable(reason=cost); added to restricted_visible and visible_total
hidden_count  = greatest(restricted_total - restricted_visible, 0)
visible_count = visible_total
```
Basis per widget: table of 04 12.10 (`kpi/distribution/trend` = L1 stock or flow; `burndown/velocity` = `cycle_snapshots` with `security_level_id <> NIL`, team of the cycle; `flow` = completed_count or stock; `sla` = `met_count + breached_count - met_late_count` on `sla_stats_daily` (dims team, metric only, else unavailable); `time` = `entry_count` on `daily_time_stats` (team only); `customer` = `unavailable`; `filter_list` = live predicate count with `security_level_id IS NOT NULL AND NOT <visibility predicate>`). For `cycle_snapshots` the `tot` CTE reads `cycle_snapshots` itself (`security_level_id <> NIL`, last snapshot day) instead of `daily_issue_level_counts`. Timing and error shape must not depend on the existence of hidden rows (constant query shape; the statement always runs when state may be `shown`). The UI caption renders only for `state='shown' && hidden_count > 0` (section 9).

### 8.7 Scheduled reports and renderer

```
tick-reports (5 min) -> planning.claim_due_schedules(limit 200)        // draqen_system, SKIP LOCKED
  for each (ws, schedule): next := cron.Next(schedule.cron, tz, now); UPDATE next_run_at = next, last_run_at = now
       jobs.Enqueue(kind='dashboard.report', key='report:<id>:<scheduled_for>', payload{schedule_id, run_id}); INSERT run(status='queued')
worker jobs-reports (container, concurrency 4 per instance):
  1. load schedule+dashboard as run_as user (db.WithTenant); checks (rules 34-35); status 'rendering'
  2. widgets := schedule.widget_ids ?? all dashboard widgets; csv -> step 3a else 3b
  3a. for each widget: res := analytics.Query(spec, viewer(run_as)); csv + totals; zip
  3b. rt := tokens.IssueRender(ws, run_as, dashboard_id, ttl=5m)      // R-F23-9
      png/pdf := renderer.Render(url=`<app>/render/dashboards/<id>?rt=<rt>&filters=<b64 json>&lang=<lang>&tz=<tz>`,
                                 format, viewport=1600x900, scale=2, timeout=60s)
  4. files.Put(purpose='dashboard_report', expires=+30d) -> file_id
  5. deliver: users/groups -> email template `report` (subject "<dashboard> - <date>", inline thumbnail for png, link valid 7 d,
              attach only if <= 10 MB and every recipient is internal); Slack/Teams -> channel_routes file upload or link
  6. run row: status sent, duration_ms, bytes, hidden_state; events report_run.completed | failed | skipped
```
Renderer `cmd/renderer` (container image on Lambda container / ECS task in container mode, ADR-011): Node + Playwright Chromium, fonts Noto Sans + CJK + Arabic + Hebrew, `--disable-dev-shm-usage`, no network except the app origin and API (egress allow-list), one page per invocation, hard kill at 90 s. Render route `/render/dashboards/:id` (UI feature, no chrome, animations disabled, `prefers-reduced-motion`, fixed viewport, `data-ready="1"` on `<html>` when every widget finished or errored and fonts are loaded; renderer waits for it, max 45 s). PDF: A4 landscape, margins 10 mm, `break-inside: avoid` on widget frames, footer page numbers. Global concurrency cap 20 renders, per workspace 2 (queue backoff). Renders never see other tenants: the render token is single-use, scoped to one dashboard, 5 min.

### 8.8 BI read-only access (`reporting` schema)

```sql
-- planning/096_bi_credentials.sql  (R-F23-1, standard [std] columns apply)
CREATE TABLE bi_credentials (
  id uuid NOT NULL, workspace_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  label text NOT NULL CHECK (char_length(label) BETWEEN 1 AND 80),
  role_name text NOT NULL,                       -- 'rpt_' || substr(replace(id::text,'-',''),1,16)
  created_by_id uuid NOT NULL,                   -- FK users (workspace_members) per R21
  expires_at timestamptz NOT NULL CHECK (expires_at <= created_at + interval '366 days'),
  allowed_cidrs cidr[] NOT NULL DEFAULT '{}',    -- enforced by pg_hba/proxy allow-list sync job; empty = any
  include_restricted boolean NOT NULL DEFAULT false,
  revoked_at timestamptz NULL, revoked_by_id uuid NULL, last_used_at timestamptz NULL,
  PRIMARY KEY (id), UNIQUE (workspace_id, id), UNIQUE (role_name),
  FOREIGN KEY (workspace_id) REFERENCES workspaces(id));
-- index (workspace_id, created_at desc); partial (expires_at) WHERE revoked_at IS NULL. RLS standard; no password column.
```
```sql
-- planning/097_reporting_schema.sql
CREATE SCHEMA reporting AUTHORIZATION draqen_bi_admin;
CREATE TABLE reporting.role_workspace (role_name name PRIMARY KEY, workspace_id uuid NOT NULL,
  include_restricted boolean NOT NULL DEFAULT false, expires_at timestamptz NOT NULL);
-- one view per rollup, security_barrier, evaluated with the view owner's rights (owner has a USING (true) policy on the rollup tables)
CREATE VIEW reporting.daily_issue_stats_team WITH (security_barrier = true) AS
  SELECT s.stat_date, s.team_id, s.issue_type_id, s.priority, s.status_category,
         s.stock_count, s.stock_estimate, s.created_count, s.started_count, s.completed_count, s.canceled_count, s.reopened_count,
         s.completed_estimate, s.lead_time_sum_s, s.cycle_time_sum_s, s.lead_time_hist, s.cycle_time_hist
  FROM public.daily_issue_stats_team s
  JOIN reporting.role_workspace r ON r.role_name = session_user AND r.workspace_id = s.workspace_id AND r.expires_at > now()
  WHERE s.security_level_id = '00000000-0000-0000-0000-000000000000'::uuid
     OR (r.include_restricted AND pg_has_role(session_user, 'draqen_reporting_restricted', 'member'));
-- same pattern: daily_issue_stats (L0 minus nothing sensitive), daily_issue_stats_by_label, daily_issue_stats_by_customer,
-- sla_stats_daily, daily_time_stats (user_id kept, no names), cycle_snapshots (+cycle number via join), project_snapshots,
-- daily_issue_level_counts (only when include_restricted: WHERE r.include_restricted), dim_teams(id,key,name), dim_projects(id,name,status),
-- dim_statuses(id,team_id,name,category), dim_issue_types(id,name), dim_labels(id,name), dim_customers(id,name,tier_id),
-- dim_sla_policies(id,name), dim_users(id, display_name) -- display_name NULL unless setting bi.expose_user_names
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM draqen_reporting;
GRANT USAGE ON SCHEMA reporting TO draqen_reporting;
GRANT SELECT ON ALL TABLES IN SCHEMA reporting TO draqen_reporting;   -- views only; role_workspace is revoked from draqen_reporting
REVOKE ALL ON reporting.role_workspace FROM draqen_reporting;
```
Provisioning function (SECURITY DEFINER, owner `draqen_bi_admin` with CREATEROLE; EXECUTE only for `draqen_app` through the service):
```sql
CREATE FUNCTION reporting.create_login(p_role name, p_password text, p_ws uuid, p_expires timestamptz, p_restricted boolean) RETURNS void ... AS $$
BEGIN
  EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L IN ROLE draqen_reporting CONNECTION LIMIT 5 VALID UNTIL %L', p_role, p_password, p_expires);
  EXECUTE format('ALTER ROLE %I SET statement_timeout = ''30s''', p_role);
  EXECUTE format('ALTER ROLE %I SET idle_in_transaction_session_timeout = ''60s''', p_role);
  EXECUTE format('ALTER ROLE %I SET default_transaction_read_only = on', p_role);
  EXECUTE format('ALTER ROLE %I SET search_path = reporting', p_role);
  EXECUTE format('ALTER ROLE %I SET temp_file_limit = ''256MB''', p_role);
  EXECUTE format('ALTER ROLE %I SET work_mem = ''32MB''', p_role);
  IF p_restricted THEN EXECUTE format('GRANT draqen_reporting_restricted TO %I', p_role); END IF;
  INSERT INTO reporting.role_workspace VALUES (p_role, p_ws, p_restricted, p_expires);
END $$;
```
Functions `reporting.rotate_login`, `reporting.revoke_login` (`ALTER ROLE ... NOLOGIN`, `pg_terminate_backend` over `pg_stat_activity WHERE usename = p_role`, delete from `role_workspace`). Connection: instance config `reporting_endpoint` (read replica or pooler, TLS `verify-full` mandatory, `hostssl` only); `allowed_cidrs` synced to the proxy/security-group allow-list by job `bi.sync_allowlist` (Neon: IP allow-list API; RDS: SG rule per workspace group, max 20 CIDRs). Job `bi.usage_sample` (5 min) reads `pg_stat_activity` per role, updates `last_used_at`. The BI role never gets `draqen_app` GUC permissions and cannot read any non-view object (verified by the security tests of section 11).

### 8.9 Adapter contract (ClickHouse/DuckDB later)

`Plan` is an engine-agnostic IR; the Postgres adapter compiles to the SQL above, a future adapter compiles the same IR:
```go
type Plan struct {
    Scan     *Scan   // rollup scan(s)
    LiveSide *Live   // mixed-level live part (additive merge)
    Live     *Live   // pure live evaluation (issues table via issue-list compiler; PG-only)
    Hidden   *HiddenPlan
    Timeout  time.Duration
}
type Scan struct {
    Table    string            // logical rollup name (e.g. daily_issue_stats_team)
    Measures []Measure         // {Col, Agg: sum|hist_merge|ratio, As}
    Group    []string          // logical dimension names
    Buckets  []DateBucket      // {Start, End, Mode: range_sum|last_day}
    Range    DateRange
    Filters  []Pred            // {Dim, Op: in|nin|eq, Vals}
    Teams    []TeamID; Levels []LevelID // already intersected with viewer rights
}
```
Adapter rules: tables `rollup_*` mirror 04 12 (same column names); fed by the outbox topic `analytics` and `issue_events` through sink job `analytics.sink` (not built now; the contract is the Go interface + IR + `Capabilities()`); every adapter must pass `store/conformance`: a deterministic dataset (3 teams, 400 days, 6 viewers incl. mixed levels/override/customer), golden `Result` JSON for 60 specs (all widget kinds, S1 states), ordering and rounding rules (`float` 4 decimals, `int64` counts), histogram percentile equality within 1e-9 vs the Go merge code. Live-only plans (guest/customer, non-dimension predicates) always stay on Postgres (the adapter returns `ErrNeedsLive`, planner falls back).

### 8.10 Performance at 1M issues

Budget: 8-widget dashboard (mix: 2 kpi, 1 trend, 1 distribution, 1 burndown, 1 flow lead time, 1 sla, 1 filter_list) server p95 <= 1.2 s cold (all cache misses), <= 250 ms warm; each rollup widget <= 100 ms p95 at the sizes below; live widgets <= 150 ms.

| Table | Rows (20 teams, 800 d) | Widest typical read |
|---|---|---|
| L1 `daily_issue_stats_team` | ~100/team/day => 1.6M | single team 90 d: 9k rows; all teams 90 d: 180k rows |
| L0 `daily_issue_stats` | <= 3k/day => ~2.4M | one day: 3k rows |
| `daily_issue_level_counts` | <= 20% of L1 | |
| `sla_stats_daily` | <= 6k/day worst case | 90 d single team: <= 45k |
| `daily_time_stats` | ~1k/day | |

Techniques: monthly partition pruning (`stat_date` in PK), PK prefix `(workspace_id, stat_date)` for range scans, secondary `(workspace_id, team_id, stat_date)` for team-first scans, bucketed range-join via `unnest($starts,$ends)`, `QueryBatch` concurrency 8 on a dedicated pool (`analytics_pool_max=16` per instance, 4 connections per dashboard load, queue beyond), reader endpoint when configured, per-spec `statement_timeout`, `analytics_cache` TTL 60 s (30 s for TV) plus in-process LRU (10 s) and singleflight per key, `ETag/304`, lazy loading of off-screen widgets when a dashboard has > 12 widgets. If the load test (unit U22) shows workspace-wide 90-day trend > 100 ms warm, the documented fallback is optional rollup `daily_issue_stats_ws` (PK `(workspace_id, stat_date, issue_type_id, priority, status_category, security_level_id)`, same writer step; D-F23-11) which the planner prefers when no team filter applies. Writers: flow recompute per `(date, team)` <= 1 s; stock per team <= 1.5 s; L1/level counts <= 100 ms; a 10k-events/min workspace is absorbed by the 15 s batching because dirty keys collapse per `(date, team)`.

## 9. UI design

Feature folder `src/features/dashboards/` (lazy chunk; chart kit is a separate lazy chunk `dashboards-charts` <= 60 KB gz; initial route chunk <= 40 KB gz).

```
src/features/dashboards/
  routes.tsx                       // /dashboards, /dashboards/:id, /dashboards/tv, /tv/:token, /s/:token, /render/dashboards/:id
  pages/DashboardsListPage.tsx  DashboardPage.tsx  TvPage.tsx  SharedPage.tsx  RenderPage.tsx
  components/DashboardHeader.tsx  GlobalFilterBar.tsx  RefreshControl.tsx  LastUpdated.tsx  DashboardGrid.tsx
             WidgetFrame.tsx  WidgetMenu.tsx  HiddenCaption.tsx  StaleBanner.tsx  LockedTile.tsx
  editor/EditorToolbar.tsx  AddWidgetPanel.tsx  WidgetConfigPanel.tsx  SchemaForm.tsx  FilterAstEditor.tsx  gridMath.ts  useGridDrag.ts
  widgets/KpiWidget.tsx DistributionWidget.tsx TrendWidget.tsx BurndownWidget.tsx VelocityWidget.tsx FlowWidget.tsx
          SlaWidget.tsx FilterListWidget.tsx CustomerWidget.tsx TimeWidget.tsx registry.ts
  charts/Bar.tsx Donut.tsx Line.tsx StackedArea.tsx Histogram.tsx Sparkline.tsx Burndown.tsx Axis.tsx Tooltip.tsx DataTableFallback.tsx
  dialogs/ShareDialog.tsx  LinkRow.tsx  ScheduleDialog.tsx  ScheduleRunsPanel.tsx  CsvMenu.tsx
  admin/RoleTemplatesPage.tsx  DataFreshnessPanel.tsx  BiAccessPage.tsx
  state/dashboardsApi.ts (RTK Query)  useDashboardData.ts  useAutoRefresh.ts  urlState.ts  resultCache.ts (IndexedDB)  selectors.ts
  i18n/en.json
```

### 9.1 Pages and components (props, states)

| Component | Props | States |
|---|---|---|
| `DashboardsListPage` | none | tabs Mine / Shared with me / Team / Workspace / Built-in; search (local over synced `dashboard` entities); favorites section; row menu (open, duplicate, favorite, set as home, share, delete). Loading: skeleton only on first-ever load; empty: "Create your first dashboard" + templates; error; forbidden (no `dashboard.read`: page hidden from nav); offline: local list, create disabled |
| `DashboardPage` | `:id`, url state `?f=<b64 GlobalFilters>&edit=1` | loading (cached definition from sync store paints at once; data from `resultCache`), ready, partial (some widgets error/locked), error (not found -> 404 view, forbidden), offline (cached data with "Offline, last updated hh:mm" chip; refresh paused), editing |
| `GlobalFilterBar` | `value: GlobalFilters`, `onChange`, `dims: supported dims`, `canSaveDefault` | pickers reuse shared team/project/assignee/customer/label pickers; chips; "Reset", "Save as default" (owner/editor only); widgets not bound show a muted funnel-off icon with tooltip `dashboards.filter.not_applied` |
| `RefreshControl` | `refreshS`, `onChange` (owner writes `refresh_s`; viewers change locally only, stored in URL/session) | off, 30 s, 1 min, 5 min; pauses on hidden tab; spinner icon only during an in-flight manual refresh |
| `DashboardGrid` | `widgets`, `layout`, `editable`, `breakpoint` | CSS grid 12 cols, `row_height` 40 px, gap 12 px; `content-visibility: auto` per frame; mobile single column ordered by `(y,x)`; `md` 6 columns (`x' = floor(x/2)`, `w' = max(1,ceil(w/2))`), edit disabled below `md` |
| `WidgetFrame` | `widget`, `state`, `result?` | title (editable in edit mode), menu (Configure, Duplicate, Download CSV, View data table, Data info, Remove), body switch by state: ok, loading (first-ever only), error (message + Retry), locked (entitlement/permission), empty ("No data for this range"), stale (clock icon, `as_of`) |
| `HiddenCaption` | `hidden: Hidden`, `count`, `compact` | renders only for `state==='shown' && count>0`; lock icon + `analytics.hidden.annotation` (`annotation_short` on KPI/TV); tooltip `analytics.hidden.tooltip`; `aria-label` text, not interactive, no hover affordance beyond tooltip; never inside chart geometry |
| `*Widget` | `result`, `config`, `onDrill(fragment)` | per type; every chart has a "View as table" toggle (`DataTableFallback`) and an `aria-label` summary (title, total, top value) |
| `WidgetConfigPanel` | `type`, `config`, `onChange` | `SchemaForm` generated from `GET /v1/analytics/capabilities` JSON Schema + custom editors for filter AST (`FilterAstEditor` from F5) and cycle picker; live preview calls `POST /v1/analytics/query` debounced 400 ms; shows `hidden.unavailable` text in the preview "Data info" when `hidden.state==='unavailable'` |
| `ShareDialog` | `dashboardId` | tabs People (grants: user/group/role/team/workspace; customer target hidden), Links (list with prefix, expiry, access count; create with expiry, optional customer restriction, mode; shows `url` once with copy button), TV (playlist builder, large type, refresh, token URL) |
| `ScheduleDialog` | `dashboardId`, `schedule?` | cron presets (daily 08:00, weekly Mon 08:00, monthly) + advanced cron with next 5 fire times preview in tz; format; recipients picker (users/groups/emails/Slack/Teams); widgets subset; run-as (default me); mandatory acknowledge of `dashboards.schedule.warn_run_as`; "Send test now" |
| `TvPage` | `ids[]` or token | full-screen, no chrome, rotation with progress bar, `Esc` exits, cursor hidden after 3 s, Screen Wake Lock, font scale 1.5 (`large_type`), per-dashboard `seconds`; offline keeps last data + badge; reload on `dashboards` version bump |
| `RenderPage` | `:id`, `rt`, `filters`, `lang`, `tz` | no chrome, animations off, sets `data-ready` when all widgets settled |
| `DataFreshnessPanel` | none | per-rollup `last_ok_at`, lag, status, **Rebuild** (needs `analytics.rebuild`; range picker; confirm dialog) |
| `BiAccessPage` | none | endpoint block with copy, credential table, create dialog (label, expiry, CIDRs, include restricted when permitted), one-time password reveal with copy and download `.pgpass`, rotate/revoke confirms, views documentation from `GET /v1/bi/schema`, "BI tools" snippets (psql, Power BI, Metabase, Tableau) |

### 9.2 Grid editor

Custom implementation (no react-grid-layout; D-F23-6): `gridMath.ts` pure functions `collides(a,b)`, `compactVertical(items)`, `move(items, id, x, y)`, `resize(items, id, w, h)`, `clamp`, with property tests. Drag/resize with Pointer Events and `setPointerCapture`, snapping to the 12-col grid and 40 px rows, ghost placeholder animates with `transform` only (200 ms), vertical compaction after each drop. Keyboard: focus a widget frame in edit mode, `Enter` grabs, arrow keys move by 1 cell, `Shift+arrows` resize, `Enter`/`Esc` drop/cancel, live region announces "Widget Trend moved to column 3, row 2". Save: layout edits are applied locally at once; a 600 ms debounce sends `PUT /layout` (`expected_version`); success updates the version; 409 shows the conflict toast (rule 11). Undo (`Mod+Z`) stack for move/resize/add/remove/config within the session. `Add widget` panel (types grouped, locked types show a plan badge) inserts at the first free slot with the registry `default_size`. Limits shown inline (`n/30`).

### 9.3 Charts

Own SVG kit (D-F23-2): bar (horizontal/vertical, labels truncate with tooltip), donut (center total), line/area with step option, stacked area (CFD), histogram + percentile markers (lead/cycle time), burndown/burnup (actual, ideal, scope line), sparkline, SLA gauge tile (compliance % with threshold colors). Data is down-sampled to <= 400 points (LTTB) before render. Colors from CSS variables (`--dq-chart-1..8`, the final colour-blind-safe palette of design-system 2.4 (min simulated dE 12.2; series 9 and 10 do not exist, reuse series 1..8 with a different marker and dash), patterns for the first 3 series); tooltip is a Shadow-DOM-local portal. Transitions 200 ms transform/opacity only; `prefers-reduced-motion` disables them. Label formats via `Intl` with the user locale; relative large numbers (`12.4k`) with exact value in tooltip/table.

### 9.4 Sync store, indexes, mutations

- Entities in the sync store (ADR-012): `dashboard` (id, name, scope, team_id, owner_id, kind, system_key, refresh_s, global_filters, layout, widget_count, version, sort_key), `dashboard_widget` (all columns), `favorite` (target_type `dashboard`), `user_prefs.default_home*`. Local indexes: `dashboard by (scope, sort_key)`, `by owner_id`, `by team_id`, `dashboard_widget by dashboard_id`. Scope of bootstrap: dashboards visible to the user (<= ~200 rows) and their widgets (<= 6,000 rows worst case; lazily by dashboard for non-favorites).
- Not synced (server-driven, RTK Query): analytics results, schedules, links, shares, BI, freshness. Results are persisted per `{dashboardId, filtersHash}` in IndexedDB (`resultCache`, max 50 entries / 20 MB, LRU, 24 h) and painted immediately as stale-while-revalidate (`as_of` shown). Cache is wiped on sign-out, realm change and when `security.show_hidden_counts`/level membership change events arrive (`access_revoked`).
- Mutations (all optimistic with rollback toast): create/rename/duplicate/delete/restore dashboard, favorite, set as home, widget add/config/remove, layout save, global filter default save, share grants. Rollback restores the previous entity and shows an actionable toast (`dashboards.error.conflict`, `...limit_widgets`, `...limit_dashboards`, `...entitlement`). Server fallbacks: none needed for local lists; the dashboard list always has full local scope.
- Realtime: sync invalidation of `dashboard`/`dashboard_widget` from other editors updates the viewer live; if the user is in edit mode a banner offers "Reload layout".

### 9.5 Drill-down, refresh, TV, share

Drill: `onDrill(fragment)` -> `views.createTemp({ filter: and(widget.filter, globalFilters, fragment) })` -> navigate to `/issues/temp/:id` (F5); disabled for non-drillable points (pointer none, `aria-disabled`). Refresh: `useAutoRefresh` (visibility + online aware, jitter, backoff, 304), manual refresh `R` (force allowed 1 per 10 s). Last updated: `LastUpdated` shows relative time of the oldest `as_of` and a warning style if any rollup is stale (tooltip lists rollups). Opening `/tv/:token` and `/s/:token` uses `SharedPage/TvPage` with the share API (guest), no auth, no sync store, no IndexedDB.

### 9.6 Keyboard (references `08-keyboard-shortcuts.md`; contributions, not edits)

| Keys | Action | Scope |
|---|---|---|
| `G D` | Go to Dashboards | global (chord free in 08) |
| `E` | Toggle edit mode | dashboard page (needs edit right) |
| `A` | Add widget | edit mode |
| `R` | Refresh now | dashboard page |
| `T` | Start TV mode (current dashboard) | dashboard page |
| `[` / `]` | Previous / next dashboard in playlist | TV |
| `Esc` | Exit TV / edit / dialog | |
| `Delete` | Remove focused widget | edit mode |
| Arrows / Shift+Arrows | Move / resize focused widget | edit mode |
| `Mod+Z` / `Mod+Shift+Z` | Undo/redo editor change | edit mode |
| `G F` | Draqen fullscreen (08) works with TV | global |
Single-letter keys only fire with focus inside `<draqen-app>` and not in inputs. All actions exist in the command menu (`Go to dashboard...`, `New dashboard`, `Toggle edit mode`, `Start TV mode`, `Share dashboard`, `Schedule report`).

### 9.7 i18n keys (namespace `dashboards.*`, `analytics.*`; English in `i18n/en.json`, ICU)

`dashboards.title`, `dashboards.tab.mine|shared|team|workspace|builtin`, `dashboards.new`, `dashboards.customize`, `dashboards.duplicate`, `dashboards.set_home`, `dashboards.empty.*`, `dashboards.edit.enter|exit|add_widget|widgets_count`, `dashboards.widget.<type>.name|description`, `dashboards.widget.menu.*`, `dashboards.widget.locked.entitlement|permission`, `dashboards.widget.empty`, `dashboards.widget.error`, `dashboards.filter.team|project|assignee|customer|label|date_range|not_applied|reset|save_default`, `dashboards.range.last_7d|last_30d|last_90d|this_week|this_month|this_cycle|last_cycle|ytd|last_12m|custom`, `dashboards.refresh.off|30s|1m|5m|last_updated|stale|offline|rebuilding`, `dashboards.share.*`, `dashboards.link.*`, `dashboards.tv.*`, `dashboards.schedule.*` (incl. `warn_run_as`), `dashboards.csv.*` (column headers), `dashboards.error.limit_dashboards|limit_widgets|conflict|builtin_readonly|layout_overlap|unsafe_recipient|use_export|entitlement`, `dashboards.bi.*`, `dashboards.freshness.*`, `dashboards.a11y.moved`, and the 6 existing `analytics.hidden.*` keys (03 packs, 04 11.5). Pseudo-locale (`en-XA`) must not clip any control; RTL mirrors grid order and charts' axes.

### 9.8 Accessibility, responsive, smoothness, Shadow DOM

- A11y: dashboard is a `region` per widget (`aria-labelledby` title); charts `role="img"` with generated description and a toggle to a real `<table>`; color is never the only encoding (patterns, direct labels); contrast >= 4.5:1 in light/dark/high-contrast themes; focus rings; the grid editor is fully keyboard operable with live region; TV mode text >= 24 px equivalent at 1080p; `prefers-reduced-motion`; drill-down targets are buttons; hidden caption is plain text.
- Responsive: >= 1200 px 12 cols; 768-1199 px 6 cols; < 768 px single column, read-only, global filters in a bottom sheet, edit hidden.
- Smoothness (ADR-012): no spinner when cached data exists; skeleton only first-ever load; interactions < 100 ms (filter chips apply locally then fetch); layout drag at 60 fps (transform only, no layout thrash, `will-change: transform` during drag); `content-visibility: auto` + `contain-intrinsic-size` per frame; charts and grid lazy chunks prefetched on hover of the nav item and idle after dashboards list load; long tasks < 50 ms (chart layout in `requestIdleCallback` chunks for > 12 widgets).
- Shadow DOM: styles injected into the shadow root; tooltips, popovers, dialogs portal into the root's `#dq-overlay`; fullscreen for TV uses `requestFullscreen()` on the host element with fallback to the 08 overlay; Wake Lock and `visibilitychange` work through `document`; ResizeObserver per frame (single shared observer); the render route is the only place that disables animations globally.

## 10. Work units

Sizes: S <= 0.5 d, M ~1-2 d, L ~3 d (one focused session).

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| U1 | Contract + mocks + fixtures | docs/api | `contract/dashboards.yaml`, `internal/analytics/testdata/*.json`, `mock/dashboards/*.json` | F2 | spec lints (spectral), generated Go stubs compile, mock server serves all paths with fixtures for every widget type and every `hidden.state` | M | all |
| U2 | Analytics types, planner IR, spec validation | api | `internal/analytics/{api,plan_ir,spec_validate,viewer}.go` | U1, F3 | unit tests: invalid specs rejected with JSON pointers; global filter merge table-driven (6 dims x 5 sources); date preset resolution incl. week start/tz | M | U3, U7 |
| U3 | PG store: scan compile + exec | api | `internal/analytics/store/pg/*.go` | U2, 04 migrations | compiles Plan -> SQL per 8.4; golden SQL snapshots; runs on seeded Floci PG; per-spec `statement_timeout` honoured | L | U4 |
| U4 | Planner + merge + percentiles | api | `internal/analytics/planner.go`, `internal/analytics/merge.go`, `internal/analytics/cache.go` | U2 | rule 1-6 tests (each rule has a case); histogram percentile error <= 20% worst case on synthetic skew; cache key isolation by `visibility_hash` | L | U3 |
| U5 | Hidden envelope | api | `internal/analytics/hidden.go`, `internal/analytics/store/hiddenpg/hidden_sql.go` | U3, 01 `security.ViewerScope` | the 8 acceptance tests of 04 12.10 pass; constant-shape timing test | M | U6 |
| U6 | Widget registry: kpi, distribution, trend | api | `internal/analytics/widgets/{registry,kpi,distribution,trend,drill}.go`, `internal/analytics/widgets/schema/*.json` | U2, U4 | SQL per 8.4 verified on dataset; schema validation; CSV columns; drill fragments | M | U7, U8 |
| U7 | Widget registry: burndown, velocity, flow | api | `internal/analytics/widgets/{burndown,velocity,flow}.go` | U2, U4 | cfd/lead/cycle/aging/throughput return expected values vs fixtures; ideal line; today live point | M | U6, U8 |
| U8 | Widget registry: sla, filter_list, customer, time | api | `internal/analytics/widgets/{sla,filterlist,customer,time}.go` | U2, U4, 05 interfaces | permissions (`sla.report.read`, customer scope) enforced; live widgets use issue-list compiler; money conversion | M | U6, U7 |
| U9 | Rollup consumer + watermarks + cache purge | api | `internal/analytics/rollup/{consumer,watermark,purge_cache,health}.go` | 06 outbox | batching 15 s, dirty collapse at 5000, security events purge cache, replay-safe (idempotency test) | M | U10 |
| U10 | Rollup writers: flow L0, stock, L1, level counts | api | `internal/analytics/rollup/{flow_l0,stock,l1,level_counts}.go` | U9 | SQL of 8.3; equality of rollup vs brute-force query on a 100k-issue fixture for 30 days; timezone edge (DST day) | L | U11, U12 |
| U11 | Rollup writers: label, customer, sla, time | api | `internal/analytics/rollup/{by_label,by_customer,sla,time}.go` | U9 | `sla_stats_daily` matches `issue_sla` brute force incl. late-met and breach-after-outage; time recompute handles edit/delete | L | U10, U12 |
| U12 | Cycle/project snapshots + rebuild | api | `internal/analytics/rollup/{cycle_snapshots,project_snapshots,rebuild}.go` | U9 | burndown snapshots equal event replay; rebuild chunked and resumable (kill mid-run); one rebuild per workspace (409) | L | U10, U11 |
| U13 | Dashboards service: CRUD, clone, layout, widgets | api | `internal/dashboards/{service,repo,list,create,update,delete,clone,layout}.go`, `internal/dashboards/widgets_*.go` | U1, 04 tables | rules 1-11, 14 pass; concurrency tests (parallel create at limit 50; layout 409) | L | U14 |
| U28 | Dashboards HTTP handlers (list, get, create, update, delete, clone, layout, widgets) | api | `internal/http/dashboards/{list,get,create,update,delete,clone,layout,widgets}.go` | U13 | handlers bind/validate/call service/serialise only; ETag and `expected_version` per contract; permission atoms and entitlement keys enforced; handler tests with fake service | M | U14 |
| U14 | Dashboard data endpoint + CSV | api | `internal/dashboards/data.go`, `internal/dashboards/csv_handler.go`, `internal/analytics/csv.go`, `internal/http/dashboards/{data,csv}.go` | U4-U8, U13 | batch partial errors; ETag/304; CSV injection prefix; totals file; `use_export` | M | U15 |
| U15 | Shares, share links, TV tokens | api | `internal/dashboards/shares.go`, `internal/dashboards/links.go`, `internal/http/dashboards/{shares,links,share_edge}.go` | U13, 04 8.1 `auth.resolve_share` | rules 26-29; guest never gets rollups; revoked token 404 within 1 s; playlist re-authorised; per-token result cache, per-widget timeout and per-token and per-IP rate limit (rule 28; load test: 1,000 guest requests/min on one token produce at most one evaluation per widget per TTL) | M | U16 |
| U16 | Role templates, presets, provisioning | api | `internal/dashboards/templates.go`, `internal/dashboards/provision.go`, `internal/dashboards/presets/*.yaml` | U13 | idempotent `ApplyPreset` x2; provisioning at limit skipped; `set_as_home` respects explicit preference; blueprint matrix of 04 section 16 | M | U15 |
| U17 | Schedules + cron + claim + report job | api | `internal/dashboards/schedules.go`, `internal/dashboards/schedule_cron.go`, `internal/dashboards/report_job.go`, `internal/dashboards/report_deliver.go` | U13, 06 jobs/email/channels | rules 33-39; DST tests (gap/overlap); missed-run collapse; auto-disable after 3 failures | L | U18 |
| U18 | Renderer image + render token | infra/api | `cmd/renderer/**`, `internal/dashboards/report_render.go`, `infra/renderer.ts` (CDK construct is `F27-I32`; this file is the app-side contract only) | U17, R-F23-9 | PNG/PDF of a fixture dashboard byte-stable within pixel tolerance; fonts for en/ar/zh; kill at 90 s; egress allow-list test; built and shipped but inert unless `reports.renderer != off` (rule 47) | L | U17 |
| U19 | BI credentials + reporting schema | api/infra | `db/migrations/analytics/096_reporting_roles.sql`, `db/migrations/analytics/097_reporting_schema.sql`, `internal/reporting/*.go` | 06 `0001` roles, R-F23-1/7 | create/rotate/revoke work against PG16; cross-tenant probe returns 0 rows; role cannot read base tables; limits (`statement_timeout`, read-only) verified | L | all |
| U20 | UI shell: list, viewer, filter bar, refresh, TV, shared pages | ui | `src/features/dashboards/routes.tsx`, `src/features/dashboards/pages/*`, `src/features/dashboards/components/shell/*`, `src/features/dashboards/state/*` | U1 mocks, F4, F26 | stale-while-revalidate paint; URL state; auto-refresh rules (rule 30) in unit tests; TV rotation | L | U21, U22 |
| U21 | UI widgets + charts kit + hidden caption | ui | `src/features/dashboards/widgets/*`, `src/features/dashboards/charts/*`, `src/features/dashboards/components/HiddenCaption.tsx` | U1 mocks | each widget renders all fixtures; table fallback; caption only when shown && >0; visual regression snapshots (light/dark/RTL) | L | U20, U22 |
| U22 | UI grid editor + widget config panel | ui | `src/features/dashboards/editor/*`, `src/features/dashboards/components/AddWidgetPanel.tsx` | U1 mocks | gridMath property tests; keyboard move/resize; 60 fps drag trace; 409 conflict flow; schema-generated forms match capabilities snapshot | L | U20, U21 |
| U23 | UI dialogs: share, TV, schedule, CSV menu | ui | `src/features/dashboards/dialogs/*` | U1 mocks | token URL shown once; cron next-5 preview; run-as warning acknowledged; error mapping | M | U24 |
| U24 | UI admin: role templates, freshness, BI access | ui | `src/features/dashboards/admin/*` | U1 mocks | rebuild confirm; one-time password reveal; plan-locked states | M | U23 |
| U25 | Seed data, 1M-issue dataset generator, presets fixtures | infra | `tools/seed/analytics/*.go` | 04 migrations | generates 1M issues + 800 days of events + rollups in < 20 min; deterministic seed | M | U3+ |
| U26 | Contract tests | api | `tests/contract/dashboards_contract_test.go` | U1, U13-U19 | every path/status/schema validated against `contract/dashboards.yaml` (Schemathesis + examples) | M | U27 |
| U29 | Renderer gate: switch, entitlement `reports.snapshots`, usage meter | api/ui | `internal/dashboards/renderer_gate.go`, `internal/dashboards/renderer_gate_test.go`, `src/features/dashboards/components/dialogs/FormatPicker.tsx` | U17, U18, F25 entitlements | rule 47: with `reports.renderer=off` png/pdf create returns 422 `renderer_unavailable(instance_off)`, without entitlement `not_entitled`; existing png/pdf schedules `skipped` `renderer_off` without counting toward auto-disable; CSV unaffected; meter `reports.snapshot_renders` +1 per rendered file only on success; quota 429; UI shows locked option; toggling on makes next run render | M | U20 |
| U27 | E2E + performance + security suites | infra | `e2e/dashboards/*.spec.ts`, `perf/analytics/*.k6.js`, `security/dashboards/*_test.go` | U13-U24, U25 | section 11 scenarios green on Floci CI; budgets met; time logged per person visible to every viewer with `analytics.query` on the team (D-F23-9), 403 without | L | - |

## 11. Test plan

**Unit.** gridMath (collision, compaction, bounds) property tests; cron next-fire with DST; date preset resolution (week start Sun/Mon, tz UTC+14/-12); histogram bucket function equals SQL bucket function on 10k random values; percentile interpolation vs exact (<= 20% worst, < 8% typical on log-normal); additive merge of rollup + live sets; CSV escaping (`=cmd|...`, quotes, newlines, BOM); filter AST -> rollup dimension mapping; ETag stability.
**Contract.** OpenAPI conformance for every operation; error shapes (`application/problem+json`, `code` values of section 4); pagination cursors; `expected_version` 409 body contains current object; `Idempotency-Key` replay returns identical body; no `gate_failed` responses.
**Integration (Floci/docker PG16).**
1. Rollup vs truth: seed 100k issues over 60 days with random events (status changes, moves, priority, assignee, label, level changes, deletes); run writers; for 200 random specs compare rollup result to the live brute-force result: equal for stock, flow counts, SLA counts, time sums; histograms equal.
2. Replay idempotency: deliver every outbox event twice and out of order; tables identical.
3. DST day and timezone change: day windows 23 h/25 h; changed workspace tz leaves old days unchanged.
4. Rebuild: kill the worker mid-chunk, resume; result equals a fresh rebuild; second rebuild request returns 409.
5. Import: import job of 10k historical issues triggers rebuild; widgets show `rebuilding` until done.
6. Cache: two viewers with different security scopes never share an entry (`visibility_hash`); security level change purges; TTL expiry; singleflight collapses 50 concurrent identical queries into 1 DB statement.
7. Schedules: due schedule claimed once under 2 concurrent ticks; run-as loses access -> `skipped`; 3 failures auto-disable; PNG/PDF produced and stored 30 d; email with link for external recipient only when allowed.
8. Role template provisioning: concurrent `member.joined` + `role_assignment.created` produce exactly one clone; user at 50 dashboards skipped.
9. BI: create credential, connect with `psql` (sslmode verify-full), `SELECT` from each view; `SELECT * FROM issues` denied; `SET ROLE`/`SET app.workspace_id=...` does not widen access; credential of workspace A reads 0 rows of workspace B; expiry and revoke terminate sessions; `include_restricted=false` yields no `security_level_id <> NIL` rows.
**Security.**
- Tenant isolation: for every endpoint, token of workspace B against ids of A returns 404 (not 403); analytics specs with A's team ids from B return empty and identical timing within noise.
- IDOR: dashboard, widget, schedule, link, credential ids across workspaces and across users (edit with view-only share -> 403).
- Visibility: viewer lacking team T gets no T data in groups, no T names; private-team and `own`-mode viewers are evaluated live; customer/guest viewers get only `customer_shared` data; guest never sees `hidden_count` (null) and totals do not change when restricted issues are added (S1 test 6).
- S1 acceptance tests (04 12.10 tests 1-8) automated against the API, including filter by assignee -> `unavailable` and unknown-vs-invisible `security_level` equality of timing/shape.
- Injection: SQL via filter AST values, `group_by`, `granularity`, `timezone` (allow-list + parameterization; fuzz 100k cases, zero string-built SQL); CSV formula injection; cron DoS (interval check, max fire simulation); SSRF via renderer URL (allow-list: only app origin); JWT render token replay (single use), cross-dashboard use (rejected).
- Share links: brute-force token space (32-byte), constant-time compare, revoked/expired 404, rate limits (60/min/token), no `include_internal` key accepted.
**Performance (k6 + dataset of U25).** 1M issues, 20 teams, 800 days of rollups (L1 1.6M rows, L0 2.4M), 20% restricted variant. Scenarios: (a) 200 concurrent users opening an 8-widget dashboard cold: server p95 <= 1.2 s, error rate < 0.1%; (b) 1,000 TV viewers on 50 link tokens refreshing every 60 s: DB statements/sec bounded by the number of tokens x widgets (cache sharing), p95 <= 150 ms; (c) writer load: 10k events/min for 1 h: freshness SLO (flow p95 <= 60 s, today stock <= 5 min); (d) rebuild 365 days at 1M issues <= 60 min; (e) per-widget table of 8.4 each within its cost bound (EXPLAIN plans checked in CI for partition pruning and index use); (f) report render of a 12-widget dashboard <= 30 s p95.
**Accessibility.** axe-core on list, viewer, editor, dialogs, TV; keyboard-only completion of "create dashboard, add 3 widgets, move one, save, share, schedule"; screen reader scripts (NVDA/VoiceOver) for the grid move announcements; chart table fallback equals data; contrast checks in 3 themes; reduced-motion run.
**i18n.** Pseudo-locale `en-XA` and RTL (`ar`) snapshots of all pages; ICU plurals for `analytics.hidden.*`; number/date formats; CSV header localisation; report render in `ar` and `zh` with embedded fonts.
**Migration.** 096-098 up/down on a populated DB; expand/contract rehearsal; builtin preset re-sync keeps user clones; rollup tables created by 04 untouched.

## 12. Observability

- **Logs** (structured JSON): `request_id, workspace_id, user_id, actor_type, dashboard_id, widget_id, widget_type, spec_hash, plan (rollup|live|mixed), rollup, cache (hit|miss|stale|bypass), exec_ms, rows_scanned, hidden_state, approximate, timeout, error_code`; writer logs `rollup, ws, date, team, rows_written, dirty_keys, duration_ms, attempt`; report logs `schedule_id, run_id, format, widgets_total, widgets_failed, bytes, render_ms, deliver_ms`. Never log filter literals that may contain customer names at info level, never log hidden counts, never log tokens or passwords.
- **Metrics:** `analytics_query_duration_ms{widget,plan,cache}` histogram; `analytics_cache_hit_ratio`; `analytics_live_fallback_total{reason}`; `analytics_timeout_total`; `analytics_hidden_state_total{state}`; `rollup_lag_seconds{rollup}` (from `analytics_watermarks`); `rollup_run_duration_ms{rollup}`; `rollup_dirty_keys{rollup}`; `rollup_failed_total`; `dashboard_load_ms` (client RUM: first paint with data, p50/p95); `dashboard_widgets_per_dashboard`; `report_run_total{status}`; `report_render_ms`; `bi_active_credentials`; `bi_connections`; analytics pool wait time.
- **Traces:** one span per `QueryBatch` with child spans per spec and per SQL statement (attributes: rollup, rows, partition count); render job spans through the renderer (page load, ready wait, capture).
- **Alarms:** rollup lag > 3x interval for 10 min (page); `rollup.failed` events; analytics p95 > 1.2 s for 15 min on dashboard data; timeout rate > 2%; cache hit ratio < 40% for 1 h; live fallback share > 30% (planner regression); report failure rate > 10%; renderer OOM/timeouts; BI credential used from non-allowed CIDR (proxy log); share link access spike (> 10x baseline) per token.
- **Dashboards (ops):** "Analytics health" (lag per rollup, writer durations, dirty keys, cache ratio, plan mix), "Reports" (runs, failures, render time), "Dashboards usage" (loads, TV tokens, top widgets), "BI".

## 13. Rollout

- **Entitlements:** `dashboards` (Free: basic widget types, personal + shared dashboards), `dashboards_adv` (Plus: `flow`, `sla`, `customer`, `time`), `share_links` (Pro: links, TV tokens), `public_snapshot` (Enterprise), `scheduled_reports` (Plus), `bi_access` (Plus), `reports.snapshots` (PNG/PDF renderer; Enterprise, default off with the instance switch `reports.renderer`, rule 47). Limits are settings, not entitlements.
- **Flags (instance config):** `analytics.adapter=postgres` (future `clickhouse`), `analytics.live_fallback_enabled` (default true; kill switch to force rollup-only with `unavailable` for non-dimension filters), `dashboards.reports_enabled` (kill switch for scheduler), `dashboards.links_enabled`, `bi.enabled`. Workspace kill: setting `dashboards.enabled` (default true).
- **Migration ordering:** 04 rollup tables and S1 migration 064 -> this feature's 096/097/098 -> deploy writers (consumer starts reading from `analytics_watermarks.last_sync_id`) -> backfill job `analytics.rebuild` for existing workspaces (800 days or since first issue, low priority) -> enable read path per workspace once `rollup_lag` is healthy and the first rebuild completed (`analytics_ready` flag in `analytics_watermarks`; before that widgets use live queries with the 250k ceiling and a "preparing data" banner) -> builtin presets applied by blueprint apply or `dq dashboards apply-preset <key>` CLI for existing workspaces.
- **Backfills:** rollups per workspace as above; role-template provisioning is not retroactive unless the admin presses "Provision now" (`backfill:true`).
- **Docs to update:** `ui/dashboards.md` (status reviewed, API section links this doc), `08-keyboard-shortcuts.md` (section 9.6 contributions), `catalogs/events.md` via `addenda/F23-events.md`, `data-model/04` requests R-F23-1..4, `data-model/03` R-F23-6, `data-model/02` R-F23-5, `data-model/06` R-F23-7/10, `data-model/01` R-F23-9, `data-model/05` R-F23-8, admin guide pages (BI access, scheduled reports, TV mode).

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F23-1 | TV/share tokens vs internal data | (a) token principal is a guest (04 8.1): walls show only customer-visible data; internal walls use a logged-in kiosk Viewer session; (b) allow internal-aggregate tokens (`include_internal`, rejected by 04) | (a) | internal team walls need a kiosk login (session upkeep); (b) needs 01/04 to reopen D-plan-7 and risks exposing internal aggregates by URL **ANSWERED (batch 7): default (a) confirmed** |
| D-F23-2 | Chart implementation | (a) own SVG kit (bar, donut, line, stacked area, histogram, burndown); (b) uPlot + custom; (c) ECharts | (a) | build effort higher (U21) but bundle <= 60 KB and render-in-Chromium parity; (c) costs ~300 KB gz |
| D-F23-3 | What BI views expose | (a) unrestricted rows only, no user names, restricted counts via credential flag requiring `security.level.override`; (b) everything incl. levels | (a) | (b) leaks restricted volumes and user names to anyone with a DB tool; (a) means BI totals differ from admin dashboards for non-override |
| D-F23-4 | Customer-org dashboard share target | (a) rejected at launch (`feature_not_enabled`); portal dashboards later; (b) enable now | (a): CA/CU hold no `dashboard.read` by default and 04 requires a customer-safe check | (b) needs portal UI, customer predicate on every widget and role grants |
| D-F23-5 | Renderer runtime | **ANSWERED Nov 17 (DECISIONS-ANSWERED): built (a) Playwright/Chromium container image on Lambda container, default OFF** (`reportsRenderer: off`), enabled per deployment/workspace when someone pays; entitlement `reports.snapshots` + usage meter (rule 47, U29, F27-I32) | (a) | image size/cold start (~3-6 s) only matters when enabled |
| D-F23-6 | Grid library | (a) custom `gridMath` + pointer events; (b) react-grid-layout | (a) | (b) saves ~1 d but adds ~25 KB gz and weaker keyboard/a11y control |
| D-F23-7 | Burndown ideal line | (a) linear across calendar days; (b) working days from the team's calendar (05) | (a) | weekend dips show as behind-ideal; switch is a Go-only change |
| D-F23-8 | Percentile precision | (a) log2 histogram interpolation (error <= ~20% worst, < 8% typical); (b) t-digest column; (c) exact only live | (a) | stakeholders may require tighter SLA percentiles; (b) needs a new array/bytea column and merge function |
| D-F23-9 | Per-user logged time visibility | (a) anyone with `analytics.query` on the team sees `logged_by_user`; (b) own time only | **ANSWERED (batch 7): (a)** time logged per person is visible to anyone with analytics access for the team; no extra atom | none |
| D-F23-10 | Report scheduler cadence | (a) 5-min tick (06 `tick-reports`), runs start <= 5 min late; (b) 1-min tick | (a) | users scheduling "08:00" get 08:00-08:05; (b) triples claim-function load |
| D-F23-11 | Workspace-wide trend performance | (a) no extra rollup, verify in U27; (b) build `daily_issue_stats_ws` now | (a), with (b) as the documented fallback | workspace-wide 90-day widgets may exceed 100 ms warm until (b) lands (cached anyway) |

## 15. Definition of done

- [ ] `contract/dashboards.yaml` merged, SDKs regenerated, mock server serves fixtures, contract tests green.
- [ ] Migrations 096-098 applied and reversible; requests R-F23-1..10 acknowledged by owners.
- [ ] All rollup writers produce results equal to brute force on the 100k fixture; replay and rebuild tests green; freshness SLOs met under U27 load.
- [ ] All 10 widget types implemented with registry entries, SQL per 8.4, CSV columns, drill fragments, schema JSON; capabilities endpoint matches the UI form snapshot.
- [ ] S1: hidden envelope on every widget, acceptance tests 1-8 green, guests/customers/links get `not_applicable`, CSV totals file, report event carries only state.
- [ ] Dashboard 8-widget budget met at 1M issues (server p95 <= 1.2 s cold, UI first useful paint < 1.5 s), recorded in the perf dashboard.
- [ ] Grid editor keyboard accessible; axe clean; RTL and pseudo-locale snapshots approved.
- [ ] Share links, TV, schedules (PNG/PDF/CSV), role templates, builtins, BI credentials functional end to end in the Floci CI suite.
- [ ] Security suite green (tenant isolation, IDOR, injection, token replay, BI isolation).
- [ ] Events registered (`addenda/F23-events.md`), permission atoms verified (no new atoms), entitlement keys `dashboards`, `dashboards_adv`, `share_links`, `public_snapshot`, `scheduled_reports`, `bi_access` set, settings registered (R-F23-6), i18n keys added, metrics/log fields present, kill switches documented, docs of section 13 updated.
