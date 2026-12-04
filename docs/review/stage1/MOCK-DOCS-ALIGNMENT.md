# Mock to documentation alignment report (Draqen Stage 1 Review)

Date: Dec 4 2026 (revised Dec 4 2026, see Revision). Scope: documentation only. Nothing in the mock, the UI scaffold, production code or migrations was changed. Paths: docs are relative to `docs/`; mock files are relative to the mock repo root (`<DRAQEN_ROOT>/draqen-mock-ui`); the UI scaffold is `<DRAQEN_ROOT>/draqen-ui`.

**Reading rule for the whole report: a mock interaction is NOT an approved product requirement.** A mock screen becomes a requirement only if a spec or an owner decision says so. "Deferred" is not "cancelled". No owner decision was invented here; where a decision is only described in a doc as "decided by the assistant on the owner's delegation", that is reported as such and classified Proposed.

## Revision (stale-base correction)

The first version of this report compared the docs with a **stale local checkout** of the mock repo: local `main` at `2467ace`, which was 9 commits behind `origin/main` (`5449a71`). The issue-menu commit `bed117d` **is an ancestor of `origin/main`** (`origin/main` is `bed117d` plus two commits that change only `.gitignore`, `README.md` and `SECURITY.md`), so `review/ui-design/MOCK-TODO.md` ("built in `draqen-mock-ui` main `bed117d`") was right and the first version was wrong on these points. This revision redoes the whole mock side against a clean `git archive` export of `origin/main` `5449a71` (fetched read-only; the owner's checkout was not touched). Changes:
- Rows K-01 to K-25: mock state `branch` is now `main` (K-25 `partial`); the 21 rows that matched the spec change alignment from "Docs ahead of mock" to Aligned; K-21, K-23 and K-25 stay "Docs ahead of mock" (documented deviations); K-24 stays Contradiction. Classification of all K-01 to K-25 is unchanged: they are proposals awaiting owner (batch 33), and a mock interaction is not an approved requirement.
- Row C-01 is retracted (it was caused by the stale base). F-01 and section 4 use the `origin/main` numbers (303 tests, 163.1 KB gzip, 145 kit components, 114 inventory rows).
- Row K-29 and K-30 changed (several chords are now bound; `shift+o` is no longer global). Row I-05 follows B39-6 (h): the shared label mechanism is owner-approved (see I-05, I-09).
- Initiative rows (M-INIT-1 to M-INIT-10) were re-checked on `origin/main`: the 9 commits between `2467ace` and `origin/main` touch none of the initiative, roadmap, project-sidebar, settings-nav or seed files, so none of M-INIT-1 to M-INIT-10 is built (unchanged).
- Counts in section 8 are recomputed from the final tables by script.
- The correction log `REVIEW-FIXES.md` (its former part 2, ids renumbered by +25) already corrected the docs side of several rows here (MOCK-TODO status paragraph and rows 1, 2, 11, 16, F29-mock-coverage localStorage line, the regenerated `13-ui-pages-inventory.md`, the dangling spec references); those rows now say so.

## 1. Method and legend

### 1.1 What was compared
- **Mock, one state.** `origin/main` at `5449a71` of the `draqen-mock-ui` repository, exported with `git archive` into a temporary folder (the owner's checkout was only fetched, never modified). It contains the batch 33 issue-menu work (`bed117d` is an ancestor). The first version of this report used a stale local `main` (`2467ace`); see the Revision note. Docs read are the current working tree of this review branch.
- **Docs.** `ui/*.md`, `13-ui-pages-inventory.md`, `review/ui-design/*` (MOCK-TODO, DECISIONS-NEEDED, RESOLUTION), `review/linear-menu-audit/*`, `features/F29-mock-coverage.md`, `features/F29-code-reviews.md`, feature docs F05/F08/F10, `design-system.md`, `i18n-keys.md`, `08-keyboard-shortcuts.md`, `glossary.md` ("Names: Linear first"), and `features/DECISIONS-ANSWERED.md` batches 12, 26 to 28, 33 to 39.
- **Depth.** Route and surface level: does the page or interaction exist in the mock, which spec covers it, do titles and names match, and do the specific areas of section 3 behave as specified. Field-by-field fidelity of every page was NOT checked; where a row says Aligned it means route, title, spec link and the main features named in the spec agree. The UI scaffold (`draqen-ui`, 101 source files, no `.tsx`) was only read for its budget files.
- **Mock evidence rule.** The docs themselves say the mock is evidence for look and keyboard feel only (`review/ui-design/MOCK-TODO.md` line 1, owner decision N14).

### 1.2 Alignment status (one per row)
Aligned | Mock ahead of docs | Docs ahead of mock | Contradiction | Mock-only behaviour | Not covered by mock.

### 1.3 Classification (one per row)
Owner-approved | Proposed / awaiting owner approval | Superseded decision | Deferred to a later release | Explicit non-goal | Missing specification | Mock-only behaviour | Implemented | Partially implemented | Not implemented | Not verified.

How a row gets its single classification: if the item has a decision status in the docs, that status is used (the layout of an owner-approved feature is often only a proposal; the row says so in the text and takes the status of the part the row is about). A row about something that exists only in the mock, or whose only substance is the state of the mock, is **Mock-only behaviour**: the mock is evidence for look and keyboard feel and never a requirement and never product code (decision N14). The brief's labels Implemented and Partially implemented are reserved for verified product code (`draqen-api`, `draqen-ui`), which this report did not examine, so no row of this file uses them; the build state of the mock is the separate **Mock state** column (`main`, `partial`, `none`). A row about a contradiction between documents takes the status of the decision at issue (Section 7 has its own Classification column).

### 1.4 Mock state column
`main` = built on mock `origin/main` 5449a71. `partial` = partly built there. `none` = not built there. `n/a` = not a mock feature. (A state `branch` existed in the first version of this report and no longer applies.)

## 2. Inventory

Row = one route family, screen or major interaction. Columns: id | mock location | spec doc(s) | alignment | classification | mock state | action. Action vocabulary: **document** (add or fix docs), **mark mock-only**, **owner question**, **fix mock later** (code session, not now), **none**.

Counts in section 8 are per row of this section, not per route. The mock inventory (`src/pages/inventory.js` on `origin/main`) has 114 rows (checked by script against the page folders): 101 have their own `page.jsx`, 12 redirect through `src/pages/aliases.js`, 1 is a stub (`instance-console`). 113 are covered by the route-family rows R-01 to R-37 and the new `/drafts` row by K-18. (`src/pages/settings-shell` is a shell, not an inventory row.)

### 2.1 Routes and page families

| ID | Mock location | Spec doc(s) | Alignment | Classification | Mock state | Action |
|---|---|---|---|---|---|---|
| R-01 | Inbox, My issues, Triage, Search, Home: `src/pages/{inbox,my-issues,triage,search,home}` | `ui/inbox.md`, `ui/views-search-home.md` | Aligned | Mock-only behaviour | main | none |
| R-02 | Team issues list, board, peek: `src/pages/team-issues` | `ui/issue-list.md`, F08 | Aligned | Mock-only behaviour | main | none (menu rows are K-xx) |
| R-03 | Issue detail: `src/pages/issue-detail` | `ui/issue-detail.md`, F05 | Aligned | Mock-only behaviour | partial | document: Worklog tab is read-only (see T-01 to T-03) |
| R-04 | Create issue dialog and `/new`: `src/shell/CreateIssueDialog.jsx`, `src/shell/create/*`, `src/pages/new-issue` | `ui/issue-create.md` | Aligned | Mock-only behaviour | main | none |
| R-05 | Reviews list and PR page: `src/pages/reviews`, `src/pages/review-detail`, `src/ui-kit/Diff*` | `ui/reviews.md`, F29, `features/F29-mock-coverage.md` | Aligned | Mock-only behaviour | partial | none; F29-mock-coverage already lists the partials (structural highlighting fallback only, no `/r/*` route, no wake sweep) |
| R-06 | Provider link resolver `/r/{provider}/{path}`: only `src/ui-kit/OpenByUrlDialog` | `ui/reviews.md`, F29 4.2, `13-ui-pages-inventory.md` | Docs ahead of mock | Not implemented | none | none (already listed in 13) |
| R-07 | Views list and editor: `src/pages/views`, `src/pages/view-detail` | `ui/views-search-home.md`, F07 | Aligned | Mock-only behaviour | main | none (saved-view menu is K-25) |
| R-08 | Projects list, detail, team projects: `src/pages/projects`, `project-detail`, `team-projects` | `ui/planning.md` section 1 | Aligned | Mock-only behaviour | main | none (initiative parts are I-xx) |
| R-09 | Cycles (current, list, planning, charts, complete, review notes): `src/pages/cycles` | `ui/planning.md` section 2, F11 | Aligned | Mock-only behaviour | main | none |
| R-10 | Roadmap timeline, filters, zoom, CSV export, share dialog with customer-org restriction: `src/pages/roadmap` | `ui/planning.md` section 3, F10 RULE-56 | Docs ahead of mock | Mock-only behaviour | partial | document the gap: no PNG export (spec says "export PNG/CSV"), group-by offers none/team/lead/status only (`src/pages/roadmap/Toolbar.jsx` line 10) |
| R-11 | Releases list, page, notes generator (Slack and email switches): `src/pages/releases` | `ui/planning.md` section 4, F11 | Aligned | Mock-only behaviour | main | none |
| R-12 | Customers list and detail (8 tabs): `src/pages/customers`, `customer-detail` | `ui/customers-support.md` | Aligned | Mock-only behaviour | main | none |
| R-13 | Customer requests and demand: `src/pages/customer-requests` | `ui/customers-support.md` | Aligned | Mock-only behaviour | main | none |
| R-14 | Support queue, agent workspace, CSAT, canned responses, macros: `src/pages/support-*` | `ui/customers-support.md`, F16 | Aligned | Mock-only behaviour | main | none |
| R-15 | Customer portal (tickets, new, ticket, KB): `src/pages/portal-*` | `ui/customers-support.md`, `ui/knowledge-docs.md` | Aligned | Mock-only behaviour | main | none |
| R-16 | Dashboards list and detail (gallery, widget config, global filters, schedule form, in-app TV frame): `src/pages/dashboards`, `dashboard-detail` | `ui/dashboards.md`, F23 | Aligned | Mock-only behaviour | main | none; `/reports` is an alias of `/dashboards` |
| R-17 | Token wall display `/tv/<token>` and guest share `/s/<token>`: not in mock (only the in-app `TvDashboard.jsx`) | `ui/dashboards.md`, `13-ui-pages-inventory.md` | Not covered by mock | Not implemented | none | none (already listed in 13) |
| R-18 | Knowledge base staff pages (articles, versions, translations, feedback): `src/pages/kb` | `ui/knowledge-docs.md`, F13 | Aligned | Mock-only behaviour | main | none |
| R-19 | Public KB site preview: `src/pages/kb-site` | `ui/knowledge-docs.md` (public site is server-delivered on a separate origin) | Aligned | Mock-only behaviour | partial | none; preview only, the real site is a server concern |
| R-20 | Documents list, editor, comments, history, links, templates: `src/pages/docs` | `ui/knowledge-docs.md`, F12 | Aligned | Mock-only behaviour | main | none |
| R-21 | Document editing model: mock shows presence bar for Pro and "single-user" banner otherwise (`src/pages/docs/DocEditor.jsx` lines 29 and 44) | `ui/knowledge-docs.md` line 31 (single-editor lock is the DEFAULT, "Request edit access"), F12 | Docs ahead of mock | Not implemented | none | fix mock later: show the lock banner and request-access flow, or document that the mock shows the optional layer only |
| R-22 | Admin workspace pages: general, branding, blueprints, teams, fields, workflows, issue types, labels (components, releases), aliases `/admin/workspace`, `/terminology`, `/regional` | `ui/admin-workspace.md`, `ui/admin-teams.md`, `ui/admin-fields.md`, `ui/admin-workflow.md` | Aligned | Mock-only behaviour | main | none |
| R-23 | Admin access: members, permissions, groups, auth realms, access tools, security policy, issue security levels, customer requests (settings) | `ui/admin-access.md`, `ui/admin.md`, `features/S1-issue-security-levels.md` | Aligned | Mock-only behaviour | main | none |
| R-24 | Admin automation and integrations: rules and gates, webhooks, integrations, API keys, applications, MCP, API usage, asks | `ui/admin-automation.md`, `ui/admin-integrations.md` | Aligned | Mock-only behaviour | main | none |
| R-25 | Admin data: import and export, audit log, retention, sync connectors, translation | `ui/admin-data.md` | Aligned | Mock-only behaviour | main | none |
| R-26 | Admin SLA with calendars and escalations as tabs (aliases) | `ui/admin-sla.md` | Aligned | Mock-only behaviour | main | none |
| R-27 | Project settings pages: statuses, labels, updates, templates, issue templates, document templates, asks (`src/pages/admin-project-*`, `admin-templates`, `admin-doc-templates`, `admin-asks`) | `ui/admin-workspace.md` 3b to 3f, `ui/knowledge-docs.md`, `ui/admin-integrations.md` 6a | Mock ahead of docs | Mock-only behaviour | main | document: the first-pass doc 13 called these "placeholder in mock" and omitted four routes; part 2 regenerated 13 from `origin/main` (C-43); recheck the three remaining "placeholder in mock" cells there |
| R-28 | Admin Notifications defaults page: `src/pages/admin-notifications` | `ui/admin-notifications.md` is cited by `13-ui-pages-inventory.md` line 157 and F17 line 1336 but the file does not exist; 13 line 114 says "no spec" | Contradiction | Missing specification | main | document: part 2 corrected the three references (C-45 to C-48); the spec itself is still not written |
| R-29 | Usage & limits and Billing pages: `src/pages/admin-plan`, `admin-billing` (aliases `/plan`, `/billing`) | `ui/admin-billing.md` cited by 13 line 158 (file does not exist), F25, `16-editions-and-plans.md` | Contradiction | Missing specification | main | document: same as R-28 (part 2 corrected the references; the spec is not written) |
| R-30 | Instance console (superadmin): workspaces, licences, ban preview, abuse, automation detections, vouchers, jobs, health; `instance-console` is a stub | F25, `jobs-and-schedulers.md`; 13 marks them "no ui spec" | Aligned | Missing specification | partial | document: no `ui/` spec exists for 8 built pages |
| R-31 | Preferences: preferences, shortcuts, notifications, code and reviews, security and access, connected accounts: `src/pages/preferences*` | `ui/preferences.md`, `ui/reviews.md` | Aligned | Mock-only behaviour | main | none |
| R-32 | Settings shell: one side nav, `/settings`, `/settings/planned/:item`, workspace, help and user menus: `src/shell/settingsNav.js`, `WorkspaceMenu.jsx`, `HelpMenu.jsx`, `UserMenu.jsx` | `ui/shell.md` 2.3 and 2.4, F26-U53, F26-U54; batch 26 | Aligned | Proposed / awaiting owner approval | main | owner question: batch 26 rows stay proposals |
| R-33 | "Planned" settings placeholders (AI & agents, Loops, Pulse, MCP connectors, Google Sheets, Custom emojis, Agent personalization) | `13-ui-pages-inventory.md` lines 133 to 138 ("after first release (proposal)") | Aligned | Proposed / awaiting owner approval | main | none; the deferral itself is a proposal. Do not read the placeholders as cancellation |
| R-34 | System screens: only the 403 page (`src/pages/forbidden`); no 404, maintenance, banned or standalone login screen, no customer profile | `ui/shell.md` (403 only), F26 9.4, F25 | Not covered by mock | Missing specification | none | document (13 lines 115 to 118 already say "no ui spec") |
| R-35 | Onboarding checklist `/onboarding`: `src/pages/onboarding` | `ui/shell.md` | Aligned | Mock-only behaviour | main | none |
| R-36 | Docs-only pages with a spec section but no mock: strict data rules, local data on devices, project code-review settings `/projects/:id/settings/reviews`, workspace realtime tab, Sync diagnostics, Data > Archive (F30) | `13-ui-pages-inventory.md` lines 125 to 129 | Not covered by mock | Not implemented | none | none (already listed in 13); Archive is after the first release |
| R-37 | Design-review scaffolding: `/hub`, `/diagrams`, `/diagram/:id`, `/design-map`, Review toolbar (`src/personas/DevToolbar.jsx`) | 13 "Mock-only pages (not product scope)" | Mock-only behaviour | Mock-only behaviour | main | mark mock-only (already done in 13) |

### 2.2 Issue menus and keyboard (M-KEY, M-MENU, batch 33; all are proposals awaiting owner)

Every M-KEY and M-MENU row is a **proposal awaiting owner** (`features/DECISIONS-ANSWERED.md` batch 33, "every row is a proposal awaiting owner"). Alignment is stated against mock `origin/main` `5449a71`, where the work **is built** (commits `5356922` to `bed117d`). Evidence: `src/actions/` (registry, gating, dateparse, issue operations, dialogs, 30 files and folders), `src/keymap/shortcuts.js` (lines 28 to 40: `shift+d/p/e/c/s/w/h/f/m/u`, `m r/b/x/m`, `y i/u/t/l/m/e/b`, `mod+backspace` and `mod+delete`), `/drafts` in `src/pages/inventory.js` line 13, and the mock's own `REVIEW.md` section "Issue context menu and list surfaces" (lines 129 to 164). `npm run check` passes on this export (303 tests, section 4). The browser suite `smoke:menu` (114 checks claimed by the mock) was **not** re-run, so "Aligned" below means: the feature exists in code and tests and matches the spec row at the level of this report (route, names, main behaviours); it was not exercised in a browser.

| ID | Mock location | Spec doc(s) | Alignment | Classification | Mock state | Action |
|---|---|---|---|---|---|---|
| K-01 | M-KEY-1: issue-action bindings, Remind me `shift+h`, `m r/b/x/m`, `y i/u/t/l/m/e/b`: `src/keymap/shortcuts.js` | `ui/issue-context-menu.md` 4.1, `08-keyboard-shortcuts.md` | Aligned | Proposed / awaiting owner approval | main | owner question: approve or amend the batch 33 proposals (built in the mock only; a mock interaction is not approval) |
| K-02 | M-KEY-2: `shift+o` scoped to `reviews`; `Enter` opens peek; `mod+shift+enter` full page | `review/linear-menu-audit/AUDIT.md` section 5, F08 9.9 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-03 | M-KEY-3: delete on `mod+backspace` and `mod+delete` | `ui/issue-context-menu.md` 6, W1B7-S3 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-04 | M-MENU-1: `IssueContextMenu` on rows, cards, peek (`src/actions/MenuHost.jsx`, `src/ui-kit/ActionMenu`) | `ui/issue-context-menu.md` 2 and 3 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-05 | M-MENU-2: action registry (`src/actions/registry/*`, `registry.test.js`) | F08 9.9 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-06 | M-MENU-3: property submenus (status, priority, assignee, project, cycle, estimate) | spec 3.1 to 3.8 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-07 | M-MENU-4: due date submenu with natural-language input | spec 4.2 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-08 | M-MENU-5: labels multi-select with "Create new label" | spec 3.5, 4.4 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-09 | M-MENU-6: Create related and Mark as | spec 3.10, 3.11, 4.5 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-10 | M-MENU-7: Copy submenu and `Y` chord | spec 3.12, 4.6 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-11 | M-MENU-8: Make a copy dialog, Convert to rows (Convert to project is after the first release) | spec 3.13, 3.14, 4.7, 4.8; W1B7-M1, X1, C1 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-12 | M-MENU-9: Move to team with status mapping preview, Open in submenu | spec 3.15, 3.16, 4.9, 4.10 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-13 | M-MENU-10: Favorite, Subscribe, Remind me | spec 3.17 to 3.19, 4.11 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-14 | M-MENU-11: Delete or Archive with Undo toast | spec 3.20, 4.14 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-15 | M-MENU-12: `Mod+K` issue actions group, selection scope pill, bulk bar Actions | `ui/issue-list-surfaces.md` 4 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-16 | M-MENU-13: Inbox unread badge and item menu | `ui/issue-list-surfaces.md` 1.1 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-17 | M-MENU-14: sidebar Favorites with folders (one level; W1B7-F1) | 1.2 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-18 | M-MENU-15: `/drafts` route, count, Resume and Delete (W1B7-DR1) | 1.3 | Aligned | Proposed / awaiting owner approval | main | none; `/drafts` is already in `13-ui-pages-inventory.md` after the part 2 regeneration |
| K-19 | M-MENU-16: pinned view tabs and tab menu | 2 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-20 | M-MENU-17: row chips (project, cycle, created) | 3.1, 5; W1B7-D1 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-21 | M-MENU-18: group header `+` and menu (`src/pages/team-issues/GroupActions.jsx`) | 3.2 | Docs ahead of mock | Proposed / awaiting owner approval | main | owner question: the mock group `+` opens the full create dialog with the group value prefilled (mock `REVIEW.md` line 164), the spec says inline quick add; MOCK-TODO says the same |
| K-22 | M-MENU-19: board column `+`, menu, hidden columns, WIP limit | 3.3 | Aligned | Proposed / awaiting owner approval | main | same as K-01 |
| K-23 | M-MENU-20: display options v1.2 (W1B7-D2) | 5 | Docs ahead of mock | Proposed / awaiting owner approval | partial | fix mock later: display pills for Creator, Milestone, Links, Estimate and others have no row cell and are omitted (mock `REVIEW.md` line 164) |
| K-24 | M-MENU-21: view insights panel, `Shift+I`: `src/pages/team-issues/InsightsPane.jsx`, `src/store/insights.js` | `ui/issue-list-surfaces.md` 6; W1B7-I1 (Plus tier, after first release, flag default OFF) | Contradiction | Proposed / awaiting owner approval | main | fix mock later: mock flag `issueInsights` defaults ON (`src/pages/team-issues/useInsights.jsx` lines 7 and 12, `src/personas/DevPanel.jsx` line 55), spec default is OFF (MOCK-TODO status paragraph admits it); time measures are approximations |
| K-25 | M-MENU-22: saved-view `...` menu (`src/pages/view-detail/ViewMenu.jsx`): partly built (view options menu); details panel and Slack row not built | `ui/issue-list-surfaces.md` 7; W1B7-V1 | Docs ahead of mock | Proposed / awaiting owner approval | partial | fix mock later: `src/pages/view-detail/ViewMenu.jsx` exists; the details side panel and the Slack row are not built (mock `REVIEW.md` line 164) |
| K-26 | Leader chord `Mod+Shift+Space` matched on `event.code` (composer actions): `src/keymap/shortcuts.js` lines 44 to 46 | `08-keyboard-shortcuts.md` (N6), MOCK-TODO row 11 | Aligned | Owner-approved | main | none: MOCK-TODO row 11 was marked done in part 2 (C-52); mock `REVIEW.md` line 124 |
| K-27 | Board card move `[` and `]` | `design-system.md` Board keys, `08`, MOCK-TODO row 2 | Aligned | Owner-approved | main | none: MOCK-TODO row 2 was marked done in part 2 (C-52); `src/ui-kit/Board/index.jsx` line 25 binds `[` and `]` |
| K-28 | Per-platform binding arrays and generation from `shortcuts.json` | `08-keyboard-shortcuts.md` line 308 (N6), F26-U07, MOCK-TODO row 4 | Docs ahead of mock | Owner-approved | none | fix mock later |
| K-29 | Replacement of browser-reserved chords (`Mod+Shift+O/M/A/P/S`, `Mod+J`, `Alt+F`, `Mod+Alt+M`) with `Shift+O/M/A/U/W`, `G J`, `Shift+F`, `Shift+Q` | `08` "Browser conflicts", MOCK-TODO row 12 | Docs ahead of mock | Owner-approved | partial | fix mock later: the old chords now appear only in the `RESERVED` list (`src/keymap/shortcuts.js` lines 52 to 59). Built on `origin/main`: `Shift+O` (scope `reviews` and `issue`, no longer global), `Shift+M`, `Shift+U`, `Shift+W`, `Shift+F`. Not bound: `Shift+A` (attach), `G J` (agent chat), `Shift+Q` (inline comment); `RESERVED` is not yet trimmed as MOCK-TODO row 12 asks |
| K-30 | Spec bindings still not bound in the mock on `origin/main`: `Mod+F`, `Shift+X` range select (shift-click range selection exists, `src/pages/team-issues/IssueListView.jsx` line 17, but no key), swimlane `T`, inbox `H` snooze, dashboard `E/A/R/T`, roadmap `T/+/-`, customer `Alt+N`, F29 chords `1/2`, `T`, `S`, `H`, `N/P`. Now bound by the batch 33 work: `Mod+Shift+Enter` (open full page), `O R` and `O W`, `Alt+Shift+Up/Down`, `Shift+P/E/D/C/S` (mock `REVIEW.md` line 42 still lists them as missing: that line is stale; `features/F29-mock-coverage.md` "Known remaining gaps") | `08-keyboard-shortcuts.md`, F29 | Not covered by mock | Not implemented | none | none: mock `REVIEW.md` lists them (partly stale, see left) |

### 2.3 Initiatives hierarchy (M-INIT-1 to M-INIT-10, batches 34 to 39)

Evidence on mock `origin/main` `5449a71`: no initiative code beyond the flat version of commit `9b9c210` (`src/pages/initiatives/page.jsx`; `src/pages/initiative-detail/*` (page and settings only); `src/store/initiativesShared.jsx`; seed `src/data/seeds/structure.js` lines 8 to 17). `git diff 2467ace origin/main` touches none of the initiative, roadmap, project-sidebar, settings-nav or seed files (so nothing was built after the first pass). `grep` for `M-INIT`, "Resolve conflicting" and "Promote to initiative" in `src` finds nothing. **None of M-INIT-1 to M-INIT-10 is built.** The mock still shows the single-parent, four-status model that the owner decisions superseded.

| ID | Mock location | Spec doc(s) | Alignment | Classification | Mock state | Action |
|---|---|---|---|---|---|---|
| I-01 | M-INIT-1 multi-parent tree, Parents chips, Add parent picker, cycle and depth errors: mock has a flat list and the banner "A project belongs to one initiative" (`src/pages/initiatives/page.jsx` line 49) | `ui/planning.md` 4a.4 (line 61), F10 4.1, RULE-63 to 70; W1B7-O1 owner-approved Dec 2 2026 | Contradiction | Owner-approved | none | fix mock later. The decision (several parents, up to five levels) is owner-approved; the tree layout is a proposal |
| I-02 | M-INIT-2 plural project Initiatives property and ancestor-conflict error: mock has a single `Picker` that moves the project (`src/pages/project-detail/ProjectSidebar.jsx` lines 21 to 29) | `ui/planning.md` 4a.1 (line 50), F10 RULE-71 to 74; W1B7-Q1 / O3 owner-approved Dec 3 2026 | Contradiction | Owner-approved | none | fix mock later (layout is a proposal) |
| I-03 | Initiative status values: mock has `planned, started, completed, canceled` (`src/store/initiativesShared.jsx` line 6; seed `status: 'started'`) | `ui/planning.md` 4a.1: `proposed, planned, active, completed, canceled`; W1B7-P8 owner-approved | Contradiction | Superseded decision | main | fix mock later. The mock embodies the four-value set of INI-3 (`features/DECISIONS-ANSWERED.md` line 496), which P8 replaces |
| I-04 | M-INIT-3 priority picker, labels, view tabs Active, Planned, All: not built | `ui/planning.md` 4a.1, F10 4.1a, RULE-75 to 77; W1B7-O7 owner-approved (priority, view tabs) | Docs ahead of mock | Owner-approved | none | fix mock later |
| I-05 | Initiative labels mechanism (one shared label set `project_labels.applies_to`, limit 20 labels per initiative) | F10 RULE-76; W1B7-P9 (decided by the assistant on delegation) **confirmed by the owner Dec 3 2026, batch 39, B39-6 (h)** | Docs ahead of mock | Owner-approved | none | fix mock later: no initiative labels in the mock. The mechanism is owner-approved; page layouts remain proposals |
| I-06 | M-INIT-4 lead team and private (team-visibility) initiatives | `ui/planning.md` 4a.1, F10 RULE-78; W1B7-O8 "owner-approved in principle"; after the first release | Not covered by mock | Deferred to a later release | none | none (not part of the first mock pass; deferred is not cancelled) |
| I-07 | M-INIT-5 "Resolve conflicting projects" dialog | `ui/planning.md` 4a.1, F10 4.2a, RULE-73, U-F10-70; W1B7-P7 server-side resolve owner-approved | Docs ahead of mock | Owner-approved | none | fix mock later (dialog layout is a proposal) |
| I-08 | M-INIT-6 removed-links toast with Details popover, no Undo | `ui/planning.md` 4a.1, F10 4.2a; Undo is after the first release (U-F10-72) | Docs ahead of mock | Owner-approved | none | fix mock later (layout is a proposal) |
| I-09 | M-INIT-7 Settings > Initiative labels page (scope toggle, `label_scope_in_use`): no nav entry in `src/shell/settingsNav.js`, no page | `ui/admin-workspace.md` 3d-1, F10 RULE-76, U-F10-71; mechanism owner-approved (B39-6 h) | Docs ahead of mock | Owner-approved | none | fix mock later (the page layout is a proposal); follows I-05 |
| I-10 | M-INIT-8 initiative Labels section (attach, detach, rollup) | `ui/planning.md` 4a.5, F10 RULE-82 to 85; batch 38 / 39 (B39-1, B39-2 owner-approved; layout adopted); after the first release | Not covered by mock | Deferred to a later release | none | none |
| I-11 | M-INIT-9 delete dialog with Convert to a label | `ui/planning.md` 4a.5, F10 4.4, RULE-87; B38-4, B39-3 owner-approved; after the first release | Not covered by mock | Deferred to a later release | none | none |
| I-12 | M-INIT-10 `Initiative` filter chip and column, Promote to initiative | `ui/issue-list-surfaces.md` 6a, F10 RULE-86, 88; B39-3, B39-4 owner-approved; after the first release | Not covered by mock | Deferred to a later release | none | none |
| I-13 | Roadmap group-by Initiative with nested child rows: `src/pages/roadmap/Toolbar.jsx` line 10 has no Initiative option | `ui/planning.md` 3 (line 38), 4a.1 (line 53), 4a.4 | Docs ahead of mock | Owner-approved | none | fix mock later |
| I-14 | Initiative list grouping (status, owner), detail tabs Overview, Projects, Updates, create dialog, flag off page: `src/pages/initiatives`, `initiative-detail`, `admin-initiatives` | `ui/planning.md` 4a.1 | Aligned | Mock-only behaviour | main | none (limited to the flat model) |
| I-15 | Initiatives tier and default: spec says GA, off by default (`ui/planning.md` 4a.1); mock default `initiativesEnabled: false` (`src/data/seeds/structure.js` line 9) | `ui/planning.md` 4a.1, INI-1 | Aligned | Owner-approved | main | none |

### 2.4 Other specific areas

| ID | Mock location | Spec doc(s) | Alignment | Classification | Mock state | Action |
|---|---|---|---|---|---|---|
| T-01 | Worklog tab: read-only table (who, minutes, when), empty state "Log time with Mod+Alt+T (coming)": `src/pages/issue-detail/ExtraTabs.jsx` lines 15 to 19; 80 seeded worklogs (`src/data/seed/index.js` line 25); permission atoms `worklog.create`, `worklog.edit_any` in `src/data/seeds/access.js` | `ui/issue-detail.md` lines 24, 65, 88; F05 RULE-52; `02-feature-catalog.md` E12 (P1) | Docs ahead of mock | Mock-only behaviour | partial | fix mock later: no Log time dialog, no `W` key, no totals, no customer-visible flag; the mock hint key is wrong (see C-08) |
| T-02 | Time tracking setting, customer-visible worklogs toggle (`src/pages/admin-teams/TeamSettings.jsx` line 54; `src/data/seeds/admin-config.js` line 43) | `ui/admin-teams.md` line 15, F05 | Aligned | Mock-only behaviour | main | none |
| T-03 | Time tracking as a long-term capability (formerly flagged against the vision non-goal "Time tracking/billing, wiki/docs product, full ITSM service desk") | Owner brief of Stage 1 (Dec 4 2026) confirms worklogs and time tracking, documents, the knowledge base and the full customer service desk; `00-vision.md` was corrected (`REVIEW-FIXES.md` C-001 to C-003); `ui/README-ui-set.md` line 9, `ui/issue-detail.md`, F05, `02-feature-catalog.md` E12 | Docs ahead of mock | Owner-approved | partial | none for scope; time tracking is confirmed in five layers (Dec 4 2026, DR CAP-TT-1); the requirements of layers 2 to 5 (timers, timesheets, approvals, rates, budgets, resource planning) are a Missing specification, owner questions Q-02 and Q-TT-1 to Q-TT-12. The same confirmation covers R-14, R-18, R-20 |
| V-01 | Views: filters, saved views, share panel, subscribe, favorite, display options, versions: `src/pages/view-detail` | `ui/views-search-home.md`, F07 | Aligned | Mock-only behaviour | main | none |
| V-02 | Filter builder with FQL text mode and query editor: `src/ui-kit/FilterBuilder`, `QueryEditor` | F07, `design-system.md` | Aligned | Mock-only behaviour | main | Not verified at grammar level (F07 query-lang package is not in the mock) |
| D-01 | Dashboard widgets, global filters, auto refresh, in-app TV mode, share dialog, schedule form | `ui/dashboards.md` lines 11 to 17, F23 | Aligned | Mock-only behaviour | partial | none; guest and token links are R-17 |
| D-02 | Dashboard guest widgets and live evaluation as guest principal (N15 a) | `ui/dashboards.md` line 16 | Not covered by mock | Not implemented | none | none |
| S-01 | Linear-first names in navigation, titles, labels: `src/pages/inventory.js`, `src/shell/settingsNav.js` (Security & access, Workspace security, Issue security levels, Permissions, Applications, Usage & limits, Billing, Import & export, SLAs, Views, Code & reviews, Labels, components, releases) | `glossary.md` "Names: Linear first" (batch 28, owner decision Nov 24); `13-ui-pages-inventory.md` | Aligned | Owner-approved | main | none: MOCK-TODO row 16 corrected in part 2 (C-51; see C-02 here). Evidence: commit `d610f45`, `src/naming.test.js` (retired-name scan, passes) |
| S-02 | Settings nav label "Notification defaults" for `/admin/notifications`; inventory title is "Notifications" (`src/shell/settingsNav.js` administration group; `src/pages/inventory.js`) | `13-ui-pages-inventory.md` line 157 ("Notifications"); glossary has no entry | Contradiction | Missing specification | main | owner question: pick one user-facing name and add it to the glossary |
| S-03 | Retired names inside the generated hub manifest (`src/hub/manifest.json` lines 1643 "Saved views", 1667 and 2593 "SLA policies", 3599 "Roles and permissions") | glossary rule (docs prose, i18n values, inventory) | Aligned | Not verified | main | none: the naming test skips `manifest.json` by design (it is generated from docs); the manifest still quotes old doc text and will refresh on `npm run hub:sync` |
| S-04 | Kept names (Components, Issue types, Workflows, Gates, Rules, Groups, Access tools, Terminology, Knowledge base, Macros and others) | glossary line 63 | Aligned | Owner-approved | main | none |
| L-01 | i18n runtime: ICU-lite plural and `{name}`, term tokens, catalogs bundled per area as `{ en, es, fr }` JS objects: `src/i18n/compile.js`, `src/i18n/catalogs/*.js` | `i18n-keys.md` sections 4 to 8 (ICU subset, `locales/<lang>/<ns>.json`) | Mock-only behaviour | Mock-only behaviour | main | mark mock-only: file format and loading differ from section 8 and 9 |
| L-02 | Key naming: mock uses `nav.inbox`, `prefs.size.sm`, `shell.sidebar.reorder_hint` (2 to 3 segments, no state segment, `nav` is not an area) | `i18n-keys.md` section 3 (3 to 5 segments, area = namespace, state last; example `shell.sidebar.inbox.label`) | Contradiction | Proposed / awaiting owner approval | main | document: `i18n-keys.md` is "draft v0.1"; either the mock keys are renamed later or the convention is relaxed; owner question |
| L-03 | Locales: en complete in catalogs; es and fr only for shell, command menu, help; about 880 hard-coded English strings in 63 page folders (`REVIEW.md` lines 45 to 52, 148); new review strings English only | `i18n-keys.md` sections 10 and 15; ADR-009 | Docs ahead of mock | Mock-only behaviour | partial | none: known and documented in the mock `REVIEW.md` |
| L-04 | Pseudo-locale and text-expansion tests, RTL (`dir="rtl"` when `lang` is `ar`: `src/shell/AppRoot.jsx` line 46), date, number, currency formatting rules | `i18n-keys.md` sections 11, 12, 13 | Docs ahead of mock | Mock-only behaviour | partial | none; no pseudo-locale found in the mock source (Not verified beyond a grep) |
| A-01 | Accessibility: axe runs `smoke:a11y`, `smoke:a11y:reviews` reported "0 serious, 0 critical"; remaining moderate items listed (`REVIEW.md` lines 131 to 132) | `design-system.md` accessibility sections, `testing-strategy.md` | Aligned | Not verified | main | not re-run: needs a headless browser and a running server; claim recorded as the mock's own statement |
| A-02 | Reduced motion, `:user-invalid`, live-region announcements on reorder, IME-safe Enter, sanitiser (42 XSS tests) | `MODERN-WEB-AUDIT.md` (mock), `design-system.md` section 6.14 (modern web policy) | Aligned | Not verified | main | none; described in mock docs only |
| F-01 | First-load JS on `origin/main` `5449a71`: 163.1 KB gzip, 23 chunks, 490.2 KB raw (measured in section 4; 159.3 KB belonged to the older `2467ace`) | `ui/README-ui-set.md` line 78, `design-system.md` 7.5, `15-performance-budget.md` (180 hard, 160 target) | Contradiction | Proposed / awaiting owner approval | main | owner question: 3.1 KB over the 160 KB target, inside the 180 KB hard budget (MOCK-TODO: "proposal awaiting owner whether to trim"); the mock `README.md` line 23 still says 159.5 KB (stale) |
| F-02 | Scaffold budget file `draqen-ui/perf-budget.json`: target 156, warn 160, fail 180 | `ui/README-ui-set.md` line 78 ("160 KB target") | Contradiction | Not verified | n/a | document: the scaffold target (156) differs from the doc target (160); the scaffold note says using the headroom needs a waiver, so this may be deliberate |
| E-01 | Embedded component `<draqen-app>`: Shadow DOM is opt-in (`shadow` attribute or `?shadow=1`); light DOM is the default and adds a `<style>` to `document.head` in light mode: `src/element/DraqenApp.jsx` lines 11 to 41 | ADR-003 ("Web Component with Shadow DOM (decided)"), `design-system.md` section 1 | Contradiction | Mock-only behaviour | main | mark mock-only: MOCK-TODO row 10 says "not changed now (decision c: evidence only)"; the doc decision is Shadow DOM by default. Not a requirement |
| E-02 | Shadow-mode stylesheet via `adoptedStyleSheets`, `:host([fullscreen])`, open mode | `design-system.md` 1.x, ADR-003 (open root) | Aligned | Mock-only behaviour | main | none |
| E-03 | Mock-only plumbing: `window.__DQ_SEED`, `window.__dqKv`, IndexedDB-backed kv store (`src/store/kv.js`), no `localStorage` (guarded by `src/noLocalStorage.test.js`) | F26 RULE-1, `browser-database.md` | Aligned | Owner-approved | main | none: MOCK-TODO row 1 is done; the `features/F29-mock-coverage.md` localStorage line was corrected, `REVIEW-FIXES.md` C-080 |
| X-01 | Realtime policy defaults: `instancePushEnabled: true` (`src/realtime/policy.js` line 5) | ADR-012 line 62 (kill switch `realtime.instance_push_enabled`), line 71 (`features.push` ships `off`); MOCK-TODO row 5 ("default off (poll)") | Contradiction | Owner-approved | main | fix mock later; Not verified whether ADR-012 states the kill-switch default itself (lines read mention only `realtime.mode` default `hybrid` and `features.push` `off`) |
| X-02 | Chart colours and token values: `--dq-warning-9`, `--dq-status-triage`, `--dq-status-started` still the old values (`src/tokens/primitives.css` lines 11 to 13); chart series map to old tokens (`src/ui-kit/Chart/styles.css` line 1); `--dq-danger-9 #D13438` adopted | `design-system.md` 2.1 to 2.4 (lines 122 to 135), MOCK-TODO rows 6 and 15 | Docs ahead of mock | Owner-approved | none | fix mock later (palette of 2.4 is final per MOCK-TODO row 15) |
| X-03 | Font size preference sm, md, lg and 44 px coarse targets, custom theme editor removal | `design-system.md` 1.5, 2.8; N3, N4, N7; MOCK-TODO rows 7 to 9 | Aligned | Not verified | main | not checked in code beyond `src/pages/preferences/sections.jsx` line 15 (three sizes); rows 7 and 9 unverified |
| X-04 | HTML5 drag and drop, Floating UI dialogs: not native `<dialog>`, no own DnD engine | `design-system.md` 4.4, 5.10 (own pointer engine per spike SL1; native dialog gated on U46) | Docs ahead of mock | Owner-approved | main | none (MOCK-TODO row 10: evidence only) |

### 2.5 Mock-only behaviours (not requirements; see also section 5)

| ID | Mock location | Spec doc(s) | Alignment | Classification | Mock state | Action |
|---|---|---|---|---|---|---|
| MO-01 | Persona switcher and plan switcher: `src/personas/DevToolbar.jsx`, `DevPanel.jsx`, `personas.js`, `plans.js` | 13 "Mock-only pages"; ADR-012 dev flag | Mock-only behaviour | Mock-only behaviour | main | mark mock-only |
| MO-02 | Seeded random data (PRNG, fixed "now" 2026-11-24): `src/data/prng.js`, `src/data/seed/*`, `src/data/seeds/*` | none | Mock-only behaviour | Mock-only behaviour | main | mark mock-only |
| MO-03 | In-process mock API with injected errors: `src/mock-api/*` (error shape mirrors `12-api-conventions.md`) | `12-api-conventions.md` | Mock-only behaviour | Mock-only behaviour | main | mark mock-only |
| MO-04 | Realtime simulator and dev section (`src/realtime/sim.js`, `DevSection.jsx`) | ADR-012, F17 | Mock-only behaviour | Mock-only behaviour | main | mark mock-only |
| MO-05 | Review hub with Reviewed checkboxes, diagram viewer, design map, mermaid renderer with an MIT stub for `elkjs` (`src/hub`, `src/docsrc`, `vendor/elkjs-stub`) | 13 | Mock-only behaviour | Mock-only behaviour | main | mark mock-only |
| MO-06 | Fake share URLs on `draqen.example.test` (`src/pages/roadmap/ShareDialog.jsx` line 12), static AI Guide text, click-driven snooze and queue (`features/F29-mock-coverage.md` "Known remaining gaps") | F29 | Mock-only behaviour | Mock-only behaviour | main | mark mock-only |
| MO-07 | Mock REVIEW.md and README claims about plan-gating "locks" of pages by plan (`EntitlementLock`) used as demo of F25 plan keys | F25, `16-editions-and-plans.md` | Aligned | Not verified | main | none: plan keys are specified; the lock UI is a mock rendering of them |

### 2.6 Documented requirements with no mock coverage (section 6 refers to these rows)

| ID | Mock location | Spec doc(s) | Alignment | Classification | Mock state | Action |
|---|---|---|---|---|---|---|
| N-01 | Roadmap PNG export | `ui/planning.md` line 38 | Not covered by mock | Not implemented | none | none (see R-10) |
| N-02 | Document single-editor lock and Request edit access | `ui/knowledge-docs.md` line 31, F12 12.15 | Not covered by mock | Not implemented | none | see R-21 |
| N-03 | Strict data rules page, Local data on devices page | `ui/admin-workspace.md` 6a, `ui/admin-data.md` 3a | Not covered by mock | Not implemented | none | none (13 lists them) |
| N-04 | Pulse, Loops, AI & agents, MCP connectors (outbound), Google Sheets, Custom emojis, Agent personalization pages | F17, F18, F28, F21, F05 | Not covered by mock | Proposed / awaiting owner approval | none | none (placeholders in mock; the docs tag them "after first release (proposal)": proposals awaiting owner, batches 26 and 27, not owner-approved deferrals) |
| N-05 | Data > Archive page and archived badge | F30 section 9, MOCK-TODO rows 13 and 14 (optional) | Not covered by mock | Deferred to a later release | none | none |
| N-06 | Preferences > Sync diagnostics | F26 9.x | Not covered by mock | Missing specification | none | document: 13 line 124 says "no ui spec" |
| N-07 | Customer profile and standalone login | `ui/shell.md` | Not covered by mock | Missing specification | none | document (see R-34) |
| N-08 | Time tracking: log-time dialog, `W` key, duration parser (`1h 30m`), totals, customer-visible flag | F05 RULE-52, `ui/issue-detail.md` | Not covered by mock | Not implemented | none | see T-01 |
| N-09 | Cross-company project sharing "Shared by A" badge (Enterprise cross-company mode) | `ui/planning.md` line 40, F10 RULE-56a | Not covered by mock | Not implemented | none | none |
| N-10 | Roadmap dependency arrows with date-conflict warnings and drag to change dates with audit | `ui/planning.md` section 3 | Aligned | Not verified | main | none: mock timeline has `deps` and `onChange`; behaviour not exercised |

## 3. Specific areas (summary of findings)

### 3.1 Issue menus and keyboard (K-01 to K-30)
- The 25 menu and key rows of batch 33 are **built on `origin/main`** (`bed117d` is an ancestor of `5449a71`). `review/ui-design/MOCK-TODO.md` ("built in main `bed117d`") is correct; the first version of this report (C-01) was wrong because it read a stale local `main`.
- Deviations that remain: group `+` opens the create dialog, not inline quick add (K-21); display pills partly omitted (K-23); saved-view details panel and Slack row not built (K-25); insights flag defaults ON in the mock, spec default OFF (K-24).
- All batch 33 rows are proposals; none is owner-approved. The `Shift+H` Remind me key and the `Y` and `M` chords are proposals (W1B7-S1, S4). A mock interaction is not an approval.
- MOCK-TODO rows 1, 2, 11 and 16 are done on the mock; `REVIEW-FIXES.md` C-076 and C-077 already updated MOCK-TODO.

### 3.2 Initiatives hierarchy (I-01 to I-15)
- The decisions are owner-approved (several parents W1B7-O1; several initiatives per project W1B7-Q1/O3; five statuses W1B7-P8; priority, view tabs W1B7-O7; resolve option W1B7-P7; batches 38/39 adopted). The mock on `origin/main` implements none of M-INIT-1 to M-INIT-10 and contradicts three decisions (I-01, I-02, I-03; the banner is part of I-01).
- Initiative labels (I-05, I-09): the mechanism (one shared label set) was decided by the assistant on delegation (W1B7-P9) and is **confirmed by the owner in B39-6 (h)**. Reported as Owner-approved; the settings page layout stays a proposal.
- Lead team, private initiatives, label attach, delete and convert, filter chip: Deferred to a later release (I-06, I-10, I-11, I-12). Deferred is not cancelled.
- Roadmap group-by Initiative: spec yes, mock no (I-13).
- `ui/planning.md` line 79 ("Initiatives stay out of the full launch", Nov 16) is superseded by 4a.1 (GA, Nov 24) but not struck out (C-04).

### 3.3 Projects, cycles, releases (R-08 to R-11)
Built and aligned at surface level. Gaps: roadmap PNG export and initiative group (R-10, I-13); cross-company sharing badge (N-09).

### 3.4 Views and filters (R-07, V-01, V-02, K-25)
Aligned. Saved-view menu partly built (K-25). Insights panel defaults on in the mock, off in the spec (K-24).

### 3.5 Service desk and customers (R-12 to R-15)
Built and aligned at surface level (customer detail has the tabs of `ui/customers-support.md` line 11: overview, contacts, tickets, requests, projects, SLA, activity, settings). The full customer service desk is an owner-confirmed long-term capability (owner brief of Stage 1, Dec 4 2026; T-03); the ITSM boundary was recorded on Dec 4 2026 (DR CAP-ITSM-1 to CAP-ITSM-3): separate native ITSM modules (incident, problem, change, CMDB) are an Explicit non-goal at this stage, and the details of internal requests are a Missing specification (owner questions Q-ITSM-1 to Q-ITSM-8). The mock shows no internal-request screen.

### 3.6 Documents and knowledge base (R-18 to R-21)
Aligned except the editing model (R-21): spec default is a single-editor lock; the mock shows real-time presence behind a plan gate.

### 3.7 Worklogs and time tracking (T-01 to T-03)
The mock shows a Worklog tab (read-only list, 80 seeded entries) and a time-tracking switch in team settings. It is **specified** in `ui/issue-detail.md`, F05 and the catalog (E12, P1), with `W` as the key. Time tracking is an owner-confirmed long-term capability (owner brief of Stage 1, Dec 4 2026; T-03); the vision non-goal was superseded (`REVIEW-FIXES.md` C-001). The mock shows layer 1 only; layers 2 to 5 (timers, timesheets, cost and billing, resource planning) are a Missing specification (Q-02, DR Q-TT-1 to Q-TT-12) and no mock screen exists for them.

### 3.8 Dashboards (R-16, R-17, D-01, D-02)
In-app dashboards built; token wall display and guest share links not in the mock.

### 3.9 Settings and admin pages and names (R-22 to R-33, S-01 to S-04)
Page set matches the Linear-first names. Two spec files cited by 13 do not exist (R-28, R-29). Doc 13 was stale for four routes and four "placeholder" rows (R-27); it was regenerated (`REVIEW-FIXES.md` C-068).

### 3.10 i18n keys (L-01 to L-04)
Mock runtime and key shape differ from `i18n-keys.md`. The doc is a draft; none of this is an approved requirement beyond what ADR-009 says.

### 3.11 Accessibility (A-01, A-02)
Claims are the mock's own and were not re-run (Not verified).

### 3.12 Performance budget (F-01, F-02)
Re-run on `origin/main` (section 4): 163.1 KB gzip, over the 160 KB target, under the 180 KB budget.

### 3.13 Embedded Shadow DOM component (E-01 to E-03)
Opt-in only; light DOM default; this is mock behaviour and not the decided design.

## 4. Mock numbers: documentation versus reality

All numbers below were measured on a clean export of `origin/main` `5449a71` (a temporary folder; `node_modules` of the owner's checkout was symlinked read-only; nothing in the owner's checkout was written, its `git status` was clean afterwards). Commands: `npm run check` (runs `kit:index`, `check:reuse`, `eslint src`, `vitest run`) and `npm run size` (production build, then `scripts/bundle-size.mjs --chunks`). Note: the mock's hub tests and the `prebuild` step (`hub:sync`) read the sibling docs repo (`../docs`, `../HANDOFF.md`); the export was placed next to links to this review branch's docs so they could run. Without that sibling checkout 4 hub tests fail and `npm run size` aborts: that is an environment requirement, not a product defect.

| Claim | Where claimed | Measured on `origin/main` | Result |
|---|---|---|---|
| `npm run check` passes (kit index, reuse check, lint, tests) | mock `REVIEW.md` | passes; 30 test files, 303 tests passed | Verified |
| 303 unit tests | mock `REVIEW.md` line 164 ("`npm run check` (303 tests)"); `review/ui-design/MOCK-TODO.md` | 303 passed | Verified |
| First load 163.2 KB gzip | mock `REVIEW.md` line 164; MOCK-TODO | 23 chunks, 490.2 KB raw, **163.1 KB gzip** (entry chunk 345.8 KB raw, 108.0 KB gzip); script prints "over the 160 KB target (still within the 180 KB budget)" | Verified (0.1 KB rounding difference) |
| First load 159.5 KB gzip, "under the 160 KB target" | mock `README.md` line 23 | 163.1 KB | Stale by 3.6 KB |
| 189 tests and 159.3 KB gzip | mock `REVIEW.md` line 125 and the first version of this report | belong to the older `2467ace` (pre-menu); not current | Historic, superseded |
| 303 tests / 163.2 KB on branch `bed117d` | first version of this report | `bed117d` is an ancestor of `origin/main`; `5449a71` adds only repo hygiene files | Same code, now measured on `5449a71` |
| 145 ui-kit components | mock `COMPONENTS.md` ("**145 components.**") | 145 folders in `src/ui-kit` excluding `_core` (146 including it) | Verified |
| 142 ui-kit components | `design-system.md` line 874 | 145 on `origin/main` (142 was the count before the menu work: `ActionMenu`, `DisplayOptions`, `InsightsChart` and others) | Doc stale, see C-19 |
| Mock inventory rows | mock docs and doc history: 91 (`REVIEW.md` lines 3, 10), 98 to 100 (`features/F29-mock-coverage.md`, `RESOLUTION.md` A15, `REVIEW.md` line 114), 113 (first version of this report) | `INVENTORY` has **114** rows: 101 with `page.jsx`, 12 aliases, 1 stub (`instance-console`) | Docs are historic snapshots; current figure is 114 |
| `features/F29-mock-coverage.md` "52 unit tests", "82 checks" | F29-mock-coverage line 3 | 303 now | Historic snapshot of that pass (marked a historic snapshot, `REVIEW-FIXES.md` C-081) |
| `smoke:all` (route loads 1026, axe 0 serious/critical, keys, persist, reviews, docs, hub links, settings, structure, `smoke:menu` 114/114) | mock `REVIEW.md`, MOCK-TODO | not run: needs a Playwright browser and a dev server | Not verified |
| i18n audit "about 880 hard-coded English strings in 63 page folders" | mock `REVIEW.md` lines 47 and 148 | not re-run (`scripts/i18n-audit.mjs` writes files) | Not verified |

## 5. Mock-only behaviours (explicit statement)

The following are **not requirements**. They exist to make the mock usable as evidence and must not be copied into product docs as requirements: MO-01 (persona and plan switchers), MO-02 (seeded data and fixed clock), MO-03 (in-process API with injected errors), MO-04 (realtime simulator), MO-05 (review hub, diagram viewer, design map, mermaid renderer), MO-06 (fake share URLs, static AI text, click-driven jobs), R-37, L-01 (bundled `{ en, es, fr }` catalogs), E-01 (light DOM default and opt-in Shadow DOM). Also the following mock choices have no spec and are not requirements: the plan-gated presence bar in documents (R-21), the `Mod+Alt+T` hint text in the Worklog empty state (C-08), the flat single-parent initiative banner (C-05), and any layout detail of a mock screen that no spec describes.

## 6. Documented requirements with no mock coverage

N-01 to N-10, R-06, R-17, R-34, R-36, K-28 to K-30, I-06, I-10 to I-13, D-02, X-02, X-04. Of these, the ones that are only **deferred** (N-05, I-06, I-10, I-11, I-12) remain valid plans; N-04 is a set of proposals awaiting owner. The ones with **no specification** at all: N-06, N-07, R-34, R-28, R-29, R-30.

## 7. Contradictions (file and line on both sides)

| ID | Doc side | Other side | Notes | Classification |
|---|---|---|---|---|
| C-01 | **Retracted.** `review/ui-design/MOCK-TODO.md` "Status of the issue menu rows": "built in `draqen-mock-ui` main `bed117d`" | mock repo: `bed117d` **is** an ancestor of `origin/main` `5449a71`; `src/actions/` exists on `origin/main` | Not a contradiction. The first version of this report read a stale local `main` (`2467ace`). Kept as an id so references stay valid. `REVIEW-FIXES.md` C-074 clarified the MOCK-TODO wording | Mock-only behaviour |
| C-02 | `review/ui-design/MOCK-TODO.md` row 16: "docs done, mock NOT changed" | mock `main` commit `d610f45` ("Linear-first names in every user-facing string"), `src/naming.test.js` lines 6 to 18, `src/pages/inventory.js` titles | Row 16 is done; `REVIEW-FIXES.md` C-076 updated the doc | Mock-only behaviour |
| C-03 | `review/ui-design/MOCK-TODO.md` rows 1, 2, 11 (to-do) | mock `REVIEW.md` line 124: localStorage gone, `[ ]` board keys, `Mod+Shift+Space` | Done on the mock; `REVIEW-FIXES.md` C-077 updated the doc | Mock-only behaviour |
| C-04 | `ui/planning.md` line 79 (section 6, decision 1, Nov 16): "Initiatives stay out of the full launch (can be added later; catalog P3)" | `ui/planning.md` line 47 and 50 (4a: "built and counted, tier GA", Nov 24); glossary line 42 | Superseded decision still shown unmarked | Superseded decision |
| C-05 | `ui/planning.md` line 50 (several parents; project in several initiatives, owner-approved Dec 2 and Dec 3) | mock `src/pages/initiatives/page.jsx` line 49 banner "A project belongs to one initiative"; `src/pages/project-detail/ProjectSidebar.jsx` lines 21 to 29 single picker | Mock behind decision (I-01, I-02) | Owner-approved |
| C-06 | `ui/planning.md` line 50 (status `proposed, planned, active, completed, canceled`, W1B7-P8) | mock `src/store/initiativesShared.jsx` line 6 (four values); `features/DECISIONS-ANSWERED.md` line 496 (INI-3, four values, partly struck) | Mock follows the superseded INI-3 | Superseded decision |
| C-07 | `13-ui-pages-inventory.md` lines 157 and 158 cite `ui/admin-notifications.md` and `ui/admin-billing.md`; F17 line 1336 cites the first | `docs/ui/` contains neither file; `13-ui-pages-inventory.md` line 114 says "no spec" for admin Notifications | Dangling references; `REVIEW-FIXES.md` C-070 to C-073 changed the citations to say the files do not exist | Missing specification |
| C-08 | `08-keyboard-shortcuts.md` lines 28 and 347 (log time is `W`; `Mod+Alt+T` removed); `ui/issue-detail.md` line 88 | mock `src/pages/issue-detail/ExtraTabs.jsx` line 18 hint "Log time with Mod+Alt+T (coming)" | Mock hint uses the removed key | Mock-only behaviour |
| C-09 | `00-vision.md` lines 16 and 19 as they stood at the review baseline (non-goals included time tracking, wiki/docs, full ITSM service desk; conflict flagged) | `ui/issue-detail.md` lines 65 and 88, `02-feature-catalog.md` E12 (P1), `ui/knowledge-docs.md`, `ui/customers-support.md`, mock Worklog tab | Resolved by the owner brief of Stage 1 (Dec 4 2026), which confirms the four capabilities; the vision was corrected (`REVIEW-FIXES.md` C-001 to C-003); the ITSM boundary was recorded on Dec 4 2026 (DR CAP-ITSM-1 to CAP-ITSM-3): separate native ITSM modules are an Explicit non-goal at this stage (T-03) | Superseded decision |
| C-10 | `13-ui-pages-inventory.md` lines 130 to 134 ("placeholder in mock" for issue templates, project labels, templates, statuses, updates, document templates, Asks) | mock built pages `admin-templates`, `admin-project-*`, `admin-doc-templates`, `admin-asks` (`src/pages/inventory.js`) | 13 was stale (regenerated, `REVIEW-FIXES.md` C-068); it was also missing `/admin/initiatives`, `/admin/document-templates`, `/admin/asks`, `/preferences/connected-accounts` | Mock-only behaviour |
| C-11 | ADR-003 ("Web Component with Shadow DOM (decided)") and `design-system.md` section 1 | mock `src/element/DraqenApp.jsx` lines 11 to 41 (light DOM default) | Mock-only (E-01) | Mock-only behaviour |
| C-12 | `ui/issue-list-surfaces.md` / W1B7-I1 (insights flag default off) | MOCK-TODO status paragraph: mock default on | K-24 | Proposed / awaiting owner approval |
| C-13 | `ui/knowledge-docs.md` line 31 (single-editor lock is the default) | mock `src/pages/docs/DocEditor.jsx` lines 29, 44 (presence or single-user banner) | R-21 | Mock-only behaviour |
| C-14 | `features/F29-mock-coverage.md` line 54 (reactions persisted in localStorage) | mock `src/noLocalStorage.test.js`, `REVIEW.md` line 124 | Stale text in F29-mock-coverage; corrected in part 2 (C-55) | Mock-only behaviour |
| C-15 | `i18n-keys.md` section 3 (key shape) | mock `src/i18n/catalogs/shell.js`, `src/i18n/es.js` (`nav.*`) | L-02 | Proposed / awaiting owner approval |
| C-16 | `ui/README-ui-set.md` line 78 (160 KB target) | `draqen-ui/perf-budget.json` (target 156, warn 160) | F-02 | Proposed / awaiting owner approval |
| C-17 | `src/shell/settingsNav.js` label "Notification defaults" in `src/shell/settingsNav.js` | `13-ui-pages-inventory.md` line 157 "Notifications" | S-02 | Missing specification |
| C-18 | ADR-012 line 71 and MOCK-TODO row 5 (push default off) | mock `src/realtime/policy.js` line 5 (`instancePushEnabled: true`) | X-01 | Not verified |
| C-19 | `design-system.md` line 874 ("`src/ui-kit`, 142 components") | mock `COMPONENTS.md` (145 components on `origin/main`) | Doc number stale (section 4); not a mock row | Not verified |

## 8. Counts

Counts are per inventory row of section 2 (sections 2.1 to 2.6), computed by script from the final tables of this file. Totals: 125 rows.

Notes: (1) Explicit non-goal is 0: the old vision non-goal line was superseded by the owner's confirmation of the four long-term capabilities (T-03). (2) The 19 entries of section 7 include doc-to-doc contradictions and a retracted entry (C-01) that are not mock rows, so they do not match the 12 Contradiction rows. (3) The mock state `branch` of the first version no longer exists: all issue-menu rows are on `origin/main`.

### 8.1 By alignment status

| Alignment | Rows |
|---|---|
| Aligned | 66 |
| Mock ahead of docs | 1 |
| Docs ahead of mock | 20 |
| Contradiction | 12 |
| Mock-only behaviour | 8 |
| Not covered by mock | 18 |
| **Total** | **125** |

### 8.2 By classification

| Classification | Rows |
|---|---|
| Owner-approved | 20 |
| Proposed / awaiting owner approval | 30 |
| Superseded decision | 1 |
| Deferred to a later release | 5 |
| Explicit non-goal | 0 |
| Missing specification | 7 |
| Mock-only behaviour | 44 |
| Implemented | 0 |
| Partially implemented | 0 |
| Not implemented | 11 |
| Not verified | 7 |
| **Total** | **125** |

### 8.3 By mock state

| Mock state | Rows |
|---|---|
| main | 81 |
| partial | 13 |
| none | 30 |
| n/a | 1 |

### 8.4 Rows per group

R: 37, K: 30, I: 15, T: 3, V: 2, D: 2, S: 4, L: 4, A: 2, F: 2, E: 3, X: 4, MO: 7, N: 10

### 8.5 Section 7 entries by classification (not part of the 125 rows)

| Classification | Entries |
|---|---|
| Missing specification | 2 |
| Mock-only behaviour | 8 |
| Not verified | 2 |
| Owner-approved | 1 |
| Proposed / awaiting owner approval | 3 |
| Superseded decision | 3 |
| **Total** | **19** |

## 9. Unverified items

- Field-level fidelity of every "Aligned" page (only route, title, spec link and named features were compared).
- All smoke suites (needs a browser), axe results, route-load counts, diagram and hub link counts, `smoke:menu` 114/114 (so the issue menu rows K-01 to K-25 were checked in code and unit tests, not in a browser), the i18n audit (about 880 strings). (`npm run check` and `npm run size` were re-run on `origin/main`; see section 4.)
- Whether ADR-012 states the default of the kill switch `realtime.instance_push_enabled` (X-01).
- Initiative labels (I-05, I-09): classified per B39-6 (h) as stated in the docs; the owner's original message was not available to this report.
- MOCK-TODO rows 3, 4, 7 and 9 on mock `origin/main` (Mod+K link in rich text, per-platform arrays, 44 px targets, custom theme editor removal) were checked only by grep.
- Pseudo-locale support in the mock (not found by grep).
- The UI scaffold `draqen-ui` beyond its budget files.
- Doc statements about Linear behaviour are as marked in the source docs (observed or UNVERIFIED); this report did not re-observe Linear.
