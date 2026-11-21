# UI: Team issues page (list, table, board) (reviewed)

Provenance: decisions from Nov 16. Related: `ui/shell.md`, `08-keyboard-shortcuts.md`, `15-performance-budget.md`, `11-data-model.md` 3.6.

## 1. Page structure
Route `/team/:team/issues` (tabs under it: Active, Backlog, Triage, Board, Cycles, Projects, Views, Queue; mock routes `/team/:team/issues`, `/team/:team/projects`, `/team/:team/cycles`, `/triage`, `/support/queue`; the route table of record is `13-ui-pages-inventory.md`). Header = team name + tab strip; toolbar = filter `F`, display `Shift+V`, layout toggle `Mod+B`, save view `Alt+V`, search-in-view `Mod+F`.
| Tab | Meaning | Visible when |
|---|---|---|
| All issues | every open+closed per filter | always |
| Active | status category started/unstarted | always |
| Backlog | category backlog | always |
| Triage (count) | triage inbox (accept `1`, decline `2`, duplicate `3`, snooze `H`) | team has triage on |
| Board | kanban of the current filter | always |
| Cycles | cycle list and current cycle | team has cycles on (Phase 2) |
| Projects | projects of the team | always |
| Views | team saved views | always |
| Support queue | customer tickets with SLA columns, unassigned first | team has service desk on |
Tabs are saved views under the hood (system views); admin can hide/reorder per team.

## 2. Row (list) default content
Left: priority icon, issue type icon, key, status icon, title, sub-issue progress (3/5). Right: labels, project/cycle/milestone chips, customer badge, counters (comments, attachments), due date, SLA remaining, estimate, assignee avatars (multi-assignee stack), updated time. Each is a **column** the user can toggle via column picker; sensible defaults per breakpoint (phone shows key, title, status, assignee only).
Density from user setting; rows virtualised (windowed) with fixed height per density.

## 3. Grouping and layout
- Group by: status (category order), assignee, priority, project, cycle, label, customer, issue type, component, none; **sub-grouping** one more level; collapse/expand groups (`T` for swimlane on board).
- **Default grouping is a team setting** (admin) with workspace default; user can override per view.
- Table mode: spreadsheet-like inline cell edit, resizable/reorderable columns, keyboard cell navigation.
- Nested sub-issues: toggle "show sub-issues" (indented under parent, collapsible).
- Manual order: drag sets `sort_key`; only available when sort=manual and grouping compatible; otherwise drag changes the field (e.g. drop in another status group changes status via normal gates).

## 4. Interactions (decided)
| Interaction | Behaviour |
|---|---|
| Inline pickers | Click status, priority, assignee, labels, project etc. opens popover; same pickers as keyboard shortcuts `S`,`P`,`A`,`L`,`Shift+P` |
| Hover actions | Quick icons on row hover (assign to me `I`, open peek, more) |
| Context menu | Right-click: all issue actions, copy link/key/branch name, move team, create sub-issue, delete |
| Drag and drop | Reorder (manual sort) or move between groups/columns; gate prompt dialog appears if a gate needs fields |
| Bulk bar | Select with `X`, `Shift+X`, `Mod+A`; bar offers status, assignee, priority, labels, project, cycle, move, archive, delete; one batch request (<=250) |
| Quick look | `Space` shows read-only preview peek; `Enter` opens peek/full |
| Keyboard | `J/K` or arrows move focus, `Enter` open, `Esc` close; all single-key actions act on hovered or focused row |
| Undo | `Mod+Z` toast for move/delete/status change |

## 5. Board
Columns = statuses (or other grouping); cards show compact row content; swimlanes by assignee/priority/project/customer (`T` collapse); WIP limits (Phase 2, per status); column header quick-add (inline create, composer in column context); drag between columns with gate handling; horizontal scroll with `Shift+scroll`; empty columns collapsible.

## 6. Create and filter
Inline quick add at group top (`C` in group context); global modal `C`. Filter builder (AND/OR) with text query toggle (F12); saved views from any filter. See feature docs F1/F2/F12.

## 7. Realtime and caching
Lists are local queries over the sync store (F26 `useEntityQuery`); changes arrive as deltas by `sync_id` (poll or push per effective realtime mode, ADR-012 amendments), so no per-list refetch. Persisted in IndexedDB for instant reopen. Optimistic updates for all inline edits with rollback toast on gate/permission failure.

## 8. States and responsive
Empty team: create first issue prompt; empty filter: "No issues match", clear filter action; error: retry with request id; permission-limited: rows the user may not see are absent (server predicate). Tablet: sidebar collapses to rail; phone: single column, swipe row actions, columns reduced; board scrolls one column at a time.

## 9. Performance
10k rows smooth via windowing; local first window renders from the store; when the server query is needed (outside local scope) the first page of 50 arrives within 150 ms p95; prefetch row data on hover for peek; no spinners for cached lists (see budget).

## 10. Permissions and entitlements
List requires `issue.read`; Triage tab requires `issue.triage`; Support queue requires `servicedesk.read` and plan Pro+; bulk actions check each affected issue server-side and return per-item results.

## 11. Decisions (Nov 16)
Active = started + unstarted (Todo). Default sort = manual order if used, else priority desc then updated desc. Support queue = issues that have a customer or an SLA policy. Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Issue (windowed), Status, Workflow, Label, Component, Project, Cycle, Member, View |
| On demand / RTK Query | counts for large groups via `useCount` |
| Mutations | field edits, reorder, bulk edit, inline create (queued; `gate_failed` opens the gate dialog) |
| Server fallback | `serverQuery` for older issues, other teams and full text |
