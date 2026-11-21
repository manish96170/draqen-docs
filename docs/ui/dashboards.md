# UI: Dashboards and reports (reviewed)

Provenance: Nov 16 answers. Related: `15-performance-budget.md`, catalog I1-I6, `11-data-model.md` 3.x dashboards.

## 1. Structure
`/dashboards` list: **built-in** (Team health, Cycle, SLA, Support, Customer, Time) and **custom**; sharing per user/group/role/team; role templates (decided) preloaded by blueprint (Developer, Product, Support lead, Ops/Management). Favorites and "set as home" (see my-issues home).

## 2. Editor (decided)
Grid editor with drag/resize/snap, add widget panel (types: distribution, trend, burndown/velocity, flow metrics, SLA, filter list, customer, time, KPI tile), widget config (filter AST, group by, metric, date range, comparison period, chart type), preview.
- **Global filters** bar on every dashboard (team, project, assignee, customer, date range, label) applied to all widgets that support them.
- **Drill-down:** click a segment/point opens the underlying filtered issue list (saved temp view).
- **Auto refresh** (30 s / 1 / 5 min / off) with "last updated" indicator; heavy widgets use cached rollups.
- **TV mode:** full-screen, large type, rotating dashboards, no chrome. Two wall-display modes (F23 D-F23-1): (a) **logged-in kiosk session** of a Viewer member at `/dashboards/tv?ids=a:30,b:45` shows the dashboard with that member's normal permissions; (b) **TV token URL** `/tv/<token>` (read-only, expiry, up to 10 playlist entries) runs as a **guest principal**: it shows only customer-visible (`customer_shared`) data, no internal aggregates, no hidden-count annotation, no rollups (live evaluation), and only guest-safe widgets (`kpi`, `distribution`, `trend`, `filter_list`, source `issues`, no group by project/assignee/label/customer); creation fails with 422 for other widget types. Internal-aggregate tokens do not exist.
- **Guest and TV links (N15 a, Nov 20):** token and share links evaluate live as the guest principal (no guest rollup series for launch) with a per-token result cache (`dashboards.link_cache_ttl_s`, default 60 s), a per-widget timeout and a rate limit per token (F23 rule 28); a second rollup series is deferred until a customer uses TV mode at scale. Embedded deep links to `/s/<token>` and `/tv/<token>` are deferred (N20).
- **Share and schedule:** share link `/s/<token>` (token shown once, expiry, optional customer/org restriction `restrict_customer_id`; guest principal, same guest-visible data and guest-safe widget rule as TV tokens; max 10 active links per dashboard; Pro plan `share_links`), scheduled email/Slack with PNG/PDF snapshot (job queue), CSV per widget.

## 3. Data and performance
Widgets call `POST /v1/analytics/query` with a spec; `Analytics` interface (Postgres rollup adapter now, ClickHouse/DuckDB adapter later). Rollups: `daily_issue_stats`, `cycle_snapshots`, `sla_stats`, time rollups; recompute jobs; per-widget timeout and cache TTL; permission and customer-visibility predicates applied inside the query spec. Budget: dashboard of 8 widgets loads < 1.5 s at 1M issues using rollups.

## 4. Permissions and plans
`dashboard.view/create/share`, data limited by viewer permissions; advanced widgets (flow metrics, customer, SLA) by plan; BI read-only access and scheduled reports from Plus.

## 5. API
`/v1/dashboards`, `/v1/dashboards/{id}/widgets`, `POST /v1/analytics/query`, `/v1/dashboards/{id}/share` (user/group/role/team shares, internal), `POST/GET /v1/dashboards/{id}/share-links` + `DELETE .../share-links/{link_id}` (token returned once, `purpose=tv` for TV) and the unauthenticated `GET /v1/share/{token}/dashboard` (see F23 section 4), `/v1/dashboards/{id}/schedules`.

## 6. Decisions (Nov 16)
Max 30 widgets per dashboard, 50 dashboards per user. Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Dashboard (header only), Team, Project, Member |
| On demand / RTK Query | widget data and rollups always from the server via RTK Query (no local evaluation); share and TV tokens |
| Mutations | dashboard and widget edits (RTK Query mutation, not queued) |
| Server fallback | server only |
