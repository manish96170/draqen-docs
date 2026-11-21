# UI: Personal preferences (draft v0.1)

Status: draft from Nov 16 answers. Related: `ui/shell.md`, `ui/inbox.md`, Linear preferences doc, ADR-009.

| Section | Contents |
|---|---|
| Appearance and regional | Theme (light/dark/system/host; no user custom theme in v1, N4 a; only light and dark palettes ship, `system` follows the OS, `host` the embedding app; user themes are a later extension, design-system 3.1), density, font size (three steps: small 0.875, medium 1, large 1.125, N3), pointer cursor, underlined links, language, timezone, date/time/number formats, first weekday |
| Notifications | Matrix type x channel (inbox, email, Slack, Teams, push), digest schedule, quiet hours, snooze defaults; items locked by admin shown as managed |
| Shortcuts | Searchable list from `shortcuts.json`, conflict detection, rebinding, reset, "disable single-key shortcuts" toggle for accessibility |
| Behaviour | Default home, auto-assign to self on create / on start, comment submit key (`Enter` vs `Mod+Enter`), emoji conversion, open links in same tab, default issue view layout, remember last used type/team |
| Account and security | Profile (name, avatar, role titles), personal API keys, connected accounts (Slack, Git providers), sessions/devices (revoke), 2FA status (managed by host/auth realm), sign-out everywhere (via host) |
| Translation | Auto-translate content off/on-demand/auto, target language, show original toggle |
| Accessibility | Reduce motion, high contrast, larger targets, screen-reader hints, focus ring style |
| Layout | Reset sidebar layout, manage favorites, reset hidden items |
Stored in `user_prefs` (with workspace default inheritance X1); `GET/PATCH /v1/me/prefs`; applied instantly via tokens (no reload). Customers see a reduced version (appearance, language, notifications, translation, accessibility).

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Prefs (including shortcut overrides), Setting (effective subset) |
| On demand / RTK Query | notification prefs `GET/PATCH /v1/me/notification-prefs` via RTK Query |
| Mutations | `PATCH /v1/me/prefs` (queued, applied instantly through tokens) |
| Server fallback | none |
