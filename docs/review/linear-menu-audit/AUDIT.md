# Linear issue-list context menu and surrounding UI: plan / mock / API audit

Date: 2026-12-02. Read-only audit; nothing else was edited.
Scope: `docs/`, `draqen-mock-ui/src`, `draqen-api/contract`.

## 0. Headline findings

1. **No mock context menu exists for issue rows.** `ContextMenu` is in the ui-kit (`ui-kit/Menu/index.jsx`). Its only consumer is the Reviews group header (`pages/reviews/ReviewGroup.jsx`, "Pin to bottom"). Issue rows (`pages/team-issues/IssueRowConnected.jsx`, `ui-kit/IssueRow`) have no `onContextMenu`, no hover "More" button and no menu. The nearest things are inline pickers (status, priority, assignee), the multi-select `BulkBar`, swipe actions, and the issue-detail "Issue actions" menu. That menu has only Assign to me, Copy link and Delete (`pages/issue-detail/page.jsx:65`).
2. **The plan is good for about half the menu.** `docs/features/F08` section 9.8.3 and 9.9 define `IssueContextMenu` and the action registry. The menu lists Status, Assignee, Priority, Labels, Project, Cycle, Estimate, Due date, Open in peek, Open full page, Open in new tab, Create sub-issue, Set parent, Add relation, Copy link, Copy key, Copy branch name, Copy title, Subscribe, Favorite, Move to team, Archive and Delete. `docs/ui/issue-list.md` row 37 repeats it in one line.
   **Not planned anywhere in docs:**
   - Make a copy (clone issue).
   - Convert to (issue to project or sub-issue).
   - Mark as (as a menu; the API exists).
   - More properties.
   - Open in desktop app.
   - Due-date presets, natural-language entry ("24h, 7 days, Feb 9") and "End of next cycle".
   - Copy as markdown, and Copy ID as a separate action.
   - Per-issue Remind me in the issue UI (the API exists).
3. **All `draqen-api/contract/*.yaml` fragments are 5-line placeholders** (`paths: {}`), except `common.yaml` and `platform.yaml`. "API" below therefore means the OpenAPI blocks in the feature docs (F04, F05, F08, F09, F17, F20), which are the source for the paste. Nothing is in `contract/` yet. See `contract/PASTE-LOG.md`.
4. **The mock keymap (`keymap/shortcuts.js`) binds only a small slice of the issue shortcuts.** In the list/issue scope it has `s`, `a`, `i`, `p`, `l`, `mod+delete`, `mod+i` and the selection keys. `shift+p/e/d/c/s/w/m/u/f`, `h` (issue scope) and `mod+shift+.` are **not** in `shortcuts.js`. Only `issue.status`, `issue.priority`, `issue.assign`, `issue.assignMe` and `list.*` have `useAction` handlers in `team-issues/page.jsx`. `issue.labels` and `issue.delete` are bound but have no handler there.
5. **Linear's key vs Draqen's key differ in 3 places.** All three are documented in `08`.
   - Favorite: Linear `Alt+F`; Draqen `Shift+F` (Alt+F opens the browser menu; `08` line 350).
   - Remind me: Linear `Shift+H` in the screenshot; Draqen `H` (`08` line 63). Draqen `H` is listed as "Snooze / remind", scope issue, inbox and triage.
   - Delete: Linear `Cmd+Backspace`; Draqen `Mod+Delete`. On a Mac keyboard, "Delete" is the Backspace key, but `event.key` is `Backspace`. The binding must match `Backspace`, or both. The mock uses the string `mod+delete`; check `eventKey.js`.

## 1. Context menu rows

Legend. Mock "inline": reachable only through the row's inline picker or the `s/a/p/i` shortcut. "n/a" means not applicable.

| # | Item (shortcut) | Plan (doc + section) | Mock coverage | API (endpoint / event / permission) | Keyboard shortcut defined? / conflicts | Gap | Note |
|---|---|---|---|---|---|---|---|
| 1 | Status (`S`) submenu | F08 9.8.3 "Status (submenu with category groups)", 9.8.1, 9.9; `ui/issue-list.md` row 37 | `team-issues/IssueRowConnected.jsx` StatusPicker (inline); `s` opens it via `useAction('issue.status')`. No context menu. | `PATCH /v1/issues/{ref}` `status_id`, perm `issue.transition`; `422 gate_failed` then GatePrompt. Bulk: `POST /v1/issues/batch-update`. Event `issue.updated`, `issue.status_changed`. (F04 4.x, F08 section 4) | Yes `08` "S" (source M, "verify"); mock `s` (scope `issue`). No conflict. `G S` (settings) is a different chord. | mock | The submenu with category groups is not shown anywhere as a menu. |
| 2 | Priority (`P`) submenu | F08 9.8.3 | Inline PriorityPicker; `p` bound. No menu. | `PATCH /v1/issues/{ref}` `priority`; perm `field.priority.edit` + `issue.update`. | Yes (`08` V; mock). No conflict. | mock | |
| 3 | Assignee (`A`) submenu | F08 9.8.3; F04 assignees table | Inline AssigneePicker; `a` and `i` bound. No menu. | `PUT /v1/issues/{ref}/assignees`, `POST /v1/issues/{ref}/assignees/me`; perms `field.assignees.edit`, `issue.assign.self`. | Yes `A`, `I`. `I` is also `queue.claim` (disjoint scope `queue`). | mock | Draqen is multi-assignee with a primary; the menu must show that. |
| 4 | Due date (`Shift+D`), hint "Try: 24h, 7 days, Feb 9", Custom..., Tomorrow, End of this week, In one week, End of next cycle | Generic only: F08 9.8.1 lists "due" in inline pickers and 9.8.3 lists "Due date". **NONE** for presets, NL date input, "End of next cycle". `DatePicker` kit exists (design-system). | `ui-kit/IssueProperties` (DatePicker, sidebar) and the row due chip (`ui-kit/IssueRow`, MM-DD only). No menu, no presets, no NL parsing. | `PATCH /v1/issues/{ref}` `due_date` (F04 4.3 table), perm `field.due_date.edit`. A "next cycle end" preset needs `GET /v1/teams/{id}/cycles` (F11), so it is derivable; no dedicated atom. Smart-date parsing is client-only (F07 has relative-date filter parsing, not for pickers). | `Shift+D` in `08` (V) and F08 9.9. **Not in mock `shortcuts.js`.** | plan, mock, shortcut | Needs a plan addition: preset list, NL parse rules, locale/timezone ("End of this week" depends on `first day of week` pref, see `research/linear-settings-observed.md` General). |
| 5 | Labels (`L`) | F08 9.8.3 (Labels, tri-state add/remove for bulk 9.8.6) | `l` bound (`issue.labels`) but **no handler** in `team-issues/page.jsx`; label chips shown in rows; label pickers only in the sidebar `IssueProperties` and BulkBar lacks labels. | `PATCH /v1/issues/{ref}` `add_label_ids[]` / `remove_label_ids[]`; perm `field.labels.edit`; batch `changes`. | `L` in `08` and mock. No conflict (`Mod+Shift+Space L` is link, editor scope). | mock | |
| 6 | Project (`Shift+P`) | F08 9.8.3 | Row project chip is not rendered in `IssueRow` (labels and due only); picker in `IssueProperties`. No menu. | `PATCH` `project_id`; perm `field.project.edit`; event `issue.updated`. | `Shift+P` in `08` (V). **Not in mock.** Chord `G Shift+P` (Usage) is different sequence. `RESERVED` lists `mod+shift+p` (Firefox private window) but not `shift+p`. | mock, shortcut | |
| 7 | Estimate (`Shift+E`) | F08 9.8.3, `08` table. F04 has `estimate_points` (+ `estimates_scale: points`). **NONE** for per-team estimate scale UI (Linear exact/fibonacci/T-shirt) | Seed field `estimate` exists (`data/seeds/admin-config.js:29`); sidebar `IssueProperties` shows it. No menu. | `PATCH` `estimate_points`; perm `field.estimate.edit`. | `Shift+E` in `08`. **Not in mock.** | mock, plan (scale options) | |
| 8 | Cycle (`Shift+C`) | F08 9.8.3; F11 cycles | `IssueProperties` has `cycleId`; row cycle chip absent. | `PATCH` `cycle_id`; perm `field.cycle.edit` / `cycle.assign` (F11). Gate "cycle full" applies. | `Shift+C` in `08` (M). **Not in mock.** | mock | |
| 9 | More properties (submenu) | **NONE** (Linear shows hidden/custom properties: parent, start date, issue type, security level, custom fields) | **NONE** | Per-field PATCH exists for custom fields (`custom.<key>`, F06b); `GET /v1/issues/{ref}/capabilities` (F05) says which fields are editable. Nothing "enumerate editable fields for a menu" beyond that. | none | plan, mock | Fits the F08 action registry (`group: 'properties'`); needs the field-config list from F06b. |
| 10 | Create related (sub-issue, related, blocks, blocked by, duplicate) | Partial: F08 9.8.3 "Create sub-issue (`Shift+O`)", "Add relation" (picks an existing issue). F04 4.2 `sub_issues[]`, `POST /v1/issues` with `parent_id`. **NONE** for "create a new issue pre-linked as blocks/blocked-by/related". | Issue detail has `SubIssues.jsx` (+ `Hierarchy.jsx`). No menu or related-create. | `POST /v1/issues` with `parent_id` (sub-issue). For relations: create issue, then `POST /v1/issues/{ref}/relations {type, other_issue}` (types: blocks, blocked_by, relates, duplicate; perm `issue.relation.manage`). Two calls; no atomic "create with relation". | `Shift+O` sub-issue (08, Draqen). **Conflict:** mock binds `shift+o` globally to `review.openProvider` (`shortcuts.js`); `08` line 256 has it for reviews list only. Disjoint scopes in docs, but the mock's `global` scope would swallow it. | api (atomic), mock, plan | `create-with-relation` could be a F04 `relations[]` input on create. F04 4.2 shows `relations[]` in the issue output only. |
| 11 | Mark as (duplicate, blocking, blocked by, related) | Relations: F05 relations UI (`ui/issue-detail.md` row 36, 89); F04 4.4 relation table; F09 duplicate flow. **NONE** for a context-menu entry. | Triage `DuplicateDialog.jsx` only. | `POST /v1/issues/{id}/relations`; `POST /v1/issues/{id}/mark-duplicate` (F05) or `POST /v1/issues/{ref}/duplicate-of` (F04 table). **Two endpoints for one action (F04 vs F05 naming differs): needs a contract decision.** Perm `issue.relation.manage`. Events `issue_relation.created`, `issue.duplicate_marked`. | none (triage `3` = duplicate, triage scope only) | plan (menu), api (dedupe naming), mock | |
| 12 | Copy (ID, URL, title, git branch name, as markdown) | F08 9.8.3: Copy link, Copy key, Copy branch name, Copy title as `KEY title`. `ui/issue-list.md` row 37. **NONE** for "as markdown" and Copy ID (uuid vs key). | Issue detail "Copy link" only. | Copy link, key, title: client only, perm `issue.read`. Branch: `GET /v1/issues/{id}/git/branch-name` (F20), perm `issue.git_link.read`; it also works offline from the client function. | `Mod+Shift+.` copy branch name (`08` line 184, scope issue; macOS file dialog "show hidden" conflict noted, unverified). **Not in mock.** Linear also has `Mod+.` etc.; not adopted. | plan (markdown, ID), mock, shortcut | Copy-branch setting "move issue to first started status on branch copy" appears in `research/linear-settings-observed.md` line 37; no plan. |
| 13 | Convert to (project / sub-issue / ticket) | Only checklist item to sub-issue (F05 `/v1/checklist-items/{id}/convert`, `issue.created` + `checklist_item.converted`). Parent change: F04 `PATCH parent_id` (Set parent `Shift+U`). **NONE** for issue to project, project to issue, issue to ticket (support). F29 mentions "convert draft PR", unrelated. | **NONE** | Sub-issue: `PATCH /v1/issues/{ref}` `parent_id` (covered). Issue to project: **MISSING** (no endpoint in F10). Issue to ticket: F16 service desk has issue types; `issue_type_id` + `status_mapping` change in PATCH (F04 4.3) is the nearest. | none | plan, api (project), mock | Owner decision needed: is convert-to-project in scope (`D-` item). |
| 14 | Make a copy... | **NONE** (no clone-issue anywhere; `clone` exists only for roles, workflows) | **NONE** | **MISSING** (`POST /v1/issues/{ref}/clone` or create from `copy_from`); would need `issue.create` + `issue.read`, options copy sub-issues / attachments / comments. | none | plan, mock, api, shortcut | New feature. Closest: `Alt+C` "Create from template". |
| 15 | Move (team / project) | Team: F04 4.3 `POST /v1/issues/{ref}/move`, F08 9.8.3 "Move to team" (`Shift+M`), event `issue.moved`, perm `issue.move_team`. Project: covered by Project (row 6). | **NONE** (no move UI in list; issue detail has none either) | Covered: `POST /v1/issues/{ref}/move` and batch `move`. Project: `PATCH project_id`. | `Shift+M` in `08` (Draqen). **Not in mock.** `RESERVED` has `mod+shift+m`; `M` (merge dialog, support scope) is disjoint. | mock | |
| 16 | Open in (desktop app, new tab, side peek) | F08 9.8.3: Open in peek (`Enter`), Open full page (`Mod+Shift+Enter`), Open in new tab. F08 9.8.7 peek. Desktop app: only a hidden "Download apps" in `ui/shell.md` line 39; **NONE** for an "Open in desktop app" menu item (Draqen is a web component embedded in a host). | Peek: `team-issues/PeekIssue.jsx`, `list.peek` (Space). Full page: `list.open` (Enter opens full page in the mock, differs from plan where Enter = peek). No new-tab item. | n/a (client routing; deep link `?peek=`). No API. | `Enter`, `Mod+Shift+Enter`, `Space` in `08`. Mock `enter` = open full page; plan `Enter` = peek. | plan (desktop), mock (menu, Enter behaviour) | Mock/plan divergence on Enter. Suggest dropping "desktop app" or marking it "not planned". |
| 17 | Favorite (`Alt+F`) | F09 favorites (RULE-24, max 200), `ui/shell.md` row 25, `08` (`Shift+F`, `Alt+F` replaced). F08 9.8.3 "Favorite (`Shift+F`)". | Sidebar favorites = pinned nav items (`shell/Sidebar.jsx` `pins`), not per-issue favorites. No row action; no `Shift+F`. | `POST /v1/me/favorites {target_type: issue, target_id}`, `DELETE /v1/me/favorites/{id}`, `POST .../move`; perm `me.favorites.manage`. | `Shift+F` in `08` (replaces Linear `Alt+F`). **Not in mock.** `G F` (fullscreen) different. Mock `RESERVED` lists `alt+f`. | mock, shortcut (screenshot shows `Alt+F`, intentional deviation) | See folders in section 2. |
| 18 | Subscribe (`Shift+S`) | F05 subscribers (sidebar), F08 9.8.3, F17 inbox `Shift+S` = unsubscribe | **NONE** in list; no subscribe in issue-detail menu either. | `PUT /v1/issues/{ref}/subscribers/me`, `DELETE`; perm `issue.subscribe` (F04, F05). Event `issue.subscribed`. | `Shift+S` in `08` (V); inbox scope reuses it (disjoint scopes). **Not in mock.** | mock, shortcut | |
| 19 | Remind me (`Shift+H`) with presets | API only: F17 `PUT/DELETE /v1/issues/{id}/reminder`, `GET /v1/me/reminders` (one pending reminder per user and issue, `remind_at`, `note`), perm `me.favorites.manage` (odd atom name for reminders; flag it), events `reminder.*`. UI plan: `08` "H = Snooze / remind" (V), triage snooze `H`. **NONE** for an issue-row Remind me menu with presets. | `ui-kit/SnoozeMenu` (presets) used by Reviews and inbox; not on issue rows. Triage page has snooze. | Reminder endpoints exist (see plan). | **Defined as `H`, not `Shift+H`.** `H` in issue scope vs `H` snooze in inbox/triage (disjoint). Mock: no `h` binding. | plan (row UI), mock, shortcut (decide Shift+H vs H) | The reminder atom `me.favorites.manage` should probably be its own atom. |
| 20 | Delete (`Cmd+Backspace`) | F08 9.8.3 + RULE-20 (Archive vs Delete by permission), 9.8.6 bulk; `ui/issue-list.md` | Detail menu "Delete" (`remove(id)`), BulkBar delete. Row: none. `mod+delete` bound, no list handler (`issue.delete` has no `useAction`). | `DELETE /v1/issues/{ref}?children=detach|cascade&purge=false`; `POST .../archive`; batch `delete`; perm `issue.delete`, `issue.archive`. Undo: `POST /v1/issues/undo`. Events `issue.deleted`, `issue.archived`. | `Mod+Delete` (`08` V). Backspace key name mismatch (see 0.5). Inbox `Backspace` = delete notification (inbox scope). | mock, shortcut (key name) | |

### Menu summary: item counts
- 20 menu entries audited (items 1 to 20 above). The task list had 24 text items because Status, Priority, Assignee, Labels, Project, Estimate, Cycle and Due date are 8 separate entries (rows 1 to 8).

## 2. Surrounding UI (same screenshot)

| Item | Plan | Mock | API | Shortcut | Gap | Note |
|---|---|---|---|---|---|---|
| Sidebar Inbox with unread count | `ui/shell.md` 24, `ui/inbox.md`, F17 | `shell/Sidebar.jsx` (`itemProps` badge only wired for `reviews`); `TopBar.jsx` bell with `unread`. Inbox item is `locked: true` in `navModel.js`; badge is not set on it | `GET /v1/notifications/counts` (F17) | `G I` | mock (sidebar badge on Inbox) | The bell exists (row "notifications bell" below). |
| Reviews | F29, `ui/reviews.md` | `pages/reviews`, sidebar item with badge | F29 section 4 endpoints | `G Shift+R` in mock; `08` has `G R` = Roadmap. Check F29 doc | none | `g shift+r` is in the mock only; confirm it is in `08`. |
| Documents | F12, `ui/knowledge-docs.md` | route `docs` | F12 | `G E` | none for plan; sidebar item not seen in `navModel` workspace list I read (docs is a page) | verify sidebar placement |
| My issues | F09, `ui/views-search-home.md` | `pages/my-issues` | `GET /v1/me/issues`, `/counts`, `/state` | `G M` | none | |
| Pulse | F17-U46/U47 "after first release" (`F17` line 29, 1250) | **NONE** | **MISSING** (units named, endpoints not in a contract) | none | mock (deferred, intentional) | Settings nav lists "Pulse (after first release)" |
| Agent (sidebar entry) | `08` `G J` "Open Draqen agent chat (later)", `07-linear-deep-dive` mention, `ui/shell.md` (AI & agents after first release) | **NONE** | **MISSING** (no agent chat endpoint) | `G J` | plan (sidebar entry itself), mock, api | Deferred. |
| Drafts | Create-draft only: F04 tables `issue_drafts` (issues) and F16 composer drafts; **NONE** for a Drafts sidebar page | `shell/create/drafts.js` (create dialog drafts), no Drafts page | **MISSING** (no `GET /v1/issues/drafts` listing found; `issue_drafts` table exists in F04) | none | plan (UI), mock (page), api (list endpoints) | |
| Workspace: Members | F02, `ui/admin-access.md` | `pages/admin-members` (admin area, not sidebar workspace group) | F02 `/v1/members` | none | none (placement differs from Linear) | |
| Workspace: Customers | F14 | `pages/customers`, sidebar `customers` | F14 | `G U` | none | |
| Workspace: Initiatives | F10, ADR-015 | `pages/initiatives`, sidebar item (flagged by `initiatives`) | F10 | none (no `G` chord) | none | Dec 2 2026: the hierarchy (multiple parents) is specified in `ui/planning.md` 4a.4; the mock row is in `review/ui-design/MOCK-TODO.md` (M-INIT-1) |
| Workspace: Projects | F10 | `pages/projects` | F10 | `G P` | none | |
| Workspace: Teams | F03, `ui/admin-teams.md` | `pages/admin-teams`; team tree in sidebar | F03 | none | none | |
| Workspace: Views | F07 | `pages/views`, `view-detail` | `/v1/views` | `G V` | none | |
| Workspace: More | `ui/shell.md` "Customize" | Sidebar "Customize" and per-item hide/pin (`onHide`, `onPin`) | `GET/PUT /v1/me/shell-layout` (F09) | none | none (different shape: no "More" fold) | |
| Favorites with folders and nested items | F09 RULE-24 and `FavoriteCreate.target_type` enum; `ui/shell.md` 25 | Favorites = flat pinned list (`Sidebar.jsx` `pins`). No folders. | `/v1/me/favorites` (flat, ordered via `move` after/before). **No folder or parent field in `FavoriteCreate`/`FavoriteMove`.** | `Shift+F` | plan, api (folder), mock | Linear favorites folders and nesting are not planned. |
| Top tab strip of saved/custom views | F07 `saved_view_pins`; F08 `GET /v1/teams/{team_key}/issue-tabs`; `ui/issue-list.md` row 6 (tabs Active, Backlog, Triage, Board, Cycles, Projects, Views, Queue) | `view-detail/ViewActions.jsx` has a "Pin view" menu; issue list tabs in `team-issues/page.jsx` are the built-in ones. Custom pinned view tabs appear to be absent. | `issue-tabs` (resolves pins); pin endpoints in F07 | `G A/B/C/V` chords | mock | |
| Grouped list: group header with count and "+" | F08 9.8.8 ("`+` in headers does the same" as quick add), 9.3 grouping; RULE-28 | `GroupHeaderRow` (title, count, collapse) in `IssueListView.jsx`; QuickCreate exists (`QuickCreate.jsx`); no "+" button on the header found | create via `POST /v1/issues` | `C` (quick add in focused group) | mock ("+" on header) | |
| Row: priority icon, ID, status icon, title | F08 / `ui/issue-list.md` row 22 | `IssueRow` | n/a | n/a | none | |
| Row: labels chips | same | `IssueRow` (2 chips) | n/a | n/a | none | |
| Row: project / cycle chip | `ui/issue-list.md` row 22 ("project/cycle/milestone chips") | **NONE in `IssueRow`** (only labels, due) | n/a | n/a | mock | |
| Row: due date | same | `IssueRow` shows `MM-DD` | n/a | n/a | none | |
| Row: assignee avatar | same | `IssueRow` | n/a | n/a | none | |
| Row: created date | **NONE** in `ui/issue-list.md` row list (updated is shown: `updated={ago(...)}`) | updated only (`IssueRowConnected.jsx`) | n/a | n/a | plan, mock | Display options "show created" is part of F08 display schema? Not found. |
| Multi-select checkbox | F08 9.8.6 (selection, `X`, Shift+click) | `useSelection.js`, `ui-kit/Checkbox`; select via `x` and row `onSelect`; BulkBar | batch-update | `X`, `Shift+X`, `Mod+A` | none | |
| View insights side panel (title, description, Owner, tabs Assignees / Labels / Priority / Projects with counts) | **NONE** (F07 views have owner and description; `insights` appears only for KB feedback and dashboards; Linear insights panel is not planned) | **NONE** | Closest: `POST /v1/issue-views/counts` (F08) and dashboards (F23, `group-by` queries). **MISSING** as view-scoped breakdown endpoint. | none | plan, mock, api | `Mod+I` today toggles peek/properties sidebar (conflict if insights gets `Mod+I`). |
| View toolbar: filter, display options, insights toggle, side-panel toggle | `ui/shell.md` line 31 (filter `F`, display `Shift+V`, layout `Mod+B`); `08` `Mod+I` details sidebar | `ListToolbar.jsx` (filter, display, layout); no insights toggle; peek acts as side panel | n/a | `F`, `Shift+V`, `Mod+B`, `Mod+I` | plan + mock (insights toggle) | |
| "New issue" button | F26 shell, `create.new_issue` | `Sidebar.jsx:59` primary "New issue" with `C` kbd; `CreateIssueDialog` | `POST /v1/issues` | `C` | none | |
| Notifications bell | `ui/shell.md` line 31 (unread count, opens inbox panel) | `shell/TopBar.jsx:33` (bell, navigates to `/inbox`) | `GET /v1/notifications/counts` | `G I` | none (plan says "opens inbox panel", mock navigates) | |

## 3. NONE counts

Counted over the 20 menu rows in section 1. "NONE" means the cell says NONE or MISSING, or the item is not covered at all. Partial coverage is not counted.

| Column | NONE / MISSING count | Rows |
|---|---|---|
| Plan | 5 | 9 More properties, 13 Convert to, 14 Make a copy, 11 Mark as (menu entry only), 19 Remind me (row UI only) |
| Plan, partial (a sub-part is missing) | 5 | 4 Due-date presets/NL, 7 estimate scale, 10 Create related (pre-linked create), 12 Copy as markdown/ID, 16 desktop app |
| Mock (no context menu at all) | 20 of 20 | every row has no menu; 14 have no direct key binding either; 5 have an inline picker instead (rows 1, 2, 3 full; 5, 8 sidebar only) |
| Mock, beyond the menu | 5 | 9, 11 (except triage dialog), 13, 14, 18 |
| API | 3 MISSING + 3 partial | MISSING: 14 Make a copy; 13 Convert to project; 10 atomic create-with-relation. Partial/naming: 11 (`duplicate-of` vs `mark-duplicate` duplicated across F04/F05), 19 (wrong atom `me.favorites.manage`), 9 More properties (no listing) |
| Shortcut defined in docs | 4 of 20 have no defined key | 9, 11, 13 (not by design, Linear has none either), 14 |
| Shortcut defined in mock `shortcuts.js` | only 6 of 14 keyed items | present: S, A (+I), P, L, `Mod+Delete`; missing: `Shift+D/P/E/C/S/M/U/F/O`, `H`, `Mod+Shift+.` |

Plus, from section 2: 6 surrounding items have no plan or no mock (Pulse and Agent deferred, Drafts page, Favorites folders, view insights, project/cycle/created chips, "+" on group header, pinned-view tabs).

## 4. Other mock context menus and row actions not in the screenshot

| Place | Action | File |
|---|---|---|
| Reviews group header | right-click: Pin to bottom / Unpin (the only real `ContextMenu`) | `pages/reviews/ReviewGroup.jsx` |
| Reviews row | `H` snooze menu (SnoozeMenu presets), `Shift+O` open in provider | `ui-kit/SnoozeMenu`, `keymap/shortcuts.js` |
| Issue list row | swipe start "Assign me", swipe end "Done" (touch) | `team-issues/IssueRowConnected.jsx` |
| Issue list | BulkBar: status, priority, assignee pickers, Delete, Cancel (no labels, project, cycle, move, archive though F08 9.8.6 lists them) | `team-issues/BulkBar.jsx` |
| Issue list toolbar | Display menu (`Menu` in `ListToolbar.jsx`), filter pane | `ListToolbar.jsx` |
| Issue detail | "Issue actions": Assign to me (`I`), Copy link, Delete | `pages/issue-detail/page.jsx:65` |
| Issue detail | Toggle details (`Mod+I`), sub-issues, PR links ("branch"), worklog tab | `SubIssues.jsx`, `PrLinks.jsx` |
| Triage | accept / decline / duplicate dialogs (`DuplicateDialog.jsx`, `TriageDialogs.jsx`) | `pages/triage` |
| Inbox | snooze menu, toolbar | `pages/inbox/InboxToolbar.jsx` |
| Support ticket | Actions menu (merge etc.) | `support-workspace/TicketHeader.jsx` |
| View detail | Pin view menu; share dialog | `view-detail/ViewActions.jsx` |
| Dashboard | Dashboard actions menu | `dashboard-detail/DashboardActions.jsx` |
| Home | Add widget menu | `pages/home/page.jsx` |
| Roadmap | Export menu | `pages/roadmap/Toolbar.jsx` |
| Admin members and fields | row action menus | `admin-members/columns.jsx`, `admin-fields/FieldMatrix.jsx` |
| Sidebar | customize mode: hide / pin items, reset | `shell/Sidebar.jsx` |
| Command menu | `Mod+K`: favorites and entities (`shell/CommandMenu.jsx`, `prefixSearch.js`); no issue actions on a focused row (F08 9.9 promises them) | `shell/CommandMenu.jsx` |

## 5. Shortcut conflicts and mismatches

| # | Finding | Where | Severity |
|---|---|---|---|
| 1 | `Shift+O`: issue scope = Create sub-issue(s) (`08` line 60); mock binds `shift+o` in **global** scope as `review.openProvider` (`keymap/shortcuts.js`), while `08` line 256 scopes it to reviews list / PR page. In the mock it shadows the sub-issue action everywhere. Confirmed in `docs/review/keyboard-manual-check.md`. | `08` vs `shortcuts.js` | High |
| 2 | Remind me: screenshot `Shift+H`; Draqen `H` (issue and inbox and triage). `H` on a focused issue row conflicts with nothing in the list scope, but one shortcut used for inbox snooze and issue reminder is OK only because scopes are disjoint. Decide whether to match Linear (`Shift+H`). | `08` line 63 | Medium |
| 3 | Favorite: screenshot `Alt+F`; Draqen `Shift+F` (browser menu on Win/Linux). Intentional (`08` line 350). | `08` | Info |
| 4 | Delete: `Mod+Delete` vs Linear `Cmd+Backspace`. Verify `keymap/eventKey.js` maps Backspace. Inbox `Backspace` = delete notification. | `08`, `shortcuts.js` | Medium |
| 5 | `Shift+S` subscribe (issue) vs inbox unsubscribe (`08` F17 row) vs `Shift+S` in `RESERVED` is only `mod+shift+s`. Disjoint scopes; OK. | `08` | Low |
| 6 | `Shift+F` favorite vs `G F` fullscreen vs `F` filter. Different sequences; OK. | `08` | Low |
| 7 | `Shift+P` project vs `G Shift+P` usage; and `RESERVED` has `mod+shift+p`. OK. | `08` | Low |
| 8 | `Mod+I`: toggles peek/details sidebar (F08). Adding a view-insights toggle would need a different key. `RESERVED` lists `mod+i` as Firefox page info (accepted, Linear-shipped). | `08` | Low |
| 9 | `Enter` on a list row: plan = open peek (F08 9.9), mock = `list.open` goes to full page. | `team-issues/page.jsx:53` vs F08 | Medium |
| 10 | `Mod+Shift+Enter`: list = open full page; composer send+resolve; rule publish; create modal "create and keep going". Disjoint scopes; OK, but the mock's `rule.publish` and `composer.sendResolve` are both bound. | `shortcuts.js` | Low |
| 11 | `T`: list swimlane collapse (`08`) vs mock `rule.test` (rule-editor scope). Disjoint. | `shortcuts.js` | Low |
| 12 | `I`: assign to me (issue) vs `queue.claim` (queue). Disjoint. `N` queue claim vs KB new article. Disjoint. | `shortcuts.js` | Low |
| 13 | `E`: Home edit mode vs edit KB article. Disjoint. `U`: inbox read/unread vs queue customer panel vs `Shift+U` set parent. Disjoint. | `08` | Low |
| 14 | `Alt+C` create from template: `RESERVED` marks `alt+c` as menu mnemonic, flagged `linear: true` (kept). | `shortcuts.js` | Low |
| 15 | Mock `shortcuts.js` lists no binding for 11 issue actions defined in `08` (Shift+D, P, E, C, S, W, M, U, F, H, Mod+Shift+.). The shortcut preferences page therefore cannot show or rebind them. | `shortcuts.js` | Medium |
| 16 | `G Shift+R` Reviews in the mock; `08` navigation table has `G R` = Roadmap and does not list `G Shift+R` in the part read. Verify it is in `08` / F29. | `shortcuts.js` | Low |

## 6. Top gaps (priority order)

1. **Build the mock `IssueContextMenu`** (right-click, `Shift+F10`, hover "More") from F08 9.8.3 using `ui-kit/Menu` `ContextMenu` with submenus, plus an `issueActions` registry feeding the command menu. Today there is none.
2. **Add the missing issue-action bindings** to `keymap/shortcuts.js` (`shift+d/p/e/c/s/w/m/u/f/o`, `h`, `mod+shift+.`) and handlers. Fix the `Shift+O` global clash.
3. **Plan decisions for features that exist only in Linear:** Make a copy, Convert to (project / ticket), More properties, Copy as markdown / Copy ID, due-date presets and natural-language entry, Create related, Mark as (menu).
4. **API gaps:** clone issue, convert to project, atomic create-with-relation; unify `mark-duplicate` (F05) vs `duplicate-of` (F04); give reminders their own permission atom; no draft-listing endpoint; no view-scoped insights endpoint; no favorite folders. Also: no OpenAPI is pasted into `draqen-api/contract/*.yaml`, so nothing is machine-checkable yet.
5. **Surrounding UI:** view insights panel, pinned-view tab strip, group header "+", project/cycle chips and created date in `IssueRow`, Inbox unread badge in the sidebar, favorites with folders, Drafts page. Pulse and Agent are deliberately deferred.
