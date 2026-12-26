# F08 Team issues page: list, table, board, timeline, graph layouts

Status: draft for review (Nov 17). Follows `features/_CONVENTIONS-v2.md`. UI-heavy; the backend is small (view data endpoints, reorder, bulk, undo, per-user display override).
Sources: `ui/issue-list.md` (decisions Nov 16), `ui/issue-detail.md` (peek), `ui/responsive-pwa.md`, `ui/views-search-home.md`, ADR-012 (local-first engine), `08-keyboard-shortcuts.md`, `15-performance-budget.md`, data model `02` 3.6/3.26/5/6, `03` 3.34, `04` 9.1-9.8.

## 1. Summary and scope

Route `/teams/:key/issues[/active|/backlog|/triage|/board|/cycles|/projects|/views|/queue]` (ui/issue-list s1). One page component hosts five layouts over one **view model**: `list`, `table`, `board`, `timeline`, `graph` (display options v1, `saved_views.display.layout`). Everything is computed **locally** in a worker when the data is in the sync store (ADR-012) and falls back to the server query for what is not local.

### In scope (launch)
- Tab strip (system views + pins), toolbar, URL state, user override of display options per view, "dirty vs saved view" handling, save view `Alt+V`.
- Layouts: list (grouped, sub-grouped, nested sub-issues), table (cell editing, resizable/reorderable columns), board (columns, swimlanes, WIP limits, per-column quick add), timeline (date bars, drag to reschedule, dependency arrows), graph (relation graph).
- Grouping and sub-grouping (max 2 levels), collapse, show empty groups, column picker, density, manual order (`sort_key`), non-manual sort.
- Inline pickers, hover actions, context menu, drag and drop (reorder, move between groups/columns, gate prompt), keyboard alternatives, multi-select, bulk bar, quick look, peek routing `?peek=`.
- Virtualization/windowing, rendering pipeline, local query engine integration, skeleton/empty/error/offline states, responsive (tablet, phone card list), perf targets, undo toasts.
- Backend: `POST /v1/issue-views/query|group-page|counts`, `GET /v1/teams/{team_key}/issue-tabs`, `POST /v1/issues/reorder`, `POST /v1/issues/batch-update`, `POST /v1/issues/undo`, `GET|PUT|DELETE /v1/views/{id}/me-display`.

### Out of scope (owned elsewhere; consumed through interfaces in section 2)
Filter builder and text query language (F12), saved view CRUD/sharing/pins (04 views API), issue detail content (peek body), issue composer/quick-add internals, triage actions (`/triage/*`), Cycles/Projects/Views tab pages (own features), support queue columns' SLA logic (05), sync engine (F26), shell/keymap/popover kit (L1/F4), field pickers (kit; F08 only binds them).
Customer/guest portal lists reuse `ListView` in **server-driven mode** only (section 9.3); their page chrome belongs to `customers-support.md`.

### Launch-scope notes
WIP limits and swimlanes (catalog F7, "P2") ship at launch because launch happens only when everything is done (`18-parallel-build-plan.md`). Entitlement: all layouts `core`; Support queue tab needs `service_desk` + atom `servicedesk.read`. No new tables except the per-user display override (request to 04, section 3).

## 2. Dependencies

### 2.1 Consumed (assumptions in bold)
| From | Interface | Assumption |
|---|---|---|
| F26 sync engine | `syncStore` (RTK entity adapters), `IssueIndexWorker` host, `mutationQueue.enqueue(m)`, `useSyncStatus()` | Store holds open issues + updated in last N days of the user's teams (ADR-012 1). Delta packets drive `engine.applyDelta`. Mutations carry `Idempotency-Key`, `expected_version`, rollback hook. **Worker host is shared: F08 registers the `issueView` module on it** (message types in 9.3). |
| 02 issues core (API) | `GET /v1/issues/{id|key}`, `PATCH /v1/issues/{id}` (partial; `422 gate_failed`), `POST /v1/issues` | `IssuePatch` accepts: `status_id, priority, assignee_ids[], label_ids[]/label_ids_add/remove, project_id, milestone_id, cycle_id, estimate_points, due_date, start_date, parent_id, custom{}, resolution_id, comment{body_json,visibility}` (comment for `comment_required` gates). |
| F04 server | `issues.Service.Patch(ctx, actor, ref string, in PatchInput, opt WriteOptions) (*Issue, error)` (gates in-tx via F06 `workflow.Engine.CheckChange`), `Move(ctx, actor, ref, m MoveInput, opt)`, `Archive/Delete/Restore(ctx, actor, ref, ...)`, `Batch(ctx, actor, BatchInput) (BatchResult, error)` (<= 250 items, per-item savepoint), `issues.port.SetSortKeys(ctx, tx, []KeyAssign)` (**new unit F04-U31**),  `filterc.Compile(ast, ctx) (sqlFrag, args, error)` (02 s6), `visibility.Predicate(ctx) sqlFrag` (01 4.4 + S1 + R8.3) | F08 never writes `issues` rows except `sort_key` (reorder) through `issues.port.SetSortKeys` (F04-U31). |
| 03 | `settings` registry (`triage.enabled`, `service_desk.enabled`, cycles on, `issues.undo_window_hours`), `statuses` order, `workflow_gates`, `field.config.read` (effective config for gate prompt fields), `user_prefs.density/default_issue_layout` | Registry keys requested in section 3.2 (R-F08-4). |
| 04 views | `saved_views` rows (system `team.*`, `queue.*`), `saved_view_pins`, `views.SeedSystem`, `display` schema v1 (9.8), `POST /v1/views` | Display schema v1 plus the v1.1 additions of section 3.3. |
| 05 | `servicedesk.read`, SLA columns data on issue (`sla_state`, `sla_next_due_at`) | Present on `IssueListItem`. |
| L1 shell / F4 kit | `KeymapProvider.register(scope, bindings)`, `Popover`, `Menu`, `Dialog`, `Toast.show({undo})`, `Tooltip`, `Avatar`, pickers (`StatusPicker, PriorityPicker, AssigneePicker, LabelPicker, ProjectPicker, CyclePicker, EstimatePicker, DatePicker, TeamPicker`), `useBreakpoint()` (container-based), router (`useSearchParams`, `navigate({replace})`) | Pickers expose `{open, anchorEl, value, onChange, mode:'single'|'bulk'}`. |
| issue-detail feature | `<IssueDetail host="peek"|"page" ref={key} onClose listContext/>` (F05 section 9; F05 has no `quicklook` host: quick look is F08's own lightweight card, `mode`/`issueKey` props do not exist), `prefetchIssueDetail(id)` | Peek opens < 100 ms from cache. |
| F12 filter | `<FilterBar ast onChange/>`, `parseQuery(text)->ast`, `astToText(ast)` | AST = 04 9.7. |
| composer | `openComposer({team_id, status_id?, assignee_id?, parent_id?, ...context})`, `<InlineQuickAdd context onCreated/>` | |

### 2.2 Provided
**Go (`internal/issueviews`)**
```go
type ViewSpec struct {
    TeamID      uuid.UUID        // zero = workspace-level view (My issues uses it)
    Filter      json.RawMessage  // filter AST v1 (04 9.7)
    GroupBy     []string         // 0..2 of status assignee priority project cycle label customer issue_type component none
    OrderBy     []OrderTerm      // {Field, Dir}; Field "manual" => sort_key
    ShowSubIssues bool
}
type Service interface {
    Query(ctx context.Context, spec ViewSpec, firstPerGroup int, fields []string) (QueryResult, error)
    GroupPage(ctx context.Context, spec ViewSpec, groupKey string, after string, first int, fields []string) (Page, error)
    Counts(ctx context.Context, items []CountItem) (map[string]Count, error)
    Tabs(ctx context.Context, teamKey string) ([]Tab, error)
}
type Reorderer interface {
    Reorder(ctx context.Context, in ReorderInput) (ReorderResult, error) // atomic; gates in-tx
}
type Bulk interface {
    Apply(ctx context.Context, in BatchInput) (BatchResult, error)       // per-item results
}
type Undoer interface {
    Undo(ctx context.Context, changeGroupID uuid.UUID) (UndoResult, error)
}
```
**Go shared lib** `internal/sortkey`: `Between(lo, hi string) string`, `BetweenN(lo, hi string, n int) []string`, `Valid(k string) bool`; **TS twin** `src/shared/sortkey/index.ts` with identical signatures and the same test vectors (section 8.2).

**TypeScript (`src/features/issue-list`)**
```ts
export function IssueListHost(props: { teamKey: string; tab: TabKey }): JSX.Element // route component
export function IssueViewSurface(props: IssueViewSurfaceProps): JSX.Element        // reusable by My issues, project/cycle issue lists, saved view page
export interface IssueViewSurfaceProps {
  scope: { kind: 'team'; teamId: string } | { kind: 'workspace' } | { kind: 'project'; projectId: string } | { kind: 'cycle'; cycleId: string };
  baseFilter: FilterAst;              // ANDed under user filter, not editable by the user
  viewId?: string;                    // saved view
  defaults: Partial<DisplayOptions>;  // tab preset
  mode: 'local' | 'server';
  presetColumns?: ColumnKey[];        // e.g. support queue
  capabilities: { reorder: boolean; bulk: boolean; create: boolean; layouts: Layout[] };
}
export function useIssueView(spec: ViewSpecInput): { status: 'loading'|'ready'|'error'; model: FlatModel; groups: GroupInfo[]; counts: CountMap; error?: ApiError; refetch(): void }
export const issueActions: ActionRegistry // shared with command menu and shortcuts (section 9.9)
export function GatePromptDialog(props: GatePromptProps): JSX.Element // also used by issue detail, export through src/shared index
```
**REST**: section 4 (`contract/issue-views.yaml`). **Events**: section 5. **Store entities**: `view_user_state` (read/write, own only).

## 3. Data

### 3.1 Tables read (no ownership)
`issues` (02 3.6; columns used by the list: `id, identifier(derived), number, team_id, issue_type_id, title, status_id, status_category, priority, priority_sort, assignee_id, parent_id, depth, project_id, milestone_id, cycle_id, estimate_points, start_date, due_date, sort_key, triage_state, sla_state, sla_next_due_at, customer_id, child_count, child_done_count, comment_count, attachment_count, visibility, security_level_id, version, updated_at, created_at, archived_at, deleted_at`), `issue_assignees`, `issue_labels`, `issue_components`, `issue_relations`, `statuses`, `workflows`, `labels`, `projects`, `cycles`, `components`, `customers`, `saved_views`, `saved_view_pins`, `user_prefs`, `settings`, `issue_undo_entries` (02 3.26), `workflow_gates` (03; evaluated by the write path, not read by F08).
Indexes relied on (numbers = 02 3.6.1 and 02 s5 map): 1 `(team_id, sort_key, id)`, 2 default priority sort, 6/7 per-status manual/priority, 8-11 Active/Backlog, 12 triage, 14/15 queue, 23 assignee, 24 `(parent_id, sort_key, id)`, 25 project/cycle/milestone, 26 customer, 16 demand, `issue_labels` and `issue_components` reverse indexes.

### 3.2 New objects (requests to other domains; F08 never redefines their tables)
**Request R-F08-1 to 04: table `saved_view_user_state`** (per-user override of display options, so a user can change grouping/columns/density on a shared or system view without editing it; ui/issue-list s3 "user can override per view").
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | tenant composite FK |
| saved_view_id | uuid | no | `(workspace_id, saved_view_id) -> saved_views(workspace_id,id)` ON DELETE CASCADE |
| user_id | uuid | no | composite FK `workspace_members(workspace_id,user_id)`; user reference (R21: `reassign_user` keeps target's row, drops source's) |
| display | jsonb | no | partial display options v1.1 (only overridden keys); `CHECK (jsonb_typeof(display)='object' AND octet_length(display::text) <= 16384)` |
| display_schema_version | smallint | no default 1 | |
| collapsed_groups | jsonb | no default `'[]'` | kept apart so frequent collapse toggles do not touch the version of `display` |
| version | int | no default 1 | optimistic concurrency |
| created_at / updated_at | timestamptz | no | |
PK `(workspace_id, saved_view_id, user_id)`; index `(workspace_id, user_id)`. RLS standard; API only reads/writes own row. Retention: deleted with the user's membership or view. Realtime: `change_log` entity_type `view_user_state`, audience self (addendum F08-events).
**Request R-F08-2 to 04**: display options **v1.1** (additive; `display_schema_version` stays 1 for old rows, v1.1 keys optional): `sub_issue_depth` (int 0..5, default 1), `board.card_fields` (string[]; keys of the column catalog 9.6, default `["priority","key","title","labels","assignee","due_date","estimate","sub_progress"]`), `board.wip_limits` shape fixed as `{"<status_id>": int>=1}` (v1 left `{}` undefined), `board.collapsed_columns` (status/group ids), `table.frozen_columns` (int 0..3, default 2: priority/key... frozen = leftmost N visible), `columns[].pinned` removed (not needed). `timeline.group_by_swimlane` not added (timeline uses `group_by[0]` rows).
**Request R-F08-3 to 02**: (a) `sort_key` changes do **not** bump `issues.version` nor `updated_at` (reordering must not produce 409s on concurrent edits nor reorder "recently updated" lists); trigger 3.6.4 must exclude `sort_key`. (b) `issues.port.SetSortKeys(ctx, tx, []KeyAssign)` primitive (owned by F04-U31) (writes sort_key, writes `change_log` + outbox `issue.reordered`, no version bump). (c) endpoint `GET /v1/issues/{id|key}` supports `include=detail_min` (title, description_json, labels, assignees, parent, children, relations, custom) for prefetch on hover. (d) new issues get `sort_key = sortkey.Between("", min live sort_key of the team)` (top of manual order).
**Request R-F08-4 to 03**: settings keys (registry contributions, s13): `issues.list.default_group_by` (e: status,assignee,priority,project,cycle,label,customer,issue_type,component,none; default `status`; scope W,T; lock yes; edit atom `team.settings.defaults.edit` / `workspace.settings.edit`); `issues.list.default_layout` (e: list,table,board; default `list`; W,T); `issues.list.show_sub_issues` (b; default false; W,T); `issues.board.wip_mode` (e: off,soft,hard; default `soft`; W,T). User layout default stays `user_prefs.default_issue_layout`.
**Request R-F08-5 to 06**: job kind `issues.rebalance_sort_keys` (queue `dq-jobs-bulk`), change_log entity_type `view_user_state`.

**Request R-F08-6 to the keyboard doc (`08-keyboard-shortcuts.md`, Selection and lists)**: add `[` / `]` = move focused/selected card to the adjacent board column (src Draqen), `Left/Right` = collapse/expand group or parent row, `Space` = quick look (already used in ui/issue-list s4), `Mod+Shift+Z` = redo client undo.

### 3.3 Migration ordering
Module `issueviews` has no own tables. Order: 02 migration for sort_key trigger exclusion (R-F08-3a) -> 04 migration `saved_view_user_state` -> 06 job kind registration -> F08 code. Contract file `contract/issue-views.yaml` merges after `issues.yaml` and `views.yaml`.

### 3.4 Effective display options (precedence, highest first)
1. URL params (`layout, group, sub, sort, cols, density, q/filter, peek`) = ephemeral, shown as "unsaved changes" chip.
2. `saved_view_user_state.display` (own override; also holds collapsed groups).
3. `saved_views.display` (view; system tab views are rows: `team.all`, `team.active`, `team.backlog`, `team.board`, `team.triage`, `queue.*`).
4. Team settings (`issues.list.*`), then workspace settings.
5. `user_prefs.density` / `default_issue_layout` apply only to keys not set above (density: user pref wins over view density unless the user has no pref; layout: view wins).
6. Code defaults (section 9.6).
Merge is shallow per top-level key except `columns` (replaced whole) and `board` (merged per key). Implemented once in `src/features/issue-list/display/resolveDisplay.ts` and mirrored in Go (`display.Resolve`) for server-driven mode; both tested with one shared JSON fixture.

## 4. API contract

Conventions: `12-api-conventions.md` (snake_case, `first` default 50 max 250 + `after`, keyset cursors, `application/problem+json`, `X-Request-Id`, `Idempotency-Key` honoured 24 h on POST/PUT, `expected_version` -> `409 conflict`, `422 gate_failed`). Every handler calls `authz.Can` and appends the central visibility predicate (01 4.4, S1 security levels, R8.3 customer visibility); restricted or invisible ids behave as `not_found` (no existence leak). Rate-limit cost (Linear-style points, 12 s8): query = `1 + nodes returned`, group-page = nodes returned, counts = `1 + items`, reorder = `ids`, batch-update = `2 x ids`, undo = `ids`, tabs/me-display = 1.

Endpoint summary:
| Operation | Atom(s) | Entitlement | Notes |
|---|---|---|---|
| `GET /v1/teams/{team_key}/issue-tabs` | `issue.read` (+`issue.triage` for Triage, `servicedesk.read` for Queue) | `core`, `service_desk` for queue | Resolves tab strip |
| `POST /v1/issue-views/query` | `issue.read` | `core` | Server fallback + server-driven mode; groups with first page |
| `POST /v1/issue-views/group-page` | `issue.read` | `core` | Next page of one group |
| `POST /v1/issue-views/counts` | `issue.read` | `core` | Tab/view counts (triage badge, queue badge) |
| `POST /v1/issues/reorder` | `issue.update` (+`issue.transition` if `status_id` in patch; each patched field `field.<key>.edit`) | `core` | Atomic; gates in-tx |
| `POST /v1/issues/batch-update` | `issue.bulk_update` + per-op atom (`issue.transition`, `issue.archive`, `issue.delete`, `issue.restore`, `issue.move_team`, `label.assign`, `field.<key>.edit`), re-checked per item | `core` | <= 250 ids, per-item results |
| `POST /v1/issues/undo` | atom of the original action, re-checked | `core` | uses `issue_undo_entries` |
| `GET/PUT/DELETE /v1/views/{id}/me-display` | `view.read` + `me.prefs.edit` | `core` | own override |
| `POST /v1/issue-views/insights` | `issue.read` | `view_insights` (Plus), flag `features.issueInsights`; **after the first release, batch 33 proposal** | view-scoped aggregate: measure, slice, segment (`ui/issue-list-surfaces.md` 6); cost 25 |

### contract/issue-views.yaml
```yaml
openapi: 3.1.0
info:
  title: Draqen issue views, reorder, bulk
  version: 1.0.0
servers:
  - url: /v1
security:
  - bearerAuth: []
paths:
  /teams/{team_key}/issue-tabs:
    get:
      operationId: getTeamIssueTabs
      summary: Tab strip for the team issues page
      x-permissions: [issue.read]
      x-entitlement: core
      x-rate-limit-cost: 1
      parameters:
        - { name: team_key, in: path, required: true, schema: { type: string, pattern: '^[A-Za-z][A-Za-z0-9]{1,9}$' } }
      responses:
        '200':
          description: Visible tabs in display order
          content:
            application/json:
              schema:
                type: object
                required: [tabs]
                properties:
                  tabs:
                    type: array
                    items: { $ref: '#/components/schemas/IssueTab' }
        '404': { $ref: '#/components/responses/Problem' }
  /issue-views/query:
    post:
      operationId: queryIssueView
      summary: Groups with counts and a first page of issues per group (server fallback and server-driven mode)
      x-permissions: [issue.read]
      x-entitlement: core
      x-rate-limit-cost: '1 + nodes returned'
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/ViewQueryRequest' }
      responses:
        '200':
          description: Result
          content:
            application/json:
              schema: { $ref: '#/components/schemas/ViewQueryResponse' }
        '400': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /issue-views/group-page:
    post:
      operationId: queryIssueViewGroupPage
      summary: Next page of one group (keyset)
      x-permissions: [issue.read]
      x-entitlement: core
      x-rate-limit-cost: nodes returned
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/GroupPageRequest' }
      responses:
        '200':
          description: Page
          content:
            application/json:
              schema: { $ref: '#/components/schemas/GroupPageResponse' }
        '400': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
  /issue-views/counts:
    post:
      operationId: countIssueViews
      summary: Counts for tab badges and views (capped at 10000)
      x-permissions: [issue.read]
      x-entitlement: core
      x-rate-limit-cost: '1 + items'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                items:
                  type: array
                  minItems: 1
                  maxItems: 20
                  items:
                    type: object
                    required: [key, spec]
                    properties:
                      key: { type: string, maxLength: 64 }
                      spec: { $ref: '#/components/schemas/ViewSpec' }
      responses:
        '200':
          description: Counts by key
          content:
            application/json:
              schema:
                type: object
                required: [counts]
                properties:
                  counts:
                    type: object
                    additionalProperties: { $ref: '#/components/schemas/Count' }
  /issues/reorder:
    post:
      operationId: reorderIssues
      summary: Atomic manual reorder, optionally with a field change (drop into another group or column)
      description: >
        Places `ids` (in the given order) directly between `above_id` and `below_id` in the team-wide manual order
        and, when `patch` is present, applies the patch to every id in the same transaction (gates run in-transaction; one
        failure rolls back everything). Omitting both anchors keeps existing keys (drop into an empty group). All ids must be
        in the same team. Retry after `gate_failed` with the same body plus the missing fields in `patch`.
      x-permissions: [issue.update]
      x-entitlement: core
      x-rate-limit-cost: ids
      parameters:
        - { $ref: '#/components/parameters/IdempotencyKey' }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/ReorderRequest' }
      responses:
        '200':
          description: Applied
          content:
            application/json:
              schema: { $ref: '#/components/schemas/ReorderResponse' }
        '403': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /issues/batch-update:
    post:
      operationId: batchUpdateIssues
      summary: Bulk bar operations; per-item results
      description: >
        Up to 250 ids. Each item runs in its own savepoint unless `atomic` is true. HTTP 200 whenever the request was
        well formed, even if some items failed; inspect `results[]`. `422 validation_failed` only for a malformed request.
        For more than 250 items the client sends several requests with the same `change_group_id` (UUIDv7 generated client side).
      x-permissions: [issue.bulk_update]
      x-entitlement: core
      x-rate-limit-cost: 2 x ids
      parameters:
        - { $ref: '#/components/parameters/IdempotencyKey' }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/BatchRequest' }
      responses:
        '200':
          description: Per-item results
          content:
            application/json:
              schema: { $ref: '#/components/schemas/BatchResponse' }
        '402': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /issues/undo:
    post:
      operationId: undoIssueChange
      summary: Undo a delete, archive, team move, merge or bulk change within the undo window
      x-permissions: ['<original action atom, re-checked>']
      x-entitlement: core
      x-rate-limit-cost: ids
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [change_group_id]
              properties:
                change_group_id: { type: string, format: uuid }
      responses:
        '200':
          description: Undone (possibly partially)
          content:
            application/json:
              schema: { $ref: '#/components/schemas/UndoResponse' }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '410': { $ref: '#/components/responses/Problem' }
  /issue-views/insights:
    post:
      operationId: queryIssueViewInsights
      summary: View insights aggregate (batch 33 proposal, after the first release). Viewer's predicate, never the owner's
      x-slice: after
      x-permissions: [issue.read]
      x-entitlement: view_insights
      x-rate-limit-cost: 25
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [measure, slice]
              properties:
                view_id: { type: string, format: uuid, description: 'one of view_id or spec' }
                spec: { type: object, description: 'ViewSpec filter and team scope as in issue-views/query' }
                measure: { type: string, enum: [issue_count, cycle_time, lead_time, issue_age, time_in_status] }
                status_id: { type: string, format: uuid, description: 'with measure time_in_status' }
                slice: { type: string, enum: [status, status_type, assignee, creator, priority, label, label_group, customer, issue_type, team, project, initiative, cycle, added_to_cycle, created_date, completed_date, started_date, canceled_date, due_date] }
                segment: { type: [string, 'null'], description: 'same values as slice except the date axes; null = no segment' }
                granularity: { type: string, enum: [day, week, month], default: week }
                include_archived: { type: boolean, default: false }
                tz: { type: string }
      responses:
        '200':
          description: buckets with per-segment values; truncated flags when top-N applied
          content: { application/json: { schema: { $ref: '#/components/schemas/InsightsResult' } } }
        '402': { $ref: '#/components/responses/Problem' }
        '422': { description: 'insights_too_large (over 50,000 issues in scope), validation_failed', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '504': { description: insights_timeout (4 s), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /views/{id}/me-display:
    parameters:
      - { name: id, in: path, required: true, schema: { type: string, format: uuid } }
    get:
      operationId: getViewMeDisplay
      summary: Own display override for a saved view (empty override when none)
      x-permissions: [view.read]
      x-rate-limit-cost: 1
      responses:
        '200':
          description: Override
          content:
            application/json:
              schema: { $ref: '#/components/schemas/ViewUserState' }
        '404': { $ref: '#/components/responses/Problem' }
    put:
      operationId: putViewMeDisplay
      summary: Replace own display override (partial display options v1.1 plus collapsed groups)
      x-permissions: [view.read, me.prefs.edit]
      x-rate-limit-cost: 1
      parameters:
        - { $ref: '#/components/parameters/IdempotencyKey' }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [display]
              properties:
                display: { $ref: '#/components/schemas/DisplayOptions' }
                collapsed_groups:
                  type: array
                  maxItems: 500
                  items: { type: string, maxLength: 200 }
                expected_version: { type: integer, minimum: 1 }
      responses:
        '200':
          description: Saved
          content:
            application/json:
              schema: { $ref: '#/components/schemas/ViewUserState' }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
    delete:
      operationId: deleteViewMeDisplay
      summary: Reset own override to the view's display
      x-permissions: [view.read, me.prefs.edit]
      x-rate-limit-cost: 1
      responses:
        '204': { description: Reset }
components:
  # InsightsResult (batch 33, after the first release): {total, measure, slice, segment, buckets: [{key, label, value, by_segment: {key: value}}], segments: [{key, label}], truncated: {slices: bool, segments: bool}, computed_at, spec_hash}. Limits: 50,000 issues, 200 slice buckets (top 199 + Other), 12 segments (top 11 + Other), 4 s timeout, 30 s cache per (viewer, spec hash), 6 queries per user per minute. Defined in ui/issue-list-surfaces.md 6.
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  parameters:
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: false
      schema: { type: string, maxLength: 128 }
  responses:
    Problem:
      description: application/problem+json (codes unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal)
      content:
        application/problem+json:
          schema: { $ref: 'common.yaml#/components/schemas/Problem' }
  schemas:
    IssueTab:
      type: object
      required: [key, kind, route, label, visible]
      properties:
        key: { type: string, description: 'all | active | backlog | triage | board | cycles | projects | views | queue | pin:<saved_view_pins.id>' }
        kind: { type: string, enum: [view, page] }
        route: { type: string, description: 'relative to /teams/{key}' }
        saved_view_id: { type: [string, 'null'], format: uuid }
        system_key: { type: [string, 'null'] }
        label: { type: string, description: 'i18n key for system tabs, literal name for pinned views' }
        count: { type: [integer, 'null'], description: 'only triage (pending) and queue (unassigned)' }
        visible: { type: boolean }
    ViewSpec:
      type: object
      required: [filter]
      properties:
        team_id: { type: [string, 'null'], format: uuid }
        scope: { type: object, description: 'optional {project_id|cycle_id|saved_view_id}; ANDed with filter', additionalProperties: false, properties: { project_id: { type: string, format: uuid }, cycle_id: { type: string, format: uuid }, saved_view_id: { type: string, format: uuid } } }
        filter: { $ref: 'common.yaml#/components/schemas/FilterAst' }
        group_by:
          type: array
          maxItems: 2
          items: { type: string, enum: [status, assignee, priority, project, cycle, label, customer, issue_type, component, none] }
        order_by:
          type: array
          maxItems: 3
          items:
            type: object
            required: [field, dir]
            properties:
              field: { type: string, enum: [manual, priority, updated_at, created_at, due_date, sla_due, title, estimate, status, assignee] }
              dir: { type: string, enum: [asc, desc] }
        show_sub_issues: { type: boolean, default: false }
    ViewQueryRequest:
      allOf:
        - $ref: '#/components/schemas/ViewSpec'
        - type: object
          properties:
            first_per_group: { type: integer, minimum: 0, maximum: 100, default: 25 }
            fields: { type: array, maxItems: 40, items: { type: string }, description: 'projection; unknown keys => validation_failed; hidden fields (field.<key>.view) are dropped silently' }
            include_empty_groups: { type: boolean, default: false }
    ViewQueryResponse:
      type: object
      required: [groups, last_sync_id]
      properties:
        groups: { type: array, items: { $ref: '#/components/schemas/Group' } }
        total_count: { type: integer }
        count_capped: { type: boolean }
        last_sync_id: { type: integer, format: int64 }
    Group:
      type: object
      required: [key, field, value_id, count, nodes, page_info]
      properties:
        key: { type: string, description: '<field>:<value id or none>; sub-group key = parentKey|<field>:<value>' }
        field: { type: string }
        value_id: { type: [string, 'null'] }
        count: { type: integer, minimum: 0 }
        count_capped: { type: boolean }
        nodes: { type: array, items: { $ref: 'issues.yaml#/components/schemas/Issue' } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
        sub_groups: { type: array, items: { $ref: '#/components/schemas/Group' } }
    GroupPageRequest:
      allOf:
        - $ref: '#/components/schemas/ViewSpec'
        - type: object
          required: [group_key]
          properties:
            group_key: { type: string, maxLength: 200 }
            after: { type: string, description: opaque keyset cursor }
            first: { type: integer, minimum: 1, maximum: 250, default: 50 }
            fields: { type: array, maxItems: 40, items: { type: string } }
    GroupPageResponse:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: { type: array, items: { $ref: 'issues.yaml#/components/schemas/Issue' } }
        page_info: { $ref: 'common.yaml#/components/schemas/PageInfo' }
    Count:
      type: object
      required: [count, capped]
      properties:
        count: { type: integer, minimum: 0 }
        capped: { type: boolean, description: true when the real count is >= 10000 }
    ReorderRequest:
      type: object
      required: [ids]
      properties:
        ids: { type: array, minItems: 1, maxItems: 250, uniqueItems: true, items: { type: string, description: uuid or identifier } }
        above_id: { type: string, description: 'issue that ends up directly above the moved block' }
        below_id: { type: string, description: 'issue that ends up directly below the moved block' }
        patch: { $ref: 'issues.yaml#/components/schemas/IssuePatch' }
        expected_versions: { type: object, additionalProperties: { type: integer, minimum: 1 }, description: 'only meaningful when patch is present (sort_key alone never conflicts)' }
        change_group_id: { type: string, format: uuid }
        view_id: { type: string, format: uuid }
        group_key: { type: string, maxLength: 200 }
    ReorderResponse:
      type: object
      required: [success, issues, last_sync_id, change_group_id]
      properties:
        success: { type: boolean }
        issues: { type: array, items: { $ref: 'issues.yaml#/components/schemas/Issue' }, description: authoritative sort_key and version per moved issue }
        last_sync_id: { type: integer, format: int64 }
        change_group_id: { type: string, format: uuid }
    BatchRequest:
      type: object
      required: [op, ids]
      properties:
        op: { type: string, enum: [update, archive, unarchive, delete, restore, move] }
        ids: { type: array, minItems: 1, maxItems: 250, uniqueItems: true, items: { type: string } }
        patch:
          $ref: 'issues.yaml#/components/schemas/IssuePatch'
        add_label_ids: { type: array, maxItems: 50, items: { type: string, format: uuid } }
        remove_label_ids: { type: array, maxItems: 50, items: { type: string, format: uuid } }
        move:
          type: object
          required: [team_id]
          properties:
            team_id: { type: string, format: uuid }
            status_mapping: { type: object, additionalProperties: { type: string, format: uuid }, description: 'from_status_id -> to_status_id; unmapped statuses use the same-category default of the target team' }
        expected_versions: { type: object, additionalProperties: { type: integer, minimum: 1 } }
        atomic: { type: boolean, default: false }
        change_group_id: { type: string, format: uuid }
    BatchResponse:
      type: object
      required: [batch_id, results, summary, last_sync_id, change_group_id]
      properties:
        batch_id: { type: string, format: uuid }
        change_group_id: { type: string, format: uuid }
        summary:
          type: object
          required: [requested, succeeded, failed]
          properties:
            requested: { type: integer }
            succeeded: { type: integer }
            failed: { type: integer }
        results: { type: array, items: { $ref: '#/components/schemas/BatchItemResult' } }
        last_sync_id: { type: integer, format: int64 }
    BatchItemResult:
      type: object
      required: [id, ok]
      properties:
        id: { type: string }
        ok: { type: boolean }
        issue: { $ref: 'issues.yaml#/components/schemas/Issue' }
        error:
          type: object
          required: [code, message]
          properties:
            code: { type: string, enum: [not_found, forbidden, conflict, validation_failed, gate_failed, mapping_required, entitlement_required, limit_exceeded] }
            message: { type: string }
            gate:
              type: object
              properties:
                gate_id: { type: string, format: uuid }
                gate_type: { type: string }
                message: { type: string }
                missing:
                  type: array
                  items:
                    type: object
                    required: [field, reason]
                    properties: { field: { type: string }, reason: { type: string } }
            fields: { type: array, items: { type: object, properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
            current: { $ref: 'issues.yaml#/components/schemas/Issue' }
    UndoResponse:
      type: object
      required: [success, restored_ids, conflicts]
      properties:
        success: { type: boolean }
        restored_ids: { type: array, items: { type: string, format: uuid } }
        conflicts:
          type: array
          items:
            type: object
            required: [id, code]
            properties:
              id: { type: string, format: uuid }
              code: { type: string, enum: [conflict, forbidden, expired, not_found] }
    DisplayOptions:
      type: object
      description: Partial display options v1.1; see data-model/04 9.8 plus section 3.2 of F08. Unknown keys rejected.
      additionalProperties: false
      properties:
        v: { type: integer, const: 1 }
        layout: { type: string, enum: [list, table, board, timeline, graph] }
        group_by: { type: array, maxItems: 2, items: { type: string } }
        order_by: { type: array, maxItems: 3, items: { type: object } }
        columns:
          type: array
          maxItems: 40
          items:
            type: object
            required: [key]
            properties: { key: { type: string }, visible: { type: boolean }, width: { type: [integer, 'null'], minimum: 40, maximum: 800 } }
        show_sub_issues: { type: boolean }
        sub_issue_depth: { type: integer, minimum: 0, maximum: 5 }
        show_empty_groups: { type: boolean }
        density: { type: string, enum: [compact, comfortable] }
        board:
          type: object
          additionalProperties: false
          properties:
            swimlane: { type: [string, 'null'] }
            column_by: { type: string }
            hide_empty_columns: { type: boolean }
            wip_limits: { type: object, additionalProperties: { type: integer, minimum: 1 } }
            card_fields: { type: array, items: { type: string } }
            collapsed_columns: { type: array, items: { type: string } }
        timeline:
          type: object
          additionalProperties: false
          properties: { zoom: { type: string, enum: [week, month, quarter] }, start_field: { type: string }, end_field: { type: string } }
        graph:
          type: object
          additionalProperties: false
          properties: { edge_types: { type: array, items: { type: string, enum: [blocks, relates, duplicate, parent] } }, root: { type: [string, 'null'] }, hops: { type: integer, minimum: 1, maximum: 4 } }
        table:
          type: object
          additionalProperties: false
          properties: { frozen_columns: { type: integer, minimum: 0, maximum: 3 } }
    ViewUserState:
      type: object
      required: [saved_view_id, display, collapsed_groups, version]
      properties:
        saved_view_id: { type: string, format: uuid }
        display: { $ref: '#/components/schemas/DisplayOptions' }
        collapsed_groups: { type: array, items: { type: string } }
        version: { type: integer }
```
`common.yaml` (`Problem`, `PageInfo`, `FilterAst`) and `issues.yaml` (`Issue`, `IssuePatch`) are owned by F2 and the issues-core unit; F08 only references them. `gate_failed` body = `12 s6` / `03 workflow_gates`: `{"code":"gate_failed","gate":{"gate_id","gate_type","message","missing":[{"field","reason"}]}}`.

## 5. Events, notifications, webhooks, realtime

F08 adds **no new catalogue event types**; it emits through the issues write path. Payload deltas and one change_log type are in `catalogs/addenda/F08-events.md`.

| Event (catalogue name) | Emitted by F08 operation | Notes |
|---|---|---|
| `issue.reordered` | `POST /v1/issues/reorder`, one per moved issue (outbox only, RT) | payload `sort_key`, `view_id?`, `group_key?` (+ addendum: `batch_id`) |
| `issue.updated` + fine-grained (`issue.status_changed`, `issue.assignee_added/removed`, `issue.primary_assignee_changed`, `issue.priority_changed`, `issue.label_added/removed`, `issue.project_changed`, `issue.cycle_changed`, `issue.estimate_changed`, `issue.due_date_changed`, `issue.parent_changed`, `issue.completed/canceled/reopened`) | reorder-with-patch, batch `update`, inline pickers | one `issue.updated` rollup per issue per tx (catalogue rule) |
| `issue.batch_applied` | `batch-update` (one per request) | `batch_id, op, requested, succeeded, failed, results_ref` (+ addendum `change_group_id`); NT `system_notice` on partial failure |
| `issue.archived`, `issue.deleted`, `issue.restored`, `issue.moved` | batch ops | `issue.archived.reason = bulk` |
| `issue.undo_applied` | `POST /v1/issues/undo` | `undo_of` enum from 3.26 |
| `gate.failed` | any 422 gate | `via` = `drag` (reorder) or `bulk` (batch); emitted by 06 |
Consumed: realtime `change_log` rows (`Issue` create/update/remove, `queue:<team>` channel for the Queue tab, `ws`), SSE `/v1/events`, `GET /v1/sync?since=` (F26 delivers them to the worker). Own echoes are dropped by `origin`/`Idempotency-Key`. Webhooks: none specific (`Issue/update`, `Issue/remove` as defined by the catalogue). Notifications: none new (assignment, status_change as the catalogue defines; **no notification for reorder**).
Realtime behaviour of the list: a remote delta for a row currently being dragged is applied to the model but the drag ghost stays; on drop the intent is re-resolved against the new neighbours (rule RULE-24).

## 6. Permissions and visibility

Atoms (all existing; **F08 adds no atoms and no `F08-permissions.md` addendum**; the menu-pass atoms `me.reminders.manage`, `issue.clone` and `issue.convert` are in `catalogs/addenda/M01-permissions.md`, used through the registry):
| UI/endpoint | Atom |
|---|---|
| Open page, rows, peek, quick look, counts | `issue.read` |
| Triage tab (visible only with `triage.enabled`) | `issue.triage` |
| Support queue tab | `servicedesk.read` + entitlement `service_desk` |
| Inline picker edit | per field `field.<key>.edit` (+ `issue.update`); status: `issue.transition` + dynamic `workflow.transition.<from>.<to>`; assign to me `I`: `issue.assign.self` |
| Drag reorder | `issue.update`; drop into another status group also `issue.transition` |
| Bulk bar | `issue.bulk_update` + atom of the specific action, each item re-checked |
| Archive / delete / restore / move team | `issue.archive` / `issue.delete` / `issue.restore` / `issue.move_team` |
| Create sub-issue / quick add | `issue.create` |
| Save view `Alt+V` | `view.create` (personal), `view.create.shared` (team/workspace, addendum 04), edit shared: `view.edit` |
| Pin as tab | `view.pin` |
| Own display override | `me.prefs.edit` |
| View insights (after the first release) | `issue.read` + entitlement `view_insights`; saving into a view `view.edit` |
| Menu actions (batch 33) | per `ui/issue-context-menu.md` section 3: Make a copy `issue.clone`, Remind me `me.reminders.manage`, Favorite `me.favorites.manage`, Subscribe `issue.subscribe`, Mark as `issue.relation.manage`, Convert to project `issue.convert` |
| Team default grouping (settings UI is in admin; F08 reads) | `team.settings.defaults.edit` |
Client rule: the UI hides or disables an action using the **effective permission map** from `GET /v1/me/permissions` (`me.permissions.read`), but the server decides; a 403 rolls back optimistically applied changes with toast `issueList.error.forbidden`.
Visibility: rows the user cannot see are never in the store or any response (server predicates; security-level restricted issues, customer visibility, private teams). Restricted sub-issue of a visible parent: parent's `child_count` is the visible count only (02 rollup rules); list never shows a placeholder. Customers/guests: server-driven mode only, columns limited by `field.<key>.view`, no bulk bar, no board WIP, no timeline/graph (`capabilities`), assignee column obeys `service_desk.show_assignee_to_customers`. Guests see only shared issues. Audit level: `none` for reads; `log` for writes (as the underlying atoms).

## 7. Business rules and edge cases

Each rule is testable; ids are referenced from the test plan.
1. **RULE-1 Tab visibility**: Triage tab only if `triage.enabled` for the team and user holds `issue.triage`; Queue tab only if `service_desk.enabled`, entitlement `service_desk`, and `servicedesk.read`; Cycles only if cycles are on; admins may hide/reorder tabs through pins (`saved_view_pins.pin_type='team_tab'`). An unknown or hidden tab route redirects (replace) to `/teams/:key/issues`.
2. **RULE-2 Defaults**: Active = `status_category IN ('unstarted','started')`; Backlog = `'backlog'`; All = open and closed per filter (closed older than the local horizon is loaded on demand); default sort = manual order if `order_by[0]` is manual, else `priority_sort asc, updated_at desc, id desc` (decisions Nov 16).
3. **RULE-3 Manual order scope**: manual order is the team-wide `issues.sort_key` (D-issues-1). Dragging to reorder is enabled iff `order_by[0].field = 'manual'`, the user can `issue.update`, and the grouping is **single-valued** (section 9.4 matrix). Otherwise the drag handle shows a not-allowed cursor and tooltip `issueList.dnd.needManualSort`.
4. **RULE-4 Cross-group drop** changes the grouped field through the normal patch (status via gates, assignee via `issue.update`, etc.). With non-manual sort the drop position is ignored (the row re-sorts after drop with a 200 ms move animation). Multi-valued groupings (label, component) do not accept cross-group drops (D-F08-3).
5. **RULE-5 Atomic drop**: reorder + patch is one request, one transaction, all-or-nothing. On `gate_failed` the dialog collects `missing` fields and the same request is re-sent with `patch` extended (12 s6).
6. **RULE-6 Fractional keys**: `sort_key` alphabet `0-9A-Za-z`, never ends in `0`, compared with `collate "C"`; ties (equal keys) are ordered by `id`. Server recomputes the final key; the client's provisional key is replaced by the response without visible movement when equal, with a 200 ms move otherwise.
7. **RULE-7 Key growth**: when a generated key is longer than 40 characters, the server enqueues `issues.rebalance_sort_keys` for a 200-row window around it; rebalancing never changes relative order and emits `issue.reordered` per changed row.
8. **RULE-8 Stale anchors**: if `above_id`/`below_id` is deleted, moved team, or not adjacent any more, the server uses the surviving neighbour(s) (if `below_id` unusable: use the next key after `above_id` in the team order); if both unusable -> `409 conflict` code `conflict` with `extensions.reason = anchors_gone`; the client refetches the window and keeps the item in place.
9. **RULE-9 Sub-issue display**: `show_sub_issues=false` -> every matching issue is a flat row. `true` -> children nest under their parent (sorted by `sort_key` among siblings, index 24) to depth `sub_issue_depth` (default 1, max 5); a child matching the filter whose parent does not match appears top-level with a parent chip `↳ DQ-12`; a parent that does not match but has matching children is **not** shown as a row (children appear top-level); expand state is per session per view, default expanded to depth 1; `Shift+click` on the chevron expands all descendants.
10. **RULE-10 Grouping**: max two levels; group order: status = category order (`triage, backlog, unstarted, started, completed, canceled`) then workflow `position`; priority = urgent..low, none last; assignee = viewer first, others by display name (locale collation), Unassigned last; project/component/customer = name; cycle = current, upcoming ascending, past descending, none last; label = label group then name, "No label" last; issue type = team position. Null bucket key `field:none`. Empty groups are hidden unless `show_empty_groups` (board status columns are always shown unless `hide_empty_columns`).
11. **RULE-11 Assignee grouping** uses the primary assignee (`issues.assignee_id`); multi-assignee issues appear once under the primary and show the stack in the cell (D-F08-4).
12. **RULE-12 Multi-valued groups** (label, component): an issue appears under every value (and once under "none"); group counts therefore can exceed the total; header shows the total once in the toolbar.
13. **RULE-13 Counts**: header counts are exact when the view is local-complete (9.3.5), else come from the server (`count`, `capped` -> `10,000+`).
14. **RULE-14 Selection**: selection is a set of ids; survives scroll, resorting and realtime changes; items that leave the filter stay selected but get a muted style until the selection ends (so bulk results stay predictable); `Esc` clears; max 5,000 selected (more -> toast `issueList.bulk.limit`).
15. **RULE-15 Target resolution** for single-key actions: selection if non-empty; else the hovered row if the pointer moved after the last keyboard navigation; else the focused row (08 "act on hovered or focused row").
16. **RULE-16 Bulk**: > 250 selected -> sequential chunks of 250 with one `change_group_id`; progress toast with cancel (cancel stops later chunks, finished ones stay and remain undoable); results aggregated into one summary toast; failures list (expandable) with codes.
17. **RULE-17 Bulk gate failures**: failed items with identical `gate.missing` field sets are grouped; one `GatePromptDialog` per distinct set; on submit only the failed ids are re-sent with the extra fields; succeeded items are never re-sent.
18. **RULE-18 Optimistic apply** for every inline edit, drop, bulk action; rollback on 4xx/422 (gate dialog first), 403 (toast), 404 (row disappears with toast `issueList.error.gone`), 409 (row refreshed from `current`, toast `issueList.error.conflict`). Rollback restores the previous row data **and** position (animated 200 ms).
19. **RULE-19 Undo**: toast with Undo for status change, assignee/priority/label/project/cycle change, reorder/move, archive, delete, bulk, team move. Field/reorder undo = client inverse request carrying `expected_version` (and original neighbours for reorder); delete/archive/team-move/bulk undo = `POST /v1/issues/undo {change_group_id}` (server entries live `issues.undo_window_hours`, default 24 h, 02 3.26). `Mod+Z` pops the **per-session undo stack** (max 50) when focus is in the list; toast stays 8 s (hover pauses). Undo that finds a changed `version` shows `issueList.undo.conflict` and does nothing.
20. **RULE-20 Delete vs archive**: the context menu and bulk bar show **Archive** for roles that cannot delete and both for roles with `issue.delete` (defaults 02 s1 item 27); delete asks no confirm (undo toast) except bulk delete of > 20 issues (confirm dialog with count).
21. **RULE-21 Move team** (single or bulk) needs `issue.move_team`; opens the team picker + status mapping step when mapping is ambiguous; items returning `mapping_required` open the mapping dialog; the old key redirects (13 `team_key_aliases`, `external_refs`).
22. **RULE-22 Peek routing**: `?peek=<identifier|uuid>` on any list route; closing removes the param. Opening from the list uses `push` when the URL had no `peek`, `replace` when switching between peeked issues (so Back closes the peek once). Unknown/inaccessible key -> param removed (replace) + toast `issueList.peek.notFound`. Moved issue key resolves via alias and the param is rewritten to the current key.
23. **RULE-23 URL state is shareable**: `view`, `layout`, `group`, `sub`, `sort`, `filter`/`q`, `peek` are the only params F08 owns; unknown params are preserved. Filter in URL is limited to 2 KB (`filter` base64url of minified AST); larger filters are not put in the URL (only a saved `view`).
24. **RULE-24 Realtime during drag**: model updates continue; if the drop target group or neighbour disappears mid-drag, the drop is cancelled with a 200 ms snap-back and a toast `issueList.dnd.targetChanged`.
25. **RULE-25 Offline**: edits queue (F26); rows with pending mutations show a 6 px dot with tooltip `issueList.row.pending`; reorders while offline are queued with their neighbour anchors and re-resolved on replay (RULE-8); gate failures discovered at replay surface as one notification-style toast list (`issueList.offline.replayFailed`).
26. **RULE-26 Scope completeness**: the local engine only answers filters it can answer completely (9.3.5); otherwise it shows local rows immediately and merges server pages; the header chip `issueList.status.partial` is shown only while a server merge is in flight.
27. **RULE-27 WIP**: limit per status (`board.wip_limits[status_id]`) counts **all live issues of the team in that status ignoring the view filter** (local index count); `wip_mode=off` hides badges, `soft` (default) shows warning color when count > limit and a toast on a drop that exceeds, `hard` blocks the drop (`issueList.board.wipBlocked`). Server does not enforce WIP (UI-level policy; D-F08-6).
28. **RULE-28 Quick add** at group top (`C` with a group focused) calls the composer with context from the group (status, assignee, priority, project, cycle, label, customer, issue type, component); in a swimlane board the context is lane + column; creating in a non-manual-sorted view places the row by sort rules (may jump).
29. **RULE-29 Timeline edits**: dragging a bar moves `start_date`/`due_date` (both) by whole days; resizing edge changes one; invalid (`start > due`) clamps. Missing dates: only the available end is drawn as a marker; issues with neither are listed in a collapsed "No dates" section per group.
30. **RULE-30 Graph limits**: > 500 nodes after filter -> graph not rendered, banner `issueList.graph.tooMany` with filter suggestions; edges only between issues in the visible result unless `hops` expands (<= 4) from `graph.root`.
31. **RULE-31 Plan/limits**: no plan limits on layouts; server-side limits: filter depth/size (04 9.7), `first_per_group <= 100`, batch <= 250, `issues.max` creation limit applies to quick add only.
32. **RULE-32 Soft-deleted/archived**: never in lists unless the filter sets `archived_at`/`include_archived`; a row deleted remotely disappears with a 120 ms fade and, if focused, focus moves to the next row.
33. **RULE-33 Focus continuity**: re-render, resort and realtime never move DOM focus; the roving focus id is stored as an issue id and re-resolved to an index after each model update; if the focused issue leaves the view, focus moves to the neighbour that was below it (else above).
34. **RULE-34 Tenant isolation**: all queries are scoped by `workspace_id` (RLS + `app.workspace_id`), ids from other workspaces behave as `not_found`; undo of another actor's group -> `404` unless admin.
35. **RULE-35 Idempotency**: reorder/batch/undo honour `Idempotency-Key` for 24 h; replay returns the stored response with header `Idempotent-Replayed: true`.
36. **RULE-36 Import/sync origin**: rows with `origin <> native` render the `Migrated` label like any label; no special list behaviour; reordering synced issues is allowed locally (sort_key is Draqen-owned and never synced to the external tool).
37. **RULE-37 Density** applies to row/card heights and paddings only; it never changes which columns show.
38. **RULE-38 i18n**: all labels via keys (section 9.12); group names that are data (status names, labels) use `name` i18n resolution of the entity (03 terminology/i18n); relative times via `Intl.RelativeTimeFormat`.

## 8. Backend design

### 8.1 Package layout (`internal/issueviews/`, one handler per file, each <= ~80 lines)
```
internal/issueviews/
  routes.go                      // registers the 8 operations
  handler_tabs.go                // GET issue-tabs
  handler_query.go               // POST issue-views/query
  handler_group_page.go
  handler_counts.go
  handler_reorder.go
  handler_batch.go
  handler_undo.go
  handler_me_display_get.go / _put.go / _delete.go
  service.go                     // Service/Reorderer/Bulk/Undoer implementations (thin orchestration)
  spec.go                        // ViewSpec validation + normalisation (group_by x order_by compat)
  groupexpr.go                   // group field -> SQL expression / join; value_id decoding
  orderexpr.go                   // order terms -> index-friendly ORDER BY + keyset cursor codec
  query_groups.go                // count per group, group page SQL
  tabs.go                        // tab resolution
  reorder_plan.go                // anchor resolution + key generation
  reorder_apply.go               // tx: SetSortKeys + patch via issues.Service
  rebalance_job.go               // issues.rebalance_sort_keys worker
  bulk_ops.go                    // per-op executors (update, archive, delete, restore, move)
  bulk_result.go                 // BatchItemResult mapping from errors
  undo_apply.go                  // consumes issue_undo_entries
  display_state.go               // saved_view_user_state repo (calls 04 repo interface)
  display_resolve.go             // precedence merge (mirrors TS)
  *_test.go
internal/sortkey/{sortkey.go,sortkey_test.go,vectors.json}
```
Handlers follow the standard shape: decode -> `authz.Can` -> validate -> service -> encode; services take `ctx` carrying `app.workspace_id`, `app.user_id`, `app.member_type` (R22).

### 8.2 Fractional index (`internal/sortkey`, TS twin must be byte-identical)
Alphabet `D = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"` (ASCII ascending, so lexicographic = numeric). Keys have no integer head; invariant: non-empty, chars in `D`, not ending in `'0'`, max length 64.
```
digit(c) = index of c in D ; ch(i) = D[i]
Between(lo, hi):                # "" = unbounded; requires lo < hi unless hi == ""
    if hi != "" and lo >= hi: error
    return mid(lo, hi)
mid(a, b):                      # a < b or b == ""
    if b != "":
        n = 0
        while (a[n] if n < len(a) else '0') == b[n]: n++     # common prefix, a padded with zeros
        if n > 0: return b[:n] + mid(a[n:], b[n:])
    da = digit(a[0]) if a else 0
    db = digit(b[0]) if b else 62
    if db - da > 1: return ch((da + db) // 2)                 # floor
    if b != "" and len(b) > 1: return b[:1]                   # b[:1] is strictly between (a < b[:1] < b)
    return ch(da) + mid(a[1:], "")                            # same first digit or adjacent digits with b one char long
BetweenN(lo, hi, n):
    if n == 0: return []
    if n == 1: return [mid(lo, hi)]
    m = mid(lo, hi); k = (n - 1) // 2
    return BetweenN(lo, m, k) + [m] + BetweenN(m, hi, n - 1 - k)
```
Test vectors (`vectors.json`, shared by Go and TS): `mid("","")="V"`, `mid("V","")="k"`, `mid("","V")="F"`, `mid("V","W")="VV"`, `mid("V","VV")="VF"`, `mid("","0V")="0F"`, `BetweenN("","",3)=["F","V","k"]`, plus a 10k random fuzz asserting `lo < mid < hi`, no trailing `'0'`, and that 1,000 repeated "insert right above the same neighbour" operations stay <= 64 chars after rebalance rule RULE-7 is applied (growth is ~1 char per ~5 repeats worst case).

**Batch 1 (F00-U01) limits:** keys are at most 64 characters. `Between` and `BetweenN` panic on invalid input or when the result would exceed 64; `TryBetween` and `TryBetweenN` return `fracindex.ErrTooLong` instead. F08 callers (`reorder_plan.go`, `issues.rebalance_sort_keys`) must use the `Try*` forms and rebalance on `ErrTooLong`.

**Implementation status (Dec 26 2026):** the Go sortkey (`internal/sortkey`, api #291) follows this: `Between` and `BetweenN` panic, `TryBetween` and `TryBetweenN` return the sentinels `ErrOrder`, `ErrAlphabet`, `ErrTooLong` and `ErrCount`. `MaxN` is 1000 (doc gap: 8.2 does not specify it). `NeedsRebalance` is len > 40. Shared vectors live in `internal/sortkey/vectors.json`. The spec text above is unchanged.

### 8.3 Reorder algorithm (`reorder_plan.go`, `reorder_apply.go`)
```
Reorder(in):                                   # one tx, SERIALIZABLE not required
  ids   = resolve(in.ids)                      # uuid|identifier -> issues rows FOR UPDATE (order by id to avoid deadlocks)
  assert all same team_id, all visible+editable (authz per issue), else 404/403 for the whole request
  if in.patch != nil: for each id: issues.Service.PatchTx(tx, actor, id, patch, WriteOptions{ExpectedVersion}) # F04-U31 tx variant of Patch # gates in-tx, 422 aborts all
  if in.above_id == "" and in.below_id == "": return (keys unchanged)
  lo, hi := anchorKeys(tx, team, above, below)
  keys := sortkey.BetweenN(lo, hi, len(ids))
  issues.port.SetSortKeys(tx, assigns(ids, keys))   # no version bump (R-F08-3), change_log + issue.reordered per issue
  if max(len(k)) > 40: enqueue issues.rebalance_sort_keys(team, keys[0])
anchorKeys:
  loK  = key(above) if above live and same team else ""
  hiK  = key(below) if below live and same team else ""
  if above given and (below missing or hiK <= loK):         # stale or tie
        hiK = SELECT min(sort_key) FROM issues WHERE team_id=$1 AND deleted_at IS NULL AND archived_at IS NULL
                 AND (sort_key, id) > ($loK, $aboveId)                 -- ix 1
  if below given and above missing: loK = SELECT max(sort_key) ... AND (sort_key, id) < ($hiK, $belowId)
  if hiK != "" and loK >= hiK: hiK = next distinct key greater than loK (same SELECT with sort_key > loK)
  if both anchors unusable: 409 conflict anchors_gone (RULE-8)
```
Moved ids are excluded from the neighbour lookups (`id <> ALL($ids)`) so a block never anchors on itself. Response returns authoritative `issues` (id, sort_key, version, patched fields).

### 8.4 View queries (`query_groups.go`)
Compilation: `filter AST + scope + visibility predicate -> WHERE` via `filterc.Compile` (02 s6). Group value resolution, then:
```sql
-- 1. group counts (single-valued field, example status; capped)
SELECT g.value_id, count(*) AS n
FROM (SELECT i.status_id AS value_id
      FROM issues i
      WHERE i.workspace_id = $1 AND i.team_id = $2 AND i.deleted_at IS NULL AND i.archived_at IS NULL
        AND <filter> AND <visibility>
      LIMIT 10001) g           -- cap: count_capped when n reaches 10001 per whole query (not per group; groups recounted on demand)
GROUP BY g.value_id;
-- multi-valued (label): FROM issue_labels il JOIN issues i ON i.id = il.issue_id ... GROUP BY il.label_id  (+ a second query for "no label": NOT EXISTS)
-- 2. first page per group via lateral (<= 12 groups at once, else group-page on demand)
SELECT v.value_id, p.*
FROM unnest($3::uuid[]) AS v(value_id)
CROSS JOIN LATERAL (
  SELECT i.* FROM issues i
  WHERE i.workspace_id=$1 AND i.team_id=$2 AND i.status_id = v.value_id AND i.deleted_at IS NULL AND i.archived_at IS NULL
    AND <filter> AND <visibility>
  ORDER BY i.sort_key, i.id            -- or priority_sort, updated_at DESC, id DESC; keyset cursor for next page
  LIMIT $4) p;                         -- ix 6 (manual) / ix 7 (priority)
-- 3. tab counts
SELECT count(*) FROM (SELECT 1 FROM issues WHERE workspace_id=$1 AND team_id=$2 AND triage_state='pending'
                      AND deleted_at IS NULL AND <visibility> LIMIT 10001) t;               -- ix 12
```
Sub-groups run the same queries with the parent value added to WHERE. `show_sub_issues=true` adds `parent_id IS NULL OR parent matches` handled as: top-level query as above with `(parent_id IS NULL OR parent_id NOT IN matching)`; children fetched by `GET group-page` with `scope.parent_id` internally (`ix 24`); server-driven mode returns children inline up to `sub_issue_depth` (cap 200 children per parent). Plans must use the indexes of 02 s5 (CI checks `EXPLAIN` shape for each list in the s5 map at 1M rows: no Seq Scan, no Sort node on manual and priority orders).
Cursor = base64url `{"v":1,"k":[sort values...],"id":"..."}` with HMAC (prevents tampering across workspaces), invalid -> `400 validation_failed`.

### 8.5 Bulk (`bulk_ops.go`)
```
Apply(in):
  validate op/patch combo; ids <= 250; dedupe
  for each id (ordered): 
      SAVEPOINT it
      load issue (visibility predicate) -> not found => result{not_found}
      authz per op (issue.<op> / field atoms)                       => forbidden
      expected_version mismatch                                     => conflict + current
      run issues.Service.<op>Tx(tx, actor, issue, patch)  # gates in-tx      => gate_failed{gate} | validation_failed | mapping_required
      RELEASE or ROLLBACK TO it                                      # atomic:true => rollback whole tx at first failure and mark the rest "aborted"
  write issue_undo_entries per succeeded issue (op=bulk_update, shared change_group_id)
  write one issue.batch_applied (outbox) with results_ref = idempotency record id
```
One transaction per request (<= 250 savepoints; measured p95 target 1.2 s for 250 status changes with gates). Locks taken in `id` order. Labels add/remove expand to `issue_labels` upserts. `move` runs `issues.Service.MoveTx` (F04 `Move`, tx variant) which allocates numbers from `team_counters`; undo restores `(team_id, number)`.

### 8.6 Tabs (`tabs.go`)
Read team's `saved_view_pins` (`team_tab`) + system views; filter by RULE-1; counts attached for `triage` and `queue` only (counts query 8.4 #3, cached 5 s per (user,team)). Pure read; p95 < 30 ms.

### 8.7 Jobs
`issues.rebalance_sort_keys` (payload `{team_id, around_key}`): select window of 100 rows before and 100 after `around_key` in team order; bounds = previous row's key and next row's key outside the window; assign `BetweenN(lowerBound, upperBound, n)`; update in one tx via `SetSortKeys`; idempotent; coalesced per team per 10 s.

### 8.8 Transaction and outbox
Every write endpoint = one tx: business change -> `issue_events` -> `outbox` rows -> `change_log` rows (events.md s1); `last_sync_id` allocated from `workspace_sync` inside the tx (R7) and returned.

## 9. UI design

### 9.1 Feature folder `src/features/issue-list/`
```
route/        IssueListHost.tsx  TabStrip.tsx  useTabs.ts  Toolbar.tsx  urlState.ts  useViewSpec.ts  PeekHost.tsx  usePeekRoute.ts
display/      resolveDisplay.ts  defaults.ts  columns.ts (catalog 9.6)  densityTokens.ts  useDisplayOverride.ts
engine/       protocol.ts  issueViewModule.ts (worker side)  indexes.ts  evaluate.ts  group.ts  sort.ts  flatten.ts  scope.ts  client.ts (main-thread proxy)
virtual/      offsets.ts (prefix sums)  fenwick.ts  useVirtualRange.ts  VirtualViewport.tsx  scrollAnchor.ts  measure.ts
list/         ListView.tsx  IssueRow.tsx  GroupHeader.tsx  SubGroupHeader.tsx  QuickAddRow.tsx  LoadMoreRow.tsx  cells/*.tsx
table/        TableView.tsx  TableHeader.tsx  ColumnResizer.tsx  ColumnReorder.tsx  TableCell.tsx  useCellNav.ts
board/        BoardView.tsx  BoardColumn.tsx  BoardCard.tsx  Swimlane.tsx  ColumnHeader.tsx  WipBadge.tsx  useBoardScroll.ts
timeline/     TimelineView.tsx  TimeAxis.tsx  Bar.tsx  DependencyLayer.tsx  (lazy chunk)
graph/        GraphView.tsx  layout.worker.ts  GraphCanvas.tsx  (lazy chunk)
cards/        IssueCard.tsx (phone card list and board card share the content component)
selection/    useSelection.ts  BulkBar.tsx  BulkPickers.tsx  bulkRunner.ts
dnd/          pointerDnd.ts  hitTest.ts  resolveDrop.ts  autoscroll.ts  DragGhost.tsx  DropIndicator.tsx
gates/        GatePromptDialog.tsx  useGateRetry.ts
menus/        IssueContextMenu.tsx  HoverActions.tsx  actions/registry.ts  actions/*.ts
quicklook/    QuickLook.tsx
keymap/       listKeymap.ts  targetResolver.ts
mutations/    listMutations.ts  undoStack.ts  rollback.ts
states/       ListSkeleton.tsx  BoardSkeleton.tsx  EmptyTeam.tsx  EmptyFilter.tsx  ErrorState.tsx  OfflineChip.tsx
a11y/         announcer.ts  roving.ts
i18n/         en.json (namespace issueList)
__fixtures__/ seed + golden fixtures
```
Hard rules: no file over ~250 lines of TSX; no component reads the store directly except through selectors in `*.selectors.ts`; no layout code imports `engine/` internals (only `useIssueView`).

### 9.2 View spec, URL state, tabs
`useViewSpec(tab)` assembles `ViewSpecInput = { scope, baseFilter, userFilter, display (resolved, 3.4), viewId }`.
- Tab -> base filter/preset: `all` = `{}` ; `active` = `state.type in [unstarted, started]`; `backlog` = `state.type = backlog`; `triage` = `triage_state in [pending, snoozed]` (sort `triage_entered_at asc`; row actions `1 2 3 H`, owned by the triage feature, F08 only wires the keys to its `triageActions`); `board` = layout forced `board`, group `status`; `queue` = `is_support_item` + SLA columns preset, sort `sla_next_due_at asc` with unassigned first (system view `queue.*` filters 05); `cycles/projects/views` render other features' lazy pages inside the same header.
- URL (RULE-23): `/teams/DQ/issues/active?layout=board&group=assignee,priority&sort=manual&sub=1&q=<text>&filter=<b64url>&view=<id>&peek=DQ-123`. `group` ordered list; `sort` = `manual|priority|updated|created|due|sla` with optional `:asc|:desc`. Writing the URL uses `replace` for display changes and `push` for tab changes and peek open (RULE-22).
- **Dirty state**: URL/ephemeral differences from the saved view's resolved display show a toolbar chip `issueList.view.unsaved` with actions Save (`Alt+V`, creates a new personal view or updates the current one if `view.edit`), Reset. Display changes (layout, group, columns, density, collapse) are debounced 800 ms into `PUT /v1/views/{id}/me-display` (own override) when a saved/system view is current; they never touch the shared view. Filter changes stay ephemeral until saved.
- Tab strip (`TabStrip`): `role="tablist"`, roving tabindex, `G A`, `G B`, `G T`, `G C`, `G P`, `G V` navigate (08), counts from `useTabs()` (`GET issue-tabs`, refreshed on focus and on `queue:<team>` change events; triage count also derived locally when store is complete). Lazy tab content prefetched on hover/idle.

### 9.3 Local query engine integration (ADR-012)
**9.3.1 Placement.** Issue entities live in the RTK entity slice (main thread, for per-row selectors) and are mirrored into the worker's **columnar index** (`indexes.ts`). The main thread never sorts or filters lists; it only maps `FlatModel` rows to entities.
**9.3.2 Worker index** (typed arrays, one slot per issue; slot map `id -> slot`, free-list on removal):
| Column | Type | Used by |
|---|---|---|
| `id` | `string[]` | row identity |
| `teamIdx, statusIdx, assigneeIdx(primary), priority(0-4), projectIdx, cycleIdx, milestoneIdx, typeIdx, customerIdx, parentSlot` | `Int32Array` (dictionary-encoded ids; -1 = none) | filter, group |
| `statusCat` | `Uint8Array` | Active/Backlog |
| `sortKey` | `string[]` (compared with `<`, "C" collation equals code-unit compare) | manual order |
| `updatedAt, createdAt, dueDate, startDate, slaDue` | `Float64Array` (epoch ms, NaN none) | sort, filters |
| `estimate` | `Float32Array` | sort, group |
| `labelIds, componentIds, assigneeIds` | CSR arrays (`offsets: Uint32Array`, `values: Int32Array`) | multi-valued filters/groups |
| `titleLower` | `string[]` | search-in-view, `title contains` |
| `flags` | `Uint32Array` bitset (archived, deleted, hasSla, triagePending, customerVisible, ...) | filters |
Secondary indexes (rebuilt incrementally): `byTeam`, `byStatus`, `byAssignee`, `byProject`, `byCycle`, `byLabel` (ADR-012 4), plus `childrenByParent` (sorted by `sortKey`), `identifierToSlot`. Memory target: <= 400 bytes/issue excluding strings (50k issues ~ 20 MB).
**9.3.2a Filter evaluation (integration rule).** `engine/evaluate.ts` does not implement comparators: it calls the predicate compiler of `@draqen/query-engine` (F07 section 8.10, request F07-U29 `compilePredicate(filter, ctx): (slot) => boolean` over a row accessor) so null-safe `neq/nin`, relative dates, `me` and fold rules are identical to the server (RULE-41 of F07). F08 keeps columnar indexes, group, sort, nest and flatten. `need-server` reasons map to F07 `FallbackReason` (`closed-horizon`/`older-than-scope` = `coverage_partial`/`outside_scope`, `unsupported-filter` = `field_not_local`).

**9.3.3 Protocol (`protocol.ts`)** (structured clone; large arrays transferred):
```ts
type Req =
 | { t: 'open'; viewKey: string; spec: ViewSpecWire }                    // subscribe, returns first FlatModel
 | { t: 'update'; viewKey: string; spec: ViewSpecWire }                  // spec changed (filter, group, sort...)
 | { t: 'close'; viewKey: string }
 | { t: 'search'; viewKey: string; q: string }                           // search-in-view overlay (Mod+F)
 | { t: 'count'; spec: ViewSpecWire }                                    // tab badges
type Evt =
 | { t: 'model'; viewKey: string; rev: number; model: FlatModelWire; partial: boolean }
 | { t: 'patch'; viewKey: string; rev: number; ops: PatchOp[] }          // in-place cell changes need no list change
 | { t: 'need-server'; viewKey: string; groups: string[]; reason: 'closed-horizon'|'older-than-scope'|'unsupported-filter' }
interface FlatModelWire {
  kinds: Uint8Array;      // 0 group header, 1 sub-group header, 2 issue, 3 quick-add, 4 load-more, 5 empty-group, 6 no-dates divider
  refs: Int32Array;       // issue slot | group index | -1
  depth: Uint8Array;      // sub-issue / group nesting 0..9
  groupOf: Int32Array;    // owning group index per row (for collapse, selection range)
  issueIds: string[];     // per row, '' for non-issue rows
  groups: GroupWire[];    // {key, field, valueId, count, countCapped, collapsed, labelRef}
  total: number; totalCapped: boolean; localComplete: boolean;
}
```
**9.3.4 Delta handling.** F26 posts deltas `{upserts, removes, syncId}` to the worker; the module coalesces within 50 ms (`requestIdleCallback`-free, `setTimeout 16` after the first delta). For each open view: if a changed field is not in `{filterFields ∪ groupFields ∪ sortFields ∪ nestingFields}` of the spec -> emit `patch` (only the entity slice updates in main thread, no list change). Otherwise recompute that view: affected issues are re-bucketed (binary-search insert into the group's sorted slot array; removal if no longer matching) and the flat arrays regenerated (O(visible groups + rows), 10k rows <= 4 ms measured budget). >500 changed rows in a batch or a spec change -> full recompute (budget 16 ms @ 10k; 40 ms @ 50k). Main thread applies `model` by swapping a ref (React `useSyncExternalStore`), so unchanged rows (same issue id and `kind`) keep their component and memoised props.
**9.3.5 Local-complete predicate** (`scope.ts`): the view is answered **completely** locally iff the filter implies at least one of: `state.type in {backlog, unstarted, started, triage}` (open work is always in scope for the user's teams); or `updated_at >= horizon` / `completed_at >= horizon` (`horizon` = bootstrap window, default 90 d, ADR-012 1); or a `team` the user is syncing. Otherwise (e.g. "All issues" including old closed ones, or any filter on other teams, or `search` over comments) the engine returns what it has with `partial: true` and `need-server`; the main thread then calls `POST /v1/issue-views/query` (RTK Query, cached 60 s keyed by the spec hash), merges the nodes into the entity slice (`upsertMany`, marked `fromQuery` so the delta channel stays authoritative), and the engine re-evaluates. Group header counts of `partial` groups use server counts until merged. Closed groups (Done, Canceled) load their first 50 lazily when expanded or scrolled into view (`LoadMoreRow` -> `group-page`).
**9.3.6 Server-driven mode** (customers/guests, teams over `soft cap` 50k issues, store quota errors): `mode='server'`; `useIssueView` uses `query` + `group-page` via RTK Query; the same `FlatModel` is built on the main thread by `flatten.ts` from server groups; windowing is by loaded pages with `LoadMoreRow`; no optimistic resort across unloaded pages (changed rows re-sort within loaded ones). All UI components are identical.
**9.3.7 Search in view** (`Mod+F`): narrows the current model by `titleLower`/identifier prefix inside the worker (no refetch), highlights matches, `Enter`/`Shift+Enter` next/prev; server search fallback only through the global search (not F08).

### 9.4 Grouping and drop semantics matrix
| group_by | Source | Multi-valued | Cross-group drop patch | Quick-add context | Header actions |
|---|---|---|---|---|---|
| status | `status_id` | no | `{status_id}` (gates apply) | status | add, collapse, (board) WIP |
| assignee | primary `assignee_id` | no (RULE-11) | `{assignee_ids:[target]}` replace; `none` -> `[]` | assignee | add, collapse |
| priority | `priority` | no | `{priority}` | priority | add, collapse |
| project | `project_id` | no | `{project_id}` (clears milestone if project changes) | project | add, collapse |
| cycle | `cycle_id` | no | `{cycle_id}` | cycle | add, collapse |
| issue_type | `issue_type_id` | no | `{issue_type_id}` (type change dialog if workflow differs: `issue.type.change` flow) | type | collapse |
| customer | `customer_id` | no | `{customer_id}` (needs `customers` entitlement) | customer | collapse |
| label | `issue_labels` | yes | not accepted (D-F08-3) | label | collapse |
| component | `issue_components` | yes | not accepted | component | collapse |
| none | - | - | - | - | - |
Sub-grouping uses the same matrix on the inner group; a drop into (outerGroup, innerGroup) applies both patches in one request. Board: `column_by` = `group_by[0]` and swimlane = `board.swimlane` (lane field from the same list minus `none`); lane x column drop applies both patches.
`resolveDrop(model, dragIds, hit) -> DropIntent` is a pure function: `{ids, patch, above_id?, below_id?, group_key, allowed: boolean, reason?: i18n key}`; table-driven unit tests cover every row above for both sort modes.

### 9.5 Rendering pipeline
```
 sync store (RTK entities) ─┐
 worker columnar index ─────┼─> engine: filter -> group -> sort -> nest -> flatten ──> FlatModel (typed arrays)
 spec (URL+override+view) ──┘                                                            │
                                                                                         ▼
 VirtualViewport: scrollTop,height ──> offsets (prefix sums) ──> [first,last] + overscan ──> rows slice
                                                                                         │
 row component (memo, per-row selectors by issue id) <── key = (kind,id) <───────────────┘
                                                                                         │
 overlays (portal into shadow root): focus ring, selection band, hover actions, drag ghost, drop line, popovers, bulk bar
```
**9.5.1 Heights (tokens in `densityTokens.ts`)**
| Element | compact | comfortable |
|---|---|---|
| Issue row (list/table) | 32 px | 44 px |
| Group header | 36 | 44 |
| Sub-group header | 32 | 40 |
| Quick-add row, load-more row | 32 | 44 |
| Table header | 32 | 36 |
| Phone card (card list) | 72 (title 1 line + meta line) | 88 |
| Board card | measured; estimate 84 | measured; estimate 104 |
| Timeline row | 32 | 40 |
Touch (`pointer: coarse`) raises list rows to min 40/48 regardless of density. Fixed heights per kind mean no measurement for list/table: `offsets` is a `Float64Array` of prefix sums rebuilt only when the model changes (O(n), 10k rows <0.3 ms), lookup by binary search.
**9.5.2 Virtual range.** `useVirtualRange(containerRef, offsets)` listens to `scroll` (passive) and `ResizeObserver`; it computes `first = lowerBound(offsets, scrollTop - overscanPx)`, `last = lowerBound(offsets, scrollTop + height + overscanPx)`; state updates only when `first`/`last` change (not every scroll event); updates are batched in `requestAnimationFrame`. **Overscan**: list 8 rows each side with a floor of 320 px; table 10 rows; board column 5 cards (>= 400 px); timeline 12 rows + 2 viewport widths horizontally; phone cards 6. Rows are `position:absolute; transform: translateY(offset)`; container has `height = total`, `contain: strict`, `overflow:auto`; rows use `contain: layout paint style`. No CSS transitions/animations on scroll; hover states via CSS only (no JS per-row listeners: one delegated pointer handler on the viewport reads `data-row`).
**9.5.3 Heterogeneous heights (board cards, timeline notes).** `fenwick.ts` stores heights; initial = estimate; `ResizeObserver` on rendered cards writes the real height **once per `(issueId, columnWidth, density, cardFieldsHash)`** into a cache (`Map`), Fenwick update O(log n); scroll anchoring (`scrollAnchor.ts`): before a model change record `(anchorKey = first fully visible row id, offsetWithin)`, after applying the new offsets set `scrollTop = newOffset(anchorKey) + offsetWithin`; skipped while the user is dragging the scrollbar. Collapsed columns/lanes and off-screen swimlane bodies use `content-visibility: auto; contain-intrinsic-size: auto <last height>`.
**9.5.4 Memoisation contract.** `IssueRow = memo(({id, depth, columnsKey, densityKey, selected, focused}) )`; cells read via `useIssueField(id, field)` selectors built on `createSelector` with `id` argument cache (size 2,000, LRU), so a status change re-renders one row's status cell. Props are primitives (no inline objects). `columnsKey` is a stable string hash of visible columns.
**9.5.5 Render budget** (enforced in CI by the perf spec, 9.13): <= 120 DOM rows mounted for a 1080 p viewport at compact density; <= 22 DOM nodes per compact row; commit time for a scroll frame <= 4 ms scripting; no layout reads (`getBoundingClientRect`) in scroll handlers.

### 9.6 Column catalog (`display/columns.ts`)
Key | Label key | Default width (compact) | Default visible desktop / tablet / phone | Editable (picker) | Sortable | Gate
|---|---|---|---|---|---|---|
| `priority` | priority | 28 | y / y / n | PriorityPicker (`P`) | yes | `field.priority.edit` |
| `type` | issueType | 28 | y / n / n | type change flow | no | `issue.type.change` |
| `key` | identifier | 72 | y / y / y | no (copy) | yes | |
| `status` | status | 28 icon (160 in table) | y / y / y | StatusPicker (`S`) | yes | `issue.transition` |
| `title` | title | flex (min 240) | y / y / y | inline text (table) | yes | `field.title.edit` |
| `sub_progress` | subIssues | 48 (`3/5` + ring) | y / n / n | no | yes (`child_done_count/child_count`) | |
| `labels` | labels | 160 (max 3 chips + `+n`) | y / n / n | LabelPicker (`L`) | no | `label.assign` |
| `project` | project | 120 | y / n / n | ProjectPicker (`Shift+P`) | yes | |
| `cycle` | cycle | 80 | n / n / n | CyclePicker (`Shift+C`) | yes | |
| `milestone` | milestone | 120 | n / n / n | | no | |
| `components` | components | 120 | n / n / n | | no | |
| `customer` | customer | 120 | n / n / n | | yes | `customers` entitlement + `customer.read` |
| `comments` | comments | 40 | y / n / n | opens peek on Comments | yes | |
| `attachments` | attachments | 40 | n / n / n | | yes | |
| `due_date` | dueDate | 72 | y / n / n | DatePicker (`Shift+D`) | yes | |
| `start_date` | startDate | 72 | n / n / n | | yes | |
| `sla` | sla | 90 (remaining, red at_risk/breached) | queue only | no | yes (`sla_next_due_at`) | `service_desk` |
| `estimate` | estimate | 48 | n / n / n | EstimatePicker (`Shift+E`) | yes | `estimates.scale <> none` |
| `assignee` | assignee | 56 stack (max 3) | y / y / y | AssigneePicker (`A`) | yes | `field.assignees.edit` |
| `updated` | updated | 64 relative | y / y / n | no | yes | |
| `created` | created | 72 | n / n / n | | yes | |
| `creator` | creator | 56 | n / n / n | no | yes | v1.2, batch 33 proposal (F08-U45); listed here in batch 50 so the catalogue and `ui/issue-list-surfaces.md` 5 agree |
| `release` | release | 80 | n / n / n | no | yes | v1.2 (F08-U45) |
| `links` | links | 48 | n / n / n | no | yes (`link_count`) | v1.2 (F08-U45) |
| `time_in_status` | timeInStatus | 72 | n / n / n | no | yes | v1.2 (F08-U45) |
| `pull_requests` | pullRequests | 56 (PR chip, count of open plus merged) | n / n / n | opens the Git links panel | no | v1.2 (F08-U45); chip content after the first release (F08b section 8) |
| `custom:<key>` | field name | 120 | n | by field type | by type | `field.<key>.view/edit` |
Columns whose gate fails are absent from the picker. Column picker (`Shift+V` panel, `ColumnPicker`): checkbox list with drag reorder (keyboard `Alt+Up/Down`), "Reset to default"; changes go to the override (3.4). Table-only: resize by pointer capture on the header edge (min 48, max 800, double-click = auto-fit to content measured from the loaded rows via an offscreen canvas `measureText`), reorder by header drag, `table.frozen_columns` sticky left (shadow-less 1px divider).
Density tokens: font 13/14 px, avatar 20/24, icon 14/16, horizontal padding 12/16.

### 9.7 Components (props, states, behaviour)
All components take **ids**, not objects. States listed: L loading, E empty, X error, F forbidden, O offline.

**`IssueListHost({ teamKey, tab })`** reads route, calls `useTabs`, `useViewSpec`, renders `<Toolbar/> <TabStrip/> <IssueViewSurface/> <PeekHost/>`. L: tab strip skeleton + `ListSkeleton`. F/not found team: shell not-found (no existence leak). X: `ErrorState`.

**`Toolbar({ spec, onChange })`**: Filter button `F` (opens F12 filter builder popover), Display `Shift+V` (`DisplayMenu`: layout segmented control, grouping selects (primary, sub), ordering select + direction, show sub-issues, show empty groups, density, column picker link, board options: swimlane, hide empty columns, card fields, WIP limits editor (shown for users with `view.edit` or personal override)), layout toggle `Mod+B` (cycles list<->board; table/timeline/graph via Display), search-in-view `Mod+F`, save view `Alt+V`, unsaved chip, selection summary. Collapses into an overflow menu under 640 px container width.

**`IssueViewSurface`** props in 2.2. Owns: `useIssueView`, `useSelection`, `useDnd`, keymap registration, context menu/hover actions mount, bulk bar, overlays. Renders one of the layout components with `{ model, display, selection, dnd, capabilities }`. Switching layout keeps selection, focus, scroll position by issue id (anchor), and the current peek.

**`ListView({ model, display })`** — grid: `[drag-handle 16][leading cells][title flex][trailing cells]`; trailing cells right-aligned; row = `role="row"` inside `role="treegrid"` when nesting/groups exist else `role="grid"`; group header row `aria-expanded`, `aria-level`. `IssueRow` details: hover shows `HoverActions` overlay (assign to me `I`, open peek, more `…`) replacing the `updated` cell area with an opaque gradient background (no layout shift); selected row has a checkbox appearing on hover in the leading slot (click = toggle select, same as `X`); sub-issue rows indented 16 px per level (visual cap 4); chevron cell for parents (`ArrowRight/Left`, click). `GroupHeader`: icon + name + count + collapse chevron + `+` quick-add + group-level select-all checkbox (selects loaded rows of the group, `Shift` = range). Sticky group headers: the current group's header is rendered a second time as an absolutely positioned overlay at the top (no sticky positioning on virtualised rows). `QuickAddRow` renders when the group is focused and `C` is pressed, or after clicking `+`; inline input (Enter creates, `Mod+Enter` opens the full composer, Esc cancels).

**`TableView`**: `role="grid"`; header row sticky; every cell a `gridcell` with roving tabindex (`useCellNav`: arrows, `Home/End`, `Ctrl+Home/End`, `PageUp/Down`; `Enter` = edit/open picker; `Esc` cancel; `Tab` next cell, `Shift+Tab` previous; typing on `title` cell starts inline edit with the typed char). Inline cell editors reuse picker popovers anchored to the cell; text/number/date cells use a lightweight in-place `<input>` (committed on Enter/blur, Esc reverts; validation messages from API `fields[]`). Column resize/reorder as 9.6. Row selection checkbox column is column 0 (frozen).

**`BoardView`**: container with horizontal scroll (`Shift+wheel` maps to horizontal; trackpad natural), columns = `groups[0..]` from the model; each `BoardColumn` has its own vertical `VirtualViewport` (independent scroll). Column width 300 (comfortable 320), gap 12; min 1 column visible. `ColumnHeader`: status icon + name + count + `WipBadge` + `+` quick add + collapse `…` menu (collapse, set WIP limit if permitted, hide column). Collapsed column = 44 px vertical bar with rotated name and count; empty columns collapsible via `hide_empty_columns`. `BoardCard` content: row 1 key + priority + (sla badge) ; row 2 title (2-line clamp); row 3 chips per `board.card_fields` (labels max 3, project, cycle, customer, estimate, due date with overdue color, sub progress ring, comment count); assignee avatar right-bottom. Cards are focusable (`role="option"` in `role="listbox"` per column); arrows: Up/Down within column, Left/Right to same index in adjacent column. **Swimlanes** (`board.swimlane`): a `Swimlane` = sticky left lane header (name, count, collapse `T`, quick-add) + a row of per-column cell stacks; lanes stack vertically in one vertical scroller (virtualised by lane blocks with estimated height = max(cards in its columns) x card estimate, measured lazily as in 9.5.3); inside a lane each column cell renders at most 60 cards then `LoadMoreRow` ("Show 40 more"); `T` toggles the lane of the focused card (collapsed lane shows counts per column); lane collapse state in `collapsed_groups` using key `lane:<field>:<id>`. Horizontal scroll is shared between lane headers row and column headers (single scroller). **Phone**: one column visible, column switcher = scrollable chips with counts, swipe left/right to change column (CSS scroll-snap), cards use phone card content.

**`TimelineView` (lazy chunk)**: left frozen pane (key + title + assignee, 320 px) and right scrollable canvas; rows grouped by `group_by[0]` with headers; time axis zoom `week|month|quarter` (px/day 24/8/2.6); bars `x = (start - origin) * pxPerDay`, width by `due - start + 1`, colored by status category; today line; weekend shading at week zoom; horizontal windowing: only bars intersecting `[scrollLeft - 2*viewport, scrollLeft + 3*viewport]` mount; vertical windowing as list (32/40 px rows). Drag bar = move both dates (snap 1 day), drag edges = resize, `Alt` while dragging disables snap to weekends; writes `PATCH {start_date,due_date}` optimistically (RULE-29). `DependencyLayer`: SVG overlay with orthogonal arrows for `blocks` relations between mounted bars only (<= 300 paths); arrows from off-screen endpoints clip to row edge with a small stub. Empty: "No dated issues" with a hint to add `start_date`/`due_date` columns.

**`GraphView` (lazy chunk)**: nodes = issues of the current model (<= 500, RULE-30), edges from `issue_relations` types `graph.edge_types` plus optional `parent`. Layout runs in `layout.worker.ts`: layered (Sugiyama-style) left-to-right when the graph is a DAG on `blocks`, force-directed fallback otherwise; result cached per `(modelRev, edge_types, root)`. Render on `<canvas>` (node card 160x36; labels via cached text atlas); pan (drag), zoom (wheel/pinch 0.25..2), click selects (also updates global selection), double-click opens peek, hover highlights adjacent edges; keyboard: arrows move to adjacent node along edges, `Enter` peek. `graph.root` + `hops` focus mode ("Show relations of DQ-123").

**`BulkBar`** (see 9.8.6), **`GatePromptDialog`** (9.8.5), **`QuickLook`**, **`PeekHost`** (9.8.7), **`IssueContextMenu`** (9.8.3), **`HoverActions`** (9.8.2).

### 9.8 Interactions

**9.8.1 Inline pickers.** Click on a status/priority/assignee/labels/project/cycle/estimate/due cell (or hotkey on the target row, RULE-15) opens the kit picker anchored to the cell with `value` = row value (or mixed state for selection). Selecting calls `listMutations.setField(ids, field, value)`: (1) apply optimistic patch to the entity slice + worker (`optimistic: true`, rev tagged), (2) enqueue `PATCH /v1/issues/{id}` with `expected_version`, (3) push undo entry, (4) on `422 gate_failed` open `GatePromptDialog` (row stays at the optimistic value, marked pending), (5) on success replace row with response. Picker closes on select (single-value) or `Esc`/click outside (multi-value, applies on each toggle, debounced 250 ms per issue into one PATCH).
**9.8.2 Hover actions.** After 80 ms pointer dwell (or row focus) show the overlay: `AssignToMe` (`I`, `issue.assign.self`; toggles if already assigned to me), `OpenPeek` (eye icon), `More` (opens `IssueContextMenu` at the button). Hidden for `pointer: coarse` (phone uses swipe). Prefetch `prefetchIssueDetail(id)` after 150 ms dwell (cancelled on leave), at most 2 in flight.
**9.8.3 Context menu** (`IssueContextMenu`, right-click or `Shift+F10`/context key/long-press, hover **More**): **the authoritative menu spec is `ui/issue-context-menu.md` (batch 33, proposal awaiting owner)**; this section keeps the mechanics. Groups in order (Linear names): **A** Status `S`, Priority `P`, Assignee `A`, Due date `Shift+D`, Labels `L`, Project `Shift+P`, Cycle `Shift+C`, Estimate `Shift+E` (omitted when the team scale is `none`), More properties; **B** Create related, Mark as; **C** Copy, Convert to, Make a copy..., Move (manual order rows and To team... `Shift+M`), Open in; **D** Favorite `Shift+F`, Subscribe `Shift+S`, Remind me `Shift+H`; **E** Delete `Mod+Backspace`/`Mod+Delete` (or Archive without `issue.delete`). Every submenu has a type-to-filter box, checkmark on the current value, multi-select for Labels with a `Create new label: "<text>"` row. Items come from `actions/registry.ts` with `can(ctx)` returning `visible | hidden | disabled(reason)` (**omit, not placeholder**: an action the actor can never use is omitted). If the right-clicked row is in the selection the menu acts on the whole selection (the shorter bulk list of the spec, section 5; title shows `n issues`), otherwise on that row only and selection is not changed. The same registry feeds the board card menu, peek and detail `Issue options` menu (F05-U36), hover More, the command menu and the bulk `Actions` menu (units F08-U31 to U39).
**9.8.4 Drag and drop** (`dnd/`): custom pointer-based, **no HTML5 DnD API** (works in Shadow DOM, touch, and virtualised lists).
- Activation: pointer down on the drag handle/row body + movement >= 4 px (mouse) or long-press 250 ms (touch, tablet only; phone has none). `setPointerCapture` on the viewport; drag state kept in a mutable store (not React state) updated per rAF; only `DragGhost` (transform) and `DropIndicator` (transform) re-render imperatively.
- Payload: if the row is selected -> all selected ids in current visual order, else the row. Ghost = compact clone (first row title + badge `+n`), opacity .9, offset from pointer.
- Hit test (`hitTest.ts`): **no `elementFromPoint`**; pointer y -> row index by `offsets` binary search (list/table), pointer x -> column index by column geometry (board), lane by lane offsets; insertion position = upper/lower half of the target row (`above_id`/`below_id`); on group headers = "top of group"; on collapsed groups = append at group end after 600 ms hover auto-expands.
- Indicator: list = 2 px accent line with 8 px left cap at the row boundary; board = line between cards and column highlight (2 px accent outline + 8% tint); not allowed = red dashed outline + `not-allowed` cursor + tooltip reason (`resolveDrop.reason`).
- Autoscroll: within 48 px of viewport edge, speed `= clamp((48 - dist)/48, 0, 1) * 20 px/frame` (vertical for list/table and board column; horizontal for board); stops on release.
- Drop: `resolveDrop` -> `DropIntent`; if `allowed` and something changes -> `listMutations.drop(intent)`: optimistic apply (patch + provisional `sort_key = sortkey.BetweenN(lo, hi, n)` computed locally from the neighbours' keys in the worker index, so order is visible at once), then `POST /v1/issues/reorder` (or `batch`-less `PATCH` when no position change and one id). `gate_failed` -> `GatePromptDialog` (9.8.5) -> same request resent with extended `patch`; cancel -> rollback with 200 ms animation. WIP `hard` -> blocked before sending; `soft` -> toast.
- Keyboard alternative: `Alt+Up/Down` (one position among visible siblings in the group), `Alt+Shift+Up/Down` (top/bottom of group; of the team order when ungrouped), **board**: `[` / `]` move the focused/selected cards to the adjacent column (status order) at the same relative position, via the same `DropIntent`; announcements via `aria-live` ("DQ-12 moved to In Progress, position 3"). (Key `[` / `]` is added to 08, request R-F08-6.)
- Drag cancel: `Esc`, pointer cancel, or dropping outside; snap-back 160 ms.
- Reduced motion: no ghost trail, indicator without transition, moves are instant.
**9.8.5 `GatePromptDialog({ gate, issueIds, patch, fieldsConfig, onSubmit(extraPatch), onCancel })`**: title `issueList.gate.title` ("Complete required fields"), gate `message` text, one editor per `missing[{field, reason}]`: builtin fields (`resolution`, `assignee`, `estimate`, `due_date`, ...) use the standard pickers; custom fields use the field renderer of the field config (`field.config.read`); `comment_required` shows a comment editor (visibility chosen by gate config) -> `patch.comment`. Footer: `Cancel` (`Esc`), `Apply` (`Mod+Enter`). Multiple issues: header "n issues need the same fields"; per-issue values are not supported, the same values apply to all (RULE-17). Reason texts map `reason` codes (`required`, `invalid`, `not_allowed`) to i18n. Submitting sends the original request (same endpoint and body) + `patch` merged, new `Idempotency-Key`. Another `gate_failed` with different `missing` replaces the dialog content in place (no stacking, <= 2 modal levels). Focus returns to the originating row.
**9.8.6 Selection and bulk bar.** `useSelection`: `Set<string>`, `anchorId`; `X` toggle focused/hovered, `Shift+X` / `Shift+click` select range in visual order between anchor and target (skipping headers), `Mod+click` toggle, `Mod+A` all rows in the current model (all groups, loaded or local; server-driven mode: all loaded + banner "Select all 1,234 matching" that fetches ids through `group-page` pages of 250 up to the 5,000 cap), `Esc` clears. Row click without modifiers does **not** select; it opens peek (RULE-22). `BulkBar` appears at bottom center (desktop; full-width sheet on phone) when `size >= 1`: `n selected` + actions **Status, Assignee, Priority, Labels (add/remove tri-state), Project, Cycle, Estimate, Due date, Move to team, Archive, Delete, More**, `Clear`. The **Actions** button (and `Mod+K` with a selection) opens the command menu scoped to the selection (pill `n issues`, rows from the registry, `ui/issue-list-surfaces.md` 4). Pickers open in `mode='bulk'`; apply runs `bulkRunner`: optimistic patch for all ids, chunks of 250 to `POST /v1/issues/batch-update` with shared `change_group_id`, results -> per-item rollback for failures, gate regroup (RULE-17), summary toast `issueList.bulk.done` "Updated 120 issues. 3 failed" with `Undo` (-> `POST /v1/issues/undo`) and `Details`. The bar is keyboard reachable (`F6` jumps to it; arrows between actions).
**9.8.7 Peek routing and quick look.** `usePeekRoute()` returns `{ peekKey, open(key, {push}), close() }` using the router's search params (RULE-22). `PeekHost` renders `<IssueDetail mode="peek" issueKey={peekKey}>` in a right panel (width 480 default, resizable 420..720, remembered in `user_prefs`-free local storage key `draqen:<ws>:<user>:peekWidth`), the list container shrinks (container query) when width >= 1100 px, overlays otherwise (tablet), full screen on phone. `Enter`: open peek for the focused row (if already open, focus moves into it); `Esc` order: popover/menu -> dialog -> quick look -> selection -> peek -> (nothing). `J/K` while peek is open move list focus and **replace** `?peek=` to the new row (debounced 120 ms so fast repeats do not flood the router; peek content cache keyed by issue id). `Mod+Shift+Enter` navigates to `/issues/KEY` with View Transitions when supported (ADR-012). **Quick look** (`Space`): `QuickLook` = `<IssueDetail mode="quicklook" readOnly>` in a floating card centered over the list (max 720 x 70vh), no URL change, closes on `Space`/`Esc`/blur; `Enter` inside promotes to `?peek=`; `J/K` navigates while open. Both modes prefetch via `prefetchIssueDetail`.
**9.8.8 Create.** `C` = global composer (context: current team and view defaults: status of focused group, etc. via `openComposer`); with a group focused (header or row) `C` opens the inline `QuickAddRow` for that group (RULE-28); `+` in headers does the same; board column `+` shows a card-shaped inline composer at the column top; created issues are inserted optimistically by the sync store and appear by sort rules (flash highlight 600 ms, none with reduced motion).

### 9.9 Action registry and keyboard map
`actions/registry.ts` exports `issueActions: Record<ActionId, { id, labelKey, icon, shortcut?, group, can(ctx): Availability, run(ctx), bulk?: boolean }>` consumed by context menu, hover actions, bulk bar, command menu (`Mod+K` shows them when a row/selection is targeted) and `listKeymap`. One definition per action prevents drift.
Keymap scope `list` (registered by `IssueViewSurface`; single-letter keys only when focus is inside the list region or `body` of `<draqen-app>`, never while in inputs; chords per 08):
| Keys | Action id | Notes |
|---|---|---|
| `J`/`Down`, `K`/`Up` | `focus.next/prev` | skips headers only when `Shift` is not held; headers are focusable (Enter toggles) |
| `Left`/`Right` | `group.collapse/expand`, `parent.collapse/expand` | on header or parent row; board: previous/next column card |
| `Home`/`End`, `PageUp`/`PageDown` | focus first/last, page | |
| `Enter` | `peek.open` | `Mod+Shift+Enter` full page |
| `Space` | `quicklook.toggle` | |
| `Esc` | see 9.8.7 order | |
| `X`, `Shift+X`, `Mod+A` | selection | 08 |
| `S`, `A`, `I`, `P`, `L`, `Shift+P`, `Shift+E`, `Shift+D`, `Shift+C`, `Shift+S`, `Shift+W`, `Shift+M`, `Shift+U`, `Shift+O`, `Mod+Backspace` and `Mod+Delete` (both match, delete), `Shift+F`, `Shift+H` (Remind me; batch 33, replaces `H` on list rows), `M` then `R/B/X/M` (Mark as), `Y` then `I/U/T/L/M/E/B` (Copy), `Mod+Shift+.` (branch name), `Shift+I` (insights, after the first release), `H` (triage tab: snooze), `1/2/3` (triage tab only) | issue actions | per 08 and `ui/issue-context-menu.md` 4.1; target by RULE-15 |
| `C` | create / quick add | RULE-28 |
| `Alt+Up/Down`, `Alt+Shift+Up/Down` | reorder | manual sort only |
| `[` / `]` | board: move to adjacent column | request R-F08-6 (add to 08) |
| `T` | toggle swimlane / group collapse of focused | |
| `F`, `Shift+V`, `Mod+B`, `Alt+V`, `Mod+F`, `Mod+I` | toolbar actions | `Mod+I` toggles peek properties sidebar |
| `Mod+Z` | undo stack (RULE-19) | `Mod+Shift+Z` redo of the last undone client inverse (not server undo) |
| `G` chords | tabs | 08 |
| `?`/`Mod+/` | help | |
Shortcut ids are the keys of `shortcuts.json` (08 implementation notes); user overrides come from `user_prefs.shortcut_overrides`; `disable_single_key_shortcuts` honoured.

### 9.10 States
- **First-ever load** (no IDB data, bootstrap running): `ListSkeleton` (14 rows at current density, static grey bars, no shimmer under reduced motion) or `BoardSkeleton` (4 columns x 4 cards); max 1.5 s visible before the engine returns partial; never shown when cached data exists (budget: skeletons only on first ever load).
- **Cached**: renders from IDB-hydrated store with no spinner; a 2 px top progress bar (accent, transform only) appears only while a server merge (9.3.5) or delta catch-up > 600 ms is running.
- **Empty team** (no issues at all, tab All): illustration + `issueList.empty.team.title` + primary button "Create the first issue" (`C`) + import link when `data.import` permitted.
- **Empty filter**: `issueList.empty.filter.title` "No issues match" + `Clear filter` button + `Reset to saved view` if dirty. Tab-specific copy for Active ("Nothing in progress or todo"), Backlog, Triage ("Triage is empty"), Queue ("No open tickets").
- **Error** (`ErrorState`): message + `Retry` + request id (`X-Request-Id`) copyable; on engine failure falls back to server-driven mode automatically once, then shows error. **Forbidden** rows are absent, nothing to render. **Entitlement** (`402 entitlement_required` for queue) -> upgrade state with feature key.
- **Offline**: `OfflineChip` in toolbar ("Offline, changes will sync"), per-row pending dot, list works from cache; server-merge groups show `issueList.status.offlinePartial`.
- **Conflict/removed while open**: see RULE-18/32.

### 9.11 Responsive and density
Breakpoints use **container width** (`@container issue-surface`), not window (responsive-pwa.md): phone < 640, tablet 640-1024, desktop > 1024.
- Desktop: as described. Sidebar/peek layout per 9.8.7.
- Tablet: columns reduced to tablet defaults (9.6), touch targets >= 40 px (rows 40/48), peek overlays, board horizontal scroll with snap, DnD via long-press on a dedicated handle, hover actions replaced by always-visible `…` button, toolbar collapses secondary controls into overflow.
- Phone: **card list** (`IssueCard`): line 1 priority icon + key + status icon + assignee avatar; line 2 title (2-line clamp); line 3 chips (labels, due, project) hidden in compact; group headers sticky via overlay; swipe actions on the row (`pointer: coarse`): swipe right = assign to me (`I`) / swipe left = reveal Status, Priority, More (threshold 72 px, haptic `navigator.vibrate(8)` where available); long-press selects (enters selection mode with bulk sheet); no drag and drop, no table/timeline/graph (layout toggle offers list and board only); filters open as bottom sheet; peek full-screen with back = close; board = one column at a time (9.7).
- Density: user pref `compact|comfortable` (`user_prefs.density`, NULL = compact for internal); per-view override via display; toolbar toggle in DisplayMenu. Row heights 9.5.1.
- Container-query driven column hiding order when the surface narrows below needs: `updated` -> `sub_progress` -> `labels` -> `project` -> `comments` -> `due_date` (the title always keeps >= 200 px); user-chosen columns are hidden from the right end first and restored when space returns (no change to saved columns).

### 9.12 i18n, a11y, Shadow DOM
**i18n namespace `issueList`** (keys in `i18n/en.json`; ICU plurals): `issueList.tab.{all,active,backlog,triage,board,cycles,projects,views,queue}`, `issueList.group.none.{status,assignee,priority,project,cycle,label,customer,issue_type,component}` (e.g. "Unassigned", "No project"), `issueList.group.count` ("{count, plural, one {# issue} other {# issues}}"), `issueList.column.<key>` (one per 9.6 key), `issueList.display.{layout,grouping,subGrouping,ordering,showSubIssues,showEmptyGroups,density,columns,reset,swimlane,hideEmptyColumns,cardFields,wipLimits}`, `issueList.layout.{list,table,board,timeline,graph}`, `issueList.view.{unsaved,save,saveAs,reset}`, `issueList.empty.{team,filter,active,backlog,triage,queue}.{title,body,cta}`, `issueList.error.{generic,retry,requestId,forbidden,gone,conflict,offline}`, `issueList.status.{partial,offlinePartial,syncing}`, `issueList.row.{pending,select,openPeek,assignToMe,more,expandSubIssues,collapseSubIssues,parentOf}`, `issueList.menu.*` (one per action), `issueList.dnd.{needManualSort,notAllowed,targetChanged,moved,movedToColumn}`, `issueList.gate.{title,body,applyAll,cancel,reason.required,reason.invalid,reason.not_allowed}`, `issueList.bulk.{selected,clear,limit,done,partial,confirmDelete,progress,cancel,details}`, `issueList.undo.{done,conflict,expired,action}`, `issueList.peek.{notFound,close,expand}`, `issueList.board.{wip,wipExceeded,wipBlocked,addCard,collapseColumn,emptyColumn,laneCollapse}`, `issueList.timeline.{noDates,today,zoom.week,zoom.month,zoom.quarter}`, `issueList.graph.{tooMany,focus,edges}`, `issueList.offline.{chip,replayFailed}`, `issueList.a11y.{rowLabel,groupLabel,selectionCount,movedAnnouncement}`. Pseudo-locale test (`en-XA`) must render without truncating core controls (container queries absorb +35% width).
**a11y**: list = `role="treegrid"`/`grid`; one tab stop (roving tabindex on the focused row/cell, id-based, RULE-33); `aria-rowindex`/`aria-rowcount` reflect the **full** model (not the window) and `aria-setsize` for groups; selection via `aria-selected`; live region (`polite`) announces moves, bulk results, undo; focus-visible ring 2 px (`focus_ring: strong` honoured); target size >= 24 px (40 on touch); all drag actions have keyboard equivalents (9.8.4); color is never the only signal (WIP exceeded also shows icon + text; overdue shows icon); contrast tokens from the design system; `prefers-reduced-motion` respected; board uses `listbox` per column with `aria-describedby` instructions; graph/timeline expose an accessible list alternative (`Show as table`).
**Shadow DOM**: all overlays (popovers, context menu, drag ghost, bulk bar, dialogs, toasts) render into the module's portal root **inside** the shadow root; key handling via `KeymapProvider` using `event.composedPath()`; pointer capture and `ResizeObserver`/`IntersectionObserver` are element-scoped (no `document` listeners except `visibilitychange`); `window.scroll` is never used (scrolling is per container); text measurement canvas is created off-DOM; styles via constructable stylesheets with design tokens; `position: fixed` overlays account for the host's transformed ancestors by using the portal root as containing block (no reliance on viewport coordinates from `getBoundingClientRect` without subtracting the root rect); `navigator.vibrate`/clipboard calls go through the shell abstraction; web worker is created from a blob/URL under the module's base path (ADR-003) and never touches host storage keys.

### 9.13 Performance targets (budget 15 + ADR-012; verified by the perf spec in unit F08-U27)
| Metric | Target | How measured |
|---|---|---|
| Cached open of list (IDB -> first rows painted) | < 100 ms p95, no spinner | Playwright trace, 10k issues |
| Scroll 10k rows (compact) | 60 fps, p95 frame <= 16.7 ms, 0 long tasks > 50 ms | `PerformanceObserver` + CDP tracing over a 5 s scripted scroll |
| Filter/sort/group change at 10k | model ready <= 30 ms (worker) + paint <= 50 ms; INP < 100 ms | Playwright `performance.measure` marks `view:recompute` |
| Delta applied (1 row status change) | one row re-render, < 8 ms main thread | React Profiler assertion (only 1 `IssueRow` commit) |
| Mounted DOM rows | <= 120 list rows / <= 40 cards per board column | DOM count assertion |
| Peek open from list (cached) | < 100 ms | trace |
| Drag at 10k rows | no dropped frames; ghost latency < 1 frame | trace |
| Bulk status change of 250 | optimistic paint < 100 ms; server p95 < 1.2 s | trace + API test |
| `POST /v1/issue-views/query` (1M issues, 25/group) | p95 < 150 ms | k6 |
| `POST /v1/issues/reorder` | p95 < 100 ms | k6 |
| Initial JS of the page chunk (gzip, excl. lazy) | <= 60 KB; timeline <= 40 KB lazy; graph <= 70 KB lazy; worker <= 35 KB | CI bundle budget |
Rules: no `Array.sort`/`filter` over entity arrays on the main thread for lists; no React state per scroll event; images (avatars) lazy with fixed size; chunks prefetched on tab hover; `will-change` only on drag ghost; avoid layout thrash (reads batched in rAF).

### 9.14 Sync-store entities, indexes, mutations
Read: `issues`, `statuses`, `workflows`, `teams`, `members`, `labels`, `projects`, `cycles`, `milestones`, `components`, `issue_types`, `customers`, `issue_relations` (graph), `saved_views`, `saved_view_pins`, `user_prefs`, `settings`, `permissions` (effective), `fieldConfigs`. Written: `issues` (optimistic patches), `view_user_state` (own), mutation queue entries `issue.patch`, `issue.reorder`, `issue.batch`, `issue.undo`, `view_state.put`.
Local indexes used (ADR-012 4): by team, status, assignee, project, cycle, label; F08 adds `childrenByParent`, `identifierToSlot`, per-team sorted `sortKey` array (binary search for neighbour keys).
Mutation behaviour table:
| Mutation | Optimistic | Server | Rollback |
|---|---|---|---|
| `issue.patch` (inline picker) | patch row | `PATCH /v1/issues/{id}` | previous values; gate -> dialog; 409 -> `current` |
| `issue.reorder` | patch + provisional sort_key | `POST /v1/issues/reorder` | previous values + keys, animated |
| `issue.batch` | patch each id | `POST /v1/issues/batch-update` chunks | per-item |
| archive/delete | remove from model (fade 120 ms) | batch op | re-insert at previous position |
| `issue.undo` | inverse of the original | `POST /v1/issues/undo` or inverse patch | keep applied state, toast error |
| `view_state.put` | apply override | `PUT /v1/views/{id}/me-display` | silent retry x3 then toast once |
Server fallbacks: `POST /v1/issue-views/query|group-page|counts` (9.3.5/9.3.6).

## 10. Work units

Size S <= 0.5 day, M <= 1.5 days, L <= 3 days (one focused session). UI units code against the mock server (U02) and the engine contract before the backend exists.

| ID | Title | Side | Slice | Files to create (exact paths) | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F08-U01 | Contract file + mock handlers | docs/infra |  | `contract/issue-views.yaml`, `draqen-ui/mocks/issue-views/handlers.ts` | F2 contract kit | Spectral lint passes; generated Go stubs and TS client compile; mock returns fixtures for all 8 operations incl. 422 gate | S | all |
| F08-U02 | Fixtures and seed | infra |  | `draqen-ui/src/features/issue-list/__fixtures__/{issues-10k.ts,issues-50k.ts,teams.ts,golden/*.json}`, `draqen-api/testdata/issueviews/seed.sql` | U01 | Deterministic generator (seeded RNG) for 100/1k/10k/50k issues with parents, labels, multi-assignee, nulls, long titles, restricted subset; SQL seed loads 1M rows for perf | M | all |
| F08-U03 | sortkey library (Go + TS) | api/ui |  | `internal/sortkey/{sortkey.go,sortkey_test.go,vectors.json}`, `src/shared/sortkey/{index.ts,index.test.ts}` | - | All vectors of 8.2 pass in both languages; fuzz 10k cases keep invariants; Go and TS produce identical output for 100k random pairs | S | all |
| F08-U04 | Display resolve + defaults + URL state | ui |  | `src/features/issue-list/display/{resolveDisplay.ts,defaults.ts,densityTokens.ts}`, `route/{urlState.ts,useViewSpec.ts}` + tests | U01 | Precedence of 3.4 verified with shared JSON fixture (also used by Go in U17); URL round trip lossless; 2 KB filter rule | M | U05,U06 |
| F08-U05 | Worker index + protocol | ui |  | `engine/{protocol.ts,indexes.ts,client.ts,issueViewModule.ts}` | U02, F26 worker host interface | Upsert/remove 50k issues < 150 ms; memory < 400 B/issue; secondary indexes consistent after random delta fuzz | L | U04,U06 |
| F08-U06 | Engine evaluate/group/sort/nest/flatten | ui |  | `engine/{evaluate.ts,group.ts,sort.ts,flatten.ts,scope.ts}` | U05 | Golden tests for filter AST comparators (04 9.7), RULE-9/10/11/12/13, manual vs priority sort; 10k recompute <= 16 ms, flatten <= 4 ms; local-complete predicate table-tested | L | U07 |
| F08-U07 | Virtualization core | ui |  | `virtual/{offsets.ts,fenwick.ts,useVirtualRange.ts,VirtualViewport.tsx,scrollAnchor.ts,measure.ts}` | - | 100k-row viewport test mounts <= 120 rows; anchor keeps first visible row stable across 1,000 random model changes; no rAF flood (range updates only on index change) | M | U05,U06 |
| F08-U08 | `useIssueView` + store bridge + server fallback | ui |  | `route/useIssueView.ts`, `engine/serverMode.ts`, `mutations/rollback.ts` | U05,U06,U01 | Local mode and server mode produce identical `FlatModel` for the same fixtures (parity test); partial merge flow of 9.3.5 works with mock | M | U09 |
| F08-U09 | Page shell: tabs, toolbar, display menu, column picker | ui |  | `route/{IssueListHost.tsx,TabStrip.tsx,useTabs.ts,Toolbar.tsx}`, `display/{DisplayMenu.tsx,ColumnPicker.tsx,columns.ts,useDisplayOverride.ts}` | U04 | RULE-1 tab visibility; override saved debounced; dirty chip; roving tabs; keyboard `G` chords; container-query overflow | L | U10 |
| F08-U10 | ListView + IssueRow + cells + groups + sub-issues | ui |  | `list/{ListView.tsx,IssueRow.tsx,GroupHeader.tsx,SubGroupHeader.tsx,QuickAddRow.tsx,LoadMoreRow.tsx}`, `list/cells/*.tsx` | U07,U08 | Renders 10k at 60 fps (perf spec); one-row re-render on delta; nesting per RULE-9; sticky overlay header; a11y treegrid roles | L | U09 |
| F08-U11 | Inline pickers + hover actions + context menu + action registry | ui |  | `menus/{IssueContextMenu.tsx,HoverActions.tsx}`, `menus/actions/{registry.ts,*.ts}`, `mutations/{listMutations.ts,undoStack.ts}` | U10, kit pickers | Every picker applies optimistically and rolls back per RULE-18; actions disabled with reasons by atoms; menu acts on selection vs row per 9.8.3 | L | U12 |
| F08-U12 | Selection + bulk bar + bulk runner | ui |  | `selection/{useSelection.ts,BulkBar.tsx,BulkPickers.tsx,bulkRunner.ts}` | U10, U19 (or mock) | RULE-14/16/17; chunking at 250 with shared change group; progress and cancel; summary toast; range select matches visual order | L | U11 |
| F08-U13 | Keymap + target resolver + roving focus | ui |  | `keymap/{listKeymap.ts,targetResolver.ts}`, `a11y/{roving.ts,announcer.ts}` | U10 | 9.9 table covered by Playwright key tests; RULE-15, RULE-33; no key fires from inputs; shortcut overrides honoured | M | U11,U12 |
| F08-U14 | Pointer DnD core + resolveDrop | ui |  | `dnd/{pointerDnd.ts,hitTest.ts,resolveDrop.ts,autoscroll.ts,DragGhost.tsx,DropIndicator.tsx}` | U03,U07 | `resolveDrop` truth table 9.4 (both sort modes, sub-groups, lanes); autoscroll speed formula; works inside shadow root; Esc cancel; touch long-press | L | U15 |
| F08-U15 | Gate prompt dialog + retry hook | ui |  | `gates/{GatePromptDialog.tsx,useGateRetry.ts}` | U01, field-config client | All `reason` codes; comment gate; grouped bulk sets; no modal stacking; returns focus; exported from shared index | M | U14 |
| F08-U16 | TableView | ui |  | `table/{TableView.tsx,TableHeader.tsx,ColumnResizer.tsx,ColumnReorder.tsx,TableCell.tsx,useCellNav.ts}` | U10,U11 | grid keyboard model; resize/reorder persisted in override; auto-fit; frozen columns | L | U17.. |
| F08-U17 | BoardView + swimlanes + WIP | ui |  | `board/{BoardView.tsx,BoardColumn.tsx,BoardCard.tsx,Swimlane.tsx,ColumnHeader.tsx,WipBadge.tsx,useBoardScroll.ts}`, `cards/IssueCard.tsx` | U07,U10,U14 | Per-column virtualization (5k cards in a column smooth); lanes collapse `T`; WIP per RULE-27 with soft/hard; Shift+wheel; column `+` quick add; `[` / `]` | L | U16 |
| F08-U18 | Peek routing + quick look | ui |  | `route/{PeekHost.tsx,usePeekRoute.ts}`, `quicklook/QuickLook.tsx` | U10, issue-detail interface | RULE-22 history semantics (Back closes peek once); J/K replace; moved key rewrite; <100 ms from cache; overlay on tablet; View Transition fallback | M | U16,U17 |
| F08-U19 | API: query/group-page/counts/tabs | api |  | `internal/issueviews/{routes.go,handler_query.go,handler_group_page.go,handler_counts.go,handler_tabs.go,service.go,spec.go,groupexpr.go,orderexpr.go,query_groups.go,tabs.go}` | U01, 02 filterc, 01 visibility | Contract tests pass; EXPLAIN shapes per 8.4; p95 query < 150 ms at 1M; visibility never leaks (tenant/security/customer suites) | L | U20,U21 |
| F08-U20 | API: reorder + rebalance job | api |  | `internal/issueviews/{handler_reorder.go,reorder_plan.go,reorder_apply.go,rebalance_job.go}` | U03, 02 `SetSortKeys` (R-F08-3) | RULE-5..8 tests; concurrent reorders keep total order (property test); gate failure rolls back whole request; no version bump; p95 < 100 ms | L | U19,U21 |
| F08-U21 | API: batch-update + undo | api |  | `internal/issueviews/{handler_batch.go,bulk_ops.go,bulk_result.go,handler_undo.go,undo_apply.go}` | U01, 02 services | Per-item results for every error code; atomic mode; idempotent replay; undo window and `409` on changed version; `issue.batch_applied` emitted once | L | U19,U20 |
| F08-U22 | API: per-user display override + Go resolve | api |  | `internal/issueviews/{handler_me_display_get.go,handler_me_display_put.go,handler_me_display_delete.go,display_state.go,display_resolve.go}`, migration owned by 04 (R-F08-1) | 04 migration | Optimistic concurrency; only own row; unknown keys rejected; Go resolve equals TS on shared fixture | M | U19.. |
| F08-U23 | Timeline layout | ui |  | `timeline/{TimelineView.tsx,TimeAxis.tsx,Bar.tsx,DependencyLayer.tsx}` | U07,U10 | Horizontal windowing; drag/resize patches dates (RULE-29); 2k bars smooth; lazy chunk <= 40 KB | L | U24 |
| F08-U24 | Graph layout | ui |  | `graph/{GraphView.tsx,layout.worker.ts,GraphCanvas.tsx}` | U08 | Layout of 500 nodes < 300 ms in worker; keyboard traversal; RULE-30 banner; lazy chunk budget | L | U23 |
| F08-U25 | States, skeletons, responsive card list, swipe actions | ui |  | `states/*.tsx`, `cards/IssueCardResponsive.tsx` (wraps U17 `IssueCard` via props, no edit of that file), `list/useSwipe.ts` | U10 | All states of 9.10 per layout; phone card list; swipe thresholds; reduced motion | M | U26 |
| F08-U26 | i18n + a11y pass | ui |  | `i18n/en.json`, `i18n/en-XA.json`, `a11y-pass/*` | U10-U18 | Extraction check finds no hard-coded strings; axe has zero serious violations on all layouts; pseudo-locale visual test | M | U25 |
| F08-U27 | Perf harness and budgets in CI | infra |  | `e2e/perf/issue-list.perf.spec.ts`, `ci/budgets/issue-list.json` | U10,U17,U02 | All 9.13 rows asserted on seeded 10k data; fails CI on regression > 10% | M | - |
| F08-U28 | Contract tests + API integration | api |  | `internal/issueviews/contract_test.go`, `internal/issueviews/integration_test.go` | U19-U22 | OpenAPI conformance for 8 operations (request/response validation); Floci/docker integration scenarios of section 11 | M | U27 |
| F08-U29 | E2E suites | ui/infra |  | `e2e/issue-list/{list,board,table,dnd,bulk,peek,keyboard,offline,responsive}.spec.ts` | U10-U18, mock/real API | Scenarios of section 11 green on Chromium/WebKit/Firefox (desktop) and Chromium mobile emulation | L | - |
| F08-U30 | Docs and help content | docs |  | `docs/ui/issue-list.md` patch proposal (as a PR note), `help/issue-list.md` | all | Keyboard help sheet generated from `shortcuts.json`; documented URL params | S | - |
| F08-U31 | Menu shell: kit `Menu` with submenus and filter box, registry `can()` visible/hidden/disabled, surfaces (row, card, peek, hover More, long-press sheet) | ui | | `menus/{MenuShell.tsx,SubmenuHost.tsx,FilterInput.tsx,useMenuTarget.ts}`, `menus/shell/{placements.ts,availability.ts}` | F08-U11, F26-U07, F26-U45 | Right-click, `Shift+F10`, hover More and long-press open the same model; submenu keys (Right, Left, Esc, type-ahead); omit-vs-disable rule table-tested against the permission matrix; selection-aware title; axe 0 serious; works in the shadow root | L | F08-U33 |
| F08-U32 | Property submenus: Status (category groups, number keys), Priority, Assignee (multi, primary), Due date (uses `dateparse`), Labels (multi-select, suggestions, create row, tri-state bulk), Project, Cycle, Estimate scales, More properties | ui | | `menus/pickers/{StatusMenu,PriorityMenu,AssigneeMenu,LabelsMenu,ProjectMenu,CycleMenu,EstimateMenu,DueDateMenu,DateFilterInput,MorePropertiesMenu}.tsx`, `menus/labelSuggest.ts` | F08-U31, F08-U33, F11-34, F04-U48, F06-42 | Every picker applies optimistically and rolls back per RULE-18; label create row `POST /v1/labels` then PATCH in one undo entry; estimate rows equal the team scale; More properties lists only the `for=menu` projection; bulk intersect rules | M | F08-U34 |
| F08-U33 | `dateparse` library (Due date and Remind me grammar), presets, End of next cycle | ui | | `shared/dateparse/{parse.ts,presets.ts,locales/*.json,vectors.json}` | F26-U06, F11-34 | Grammar of `ui/issue-context-menu.md` 4.2: 60 inputs x 3 locales x 2 zones x 2 week starts; year-less dates roll forward; `End of next cycle` hidden without a next cycle; never throws; only ISO is sent | M | F08-U32 |
| F08-U34 | Create related, Mark as (menu, chords `M R/B/X/M`), pre-linked create dialog, issue picker | ui | | `menus/relations/{CreateRelatedMenu,MarkAsMenu,IssuePicker,PrelinkedCreate.tsx}`, `menus/relations/direction.ts` | F08-U31, F04-U08, F04-U46, F05-U21 | Direction table of 4.5 table-tested; atomic create via `relations[]`; parent created with a change group and rolled back together; cycle and permission errors surface; `M` chords not bound in the ticket scope | M | F08-U32 |
| F08-U35 | Copy submenu and `Y` chords (ID, URL, title, title as link, Markdown, everything as Markdown, branch name), clipboard helper | ui | | `menus/copy/{CopyMenu.tsx,clipboard.ts,markdown.ts}` | F08-U31, F05-U37 | Clipboard success and fallback paths; selection newline lists; Markdown rows hidden with a selection; branch name equals the F20 function; telemetry has no copied text | S | F08-U36 |
| F08-U36 | Move submenu (order rows, To team dialog with dry-run preview) and Open in (new tab, peek, full page, desktop deep link, pull request) | ui | | `menus/move/{MoveMenu,MoveToTeamDialog}.tsx`, `menus/openIn/OpenInMenu.tsx` | F08-U31, F04-U12, F04-U42 | Order rows only with manual sort and hidden at group edges; dialog shows `cleared` and `mapped_status_id` before commit; desktop row only with the host option; `noopener` | M | F08-U35 |
| F08-U37 | Make a copy dialog and Convert to rows (sub-issue, epic, issue, template) | ui | | `menus/clone/CloneIssueDialog.tsx`, `menus/convert/{ConvertMenu,StatusMappingStep}.tsx` | F08-U31, F04-U45, F04-U06 | Defaults of 4.8 (no cycle, assignees, sub-issues, attachments, comments); Undo toast; epic row only when enabled; mapping dialog for a different workflow; omitted without atoms | M | F08-U36 |
| F08-U38 | Follow and delete group: Favorite, Subscribe, Remind me, Delete or Archive, with toasts and undo | ui | | `menus/follow/{FavoriteAction,SubscribeAction,RemindMenu,DeleteAction}.tsx` | F08-U31, F08-U33, F09-12, F17-U50, F04-U34 | Label follows state; bulk subscribe label rule; delete has no dialog without children, Undo toast; Archive for users without `issue.delete`; reminder submenu per 4.11 | S | F08-U37 |
| F08-U39 | Command menu issue actions, bulk Actions menu, keymap rows (`shortcuts.json`) and conflict test | ui | | `menus/command/{issueCommands.ts,bulkCommands.ts}`, `shortcuts/issue-actions.json` | F08-U31, F08-U13, F26-U57 | Every registry action reachable from `Mod+K` in single and selection scope; `shortcuts.json` rows of `ui/issue-context-menu.md` 4.1 incl. Delete matching Backspace and Delete; conflict test over overlapping scopes; `Shift+O` not global | M | F08-U40 |
| F08-U40 | Row chips (project, cycle, created), group header menu and `+`, board column menu, hidden columns list | ui | | `list/chips/{ProjectChip,CycleChip,CreatedCell}.tsx`, `list/GroupHeaderMenu.tsx`, `board/ColumnMenu.tsx`, `board/HiddenColumns.tsx` | F08-U10, F08-U17, F08-U11 | Defaults of `ui/issue-list-surfaces.md` 3.1; `+` prefills the group value and is omitted without `issue.create`; Hide group is a per-user override; chips open pickers | M | F08-U39 |
| F08-U41 | Tab strip with pinned views and tab context menu | ui | | `route/{PinnedViewTabs.tsx,TabContextMenu.tsx}` | F08-U09, F07-U15 | Pinned `team_tab` views after built-ins in pin order; overflow More menu; Copy link and Favorite page; unpin only with `view.pin` | S | F08-U40 |
| F08-U42 | API: `POST /v1/issue-views/insights` (measure, slice, segment, caps, cache) | api | after | `internal/issueviews/{handler_insights.go,insights_plan.go,insights_measures.go,insights_cache.go}` | F08-U19, F07-U04, F23-U4 | Viewer predicate equals list counts on restricted fixtures; caps and `insights_too_large`; top-N plus Other; 4 s timeout; cache; entitlement 402; contract test | M | F08-U43 |
| F08-U43 | UI: view insights side panel (controls, chart, table, display options, copy and export, save with view) | ui | after | `insights/{InsightsPanel,InsightsControls,InsightsChart,InsightsTable,InsightsMenu}.tsx` | F08-U42, F07-U34, F08-U09 | Chart plus accessible table; CSV, Markdown and image exports client side; dirty chip and Save current insight; `Shift+I`; mutually exclusive with the details panel | L | F08-U42 |
| F08-U44 | Tests: menu e2e on every surface, registry parity, shortcut conflicts, permission matrix | infra | | `e2e/issue-list/{menu,menu-bulk,menu-permissions,menu-keyboard}.spec.ts`, `menus/registry.parity.test.ts` | F08-U31, F08-U32, F08-U34, F08-U35, F08-U36, F08-U37, F08-U38, F08-U39 | Each item on row, card, peek, detail, command menu and bulk; viewer sees no property rows; no surface lists an unknown action id; no overlapping shortcut; Chromium, Firefox, WebKit | M | |
| F08-U45 | Display options v1.2 (completed window, show triage, nested sub-issues mode, group direction, extra grouping and ordering, display property pills) | ui | | `display/{DisplayOptionsV12.tsx,displayV12.ts,columnsV12.ts}`, `engine/{groupV12.ts,sortV12.ts}` | F08-U09, F08-U06, F08-U22 | Schema keys of `ui/issue-list-surfaces.md` 5; Go and TS resolve parity on the shared fixture; `Status type` only for grouping; estimate pill hidden with scale none; URL round trip | M | F08-U40 |

## 11. Test plan

### 11.1 Unit
- `sortkey`: vectors (8.2), fuzz, 1,000 same-neighbour inserts (length growth bound), TS/Go parity on 100k pairs.
- `resolveDrop`: table over group_by x sort mode x sub-group x lane x multi-valued x `hard` WIP x selection of 1/3 rows -> expected `DropIntent` (patch, anchors, `allowed`, `reason`).
- Engine: filter AST comparators (all of 04 9.7: `eq neq in nin null lt lte gt gte`, string comparators, to-many `some/every/none`, relative dates `P2W`), grouping orders (RULE-10), nesting (RULE-9 including child-matching-parent-not), multi-valued groups (RULE-12), local-complete predicate, delta recompute equals full recompute (property test: random deltas, compare incremental vs from-scratch model).
- Virtualization: offsets, binary search edges, Fenwick updates, anchor stability.
- `resolveDisplay`, URL state round trip, selection range semantics, `targetResolver` (RULE-15), undo stack ordering.
- Go: `reorder_plan` stale anchors/tie/ties at equal keys, group expression compilation per field, cursor codec (tamper -> 400), batch result mapping for each error code.

### 11.2 Contract and API integration (Floci/docker Postgres, seeded 100k + 1M for perf)
1. OpenAPI conformance: every operation's request/response validated against `issue-views.yaml`; problem+json shape and `X-Request-Id`.
2. Query: 25 per group, keyset paging stable under concurrent inserts; `count_capped`; each list of 02 s5 map uses the expected index (EXPLAIN assertion, no Sort on manual/priority).
3. Reorder: two clients reorder interleaved 200 moves -> sequence is a strict total order (no duplicates beyond id-tie), keys all valid; `gate_failed` on a drop to Done with required resolution rolls back every id; retry with `patch.resolution_id` succeeds atomically; `issues.version` unchanged by pure reorder; `issue.reordered` emitted per issue; anchors deleted mid-flight -> RULE-8 behaviour; key >40 chars triggers rebalance job and relative order unchanged.
4. Batch: 250 mixed items (valid, forbidden, gate_failed, not_found, conflict) -> exact per-item codes; `atomic:true` aborts all; `Idempotency-Key` replay returns identical body; `issue.batch_applied` once with counts; cap 251 -> 422.
5. Undo: delete -> undo within window restores; after `issues.undo_window_hours` -> 410; other user's group -> 404; changed version -> 409 with conflicts list; bulk undo restores only still-conflict-free items.
6. me-display: concurrency 409, own-row only (other user's id irrelevant), unknown key 422, reset 204.

### 11.3 Security
Tenant isolation (workspace B token cannot see/undo/reorder workspace A ids, `404`); visibility: restricted security-level issues, private team, customer-hidden label never appear in `query`, `group-page`, `counts` (counts exclude them, no existence leak), nor in the batch result of a mixed id list (reported `not_found`); IDOR on `change_group_id`, `view_id` in reorder (ignored unless readable); injection: group_by/order_by/fields allow-listed (fuzz with SQL metacharacters -> 400), cursor tampering; mass-assignment: `patch` fields limited by `field.<key>.edit`; rate limits (`cost_exceeded` on 250-item batch loops); customers cannot call bulk/reorder (`forbidden`).

### 11.4 Performance
k6 at 1M issues: query p95 < 150 ms (25/group, 6 groups), group-page p95 < 80 ms, reorder p95 < 100 ms, batch 250 p95 < 1.2 s, counts p95 < 60 ms. Browser (Playwright + CDP): all rows of 9.13 with 10k and 50k fixtures; soak: 20 min of scripted scroll + deltas at 5/s -> memory growth < 10%, no frame drops > 3 consecutive.

### 11.5 Accessibility and i18n
axe on list/table/board/timeline/graph in light/dark/high-contrast; keyboard-only run of the full flow (focus row, change status, bulk select, reorder with Alt+Up, move card with `]`, open peek, close, undo); screen-reader announcement assertions on the live region; reduced-motion run (no transitions > 0 ms except opacity <= 120 ms); pseudo-locale `en-XA` no clipped controls at 640 and 1024 container widths; RTL smoke (mirrored list, drag indicator side).

### 11.6 Scenario e2e (Playwright)
List: group by status -> change status via `S`, row moves group, Undo toast restores. Manual order: drag row between two others, reload, order persists; non-manual sort drag disabled with tooltip. Gate: drag to Done needing resolution -> dialog -> apply -> done; cancel -> rollback. Bulk: `Mod+A`, set priority, gate regroup, partial failure toast, Undo. Board: drag card across columns/lanes, WIP soft warning/hard block, collapse lane `T`, quick add in column. Table: edit cell with keyboard, resize/reorder columns, reload keeps. Peek: `Enter`, `J/K` navigation, Back closes peek, deep link `?peek=DQ-1` on cold load, unknown key strips param. Offline: go offline, change 5 rows, reconnect, pending dots clear; conflict case. Responsive: 390 px card list with swipe; 800 px tablet overlay peek. Realtime: second tab changes an issue -> row updates without focus loss. Customer portal (server mode) list smoke.

### 11.7 Migration tests
`saved_view_user_state` up/down, RLS test (other tenant/user), cascade delete with the view, `reassign_user` keeps the target's row; trigger test that `sort_key` update does not bump `version`/`updated_at` while a title update does.

## 12. Observability

- **Logs** (server, JSON): `request_id, workspace_id, user_id, op (query|group_page|counts|tabs|reorder|batch|undo|me_display), team_id, group_by, order_by, ids_n, first_per_group, duration_ms, db_ms, rows, capped, result (ok|gate_failed|conflict|forbidden|...), batch_id, change_group_id`. No titles/content.
- **Metrics (server)**: `dq_issueviews_request_duration_ms{op}` (histogram), `dq_issueviews_rows_returned{op}`, `dq_reorder_total{result}`, `dq_reorder_key_len` (histogram; alarm when p99 > 36), `dq_rebalance_runs_total`, `dq_batch_items_total{op,result}`, `dq_batch_gate_failed_total`, `dq_undo_total{result}`, `dq_view_query_capped_total`.
- **Client RUM** (sent via the shell telemetry channel, sampled 10%): `ui.list.open_ms` (cached open), `ui.list.recompute_ms{rows_bucket}`, `ui.list.scroll_fps_p5`, `ui.list.long_tasks`, `ui.list.local_fallback_total{reason}`, `ui.list.engine_error_total`, `ui.dnd.drop_total{result}`, `ui.bulk.size`, `ui.peek.open_ms`, `ui.list.mounted_rows`.
- **Traces**: span `issueviews.query` with children `filterc.compile`, `sql.group_counts`, `sql.group_pages`; `issueviews.reorder` with `issues.update` (gates) and `sortkey.assign`; propagate `traceparent` from the browser.
- **Alarms**: query p95 > 150 ms for 10 min (warn), > 400 ms (page); reorder p95 > 200 ms; `dq_reorder_key_len` p99 > 36 for 1 h; batch failure ratio > 30% for 15 min excluding `gate_failed`; client `ui.list.engine_error_total` rate > 0.5% of sessions; `ui.list.recompute_ms` p95 > 40 ms at <= 10k.
- **Dashboard** "Issue lists": request latency per op, capped counts, local-vs-server ratio, scroll fps distribution, recompute time, reorder key length, bulk result mix, undo usage.

## 13. Rollout

- **Entitlement**: `core` (all layouts); Queue tab `service_desk`. No new entitlement keys.
- **Feature flags** (instance config, default on at launch, per-workspace override for staged rollout): `ui.issue_list.local_engine` (off = server-driven mode for everyone; the **kill switch** for the worker engine), `ui.issue_list.timeline`, `ui.issue_list.graph`, `ui.issue_list.swimlanes_wip`. Flags only gate UI exposure; endpoints stay.
- **Registry contributions** (consolidated by 06, R18): settings `issues.list.default_group_by`, `issues.list.default_layout`, `issues.list.show_sub_issues`, `issues.board.wip_mode` (R-F08-4); job kind `issues.rebalance_sort_keys` owner F08; change_log entity type `view_user_state`; notification types: none; retention keys: none (override rows live with the view).
- **Migrations ordering**: 02 trigger change (sort_key excluded from version bump) first and deployed alone; then 04 `saved_view_user_state`; then 06 registrations; then F08 API; then UI. Expand/contract: nothing is dropped. Back-fill: none (existing `sort_key` values already valid; a one-time check job `issues.validate_sort_keys` (read-only) reports rows violating the alphabet/no-trailing-zero invariant before enabling reorder; violating rows are re-keyed by the rebalance job).
- **Staged enablement**: internal workspace first with all flags; then new workspaces; engine kill switch tested in staging (switching mid-session transparently falls back after the next navigation).
- **Docs to update**: `ui/issue-list.md` (peek width, quick look, `[` / `]`, WIP semantics, override behaviour), `08-keyboard-shortcuts.md` (R-F08-6), `data-model/04` (display v1.1, `saved_view_user_state`), `data-model/02` (sort_key trigger, `SetSortKeys`), `data-model/03` (settings keys), API explorer, help center.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F08-1 | Where does a user's per-view display override live? | (a) new table `saved_view_user_state` (b) JSON map inside `user_prefs` | (a) | (b) bloats the hot `GET /v1/me` payload and breaks per-view realtime; migrating later needs a backfill |
| D-F08-2 | Undo scope | (a) per-session stack + server undo entries (b) server-only history | (a) | (b) adds latency to every undo; (a) loses the stack on reload (server undo still works from the toast only within the session) |
| D-F08-3 | Cross-group drag with multi-valued groups (label, component) | (a) not accepted (b) swap source/target value (c) add target value | (a) | Users may expect to retag by dragging; (b)/(c) are additive later without schema change |
| D-F08-4 | Group by assignee with multi-assignee issues | (a) primary only (b) issue appears in every assignee group | (a) | (b) changes counts and breaks the single-owner drag semantics; revisit after usage data |
| D-F08-5 | Selection cap and chunking | (a) 5,000 cap, chunks of 250 (b) unlimited with a server-side "apply to filter" job | (a) | Very large cleanups need several rounds; (b) needs a new job kind and audit rules |
| D-F08-6 | WIP enforcement location | (a) UI policy only, soft/hard per setting (b) server-enforced in gates | (a) | API and automation can exceed limits (b) would need a `wip` gate type in 03/06 |
| D-F08-7 | Timeline and graph at launch | (a) both ship (flag-protected) (b) timeline only, graph post-launch | (a) | Extra 2 units of effort; if cut, the layout toggle hides them with the flags and nothing else changes |
| D-F08-8 | Row heights | (a) 32/44 px (b) 36/48 px | (a) | Pure token change in `densityTokens.ts` |
| D-F08-9 | Where new issues appear in manual order | (a) top of team order (b) bottom | (a) (R-F08-3d; matches Linear's behaviour of newest first in manual lists) | Creator surprise; one-line change in the issues create path |
| D-F08-11 | Insights on live queries (batch 33, W1B7-I1) | (a) live aggregate through the F07 compiler with caps (50,000 issues, 4 s), after the first release (b) F23 rollups | (a) | (b) cannot answer arbitrary view filters; (a) is costly on very large views (the caps and the 6 per minute limit bound it) |
| D-F08-10 | Peek width persistence | (a) local storage per user/workspace (b) `user_prefs` column | (a) | Cross-device inconsistency only |

## 15. Definition of done

- [ ] Menu pass (batch 33, proposal): units F08-U31..U41, U44, U45 merged and `ui/issue-context-menu.md` acceptance green (every item on every surface, registry parity, shortcut conflicts); insights units U42, U43 are after the first release.
- [ ] All work units F08-U01..U30 merged; feature flags default on in staging; kill switch verified.
- [ ] `contract/issue-views.yaml` merged, linted, SDKs regenerated, mock server serving fixtures; contract tests green.
- [ ] Requests R-F08-1..6 accepted (or modified) by owners and recorded in their "Resolved requests" sections; sort_key trigger exclusion deployed.
- [ ] All RULE-1..38 covered by at least one automated test (traceability table in `e2e/issue-list/README.md`).
- [ ] Perf budgets of 9.13 pass in CI on 10k and 50k fixtures; k6 targets met at 1M issues.
- [ ] Security suite (tenant isolation, security levels, customer visibility, IDOR, injection, rate limits) green.
- [ ] Accessibility: axe zero serious/critical, full keyboard flow, screen-reader announcements verified, reduced-motion verified.
- [ ] i18n: no hard-coded strings, `en-XA` visual test passes, key list of 9.12 present.
- [ ] Shadow DOM: all overlays in the portal root, no `document` key/pointer listeners, embedded-mode smoke test.
- [ ] Observability: logs, metrics, traces, alarms, dashboard deployed; alarm runbook linked.
- [ ] Docs updated (13), help sheet generated from `shortcuts.json`.
- [ ] Customer portal list smoke test in server-driven mode passes.

## Addenda (Dec 7 2026)
- `F07b-view-facets-panel.md`: the facet panel placed in the side panel and in the Insights panel; host slots on team, project and cycle lists.
- `F07c-filter-keys-and-quick-filters.md`: the identifier-list route `/issues/<id>,<id>` and its page (H9).
- `F08b-display-options-additions.md`: grouping by parent, team, release, SLA status and Focus; group total; "Set as default"; project display extras; the PR chip (B50-16, B50-18).
- `F08c-insights-additions.md`: Effort and Triage time measures, scatterplot with percentiles, burn-up and cumulative flow series, click-to-filter, insights on project pages (B50-17).
