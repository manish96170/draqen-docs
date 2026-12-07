# F08c Insights additions: Effort and Triage time, scatterplot, burn-up and flow, click-to-filter, more host pages (addendum to F08)

Status: draft (written Dec 7 2026 from owner answers B50-17, B50-13 and B49-1; docs only, nothing built; **everything here ships after the first release**)
Phase: 3     Priority: P3     Stream: S6 / U2
Depends on: F08 (insights contract `POST /v1/issue-views/insights`, units F08-U42 and U43, decision D-F08-11), F07b (facet panel and the "See issues" chip), F07c (`added_to_cycle` definition), F23 (rollups), F10 (project pages), F09 (triage fields)     Blocks: none

Tier Plus, entitlement `view_insights`, flag `features.issueInsights` (F08 6, `ui/issue-list-surfaces.md` 6). Reference product: Linear (paraphrased from its public insights help page). Hand-over rows: `build/PENDING_FEATURE_DOCS.md` H13 to H17 (IN-03, IN-06, IN-07, IN-08, IN-13).

## 1. Summary and scope
Decided in batch 50 (B50-17, all recommended, all after the first release):
| Entry | Decision |
|---|---|
| H13 | Measures **Effort** (sum of estimates; an unestimated issue counts as zero) and **Triage time** (from triage events) |
| H14 | **Scatterplot** for time measures with markers at the 25th, 50th, 75th and 95th percentile; up to 2,000 points, then sampled; titles only of issues the viewer can read; the data table stays the accessible alternative |
| H15 | **Burn-up and cumulative flow** only on team, project and cycle scopes (rollup-backed), **not** on arbitrary saved views |
| H16 | **Click-to-filter** reuses the transient "See issues" chip of F07b (B50-13) |
| H17 | Insights on **project** pages yes, on **cycle** pages no (cycle charts of F11 already exist) |
Insights stay **live-query** for aggregates (D-F08-11): caps of 50,000 issues in scope, 4 s timeout, 30 s cache per viewer and spec hash. The facet tabs in the Insights panel are the shared component of F07b (B49-1, both on by default, B50-10).
Out of scope: dashboards (F23 owns widgets), new chart types beyond bar, scatter and the two time series, export formats (unchanged: CSV, Markdown, image).

As-built check (Dec 7 2026): no insights code exists on `draqen-api` main (`internal/issueviews` is a stub); the F08 contract is a proposal, so this addendum extends a proposal and cannot contradict built behaviour.

## 2. Dependencies
Consumed: F07 compiler and viewer predicate; `issues.estimate_points` (numeric(8,2)), `issues.triage_entered_at`, `issues.triaged_at` (data-model 02); `issue_events`; rollups `daily_issue_stats_team` (L1), `project_snapshots`, `cycle_snapshots` with `security_level_id` (data-model 04 5.10, 6.2, 12; F23 8.4); `estimates.scale` setting; F07b facet component; F07c `cyclemembership.Planned`.
Provided: request and response additions (section 4), the series endpoint, the click mapping (section 7).

## 3. Data
No new table. Requests: none beyond existing columns and rollups. Storage of the insight spec on pages that have no saved view (project pages, team pages): key `ui.insights.<scope_kind>:<scope_id>` in `user_prefs` (JSON, per user, no migration), mirroring `saved_view_user_state` for views. Entitlement and flag as above.

## 4. API contract (additions to F08 4; extension names per B48-1)

### 4.1 `POST /v1/issue-views/insights` (existing fragment, additive fields)
```yaml
                measure: { type: string, enum: [issue_count, cycle_time, lead_time, issue_age, time_in_status, effort, triage_time] }
                result: { type: string, enum: [aggregate, points], default: aggregate, description: 'points only for time measures (cycle_time, lead_time, issue_age, time_in_status, triage_time)' }
                percentiles: { type: boolean, default: false, description: 'time measures: add p25, p50, p75, p95 overall and per slice value' }
                point_limit: { type: integer, minimum: 1, maximum: 2000, default: 2000 }
```
Response additions: `percentiles: {overall: {p25,p50,p75,p95,n}, by_slice: {<key>: {...}}}` (seconds, null when `n` is 0) and, for `result: points`, `points: [{issue_id, identifier, title, value_s, slice_key, segment_key}]`, `point_count` (all matching issues), `sampled` (true when `point_count` exceeded `point_limit`). Errors as before plus `insights.measure_slice_unsupported` (422), `insights.points_not_allowed` (422, non-time measure), `insights.effort_mixed_scales` (422).

### 4.2 `POST /v1/issue-views/insights/series` (new, burn-up and flow)
```yaml
  /issue-views/insights/series:
    post:
      operationId: queryViewInsightSeries
      summary: Time series from rollups for a team, project or cycle scope (burn-up, cumulative flow). Not available for arbitrary saved views
      x-slice: after
      x-permissions: [issue.read]
      x-entitlement: view_insights
      x-cost: { base: 10 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [scope, chart]
              properties:
                scope: { type: object, required: [kind, id], properties: { kind: { type: string, enum: [team, project, cycle] }, id: { type: string, format: uuid } } }
                chart: { type: string, enum: [burn_up, cumulative_flow] }
                step: { type: string, enum: [week, month], default: week }
                from: { type: string, format: date }
                to: { type: string, format: date }
                include_archived: { type: boolean, default: false }
      responses:
        '200': { description: 'points per step: scope, started, completed, canceled (burn_up) or stock per status category (cumulative_flow); computed_at; rollup_lag_s', content: { application/json: { schema: { $ref: '#/components/schemas/InsightSeries' } } } }
        '402': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
        '422': { description: 'insights.scope_unfiltered_only (a user filter or view filter other than the scope is present), validation_failed, range too long (more than 104 steps)', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
```
**Why rollups:** a burn-up for an arbitrary filter would have to be rebuilt from `issue_events` (a partitioned, append-only table), which is costly and has no cap-friendly shape. The three rollup tables already hold daily scope, started, completed and canceled counts per `security_level_id`. The viewer's series is the sum of the NIL level plus the levels the viewer may see (data-model 04 12.10), so restricted issues never contribute. The series only answers "all issues of the scope", so a request that carries any additional filter is refused with `insights.scope_unfiltered_only` and the UI disables the chart type with the reason "Burn-up uses all issues of this team, project or cycle". `rollup_lag_s` tells the UI how stale the last point is.

## 5. Definitions (testable)
- **Effort.** `sum(coalesce(estimate_points, 0))` per slice and segment, in the unit of `estimates.scale` (points, hours, t-shirt mapped numbers, fibonacci). If the scope mixes teams with different scales, the request fails with `insights.effort_mixed_scales`; the UI disables Effort with the reason. An unestimated issue adds 0 and the table footer shows "N unestimated". The measure is not defined for `scale = none` (hidden).
- **Triage time.** `triaged_at - triage_entered_at` in seconds for issues that have both; issues still pending in triage are excluded and counted in the footer "N still in triage". Only the **latest** triage episode counts (the columns hold the latest values; earlier episodes live only in `issue_events`, D-F08c-2).
- **Percentiles.** Computed over the full set with `percentile_cont(ARRAY[0.25,0.5,0.75,0.95]) WITHIN GROUP (ORDER BY value_s)`, never over the sample. Overall and per slice value; a slice with fewer than 5 issues shows no percentiles ("too few").
- **Points sample.** When `point_count > point_limit`, take `point_limit` points ordered by `hashtext(issue_id::text || spec_hash)` ascending (deterministic, stable across refresh), `sampled: true`. Outliers above the 99th percentile are always included (up to 50 extra points) so the plot never hides the worst cases.
- **Visibility.** The viewer's predicate is applied before everything; titles and identifiers are returned only for readable issues; a point whose issue became unreadable between two refreshes simply disappears.
- **Added to cycle.** Slice value from F07c (`Planned` function); unchanged here.

## 6. Permissions and visibility
Atoms unchanged (`issue.read`; saving into a view `view.edit`); entitlement `view_insights` (402/403 per B44-4 X5). The series endpoint and points are never available to customers and guests. Hidden values: no hidden row (B50-12 applies to the facet tabs; insight buckets that would be empty after the viewer predicate are simply absent). `security.show_hidden_counts` (F23) does not apply to insights.

## 7. Click-to-filter (H16)
A click on a bar, a segment, a table row, a table column or a cell creates **transient chips** exactly as in F07b (RULE-8 to 11): one chip per facet, chips ANDed, URL `see=<facet>:<key>`, removable, never saved unless "Save as new view".
| Click target | Chips created |
|---|---|
| Bar (slice value) | one chip: the slice facet with that key |
| Segment of a bar, or a table cell | two chips: slice and segment facets |
| Table row | the slice chip; table column header: the segment chip |
| `No value` bucket | the facet with key `none` (no value filter, e.g. `assignee null`) |
| `Other` bucket | not clickable (no single predicate); tooltip "Other combines N values" |
| Date-axis bucket (week, day, month) | one chip with facet `created_date` (or `completed_date`, `started_date`, `canceled_date`, `due_date`) and the bucket key, which the server expands to `gte` start and `lt` next start in the workspace timezone (same expansion as `registry.Drill` of F23 8.4, reused) |
| Scatter point | opens the issue (peek); a drag-selected percentile band creates a chip on the measure range (`cycle_time gte x and lt y`), after the first scatter unit |
| Burn-up and flow chart points | not clickable in the first version |
The set of "See issues" facets in the registry (F07b section 4) is extended with the slice facets and date axes; the registry marks which are chip-capable. The chip filters the **issue list** behind the panel, not the insight itself (the chart keeps showing the view, RULE-1 of F07b). Mobile: a tap on a bar opens the chip bar; long press is not used.

## 8. Host pages (H17)
| Page | Insights | Default spec when nothing is saved |
|---|---|---|
| Saved view | yes (existing) | the view's saved insight |
| Team issue lists | yes (existing) | `issue_count` by `status` |
| Project issue list (F10) | **yes (new)** | `issue_count` by `status`, segment none; burn-up available |
| Cycle issue list (F11) | **no** (cycle charts exist: burndown, velocity, scope creep, CFD) | not applicable |
| My issues, inbox, customer or guest pages | no | not applicable |
The slot is shared with the details panel and is mutually exclusive with it (F08 6). On pages without a saved view the chosen measure, slice, segment and options are stored per user (section 3). Burn-up and flow are offered on team, project (and cycle charts stay in F11) scopes only.

## 9. UI, states, mobile, accessibility
Components (F08-U43 folder `insights/`): `InsightsChart` gains `ScatterChart` (SVG, own kit, F23 8.x "Own SVG kit"), `SeriesChart` (burn-up lines: scope, started, completed; cumulative flow: stacked areas by status category), `PercentileMarkers`, `ChartTypeSwitch` (Bar, Scatter for time measures; Burn-up, Flow on rollup scopes). States per chart: loading skeleton, ready, empty ("No issues match"), too large (`insights_too_large`, hint to narrow), timeout (retry), `scope_unfiltered_only` (chart type disabled with reason), sampled ("Showing 2,000 of N issues"), rollup lag note, forbidden/entitlement (upgrade card), offline (last result marked stale).
Accessibility: every chart has the data table as its accessible equivalent (percentiles in the table footer; the scatter table lists the points in pages of 50); markers use shape plus dash pattern, not colour alone (design-system chart palette redundancy rule); keyboard: arrow keys move between points in a series, `Enter` opens the issue or applies the chip; `prefers-reduced-motion` disables animation. i18n namespace `insights.*`.
Mobile and tablet (`ui/responsive-pwa.md`): the panel is a full-screen sheet; scatter supports pinch zoom on percentile bands; burn-up uses a simplified two-line view; the data table is a stacked list.

## 10. Backend design
Packages: `internal/issueviews/insights_measures.go` gains `effort.go`, `triage_time.go`; `insights_points.go` (sampling), `insights_percentiles.go`; `insights_series.go` (rollup readers, level sum); handler `handler_insights_series.go`. SQL examples:
```sql
-- Effort per slice (status), same WHERE as the list
SELECT i.status_id, COALESCE(sum(i.estimate_points),0) AS v, count(*) FILTER (WHERE i.estimate_points IS NULL) AS unestimated
FROM issues i WHERE <scope> AND <filter> AND <visibility> GROUP BY i.status_id;
-- Triage time percentiles, overall
SELECT percentile_cont(ARRAY[0.25,0.5,0.75,0.95]) WITHIN GROUP (ORDER BY extract(epoch FROM i.triaged_at - i.triage_entered_at))
FROM issues i WHERE <scope> AND <filter> AND <visibility> AND i.triaged_at IS NOT NULL AND i.triage_entered_at IS NOT NULL;
-- Burn-up for a project, viewer's levels
SELECT snapshot_date, sum(scope_count) scope, sum(started_count) started, sum(completed_count) completed
FROM project_snapshots WHERE workspace_id=$1 AND project_id=$2 AND snapshot_date BETWEEN $3 AND $4
  AND (security_level_id = $6 OR security_level_id = ANY($5)) GROUP BY snapshot_date ORDER BY 1;
```
`$5` is the viewer's visible security levels from the visibility composer and `$6` is the NIL level uuid. The 50,000 scope cap and the 4 s timeout of F08 apply to aggregates and points; series are bounded by 104 steps. Cache: `(viewer epoch, spec hash, chart)` for 30 s; series 5 minutes (rollup cadence). Indexes: those of the list query; none new (to be confirmed by EXPLAIN in the perf spec).

## 11. Business rules and edge cases
- **RULE-1.** A time measure on `result: points` returns issues with a defined value only; excluded counts are reported as footers, never as negative values.
- **RULE-2.** Percentiles ignore the sample (section 5) and equal the values a SQL oracle computes on the same set (test).
- **RULE-3.** Changing the filter, scope or measure cancels in-flight requests; stale responses (older `computed_at`) are dropped.
- **RULE-4.** `include_archived` applies to aggregates and points; series follow the rollup definition (archived counted as in the rollup, flagged in the footer).
- **RULE-5.** `effort` with slice `estimate` is rejected (`insights.measure_slice_unsupported`).
- **RULE-6.** Saving a project-page insight stores the per-user preference; "Set default for everyone" exists only on saved views (`view.edit`).
- **RULE-7.** A time-series point for today is read live from the rollup's "today row" the way F23 8.4 does it (cached 60 s); the lag field covers the rest.
- **RULE-8.** No export of other users' hidden data: CSV and Markdown exports are built client side from the response and therefore contain only what the viewer received.

## 12. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F08-U52 | API: Effort and Triage time measures, mixed-scale guard, footers | api | after | `internal/issueviews/{insights_effort.go,insights_triage_time.go}` | F08-U42 | definitions of section 5; SQL oracle tests; restricted-fixture parity with the list | S | |
| F08-U53 | API and UI: points, percentiles, sampling, scatter chart, accessible table | api+ui | after | `internal/issueviews/{insights_points.go,insights_percentiles.go}, src/features/issue-list/insights/ScatterChart.tsx` | F08-U52, F08-U43 | RULE-1, RULE-2; sampling determinism; outliers kept; keyboard and screen reader tests | M | |
| F08-U54 | API: `POST /v1/issue-views/insights/series` (team, project, cycle scopes) and the series charts | api+ui | after | `internal/issueviews/{handler_insights_series.go,insights_series.go}, src/features/issue-list/insights/SeriesChart.tsx` | F08-U43 | level-sum security test; `scope_unfiltered_only`; lag field; 104 step cap | M | |
| F08-U55 | UI: click-to-filter mapping to F07b chips (bars, cells, date axes, scatter band) | ui | after | `src/features/issue-list/insights/clickToFilter.ts` | F07-U37, F08-U43 | table above; Other not clickable; date bucket expansion in workspace timezone | S | |
| F08-U58 | UI: insights host on the project issue list, per-user storage of the spec | ui | after | `src/features/projects/insights/ProjectInsightsHost.tsx` | F08-U43, U-F10-22 | section 8; cycle pages have no panel | S | |
Unit ids F08-U52 to U55 follow F08b (F08-U48 to U51) and are free in the CSV on Dec 7 2026.

## 13. Test plan
Unit: measure definitions, sampling, percentile oracle, chip mapping, host table. Contract: both endpoints (402, 403, 404, 422 codes). Security: restricted fixtures for owner, member, limited member (aggregates, points, titles, series sums); IDOR on scope ids; cache key epoch. Performance (targets to be measured, not claims): aggregates within the F08 insights budget (4 s cap, p95 target 1.2 s at 50,000 issues), points with sample under 600 ms, series under 150 ms from rollups. Accessibility and i18n: table equivalents, pseudo-locale, RTL, reduced motion. E2E (three engines): choose Effort by assignee, scatter of cycle time with percentile markers, click a bar, remove the chip; burn-up on a project; cycle page has no panel. Mobile: sheet, pinch, tap to chip. Error cases: too large, timeout, mixed scales, unfiltered-only, entitlement.

## 14. Observability and rollout
Metrics `insights_requests_total{measure,result}`, `insights_series_total{chart}`, `insights_sampled_total`, `insights_timeout_total`, `insights_rollup_lag_seconds`. Rollout: flag `features.issueInsights` (default off), entitlement `view_insights` (Plus); no backfill; kill switch by flag; ships with F08-U42 and U43.

## 15. DECISIONS-NEEDED
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F08c-1 | Burn-up on views with extra filters | refused (`insights.scope_unfiltered_only`) | chart availability |
| D-F08c-2 | Triage time uses only the latest triage episode | yes | measure definition |
| D-F08c-3 | Outliers above p99 always included in the sample (up to 50 extra) | yes | point count |
| D-F08c-4 | Percentile band drag creates a range chip | after the first scatter unit | UI only |
| D-F08c-5 | Series for team scope reads `daily_issue_stats_team` (L1) with the same level-sum rule | yes | confirm with F23 owner |

## 16. Definition of done
- [ ] Units F08-U52 to U55 and the F10 host unit built after owner confirmation and after the first release.
- [ ] Percentiles equal a SQL oracle; sampling deterministic.
- [ ] No leak of restricted titles or counts in any chart, table, export or cache.
- [ ] Cycle pages have no insights panel; project pages have one.
- [ ] Contract paste check done.
