# Pending feature docs: issue-list toolbar audit against Linear

Status: hand-over for a later writing session (Dec 7 2026). Docs only. No feature doc, work unit, work-unit count or catalogue row is created or changed by this file. Items that would change counts are **proposals for the owner**.

**Update Dec 7 2026 (batch 50):** every hand-over entry H1 to H18 was answered by the owner (`features/DECISIONS-ANSWERED.md` B50-10 to B50-18) and written: H1 to H3 in `F07b-view-facets-panel.md`; H5 to H9 in `F07c-filter-keys-and-quick-filters.md`; H4 in `F31-ai-filter.md`; H10 to H12 and H18 in `F08b-display-options-additions.md`; H13 to H17 in `F08c-insights-additions.md`. The coverage matrix below is the Dec 7 text and is not edited. The unit numbers suggested below were used where free (differences are listed in each document). Units are proposals, not counted. **Dec 8 2026 (batch 53):** the open F07b questions D-F07b-1, 2, 3, 4, 6 are decided (`DECISIONS-ANSWERED.md` B53-1 to B53-6).

Scope: the four round buttons at the top right of a Linear issue list or board (Filter, Display options, Insights, view side panel) and the card chips on the board. Reference product: Linear (glossary rule "Names: Linear first"). The Linear behaviour below is paraphrased from its public help pages (filters, display options, insights, custom views, board layout) and from the structure-only observation notes in `docs/review/linear-menu-audit/LINEAR-OBSERVED.md`.

Status words: **COVERED** = a feature doc or UI doc states it (API, data and a unit, or the UI contract). A row marked "(proposal)" is covered by a batch 33 proposal that still awaits owner approval. **PARTIAL** = something exists but a needed piece (API, data path, UI acceptance) is not written. **MISSING** = not found in the docs.

Unit ids quoted from `docs/tools/work-units/work-units.csv` (1,239 units at the time of writing).

## 1. Coverage matrix

Totals over the 69 rows: **43 COVERED, 12 PARTIAL, 14 MISSING.**

| Button | Covered | Partial | Missing |
|---|---|---|---|
| 1 Filter | 12 | 4 | 4 |
| 2 Display options | 11 | 3 | 3 |
| 3 Insights | 8 | 2 | 3 |
| 4 View side panel | 3 | 2 | 4 |
| Board card chips | 9 | 1 | 0 |

### 1.1 Filter (funnel)

Where Draqen specifies it: `docs/features/F07-filters-search-views.md` (called F07 below) sections 4 (AST), 8.4 (query language), 9.1 (components), 10 (units U02 to U29); filter keys per entity in `docs/data-model/04-planning-views-content.md` section 9.7; toolbar in `docs/features/F08-list-board-layouts.md` (F08) section 9.7.

| Id | Linear option | Status | Draqen citation or gap | Hand-over |
|---|---|---|---|---|
| FL-01 | Open the filter menu, key `F` | COVERED | F08 9.7 Toolbar and 9.9 key map (`F`); F07 9.1 `FilterBar` | |
| FL-02 | Several filters at once, results narrow | COVERED | F07 4.1 (keys in one object are ANDed) | |
| FL-03 | Advanced filter: nested AND/OR groups | COVERED | F07 4.1 (depth 6, 50 comparators), 9.1 `FilterBuilder`/`GroupNode`; unit F07-U19 | |
| FL-04 | Operators: is / is not, is any of, includes any / all / none, before / after | COVERED | F07 4.2 comparator table (`eq neq in nin null lt lte gt gte some every none`) | |
| FL-05 | Core fields: team, status, status type, assignee, creator, priority, labels, project, milestone, cycle, subscriber, title and content, estimate, due date and the created / updated / started / completed / canceled / archived dates | COVERED | data-model 04 9.7 issue key list; F07 4.3 (`cycle` current/next/previous, `assignee: me`), 4.6 registry | |
| FL-06 | Parent issue and sub-issue filters | COVERED | 04 9.7 keys `parent`, `children` | |
| FL-07 | Filter by relation type (blocked by, blocking, related, duplicate of) | PARTIAL | only `has_blockers` is in the key list (04 9.7); `issue_relations` is a compiler target (F07 3.1) but no per-type key | H6 |
| FL-08 | Filter by links (source) and by pull requests | PARTIAL | F20 interface `GitLinkReader` is annotated "list filter has PR" (`docs/features/F20-integrations-git-slack-teams.md` section 2.2) but there is no registry key, no AST semantics, no unit | H7 |
| FL-09 | "Added to cycle" (planned vs added after the cycle started) | MISSING | exists only as an insights slice (F08 `/issue-views/insights`, `slice: added_to_cycle`), not as a filter key | H8 |
| FL-10 | Filter by release | PARTIAL | `versions` (affects / fix) key exists; release (F11) as filter key is not listed although the Release display column is proposed (`docs/ui/issue-list-surfaces.md` 5) | H8 |
| FL-11 | Auto-closed filter | MISSING | F04 has auto-archive and auto-close rules but no registry key | H8 |
| FL-12 | Relative dates and calendar-day Today / Yesterday (is, is not) | COVERED | F07 4.4 (ISO durations, whole workspace-timezone day for `eq` on instants), 8.4.1 grammar (`today`, `yesterday`); saved views re-resolve on every run | |
| FL-13 | "No value" filters (no labels, no assignee) | COVERED | F07 4.2 (`null`, `none`, null-safe `neq`/`nin`) | |
| FL-14 | Quick filters: type a value (user, status, priority, label, cycle, project name) in the menu and get the condition directly | PARTIAL | `FieldPicker` is a fuzzy combobox over field names (F07 9.1) and `/filters/suggest` gives values per field, but searching values across all fields from one input is not specified | H5 |
| FL-15 | Filter with AI (natural language to filter) | MISSING | F07 1 puts semantic and natural-language search out of scope (hook `search.semantic`, entitlement `ai`); no NL-to-AST contract | H4 |
| FL-16 | Active filters reflected in the URL, shareable | COVERED | F08 3.4 (URL params `filter`, `group`, `sub`, `sort`, `layout`) | |
| FL-17 | Save a filtered list as a view (`Alt+V`, save icon after the first filter) | COVERED | F07 9.1 `SaveViewDialog`, `ViewHeader` (dirty chip, Save, Save as new); F08 9.9 | |
| FL-18 | Open a one-off list of issues by listing identifiers in the URL | MISSING | no route or spec found in F08 or `docs/ui/issue-list.md` | H9 |
| FL-19 | API filtering with the same model | COVERED | F07 1 (one AST for REST, views, rules, dashboards), 8.4 text language, conformance suite U10 | |
| FL-20 | Filter by initiative (computed through project and attached labels) | COVERED (proposal) | `docs/ui/issue-list-surfaces.md` 6a; F10 RULE-86, U-F10-86 | |

### 1.2 Display options (sliders)

Where: F08 sections 1, 3.4, 9.4, 9.6, 9.7 (DisplayMenu); schema `docs/data-model/04-planning-views-content.md` 9.8; additive v1.2 in `docs/ui/issue-list-surfaces.md` 5 (unit F08-U45).

| Id | Linear option | Status | Draqen citation or gap | Hand-over |
|---|---|---|---|---|
| DS-01 | Layout list / board, `Mod+B`, plus table, timeline | COVERED | F08 1, 9.9; schema `layout` (list, table, board, timeline, graph) | |
| DS-02 | Grouping: status, assignee, project, priority, cycle, label, label group, customer, status type | COVERED | 04 9.8 `group_by` and v1.2 (`status_type`, `label_group`, `agent`); F08 9.4 matrix | |
| DS-03 | Grouping by parent issue, team, release, SLA status | MISSING | not in the `group_by` list (04 9.8, F08 9.4, U45) | H10 |
| DS-04 | Group header total switchable between issue count and estimate sum | MISSING | F08 RULE-13 covers counts only; estimate sums exist for cycles in F11, not for list headers | H11 |
| DS-05 | Sub-grouping (rows in list, swimlanes on board), sticky headers, collapse | COVERED | F08 1, 9.4 (two levels), 9.7 `BoardView`, surfaces 3.2, 3.3 | |
| DS-06 | Ordering (status, manual, priority, created, updated, due date, link count) with reverse | COVERED | 04 9.8 `order_by` and v1.2 (`link_count`, `time_in_status`, ...); F08 9.6 sortable column | |
| DS-07 | Manual ordering | COVERED | F08 8.2 sort key, 8.3 reorder, RULE-27 | |
| DS-08 | Show sub-issues, nested sub-issues | COVERED | 04 9.8 `show_sub_issues`, `sub_issue_depth`, `nested_sub_issues`; F08 RULE-9 | |
| DS-09 | Show empty groups | COVERED | 04 9.8 `show_empty_groups` | |
| DS-10 | Display properties (ID, status, assignee, priority, SLA, project, due date, milestone, cycle, release, estimate, labels, links, customers, revenue, time in status, created, updated, PRs and commits) | COVERED (proposal) | surfaces 5 and unit F08-U45 add `creator`, `release`, `links`, `time_in_status`, `pull_requests`; the base catalogue F08 9.6 does not list them yet (doc drift, see H18) | H18 |
| DS-11 | Completed-issues window, show triage issues | COVERED (proposal) | surfaces 5 (`completed_window`, `show_triage`); F08-U45 | |
| DS-12 | Personal override, "Reset to default", `Shift+V` | COVERED | F08 3.4 precedence, `GET/PUT/DELETE /v1/views/{id}/me-display`, 9.9 | |
| DS-13 | "Set as default" for everyone, on any page including built-in tabs | PARTIAL | views carry `display` and edit needs `view.edit`; explicit "Set as default" for built-in team tabs and for workspace-wide defaults is not described as a user action | H12 |
| DS-14 | Board: hide and unhide columns, hide empty columns, drop into hidden column, WIP, collapse swimlane, move to top or bottom | COVERED | 04 9.8 `board.*`; surfaces 3.3; F08 9.8 (`Alt+Shift+Up/Down`), RULE-27 | |
| DS-15 | "Focus" grouping on My issues (priority-aware order of what to do first) | MISSING | F09 My issues has tabs (assigned, created, subscribed, ...) but no Focus grouping | H10 |
| DS-16 | Project and initiative views: group by lead, member, status, health, dates, initiative; order; completed window | PARTIAL | `projects.group_by` in 04 9.8 and F10 list params (`none, team, lead, status, health, priority`); no member, date or initiative grouping, no ordering or completed window spec | H12 |
| DS-17 | Timeline zoom week, month, quarter, year | PARTIAL | F08 9.7 `TimelineView` zoom is week, month, quarter; year missing | H12 |

### 1.3 Insights (bar chart)

Where: `docs/ui/issue-list-surfaces.md` 6; `docs/features/F08-list-board-layouts.md` `/issue-views/insights` (contract), D-F08-11, units F08-U42 and U43; `docs/features/F07-filters-search-views.md` unit U34 (`saved_views.insights`). All **after the first release**, tier Plus, flag `features.issueInsights`.

| Id | Linear option | Status | Draqen citation or gap | Hand-over |
|---|---|---|---|---|
| IN-01 | Panel in the view header, shortcut, fullscreen | COVERED (proposal) | surfaces 6 (`Shift+I`, fullscreen; `Mod+Shift+I` is a browser key); F08-U43 | |
| IN-02 | Measures issue count, cycle time, lead time, issue age | COVERED (proposal) | F08 insights enum `issue_count, cycle_time, lead_time, issue_age, time_in_status` | |
| IN-03 | Measures Effort (sum of estimates) and Triage time | MISSING | not in the measure enum | H13 |
| IN-04 | Slice and segment by any property | COVERED (proposal) | F08 insights `slice`/`segment` enum (19 slices incl. date axes) | |
| IN-05 | Bar chart with data table below, hover details | COVERED (proposal) | surfaces 6 "Chart and table"; accessible `grid` | |
| IN-06 | Scatterplot for time measures with percentile markers (25, 50, 75, 95), click a point to open the issue | MISSING | only a stacked bar and table are specified | H14 |
| IN-07 | Burn-up / cumulative flow over time with weekly or monthly steps | PARTIAL | F23 has a `flow` widget and `cycle_snapshots` rollups (`docs/features/F23-dashboards-analytics.md` 8.4) but D-F08-11 deliberately keeps insights live-query; no historical chart on an arbitrary view | H15 |
| IN-08 | Click a bar, segment or table cell to filter the view temporarily | MISSING | no interaction contract (a transient filter is also needed by H2) | H16 |
| IN-09 | Include archived issues, hide empty segment | COVERED (proposal) | surfaces 6 "Insights display options"; request `include_archived` | |
| IN-10 | Copy link, export CSV (Draqen adds Markdown and image) | COVERED (proposal) | surfaces 6 `...` menu | |
| IN-11 | Insight saved with the view | COVERED (proposal) | `saved_views.insights`, F07-U34, per-user override via `saved_view_user_state` | |
| IN-12 | Plan gating | COVERED (proposal) | entitlement `view_insights` (Plus); `docs/16-editions-and-plans.md` | |
| IN-13 | Insights on custom, team, project and cycle views | PARTIAL | request takes `view_id` or `spec`, but only the team issue page and saved views host the panel; project and cycle pages (F10, F11) are not specified | H17 |

### 1.4 View side panel (rectangle in circle)

Where: `docs/ui/issue-list-surfaces.md` 7 and `docs/review/linear-menu-audit/LINEAR-OBSERVED.md` (line "view details panel"); unit F07-U33 (`ViewDetailsPanel`). Mock status: `docs/review/stage1/MOCK-DOCS-ALIGNMENT.md` K-25 (details panel not built), `docs/review/ui-design/MOCK-TODO.md` M-MENU-22.

| Id | Linear option | Status | Draqen citation or gap | Hand-over |
|---|---|---|---|---|
| SP-01 | Header toggle; same slot as insights, mutually exclusive | COVERED | surfaces 6 ("same slot ... mutually exclusive") and 7; F08-U43 acceptance | |
| SP-02 | Header block: icon, name, favorite, description, visibility, owner | COVERED | surfaces 7; F07-U33, U32 (owner, move) | |
| SP-03 | Panel `...` menu (edit, copy link, export CSV, delete) | COVERED | surfaces 7 table; F07-U32, U33 | |
| SP-04 | Tabs listing values with a coloured dot, name and issue count (Assignees, Labels, Projects, Teams; the owner's screenshots also show Priority) | PARTIAL | the tabs are named in surfaces 7 as an observation; F07-U33 acceptance, the component list and the mock cover only icon, name, menu. No props, states, empty, loading or limits (B49-1: offered in both the side panel and the Insights panel; one shared component and endpoint; each placement can be hidden) | H1 |
| SP-05 | Per-value counts computed for the viewer's current filter | MISSING | no endpoint, no SQL, no response shape, no cap, no hidden-count rule (S1) (B49-1: offered in both the side panel and the Insights panel; one shared component and endpoint; each placement can be hidden) | H1 |
| SP-06 | Priority tab | MISSING | not listed anywhere (only Assignees, Labels, Projects, Teams) (B49-1: offered in both the side panel and the Insights panel; one shared component and endpoint; each placement can be hidden) | H1 |
| SP-07 | "See issues" on hover: filter the list to that value | MISSING | the phrase appears for initiative labels only (F10 RULE-85); no transient quick-filter contract for lists | H2 |
| SP-08 | Panel on team, project, cycle and label pages, not only on saved views | PARTIAL | surfaces 7 describes the custom view page only | H3 |
| SP-09 | Project and initiative view sidebars (leads, teams, projects, initiatives, health) | MISSING | no spec for project views (F10 list pages) | H3 |

### 1.5 Board card chips and columns

Where: F08 9.6 (column catalogue), 9.7 `BoardView`, surfaces 3.1, 3.3, 5; `board.card_fields` in 04 9.8.

| Id | Linear option | Status | Draqen citation or gap | Hand-over |
|---|---|---|---|---|
| CC-01 | Status columns with count, `+`, column menu, hidden columns | COVERED | surfaces 3.3; F08-U40 | |
| CC-02 | Priority icon | COVERED | F08 9.6 `priority` | |
| CC-03 | Due date chip | COVERED | F08 9.6 `due_date` | |
| CC-04 | Label pills | COVERED | F08 9.6 `labels` (max 3 plus `+n`) | |
| CC-05 | Project chip | COVERED | F08 9.6 `project`; surfaces 3.1; F08-U40 | |
| CC-06 | Cycle, estimate, sub-issue progress | COVERED | F08 9.6 `cycle`, `estimate`, `sub_progress` | |
| CC-07 | Linked pull request count (for example "2 PRs") | PARTIAL | `OpenPRCount` exists in F20 and `pull_requests` is a proposed column (surfaces 5), but there is no list-row field or sync-store count, and 9.6 has no entry | H18 |
| CC-08 | "Created <date>" | COVERED | F08 9.6 `created` (off by default; surfaces 3.1) | |
| CC-09 | Assignee avatar | COVERED | F08 9.6 `assignee` | |
| CC-10 | Chip visibility follows display properties and card fields | COVERED | 04 9.8 `board.card_fields`, `columns[].visible`; mock gap: `MOCK-DOCS-ALIGNMENT.md` K-23 | |

### 1.6 Missing item titles (14)

Filter by "Added to cycle"; Filter by auto-closed; Filter with AI; One-off issue list by identifiers in the URL; Group by parent issue, team, release, SLA status; Group header estimate-sum toggle; Focus grouping on My issues; Insights measures Effort and Triage time; Insights scatterplot with percentiles; Insights click-to-filter; Side panel facet counts (API); Side panel Priority tab; Side panel "See issues" quick filter; Project and initiative view sidebars.

## 2. Hand-over entries (PARTIAL and MISSING)

Numbering suggestion. The last feature doc is F30 (`docs/features/README.md`: "F00 to F30, S1"); F31 is the next free id. Almost every entry extends F07 (filters and views, last unit F07-U34) or F08 (issue list, last unit F08-U45) and should be written as a new section or addendum there, with new units after those numbers. Only H4 (AI) justifies its own doc (suggested **F31**, because it needs the `ai` entitlement and provider rules of F24 and F18). New units change the work-unit counts, so every unit below is a **proposal for the owner**; the writing session must not edit `docs/tools/work-units/work-units.csv` rows unless the owner approves. "Mobile" below means phone and tablet layouts as defined in `docs/ui/responsive-pwa.md`.

### H1 View side panel: facet counts (SP-04, SP-05, SP-06)
- **What Linear does.** The right-hand panel of a view lists the issues of the view grouped by a property, one tab per property. Each row shows a colour dot, the value name and how many issues of the view have it.
- **What Draqen has.** The panel shell, header and menu (`docs/ui/issue-list-surfaces.md` 7; F07-U32, U33). Tabs Assignees, Labels, Projects, Teams are only named. `POST /v1/issue-views/counts` (F08) counts tab badges, not values.
- **To decide and write.**
  - Data and API: a facet endpoint, for example `POST /v1/issue-views/facets` with `{view_id | spec, facets: [assignee|label|priority|project|team|status|cycle...]}` returning `[{key, label, color, count}]` plus `other` and `none` rows. Reuse the F07 compiler and viewer predicate (never the owner's predicate).
  - Which facets exist per entity (owner screenshots: Labels, Priority, Projects, Teams, probably Assignees), order (count desc, name asc), caps (top N plus Other, in the style of the insights caps), multi-value rule (a label count may exceed the total, F08 RULE-12).
  - SQL aggregation: one `GROUP BY` per facet over the compiled predicate, `LATERAL`/join for labels and assignees, index use, statement timeout, cache key (viewer, filter hash), and whether the local engine (ADR-012, F07 8.10) answers it for local-complete views.
  - Permissions and S1: hidden counts (security levels, private teams, customer-hidden labels) must not leak; reuse the F23 hidden-count envelope (`docs/features/F23-dashboards-analytics.md` 8.6) or exclude silently as F08 RULE-13 does. Atom `issue.read`.
  - UI: tab strip, row component, empty and error states, keyboard (roving tabindex), accessible names, i18n namespace, loading skeleton.
  - Performance: p95 budget at 1M issues (compare counts p95 < 60 ms in F08 11.4), refresh on filter change (debounce) and on realtime change.
  - Mobile: panel becomes a bottom sheet or a separate page.
- **Decided (B49-1, owner-stated Dec 7 2026).** The tabs (Labels, Priority, Projects, Teams, with counts and "See issues") appear in both the Insights panel and the view details side panel: one shared component, one aggregation endpoint, and a per-workspace (later per-view) setting or entitlement flag per placement so either can be hidden on request. The default is not decided (B49-2).
- **Suggested location.** F07 new section 8.12 (service) and 9.x (UI), units F07-U35 (API), F07-U36 (UI); contract fragment in `contract/views-search.yaml`.
- **Questions for the owner.**
  1. Is the panel part of the first release (the details panel is "first", insights is "after")?
  2. Facet list for issue views (Assignees, Labels, Priority, Projects, Teams, Status, Cycle?) and for project and customer views.
  3. Hide zero-count and hidden values, or show a "hidden" row (S1)?
  4. Placement default (B49-2, assistant proposal awaiting the owner): view details side panel on and Insights panel on. The placement itself is decided: owner-stated B49-1 offers the facet breakdown in both places.

### H2 "See issues" quick filter from the panel (SP-07)
- **What Linear does.** Hovering a row shows a link that narrows the list to that value; the narrowing is a temporary filter, not a saved change.
- **Has.** Filters in the URL (F08 3.4), dirty chip and "unsaved changes" (F08 3.4, F07 `ViewHeader`). F10 RULE-85 has "See issues" for initiative labels only.
- **Write.** Transient filter layer (AND with the view filter, shown as a chip, cleared by the chip's x or by leaving the view), its URL form, relation to "Save as new view", behaviour when a value has a hidden count, behaviour on the project and customer lists. Also used by IN-08 (insights click-to-filter): specify one mechanism.
- **Location.** F07 section 9 (UI) and F08 3.4; unit F07-U37 (proposal).
- **Questions.** Does the transient filter replace or add to an existing user filter on the same field? Is it allowed on shared views the user cannot edit (yes by default)?

### H3 Panel on other pages and project view sidebars (SP-08, SP-09)
- **Linear.** Issue view sidebars show assignees, labels and projects; project view sidebars show leads, teams, projects, initiatives and health. The panel is available on custom views and on team, project and cycle issue lists.
- **Has.** Panel only for custom (saved) views (surfaces 7). Project list in F10 has no side panel.
- **Write.** Which pages host the panel, what the panel shows when there is no saved view (team tab, project issues, cycle issues, My issues), the facet set per page, the project-view panel (aggregations over projects: lead, team, status, health, initiative), and the shared panel slot with insights (H17).
- **Location.** F08 section 9 (host), F10 section 9 (project views); units U-F10-93 and F08-U47 (proposals).
- **Questions.** Panel on My issues and inbox? Customer and guest visibility of the panel (suggest: never).

### H4 Filter with AI (FL-15)
- **Linear.** The user types a request in natural language ("issues assigned to me due next week"); the app turns it into filters on the current view.
- **Has.** One AST and a text query language with diagnostics and autocomplete metadata (F07 8.4, `POST /v1/filters/parse`); `search.semantic` hook behind entitlement `ai` (F07 1). Rules engine natural-language text appears in `docs/09-automation-rules-and-loops.md`.
- **Write.** Endpoint (`POST /v1/filters/from-text` returning an AST and a printed query, never executing), model and provider routing, prompt contract (the registry of F07 4.6 is the only vocabulary), validation through `filter.Validate` before display, no data sent beyond field names and visible option names, rate cost, audit, entitlement, failure messages, a "show the filter it built" confirmation, i18n, and offline behaviour (disabled).
- **Location.** New doc **F31** (proposal), small units: API, UI box in the filter popover, conformance and abuse tests.
- **Questions.** Is AI in scope for the self-hosted edition (bring-your-own key)? Which providers? May workspace data (label and project names) be sent to the provider?

### H5 Quick value filters (FL-14)
- **Linear.** Typing a value in the filter menu offers the matching condition directly (a user name gives Assignee, a priority word gives Priority).
- **Has.** Fuzzy `FieldPicker` (F07 9.1), `/filters/suggest` per field, local value options from the store.
- **Write.** A cross-field value search in the local engine: provider list by field (team, status, assignee, creator, priority, labels, project, cycle, milestone, subscriber, dates), ranking, which condition and operator are created, permission filtering, keyboard behaviour.
- **Location.** F07 9.1 extension, unit F07-U38 (proposal). **Questions.** None blocking; confirm it is wanted in the first release (small, UI only).

### H6 Relation-type filters (FL-07)
- **Linear.** Filter issues that block, are blocked by, relate to or duplicate others.
- **Has.** `has_blockers` key; relation table `issue_relations` as a compiler target.
- **Write.** Registry keys (`blocked_by`, `blocking`, `related_to`, `duplicate_of`, `has_sub_issues`), semantics with `some/none`, SQL emission (EXISTS, within the 8-EXISTS limit of F07 4.1), visibility of the other end of a relation (restricted issues must not leak), local engine support, query-language aliases, conformance cases.
- **Location.** data-model 04 9.7 key list (owner: F07), F07 4.6, 8.2.2; unit F07-U39 (proposal). **Questions.** Relation direction names in the UI (Linear first).

### H7 Link and pull-request filters (FL-08)
- **Linear.** Filter by link source (for example a support or chat tool) and by pull request presence.
- **Has.** F20 `GitLinkReader` (open PR count, merged PRs), `git_link` table and local index `byIssue`.
- **Write.** Registry keys (`has_pr`, `pr_count`, `pr_state`, `link_source`), SQL (EXISTS on `git_link` and attachment/link tables), sync-store aggregate so the local engine can evaluate without loading links, permission on repository visibility, and the same count feeding the card chip (H18).
- **Location.** F07 4.6 and 8.2.2, F20 section 2.2; unit F07-U40 (proposal), F20 unit for the aggregate. **Questions.** Which link sources count (git, chat threads, support tickets, attachments)?

### H8 Missing issue filter keys: added to cycle, release, auto-closed (FL-09, FL-10, FL-11)
- **Linear.** "Added to cycle" says whether the issue was planned (added before or just after the cycle began) or added later; plus release and auto-closed filters.
- **Has.** The `added_to_cycle` insights slice (F08); `versions` key; F04 auto-close and auto-archive rules.
- **Write.** Definition of "planned vs after" (Linear uses a 24 hour grace after the start; decide Draqen's), data source (`cycle_issue_history`-style rows or `planning_events`), new keys `added_to_cycle`, `release`, `auto_closed`, SQL, local engine support, backfill for existing rows, relation to insights (one definition shared).
- **Location.** data-model 04 9.7, F07 4.6, F11 (cycle history owner); units F07-U41 (proposal). **Questions.** Release filter by release or by version? Is "auto-closed" a flag on issues or an event?

### H9 One-off list of issues by identifiers in the URL (FL-18)
- **Linear.** A list of issue identifiers separated by commas in the URL opens a view with just those issues.
- **Has.** `ids` style fetch endpoints (F04), view `/items` (F07 8.8.2).
- **Write.** Route form (for example `/issues/DQ-1,DQ-2`), maximum length, handling of unknown, moved (`external_refs`) and hidden ids (no existence leak, F07 4.3), layout and display options used, that it is read-only and cannot be saved except through "Save as view", command-menu entry.
- **Location.** F08 section 1 (route list) and 9.2; unit F08-U46 (proposal). **Questions.** Cross-team lists allowed? Maximum count (suggest 100).

### H10 Extra grouping options and Focus (DS-03, DS-15)
- **Linear.** Group by parent issue (board only), team, release and SLA status; "Focus" grouping on My issues orders by what to do first.
- **Has.** `group_by` list, multi-valued rule and drop matrix (F08 9.4), v1.2 additions (`status_type`, `label_group`, `agent`).
- **Write.** For each option: source column, drop patch (parent change, team move dialog, release assignment, SLA is read-only), multi-valued behaviour, local engine and SQL `group_expr`, board-only restriction for parent grouping, visibility for teams the viewer cannot read. Focus: the ranking rule (suggest overdue, due soon, priority, started status) and that it is a My-issues-only synthetic group.
- **Location.** F08 9.4 and `docs/data-model/04-planning-views-content.md` 9.8; F09 for Focus; units F08-U48 (proposal), F09-U (proposal). **Questions.** Which of the four are wanted? Should team grouping replace the per-team page assumption for cross-team views?

### H11 Group header: count or estimate sum (DS-04)
- **Linear.** The number beside a group can be clicked to switch between issue count and total estimate.
- **Has.** Exact and capped counts (F08 RULE-13); estimate scale (`estimates.scale`); column `estimate`.
- **Write.** Display key (`group_total: count | estimate`), per-user override, SQL (`sum(estimate_points)` in the group count query, F08 8.4 #1), local engine, behaviour when the estimate scale is `none` (option hidden) and for unestimated issues, board column header, rounding of fractional scales.
- **Location.** F08 3.4, 8.4, 9.7; extend unit F08-U45 or add F08-U49 (proposal). **Questions.** Count only, or also time estimate?

### H12 "Set as default", project and initiative display options, timeline zoom year (DS-13, DS-16, DS-17)
- **Linear.** Display options can be saved as the default for all members on that page, and reset. Project and initiative pages have their own grouping (lead, member, status, health, start and target date, initiative), ordering, completed-project window and zoom (week to year).
- **Has.** Per-user override and view-level `display` (F08 3.4); project display schema `projects.{group_by, columns}` (04 9.8); F10 list params; timeline zoom week, month, quarter.
- **Write.** Who may set the default per scope (page default for built-in team tabs and workspace-wide pages: atom, audit, version), "Reset to default" semantics, project and initiative display schema (group, order, completed window), timeline zoom `year`, projection into `saved_views.display` or settings (`issues.list.*`, F08 R-F08-4).
- **Location.** F08 3.4 and 9.7; F10 section 9; data-model 04 9.8; units F10-U (proposal). **Questions.** May a team lead set the default for the team only? Is the project page default per workspace or per team?

### H13 Insights measures Effort and Triage time (IN-03)
- **Linear.** Effort sums estimates; triage time is how long an issue stayed in triage.
- **Has.** Measure enum and caps (F08 insights), `issue_events` status history, F23 measure definitions (lead, cycle).
- **Write.** Definitions (estimate points sum, unestimated rule, time-based scale), triage time source (triage enter and exit events, F09), chart type (bar for effort, scatter for triage time), enum additions to F08 and `schemas/insights.v1.json` (F07-U34), tests.
- **Location.** F08 insights contract, surfaces 6; extend F08-U42 or add a unit (proposal). **Questions.** Keep insights "after the first release"?

### H14 Insights scatterplot with percentiles (IN-06)
- **Linear.** Time measures use a scatterplot with markers at 25, 50, 75 and 95 percent and clickable points.
- **Has.** Measures and live aggregation; stacked bars only.
- **Write.** Response shape for point data (issue id, key, title, value, slice, segment) versus aggregated percentiles (`percentile_cont`), cap on points (suggest 2,000, sample above), visibility of titles (viewer predicate), chart component and accessible table alternative, zoom on percentile selection.
- **Location.** F08 insights contract and UI (U42, U43 extension); `docs/design-system.md` chart section. **Questions.** Percentiles only, or points too?

### H15 Insights burn-up and cumulative flow on any view (IN-07)
- **Linear.** A time-based chart of how work streams change, weekly or monthly, optionally including archived issues.
- **Has.** F23 `flow` and `burndown` widgets on rollups (`cycle_snapshots`, `daily_issue_level_counts`); D-F08-11 keeps insights live.
- **Write.** Decide data source: reconstruct from `issue_events` for the view predicate (costly) or restrict to rollup-backed scopes (team, project, cycle) and call F23. Cap, cache, history retention (F30 archive tiering), granularity.
- **Location.** F08 insights extension or F23 section 8.4; **Questions.** Accept limited scopes for the first version?

### H16 Insights click-to-filter (IN-08)
- **Linear.** Selecting a bar, segment, table row, column or cell temporarily filters the issue list to those issues.
- **Has.** Nothing for insights; F23 drill-down fragments exist for dashboards (`registry.Drill`, F23 8.4).
- **Write.** Mapping slice and segment keys to filter AST fragments (reuse the F23 drill table where it fits), the transient filter of H2, how Other and No value buckets map, URL form.
- **Location.** F08 insights UI (U43) plus H2. **Questions.** None beyond H2.

### H17 Insights on project, cycle and other pages (IN-13)
- **Linear.** The panel exists on custom views and on team, project and cycle views.
- **Has.** `spec` request body, panel slot on the team issue page.
- **Write.** Which hosts (project issues in F10, cycle issues in F11, My issues), default spec per host, saved insight storage on pages that have no saved view, shared slot with the details panel (H3).
- **Location.** F10 and F11 section 9, F08 insights. **Questions.** Is insights on cycles redundant with cycle charts (F11)?

### H18 Linked PR count on cards and documentation drift (CC-07, DS-10)
- **Linear.** Cards and rows can show the number of linked pull requests.
- **Has.** `OpenPRCount` and merged PR list (F20 2.2), `pull_requests` display property proposal (surfaces 5, F08-U45).
- **Write.** A denormalised per-issue count (`pr_count`, `open_pr_count`) or sync-store aggregate so lists do not query F20, its update path on `git_link` events, chip content (count only; state colour for merged), click target (open the Git links panel), permission (repository visibility), and update of the F08 9.6 column catalogue so it lists the v1.2 columns (`creator`, `release`, `links`, `time_in_status`, `pull_requests`). The base catalogue and the v1.2 table currently disagree. Also note mock gap K-23.
- **Location.** F08 9.6, F20 section 3 (data), F26 sync entities; unit F20-U (proposal) plus an edit of F08 9.6 (no count change). **Questions.** Show draft and closed PRs in the count?

## 3. How a new session starts

Read in this order:
1. `HANDOFF.md`, then `NEXT-SESSION-PROMPT.md` (state and working rules).
2. `docs/features/_CONVENTIONS-v2.md` and `docs/features/_TEMPLATE.md` (how a feature doc is written).
3. `docs/features/F07-filters-search-views.md` sections 1, 4, 8.2, 8.4, 9, 10 and `docs/features/F08-list-board-layouts.md` sections 1, 3.4, 8.4, 9, 10.
4. `docs/ui/issue-list-surfaces.md` (sections 5, 6, 7) and `docs/review/linear-menu-audit/LINEAR-OBSERVED.md`.
5. `docs/data-model/04-planning-views-content.md` 9.1, 9.7, 9.8; `docs/12-api-conventions.md` (filters, pagination); `docs/features/DECISIONS-ANSWERED.md` (batches 33 and 38 to 48) and `docs/glossary.md` (Linear names win).
6. `docs/review/stage1/MOCK-DOCS-ALIGNMENT.md` and `docs/review/ui-design/MOCK-TODO.md` for mock-ui gaps (K-23, K-24, K-25; M-MENU-21, M-MENU-22).

Rules:
- Ask the owner the questions above in batches of five before writing; record answers in `docs/features/DECISIONS-ANSWERED.md`.
- Write the sections inside the existing F07 and F08 docs where the entry says so; F31 only for H4 and only if the owner agrees. Each new section follows the template (API contract as OpenAPI fragment, data, permissions atom, events, rules, backend design, UI, units, tests).
- Do not change counts: new units are listed as proposals and tagged `after` or `first` only after the owner decides. Run `python3 docs/tools/work-units/build.py` and expect the unit count and 0 problems to match what the owner approved.
- Run `python3 docs/tools/naming-check.py` (Linear names first).
- Keep the repository public-safe: paraphrase Linear, no secrets, no employer names, no account ids, no absolute local paths (write `<DRAQEN_ROOT>`).
- One new unit per surface, viewer's predicate everywhere (never the owner's), S1 hidden-count rules respected, mobile and keyboard sections never skipped.
