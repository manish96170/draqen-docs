# UI: Responsive layouts, tablet, phone, PWA, offline (draft v0.1)

Status: draft from Nov 16 answers; launch slice applied Nov 20 (owner decisions N2, N7, N5, N12 in `features/DECISIONS-ANSWERED.md` batch 12). **Launch slice:** embedded mode with the shell, theme, i18n, keymap and poll-only realtime. **Post-launch (F26 10.1):** standalone PWA, service worker and web push (F26-U24), camera and voice input, the iframe bridge. The rows below describe the target behaviour; rows marked *post-launch* are not built at launch. Related: `15-performance-budget.md`, `ui/shell.md`.

| Topic (decided) | Behaviour |
|---|---|
| Breakpoints | Phone < 640 px, tablet 640 to 1023 px, desktop >= 1024 px (design-system 6.10) (container queries inside the Shadow DOM, not window width, so embedded areas behave) |
| Tablet | Sidebar collapses to icon rail, peek panel overlays, board horizontal scroll, touch targets 44 px on coarse pointers (`--dq-hit-min`, design-system 2.8 owns the value; N7) |
| Phone | Bottom tab bar (Inbox, My issues, Search, Create, Menu), swipe row actions, full-screen peek and issue detail with sticky action bar, filters in a bottom sheet, simplified tables (card list), customer layout optimised first |
| Camera and voice (*post-launch*) | Attach photo from camera, voice-to-text in editor/composer (browser speech API, fallback upload audio with transcription later), paste screenshots |
| PWA (*post-launch*) | Installable only in standalone mode (own origin), manifest, icons from branding, shortcuts, update prompt; not available inside host embedding |
| Mobile push (*post-launch*) | Web Push (VAPID) in standalone PWA (iOS requires installed PWA); per-device registration and revoke |
| Offline | Service worker caches shell and recent data (IndexedDB); read cached issues/lists, **queued writes** with `expected_version` and conflict UI; sync via `GET /v1/sync?since=` (idle polls use the cached head pointer `GET /v1/sync/head`); launch scope is metadata, `Notification` and the windowed `Issue` set, other screens read online (N1 C); unsynced work is durable in a separate small database, sign-out and membership removal are blocked while changes are unsynced (N5 b), and a queued edit older than 1 hour needs manual resolution (N16 b); offline banner and per-item pending state; limited to a size/age quota; attachments queued |
| Host embedding | Draqen module never registers a service worker in embedded mode (ADR-003: host controls caching); offline reads and the IndexedDB mutation queue work in embedded and standalone modes (F26 D-F26-12: no service worker when embedded; the queue waits in `blocked_auth` until the host supplies a token); the service worker and PWA install are standalone only. Storage threat model (N12): the host page is trusted and Shadow DOM is not a sandbox, so embedded engine databases are readable by any host script; hosts that do not accept that set `storage="memory"` (no persistence, no offline writes across reload). Hosts with `html { font-size: 62.5% }` are supported (text tokens are anchored on `.dq-root`, N3) |
Keyboard shortcuts remain for tablets with keyboards; gestures documented in help.
Open: iOS push/PWA constraints verification and a device test matrix (to define in testing strategy).

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | none (platform behaviour: layout, PWA, offline queue) |
| On demand / RTK Query | none |
| Mutations | pending-changes panel reads the mutation queue (F26 8.4) |
| Server fallback | none |
