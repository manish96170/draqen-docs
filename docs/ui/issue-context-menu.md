# UI: Issue context menu and issue actions (authoritative menu spec)

Status: **PROPOSAL awaiting owner** (batch 33, Dec 2 2026), except where a row cites an owner decision. Provenance: `review/linear-menu-audit/AUDIT.md` (gap audit of the plan, the mock and the API) and `review/linear-menu-audit/LINEAR-OBSERVED.md` (sanitised observation of Linear's real menus, Dec 2 2026; menu structure only, no workspace data). **Linear names win in user-facing text** (glossary "Names: Linear first"). Related: `ui/issue-list.md` (page), `ui/issue-list-surfaces.md` (sidebar, tabs, chips, group header, bulk bar, insights, display options, view menus), `ui/issue-detail.md`, `08-keyboard-shortcuts.md`, `features/F08-list-board-layouts.md` 9.8.3 and 9.9, ADR-015 (hierarchy).

This file supersedes the one-line context menu entry of `ui/issue-list.md` section 4 and the item list of F08 9.8.3. F08 keeps the component and registry mechanics; this file owns **what is in the menu and how every item behaves end to end** (UI, API, permission, flag, bulk, shortcut).

Evidence caveat: Linear's menu depends on layout, team settings (for example no Estimate item when estimates are off) and the clicked row (Move up hides at the top of a group). Nothing here claims Linear behaviour beyond what the observation file records; every Draqen behaviour below is a proposal unless it cites an existing doc or decision.

## 1. Principles

1. **One registry feeds every surface** (F08 9.9, `actions/registry.ts`). Each action is defined once: `{id, labelKey, icon, shortcut, group, menu: [placements], can(ctx): Availability, run(ctx), bulk: 'none'|'same'|'tri-state'|'per-item', sub?: SubmenuSpec}`. The row context menu, hover More, board card menu, peek header menu, detail page `Issue options` menu, `Mod+K` command menu (single issue and selection scope), bulk bar `Actions` menu and the keymap are generated from it. A surface never defines an action itself. A test fails when a surface lists an action id that the registry does not have, or when two registry entries share a shortcut in overlapping scopes (unit F08-U44).
2. **Omit, do not placeholder.** `can()` returns `visible`, `hidden` or `disabled(reason)`. An action the actor can never use in this context (no atom, entitlement off, feature flag off, not applicable to the issue type) is **omitted**. An action that is normally available but blocked right now (for example Subscribe on an archived issue, Move to team while a gate needs fields) is **shown disabled with a reason tooltip** only when the user could fix the cause; otherwise omitted. No "upgrade" placeholders in the menu (plan upsell lives in settings). The server decides; the client uses the effective permission map (`GET /v1/me/permissions`) and the issue `capabilities` (F05) only to hide.
3. **Same names as Linear** for items, groups and submenu headings (list in section 3). Draqen-only items (Archive, Set parent, Move to team) keep their Draqen names.
4. **Selection aware.** A right-click on a row that is part of the selection acts on the whole selection and shows the shorter bulk menu (section 5). A right-click on an unselected row acts on that row only and does not change the selection (Linear observed: same).
5. **Optimistic and undoable.** Property changes use `listMutations.setField` (F08 9.8.1); delete, move, convert and clone give an Undo toast (sections 4.8, 4.9, 4.14).
6. **No data in logs.** Menu telemetry records action id and surface only.

## 2. Surfaces and availability

| Surface | Opens by | Menu content |
|---|---|---|
| List row, table row | right-click, `Shift+F10` or the context key, long-press (tablet), hover **More** (`...` button of `HoverActions`, F08 9.8.2) | full row menu (section 3) |
| Board card | right-click, `Shift+F10`, card `...` button | full row menu; board column header has its own menu (`ui/issue-list-surfaces.md` 3) |
| Peek panel header | `...` button | row menu (the peek is the same issue) |
| Detail page (`/issue/:key`) | header `...` button named **Issue options** | page menu: the row menu **minus** the property pickers (Status, Priority, Assignee, Labels, Project, Cycle, Estimate: they are the right-hand property panel) **plus** the page-only items listed after group E in section 3; the shortcuts still work on the page |
| Command menu `Mod+K` | typing, or opens with the actions group first when an issue page or a row is focused | every action id the actor may run on the target, as `Label...` rows with the shortcut; pill `n issues` when a selection exists |
| Bulk bar `Actions` | `Actions` button or `Mod+K` with a selection | the bulk action list (section 5) |
| Keyboard | single keys act on the focused or hovered row (RULE-15 of F08), on the selection when the focused row is selected | per-action shortcut |
| Phone | swipe actions (Assign me, Done) and the card menu as a bottom sheet | same registry, sheet layout |

An action is available on a surface only if its `menu` placements list that surface. Not available on a surface = omitted there (for example Open in peek is omitted on the peek itself; Open full page is omitted on the detail page).

## 3. Row menu, item by item

Order, groups and separators follow the observed Linear menu. Every top-level menu and every submenu with more than 8 rows has a **filter box** (type to filter, focus in it on open, `Down` moves into the list, `Right` opens a submenu, `Left` closes it, `Esc` closes one level, `Enter` selects). Checkmark = current value. Number keys on submenu rows are the row's own shortcut (single-choice pickers only). Short permission names below: `PATCH` = `PATCH /v1/issues/{ref}` with `expected_version` (F04 4.4); every PATCH also needs `issue.update` and the field atom `field.<key>.edit` (F04 section 6).

### Group A: properties

| # | Item | Key | Submenu and picker behaviour | Atom(s) | Entitlement / flag | Hidden or disabled when |
|---|---|---|---|---|---|---|
| 3.1 | **Status** | `S` | Filter "Change status...". One row per status of the (team, type) workflow, grouped by category (backlog, unstarted, started, completed, canceled; triage only when the issue is in triage), status icon, number shortcut `1`..`9` then none, `0` = the triage status (only if triage is on). Checkmark on current. Single choice, closes. `422 gate_failed` opens `GatePromptDialog` (F08 9.8.5); the row stays at the optimistic value, marked pending | `issue.transition` + dynamic `workflow.transition.<from>.<to>` (F06); customers use `issue.reopen` (no menu for customers) | none | hidden when no transition is allowed from the current status; individual rows disabled with reason when `workflow.transition` denies that target |
| 3.2 | **Priority** | `P` | Filter "Change priority to...". Rows: No priority `0`, Urgent `1`, High `2`, Medium `3`, Low `4` (RULE of F04: 0..4). Single choice | `field.priority.edit` | none | hidden when the field is not editable for the type (field config, F06b) |
| 3.3 | **Assignee** | `A` | Filter "Assign to...". Rows: No assignee `0`; **me** `1`; (workspace app or agent users that may be assigned, shown only when the workspace has them, `2`); then members in alphabetical order (avatar or initials; internal members only, active, visible to the actor). Checkmark on every current assignee. **Draqen is multi-assignee with a primary** (F04): a plain click on a member **sets the primary and keeps others only if the click came with `Shift`**; the default click replaces the set (matches Linear's single assignee for the common case); `Shift+click` toggles a member in the set; the first checked member is primary and shown with a dot. `I` (Assign to me) is a separate action (toggle) | `field.assignees.edit` + `issue.update`; self `issue.assign.self`. API `PUT /v1/issues/{ref}/assignees` (replace), `POST /v1/issues/{ref}/assignees/me` | none | hidden when assignees are not editable for the type |
| 3.4 | **Due date** | `Shift+D` | Filter box is a **date parser** with the hint `Try: 24h, 7 days, Feb 9`. Rows (no number keys): **Custom...** (opens the `DatePicker`), **Tomorrow**, **End of this week**, **In one week**, **End of next cycle** (hidden when the issue's team has no upcoming cycle; the resolved date is the end date of the next cycle of the issue's team), each with the resolved date at the right. When a due date exists, a **Remove due date** row is added at the top (no key: Linear's `Mod+Shift+D` is a browser shortcut, section 4.1). Grammar and rules: section 4.2 | `field.due_date.edit` | none | hidden when `due_date` is not editable for the type |
| 3.5 | **Labels** | `L` | Filter "Change or add labels...". **Multi-select with checkboxes**; picking toggles and keeps the menu open; `Esc` or `Enter` on the filter box closes (changes already applied, one undo entry per menu session). Layout: applied labels first (checked), then **Suggestions** (up to 5, from the same-team label frequency of issues with a similar title, only when the title has 3 or more characters; omitted otherwise), then **Team labels** grouped by label group (parent labels are headings, not selectable: `label_is_group` in F04), colour dot and name, workspace labels after team labels. Filter shows matches only; **no match shows one row `Create new label: "<typed text>"`** (selecting creates the label in the issue's team scope and applies it; hidden without `label.create`). API: `PATCH` with `add_label_ids[]` and `remove_label_ids[]` | `label.assign` (+ label scope) and `field.labels.edit`; create row needs `label.create` | none | hidden when labels are not editable for the type |
| 3.6 | **Project** | `Shift+P` | Filter "Add to project...". First row **No project** `0`; then projects visible to the actor that include the issue's team (project icon, name, long names truncated), recently used first. Single choice. Respects ADR-015 R3 (the epic's project is copied once on set-parent, afterwards free) | `field.project.edit` | none | hidden when the actor sees no project and the issue has none |
| 3.7 | **Cycle** | `Shift+C` | Filter "Move to cycle...". Rows: **No cycle** `0`; then cycles of the issue's team, each with the cycle name or `Cycle n` and the date range as a hint plus a state hint **Current**, **Upcoming**, **Previous**; order: current, upcoming (nearest first), further future, previous (newest first, last 3 only, `More...` pages the rest). Single choice. Gates apply (cycle full, F11) | `field.cycle.edit` (+ `issue.update`) | entitlement `cycles` (F11); flag off per team (`cycles.enabled`) | omitted when the team has cycles turned off |
| 3.8 | **Estimate** | `Shift+E` | Filter "Set estimate...". Rows depend on the **team estimate scale** (`estimates.scale`: `none`, `points`, `hours`, `tshirt`, `fibonacci`, section 4.3): No estimate `0`, then the scale values with number keys 1..9 where they fit. Single choice. For `points` and `hours` the filter box accepts a number (`Try: 3, 0.5`) and shows a `Set to <n>` row | `field.estimate.edit` | none | **omitted when the scale is `none`** (Linear: no Estimate item when estimates are off) |
| 3.9 | **More properties** | | Submenu: see 4.13. Always last in group A | per row | per row | omitted when it would be empty |

The menu uses the same call as the sidebar cycle field (`PATCH cycle_id`) and therefore the same atoms (`cycle.assign` does not exist in the catalogue; F11 assignment goes through `field.cycle.edit`). No new atom.

### Group B: relations

| # | Item | Key | Submenu | Atom(s) | Notes |
|---|---|---|---|---|---|
| 3.10 | **Create related** | | Rows (each ends with `...` and opens the `CreateIssueDialog` with the relation pre-set, section 4.5): **Issue...**, **Sub-issue...** (`Shift+O`), **Parent issue...**, **Blocked issue...**, **Blocking issue...** | `issue.create` + `issue.relation.manage` (relations) or `issue.update` + `field.parent.edit` (sub-issue, parent) | Sub-issue and Parent rows are omitted when the type rules (ADR-015, `issue_type_rules`) forbid them or the depth cap `issues.max_sub_issue_depth` is reached. The new issue is created in the **same team** (R7) except **Issue...**, **Blocked issue...** and **Blocking issue...** where the team picker of the dialog is open |
| 3.11 | **Mark as** | | Rows (each opens an issue picker, filter "Search issues..."): **Parent of...**, **Sub-issue of...** (same action as Set parent, `Shift+U`), **Related to...** (`M` then `R`), **Blocked by...** (`M` then `B`), **Blocking...** (`M` then `X`), **Duplicate of...** (`M` then `M`) | `issue.relation.manage` (+ `issue.transition` for Duplicate of when `workflow.duplicate_behavior` = `move_and_link`); parent rows `issue.update` + `field.parent.edit` | Duplicate of is omitted when `workflow.duplicate_behavior` = `off` (`duplicate_disabled`). The picker excludes the issue itself, issues the actor cannot read, and (for blocks and parent) pairs that would create a cycle (`relation_cycle`, `cycle_in_hierarchy`, answered by the server; the picker only filters what it already knows). Chords: see 4.1 |

### Group C: copy, convert, make a copy, move, open

| # | Item | Key | Submenu | Atom(s) | Notes |
|---|---|---|---|---|---|
| 3.12 | **Copy** | chords `Y` then letter | Rows: **Copy ID** (`Y` `I`), **Copy URL** (`Y` `U`), **Copy title** (`Y` `T`), **Copy title as link** (`Y` `L`), **Copy issue as Markdown** (`Y` `M`), **Copy everything as Markdown** (`Y` `E`), **Copy git branch name** (`Mod+Shift+.`, also `Y` `B`) | `issue.read`; branch name uses `issue.git_link.read` only for the optional "move to first started status" side effect | Section 4.6 |
| 3.13 | **Convert to** | | Rows: **Sub-issue of...** (same as Mark as > Sub-issue of), **Epic** (only when the issue type is not an epic and the team has the epic type enabled), **Issue** (only for a sub-issue: clears the parent), **Project...** (after the first release, section 4.7), **Template...** (creates an issue template from this issue, `issue.template.manage` or personal), **Recurring issue...** (omitted: not planned, see section 4.7) | per row | Section 4.7. Whole item omitted when no row is available |
| 3.14 | **Make a copy...** | | Opens `CloneIssueDialog` (section 4.8) | `issue.clone` (new atom, section 7) + `issue.read` | Omitted on archived or trashed issues and for customers |
| 3.15 | **Move** | | Rows: **Move to top** (`Alt+Shift+Up`), **Move up** (`Alt+Up`), **Move down** (`Alt+Down`), **Move to bottom** (`Alt+Shift+Down`) (manual order, section 4.9), then a separator and **To team...** (`Shift+M`, opens the move dialog) | `issue.update` (order); `issue.move_team` (+ `issue.create` on the target team) | Order rows are shown only when the list sort is Manual and grouping allows manual order (F08 RULE-5); Up and Top are omitted on the first row of a group, Down and Bottom on the last. **To team...** is omitted with one team or without the atom. (Linear places Team under More properties; Draqen lists the one action id `issue.move_team` in both places, section 4.13.) |
| 3.16 | **Open in** | | Rows: **New tab**, **Peek** (omitted on peek), **Full page** (`Mod+Shift+Enter`, omitted on the detail page), **Desktop app** (only when the host provides a deep-link template, section 4.10), **Pull request** (when the issue has a linked pull request, opens the provider; `issue.git_link.read`), then **Coding tools** group (after the first release, user configured, section 4.10) | `issue.read` | No API |

### Group D: follow

| # | Item | Key | Behaviour | Atom(s) |
|---|---|---|---|---|
| 3.17 | **Favorite** / **Remove from favorites** | `Shift+F` (Linear `Alt+F`, replaced: browser menu, `08` Browser conflicts) | Toggle. Label follows state. Adding puts the issue at the end of Favorites in the sidebar root; `Move to` (folders) is in the sidebar item menu. Limit 200 per user (`limit_reached` toast). API `POST /v1/me/favorites {target_type: issue, target_id}` and `DELETE` | `me.favorites.manage` + `issue.read` |
| 3.18 | **Subscribe** / **Unsubscribe** | `Shift+S` | Toggle for the actor; label follows state. `Shift+W` manages other subscribers (detail page and command menu only). API `PUT` or `DELETE /v1/issues/{ref}/subscribers/me` | `issue.subscribe` |
| 3.19 | **Remind me** | `Shift+H` | Submenu with a **time parser** filter (hint `Try: 4 pm, 2 days, in 5 weeks`). Rows: **An hour from now**, **In 3 hours**, **This evening**, **Tomorrow**, **Next week**, **A month from now**, **Next cycle** (hidden without an upcoming cycle), **Custom...** (date and time picker), each with the resolved time. When a reminder is pending the first row is **Remove reminder** and the heading shows the pending time. Section 4.11 | `me.reminders.manage` (new, section 7) + `issue.read` |

### Group E

| # | Item | Key | Behaviour | Atom(s) |
|---|---|---|---|---|
| 3.20 | **Delete** | `Mod+Backspace` and `Mod+Delete` (both match, section 6) | Section 4.14. Shown in the danger colour, last item | `issue.delete`; users with only `issue.archive` see **Archive** here instead (F08 RULE-20 / F04 invariant 34); both present for users with both atoms (Archive first) |

Page-only items (Issue options on the detail page, after the shared items): **Add link...** (`Ctrl+L` in Linear; Draqen has no key, `Mod+Shift+Space` then `L` is for editors), **Add customer request...** (F14, entitlement `customers`), **Add pull request...** (F20), **Add document** (F12), **Apply template** (submenu of issue templates, `issue.template.read`), **Show description history** (F05), **Remove** (submenu of the relation kinds present, removes a relation, `issue.relation.manage`). Each item is omitted when its feature is off. These are owned by their features; the registry only places them.

## 4. Behaviour in depth

### 4.1 Shortcut table (decisions)

Binding rules of `08` apply (owner decisions: never override browser or OS defaults, Draqen picks single keys first, then `G`/`O` chords; macOS dead keys and Linux Alt rules). Scope `list`/`board`/`issue` means the single key acts on the focused or hovered row, or the selection. Disjoint-scope repeats are allowed (`08` conflict rule).

| Action | Key (default) | Linear (observed) | Decision and reason |
|---|---|---|---|
| Status, Priority, Assignee, Assign to me, Labels | `S`, `P`, `A`, `I`, `L` | same | unchanged |
| Project, Estimate, Due date, Cycle | `Shift+P`, `Shift+E`, `Shift+D`, `Shift+C` | same | unchanged; **add the four missing bindings to the mock keymap** |
| Remove due date | none (menu, command menu) | `Mod+Shift+D` | Linear's key is a browser bookmark-all (Chrome `Ctrl+Shift+D`); not bound |
| **Remind me** | **`Shift+H`** | `Shift+H` | **CHANGE:** `H` on an issue becomes `Shift+H` so issue and list reminders match Linear's current key; `H` stays Snooze in inbox, triage and reviews (disjoint scopes, unchanged). `08` line 63 changes from `H | Snooze / remind` to two rows. (Choice recorded as W1B7-S1.) |
| **Favorite** | **`Shift+F`** (kept) | `Alt+F` | `Alt+F` opens the browser menu on Windows and Linux (`08`); Draqen keeps `Shift+F` (existing decision), command menu and star button. (W1B7-S2) |
| **Delete** | **`Mod+Backspace` and `Mod+Delete`**, both | `Mod+Backspace` | **CHANGE:** match `event.key` of `Backspace` or `Delete` with `Mod`, only when focus is not in a text field. macOS laptops send Backspace for the key labelled delete; Windows and Linux keyboards have a real Delete key and users expect it. The label shows `Mod+Backspace` on macOS and `Ctrl+Del` elsewhere. `F04` already says `Mod+Backspace`; `08` and the mock say `Mod+Delete`: both are fixed to this row. Inbox `Backspace` (delete notification) is a disjoint scope. (W1B7-S3) |
| Subscribe | `Shift+S` | `Shift+S` | unchanged |
| Manage subscribers | `Shift+W` | `Mod+Shift+S` | unchanged (browser conflict) |
| Move to team | `Shift+M` | `Mod+Shift+M` | unchanged (browser conflict); `Shift+M` in the documents tree is a disjoint scope |
| Set parent / Sub-issue of | `Shift+U` | `Mod+Shift+P` | unchanged |
| Create sub-issue | `Shift+O` | `Mod+Shift+O` | unchanged; **fix the mock:** `Shift+O` must be scoped to `reviews` (open in provider) and `issue`/`list` (create sub-issue); it must not be a global binding |
| Mark as (chords) | `M` then `R` related, `B` blocked by, `X` blocking, `M` duplicate | same | **ADD** in scopes `list`, `board`, `issue`. `M` alone is the merge dialog only in the support ticket workspace (`08` Support desk): in the `ticket` scope the Mark as chords are **not** bound (menu and command menu only), so `M` keeps its meaning there |
| Copy chords | `Y` then `I` ID, `U` URL, `T` title, `L` title as link, `M` Markdown, `E` everything as Markdown, `B` branch name | `Mod+.`, `Mod+Shift+,`, `Mod+Shift+'`, `Mod+C`, (none), `Mod+Alt+C`, `Mod+Shift+.` | **CHANGE (new chord prefix `Y`):** Linear's keys collide with browser or OS defaults (`Mod+.` Safari stop and macOS cancel, already removed in `08`; `Mod+Alt+C` Chrome inspect on macOS and Linux desktop; `Mod+C` is text copy; the others are unverified). `Y` is unused in `08`. `Mod+Shift+.` (copy branch name) stays as the one existing Linear-kept binding (`08` Integrations). Every row has a menu item and a command menu entry. (W1B7-S4) |
| Copy as prompt | not planned | `Mod+Alt+P` | AI-related, after Phase 4; omitted |
| Open in peek / full page | `Enter`, `Mod+Shift+Enter` | `Space` peek, `Enter` open | `08` unchanged: Draqen `Enter` = peek, `Space` = quick look; **fix the mock** (it opens the full page on `Enter`) |
| Move in order | `Alt+Up`, `Alt+Down`, `Alt+Shift+Up`, `Alt+Shift+Down` | same | unchanged (`08` lists them; not bound while a text field has focus) |
| Make a copy | none (menu, command menu) | none | |
| Convert to | none | none | |
| Open in desktop app, coding tool | none | `1` inside the submenu | submenu row number keys only |
| Insights toggle | **`Shift+I`** (list scope) | `Mod+Shift+I` (devtools in browsers) | **ADD** `Shift+I` (free; `I` alone is Assign to me, `Shift+I` unused) for the insights side panel; `Mod+I` stays the details sidebar |
| Drafts | `G` then `Shift+D` | `G` then `D` | **ADD:** plain `G D` is Dashboards (F23) |
| Reminders list | `G` then `Shift+H` | n/a | **ADD** (opens Inbox filtered to reminders) |

Chord timeout and hint toast follow `08` (about 1 s). With "Disable single-key shortcuts" on, none of the single-key or chord rows fire (every action stays in the command menu). Per-platform labels: `Mod` renders as `Cmd` on macOS.

**Changes to `docs/08-keyboard-shortcuts.md`** (applied in this batch, all proposals): issue table: row `H | Snooze / remind` becomes `Shift+H | Remind me`; row `Mod+Delete | Delete issue` becomes `Mod+Backspace / Mod+Delete`; new rows `M then R/B/X/M`, `Y then I/U/T/L/M/E/B`, `Shift+I` (list), `G Shift+D`, `G Shift+H`; "Triage" and "Inbox" keep `H`; conflict table gets the rows for `Y`, `M` chord vs ticket `M`, `Shift+H`, `Shift+I`, Backspace/Delete.

### 4.2 Due date: presets and natural-language grammar

The filter box of the Due date submenu and the date inputs of Remind me and the display filters share one **client-only** parser `dateparse` (unit F08-U33; the server only validates ISO: `due_date` is `YYYY-MM-DD`, reminders are RFC 3339 UTC). Locale and time zone come from the user (`user_prefs.timezone`, `user_prefs.first_day_of_week`, workspace week start as fallback); everything is computed in the user's zone and sent as a date (due) or an instant (reminder). The parser never calls the network and never throws: no match = the list shows "No match" and `Enter` does nothing.

Presets (resolved when the menu opens, shown right-aligned):
| Preset | Resolves to |
|---|---|
| Tomorrow | today + 1 day |
| End of this week | last day of the current week, week start from `first_day_of_week` (Friday for a Monday-start workspace with a 5-day work week is NOT assumed: the last day of the week, Sunday for Monday start; setting `calendar.work_days` can make it the last working day: proposal, default last calendar day) |
| In one week | today + 7 days |
| End of next cycle | `ends_at` date of the issue team's next upcoming cycle (`GET /v1/cycles?team_id=&states=upcoming&first=1`, F11-34); if none, the row is omitted. If the issue is in a current cycle and no upcoming cycle exists, the row is omitted (never "end of current") |
| Custom... | opens `DatePicker` (kit) |

Grammar (case-insensitive; `n` integer or decimal where noted; a trailing unit word is required for relative forms):
```
input      := relative | absolute | keyword
relative   := n unit                      -- "24h" "7 days" "3d" "2 weeks" "1 month"   (h = hours, d, w, mo, y)
           |  "in" n unit                 -- "in 5 weeks"
keyword    := "today" | "tomorrow" | "yesterday" | "next week" | "next month" | weekday | "next" weekday | "eow" | "eom"
weekday    := mon..sun (full or 3 letters)  -- next occurrence strictly after today ("fri" on a Friday = +7 days)
absolute   := month day [year] | day month [year] | iso | numeric
           -- "Feb 9" "9 Feb" "Feb 9 2027" "2027-02-09" "2/9" (month first for en, en-US; day first for en-GB, en-AU, es, fr)
time       := "at"? h[:mm] ("am"|"pm")? | "noon" | "eod"     -- reminders only; "4 pm" "16:30"
```
Rules: an absolute date without a year means the next occurrence of that date (not in the past; `Feb 9` typed on Feb 10 means next year); hour units (`24h`) on a due date round to the date of now + n hours in the user's zone; a due date earlier than today is accepted (overdue is a valid state) but shows a warning chip in the row; `n` must be 1..999 for days, 1..52 weeks, 1..24 months. Unsupported text matches nothing (no fuzzy guessing). Test vectors (unit F08-U33): a fixture table of 60 inputs x 3 locales x 2 time zones x 2 week starts, shared as JSON with the Remind me parser. Localised month names and weekday names come from `Intl`; the grammar words (`in`, `at`, `next`, `today`) are looked up in the i18n catalogue key `dateparse.*` (en, es, fr in the launch set, regional variants fall back to base).

### 4.3 Estimate scales per team

Scale = setting `estimates.scale` (`03` settings, scopes workspace and team, default `none`; F04 RULE-12 is the validation):
| Scale | Menu rows | Stored in `estimate_points` |
|---|---|---|
| `none` | item omitted | rejected (`estimate_not_allowed`) |
| `points` | No estimate, then `1, 2, 3, 5, 8` as default rows (proposal) and a typed number (step 0.5, max 1000) | the number |
| `fibonacci` | No estimate, `1, 2, 3, 5, 8, 13, 21` (F04: also 0) | the number |
| `tshirt` | No estimate, XS, S, M, L, XL | 1..5 (F04) |
| `hours` | No estimate, `0.25 h`, `0.5 h`, `1 h`, `2 h`, `4 h`, `8 h`, typed number (step 0.25, max 9999) | hours |
The client reads the scale and the row list from `limits.estimate_options` of `GET /v1/teams/{id}/create-context` and of `GET /v1/issues/{ref}/capabilities` (unit F04-U48); a mixed-scale selection (bulk across teams) shows the item only when every selected issue's team has the same scale, otherwise the item is omitted in bulk. Linear's 0 estimate vs none: Draqen distinguishes (`null` = No estimate, `0` = zero points for `points` and `fibonacci`).

### 4.4 Labels picker details

Source of rows: `GET /v1/labels?team_id=` (cached in the sync store; label scope team or workspace, not archived). Search is local (diacritic-insensitive prefix, then substring). Suggestions come from a local score (labels on issues whose titles share words with this title, same team, last 90 days; computed in the worker, no network); omitted without enough data. Create-new-label: `POST /v1/labels {name, team_id, color: random from palette}` then the PATCH; both go in one undo entry; a name clash (`label_name_taken`) selects the existing label instead. In bulk the picker is **tri-state** (all, some, none selected: checked, dash, empty; clicking a dash adds to all, a second click removes from all), as F08 9.8.6.

### 4.5 Create related and the atomic pre-linked create

| Row | Request | Result |
|---|---|---|
| Sub-issue... | `POST /v1/issues {parent_id: <this>, team_id: <this team>, ...}` | new issue is a child; type rules and depth cap apply (F04) |
| Parent issue... | create the new issue, then `PATCH <this> {parent_id: <new>}`, sent as **one change group** (existing mechanism: the mutation queue F26-U18 gives both requests the same `change_group_id`, one undo entry, F08-U21 batch semantics); no new endpoint | new issue is the parent of this one; if the second request fails (type rules, same-team rule R7) the client deletes the new issue in the same undo entry and shows the error |
| Issue... | `POST /v1/issues {relations: [{type: relates, issue_id: <this>}]}` | related issue, atomic |
| Blocked issue... | `POST /v1/issues {relations: [{type: blocked_by, issue_id: <this>}]}` | the new issue is blocked by this issue, atomic |
| Blocking issue... | `POST /v1/issues {relations: [{type: blocks, issue_id: <this>}]}` | the new issue blocks this issue, atomic |

Direction table (the `relations[]` entry is written from the point of view of the **new** issue; F04 `relations[]` already exists in the create body, and is atomic in the create transaction):
| Menu row | `type` sent on the new issue | Meaning | Read back on this issue as |
|---|---|---|---|
| Issue... (related) | `relates` | new relates to this | `relates` |
| Blocked issue... | `blocked_by` with `issue_id` = this issue | new issue is blocked by this issue | this issue `blocks` new |
| Blocking issue... | `blocks` with `issue_id` = this issue | new issue blocks this issue | this issue `blocked_by` new |
Atomicity: `relations[]` is applied in the create transaction (F04-U08); a `relation_cycle` or a missing `issue.relation.manage` fails the whole create (no orphan issue). The dialog shows a relation chip ("Blocks DQ-12") that can be removed before create. Create related with a title typed inline: `Enter` creates, `Mod+Enter` creates and opens, as the composer. No new endpoint is needed for pre-linked create; the audit gap was documentation, not API (verified in F04 4.2 `relations[]`). Tests: F04-U47.

Mark as (existing issues): `POST /v1/issues/{ref}/relations {type, other_issue}` (F05) for related, blocks, blocked_by; `POST /v1/issues/{ref}/mark-duplicate {original_issue, expected_version, comment?}` for Duplicate of (section 5 of `features/F05` RULE-61 behaviour); Parent of... = `PATCH <other> {parent_id: this}`; Sub-issue of... = `PATCH this {parent_id: other}`. A Mark as to an issue the actor cannot read answers 404 like any unknown id. Removing a relation is on the detail page (**Remove** submenu) and through the relations section; the row menu has no Remove.

**Duplicate naming, reconciled (W1B7-A1, proposal):** one canonical endpoint `POST /v1/issues/{ref}/mark-duplicate` (F05 contract, operationId `markDuplicate`; richer: `expected_version`, `comment`, behaviour per `workflow.duplicate_behavior`). F04's `POST /v1/issues/{ref}/duplicate-of` stays as an **alias route** to the same handler (same request body accepted with `original_id` as an alias of `original_issue`), kept for early consumers and removed from the public contract at the paste check (F28-U39). The stored relation type is `duplicate` (F04 `duplicate_of` and `duplicates` are the two viewer-relative directions). Events: `issue.duplicate_marked` and `issue_relation.created` (existing).

### 4.6 Copy

| Row | Result (client only unless noted) |
|---|---|
| Copy ID | the key, for example `DQ-123` (**Linear's Copy ID is the identifier; Draqen's internal UUID is never offered**) |
| Copy URL | the canonical web URL of the issue (host base path + `/issue/DQ-123`); with a selection, one URL per line |
| Copy title | the title text only |
| Copy title as link | rich text on the clipboard: an anchor with the title (`text/html`) and `[KEY title](url)` (`text/plain`) |
| Copy issue as Markdown | `# KEY title` + URL line + status, priority, assignee, labels, project, cycle, estimate, due as a short property list + description as Markdown. Description comes from the loaded issue through `?format=markdown` (F05-U02 serialiser) |
| Copy everything as Markdown | the above plus acceptance criteria, resolution notes, sub-issues (key, title, status), relations, and comments the actor can read (internal comments only for actors with `comment.read.internal`), oldest first. **Endpoint:** `GET /v1/issues/{ref}/markdown?include=comments,sub_issues,relations` (unit F05-U37; `text/markdown`, `issue.read`, same visibility predicate, cost 5, max 200 KB then `422 too_large` with a hint to omit comments) |
| Copy git branch name | `GET /v1/issues/{id}/git/branch-name` when a repo is linked, else the same pure function in the client (F20; works offline). Optional side effect (setting `git.move_to_started_on_branch_copy`, default off, proposal): move to the first started status when the issue is in backlog or unstarted, via a normal PATCH |
Clipboard: `navigator.clipboard.write`; on failure (insecure context or denied) a fallback `execCommand` path and a toast; success toast "Copied". With a selection, ID, URL and title join with newlines in visual order; the Markdown rows are single-issue only (hidden with a selection). Telemetry: none of the copied text.

### 4.7 Convert to

Scope for the first release (proposal): **issue to sub-issue**, **sub-issue to issue**, **issue to epic**, **issue to template**. After the first release: **issue to project**. Not planned: **recurring issue** (open parity question D14, `review/linear-settings-parity.md`); the row is omitted until a recurring-issue feature exists.
| Row | Behaviour | API | Rules |
|---|---|---|---|
| Sub-issue of... | pick a parent issue, becomes a child | `PATCH {parent_id}` | ADR-015: type rules, same-team parent (R7), depth cap, no cycle; if the picked parent is in another team the picker disables it with the reason "same team only" (cross-team work belongs to a project) |
| Epic | change the issue type to the team's epic type (level 2) | `PATCH {issue_type_id, status_mapping}` (F04 4.4) | only when the epic type is enabled in the team; children keep `parent_id`; a status mapping dialog appears when the epic workflow differs (F06 mapping dialog); `issue.type.change` |
| Issue | clear the parent and (if the type is level 0) change the type to the team default issue type | `PATCH {parent_id: null, issue_type_id?}` | only on sub-issues |
| Template... | opens the template editor prefilled from this issue (title, description, priority, labels, project, assignee, estimate, sub-issues optional) | `POST /v1/templates {source_issue_id, scope: personal|team}` (F04-U43 extension, no new unit: the existing endpoint accepts `source_issue_id` as a prefill) | `issue.template.manage` for team scope; personal needs no atom |
| Project... (after) | issue becomes a project (section below) | `POST /v1/issues/{ref}/convert-to-project` (F10-U45) | tier `after`, entitlement `projects` |

**Issue to project (after first release, W1B7-C1 proposal).** Atomic, one transaction, `Idempotency-Key`:
- Creates a project: `name` = issue title (trimmed to the project limit), `description` = issue description (copied once, rich text), `lead` = primary assignee if a member can lead projects, else the actor, `team` = issue team (primary, more teams optional in the dialog), `target_date` = due date, status = the default `planned` or `backlog` project status, `converted_from_issue_id` = issue id (new column, `data-model/04` 5.1).
- Sub-issues of the issue move into the project (`project_id` set, `parent_id` cleared; the same-team rule holds because the project is cross-team); the issue's own `project_id` is ignored.
- Comments, attachments, relations and history stay on the issue; the project gets a first project update "Converted from DQ-123" with a link. Subscribers of the issue become project subscribers (`project_subscribers`, F10).
- The issue is closed: canceled category with resolution `converted` (system resolution, seeded) and **archived** (`issue.archive`), so it stays readable and the project links back (`converted_from_issue_id`); it is **not** deleted. Undo (24 h, `POST /v1/undo` with the change group) unarchives the issue, deletes the new project (soft delete, F10) and moves children back (the undo entry stores the child ids).
- Atoms: new atom `issue.convert` (section 7) + `project.create` + `issue.archive`; denied or missing atoms answer `403` for the whole call.
- Events: `issue.converted {issue_id, to: project, project_id}`, `project.created {origin: issue_convert}`, `issue.archived`, `issue.updated` for each child.
- A dialog (`ConvertToProjectDialog`) shows what happens (sub-issue count, lead, teams), with a checkbox "Also move comments as a project update" default off.
Project to issue is **not** planned (the reverse needs project semantics to collapse).

### 4.8 Make a copy

Dialog `CloneIssueDialog` (opened from the menu, command menu "Make a copy..."). Fields: **Title** (default `Copy of <title>`, editable), **Team** (default the same team; moving to another team follows the move mapping of 4.9 for status and labels), then option checkboxes. Defaults (proposal W1B7-M1):
| Option | Default | Notes |
|---|---|---|
| Title, description, acceptance criteria | always copied | rich text copied once (new `content_version`) |
| Priority, estimate, issue type | always | |
| Labels | on | labels of a different team: only workspace-scope labels or labels with the same name in the target team (matched by name), the rest skipped with a count |
| Project | on | |
| Cycle | **off** | a copy does not join the cycle by default (Linear observed: not recorded; proposal) |
| Assignees | off | the actor is not assigned either; the copy is unassigned |
| Due date, start date | on | |
| Custom field values | on | only fields visible and editable to the actor in the target type (field config) |
| Sub-issues | **off** | when on, copies the whole subtree (up to `issues.clone.max_sub_issues`, default 50, then `422 limit_exceeded`), same options apply to each child |
| Attachments | **off** | when on, files are **referenced** (same `file_id`, no byte copy; the files service keeps a ref count); links (URL attachments) are copied |
| Comments | **off** | never copied by default; when on, comment bodies are copied as new comments authored by the **actor** with a quoted header "Copied from DQ-123 (author, date)"; internal comments only for `comment.read.internal` |
| Subscribers | off | the actor subscribes through the normal creator rule |
| Relations | off | a "relates to" link to the original is added **on** (unchecked-able): source issue link in the history |
| Status | the team's default status (not the original's) | never copies a completed status |
| Security level, customer, visibility | copied if the actor may set them (`security.level.assign`; otherwise the copy gets the default for the team) | no silent downgrade: the dialog says so |
API `POST /v1/issues/{ref}/clone` (unit F04-U45): body `{title?, team_id?, options: {labels, project, cycle, assignees, due_date, custom_fields, sub_issues, attachments, comments, relation_to_original}}`; response `201 {issue, sub_issues, skipped: {labels: n, fields: n, ...}, change_group_id}`; idempotent with `Idempotency-Key`; new `source` value `clone` on the created issue; event `issue.cloned {source_issue_id, new_issue_id, options}` plus the normal `issue.created`; atoms `issue.clone` + `issue.create` for the target scope + `issue.read` on the source (and the per-field atoms for fields supplied, as create does). Counts toward the plan limit (`issues_max`, 402). Gate prompts follow create (required fields on create). Undo: Undo toast "Copied as DQ-456" (24 h), trash of the new issue. Opens the new issue in peek unless `Shift` was held.
Clone removes F04's non-goal "clone issue" (F04 section 1); recorded as a proposal.

### 4.9 Move

**Move (order).** Manual order only (F08 RULE-5..8): `POST /v1/issues/reorder` with the neighbour ids (`above_id` / `below_id`), same endpoint and undo as drag. Top/Bottom move to the first or last visible position of the **group** (of the team order when ungrouped). Selection moves keep their visual order. The rows are omitted when sort is not manual (the Display menu offers to switch).

**Move to team** (`Shift+M`, dialog `MoveToTeamDialog`): team picker (teams where the actor has `issue.create`), then a preview computed by `POST /v1/issues/{ref}/move?dry_run=true` (F04-U12 extension; proposal; the same body, returns the `cleared` and `mapped_status_id` without writing). Rules (existing F04 4.4 and ADR-015 R8, recorded here for the user-facing text):
| Aspect | Rule |
|---|---|
| Identifier | new number from the target team counter; a **gap** appears in the source team numbering (numbers are never reused); the old key stays as an alias and **redirects** (`canonical_identifier`, `moved_to`, web 308) for the lifetime of the alias; links keep working |
| Status | mapped by **category**, then by name; when the target workflow has no equivalent the dialog asks for a status (`status_id`, required) |
| Labels | team labels of the old team are dropped (`cleared.label_ids`), workspace labels are kept |
| Cycle | reset (`cycle_id` cleared); project kept (projects are cross-team) |
| Components | cleared |
| Parent and children | the issue moves with its descendants (`include_sub_issues` default true); the parent link is cleared if the parent stays behind (R7, R8); more than 250 descendants runs as a job |
| Custom fields | values of fields not configured in the target type are kept in history but hidden |
| Security level, customer | must be allowed in the target; mismatch is `409 security_level_mismatch` |
| Subscribers, relations, comments, attachments | kept |
Permission: `issue.move_team` + `issue.create` on the target. Bulk: `POST /v1/issues/batch-update {operation: move_team}`; the dialog shows the cleared counts for the whole selection. Event `issue.moved`. Undo within 24 h moves back (key restored as the primary key again).

### 4.10 Open in

| Row | Behaviour |
|---|---|
| New tab | opens the full-page URL with `window.open(url, '_blank', 'noopener')`; with a modifier click it behaves as the browser does |
| Peek | `?peek=<key>` (F08 9.8.7) |
| Full page | route `/issue/:key` |
| Desktop app | Draqen is a web component embedded in a host (`ui/shell.md`); there is no Draqen desktop app. The row exists **only** if the host sets the option `desktopLinkTemplate` (for example `myapp://issue/{key}`); clicking sets `location.href` to the template with `{key}` and `{url}` replaced. Default: omitted. (W1B7-O1) |
| Pull request | when `git_links` has a pull request, the first open one; opens the provider URL in a new tab |
| Coding tools (after the first release) | user-configured list (`user_prefs.open_in_tools`: `{name, url_template}` such as `vscode://...{branch}`; templates may use `{key}`, `{branch}`, `{url}`; only `https` and registered custom schemes `vscode`, `cursor`, `jetbrains`, `zed` are accepted, unit F26-U58). Row number shortcuts `1`..`9`, plus **Configure coding tools...** which opens Preferences. Never auto-runs; each click is a user gesture |

### 4.11 Remind me

Existing design (F17 RULE-32, `data-model/06` 8.9): table `reminders`, **one pending reminder per (user, issue)**; setting again replaces it; due creates a `reminder` notification in the Inbox even if the issue was archived; fired and canceled rows are purged after 90 days.
- **Presets** (resolved in the user's zone, shown with the resolved time): An hour from now (+60 min), In 3 hours (+180 min), This evening (today 18:00; if past 17:00 then tomorrow 18:00 is not offered, the row is omitted after 17:00), Tomorrow (09:00 next day), Next week (first day of next week, 09:00), A month from now (same date next month, 09:00), Next cycle (start date of the next cycle of the issue's team at 09:00; omitted without one), Custom... (date and time). The default times (18:00, 09:00) are user prefs `reminders.evening_hour` and `reminders.morning_hour` (proposal).
- **Parser** in the filter box: same `dateparse` as 4.2 with the `time` part (hint `Try: 4 pm, 2 days, in 5 weeks`); a date without a time uses `reminders.morning_hour`; a time without a date means the next occurrence.
- **Bounds:** `remind_at` must be at least 1 minute ahead and at most **1 year** ahead (`422 validation_failed` codes `remind_at_past`, `remind_at_too_far`); note up to 500 chars (custom dialog only).
- **API:** `PUT /v1/issues/{id}/reminder {remind_at, note?}` (replaces the pending one, returns the object), `DELETE /v1/issues/{id}/reminder`, `GET /v1/me/reminders?state=pending|fired|canceled` (F17). **Atom change (W1B7-R1): `me.reminders.manage`** (new baseline atom for internal members, section 7) replaces the use of `me.favorites.manage` for these endpoints; `issue.read` on the issue is still required. The frozen base description of `me.favorites.manage` ("Favorites, recents, reminders") is not edited; `catalogs/addenda/M01-permissions.md` is the correction of record (it guards favorites, favorite folders and recents only).
- **Delivery:** the minute tick (F17-U11 `tick-snooze`) fires due reminders: event `reminder.due` creates one `reminder` notification (dedupe key `reminder_id`), delivered per the user's preferences (in-app, email digest, push); clicking it opens the issue. A reminder on an issue the user can no longer read is dropped silently at fire time (no notification, state `canceled`, reason `access_lost`).
- **UI:** the row menu, `Shift+H`, the command menu, the detail page and Inbox (a **Reminders** filter, `G Shift+H`). The heading of the submenu shows "Reminder set for <time>" with Remove reminder. Bulk: sets a reminder on every selected issue (one per issue; the call is `PUT` per issue in a change group, chunked 20 at a time); Remove reminder is available when at least one selected issue has one.
- **Retention (W1B7-R2 proposal):** pending until due; fired reminders stay visible in Inbox like other notifications (60 days, F17); the `reminders` row is purged 90 days after firing (existing).

### 4.12 Subscribe and Favorite

Subscribe: `PUT /v1/issues/{ref}/subscribers/me` (idempotent), `DELETE` to unsubscribe; one undo entry; in bulk the item shows **Subscribe** if any selected issue is not subscribed, else **Unsubscribe**. Customers and guests keep `issue.subscribe` on visible issues but have no row menu.

Favorite: toggles an `issue` favorite. **Folders (W1B7-F1 proposal):** a favorite lives in the sidebar root or in one folder (one level). The row menu item only toggles; moving into a folder is in the sidebar (`ui/issue-list-surfaces.md` 1.2). The first time an issue is favorited the toast offers **Move to folder...**. Folder behaviour and API: `features/F09` section 4 (`favorite_folders`, `folder_id`).

### 4.13 More properties

A submenu listing the fields and add-ons that are **not** top-level items of the menu and are available for this issue. The field rows come from the **existing** `GET /v1/issues/{id}/field-config` (F06 4.1: ETag, `fields_epoch`, `editable` per field, actor aware) with the new query `?for=menu` (unit F06-42): the server returns only the fields that are not top-level menu items, are visible and editable for the actor and the issue type, with `type`, `label`, `required`, a short `value_summary` and the option list pointer; the audit's "no listing endpoint" gap is therefore a projection, not a new route. The add-on rows (links, customer request, pull request, document, rename) come from the registry and the issue `capabilities` (F05), not from the server list. Draqen rows (omitted when not applicable):
| Row | Source | Behaviour |
|---|---|---|
| Team | action `issue.move_team` | opens the move dialog (4.9); `Shift+M` |
| Parent issue | builtin `parent` | issue picker (same as Set parent, `Shift+U`) |
| Start date | builtin `start_date` | date parser like Due date |
| Issue type | builtin `issue_type` | picker of the team's enabled types; status mapping dialog if needed (`issue.type.change`) |
| Component | builtin `components` | multi-select (entitlement `versions`) |
| Release | builtin `fix_version` / `affects_version` ("Fix release", "Affects release") | picker of releases (F11), `Alt+R` is NOT bound (Linux and macOS Alt rules): menu and command menu only |
| Milestone | builtin `milestone` | picker of the project's milestones |
| Customer | builtin `customer` | picker (service desk, internal) |
| Security level | builtin `security_level` | picker, `security.level.assign` |
| Original estimate, Remaining estimate | builtin (time tracking) | duration input (`time_tracking` entitlement) |
| Custom fields | `custom.<id>` | one row per custom field the actor may edit and that is not a top-level item: types select, number, date, user and checkbox are listed; long text and rich text fields are not (they are edited in the page). The submenu depends on the type: select = options list; number, text = a small inline input row; date = parser |
| Add link... | action | opens the link dialog (F05 links) |
| Add customer request... | action | F14 (entitlement `customers`) |
| Add pull request... | action | F20 (`issue.git_link.manage`) |
| Add document | action | F12 |
| Rename... (`Shift+R`) | action | focuses the title for editing; `Shift+R` is free in `08` |
| Find suggestions | action | not planned (AI), omitted |
Rows are grouped (fields, then links and add-ons). The list is capped at 30 rows with the filter box; custom fields beyond that are searchable only. Hidden fields (field config `hidden` for the type or role) never appear (visibility rule). In bulk, only fields common to all selected issues' types appear, and editing sets the same value on all (F08 RULE-17).

### 4.14 Delete

- Click or key opens **no dialog** for a single issue without sub-issues: moves to trash (soft delete, `deleted_at`), Undo toast "Deleted DQ-123. Undo" for 10 s with `Mod+Z`, server undo within 24 h (`issues.undo_window_hours`). Retention: trash is purged by the daily job after **30 days** (F04 `purge_after`, setting `issues.trash_retention_days`); Restore from trash: `POST /v1/issues/{ref}/restore` (`#` in Linear; Draqen has no key; the `Trash` view and command menu "Restore issue").
- With sub-issues the existing `DeleteIssueDialog` (F04-U34) asks keep (detach, default) or cascade.
- Users without `issue.delete` see **Archive** (`issue.archive`), a reversible action with the same toast. Purge (permanent) is never in this menu (`issue.purge`, Admin, Settings > Data).
- Bulk: `POST /v1/issues/batch-update {operation: delete}` (chunks of 50, F08 9.8.6), one summary toast with Undo for the whole change group; per-item failures are listed.
- Plan impact: trash does not count toward `issues_max`.

## 5. Bulk selection

Right-click on a selected row, the bulk bar `Actions` button, and `Mod+K` with a selection all show the **same shorter list** (observed Linear: no Convert to, Make a copy, Move or Open in), generated from the registry with `bulk` flags:
| Row | Behaviour on `n` issues |
|---|---|
| Status, Priority, Assignee, Due date, Project, Cycle, Estimate | `same`: sets the value on all (one `batch-update`, gates may open `GatePromptDialog` once for all, RULE-17); checkmark shown only when all share the value |
| Labels | `tri-state` (4.4) with `add_label_ids` and `remove_label_ids` |
| More properties | only fields common to all selected issues |
| Create related | omitted (single-issue only) |
| Mark as | `Blocked by...`, `Blocking...`, `Related to...`, `Sub-issue of...` apply to all selected with one picked issue (the picker excludes selected issues); `Duplicate of...` is omitted; `Parent of...` omitted |
| Copy | ID, URL, title as newline lists; branch name hidden |
| Convert to, Make a copy, Move (order), Open in | omitted |
| Move to team... | in the Actions menu (`Shift+M`), not in the row menu |
| Favorite, Subscribe, Remind me | applied to each |
| Delete (or Archive) | `n issues` confirm count in the toast |
Actions menu extra rows (command menu only, shown first): **Assign to...** `A`, **Assign to me** `I`, **Change status...** `S`, **Change priority...** `P`, **Add to project...** `Shift+P`, **Change or add labels...** `L`, **Add to cycle...** `Shift+C`, **Move to a different team...** `Shift+M`, **Set due date...** `Shift+D`, **Copy issue IDs**, **Copy issue URLs**. The pill above the input reads `<n> issues`. "Ask Linear" has no Draqen equivalent (omitted). Limits: 5,000 selected, chunks of 250 (F08 D-F08-5).

## 6. Delete key matching and the keymap contract

`event.key === 'Backspace' || event.key === 'Delete'` with exactly the platform modifier (`metaKey` on macOS, `ctrlKey` elsewhere), no Alt, no Shift, focus not in an input, textarea or contenteditable (so the word-delete of `Ctrl+Backspace` in text fields is never stolen). `shortcuts.json` holds one action `issue.delete` with `keys: {mac: ["Mod+Backspace"], win: ["Mod+Delete", "Mod+Backspace"], linux: [same as win]}`; the matcher normalises `Delete` to `Delete` and `Backspace` to `Backspace` (the mock string `mod+delete` matches only `Delete`; `keymap/eventKey.js` must map both). Mock to-do: item M-KEY-3 in `docs/review/ui-design/MOCK-TODO.md`.

## 7. Permissions, entitlements and flags (summary)

New atoms (addendum `catalogs/addenda/M01-permissions.md`, batch 33, proposals):
| Atom | Why | Default grants |
|---|---|---|
| `me.reminders.manage` | reminders had borrowed `me.favorites.manage` (F17 table), which also appears as the guard of favorites and recents | internal roles OW AD DV DL QA PM SA SL VW |
| `issue.clone` | Make a copy; separate from `issue.create` so admins can turn the action off | OW AD DV DL QA PM SA SL |
| `issue.convert` | Convert to project (after the first release); also needs `project.create` and `issue.archive` | OW AD DV DL QA PM SA SL |
No other new atoms: Convert to sub-issue and epic use `issue.update`, `field.parent.edit` and `issue.type.change`; insights use `issue.read` plus the view's own atoms (`view.edit` to save); favorites folders use `me.favorites.manage`.
New plan key `view_insights` (Plus, section `ui/issue-list-surfaces.md` 6). Flags: `features.issueInsights` (default off, after the first release), `issues.clone.enabled` (default on), `issues.convert_project.enabled` (default off). Host option `desktopLinkTemplate` (default none).

## 8. Accessibility, i18n, responsive

Menus are the kit `Menu` with roving focus, `role="menu"`/`menuitemcheckbox` for multi-select labels, `aria-keyshortcuts` on rows with a key, type-ahead in the filter box, `aria-live` announcement on apply ("Status set to In Progress"). The menu opens at the pointer, or anchored to the row on keyboard open, flips at viewport edges, and works inside the Shadow DOM (F26 portal). Touch: long-press opens a bottom sheet with the same rows, 44 px targets. Every label is an i18n key `issueMenu.<action>`; the shortcut text is generated from `shortcuts.json` per platform. Reduced motion: no submenu animation.

## 9. Test and delivery plan

Units (all proposals; ids in the feature docs): **F08-U31..U41** (menu shell, submenus, due-date parser, relations entries, copy, move and open, clone and convert UI, follow group, command menu and keymap, row chips and group header, pinned tab strip), **F08-U44** (tests), **F04-U45..U49** (clone, mark-duplicate alias, create-with-relation tests, estimate options, drafts list), **F05-U36, U37** (Issue options menu, markdown export), **F06-42** (`field-config?for=menu`), **F09-27..31** (folders, drafts page, sidebar badge), **F11-34** (cycle picker query), **F17-U49, U50** (reminders), **F26-U57, U58**; after the first release: **F08-U42, U43** (insights), **F07-U34**, **U-F10-45, U-F10-46** (convert to project), **F26-U58** (coding tools). Mock work items are in `docs/review/ui-design/MOCK-TODO.md` (rows M-MENU-1 to M-MENU-12). E2E (F08-U44): every item on row, board card, peek, detail page, command menu, bulk; permission matrix (viewer sees no property rows); registry parity test; shortcut conflict test over `shortcuts.json`; a11y (axe 0 serious) on open menus; Chromium, Firefox and WebKit.

## 10. Open questions for the owner

Collected in `features/DECISIONS-ANSWERED.md` batch 33 (max 5): Remind me key, Make a copy defaults, Convert to project scope, insights tier, Favorites folders and Drafts page in the first release.
