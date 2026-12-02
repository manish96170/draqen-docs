# Linear menus and sub-menus, observed structure

- **Date:** Dec 2, 2026.
- **Method:** read-only observation in the owner's already-logged-in Chrome, in a NEW tab I opened (the owner's existing tabs were not touched). Menus were opened by keyboard (arrow keys) and by dispatching a context-menu event (the automation has no right-click tool). Nothing was clicked that changes data. Selecting two rows with the checkbox was local UI state and was cleared again. No setting, filter, view or display option was changed.
- **Sanitised:** no issue titles, ids, people, teams, projects, customers, labels or URLs recorded. Status names are given as `<status n>` with their number shortcut. Screenshots were saved outside the repo (system temp folder).
- **Caveat:** one workspace, one plan, one date. Menus depend on layout, team settings (for example Estimate is off here, so there is no Estimate item) and the item (for example "Move up" hides at the end of a group).
- Notation: `Key` = shortcut hint. `⇧` shift, `⌘` command, `⌥` option, `Ctrl` control. "then" = key sequence.

---

## 1. Issue row context menu (list layout)

Top level, in order. `|` marks a separator line. `▶` = has sub-menu.

Group A (properties)
1. Status `S` ▶
2. Priority `P` ▶
3. Assignee `A` ▶
4. Due date `⇧D` ▶
5. Labels `L` ▶
6. Project `⇧P` ▶
7. Cycle `⇧C` ▶
8. More properties ▶

Group B (relations)
9. Create related ▶
10. Mark as ▶

Group C (copy/convert/move)
11. Copy ▶
12. Convert to ▶
13. Make a copy… (no arrow, opens a dialog)
14. Move ▶
15. Open in ▶

Group D (follow)
16. Favorite `⌥F`
17. Subscribe `⇧S`
18. Remind me `⇧H` ▶

Group E
19. Delete `⌘⌫`

Notes:
- Each item has an icon on the left. Shortcut keys are drawn as small key caps on the right, the arrow is at the far right.
- Every top-level menu has a "Filter…" box (type to filter, focus is in it on open). Arrow keys move, Right opens a sub-menu, Left closes it.
- "Estimate" does not appear (estimates are off for this team). Inferred: it would sit in group A with `⇧E` (the shortcut sheet lists "Change estimate ⇧E").
- Right-click on a row that is part of a multi-selection gives a shorter menu (see section 4).

### 1.1 Status ▶
- Filter box: "Change status…". Type-to-filter.
- One row per workflow status of the team, each with a number shortcut: `<status 1>` … `<status 9>` = `1`…`9`, a few later ones without a shortcut, and `<triage status>` = `0` listed last. The current status shows a checkmark and is highlighted.
- Rows show the status icon and the name, shortcut at the right.
- Single choice (picking closes the menu).

### 1.2 Priority ▶
- Filter box: "Change priority to…".
- Rows: No priority `0`, Urgent `1`, High `2`, Medium `3`, Low `4`. Current has a checkmark.
- Single choice.

### 1.3 Assignee ▶
- Filter box: "Assign to…".
- Rows in order: "No assignee" `0`; `<me>` `1`; `<agent/app user>` `2`; then all workspace members in alphabetical order, each with an avatar or initials. Current assignee shows a checkmark. Members without an avatar show no initials.
- Number shortcuts only on the first rows. Single choice.

### 1.4 Due date ▶
- Filter box doubles as a date parser with the placeholder hint "Try: 24h, 7 days, Feb 9".
- Rows (no shortcuts): Custom… ; Tomorrow (with the date at right) ; End of this week (date) ; In one week (date) ; End of next cycle (date).
- Presets show the resolved date as a hint at the right. When a due date already exists, the preset list is the same (inferred; Remove due date is `⌘⇧D` per the shortcut sheet).

### 1.5 Labels ▶
- Filter box: "Change or add labels…".
- **Multi-select** with checkboxes (a checked box left of the colour dot). Picking does not close the menu (inferred from the checkbox style; Enter/Esc closes).
- Layout: the currently applied labels first (checked), then a "Suggestions" heading with a few suggested labels, then a "Team labels" heading with the full list (scrolls, colour dot + name). Grouped (parent) labels exist: the list can contain a group entry.
- No match in the filter box shows one row: `Create new label: "<typed text>"` ("Showing 1 item"). I did not choose it.
- Shortcut `L` opens it from the row.

### 1.6 Project ▶
- Filter box: "Add to project…".
- First row "No project" `0` (checked when none), then the team's projects (icon + name), long names are cut.
- Single choice.

### 1.7 Cycle ▶
- Filter box: "Move to cycle…".
- Rows: "No cycle" `0`; then cycles, each with a name or date label as the title and the date range as a hint, plus a state hint: "Current", "Upcoming", "Previous". Current-membership has a checkmark. Order: current, upcoming, further future, previous.
- Single choice.

### 1.8 More properties ▶
- Filter box: "Filter…". Rows:
  - Team `⌘⇧M` ▶ (nested: filter "Move to team…", one row per team with its short key, current team checked)
  - Release `⌥R` ▶ (nested: filter "Add to release…", empty here because no releases exist)
  - Add link… `Ctrl L`
  - Add customer request… `Ctrl R`
  - Add pull request…
  - Add document
  - Find suggestions
  - Rename… `⇧R`
- Nested sub-menus are two levels deep and keep their own filter box.

### 1.9 Create related ▶
- Rows: Issue… ; Sub-issue… `⌘⇧O` ; Parent issue… ; Blocked issue… ; Blocking issue…
- All end in "…" (open a dialog or creation flow). Not executed.

### 1.10 Mark as ▶
- Rows: Parent of… ; Sub-issue of… `⌘⇧P` ; Related to… `M then R` ; Blocked by… `M then B` ; Blocking… `M then X` ; Duplicate of… `M then M`.
- Chord shortcuts are shown as "M" key cap, "then", key cap.
- All open an issue picker. Not executed (hover/arrow only).

### 1.11 Copy ▶
Rows in order, with shortcuts:
- Copy ID `⌘.`
- Copy URL `⌘⇧,`
- Copy title `⌘⇧'`
- Copy title as link `⌘C`
- Copy issue as Markdown (no shortcut)
- Copy everything as Markdown `⌘⌥C`
- Copy git branch name `⌘⇧.`
- Copy as prompt `⌘⌥P`

### 1.12 Convert to ▶
- Rows: Project… ; Template… ; Recurring issue…

### 1.13 Move ▶
- Rows: Move to top `⌥⇧↑` ; Move up `⌥↑`. (Move down / Move to bottom are hidden because the row was the last of its group: inferred. The shortcut sheet lists them as `⌥↓`, `⌥⇧↓`.) These are manual-order moves, not team moves; team move is under More properties.

### 1.14 Open in ▶
- Rows: `<coding tool>` `1` ▶ (nested: "Choose a directory…") ; Configure coding tools…
- The tool list is configured per user in Settings.

### 1.15 Favorite / Subscribe
- No sub-menu. Favorite `⌥F`; Subscribe `⇧S`. (Not executed.)

### 1.16 Remind me ▶
- Filter box doubles as a parser with the hint "Try: 4 pm, 2 days, in 5 weeks…".
- Rows: An hour from now (date/time hint) ; In 3 hours ; This evening ; Tomorrow ; Next week ; A month from now ; Next cycle ; Custom…

### 1.17 Delete
- `⌘⌫`. No sub-menu. Not executed.

---

## 2. Group header context menu (list)
Right-click on a group header (for example a status group):
- Collapse
- Collapse all
- | (separator)
- Select all in group
- Hide group

Group header also has a hover "+" (create issue in group). The board layout has a column "…" (menu) and "+" at each column head, a column context menu "Select all in column", and a "Hidden columns" side list with per-column counts and a menu on some.

## 3. Row hover and selection
- On hover or when selected, a checkbox appears at the left edge of the row (select-without-opening). Nothing else appears inline; priority, status, assignee, labels and dates are clickable property chips in the row itself (inferred from clicks being the way to open the same pickers; not clicked).
- Selecting rows shows a floating bar at the bottom (see 4).

## 4. Bulk selection
- Floating bar at the bottom centre: text "`<n>` selected", a button "Actions" with the command key cap (opens the command menu scoped to the selection), an "Ask Linear" icon button, and a close (x) button ("Clear selected").
- The Actions menu is the command menu with a pill "`<n>` issues" above the search input "Type a command or search…" and the hint "Ask Linear Tab". Rows in order: Assign to… `A` ; Assign to me `I` ; Change status… `S` ; Change priority… `P` ; Add to project… `⇧P` ; Change or add labels… `L` ; Add to cycle… `⇧C` ; Add to release… `⌥R` ; Move to a different team… `⌘⇧M` ; Set due date… `⇧D` ; Copy issue IDs `⌘.` ; Copy issue URLs `⌘⇧,` (the list scrolls, more rows may be below).
- Right-click on a selected row gives a shorter row menu: Status, Priority, Assignee, Due date, Labels, Project, Cycle, More properties ▶ | Create related ▶, Mark as ▶ | Copy ▶ | Favorite, Subscribe, Remind me | Delete. No Convert to, Make a copy, Move or Open in.
- Selection shortcuts (from the sheet): `X` select, `Shift`+click range, `⌘A` all, `⌘⌥A` all in group, `Esc` clear.

## 5. Issue detail page
Header icon buttons: copy issue URL, copy issue ID, copy branch name, copy as prompt, and an "Issue options" `…` menu. Menu (order, with separators not captured; groups inferred from the row menu):
- Team `⌘⇧M` ▶
- Due date `⇧D` ▶
- Release `⌥R` ▶
- Add link… `Ctrl L`
- Add customer request… `Ctrl R`
- Add pull request…
- Add document
- Create related ▶
- Mark as ▶
- Remove ▶ (relation removal: appeared to list relation kinds; not reliably read, see section 12)
- Copy ▶
- Convert to ▶
- Make a copy…
- Apply template `⌘⌥T` ▶ (sub-menu not read, see section 12)
- Favorite `⌥F`
- Remind me `⇧H` ▶
- Subscribe `⇧S`
- Find suggestions
- Show description history
- Delete `⌘⌫`

Status, priority, assignee, label, project, cycle are set from the right-hand property panel, not from this menu. The property panel has "Add label" (a menu) and "Subscribe to issue" buttons. The `…` next to a sub-section opened by "Open menu" was not read.

Command menu on an issue page is scoped to the issue: Assign to… `A`, Assign to me `I`, Change status… `S`, Change priority… `P`, Move to project… `⇧P`, Change or add labels… `L`, Add to cycle… `⇧C`, Add to release… `⌥R`, Move to a different team… `⌘⇧M`, Set due date… `⇧D`, Copy issue ID `⌘.`, Copy issue URL `⌘⇧,` (more below).

## 6. Custom view (saved view) page
Breadcrumb `<team> › <view name>` with a favorite star and a `…` ("Issue view options") menu:
- Edit…
- Duplicate…
- Owner ▶ (filter "Filter…", list of workspace members)
- Move to ▶ (Personal / Workspace / `<team>` as scope choices; read as the third list, mild confidence)
- Subscribe ▶ (not read)
- Configure custom view Slack notifications…
- Copy link
- Export issues as CSV
- Delete

The right-hand "view details" panel has its own `…` menu with fewer rows: Edit… ; Copy link ; Export issues as CSV ; Delete. The panel shows: icon chooser, name, favorite toggle, description, Visibility, Owner, then tabs "Assignees / Labels / Projects / Teams" with a count per value.

Header icon buttons (right): Filter (funnel), Display options, view insights (chart), view details panel toggle. Shortcut for insights `⌘⇧I` (tooltip "Close view insights ⌘ ⇧ I").

Tabs on team issue pages (Active / Backlog / All issues / custom view): right-click on a tab gives only "Copy link", and on some "Favorite page" too.

## 7. Sidebar item context menus
- Favorite view or document item: Copy URL ; Move to ▶ (folders) ; Remove favorite. Hover shows an "x"-style "Remove favorite" button at the item's right.
- Favorites folder (right-click or "Folder menu" button): Copy URLs ; Rename ; Remove folder. Folder header also has a "create new folder" button next to "Favorites".
- Section headers (Favorites, Workspace, Your teams): Releases ; Customize sidebar…
- Workspace links (Projects, Views, My issues, Teams, Members, etc.): Visibility ▶ ; Customize sidebar… ; Copy link.
- Inbox link: Mark all as read ; Visibility ▶ ; Badge ▶ ; Customize sidebar… ; Copy link.
- Team header (right-click or "Team menu"): Favorite `⌥F` ; Team settings ; Copy URL `⌘⇧,` ; Open archive ; Subscribe ▶ ; Configure Slack notifications… ; Leave team.
- Team sub-links (Issues, Cycles, Projects, Views): "Copy link".
- Workspace menu and Help menu (`?` opens Help): Docs ; Contact us… ; Keyboard shortcuts `⌘/` ; Linear status ; Download apps ; Settings `G then S` ; Slack community ; What's new (with a few recent changelog entries) ; Full changelog.
- Not read: Visibility and Badge sub-menu items, Subscribe sub-menu, project items (no project is in this sidebar).

## 8. Display options popover
Opened from the header slider icon. Top to bottom:
- Layout toggle: List | Board (Timeline is not offered in this view type).
- Grouping: dropdown + a "Group ordering" direction button. Choices: No grouping, Status, Status type, Assignee, Agent, Project, Priority, Cycle, Label, Label group, Customer.
- Sub-grouping: dropdown. Choices: No grouping, Status, Assignee, Agent, Project, Priority, Cycle, Label, Label group, Customer (no "Status type").
- Ordering: dropdown + a direction button. Choices: Manual, Title, Status, Priority, Assignee, Agent, Estimate, Updated, Created, Due date, Link count, Time in status, Customer count, Customer revenue, Important count.
- Order completed by recency: toggle.
- (separator)
- Completed issues: dropdown. Choices: All, Past day, Past week, Past month, Current cycle, None.
- Show sub-issues: toggle.
- Show triage issues: toggle.
- (separator)
- "List options" heading
  - Nested sub-issues: dropdown. Choices: Show all, Show matching, Hide.
  - Show empty groups: toggle.
- Display properties: pill toggles (on/off chips): ID, Status, Assignee, Creator, Priority, Project, Due date, Milestone, Cycle, Release, Labels, Links, Customers, Customer revenue, Time in status, Created, Updated, Pull requests and commits. (Estimate is hidden when estimates are off.)
- Board layout options differ (not opened, because switching layout would change the view). Shortcut: `⇧V` shows display options.
- Dropdown lists have no filter box. They are single choice.

## 9. Filter menu (top level, names only)
The "Add filter" or funnel button opens a list with a type-ahead filter:
- AI filter
- Advanced filter
- Status ▶
- Status type ▶
- Assignee ▶
- Agent ▶
- Agent Session ▶
- Creator ▶
- Priority ▶
- Labels ▶
- Relations ▶
- Triage Intelligence ▶
- Dates ▶
- Project ▶
- Project properties ▶
- Initiative ▶
- Cycle ▶
- Added to cycle ▶
- Customers ▶
- Subscribers ▶
- External source ▶
- Auto-closed (toggle row, no arrow)
- Content ▶
- Links ▶
- Template ▶

(Presumably more rows depend on team features; estimate, release and parent-issue categories were not in this list. Sub-menus not opened.)

## 10. View insights side panel
Opened from the chart icon in the header (replaces the details panel; same slot).
- Title: "`<n>` issues" with icon buttons: Expand to fullscreen, Insights display options, and a `…` menu.
- Three dropdowns: **Measure**, **Slice**, **Segment**.
  - Measure: Issue count, Cycle time, Lead time, Issue age, Time in status (a last row with an arrow, a nested group, not opened).
  - Slice: Status, Status type, Assignee, Agent, Agent session, Creator, Priority, Label, Label group (▶ nested), Customer, Template, External source, Project, Initiative, Project label, Cycle, Added to cycle, Created date, Completed date, Canceled date, Started date, Due date, Burn-up.
  - Segment: No Value, Assignee, Agent, Agent session, Creator, Priority, Label, Label group (▶), Customer, Template, External source, Project, Initiative, Project label, Added to cycle.
  - These dropdowns have a "Showing all items" status line (type-to-filter list).
- Chart: stacked bar chart by slice, coloured by segment, y-axis count, legend row of slice names under the bars.
- Below the chart: a table with a first column of slice values (plus an "Across all …" total row), a measure column, then one column per segment value (with its icon). Columns scroll sideways.
- `…` menu: Copy link ; Copy insights as Markdown ; Copy insights as image ; Export insights as image… ; Export insights as CSV ; Insights documentation ; Refresh.
- Insights display options popover: "Show archived issues" (checkbox) ; "Hide `<empty segment name>`" (checkbox, for example "Hide No Priority").
- Bottom: "Save current insight" button (not clicked) and, in a saved view, a text link "Set default for everyone" (not clicked).

## 11. Keyboard shortcut overlay and command menu
- `?` opens the **Help menu** (not the shortcut list). The overlay is "Keyboard shortcuts", opened by `⌘/` or from Help. It is a dialog headed "Keyboard Shortcuts" with groups in this order: **General**, **Navigation**, **Issues**, **Projects**, **Initiatives**, **Documents**, **List / Board**, **Timeline** (and possibly more below).
  - General: open command menu `⌘K`; save or submit `⌘Enter`; send comment `Enter`; back `Esc`; open search `/`; help `?`; keyboard shortcuts `⌘/`; switch workspace `O then W`; log out `⌥⇧Q`.
  - Navigation: toggle left sidebar `[`; toggle right sidebar `]`; open issue `O then I`; open parent issue `⌘⇧↑`; go to team `Ctrl⇧1-9`; go to inbox/Agent/my issues/triage/drafts/active/backlog/team archive/all issues/cycles/automations/current cycle/upcoming cycle/projects/reviews/settings/initiatives/dashboards/customers by `G then <letter>`; open favorite/project/cycle/user/team/view/document/initiative/customer by `O then <letter>`; open link from last toast `⌘⌥O`; dismiss all toasts `⌘⌥X`; show display options `⇧V`.
  - Issues: new issue `C`; from template `⌥C`; full screen `V`; assign `A`; assign to me `I`; apply template `Ctrl⌥⇧T`; labels `L`; status `S`; priority `P`; estimate `⇧E`; due date `⇧D`; remove due date `⌘⇧D`; rename `⇧R`; focus description `Ctrl⇧I`; favorite `⌥F`; remind `⇧H`; move team `⌘⇧M`; delete `⌘⌫`; restore `#`; subscribe `⇧S`; manage subscribers `⌘⇧S`; blocked `M then B`; blocking `M then X`; related `M then R`; duplicate `M then M`; link URL `Ctrl L`; copy id `⌘.`; copy branch `⌘⇧.`; copy URL `⌘⇧,`; copy title `⌘⇧'`; copy as Markdown `⌘⌥C`; copy as prompt `⌘⌥P`; create sub-issue `⌘⇧O`; add to cycle `⇧C`; add to project `⇧P`; add to milestone `⇧M`; set parent `⌘⇧P`; open sub-issue `⌘⇧↓`; toggle links section `Ctrl⇧L`.
  - Projects: new project `N then P`; status `P then S`; initiatives `P then N`; lead `P then A`; members `P then M`; teams `P then T`; labels `P then L`; start date `Ctrl⌥S`; target date `Ctrl⌥D`; favorite `⌥F`; remind `⇧H`; updates `⌘U`; new update `⌘⇧U`; copy id/URL/title.
  - Initiatives: owner `N then O`, target date, favorite, remind, updates, copy.
  - Documents: new document `N then D`.
  - List / Board: peek `Space`; open `Enter`; select `X`; select all in group `⌘⌥A`; select all `⌘A`; clear `Esc`; toggle layout `⌘B`; copy page URL `⌘⇧C`; move `↑↓←→` or `J/K`; shift+click range; reorder `⌥↑`, `⌥↓`, `⌥⇧↑`, `⌥⇧↓`; move column `⌥←`, `⌥→`; collapse row `T`; collapse all `⌥T`.
- **Command menu `⌘K`**: single input "Type a command or search…" with "Ask Linear Tab" hint at the right. Content is context-scoped:
  - On a team overview page, group headings in order: (context rows) "Add document to team overview…", "Add section…" ; **Issues** (Create new issue… `C`, Create issue in fullscreen… `V`, Create new issue from template… `⌥C`, Create new label…) ; **Projects** (Create new project… `N then P`) ; **Documents** (Create new document in… `N then D`, View recently deleted documents) ; **Views** (Create view…) ; **Initiatives** (Create new initiative… `N then I`) ; **Team ⋅ `<team>`** (Favorite team `⌥F`, Copy team title `⌘⇧'`, Copy title as link `⌘C`) ; **Customers** (Add customer request… `Ctrl R`, Create new customer…) ; **Filter** (Search workspace…) ; **Template** (Edit a template…) ; **Templates** (Create new issue / document / project template…) ; **Integrations** (Sync issues to Google Sheets) ; **Favorites** (Create new folder…) ; **Navigation** (Open reviews… `O then R`, Open last viewed issue, Open issue… `O then I`, Open team… `O then T`, Open team archive… `G then X`, Open project… `O then P`, Open initiative… `O then N`, Open favorite… `O then F`, Open cycle… `O then C`, Open issue label… `O then L`, Open user… `O then U`, Open view… `O then V`, Open document… `O then D`, Open customer… `O then Q`, Go to advanced search `/`, Go to inbox `G then I`, Go to pulse `G then F`, Go to Agent `G then J`, Go to my issues `G then M`, Go to reviews `G then R`, Go to drafts `G then D`, Go to active issues `G then A`, Go to triage issues `G then T`, Go to backlog `G then B`, Go to all issues `G then E`, Go to cycles `G then C`, Go to upcoming cycle `G then W`, Go to current cycle `G then V`, Go to projects `G then P`, Go to initiatives `G then N`, Go to views `G then U`, Go to customers `G then Q`, and more).
  - On an issue page the menu opens with the issue actions group first (see section 5). With selected rows it opens with the bulk action list (section 4), under a pill "`<n>` issues".

## 12. Not observed, or low confidence
- Right-click as a mouse gesture is not available in the automation. A synthetic context-menu event gave the same menus as the native gesture would (the menus matched the keyboard-opened ones), but hover-only visual states (tooltips, hover reveals) were not exercised except the left checkbox.
- Board layout card context menu: the first attempt opened a column menu "Select all in column" only; the card menu was not read. Switching the layout to board in a list view would change a view setting, so display options for the board layout were not opened.
- Issue detail page: sub-menus "Remove" and "Apply template" could not be read reliably (key timing lag), and the property-panel menus were not opened. "Subscribe" sub-menus (team, view) were not read.
- Mark as / Create related items open pickers; not triggered, to avoid creating or changing relations.
- Filter menu sub-menus (value pickers per category), the Visibility and Badge sub-menus, Insights nested groups (for example cycle time options), group-by "Label group" nested items, and Estimate (no estimates on this team) were not opened.
- Project, initiative, cycle and document pages' own context menus were not visited. Only issue lists and one saved view were used.
- Anything that may execute on click was never clicked. Two accidental Escape presses on a page without an open menu navigated my own tab to the team overview; no data changed. The tab was closed at the end.
