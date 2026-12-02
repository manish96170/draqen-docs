# Linear initiatives, observed structure

- **Date:** Dec 3, 2026.
- **Method:** read-only observation in the owner's logged-in Chrome, in a NEW tab I opened and closed at the end (existing tabs not touched). I opened pickers and menus and read them (DOM text and ARIA attributes). I never selected an option, never confirmed, never saved, and pressed Escape after each one. No filter, view or display option was changed.
- **Sanitised:** no initiative, project, team, person or customer names; no ids or URLs. Placeholders are used. No screenshot is kept in the repo (one attempted screenshot was not needed).
- **Caveat:** one workspace, one paid plan (not Enterprise), one date. The workspace has only a few initiatives, so rules that need data (nesting, multiple parents, a project in several initiatives) could not be seen with real examples.

## 1. Can one project belong to more than one initiative?

**Answer: YES (observed in the UI, not proven by an example).**

Evidence:
- A project page's right-hand property panel has a section titled **"Initiatives"** (plural). It lists the linked initiatives by name, followed by a button **"Add initiative…"**. The button stays after one initiative is already linked, which only makes sense if more can be added.
- The project's top property row also has a button "Change project initiatives" (plural). The command-menu shortcut for it is `P then N`.
- Opening the "Add initiative…" picker showed a list box with the ARIA attribute `aria-multiselectable="true"`. Each option exposes `aria-checked`. The picker has a type-to-filter box ("Showing all items").
- Picker layout: the project's current initiative(s) appear first, checked (with a status label next to it, e.g. "Active"). Below, ALL initiatives are listed again (the linked one still shown, checked), including ones in status "Proposed". Unlinked ones are unchecked. So it is a checklist, not a single-choice list.
- Initiatives of every status (Proposed and Active were present) are offered; I saw no filtering by status.
- Project activity log wording: "`<person>` added initiative `<initiative>` · `<date>`".

Not observed:
- I did not see a project that actually belongs to two initiatives (each project seen had one).
- Rules text: I saw NO hint such as "cannot link to an initiative and its ancestor", and no disabled or greyed rows. The workspace has no nested initiatives, so any ancestor rule could not trigger. Rule about ancestors: UNDETERMINED.
- Whether picking an option closes the picker, or whether it toggles in place: not tested (no selecting).

## 2. Initiatives list page (`Initiatives`)

- Left sidebar: workspace link "Initiatives" under the Workspace group. Shortcut to go there `G then N` (from the earlier shortcut audit).
- Header: title "Initiatives", button "New initiative" (shortcut `N then I`, earlier audit).
- Tabs (saved-view-like tabs): **Active**, **Planned**, **All initiatives**. These look like built-in tabs; I did not see a place to create a custom saved view of initiatives on this page, and I did not look for a "+". UNDETERMINED for custom initiative views. (The initiative's own page does have "Add new view", see section 3.)
- Header controls: "Add filter", "Display options", "Open sidebar" (details panel).
- Columns (sortable, "Order by"): Name, Status (only on All initiatives), Priority, Owner, Lead team, Target (date), Projects, Health, Active Projects.
- A row shows: checkbox, icon chooser, name, short summary line (the first line of the description), status chip, priority chip, owner (or "Unassigned"), lead team (or "No lead team"), target date, a projects count text, and an updates indicator.
- Rollup wording in the row (the Projects control): "**`<n>` of `<m>` projects completed. Click to view projects.**" For an initiative with no projects: "0 of 0 projects completed."
- Updates indicator wording: "There are no updates for this initiative".
- Filter menu categories (top level): AI filter, Advanced filter, Status, Priority, Owner, Creator, Lead team, Contributing teams, Labels, Health, Dates, Title & summary. (Sub-menu values not opened.)
- Display options: the popover I read exposed only "Display properties" chips: ID, Description, Owner, Status, Lead team, Contributing teams, Priority, Health, Projects, Active projects, Target date, Created, Updated, Completed, Labels. (Layout, grouping and ordering controls, if any, were not captured by my text read. UNDETERMINED.)

## 3. Initiative page

- Breadcrumb "Initiatives › `<initiative>`". Header: favourite switch, "Initiative actions" menu, "Copy page URL", "Setup initiative notifications", "Add project".
- Page tabs: Overview, Activity, Projects, and "Add new view" (so views can be added per initiative page; not opened).
- Right panel toggle: "Open Initiative details".
- Overview body: icon, name, summary, then a property row: **Status**, **Priority**, **Owner**, **Lead team**, **Target date**, "Add property…". Then "Write first initiative update", description, then a "Projects" list.
- Projects list on the initiative page: grouped by project status (headings "In Progress", "Backlog" seen), with a per-group collapse and a per-group "Create new project" menu. Columns: name, health, priority, lead, target date, status, and a progress percentage per project (e.g. "71%"). Header buttons: Display options, "Add a project".
- "Add property…" menu rows: **Labels** (shortcut `N then L`, has a sub-menu) and **Add document or link…**. No "Visibility", "Private" or "Parent initiative" row was offered.
- "Add project" menu: **Create new project…** (`N then P`) and **Add existing projects…**.
- "Initiative actions" menu rows: Copy ▶ ; Favorite `⌥F` ; Subscribe ▶ ; Remind me `⇧H` ▶ ; New initiative update… `N then U` ; Change update schedule… ; Configure Slack notifications… ; Show description history ; Show updates and activity `⌘U` ; Export projects as CSV ; Delete.
  - There is no "Add sub-initiative", "Set parent", "Make private" or "Archive" row in this menu on this plan.
- Details side panel ("Properties" section): Status ; Priority ; Owner ; Lead team ("Add lead team" when empty) ; Target date ; Labels ("Add label") ; then **Progress** (a chart with start and end date labels) ; **Health** (tabs or sections "Status", "Teams", "Leads", with hint "No update expected" and a count of projects) ; **Activity** ("See all", entries like "`<person>` created the initiative · `<date>`").

### 3.1 Status values (picker, single choice, number shortcuts)
Proposed `1`, Planned `2`, Active `3`, Completed `4`, Canceled `5`. Filter box hint "Showing all items", shortcut `S`. So initiative statuses are a FIXED 5-value list here (not categories with custom values; I did not see an "Add status" row).

### 3.2 Priority (single choice)
No priority `0`, Urgent `1`, High `2`, Medium `3`, Low `4`. (Same as issue priority.)

### 3.3 Lead team picker (single choice, plus a group)
Rows: "No lead team" `0`, then a group "Contributing teams" (teams linked via the initiative's projects; shown with no extra text), then "Your teams" (the user's teams). So the lead team is chosen from teams, and "Contributing teams" is derived from the initiative's projects.

### 3.4 Labels
Initiative labels exist (property "Labels", "Add label", shortcut `N then L`, workspace setting "Initiative labels" from the settings audit). Label picker contents not opened.

### 3.5 Private / team visibility
- NOT observed. No "Visibility", "Private" or "Team" property or menu row on the initiative page or in Add property.
- Evidence from the settings audit (earlier file): initiatives are hidden from guests; "Workspace initiatives" creation is a permission; a team setting can "hide initiatives in the team sidebar". The "lead team" property is the only team link seen on the page. Per-initiative private visibility: UNDETERMINED.

### 3.6 Sub-initiative nesting and multiple parents
- NOT observed: no parent or child affordance anywhere (no "Add sub-initiative" in the page, menu, or Add property; the list showed no indentation or expander).
- The settings audit recorded that sub-initiatives are an Enterprise-only plan feature. This workspace is on the lower tier, so the feature is plausibly hidden. Multiple parents and the ancestor rule: UNDETERMINED.

### 3.7 Health and progress wording
- List row: "`<n>` of `<m>` projects completed. Click to view projects."
- Column "Health" and "Active Projects" exist; "Order by Health" exists. Health values themselves were not shown (no updates posted): empty state "There are no updates for this initiative", side panel "No update expected", and "Write first initiative update" button.
- Initiative page project rows show a per-project percent and an updates cell whose empty text is "No updates. Click to write update."
- Initiative side panel has a "Progress" chart and a "Health" section split by Status, Teams, Leads.
- The set of health values (for example on track, at risk, off track): NOT observed.

## 4. Project page: initiative-related facts (only what is relevant)
- Sidebar "Initiatives" section: linked initiatives listed by name, then "Add initiative…".
- Project page breadcrumb starts with the linked initiative (a link) when one exists; with several initiatives the breadcrumb behaviour was not observed.
- The project page properties in the top row: status, priority, lead, members, target date, teams, initiatives, "Add property…".
- Project sidebar: Status, Priority, Lead, Members, Dates (start, target), Teams, Slack, Initiatives, Labels; then Milestones, Progress ("Scope", "Completed", tabs Assignees / Labels / Cycles), Activity.

## 5. Summary table

| Question | Result |
| --- | --- |
| One project in several initiatives | YES by UI evidence: multi-select picker (`aria-multiselectable`), checked rows, "Add initiative…" stays after linking. No live example. |
| Ancestor rule text | Not shown; UNDETERMINED (no nested initiatives here) |
| Initiative status values | Proposed, Planned, Active, Completed, Canceled (fixed five, single choice) |
| Priority | None, Urgent, High, Medium, Low |
| Labels | Yes, property + workspace labels; contents not opened |
| Lead team | Single team, picker has "No lead team", "Contributing teams", "Your teams" |
| Private / team visibility | Not observed |
| Saved views of initiatives | Built-in tabs Active / Planned / All initiatives; custom list views UNDETERMINED; initiative page has "Add new view" |
| Sub-initiatives / multiple parents | Not observed, plan-gated (UNDETERMINED) |
| Rollups | "`n` of `m` projects completed"; per-project percent; progress chart; health (values not seen) |

## 6. Not observed
- Any live example of a project in two initiatives; selecting behaviour (toggle vs close); the filter value lists (Status, Health); the Label picker; list layout/group/order controls; custom saved views for initiatives; health values; visibility options; sub-initiative UI; the project-in-initiative removal action.
- Two stray points: the initiative detail panel was left open or closed per workspace memory (a local UI toggle, not data), and my tab was closed at the end.
