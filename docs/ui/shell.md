# UI: App shell and navigation (reviewed)

Status: reviewed (shell); only minor open items in section 8. Related: ADR-003, ADR-006, `08-keyboard-shortcuts.md`, `15-performance-budget.md`.

## 1. Purpose
Frame for every page: navigation, search, notifications, mode (embedded/fullscreen), customer vs staff layout, theme/density.

## 2. Regions
```
+------------------------------------------------------------------+
| Sidebar (resizable, collapsible) | Top bar                        |
|  Top block                       |  [<][>][clock] Breadcrumbs  ... |
|  Personal                        |  View controls | Search | Bell | |
|  Favorites                       |  Fullscreen                     |
|  Teams tree                      +--------------------------------+
|  Workspace                       | Page content (+ optional peek   |
|  Bottom block                    | panel / details sidebar)        |
+------------------------------------------------------------------+
```
### 2.1 Sidebar (decided)
| Block | Content |
|---|---|
| Top | Workspace menu (name button, section 2.3; contains the workspace switcher when the user has several workspaces), global search button, **New issue** button (`C`) |
| Personal | Inbox (unread badge: count, dot or none, per user; `G I`), My issues (`G M`), Drafts (`G Shift+D`, count badge, batch 33 proposal) |
| Favorites | Pinned issues, views, projects, dashboards; drag to reorder (`Shift+F` toggles); **folders with nested items** (one level, batch 33 proposal; `ui/issue-list-surfaces.md` 1.2) |
| Teams tree | Each team expandable: Issues, Cycles, Projects, Views (items shown depend on team settings and permissions) |
| Workspace | Projects, Views, Customers, Dashboards, Roadmap (only if enabled by plan/permission) |
| Bottom | Settings (`G S`, section 2.4), user menu (profile, preferences, theme, language, log out via host); the help button is in the top bar (section 2.3) |
- Collapsible (icon rail) and resizable; state remembered per user. Mobile: drawer.
### 2.2 Top bar (decided)
Breadcrumbs, back/forward and recent-issues clock, view controls (filter `F`, display `Shift+V`, layout `Mod+B`), search box (opens command menu), notification bell (unread count, opens inbox panel), fullscreen toggle.

### 2.3 Menus (workspace, help, user) - added Nov 23, batch 26; proposals awaiting owner
Parity with Linear's workspace and help menus (`review/linear-settings-parity.md` rows 43 to 58). Every menu is a `Menu` kit component (roving focus, `Esc` returns focus, axe 0 serious) and every entry has a command-menu twin.

| Menu | Where | Entries (shown when ...) |
|---|---|---|
| Workspace menu | name button at the top of the sidebar (staff layout only) | **Settings** (`G S`); **Invite and manage members** (permission `admin.access`; opens `/admin/members`); **Switch workspace** (`O W`; only with two or more workspaces, host flag `workspaceSwitcher`; opens a list dialog); **Log out** |
| Help menu | help button in the top bar | **Keyboard shortcuts** (`Mod+/`); **Download apps** (hidden by default; only when the host sets `features.downloadApp`, or in standalone PWA mode after the first release; Draqen has no native app, the link is the host's); then, only when the host or workspace set the URL: **Docs** (`help.docs_url`), **Contact us** (`help.contact_url`), **Community** (`help.community_url`, Linear's Slack community; vendor-neutral), **Status** (`help.status_url`, a link to the operator's status page; the realtime and sync indicator in the shell is named "Sync status", never "Status"), **What's new** (`help.changelog_url`; a link, no in-app panel in the first release). With no URL set, the button opens the shortcut dialog directly |
| User menu | avatar button at the bottom of the sidebar (also in the customer layout, reduced) | **Profile** and **Preferences** (staff), theme, language, **Log out** |

Rules.
- **Help links are settings, off by default (autopilot pick 1, proposal).** Registry keys `help.docs_url`, `help.contact_url`, `help.community_url`, `help.status_url`, `help.changelog_url` (type string, https only, max 2,048, default null, scope workspace; `data-model/03`). A host may override each through the embed `features.help` object. No vendor URL is built in. Customers see the help menu only when the host sets `features.help.customers`.
- **Log out** never ends the session itself: it raises the host event `draqen:sign-out` after the pending-mutation prompt (D-F26-5). Linear's `Opt+Shift+Q` is **not copied** (Alt+Shift+letter is forbidden, `08`); Log out has no key binding, only the three menu entries and the command menu entry. Alternative `G Shift+Q` is a proposal awaiting owner.
- **Download apps** (one entry, in the Help menu; Linear's two download entries, one in its workspace menu and one in its help menu, are merged into it): a native app is a non-goal. In standalone mode after the first release the entry offers the PWA install (`ui/responsive-pwa.md`); otherwise it appears only when the host sets `features.downloadApp`.
- Work units: F26-U53 (help menu and settings) and F26-U54 (workspace menu, user menu, `G S`, `O W`), both S, counted in the first release; the settings registry rows belong to F03.

### 2.4 Settings shell (one side nav for every settings page) - added Nov 23, batch 26; proposal awaiting owner
`Settings` opens one layout with a left side nav and a content column; Personal and Admin pages share it (before this, Preferences had its own small menu and only Admin pages had the settings menu).

| Group | Entries |
|---|---|
| Personal | Preferences, Shortcuts, Profile, Security & access (two entries, one page `/preferences/account`: Profile is the first card, Security & access the rest; `ui/preferences.md`), Notifications, Code & reviews, Connected accounts (a section of Code & reviews and of Account), Agent personalization (after first release) |
| Issues | Labels, components, releases; Issue types; Fields; Workflows; SLAs; Issue templates (planned) |
| Projects | Project labels, Project templates, Project statuses, Project updates (all planned; `ui/admin-workspace.md`, `ui/planning.md`) |
| Features | AI & agents (after first release), Rules and gates, Loops (after first release), Customer requests, Document templates, Releases, Pulse (after first release), Asks, Custom emojis (after first release) |
| Integrations | All integrations, Repositories and code access, Webhooks, MCP server, MCP connectors (after first release), Google Sheets (after first release) |
| Administration | Workspace, Branding, Blueprints, Teams, Members, Groups, Permissions, Access tools, Auth realms, Workspace security, Issue security levels, Audit log, Retention, API keys, API usage, Applications, Usage & limits, Billing, Import & export (Import and Export tabs), Sync connectors, Translation |
| Your teams | one entry per team the user may administer, opening the team settings (`/admin/team/:team`) |

Rules: entries are filtered by permission and locked (visible, with the plan) by entitlement, as in `ui/admin.md` 3; a page that is planned but not built shows the placeholder "Planned, not in mock" with its spec document (mock only; the product does not show planned pages); a built page that no entry names falls into Administration so it is never unreachable; the customer layout shows only Preferences and Notifications; the search box filters the entries; narrow screens stack the nav above the content (`ui/responsive-pwa.md`). Naming notes: "Applications" is the nav label for OAuth applications (F19b); "Usage & limits" shows plan meters and limits, "Billing" is the separate page for plan, seats and invoices (F25; the spec file `ui/admin-billing.md` does not exist yet: Missing specification, Stage 1 review Dec 4 2026). Names follow Linear first (`glossary.md`, "Names: Linear first"). Security names are never bare: personal "Security & access", policy "Workspace security", S1 "Issue security levels", audit "Audit log".

## 3. Customisable layout (new requirement)
User can rearrange and hide sidebar items within what their role allows; admins can set the **workspace default** and lock parts.
- Per-user: reorder sections and teams, hide items, pin favourites, collapse groups, choose which team children show. Stored in `user_prefs.shell_layout jsonb`.
- Per-workspace default: `workspace_settings.shell_layout` (X1 inheritance: workspace default, role override, user override).
- Rule: customisation never grants access; items the user cannot access are not offered. Admin can mark an item **locked** (always visible/not movable).
- "Reset to default" always available.
- **Decided:** Phase 1 = reorder, hide, pin favourites, collapse groups, admin defaults + locks. Custom links/folders and page widget layouts are later.

## 4. Modes
| Mode | Behaviour |
|---|---|
| Embedded | Fills host content area; host header stays; `draqen:navigate` events to host (ADR-006); deep links are the `route` value plus `?peek=`, `?filter=`, `/new?title=` (F26 9.4, N20); share, TV, public KB and portal pages are deferred |
| Fullscreen | Fixed overlay covering the whole viewport (hides host header/menu), exit button and `Esc`, event `draqen:mode`; toggle in top bar and command menu |
| Standalone | Own login view and URL router (on-prem/PWA) |
| Customer layout | Simplified shell: My tickets, New ticket, Knowledge base, profile; no team/cycle concepts; selected by `member_type` |

## 5. Global behaviours
- Command menu (`Mod+K`) (decided): issue actions, navigation, search, preferences (theme, density, language, fullscreen), recents on empty input, admin settings shortcuts, AI prompt (Phase 4). Prefix search `i `, `p `, `u `, `t `, `l `, `f `, `d `. Entries are filtered by permission and plan.
- Keymap provider (ADR-003): chords, help dialog from `shortcuts.json`.
- Toasts with undo (`Mod+Z`), global error boundary, offline banner (first-release scope, F26), realtime connection indicator.
- Theme tokens, density, language from `user_prefs`; branding from workspace.
- Permissions: sidebar items from a `GET /v1/me/navigation` response computed server-side (roles, plan entitlements, team membership) so UI and API cannot disagree.

## 6. States
Loading: skeleton only on very first load, otherwise cached instantly. Empty workspace: onboarding checklist (create team, invite members, import). No access: friendly 403 page with admin contact. Error: retry with request id.

## 7. API
`GET /v1/me` (user, memberships, prefs), `GET /v1/me/navigation`, `PATCH /v1/me/prefs`, realtime `GET /v1/events`.

## 8. Decisions and remaining questions
Decided: customisation depth, fullscreen covers viewport, in-app workspace switcher (shown only when user has several workspaces), command menu scope.
Fullscreen shortcut: Linear has no in-app fullscreen shortcut (its desktop app relies on the OS: macOS Ctrl+Cmd+F, Windows/Linux F11; **unverified**); Draqen uses `G F` (rebindable) plus the top-bar button and command menu. Remaining: whether host can lock the workspace via attribute (`workspace` attr overrides switcher).
Status: **reviewed** (sections 2.3 and 2.4 added Nov 23 as proposals awaiting owner).

**Data access:** `ui/data-access.md`. This page differs: Synced: Team, Member, Status, Favorite, Branding, Terminology, Setting (effective subset), Prefs, Notification (unread badge). On demand: navigation, permissions, realtime config via platform endpoints (`/v1/me/navigation`, `/v1/me/permissions`, `/v1/me/realtime-config`). Mutations: sidebar layout and prefs writes (`PATCH /v1/me/prefs`, layout), favorites.
