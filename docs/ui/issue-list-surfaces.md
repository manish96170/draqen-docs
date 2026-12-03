# UI: issue list surroundings (sidebar, tabs, chips, group header, bulk bar, insights, display options, view menus)

Status: **PROPOSAL awaiting owner** (batch 33, Dec 2 2026) unless a row cites an existing owner decision. Companion of `ui/issue-context-menu.md` (the menu itself) and `ui/issue-list.md` (page). Evidence: `review/linear-menu-audit/LINEAR-OBSERVED.md` sections 2 to 10 and `AUDIT.md` section 2 (sanitised, structure only). Linear names win (glossary).

## 0. Ownership, tier and units at a glance

"First release" = counted in the build plan. "After" = unit tagged `after`, listed in `build/SKIP-LIST.md` group `menu-later`. Units are defined in the owning feature doc (section 10 table).

| # | Surface | Owner feature | Tier, flag | Release | Units |
|---|---|---|---|---|---|
| 1.1 | Sidebar Inbox unread badge and item menus | F09 (sidebar), F17 (counters) | baseline, per-user `shell_layout.inbox_badge` (count, dot, none) | first | F09-30 |
| 1.2 | Favorites with folders and nested items | F09 | baseline (`me.favorites.manage`); 200 items, 50 folders | first | F09-27, F09-28, F09-31 |
| 1.3 | Drafts page | F09 (page), F04 (data) | baseline | first | F09-29, F04-U49 |
| 1.4 | Reviews, Documents, My issues entries | F29, F12, F09 | existing | existing | none new |
| 1.5 | Pulse, Agent entries | F17-U46/U47, F18 | after the first release (owner pick, batch 26 and 27) | after | none new |
| 2 | View tab strip with pinned views | F08 (tabs), F07 (pins) | baseline | first | F08-U41 |
| 3.1 | Row property chips (project, cycle, created) | F08 | baseline | first | F08-U40 |
| 3.2 | Group header menu and `+` | F08 | baseline | first | F08-U40 |
| 3.3 | Board column menu and hidden columns | F08 | baseline | first | F08-U40 |
| 4 | Bulk bar and Actions command menu | F08, F26 (command menu) | baseline | first | F08-U39, F26-U57 |
| 5 | Display options additions (v1.2) | F08, schema owner `data-model/04` 9.8 | baseline | first | F08-U45 |
| 6 | View insights panel | F08 (UI, endpoint), F07 (saved with the view) | entitlement `view_insights` (Plus), flag `features.issueInsights` default off | **after** | F08-U42, F08-U43, F07-U34 |
| 7 | Saved-view menus and details panel | F07 | baseline (`view.*` atoms) | first | F07-U32, F07-U33 |

## 1. Sidebar

Owner doc for the structure: `ui/shell.md` 2.1 and F09 section 4 (`GET /v1/me/navigation`, `PUT /v1/me/shell-layout`). Layout never grants access (F09 RULE-28).

### 1.1 Inbox unread badge
- The Inbox item shows a **badge** from `inbox_counters` (unread count, realtime on the user channel; F17). Per-user value `shell_layout.inbox_badge` (inside the existing `user_prefs.shell_layout`, 16 KB cap, no new column): `count` (default, capped at `99+`), `dot`, `none` (the user menu of the item offers **Badge** with these three). The bell in the top bar uses the same counter and keeps its own count.
- Inbox item context menu (right-click or the `...` on hover): **Mark all as read**, **Visibility** (Always, Hide), **Badge**, **Customize sidebar...**, **Copy link**. The same menu pattern applies to every workspace link (Projects, Views, My issues, Teams, Members, ...): **Visibility**, **Customize sidebar...**, **Copy link**. Visibility writes `shell_layout` (F09 RULE-27; locked items cannot be hidden).
- Section headers (Favorites, Workspace, Your teams): menu with **Customize sidebar...** (and **Releases** where the feature is on).
- Team header menu: **Favorite team** (`Shift+F`), **Team settings**, **Copy URL**, **Open archive** (when F30 or the team archive is on), **Subscribe** (submenu of the team notification events, F17 prefs), **Leave team**. Team sub-links (Issues, Cycles, Projects, Views): **Copy link**.
- API: `GET /v1/notifications/counts` (F17), `PUT /v1/me/shell-layout` for the badge value (F09 `shell_layout` schema gains `inbox_badge`). No new endpoint.

### 1.2 Favorites with folders and nested items
- Linear shows favourites as a flat list with optional folders; folder items are nested one level (observed). Draqen **proposal W1B7-F1**: one level of folders; items live in the root or in exactly one folder; folders hold any favorite `target_type`; a folder cannot hold a folder. Limits: 200 favorites and 50 folders per user (existing 200 stays), folder name 1..60 chars, case-insensitive unique per user.
- **Sidebar rendering:** root items and folders in one ordered list (shared `sort_key` space); a folder row has a disclosure triangle, folder icon (colour optional, proposal: none at first), name and a count; expanded state is a per-user pref (`shell_layout.favorites_open: [folder_id]`). Items show the entity icon and title; unreadable targets are hidden (F09 RULE-24). A **Create new folder** button sits next to the heading "Favorites" and in the command menu ("Create new folder...").
- **Item menu** (right-click): **Copy URL**, **Move to** (submenu: **No folder**, each folder, **New folder...**), **Remove favorite**. Hover shows an `x` Remove button at the right. Dragging an item onto a folder moves it in; dragging out to the root list moves it out (keyboard: `Alt+Up/Down` reorders, **Move to** for folders; announcements via `aria-live`).
- **Folder menu** (right-click or the **Folder menu** button): **Copy URLs** (one URL per line), **Rename**, **Remove folder** (items return to the root, they are **not** deleted; confirm only when the folder has more than 5 items).
- **API (F09 section 4, unit F09-27):** table `favorite_folders {id, workspace_id, user_id, name, sort_key, created_at, updated_at}`, `favorites.folder_id uuid null` (replaces the reserved text column `folder`, always null today). Endpoints: `GET /v1/me/favorites` returns `{nodes: [Favorite | FavoriteFolder{items: []}]}` in display order; `POST /v1/me/favorites/folders {name}`, `PATCH /v1/me/favorites/folders/{id} {name}`, `DELETE /v1/me/favorites/folders/{id}`, `POST /v1/me/favorites/folders/{id}/move {after_id|before_id}`; `FavoriteCreate` gains optional `folder_id`; `FavoriteMove` gains `folder_id` (null = root) with `after_id` / `before_id` relative to the destination list. Atom `me.favorites.manage` for all. Events `favorite_folder.created`, `.updated`, `.deleted` (bookkeeping, user channel, like `favorite.*`); `favorite.reordered` gains `folder_id`. Idempotency as other favorite calls (add is idempotent per `(user, target_type, target_id)`; folder create is idempotent by `(user, lower(name))`, replay returns 200).
- Offline-first: favorites and folders sync as one store entity (`Favorite`, `FavoriteFolder`), optimistic moves.

### 1.3 Drafts page
- Route `/drafts`, sidebar item **Drafts** under the personal block (after My issues), badge with the draft count (hidden at zero), key **`G` then `Shift+D`** (plain `G D` is Dashboards; proposal). It lists the user's server drafts (`GET /v1/drafts?kind=issue`, F04, atom `me.drafts.manage`) newest first: title or "Untitled", team, updated time, a **Resume** action (opens the composer with the draft, F04 composer) and **Delete**. Linear keeps drafts out of issue counts; so does Draqen.
- Data and rules: F04 `issue_drafts` (one draft per composer instance, 7-day idle expiry job `issues.expire_drafts`, F04 section 7). API additions (F04-U49): `GET /v1/drafts` filters `kind`, `team_id`, keyset paging; `GET /v1/drafts/counts` returns `{issue: n}`. No new table. Customers have no Drafts page.

### 1.4 Entries owned elsewhere (no change)
Reviews (`ui/reviews.md`, F29, `G Shift+R`), Documents (`ui/knowledge-docs.md`, F12, `G E`), My issues (F09, `G M`), Projects, Views, Customers, Initiatives, Teams, Members: as in `ui/shell.md` 2.1 and the navigation model. Members is under the admin area in Draqen (a placement difference, not a gap). **Pulse** and **Agent** sidebar entries are deferred (F17-U46/U47 Pulse is "after first release", agent chat is `G J` "later"): omitted from the sidebar until their features ship (visibility rule).

## 2. View tab strip (pinned views)

- The team issues page tab strip (`GET /v1/teams/{team_key}/issue-tabs`, F08) shows the built-in tabs (All issues, Active, Backlog, plus Triage, Board, Cycles, Projects, Views, Queue per `ui/issue-list.md` 1) **and the views pinned as team tabs** (`saved_view_pins` with `pin_type=team_tab`, F07 `PUT /v1/views/{id}/pins`, atom `view.pin`), in pin `sort_key` order after the built-ins; a tab shows the view icon and name. A user's own sidebar pins stay in the sidebar. Overflow collapses into a **More** menu at 640 px container width (F08 9.7).
- **Tab context menu** (right-click): **Copy link**, and **Favorite page** / **Remove favorite** on a pinned view tab (`me.favorites.manage`); on a team tab for a user with `view.pin` also **Unpin from team tabs**. Built-in tabs only offer **Copy link**.
- Selecting a tab with unsaved display changes keeps the dirty chip (F08 9.7). Unit F08-U41 (depends on F07-U15 pins). No new API.

## 3. List rows, groups and columns

### 3.1 Row property chips
F08 9.6 already lists `project`, `cycle` and `created` columns; the audit found the mock rows show labels and due date only. Proposal W1B7-D1 (defaults): **project chip visible by default on desktop** (`project`, truncated to 12 characters with title tooltip), **cycle chip visible by default when the team uses cycles** (shown as `C12` or the cycle name), **created** off by default and available in the display properties (relative, `Created` toggle). Every chip is clickable and opens the same picker as the menu item (Project `Shift+P`, Cycle `Shift+C`); the **created** cell is read-only with the full date in a tooltip. Chip visibility is driven by the display properties (section 5) and the sync store has the fields. Unit F08-U40.

### 3.2 Group header menu and `+`
- Group header (list): icon, name, count, and on hover a **`+`** button (creates an issue in the group: opens the inline `QuickAddRow` of the group with the group's field value prefilled, as `C` with the group focused, F08 9.8.8; `Shift+click` opens the full composer) and a **...** button. Right-click on the header or the `...` button opens: **Collapse** (`Left`), **Collapse all** (`T` toggles the focused group; Collapse all has no key, `Alt+T` is a Linear key and is not bound: Alt rules), a separator, **Select all in group** (`Mod+Alt+A` in Linear is not bound; menu and command menu entry), **Hide group** (adds the group to the view's hidden groups: display state `hidden_groups`, restorable from the Display menu "Show hidden groups", proposal; per-user override, never altered for shared views without `view.edit`).
- `+` and the quick-add row need `issue.create` (omitted otherwise) and are omitted in groups where a create cannot take the value (for example a computed or readonly group).

### 3.3 Board column menu
Column header: status icon, name, count, **`+`** (card-shaped inline composer at the column top) and **...** menu: **Collapse column**, **Select all in column**, **Hide column**, **Set WIP limit...** (with `view.edit` or a personal override, F08 9.7). A **Hidden columns** side list with per-column counts shows hidden columns (click to unhide). The card context menu is the row menu of `ui/issue-context-menu.md`.

## 4. Bulk bar and Actions command menu

Selecting rows shows the floating bar (bottom centre; full-width sheet on phone): `n selected`, an **Actions** button (with the `Mod+K` hint) and a clear (x) button (F08 9.8.6). **Actions** opens the command menu scoped to the selection: a pill `n issues` above the input "Type a command or search...", rows listed in `ui/issue-context-menu.md` section 5, all generated by the registry (`bulk` flags). The command menu (F26-U08) gets a context API `registerContext({scope, targets, pill})` (unit F26-U57) so the selection scope and the single-issue scope use one mechanism. Hover checkbox, `X`, `Shift+click`, `Mod+A`, `Esc` as in F08. No AI "Ask" button (not planned).

## 5. Display options (additive v1.2)

Today's DisplayMenu (F08 9.7, schema `data-model/04` 9.8) lacks several Linear options. Additive keys (all optional, old rows stay valid, `display_schema_version` stays 1, proposal W1B7-D2):
| Option (menu label) | Schema key | Values | Notes |
|---|---|---|---|
| Layout | `layout` | List, Board (Table, Timeline, Graph stay) | unchanged |
| Grouping | `group_by[0]` | existing + **Status type** (category), **Label group**, **Agent** (when agent users exist) | `Status type` allowed only for grouping, not sub-grouping (as observed) |
| Group ordering | `group_order_dir` | `asc`, `desc` | direction button |
| Sub-grouping | `group_by[1]` | existing set | |
| Ordering | `order_by` | existing + **Link count**, **Time in status**, **Customer count**, **Customer revenue**, **Important count** (the last three only with their entitlements) | direction button |
| Order completed by recency | `order_completed_by_recency` | boolean | |
| Completed issues | `completed_window` | `all`, `1d`, `7d`, `30d`, `current_cycle`, `none` | server `query` takes it as a filter on `completed_at` |
| Show sub-issues | `show_sub_issues` | boolean | existing |
| Show triage issues | `show_triage` | boolean (default false) | |
| Nested sub-issues | `nested_sub_issues` | `all`, `matching`, `hide` | in list options; maps onto `sub_issue_depth` and F08 RULE-9 |
| Show empty groups | `show_empty_groups` | boolean | existing |
| Display properties (pills) | `columns[].visible` | ID, Status, Assignee, Creator, Priority, Project, Due date, Milestone, Cycle, Release, Labels, Links, Customers, Customer revenue, Time in status, Created, Updated, Pull requests and commits; **Estimate hidden when the scale is none** | the column catalog (F08 9.6) gains `creator`, `release`, `links`, `time_in_status`, `pull_requests`; pills replace the checkbox list on desktop and keep the picker on phone |
Dropdown lists have no filter box (single choice). `Shift+V` opens the menu. Board-only options (swimlane, card fields, WIP, hide empty columns) stay as in F08. Unit F08-U45 (UI, engine and the Go resolve of F08-U22 share the JSON fixture).

## 6. View insights side panel (after the first release)

Proposal W1B7-I1: tier **Plus** (entitlement `view_insights`, flag `features.issueInsights`, default off), **after the first release** (units F08-U42, U43, F07-U34). Linear's insights panel is a Business-plan feature (UNVERIFIED); the closest Draqen analytics (F23 dashboards) answers a different question (rollups, not an arbitrary view filter), so insights is built on the F08 view query, not on F23 rollups.

- **Entry:** chart button in the view header (and `Shift+I`, `Mod+Shift+I` is a browser DevTools key), in the same slot as the details panel (the two are mutually exclusive). Title `<n> issues` with **Expand to fullscreen**, **Insights display options** and **...**.
- **Controls:** three dropdowns with type-to-filter.
  - **Measure:** Issue count, Cycle time, Lead time, Issue age, Time in status (nested: per status).
  - **Slice (x axis):** Status, Status type, Assignee, Creator, Priority, Label, Label group, Customer, Issue type, Team, Project, Initiative, Cycle, Added to cycle, and date axes **Created date**, **Completed date**, **Started date**, **Canceled date**, **Due date** (bucketed by week by default, day or month by a granularity toggle).
  - **Segment (stack):** No value, then the non-date slices above.
- **Chart and table:** stacked bar chart by slice coloured by segment (chart palette `design-system` 2.4, with the marker and dash redundancy rule), legend below, and under the chart a table: first column the slice values plus an `Across all` total row, a measure column, then one column per segment value. Keyboard: table is a `grid`; the chart is described by the table (the data table is the accessible equivalent). Hidden when `prefers-reduced-motion`: no animation.
- **`...` menu:** **Copy link**, **Copy insights as Markdown**, **Copy insights as image**, **Export insights as image...**, **Export insights as CSV**, **Insights documentation**, **Refresh**. Image export is client side from the SVG; CSV is built from the response; neither calls the server again. **Insights display options:** **Show archived issues** (checkbox) and **Hide `<empty segment name>`** (checkbox).
- **Saving:** the current measure, slice, segment and options are **saved with the view** in `saved_views.insights` (jsonb, `data-model/04` 9.1) through the normal view PATCH (`view.edit`; own personal view or edit grant). In a shared view the button **Set default for everyone** writes the shared default; other viewers can change the controls locally (stored per user, same override pattern as `me-display`, F08). **Save current insight** is the button that persists it. Unsaved changes show the dirty chip.
- **API (unit F08-U42):** `POST /v1/issue-views/insights`, atom `issue.read`, entitlement `view_insights`, `x-rate-cost` 25. Body `{view_id | spec {filter, team_ids}, measure, slice, segment?, granularity?, include_archived?, tz}`; response `{total, measure, slice, segment, buckets: [{key, label, value, by_segment: {<segment_key>: value}}], segments: [{key, label}], truncated: {slices, segments}, computed_at, spec_hash}`. The query runs through the F07 compiler with the **viewer's predicate** (never the owner's), so numbers always equal what the viewer would see in the list. **Limits (proposal):** at most 50,000 issues in scope (`422 insights_too_large` with a hint to narrow the filter), at most 200 slice buckets (top 199 by value plus **Other**) and 12 segments (top 11 plus **Other**), statement timeout 4 s (`504 insights_timeout`), result cached 30 s per (viewer, spec hash), at most 6 insights queries per user per minute. Cycle time, lead time and issue age reuse the F23 measure definitions (`lead_time`, `cycle_time`, `elapsed_s`) but are computed live over the scope; time-in-status uses the status history (`issue_events`). When the scope is larger than the live cap, a later optimisation may serve unfiltered whole-team cases from F23 rollups (not planned).
- **Events:** none (read only); saving is `view.updated`. **Cost:** one live aggregate per refresh; the client does not poll (manual Refresh, and refresh on view filter change, debounced 500 ms).
- **After-first-release dependency:** F07 views service, F08 query compiler; no dependency of any first-release unit on these units.

## 6a. Initiative filter and column on issues (proposal awaiting owner, batch 38, Dec 3 2026; after the first release; F10 RULE-86, U-F10-84, U-F10-86)

An issue has no initiative of its own; it reaches initiatives through its project and through issue labels attached to an initiative (ADR-015 13.10). So the issue screens get a **computed** field, not a stored one:
- **Filter:** `Initiative` in the filter builder (is, is any of, is not), hidden while `planning.initiatives_enabled` is off or for guests and customers. `initiative = X` includes the descendants of X and matches an issue once, whether it matches through the project, through an attached label or both. The query language has `initiative:"Q3 Goals"`.
- **Column and chip:** an `Initiatives` display property (off by default): the first initiative and `+N`, hover lists all the viewer may read; computed for the visible page only (one lookup per page).
- **Group by Initiative:** after the first release only if the owner asks (an issue in two initiatives would appear in both groups; not proposed now).
- **See issues** on an initiative page opens the issue list with this chip applied; the **Label** slice and the **Initiative** slice of the insights panel (section 6) use the same predicate.
- **Not created:** labels named after an initiative or a project (they would go stale on rename and duplicate the link data).

## 7. Saved-view menus and details panel

Observed Linear (custom view page): breadcrumb `<team> > <view name>` with a favorite star and a `...` **Issue view options** menu: **Edit...**, **Duplicate...**, **Owner** (member picker), **Move to** (scope: Personal, Workspace, each team), **Subscribe** (view subscription, F07), **Configure custom view Slack notifications...** (F20, entitlement `chat_integrations`), **Copy link**, **Export issues as CSV**, **Delete**. The right-hand **view details** panel has the icon chooser, name, favorite toggle, description, Visibility, Owner, tabs (Assignees, Labels, Projects, Teams) with counts, and its own shorter `...` menu: **Edit...**, **Copy link**, **Export issues as CSV**, **Delete**.
Draqen mapping (F07):
| Item | Atom | API | New? |
|---|---|---|---|
| Edit | `view.edit` | `PATCH /v1/views/{id}` | exists |
| Duplicate | `view.create` (personal copy), `view.create.shared` for a shared copy | `POST /v1/views/{id}/duplicate {name?, scope?}` (name gets `(copy)`, RULE-26 suffix rule) | **new** (unit F07-U32; F07 row action "duplicate" in `ViewRow` already exists in the UI list without an endpoint) |
| Owner | `view.edit` + (current owner or `view.create.shared`) | `PUT /v1/views/{id}/owner {user_id}` (new owner must be able to read the view's scope; owner changes never grant extra visibility, RULE-36) | **new** (F07-U32) |
| Move to | `view.create.shared` for team or workspace, personal needs `view.create` | `POST /v1/views/{id}/move {scope, team_id?}` (RULE-36 demotion rules, name uniqueness 409 `view.name_taken`) | **new** (F07-U32) |
| Subscribe | `view.subscribe` | existing subscription endpoints (F07) | exists |
| Slack notifications | `integration.slack.manage` (F20) | F20 | exists, UI link only |
| Copy link | `view.read` | client | exists |
| Export issues as CSV | `export.view` (existing: export a list or saved view respecting viewer permissions) | `GET /v1/views/{id}/export.csv` (viewer's predicate, 50,000 rows, streams; or the existing export job of F21 when over the cap) | **new** (F07-U32; reuses F21 CSV writer) |
| Delete | `view.delete` | `DELETE /v1/views/{id}` | exists |
| Pin | `view.pin` | `PUT /v1/views/{id}/pins` | exists |
Unit F07-U33 builds the two menus and the details panel from one `viewActions` registry (same rule as issue actions). A menu entry is omitted without its atom (visibility rule).

## 8. Test plan

Per surface: unit tests of the registry placement; e2e for the favorites folders (create, drag in, keyboard move, remove folder keeps items, 200 and 50 limits), drafts page (resume, delete, count badge), inbox badge settings, tab strip (pinned view tabs, overflow, context menu), group header and `+` (prefill value, permission omission), display options v1.2 (URL and override round trip, Go and TS resolve parity), insights (after: viewer predicate equals list counts on a restricted fixture, limits, cache, CSV and image export). Mock rows: `docs/review/ui-design/MOCK-TODO.md` M-MENU-13 to M-MENU-22.
