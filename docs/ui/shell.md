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
| Top | Workspace switcher (if member of several), global search button, **New issue** button (`C`) |
| Personal | Inbox (unread badge, `G I`), My issues (`G M`) |
| Favorites | Pinned issues, views, projects, dashboards; drag to reorder (`Shift+F` toggles) |
| Teams tree | Each team expandable: Issues, Cycles, Projects, Views (items shown depend on team settings and permissions) |
| Workspace | Projects, Views, Customers, Dashboards, Roadmap (only if enabled by plan/permission) |
| Bottom | Settings, help/shortcuts (`Mod+/`), user menu (profile, preferences, theme, language, sign out via host) |
- Collapsible (icon rail) and resizable; state remembered per user. Mobile: drawer.
### 2.2 Top bar (decided)
Breadcrumbs, back/forward and recent-issues clock, view controls (filter `F`, display `Shift+V`, layout `Mod+B`), search box (opens command menu), notification bell (unread count, opens inbox panel), fullscreen toggle.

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
- Toasts with undo (`Mod+Z`), global error boundary, offline banner (launch scope, F26), realtime connection indicator.
- Theme tokens, density, language from `user_prefs`; branding from workspace.
- Permissions: sidebar items from a `GET /v1/me/navigation` response computed server-side (roles, plan entitlements, team membership) so UI and API cannot disagree.

## 6. States
Loading: skeleton only on very first load, otherwise cached instantly. Empty workspace: onboarding checklist (create team, invite members, import). No access: friendly 403 page with admin contact. Error: retry with request id.

## 7. API
`GET /v1/me` (user, memberships, prefs), `GET /v1/me/navigation`, `PATCH /v1/me/prefs`, realtime `GET /v1/events`.

## 8. Decisions and remaining questions
Decided: customisation depth, fullscreen covers viewport, in-app workspace switcher (shown only when user has several workspaces), command menu scope.
Fullscreen shortcut: Linear has no in-app fullscreen shortcut that I could find (its desktop app relies on the OS: macOS Ctrl+Cmd+F, Windows/Linux F11; **unverified**), so Draqen uses `G F` (rebindable) plus the top-bar button and command menu. Remaining: whether host can lock the workspace via attribute (`workspace` attr overrides switcher).
Status: **reviewed pending shortcut key**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Status, Favorite, Branding, Terminology, Setting (effective subset), Prefs, Notification (unread badge) |
| On demand / RTK Query | navigation, permissions, realtime config via platform endpoints (`/v1/me/navigation`, `/v1/me/permissions`, `/v1/me/realtime-config`) |
| Mutations | sidebar layout and prefs writes (`PATCH /v1/me/prefs`, layout), favorites |
| Server fallback | none |
