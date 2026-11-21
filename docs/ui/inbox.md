# UI: Inbox (draft v0.1)

Status: draft from Nov 16 answers. Related: `H1-H5` catalog, `08-keyboard-shortcuts.md`, ADR-004 (queue), data model 3.7.

## 1. Layout
Two panes: notification list (left) and live issue preview (right, same component as peek). Route `/inbox` (`G I`), phone: list then full-screen preview.
Top of list: filter chips by type, "Unread / All / Snoozed" toggle, mark-all-read (`Alt+U`), search in inbox (`Mod+F`).

## 2. Notification types (decided; all on by default)
Mentions and replies, assignments, status changes on subscribed issues, customer replies (external comments), SLA warnings and breaches, rule/automation notices, system notices (gate failures on my actions, import finished, export ready).
- **Group by issue:** one row per issue with a count and latest event summary; expanding shows individual events. Toggle per user.

## 3. Who controls what
| Level | Control |
|---|---|
| User (self) | Per type, per channel (inbox, email, Slack, Teams, push) enable/disable; digest settings; snooze |
| Admin | Can change defaults for the workspace/team and **override for any user** (stored with `set_by_admin`, shown to the user as managed); can lock specific types as mandatory (e.g. SLA breach to assignee) |
| Plan | Channels per plan (`16-editions-and-plans.md`) |
Data: `notification_prefs(user_id, workspace_id, channel, type, enabled, locked_by_admin, set_by_type)` with workspace/team defaults (X1).

## 4. Row anatomy and actions
Actor avatar, summary ("Maria commented on DQ-123"), issue key + title, project/customer chip, time, unread dot. Keys: `J/K` move, `Enter` open, `U` read/unread, `H` snooze (picker), `Backspace` delete/archive, `Shift+Backspace` delete read, `Shift+S` unsubscribe from the issue, `Alt+U` mark all read, `1..` reserved for triage in the Triage inbox only.
Snoozed items reappear at the chosen time (`snoozed_until`). Reminders on issues (`H` on an issue) land here too.

## 5. Realtime and badges
Unread count in sidebar and top-bar bell from the synced `Notification` entity (push for the `inbox` channel when push is effective, otherwise the poll, ADR-012); bell opens a quick panel (last 10) with "Open inbox". Browser/PWA push per prefs. Email digests batched by job queue (ADR-004).

## 6. Customer mode
Customers have a minimal notification centre (replies on my tickets, status changes), email-first; no group-by, no admin overrides visible.

## 7. API
`GET /v1/notifications?filter=...&first=50&after=`, `PATCH /v1/notifications/{id}` (read, snooze, archive), `POST /v1/notifications/mark-all-read`, `GET/PATCH /v1/me/notification-prefs`, admin: `GET/PATCH /v1/admin/users/{id}/notification-prefs`.

## 8. Open questions
1. Retention of read notifications (proposal 90 days, then purge).
2. Do rule notices go to the rule owner only or also assignees? (proposal: rule owner plus whoever the action targets)

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Notification (last 200 plus unread) |
| On demand / RTK Query | older notifications by `GET /v1/notifications` (RTK Query, cursor), notification prefs |
| Mutations | mark read, archive, snooze, mark all read (queued, optimistic) |
| Server fallback | `fetchEntity` for an issue outside local scope |
