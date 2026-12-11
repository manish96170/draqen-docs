# F26 UI shell, `<draqen-app>` element and local-first sync engine (feature doc, v1)

**F30 note (batch 13):** F30 is after the first release (draft). Archived (cold-tiered) issues are never local rows; `sync.scope_days` is clamped to `archive.after_days`; opening one is a server fetch with an Archived badge. See `F30-archive-tiering.md` section 9.

Status: ready for review. Owner: UI foundation (repo `draqen-ui`, folder `src/platform/`). Every other UI feature doc builds on the interfaces in section 2. Conventions: `features/_CONVENTIONS-v2.md`. Related: ADR-003 (embedding), ADR-006 (auth and routing), ADR-009 (i18n), ADR-012 (sync engine), `ui/shell.md`, `ui/preferences.md`, `ui/responsive-pwa.md`, `08-keyboard-shortcuts.md`, `15-performance-budget.md`, `12-api-conventions.md` (sections 4, 5, 6, 10), `catalogs/events.md` (1.4, 4.4), `data-model/03-...` (3.19 terminology, 3.24 branding, 3.26 regional, 3.34 `user_prefs`, config epochs), `data-model/02-...` (`issues`, `issue_events.sync_id`), `data-model/06-...` (`workspace_sync`, `change_log`).

---
## 1. Summary and scope

**What this feature is.** The browser runtime that every Draqen screen runs inside:
1. `<draqen-app>` custom element (Shadow DOM, React 19 root, CSS injection, portals, modes, host bridge, routing sync).
2. Local-first **sync engine** (IndexedDB + in-memory indexes in a Web Worker, delta apply, optimistic mutation queue, conflict handling, offline, multi-tab).
3. Platform services: Redux Toolkit store layout, RTK Query base, router, keymap provider, command menu framework, theming/branding/density, i18n runtime, preferences, app shell (sidebar, top bar, history), responsive layouts, PWA/push (standalone), error boundaries, telemetry, performance instrumentation.
4. Developer tooling: feature manifest + registry, dev harness, mock server, Playwright harness, size and perf budgets in CI.
5. Small backend: `GET /v1/me/navigation`, `GET/PATCH /v1/me/prefs`, `POST /v1/telemetry/ui`. Sync endpoints belong to F17 (`/v1/sync*`, `/v1/events*`); this doc states exactly what the client needs from them (section 2.3).

**In scope (first release).** Everything above, for staff (internal), customer and guest layouts, embedded, fullscreen and standalone modes, desktop/tablet/phone.

**Out of scope.** Feature screens (issue list, detail, boards... have their own docs), the design-system component library (`src/ui-kit/`, specified in `design-system.md`, which wins: Popover, Dialog, VirtualList, Picker, Toast, DnD primitives; F25 is billing, not the kit; this doc only fixes how the shell mounts the layer root, applies tokens/themes and registers shortcuts), server side of sync (F17), the rich-text editor (ADR-007 unit), notification delivery (F-notifications), auth server (A-identity), iframe-mode host page (infra unit, only the `postMessage` bridge contract is defined here, section 9.2.9).

**First-release scope vs later (owner decisions, `features/DECISIONS-ANSWERED.md` batch 12).** Sync engine scope is **partial local-first (N1 = C)**: the engine, with ADR-012's code structure kept so the scope can grow, holds metadata, `Notification` and the windowed `Issue` set (list, board, triage, peek); every other entity (comments, documents, KB, customers, dashboards, admin pages) is server-first through RTK Query (8.3). First-release slice (N2 = option 2): embedded mode, shell, theme, i18n, keymap and poll-only realtime behind the `RealtimeTransport` interface. Later (section 10.1): standalone PWA and web push (U24), iframe `postMessage` bridge (part of U03), camera and voice input, partial-scope tiers T2-T5 for 1M-issue workspaces, push transport and circuit breaker (U35, U36), realtime admin pages, engine benchmark harness (U40), custom sidebar links/folders and page widget layouts (shell.md section 3), CRDT collaborative editing sync (doc units own it, not this engine), real-time presence UI beyond heartbeat hook. Set-level assumptions: see `ui/README-ui-set.md`.

---
## 2. Dependencies

### 2.1 Interfaces consumed
| From | Interface | Assumption |
|---|---|---|
| Host app | `el.tokenProvider` (alias `getToken`) `async (opts?:{forceRefresh:boolean}) => string \| null` | Returns a valid bearer (Firebase ID token or OIDC token); `null` means signed out. Called before each request and on 401 once with `{forceRefresh:true}` (ADR-006). |
| F2 contract | Generated JS SDK `@draqen/api-client` (`src/api/generated/`) | Typed operations, `application/problem+json` errors, `X-Request-Id`. Platform wraps it in `http.js`; features call SDK only through `api()` of `src/platform/api/http.js`. |
| F17 sync | `GET /v1/sync/bootstrap?sections=&teams=&days=&cursor=&limit=`, `GET /v1/sync?since=&types=&limit=`, `GET /v1/events` (SSE), `GET /v1/events/poll?since=&channels=&wait=`, `GET /v1/me/realtime-config` (F17-U35/U41) | Shapes in 2.3 are F17's (F17 section 4 wins); only `src/platform/sync/wire.js` knows the wire. |
| Identity (A) | `GET /v1/me`, `GET /v1/me/permissions` | `me` returns `{user, workspace, member_type, memberships[], prefs(effective), entitlements{}, config_epochs{}, branding(effective), regional(effective)}`; permissions returns `{atoms: {"issue.read": {scope:"workspace"} \| {scope:"team", ids:[...]} }}`. UI uses it only to show/hide; the server always enforces. |
| Settings (03) | `settings` keys read via `me` (`prefs.default.*`, `shell.layout`, `sync.*` below) | Resolved effective values returned in `me.settings{}` (request R-F26-1). |
| Notifications | `POST /v1/me/push-devices` (register/revoke Web Push) | Used by the PWA unit only. |
| `design-system.md` (`src/ui-kit`, imported only as `@/ui-kit`) | `Portal`/`getLayerRoot(trigger)` and `LayerManager` (section 4.1), `Popover`, `Dialog`, `Sheet`, `Peek`, `Toast.show({undo})`, `VirtualList`, `Sidebar` reorder and the DnD engine `primitives/dnd` (`SortableList` is a ui-kit component, `reuse-architecture.md` FE-C15; the platform adds only the keyboard kit, U45), `Announcer`, `useContainerSize` | The kit renders overlays into the nearest layer root (`.dq-layer-root` inside the shadow root, or an open `<dialog>`); F26 creates that root (9.2.7) and `usePortalContainer()` is only a thin alias of `getLayerRoot`. Tokens are `--dq-*` (kit-owned, `tokens.json`); the host input surface is `--draqen-*` (design-system 3.2). |

### 2.2 Interfaces provided (JS public API; all feature docs code against these)
Single import path: `import {...} from '@draqen/platform'` (alias to `src/platform/index.js`). Types are JSDoc typedefs in `src/platform/types.js`. Anything not exported there is private.

```js
// ---- feature registration (src/features/<name>/feature.js, default export) ----
defineFeature({
  id: 'issue-list',                         // unique, kebab-case, equals folder name
  routes: [RouteDef],                       // 9.4
  entities: [EntityAdapter],                // 8.3 (only entities this feature owns)
  commands: [CommandSource],                // 9.9
  shortcuts: () => import('./shortcuts.json'), // merged by scripts/build-shortcuts.mjs
  i18n: ['issues'],                         // catalogue namespaces to lazy load with the feature
  reducers: { issueListUi: reducer },       // mounted with injectReducer, state key must start with feature prefix
  api: () => import('./api.js'),            // RTK Query injectEndpoints (non-synced endpoints only)
  prefetch: { idle: [() => import('./BoardView.jsx')] },
  settingsPages: [{ id, route, titleKey, atom }],   // appear in preferences/admin shells
})

// ---- data access (hooks; all are synchronous reads from local memory when data is local) ----
useEntity(type, id)                 // -> row | undefined ; row has `_pending`, `_failed` flags
useEntities(type, ids)              // -> row[] (same order; missing ids -> undefined entries)
useEntityQuery(spec)                // -> QueryResult, see below
useMeta(name)                       // tier-A lists: 'teams'|'statuses'|'labels'|'users'|... -> {ids, byId, all}
fetchEntity(type, idOrKey, opts?)   // server fallback outside local scope; merges into overflow cache -> Promise<row>
serverQuery(spec)                   // explicit server query (same spec), cached, -> Promise<{nodes, pageInfo, total?}>
useCount(spec)                      // local count when coverage complete, else server count (cached 30 s)
// QueryResult = { ids, total, groups?, partial, status:'ready'|'loading'|'refining'|'error', error?,
//                 setWindow(start,end), loadMore(), refresh() }
// spec = { type:'Issue', filter?:FilterAST, orderBy:[{field,dir:'asc'|'desc'}], groupBy?:string, subGroupBy?:string,
//          search?:string, include?:{archived?:boolean, deleted?:boolean}, key?:string }

// ---- writes ----
mutate({ type, id, op, patch, label, undoable=true, group })  // -> { mutationId, done: Promise<MutationResult> }
mutateBatch(ops, { label })                                    // one undo step; >=2 same-endpoint ops go to batch endpoint (<=250)
useUndo()                                                      // { undo(), redo(), canUndo, label }
useSyncStatus()                                                // { connection, pending, failed, bootstrap, storage, scope }

// ---- authz / entitlement (UI hints only) ----
useCan(atom, scope?)  useEntitlement(key)  useMemberType()  useSession()

// ---- routing ----
navigate(path, {replace, state})  <Link to prefetch>  useRoute()  useParams()  usePrefetch()
// ---- chrome ----
useTopBar({ title, crumbs, actions, viewControls })   // portal slots in top bar
toast({ title, body, undo, action, kind, durationMs })
usePortalContainer()  useMode()  usePrefs()  useBreakpoint()  // 'phone'|'tablet'|'desktop'
// ---- input ----
useShortcut(actionId, handler, {scope, enabled, allowInEditor})  useKeyScope(scopeId, {active})
// ---- text ----
useT()  // t(key, values) ; t.rich(key, values) ; terminology tokens injected automatically
useFormat() // date, time, dateTime, number, relative, list, duration (prefs-aware)
// ---- infrastructure ----
bus.on(name, fn) / bus.emit(name, payload)   // names: 'gate:failed','conflict:detected','mutation:state','entity:changed','route:changed','mode:changed'
telemetry.mark(name) / telemetry.measure(name, start, end) / telemetry.track(event, props)
```

**Contracts every feature must honour:**
1. Features read data only through the hooks above. They never open IndexedDB, never call `fetch`, never read `localStorage`.
2. Features mutate only through `mutate`/`mutateBatch` for synced entities; non-synced server endpoints use RTK Query endpoints injected via `api`.
3. Each feature declares its entities, local indexes, mutations and server fallbacks in its own doc section 9 and in `feature.js`.
4. DOM access uses `usePortalContainer()` for overlays; no `document.body`, no `window` key listeners (`useShortcut` only).
5. Text through `useT()`; no hard-coded user-facing strings (ESLint rule `draqen/no-literal-ui-strings`).

### 2.3 Sync wire contract (F17 owns and wins; copied from F17 section 4 and 4.1, adapted by `src/platform/sync/wire.js`)
Endpoints used: `GET /v1/sync/bootstrap` (one cursor-paged endpoint, `sections` selects the data; there is **no** `/v1/sync/bootstrap/{entity}`), `GET /v1/sync?since=` (delta), `GET /v1/events` (push channels only: SSE, or the WebSocket events route when the instance advertises `pushTransport=ws`), `GET /v1/events/poll` (all other channels). Transport choice and cadence: 8.6a and the ADR-012 amendments (8.6 keeps the frame and loop details).
```yaml
# x-owner: F17 (contract/notifications.yaml); consumed by F26. Do not diverge.
paths:
  /v1/sync/bootstrap:
    get:
      operationId: syncBootstrap          # x-rate-cost 5, atom me.drafts.manage, max 3 concurrent per user
      parameters:
        - { name: sections, in: query, schema: { type: string }, description: "comma list: meta, notifications, issues, comments, planning, views, customers; default per member type" }
        - { name: teams, in: query, schema: { type: string }, description: "comma uuids, intersected with the member's visible teams" }
        - { name: days, in: query, schema: { type: integer, minimum: 1, maximum: 365 }, description: "issues open or updated in the last N days; default setting sync.bootstrap_days (90)" }
        - { name: cursor, in: query, schema: { type: string }, description: "opaque HMAC cursor {L: last_sync_id, section, inner}, valid 30 min" }
        - { name: limit, in: query, schema: { type: integer, minimum: 50, maximum: 2000, default: 1000 } }
      responses: { "200": BootstrapPage (gzip) }
  /v1/sync:
    get:
      operationId: syncDelta              # x-rate-cost 2 + 0.05/entity
      parameters:
        - { name: since, in: query, required: true, schema: { type: integer, format: int64, minimum: 0 } }
        - { name: types, in: query, schema: { type: string }, description: "comma list of entity types; default all synced types" }
        - { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 1000, default: 500 } }
      responses: { "200": SyncPacket, "400": "since > last_sync_id", "410": "sync_expired (application/json Error {code, message})" }
components:
  schemas:
    BootstrapPage: { required: [last_sync_id, section, entities, done], properties: { last_sync_id: int64, section: string, entities: "SyncEntity[]", next_cursor: "string|null", done: boolean, scope: { teams: "uuid[]", days: integer } } }
    SyncPacket: { required: [since, to, last_sync_id, has_more, upserts, removes], properties: { since: int64, to: "int64 (cursor to store; never splits a transaction)", last_sync_id: int64, has_more: boolean, upserts: "SyncEntity[]", removes: "SyncTombstone[]", resync_types: "string[] (re-bootstrap those sections)" } }
    SyncEntity: { required: [type, id, version, sync_id, data], properties: { type: string, id: uuid, version: int64, sync_id: int64, data: "visible fields only" } }
    SyncTombstone: { required: [type, id, sync_id, reason], properties: { reason: "deleted | access_revoked | out_of_scope" } }
    Error: { required: [code, message], properties: { code: string, message: string, i18n_key: string, details: object } }   # sync_expired is HTTP 410
```
Hybrid note: only `inbox`, `issue:<id>` and `thread:<type>:<id>` are pushed; `ws`, `user`, `sys` are polled (F17 RULE-42); the first frame `subscribed {channels, poll_channels, poll_after_ms}` tells the client which. SSE (`GET /v1/events?channels=inbox[,issue:<id>,thread:<type>:<id>]` in hybrid mode, header `Last-Event-ID`): `retry: 2000`, `id: <sync_id>`, events `invalidate {type,id,sync_id,action,scope}`, `resync {reason,last_sync_id}`, `reconnect {after_ms}` (connection recycled after 14 min, reconnect immediately), `bye {reason}` (do not reconnect for 30 s), comment `: ping` every 15 s; one message per `(type,id)` per 250 ms. Poll: `GET /v1/events/poll?since=&channels=&limit=&wait=` returns `{nodes: ChangeMessage[], last_sync_id, has_more}` or 204; `wait` up to 20 s (long-poll). Kill switch `rt.sse_enabled`: `GET /v1/events` answers 503 + `Retry-After`, client falls back to poll within 30 s.

**Mapping done in `wire.js` (only place that knows the wire):**
- `SyncPacket.upserts[]` -> internal `{action: 'upsert', type, id, version, data, sync_id}`; `removes[]` -> `{action: 'remove', reason}`; cursor stored = `to`, never `last_sync_id`. Client ignores a change with `sync_id <= row._sid`.
- Bootstrap: client drives sections in the F26 priority order itself (p0 `meta`, p1 `issues` first page of visible teams, p2 `planning`, `views`, `notifications`, `customers`, `comments`) by calling `/v1/sync/bootstrap?sections=<s>&teams=&days=` and following `next_cursor`; parallelism = different `sections` in parallel (F17 allows). Resumable state `(section, cursor)` persisted in `meta.bootstrap_state`; a cursor older than 30 min restarts that section from the saved `last_sync_id`.
- `410` or `resync_types` -> RULE-15 (full or per-section re-bootstrap). `schema_version` comes from `GET /v1/version` (`ui_min_version` / `schema_version`); memory profiles are applied client side (`max_issues`, `days`). The server manifest, tiers and `scope_id` are delivered by F17-U31, which is a prerequisite of U13 (N22 b); `sync.force_partial` (U17) stays only as a rollout flag until U31 is deployed.
**Local set rule (the one first-release rule).** The engine holds the metadata, `Notification`, and the issues of the user's teams that are open or were updated within `sync.scope_days`, newest `updated_at` first, cut at `sync.max_issues`. Everything older or beyond the cut is server-first, and `scope.teams[].complete_*` is false past the cut (`complete_since` = oldest `updated_at` loaded when the section reached `done`). Scope tiers T1-T5 are after the first release (10.1).

**Echo rule used by the client:** none needed beyond per-entity watermark (`_sid`): a change with `sync_id <= row._sid` is ignored (own mutation acks already wrote the row).

**Requests to other units (already listed in section 3 for data, repeated here as interfaces):** `POST /v1/issues` **no longer accepts a client-supplied `id`** (D-07, batch 15, reverses N17 c for issues): the client sends `client_id` (an idempotency token; the server generates the primary key) and the engine keeps a **client-id to server-id map** (8.4a) to re-key optimistic rows; other synced entities that still accept client ids keep the ±24 h window rule and the "recreated" state (N17 c); mutation responses return the full updated entity plus `last_sync_id`; optional header `X-Draqen-Origin: undo` sets `issue_events.origin_tag='undo'` (events.md 1.x already has the value).

---
## 3. Data

No new tables. All data used is owned elsewhere.

| Table / setting | Owner | Use |
|---|---|---|
| `user_prefs` (3.34), `shell_layout` schema v1 | `data-model/03` section H | `GET/PATCH /v1/me/prefs` read/write; columns used exactly as named there. |
| `settings` keys `shell.layout`, `prefs.default.*` | `data-model/03` F | Inheritance chain default -> workspace -> role -> user, `lockable`; resolved server-side. |
| `config_epochs` | `data-model/03` | `GET /v1/me` and `GET /v1/me/navigation` return it; client refetches only changed config. |
| `branding` (3.24), `terminology` (3.19), `workspace_regional` (3.26), `languages`, `workspace_languages` | `data-model/03` | Delivered through `me` (effective values) and bootstrap `Config` chunk. |
| `change_log`, `workspace_sync` | `data-model/06` | Read by F17 endpoints only. |
| `issues` (02 3.6), other synced tables | 02, 04, 05 | Entity shapes of adapters (8.3) are the API representations, not table rows. |

**Requests (never redefining others' tables):**
- R-F26-1 (03 settings registry): add keys `sync.scope_days` (int, default 90, 7..365, scope workspace, lockable), `sync.max_issues` (int, default 50000, 1000..100000, scope workspace, `instance_max` 100000; ceiling per ADR-012 item 9 and S7, beyond it lists are server-driven), `sync.offline_enabled` (bool, registry default true, workspace; the effective default follows the size rule of U13, N23), `ui.telemetry_sample_rate` (int percent, default 10, instance), `ui.session_idle_wipe_hours` (int, default 0 = never, workspace; standalone only), `sync.manual_conflict_after_minutes` (int, default 60, 1..1440, workspace; N16 b: a queued edit whose base is older opens manual conflict resolution; 0 = always manual), `sync.force_partial` (bool, default false, instance; N22 b flag until F17-U31 is deployed). These are `setting_defs` data rows, not schema changes. `GET /v1/me` returns the effective values in `me.settings{}`.
- R-F28-8 (from F28, R2-O5): register the shell route `/explorer/frame`, rendered as a sandboxed iframe with an opaque origin (`sandbox="allow-scripts"`, no `allow-same-origin`), strict CSP, its own bundle entry; the host page passes the scoped explorer token by `postMessage` and never the session token; the iframe has no access to the sync store or storage.
- R-F26-2 (02 issues API): `client_id` idempotency token on create (D-07); the server generates `id`; `expected_version` on every PATCH; response entity + `last_sync_id`.
- R-F26-3 (01/identity): `GET /v1/me` includes `config_epochs`, `entitlements` (key -> bool), `member_type`, effective `prefs` with `sources` and `locked`, `settings{}` from R-F26-1, `workspace.{id, slug, name, default_language, rtl}`; and `GET /v1/me/permissions` as in 2.1.
- R-F26-4 (infra): standalone host serves `/manifest.webmanifest` generated from branding (name, icons, `theme_color`=accent) and `/sw.js` with `Service-Worker-Allowed: /`; embedded mode never requests them.
- R-F26-5 (01/identity + F17; **superseded**: the config is served by `GET /v1/me/realtime-config`, F17-U35/U41, ADR-012 amendments; the `GET /v1/me` `realtime` object below survives only as the legacy alias): `GET /v1/me` includes `realtime: {requested_mode, effective_mode, reason, mode (= effective_mode, legacy alias), push: ws|sse|none, poll_after_ms}` (from `realtime.mode`, deployment flag `features.push`, `realtime.instance_push_enabled`; `push` is `none` in a default deployment and the effective mode is then `poll` whatever was requested); until it lands the client assumes the safe default **`poll`** (default deployments have no push transport) and upgrades itself when `realtime-config` says `push_available`; if it guessed push, it corrects itself from the first `subscribed` frame or falls back to polling after a failed push connect (RULE-39 of F17). `POST /v1/events/ticket` (single-use 30 s WS ticket) is F17 unit U32.

**Migration ordering.** No migrations of our own. Backend units U26-U28 depend on `user_prefs`, `settings`, `config_epochs` migrations (03: `0009_settings`, prefs migration) and the `me.*` atoms (catalogue, already present).

**Browser-side data (IndexedDB) schema** is specified in 8.2 (it is "data" for this feature).

---
## 4. API contract
`contract/shell.yaml` content (complete, valid OpenAPI 3.1; the file is at the end of this section).

Behaviour notes (binding):
- `GET /v1/me/navigation`: always computed server-side from member type, roles/atoms, plan entitlements and team membership, never from client input. Supports `If-None-Match` with `ETag` = hash of (`roles_epoch`, `settings_epoch`, `workflow_epoch`, team membership version, entitlement version, language); `304` when unchanged. Rate-limit cost 1. Permission `me.permissions.read` (baseline). No entitlement key. No idempotency (read).
- `GET /v1/me/prefs`: own row only, `me.prefs.edit` (baseline). Returns values (nullable = inherit), effective (resolved), `sources` per key (`user|role|workspace|default`), `locked` keys, `version`.
- `PATCH /v1/me/prefs`: partial; omitted = unchanged; `null` = reset to inherit; `expected_version` optional but sent by the engine (409 `conflict` with current object); `Idempotency-Key` honoured 24 h; setting a locked key -> `422 validation_failed` with field code `setting_locked`; `ui_language` not enabled -> field code `language_disabled`; `shell_layout` writes need `me.layout.edit` (else field code `forbidden_field`), unknown/inaccessible ids are dropped silently and returned normalised; max 200 `shortcut_overrides` keys, ids must exist in the shipped `shortcuts.json` (checked against the registry embedded in the API at build time). Customers/guests: only the reduced allow-list (appearance, language, notifications, translation, accessibility); others -> field code `forbidden_field`. Emits `user_prefs.updated` (keys only). Rate-limit cost 2.
- `POST /v1/telemetry/ui`: auth required, any member type, `me.permissions.read`; max 100 events and 64 KB; always `202`; server samples and drops silently over quota; never stores content strings (fields allow-listed).

```yaml
# contract/shell.yaml
openapi: 3.1.0
info: { title: Draqen shell (me/navigation, me/prefs, telemetry), version: 1.0.0 }
paths:
  /v1/me/navigation:
    get:
      operationId: getMyNavigation
      summary: Server-computed navigation for the current member
      x-permission: me.permissions.read
      x-rate-limit-cost: 1
      parameters:
        - { name: If-None-Match, in: header, schema: { type: string } }
        - { name: Accept-Language, in: header, schema: { type: string } }
      responses:
        "200":
          description: Navigation tree
          headers: { ETag: { schema: { type: string } } }
          content: { application/json: { schema: { $ref: "#/components/schemas/Navigation" } } }
        "304": { description: Not modified }
        "401": { $ref: "#/components/responses/Problem" }
        "403": { $ref: "#/components/responses/Problem" }
        "429": { $ref: "#/components/responses/Problem" }
  /v1/me/prefs:
    get:
      operationId: getMyPrefs
      x-permission: me.prefs.edit
      x-rate-limit-cost: 1
      responses:
        "200": { content: { application/json: { schema: { $ref: "#/components/schemas/PrefsView" } } }, description: OK }
        "401": { $ref: "#/components/responses/Problem" }
    patch:
      operationId: patchMyPrefs
      x-permission: me.prefs.edit
      x-extra-permission-for-shell-layout: me.layout.edit
      x-rate-limit-cost: 2
      x-idempotent: true
      parameters:
        - { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 64 } }
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: "#/components/schemas/PrefsPatch" } } }
      responses:
        "200": { description: Updated, content: { application/json: { schema: { $ref: "#/components/schemas/PrefsView" } } } }
        "401": { $ref: "#/components/responses/Problem" }
        "409": { description: "conflict: expected_version mismatch (body carries current PrefsView in extensions.current)", content: { application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } } } }
        "422": { description: "validation_failed with fields[].code in setting_locked, language_disabled, forbidden_field, too_many_overrides, unknown_shortcut_action", content: { application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } } } }
        "429": { $ref: "#/components/responses/Problem" }
  /v1/telemetry/ui:
    post:
      operationId: postUiTelemetry
      x-permission: me.permissions.read
      x-rate-limit-cost: 1
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: "#/components/schemas/UiTelemetryBatch" } } }
      responses:
        "202": { description: Accepted (possibly sampled out) }
        "400": { $ref: "#/components/responses/Problem" }
        "401": { $ref: "#/components/responses/Problem" }
        "429": { $ref: "#/components/responses/Problem" }
components:
  responses:
    Problem: { description: Error, content: { application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal] }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields:
          type: array
          items: { type: object, required: [path, message, code], properties: { path: { type: string }, message: { type: string }, code: { type: string } } }
        extensions: { type: object, additionalProperties: true }
    Navigation:
      type: object
      required: [version, mode, items, routes, layout_default, config_epochs]
      properties:
        version: { type: string, description: same as ETag }
        mode: { type: string, enum: [staff, customer, guest] }   # nav mode; member_type `internal` maps to `staff`
        config_epochs: { type: object, additionalProperties: { type: integer, format: int64 } }
        layout_default:
          description: shell_layout v1 resolved workspace -> role default (user value not included)
          $ref: "#/components/schemas/ShellLayoutV1"
        items:
          type: object
          required: [personal, teams, workspace, bottom]
          properties:
            personal: { type: array, items: { $ref: "#/components/schemas/NavItem" } }
            teams: { type: array, items: { $ref: "#/components/schemas/NavTeam" } }
            workspace: { type: array, items: { $ref: "#/components/schemas/NavItem" } }
            bottom: { type: array, items: { $ref: "#/components/schemas/NavItem" } }
            customer: { type: array, items: { $ref: "#/components/schemas/NavItem" }, description: only when mode is customer or guest }
        routes:
          type: array
          items: { type: string }
          description: allow-list of route ids (guards use it); ids are the `id` field of RouteDef
        features: { type: object, additionalProperties: { type: boolean }, description: entitlement key -> enabled }
        admin:
          type: array
          items: { $ref: "#/components/schemas/NavItem" }
          description: admin/settings entries the member may open (one per admin page the member holds an atom for)
        workspaces:
          type: array
          description: other workspaces of this user (switcher); empty hides the switcher
          items: { type: object, required: [id, slug, name], properties: { id: { type: string, format: uuid }, slug: { type: string }, name: { type: string }, logo_url: { type: string, nullable: true } } }
    NavItem:
      type: object
      required: [id, route_id, label_key]
      properties:
        id: { type: string, description: "stable id used by shell_layout, e.g. inbox, my_issues, projects" }
        route_id: { type: string }
        path: { type: string, description: "default path for the route, e.g. /inbox" }
        label_key: { type: string, description: i18n key; terminology tokens are resolved client side }
        icon: { type: string }
        badge: { type: string, enum: [inbox_unread, triage_count, to_review, none], default: none }
        locked: { type: boolean, description: admin locked in default layout }
        requires: { type: object, properties: { atom: { type: string }, entitlement: { type: string } } }
    NavTeam:
      type: object
      required: [id, key, name, children]
      properties:
        id: { type: string, format: uuid }
        key: { type: string }
        name: { type: string }
        icon: { type: string, nullable: true }
        color: { type: string, nullable: true }
        children: { type: array, items: { $ref: "#/components/schemas/NavItem" }, description: "issues, triage, cycles, projects, views, archive: only those enabled by team settings and allowed" }
    ShellLayoutV1:
      type: object
      required: [v]
      properties:
        v: { type: integer, enum: [1] }
        sidebar:
          type: object
          properties:
            collapsed: { type: boolean }
            width: { type: integer, minimum: 200, maximum: 400 }
            sections: { type: array, items: { type: object, required: [id], properties: { id: { type: string }, hidden: { type: boolean }, collapsed: { type: boolean }, order: { type: array, items: { type: string } }, items: { description: array of item ids or a map team id -> {collapsed, hidden_children}, oneOf: [ { type: array, items: { type: string } }, { type: object, additionalProperties: true } ] }, hidden_items: { type: array, items: { type: string } } } } }
            pinned: { type: array, items: { type: object, required: [type, id], properties: { type: { type: string, enum: [issue, project, saved_view_pin, dashboard, document] }, id: { type: string } } } }
        locked: { type: array, items: { type: string } }
    PrefsValues:
      type: object
      description: every property nullable (null = inherit); names are the user_prefs columns
      properties:
        theme: { type: string, enum: [light, dark, system, host], nullable: true }   # `custom` removed for users (N4 a, D-ds-18)
        custom_theme: { type: object, additionalProperties: true, nullable: true }   # reserved/unused in v1, always null, rejected while `ui.user_custom_themes` is off; server rejects unknown theme values, client falls back to `system` (design-system 3.1 Extension path)
        density: { type: string, enum: [compact, comfortable], nullable: true }
        font_size: { type: string, enum: [small, medium, large], nullable: true }
        ui_language: { type: string, nullable: true }
        timezone: { type: string, nullable: true }
        date_format: { type: string, enum: [locale, YYYY-MM-DD, DD/MM/YYYY, MM/DD/YYYY], nullable: true }
        time_format: { type: string, enum: [locale, 12h, 24h], nullable: true }
        number_format: { type: string, nullable: true }
        first_weekday: { type: integer, minimum: 0, maximum: 6, nullable: true }
        pointer_cursor: { type: boolean, nullable: true }
        underline_links: { type: boolean, nullable: true }
        reduce_motion: { type: boolean, nullable: true }
        high_contrast: { type: boolean, nullable: true }
        larger_targets: { type: boolean, nullable: true }
        focus_ring: { type: string, enum: [default, strong], nullable: true }
        disable_single_key_shortcuts: { type: boolean, nullable: true }
        shortcut_overrides:
          type: object
          properties:
            v: { type: integer, enum: [1] }
            bindings: { type: object, additionalProperties: { type: string, nullable: true }, maxProperties: 200 }
        default_home: { type: string, enum: [inbox, my_issues, team, dashboard, saved_view], nullable: true }
        default_home_ref_id: { type: string, format: uuid, nullable: true }
        auto_assign_on_create: { type: boolean, nullable: true }
        auto_assign_on_start: { type: boolean, nullable: true }
        comment_submit_key: { type: string, enum: [enter, mod_enter], nullable: true }
        emoji_conversion: { type: boolean, nullable: true }
        open_links_same_tab: { type: boolean, nullable: true }
        remember_last_type_team: { type: boolean, nullable: true }
        default_issue_layout: { type: string, enum: [list, board, timeline, table], nullable: true }
        translate_mode: { type: string, enum: [off, on_demand, auto], nullable: true }
        translate_to: { type: string, nullable: true }
        show_original: { type: boolean, nullable: true }
        shell_layout: { $ref: "#/components/schemas/ShellLayoutV1" }
    PrefsView:
      type: object
      required: [values, effective, sources, locked, version]
      properties:
        values: { $ref: "#/components/schemas/PrefsValues" }
        effective: { $ref: "#/components/schemas/PrefsValues" }
        sources: { type: object, additionalProperties: { type: string, enum: [user, role, workspace, default] } }
        locked: { type: array, items: { type: string } }
        version: { type: integer }
    PrefsPatch:
      allOf:
        - { $ref: "#/components/schemas/PrefsValues" }
        - type: object
          properties:
            expected_version: { type: integer }
      unevaluatedProperties: false
    UiTelemetryBatch:
      type: object
      required: [session_id, app_version, events]
      properties:
        session_id: { type: string, maxLength: 36 }
        app_version: { type: string, maxLength: 32 }
        mode: { type: string, enum: [embedded, fullscreen, standalone] }
        events:
          type: array
          maxItems: 100
          items:
            type: object
            required: [t, name]
            properties:
              t: { type: integer, description: epoch ms }
              kind: { type: string, enum: [error, vital, timing, event] }
              name: { type: string, maxLength: 64 }
              value: { type: number }
              route_id: { type: string, maxLength: 64 }
              request_id: { type: string, maxLength: 64 }
              code: { type: string, maxLength: 64 }
              attrs: { type: object, additionalProperties: { type: [string, number, boolean] }, maxProperties: 12 }
```

---
## 5. Events, notifications, webhooks, realtime

**Emitted by this feature's backend:** `user_prefs.updated` (catalogue 3.x; payload `user_id`, `keys[]`; channel `user`). No new events. No webhooks, no notifications.

**Consumed (client side, via SSE/poll `change_log` invalidations, events.md 4.4):**
| Channel / `type` | Client reaction |
|---|---|
| `ws` entity types (`Issue`, `Project`, `Cycle`, `Team`, `Member`, `View`, ...) | trigger `deltaSoon()` (debounce 50 ms) -> `GET /v1/sync?since=` -> apply. |
| `Config` (`config_version.published`, `terminology.updated`, `branding.updated`, `regional.updated`, `setting.updated`) on `sys` | refetch `GET /v1/me` (compare `config_epochs`), apply branding/terminology/regional live; refetch `/v1/me/navigation`. |
| `Authz` (`role.published`, `role_assignment.*`, `elevation.*`) on `sys` | refetch `/v1/me/permissions` + `/v1/me/navigation`; compare manifest `scope_id`; `rescope()` (8.6). |
| `Prefs` (`user_prefs.updated`) on `user` | refetch `GET /v1/me/prefs` unless own echo (same `version`). Other tabs/devices update instantly. |
| `Notification` on `inbox` | upsert Notification entity (inbox unread badge, `draqen:unread`). |
| `Job` on `job:<id>` | invalidate RTK Query tags `Job:<id>` (import/export progress screens). |
| `issue:<id>` channel | subscribed only while an issue detail is open (`useIssueChannel(id)`), child entities (comments, attachments...) refetch via RTK Query tags. |

Realtime requirements (hybrid, answered Nov 17; the targets below apply per **effective** mode, and default deployments are effective `poll` with the poll targets only): invalidation of subscribed objects (open issue, inbox, active comment thread) to visible < 1 s p95; everything else (lists, boards, other teams, `Config`, `Prefs`) arrives by polling at the effective `realtime.poll_interval_s` (default 5, range 1..60; hidden tab 60 s; server hint can only slow it; ADR-012 amendments, 8.6a), so about interval + 1 s (default about 6 s), not < 5 s. Addenda: none needed (`catalogs/addenda/F26-*.md` not created; no new events/atoms).

---
## 6. Permissions and visibility
- Atoms used (all existing): `me.permissions.read` (navigation, telemetry; baseline), `me.prefs.edit` (prefs; baseline), `me.layout.edit` (sidebar layout writes; internal only), `workspace.read` (branding/terminology/regional visible to shell), `workspace.settings.edit` (reset another user's layout is done in admin, not here), `me.drafts.manage` (drafts + offline queue are allowed to every active member), `me.notifications.manage` (push device registration).
- Navigation item atoms (server-side filter, client never re-derives): inbox `me.notifications.manage`; my_issues `issue.read`; triage `issue.triage`; team issues `issue.read` at team scope; cycles `cycle.read`; projects `project.read`; views `view.read`; dashboards `dashboard.read`; customers `customer.read`; roadmap `roadmap.read` + entitlement `roadmap`; docs `doc.read`; knowledge base `kb.read.internal`; settings entries per admin page atom (`workspace.settings.edit`, `workflow.edit`, `role.manage`, ... as `ui/admin*.md`).
- Scopes: workspace, team, project (as atom catalogue). Customer/guest: `mode=customer|guest`: items limited to My tickets, New ticket, Knowledge base, profile; `GET /v1/me/navigation` returns `items.customer` and empty `teams`.
- Security-level, customer-visibility and hidden-status rules are applied server-side in sync (F17): the client never filters sensitive data, and `access_revoked` tombstones purge local copies (RULE-16).
- Audit level: none for reads; `PATCH /v1/me/prefs` is not audited (event `user_prefs.updated` carries keys only).
- Tenant isolation: all endpoints use the token's workspace; IndexedDB name includes workspace and user (RULE-1).

---
## 7. Business rules and edge cases (each testable)

**Element and host**
- RULE-1: DB name is `draqen:<workspace_id>:<user_id>:g<N>` (base name plus generation suffix, 8.2.5; the active generation is recorded in the small `draqen:<ws>:<user>:registry` DB, device index `draqen:_index`); the module never reads or writes host `localStorage`, `sessionStorage`, cookies or host IndexedDB names; all persisted client data lives in that DB (plus the prefix-scoped Cache Storage `draqen-shell-v<n>` in standalone, plus user-data caches `draqen-user-*`).
- RULE-2: Attributes and properties are mirrored: setting `route` attribute or `el.route` navigates without emitting `draqen:navigate` (source `host`); internal navigation emits exactly one `draqen:navigate` per transition.
- RULE-3: `connectedCallback` mounts once; `disconnectedCallback` unmounts after a 0-ms microtask check (moves within the DOM that reconnect immediately do not unmount); `unmount` flushes the mutation queue persistence (not the network), closes the SSE stream, releases the leader lock, and `root.unmount()`s React.
- RULE-4: Two `<draqen-app>` on one page with the same workspace+user share the worker-less coordination (Web Locks leader, BroadcastChannel) exactly like two tabs; different workspaces use different DBs.
- RULE-5: No global listeners on `document`/`window` except: `online/offline`, `visibilitychange`, `pagehide`; all `keydown` handling is on the host element (RULE-36).
- RULE-6: Fullscreen: `mode="fullscreen"` covers the viewport with `z-index: var(--draqen-fullscreen-z, 2147483000)`; `Esc` (when no overlay is open) and the exit button restore `embedded`; event `draqen:mode` `{mode, previous}` fires once; focus returns to the element that triggered it.
- RULE-7: Token handling: before each request call `tokenProvider()`; cache the token in memory until `exp - 60 s` (parsed from JWT `exp` if decodable, else 5 min); on 401 call `tokenProvider({forceRefresh:true})` once and retry the request once; second 401 emits `draqen:auth-error {code:'unauthenticated', status:401}`, pauses sync and mutation queue (state `blocked_auth`), and keeps local data. `tokenProvider()` returning `null` or throwing twice in a row also gives state `blocked_auth` (data kept, sync and queue paused, `draqen:auth-error {code:'unauthenticated'}`); local data is wiped only by the RULE-24 triggers.
- RULE-8: 403 `not_a_member` / membership removed on `GET /v1/me` -> delete this workspace DB, show the "No access" state, emit `draqen:auth-error {code:'forbidden', status:403}`.
- RULE-9: `base-path` is stripped from emitted paths and prepended in `fullPath` of `draqen:navigate` detail; paths not starting with `/` are rejected (ignored with console warning).

**Sync and data**
- RULE-10: First render of the shell requires only: IDB `meta` hydrate (<= 150 ms p95), `me` and `navigation` (from cache then revalidated). A skeleton appears only when no IDB cache exists (first ever load for this user).
- RULE-11: Bootstrap order: priority 0 = section `meta` (me, config, teams, statuses, workflows, issue types, labels, users/members, field defs/configs, terminology, branding, favorites) -> render; priority 1 = first page of `issues` for in-scope teams (default `limit` 1000, `updated_at desc`) -> lists usable; priority 2 = `planning`, `views`, `notifications`, `customers`, `comments` and remaining issue pages in the background with at most 3 parallel requests (the F17 per-user limit today, section 2.3; 4 once the F17-U31 manifest lands, ADR-012 S7 amendment and 8.8) and `requestIdleCallback` yielding every 20 ms of apply work.
- RULE-12: Bootstrap is resumable: progress persisted per `(section, cursor)` in `meta.bootstrap_state`; an interrupted bootstrap resumes on next open; completion is marked only when all chunks applied and delta caught up from the manifest watermark.
- RULE-13: Delta apply is transactional: each page is applied in one IDB readwrite transaction together with `meta.last_sync_id`; a failed transaction leaves both unchanged and the page is retried; memory is updated only after commit (or immediately in memory-only mode).
- RULE-14: Per-entity watermark `_sid`; a change with `sync_id <= _sid` is ignored; a change for an entity with a tombstone whose `sid >= change.sync_id` is ignored; `create`/`update` with larger sid after tombstone clears it (restore).
- RULE-15: `410 sync_expired` or manifest `schema_version` mismatch or `scope_id` change with removed teams triggers re-bootstrap (full for 410/schema, partial `rescope()` for scope). Pending mutations are preserved across re-bootstrap and re-applied on top (rebased).
- RULE-16: Delta `removes[].reason` (F17: `deleted | access_revoked | out_of_scope`): `deleted` and `out_of_scope` delete the local row and its detail/child caches; `access_revoked` additionally purges: `issue_details`, `query_cache` entries containing the id, pending mutations on it (-> failed `forbidden`), and, for `Team` removals, all issues with that `team_id` (index scan); open routes on it render the Forbidden state.
- RULE-17: Tombstones are kept 35 days (change_log retention 30 d + margin) then purged during idle after bootstrap.
- RULE-18: Own mutation acks write the returned entity as base immediately with `_sid = last_sync_id`; the echo in the next delta is dropped by RULE-14.
- RULE-19: Local query results are authoritative only when coverage is complete (`analyzeCoverage` returns `complete:true`); otherwise `partial:true`, results are marked provisional and the server query runs concurrently (8.5.6). A list is never shown as "empty" while `partial` and server request pending (skeleton rows after 150 ms only if no local rows).
- RULE-20: Issue rows in bootstrap/delta are list-weight (no description JSON, no comments). Detail data is fetched on open via `fetchEntity('Issue', id, {detail:true})`, stored in `issue_details` (LRU 500) and refreshed by `issue:<id>` invalidations.
- RULE-21: Sorting is by comparator functions identical to the server order (`priority` rank 1,2,3,4,0; nulls last; `sort_key` bytewise; ties by `id`); string sorts use `Intl.Collator(lang, {numeric:true, sensitivity:'base'})` locally and are marked approximate when merged with server pages (server order wins past the local prefix).
- RULE-22: Memory cap `max_issues` (default 50 000 desktop, ceiling 100 000 by setting, 15 000 mobile, 5 000 customer) is enforced by LRU eviction in the order (steps 3 and 5 of the quota ladder in `browser-database.md` section 10, which adds the 70/85/95% `storage.estimate` thresholds and N=30 day LRU steps under pressure): closed beyond horizon, then open beyond tier 3, never tiers 1-2, never rows with pending mutations, never the opened issue(s). Evicted rows are removed from memory and IDB; they remain reachable via server fallback.
- RULE-23: Storage quota: `QuotaExceededError` on any write switches persistence to `degraded` (memory-only) for the session, shows a non-blocking banner once, and keeps functioning (degradation steps: stop `comment_cache`/`issue_details`, evict by the ladder, shrink scope, server-only, memory-only; `browser-database.md` section 10); the next open retries persistence after clearing `query_cache` and `issue_details` first. In embedded mode the attribute `storage="memory"` (N12 b) starts the engine in memory-only persistence from the start; the host page is trusted and Shadow DOM is not a sandbox (N12 a).
- RULE-24: The wipe triggers are: host `signOut()` or the `signed-out` path, membership 403 (RULE-8), realm or user change, `SCHEMA_VERSION` downgrade, and an explicit user action after the prompt. A missing or throwing `tokenProvider` is not a trigger (RULE-7). These delete the affected DB(s) (`indexedDB.deleteDatabase`) and clear Cache Storage entries `draqen-user-*` (the shell cache `draqen-shell-*` holds no user data and is kept, except on a full wipe from the host); sign-out always wipes (ADR-012 item 10; there is no `sync.wipe_on_logout` knob); on sign-out all `draqen:*:<user_id>` DBs are removed. **Unsynced work (N5 b):** sign-out and membership removal first check the mutation queue: with unsynced mutations the user sees an "N unsynced changes" prompt (stay and sync, or discard and sign out); a forced sign-out by the host or realm removes the data when the prompt cannot be shown; this loss is accepted (N5 c, server draft parking, was not adopted). `mutations` and `blobs` live in the separate database `draqen:<workspace>:<user>:q`, which the quota and eviction ladder never touches; it is wiped by RULE-24 only after the prompt. Safari eviction of script-writable storage after about 7 days stays to be verified in the spike suite before any server-side draft parking (N5 c) is considered.
- RULE-25: Multi-tab: exactly one leader per DB holds the Web Lock `draqen:<db>:leader` and owns network sync, IDB writes of entities, and mutation sending; followers apply broadcast delta batches to memory only (0 entity writes, S7 H14) and forward new mutations to the leader (`mut-added`) or write mutation rows themselves and ping the leader; mutation forwarding was not in the S7 prototype and is verified by `multitab.spec`. Compaction, eviction, tombstone purge and orphan GC are leader-only. Leader loss promotes a follower within 1 s (lock released on tab close or crash). Follower mutation forwarding is prototyped and verified in U20 (N9 a: one engine per tab with leader election; a SharedWorker engine (N9 b) only if tab memory becomes a measured problem).
- RULE-26: Without `navigator.locks` or `BroadcastChannel`, each tab runs standalone (own sync, own queue sending guarded by `Idempotency-Key`); safe but chattier.
- RULE-27: Worker crash: restart up to 3 times with exponential backoff, then the engine goes to server-only mode (`sync.engine = server_only` behaviour) with a "reduced mode" banner (also when CSP blocks workers; N10 c: there is no inline engine). The UI shows no error unless data cannot load at all. A size-aware inline ladder is added only if a target host's CSP blocks workers (10.1).

**Mutations and conflicts**
- RULE-28: Every `mutate` applies to the local overlay in the same task (visible next frame), persists a mutation row (IndexedDB) before the network call, sends with `Idempotency-Key = mutation.id` and `expected_version` = the server-confirmed version at send time (rebased across earlier queued mutations on the same entity). Issue creates send `client_id` (8.4a).
- RULE-29: Ordering: per entity strictly serial (queue order); across entities up to 4 in flight; a mutation with `dependsOn` waits for it. Consecutive `queued` (not sent) updates of one entity are coalesced into one request (merged `patch`, label of the last), unless they belong to different `group`s.
- RULE-30: Retry policy: network error or 5xx -> retry after 1,2,4,8,16 s (+-20% jitter), 5 attempts, then state `failed` (kept, shown in pending panel with Retry/Discard); 429 -> honour `Retry-After` and pause the whole queue; 408/timeout 30 s same as network; 401 per RULE-7. Offline (`navigator.onLine=false` or fetch TypeError): state `queued`, no attempt counting; flush on `online` and on SSE reconnect.
- RULE-31: `409 conflict`: scalar fields (adapter `conflict:'lww'`) are re-sent immediately with the current `version` from the response body (last writer by server order wins: the retried change overwrites the remote one); if the remote change touched the same field and value differs, a quiet toast "Overwrote <name>'s change" with Undo is shown (setting `ui.conflict_toasts`, default on). Fields declared `conflict:'manual'` (rich text, structured config) open `ConflictDialog` (3-way: base, theirs, mine; actions Keep mine / Take theirs / Edit merged) and block that field's queue until resolved; other entities continue. Deleted remotely (`404`/`remove`) -> rollback + toast "Item was deleted" with Restore when the actor has the atom. **Replay age (N16 b):** a queued edit whose base is older than `sync.manual_conflict_after_minutes` (default 60) never takes the silent last-writer-wins retry; it opens the manual conflict dialog like rich text. Auto-merge of rich text (N16 c) is later.
- RULE-32: `422 gate_failed`: rollback is NOT applied; the mutation moves to `blocked_gate` and `bus.emit('gate:failed', {mutationId, entity, gate})` is published; the workflow feature opens its dialog and calls `mutation.retryWith(extraPatch)` (same PATCH including status and the missing fields, atomic) or `mutation.cancel()` (rollback). Without a subscriber within 100 ms the engine shows a generic toast with the gate message and rolls back.
- RULE-33: Other 4xx (`validation_failed`, `forbidden`, `not_found`, `entitlement_required`): rollback overlay, reject `done` with a `DraqenError {code, status, requestId, fields}`, toast with message and request id (Copy) unless `silent:true`.
- RULE-34: Undo stack: up to 50 user-initiated undoable mutations (in memory, per session); `Mod+Z` creates an inverse mutation (computed from `base` captured at mutate time) with header `X-Draqen-Origin: undo`; a stale inverse (entity changed remotely since: `row.version` differs and inverse fields changed) asks via toast "Can't undo: changed by someone else"; redo supported until a new mutation is made. Deletes undo by `restore` endpoint.
- RULE-35: Pending state is visible per row (`_pending` shows subtle dot; `_failed` shows warning with retry) and globally (`useSyncStatus().pending`); closing the tab with `pending>0` shows `beforeunload` prompt only in standalone and only when offline or `failed>0`.

**Input, text, theme, shell**
- RULE-36: Keyboard events are handled only when focus is inside the element (`composedPath()` contains the host); single-letter keys never fire in `input`, `textarea`, `select`, `[contenteditable]`, or when `disable_single_key_shortcuts` is on or host attribute `shortcuts="none|modifiers"`. Chord timeout 1000 ms, hint after 300 ms, `Esc` cancels.
- RULE-37: Conflicting rebinding (same sequence in overlapping scope, or a chord prefix equal to a single-key binding) is rejected in the UI with the conflicting action named; saved overrides that become conflicting after a catalogue update are ignored with a banner in Preferences > Shortcuts.
- RULE-38: Theme changes apply without reload within one frame; `theme=system` follows `prefers-color-scheme` live; `theme=host` uses the host-provided tokens and falls back to `system` if none; branding tokens are applied only if keys are in the `--dq-*` allow-list and values pass the same validators as the server (no `url()`, no `expression`).
- RULE-39: Terminology: `{term.<key>...}` tokens in messages (syntax in `i18n-keys.md`) are replaced from `terminology` for the current language, falling back to the catalogue default; changing terminology re-renders affected components without reload.
- RULE-40: Language resolution: `ui_language` pref -> workspace `default_language` -> `navigator.language` base -> `en`; language disabled in `workspace_languages` falls back to the workspace default; `dir=rtl` set on the app root when `languages.rtl`.
- RULE-41: Sidebar: server `items` define what exists; user layout only reorders/hides/collapses (RULE-42); unknown ids ignored; locked ids cannot be hidden or moved; "Reset to default" sends `shell_layout: null`.
- RULE-42: Customisation never grants access: an item absent from `navigation` is never rendered even if present in `shell_layout.pinned`; pinned entities that fail to resolve (403/404) are hidden and removed on next prefs write.
- RULE-43: Route guard order: (1) token/session, (2) membership (`me` ok), (3) route id in `navigation.routes` allow-list, (4) required `atom` via `useCan` hint, (5) entitlement. Failure renders `NoAccess` (403) or `NotFound` (404 for unknown routes and for restricted issue keys) and emits `draqen:auth-error` only for (1)-(2).
- RULE-44: Customer/guest layout is chosen from `navigation.mode`; staff-only routes are not in `routes` and render NotFound; the customer bundle path excludes admin and planning chunks (they are never prefetched).
- RULE-45: Embedded mode never registers a service worker, never shows the PWA install prompt, never calls `Notification.requestPermission()`; standalone does (9.12).
- RULE-46: Smoothness: no spinner when data is local; animations only `transform`/`opacity`; durations 120-180 ms popovers/panels, 200 ms layout moves; disabled when `reduce_motion` pref or `prefers-reduced-motion`; no animation during list scroll/virtualisation.
- RULE-47: Every route chunk failure (`ChunkLoadError`) retries import once after 500 ms, then shows `RouteBoundary` error with Reload; a new deploy detected (build id in `index` meta mismatch with `/v1/version`) shows a non-blocking "Update available" toast and reloads on next navigation.
- RULE-48: Telemetry never contains issue titles, comment text, names, emails or IDs of customers; allowed attrs are route ids, counts, durations, error codes, request ids, app version.
- RULE-49: i18n errors: a missing key renders the key's last segment in dev (console error) and the English text in prod, and increments `i18n.missing` metric (sampled).
- RULE-50: Idle sessions: in standalone with `ui.session_idle_wipe_hours>0`, IDB is wiped after that many hours of inactivity at next open.
- RULE-51 (Nov 20, D-BDB-8): with `security.strict_data_rules` on, the worker encrypts every persisted record except the plaintext fields listed in `browser-database.md` 16.4 (AES-256-GCM, per-generation key derived from the server-issued device key, AAD binds database, store, key and epoch); the key lives only in worker memory and in non-extractable form on `BroadcastChannel draqen:<db>:key`; without it the database is **Locked** (nothing read, nothing wiped, queue and drafts kept). The effective profile (caps, forced values, no `persist()`, no blobs or thumbnails, idle wipe default 12 h also in embedded mode) comes from `me.settings` and the manifest; the client never computes it. Switching the policy on migrates through a new encrypted generation, switching it off wipes after the queue is flushed. Units F26-U48..U51.

---
## 8. Backend design (small) and sync-engine internals

### 8.1 Go package `internal/shell/` (handlers <= ~80 lines each)
Handlers: `GET /v1/me/navigation` (ETag/304), `GET` and `PATCH /v1/me/prefs`, `POST /v1/telemetry/ui`. Services: navigation builder (static item registry: id, route_id, label_key, icon, atom, entitlement, badge; ETag from config epochs), prefs service (inheritance through the settings chain, locks, validation of enums, ranges, shortcut ids, enabled language, `shell_layout` normalisation; sqlc queries on `user_prefs`), telemetry sink (sampling, field allow-list, metrics emit, no storage of content), shortcut registry (embedded `shortcuts.json` ids, generated at build). Each unit in section 10 names its own files.
Interfaces used: `authz.Can(ctx, actor, atom, scope) bool`, `authz.AtomsFor(ctx, actor) AtomSet`, `entitlements.Has(ctx, ws, key) bool`, `settings.Resolve(ctx, ws, key, scopes) Value`, `teams.ListMemberTeams(ctx, actor) []Team` (01), `config.Epochs(ctx, ws) Epochs`.

**Navigation algorithm.** The ETag is a hash of the role, settings and workflow epochs, the actor's membership version, the entitlement version and the language. Customers and guests get the customer navigation (My tickets, New ticket, KB if the portal read atom is held). Staff get, per member team (plus public teams readable per `team.read`): issues (`issue.read`), triage (team setting `triage.enabled` and `issue.triage`), cycles (`cycles.enabled` and `cycle.read`), projects (`project.read`), views (`view.read`); personal items (inbox always, my issues with `issue.read`); workspace items (projects, views, customers, dashboards, roadmap, each by its read atom); one admin item per admin page the actor holds the page atom and entitlement for. `layout_default` resolves `shell.layout` through the workspace and role levels. The route allow-list holds every item route plus the always-allowed routes (issue detail, search, preferences, notifications).
Route allow-list also contains parametric routes derived from items (`issue.detail` when `issue.read`, `project.detail` when `project.read`, ...). Hot path: no per-item DB query (atoms and teams loaded once, entitlements cached by `entitlements_epoch`); target p95 < 40 ms.

**Prefs patch algorithm:** validate (`prefs_validate`) -> load row `FOR UPDATE` -> check `expected_version` -> reject locked keys via `settings.IsLocked("prefs.default."+k)` for columns that have a workspace default (theme, density, ...) -> normalise `shell_layout` (drop unknown ids using `BuildNavigation` item ids; drop locked ids changes) -> `UPDATE user_prefs SET ..., version=version+1` (upsert row if absent) -> outbox `user_prefs.updated {keys}` in the same tx -> return `PrefsView` with `effective`, `sources`, `locked`.
The patch is one upsert per provided key set, guarded by `WHERE version = COALESCE(expected_version, version)`; zero rows returned means 409 conflict.
Index used: PK `(workspace_id, user_id)`. Hot read `GET /v1/me` loads prefs by PK.

**Telemetry:** `telemetry_sink` validates the allow-list, applies `ui.telemetry_sample_rate` per session id hash, emits metrics `ui_vital{name,route_id}` histogram, `ui_error_total{code,route_id}` counter, and a structured log line (no storage). Always returns 202.

### 8.2 Client persistence: IndexedDB schema and versioning
DB `draqen:<workspace_id>:<user_id>`; version integer `SCHEMA_VERSION` in `src/platform/sync/schema-version.js` (constant, bumped by developers; CI check 8.2.3).

**8.2.1 Stores**
| Store | keyPath / key | Indexes | Content |
|---|---|---|---|
| `meta` | key (string) | - | `schema`, `last_sync_id`, `scope` (manifest scope), `scope_id`, `bootstrap_state`, `epochs`, `device_id`, `created_at`, `last_active_at`, `me` (cached `/v1/me`), `navigation` (+etag), `prefs`, `theme_cache`, `lru` (access map snapshot) |
| `e_<Type>` one per entity adapter for **metadata types** (`e_Team`, `e_Status`, ...; small, < 20k rows total) | `id` | adapter-declared (persisted subset of local indexes) | normalised rows (list-weight) with `_sid`, `_v` (shape version) |
| `e_Issue_seg` (S7 'Doc changes required' F26 8.2.1) | chunk index (integer) | none | **one record per bootstrap chunk segment** (up to 1,000 list-weight rows, gzip-decoded JSON array or columnar typed arrays), plus `{chunk, count, last_sid, bytes}` in `meta.segments`. Replaces per-row `e_Issue` for the bootstrap |
| `e_Issue` (overlay) | `id` | **none persisted** (`team_id`, `status_id`, `assignee_id`, `updated_at` are NOT persisted as indexes: nothing queries them, the engine loads everything; 4 persisted indexes cost +20% write time and +90% size) | per-row overlay of delta changes made after the segment was written (row wins over the segment record); compaction rule 8.2.5 |
| `issue_details` | `id` | `accessed_at` | description JSON, relations, custom field long text; LRU 500 |
| `mutations` | `seq` autoincrement | `state`, `entity` (`[type,entityId]`), `group` | mutation records (8.4) |
| `blobs` | `id` | `mutation_id` | queued attachments (Blob), <= 50 MB each, <= 200 MB total; **outside** the 120 MB entity soft cap but inside the quota thresholds (new blob writes refused at >= 85% of `storage.estimate`) |
| `tombstones` | `seq` (**one record per delta packet**, S7 iteration 3: fewer ops per commit) | `at` | `{sid, reason, at, ids:[[type,id],...]}`; lookup by id uses the in-memory set rebuilt at hydrate |
| `query_cache` | `key` | `at` | server-fallback results `{ids, cursor, fetched_at, total}` TTL 24 h, <= 200 entries |
| `drafts` | `id` | `kind` | composer/issue drafts (`me.drafts.manage`), one local store for all kinds; server mirroring per kind: issue drafts via `PUT /v1/drafts/{id}` by the issue-create feature, comment drafts local only (F05 RULE-23), document drafts server-side (F12, 256 KB cap) |
| `kv` | key | - | UI local state: recents (50, local write buffer; the synced list is entity `RecentItem`, F09), last-used team/type, sidebar width, per-view scroll, command-menu history |

**8.2.2 Upgrades.** `onupgradeneeded(old, new)`: apply `migrations[v]` (pure functions over the upgrade transaction) for each version in `(old,new]`; if a migration for a version is missing or a store's `_v` changed incompatibly, drop that store and set `meta.bootstrap_state='stale:<Type>'` (re-fetch just that entity). Budget: upgrade < 2 s; anything heavier must be a re-fetch. Opening an older bundle on a newer DB (`VersionError`) deletes the DB and bootstraps fresh. Adapters add stores only by bumping `SCHEMA_VERSION`.

**8.2.3 Snapshot check.** `npm run schema:snapshot` writes `src/platform/sync/schema.snapshot.json` (stores, indexes, adapter shape hashes). CI fails when the snapshot differs from the committed one and `SCHEMA_VERSION` was not bumped.

**8.2.4 Persistence discipline.** Writes are batched per apply (one tx per delta page; **S7: bootstrap writes one record per 1,000-row chunk, not one tx per 500 rows**: per-row records cost 130-250 us/row, 100k rows 19-28 s, segments 2.0 s); `durability: 'relaxed'` for entity stores, `'strict'` for `mutations`; access-time LRU written lazily every 30 s and on `pagehide`.

**8.2.5 Segments, overlay, generations (S7 iterations 2, 3, 5).** (1) Hydrate = read all `e_Issue_seg` records (read 0.4-0.8 s + apply 0.22 s at 100k) then apply the overlay and tombstones. (2) **Compaction**: when overlay rows exceed about 10% of segment rows, in idle time, in the leader tab, rewrite overlay + segments into new segment records and clear the overlay in one transaction. (3) **Generation swap** for re-bootstrap and 410 resync: bootstrap writes into a NEW database name `draqen:<ws>:<user>:g<N+1>`; the active generation is recorded in a small registry database; on success the pointer flips atomically and the old DB is deleted; a stale target generation is destroyed before writing; queries during resync see only the old state (never mixed); a worker killed mid-resync reopens the complete old data. (4) **Orphan GC** (`gcOrphans`) runs only in the leader tab and only deletes generations older than the active one (safe with several tabs). (5) **Quota**: a `QuotaExceededError` at DB open or first write degrades persistence to memory-only (RULE-23); a first prototype run threw an uncaught error here, so every bootstrap persistence path must catch it. In degraded mode queued mutations live only in memory: the UI must say that offline writes are not durable (S7 D8). (6) Eviction should cut by tier **while streaming** the bootstrap (the prototype evicted after loading all 100k rows, peak memory = full set).

### 8.3 Entity adapters
**First-release scope (owner decision N1 = C, Nov 20).** Only the metadata adapters, `Notification` and the windowed `Issue` set are registered in the first release (U12, U15). Every other adapter listed below (comments, documents, KB, customers, rules, dashboards and the rest) is **server-first**: loaded through RTK Query with ETag and stale-while-revalidate, not stored in the engine. The registry and adapter shape stay as specified so an entity can move into the engine later without structural change.
```js
// src/platform/sync/adapter.js
defineEntity({
  type: 'Issue',               // = change_log `type` and bootstrap entity name
  store: 'e_Issue',
  tier: 'windowed',            // 'full' (always complete: metadata) | 'windowed' (scope policy 8.8) | 'ondemand' (never bulk-synced)
  versioned: true,             // row.version used for expected_version
  idOf: (raw) => raw.id,
  shapeVersion: 1,
  normalize: (raw) => row,                  // API shape -> stored row (drop heavy fields)
  indexes: {                                // in-memory indexes in the worker; none persisted for `Issue` (S7 patch; `persist` only for small metadata types)
    team_id: 'team_id',
    status_id: 'status_id',
    assignee_id: 'assignee_id',
    project_id: 'project_id', cycle_id: 'cycle_id', parent_id: 'parent_id',
    label_ids: { key: 'label_ids', multi: true },
    updated_at: { key: 'updated_at', ordered: true },
    sort_key: { key: 'sort_key', ordered: true },
  },
  search: (row) => `${row.identifier} ${row.title}`,     // feeds local token index
  fields: { // filter AST field resolvers (8.5.1)
    'state.type': (row, ctx) => ctx.status(row.status_id)?.category,
    'assignee.email': (row, ctx) => ctx.user(row.assignee_id)?.email,
  },
  mutations: {
    update: { method: 'PATCH', url: (id) => `/v1/issues/${id}`, optimistic: (row, patch) => ({...row, ...patch}),
              inverse: (row, patch) => pick(row, Object.keys(patch)),
              conflict: { default: 'lww', description: 'manual', 'custom.*': 'lww' } },
    create: { method: 'POST', url: '/v1/issues', optimistic: (draft) => rowFromDraft(draft) },
    delete: { method: 'DELETE', url: (id) => `/v1/issues/${id}`, optimistic: 'remove', inverse: 'restore' },
    restore: { method: 'POST', url: (id) => `/v1/issues/${id}/restore` },
    archive: { method: 'POST', url: (id) => `/v1/issues/${id}/archive`, optimistic: 'remove', inverse: 'unarchive' },
  },
  batch: { method: 'POST', url: '/v1/issues/batch-update', max: 250 },
  fromResponse: (res) => res.issue,
})
```

**Core adapters delivered by this unit (metadata, tier `full`):** `Team`, `Member` (workspace users incl. app users, minimal profile), `Group`, `Status`, `Workflow` (+transitions inline), `IssueType`, `Label`, `Component`, `Project`, `Milestone`, `Cycle`, `Release`, `View`, `Favorite`, `CustomFieldDef`, `FieldConfig` (effective), `Terminology`, `Branding`, `Setting` (effective subset), `Prefs`, `Notification` (last 200 + unread). **Windowed:** `Issue`. **On demand (never bulk):** `Comment`, `Attachment`, `Worklog`, `Document`, `KbArticle`, `Customer` (staff: windowed 5000 by recent activity, optional), `Rule`, `Webhook`, `Job` (RTK Query/ondemand with channel invalidation). Features adding entities register adapters via `defineFeature({entities})`; the registry is closed at boot (no adapter after `sync.start()`).

Store sizes (planning numbers): Team/Status/Label/User/etc. < 20 k rows total (<= 8 MB). **S7 H2/H3 (measured, replace the earlier 55 MB / 30 MB planning figure):** worker heap with the columnar engine 4.0 MB (10k issues), 14.9 MB (50k), **28.5 MB (100k)**, about 290 B/row; IndexedDB 9.2 MB (50k) / **18.3 MB (100k) as segments** (about 180 B/row), 19.9 MB / 38-48 MB as per-row records (380-480 B/row), 73 MB per-row with 4 persisted indexes; gzip on the wire 5.6 MB (50k) / 11.2 MB (100k). An object-per-row model would add +23.7 MB (100k), all rows in Redux +65 MB page heap with 16-20 long tasks, so entities stay in the worker.

### 8.4 Mutation queue
```
Mutation = { seq, id /*UUIDv7, stable for the life of the mutation = Idempotency-Key; a new key only when the body changes; never the entity id (D-07)*/, type, entityId, op, patch, base /*field->value before*/, baseVersion,
             label, group, undoable, dependsOn, state, attempts, nextAt, error, createdAt, sentAt, blobs[], origin:'ui'|'undo' }
state: queued -> sending -> acked
              \-> failed (retryable by user) | conflict (manual) | blocked_gate | blocked_auth | cancelled
```
Pipeline (leader tab): `mutate()` -> worker `enqueue` (validate adapter op, build overlay, write mutation row (strict durability), update effective row, notify main) -> scheduler picks next sendable per entity (state `queued`, `nextAt<=now`, dependsOn acked, queue not paused) -> `fetch` with headers `Idempotency-Key`, `X-Request-Id`, body = `adapter.mutations[op].body(patch)` + `expected_version` -> on 2xx: `acked`, base row := `fromResponse(res)` with `_sid=res.last_sync_id`, overlay recomputed from remaining queued mutations, mutation row deleted after 5 s (kept for undo bookkeeping in memory) -> `bus 'mutation:state'`.
Overlay math: `effective(row) = reduce(queuedMutationsFor(row.id), base, applyOptimistic)`; base updates from deltas re-run the reduction (rebase), so remote changes to other fields show immediately while my pending fields stay mine.
Creates (issues, D-07): the row is keyed locally by a temporary id = `client_id` (UUID), `identifier: null` shown as `pending` until ack; the request carries `client_id` and the server returns its own `id`; see 8.4a. Deletes: row hidden from queries (overlay `deleted`), on ack removed. Batch: `mutateBatch` with >= 2 mutations of one adapter `batch` endpoint sends one request, per-item results settle each mutation.
**8.4a Client-id to server-id map (D-07, batch 15).** The server generates every issue id; the client keeps a persisted map `idMap: client_id -> server_id` in `meta[idmap]` (browser-database.md 3, written in the same IndexedDB transaction as the acked mutation). Rules: (1) an optimistic create row has `id = client_id`; (2) on `201`/`200` the engine, in **one store transaction**, replaces the row id with the server id (`entities`, local list indexes, overlay, open route params through `router.replaceParams`), writes the map pair and removes the temporary row, so a list never shows both; (3) every queued or in-flight mutation whose `entityId`, relation target, parent or `dependsOn` names a temporary id is rewritten from the map before it is sent (a mutation queued behind the create can therefore name the issue before it exists server-side); (4) a replay after a crash or a lost response sends the same `client_id` and the server answers `200` with the existing issue (never `409` for the same actor and payload), so the map is rebuilt from the answer; (5) a generic `409` (collision with a different payload) re-mints `client_id` once and re-sends as a new attempt; (6) a pair is dropped when no queued mutation, draft, route or undo entry names the client id, and always after 7 days; (7) the wipe on sign-out clears it with the database; (8) deltas arriving for the server id before the ack (fast push) are matched through the pending create's `client_id` carried in `issue.created` payload `client_id` for the creating actor only, so no duplicate row appears. The idempotency key is stable across retries of one mutation and never equals the entity id.

Attachments offline: file goes to `blobs`, the create-attachment mutation `dependsOn` the upload mutation (`POST /v1/files/presign` -> PUT -> complete); resumable via stored presign state.

### 8.5 Local query engine (Web Worker, shared filter AST)
**8.5.1 Filter AST evaluator.** Owned by F07 (semantics in F07 section 4.2, package `@draqen/query-engine` in `draqen-ui/packages/query-engine`, contract F07 section 8.10). F26 hosts it in the worker (`src/platform/query/engine-host.js` implements F07 `EngineStore` over the entity maps and indexes of 8.5.2) and does **not** carry its own evaluator. Differences to honour from F07 (provider wins): `neq`, `nin`, `notStartsWith`, `notEndsWith`, `notContains*` and `neqIgnoreCase` are **null-safe** (NULL rows match); `nin` with `[]` matches everything; to-many default operator is `some` (F26 text said `any`: same meaning, name is `some`), `every` over an empty set is true; `title` `contains*` is case-insensitive; folding is NFC + the fold table generated from Go (`str-fold-*`), not `toLocaleLowerCase`; `eq` with `null` is invalid (use `null:true`); special values `me`, `current|next|previous` cycle, `team: "mine"`; `custom_fields.<key>` via registry. Unknown field/comparator -> F07 `FallbackReason` (`field_not_local`, `outside_scope`, `text_beyond_title`, `security_sensitive`, `coverage_partial`, `entity_not_synced`), never silently ignored. `EngineStore.coverage` per team is `{fullHistory, horizonIso, hasClosed}` computed by F26 from the bootstrap sections that reached `done` (see 2.3 degraded mode). Conformance: F07 suite `contract/conformance/query/` (mirrored into `draqen-ui/packages/query-lang/conformance/`); F26 owns only the ~80 base vectors under `testdata/filter-vectors` and feeds them to the same runner. `QueryResult`/`spec` of `useEntityQuery` map 1:1 to F07 `LocalQuery`/`LocalResult` (`spec.groupBy/subGroupBy` -> `group`, `partial` = `!complete`).

**8.5.2 Indexes.** Per adapter: hash indexes (`Map<value, Set<id>>`), multi indexes (labels), ordered indexes (sorted arrays of `[key,id]` with binary search; rebuilt incrementally), token index for search (prefix tokens of `search()` lower-cased, `Map<token, Set<id>>`, tokens >= 2 chars; query = AND of token prefixes; typo tolerance none). Index maintenance per change O(#indexes * log n).

**8.5.3 Planner.** (1) normalise filter; (2) pick candidate set = intersection (smallest first) of top-level `eq/in` predicates that hit hash indexes (team, status, assignee, project, cycle, label, parent), else ordered index range if `updated_at` bound, else all; (3) evaluate remaining predicate per candidate; (4) sort with comparator chain (+ `id` tiebreak); (5) group/sub-group: stable partition by group key (status order by workflow position, priority rank, assignee name, project, cycle, label first-label, date buckets); returns `groups:[{key, count, start, end}]`. Budget: 10k-row evaluation < 15 ms, 50k < 60 ms (CI benchmark), incremental update of a live query per changed entity < 0.2 ms. **S7 H5-H7 (measured at 100k, worker, columnar engine; tighten CI to a safety factor over these):** single-constraint queries p95 0.06-0.19 ms, broad queries 2-7 ms, widest of 20 queries (title substring scan, no token index yet) p95 13.8 ms, 108-combination matrix (12 filters x 3 sorts x 3 groups) worst p95 16.2 ms, 50-row slice fetch p95 0.53 ms. CI budgets: **50k < 10 ms, 100k < 30 ms** for filter+sort+group of any single view, slice < 5 ms.

**8.5.4 Subscriptions.** `useEntityQuery` registers `queryId` with the worker; worker keeps `sortedIds` and a `matchSet`; each change batch (delta, optimistic overlay change, local mutation) is evaluated against live queries; emits compact patches `{queryId, inserted:[{id,index}], removed:[id], moved:[{id,from,to}], total}` coalesced to one message per animation frame; main thread applies to a plain array held in a ref + a version counter in the store (list components re-render once). Rows for the requested window (`setWindow(start,end)` + overscan 20) are materialised into `entities.issues` (Redux) via batched upserts of just those ids; scrolling requests more.

**8.5.5 Coverage analysis** `analyzeCoverage(filterAst, scope) -> {complete, reason}`: complete when the filter's top-level AND implies `team_id in T` (or an `or` whose every branch does) AND (`state.type in (triage, backlog, unstarted, started)`-only with every team in T `complete_open`, OR a lower bound `updated_at >= X` (absolute or relative duration) with `X >= complete_since` for every team in T, OR `id in [...]` of locally present ids; `parent_id eq <id>` is NOT complete because children may be out of scope). Anything else is `partial`. Search text (`search` spec) over title/identifier is local when coverage complete; description/comment full-text is always server (`serverQuery`). Personal queries (`assignee eq me`, `creator eq me`, `subscriber eq me`) are complete by T1.

**8.5.6 Partial merge policy ("server-prefix + local overlay").** While `partial`: show local result immediately (`status:'refining'`, rows flagged `provisional`); concurrently `POST /v1/issues/query` (same filter, `order_by`, `first=100`). When page 1 arrives, the list becomes server-ordered: `ids = server pages concatenated`, each row replaced/overlaid by the local row when present (so optimistic edits and fresher deltas win), rows removed locally that no longer match the filter are dropped, local matches that sort inside the loaded server range are inserted by comparator. `loadMore()` follows the server cursor. Server rows outside local scope are stored in an **overflow cache** (memory only, 5 000 rows LRU, not indexed globally, never persisted except `query_cache` ids) and are removed after the query unsubscribes + 60 s. Identical top rows => no visual reordering (diff keeps keys stable).

### 8.6 Delta, push, polling, rescope (leader only; hybrid since Nov 17)
Two cooperating loops run in the leader tab: a **push session** for the few objects the user is looking at, and a **poll loop** for everything else. Both only produce `deltaSoon()` triggers; data always arrives through `GET /v1/sync?since=` (single apply path, RULE-13).
```
transport selection (SUPERSEDED Nov 18 by 8.6a: `TransportRouter` + `GET /v1/me/realtime-config`; the pseudo-code below remains valid for the frames and loops):
  cfg = GET /v1/me/realtime-config { effective_mode: hybrid|poll|push, push: ws|sse|none }   // EFFECTIVE mode computed by the server (F17 8.6a): requested realtime.mode AND features.push AND kill switch AND plan; container mode => sse, push; the client never recomputes it
  if cfg.effective_mode == 'poll' or cfg.push == 'none' or push kill switch  -> poll everything (inbox too; default deployments: every 5 s, p95 < 5-6 s)
  else push channels = [inbox] + [issue:<id> for each open issue (max 5)] + [thread:<type>:<id> for each open thread (max 3)]
       poll channels = everything else (ws, user, sys, queue, job); push-all => poll channels = []

push session (sse.js / ws.js, same frames):
  connect(): token = await getToken()
    sse: GET /v1/events?channels=<push channels> via fetch + ReadableStream (Authorization header; EventSource cannot set it), Last-Event-ID: meta.last_event_id
    ws:  wss://ws.<domain>/events?ticket=<single-use 30 s ticket from POST /v1/events/ticket>; subscribe frames add/remove channels
  parse frames; 'subscribed' -> store poll_channels/poll_after_ms; 'invalidate' -> deltaSoon() (no debounce for inbox and open issue: 0 ms, others 50 ms);
  heartbeat <= 25 s; no bytes 60 s -> reconnect
  open another issue / thread: send the channel diff over the open connection (ws subscribe frame; sse reconnects with the new list, coalesced 200 ms); always run deltaSoon() immediately on open (closes the poll/push gap, F17 RULE-42)
  on close/error -> backoff 0.5,1,2,4,8,15 s (+jitter); after 3 consecutive failures push channels move to the poll loop at 2 s visible (inbox and open issue stay lively), retry push every 60 s
  server frames: reconnect {after_ms} (14 min recycle / 2 h ws cap) -> reconnect at once; bye {reason} -> no reconnect for 30 s (poll meanwhile)

poll loop (poll.js, always running unless offline or mode=push-all):
  GET /v1/events/poll?since=<last_sync_id>&channels=<poll channels>
  interval = server hint (poll_after_ms / X-Poll-After-Ms, clamp 2000..60000) else the effective `poll_interval_s` of 8.6a (default 5 s, +-10% jitter), 60 s hidden, none offline
  single-flight (never overlapping); 204 -> reschedule; non-empty -> deltaSoon(); 429/5xx -> interval x2 up to 60 s (+jitter), reset on success
  visible again after hidden: immediate poll + delta catch-up, then normal cadence
  a mutation by this user schedules an immediate poll after the server ack (the other tabs and own echo converge in < 1 s)
deltaSoon(): debounce (0 for push of inbox/open issue, else 50 ms), single-flight: loop GET /v1/sync?since=<meta.last_sync_id> while has_more (cursor advances to packet `to`); apply each page (RULE-13)
visibility: hidden > 5 min -> close push session (inbox falls back to the hidden-tab poll, 60 s); visible -> delta catch-up then reconnect
rescope(): triggered by `Authz` invalidation or `resync_types`; recompute local scope_id from `/v1/me/permissions` + `/v1/me/navigation`; diff team ids vs stored; fetch missing sections via `/v1/sync/bootstrap?sections=&teams=<added>` for added teams (priority 1/2), purge removed teams (RULE-16), update meta.scope/scope_id; re-run coverage of live queries
```
Connection state for the UI: `connection: 'online'|'degraded'|'offline'`; `degraded` when push is down but polling works (no banner unless > 60 s; a small "Live updates delayed" indicator in the dev HUD and sync inspector). Telemetry `ui_vital` adds `propagation_ms{kind=push|poll}` (time from server `committed_at` in the packet to apply) feeding F27 `PropagationMs`.
Apply algorithm (per page): group changes by type -> for each change: lookup tombstone and `_sid` guard -> `create/update`: `adapter.normalize(data)`, merge into base row (replace, since `data` is the full visible field set), mark `_sid` -> `remove`: handle reasons -> write IDB (one tx) -> update indexes -> rebase overlays of entities with pending mutations -> emit entity change set to live queries and to materialised main-thread rows -> broadcast batch to followers (BroadcastChannel) -> update `meta.last_sync_id`.

### 8.6a Realtime transport abstraction, router and status chip (owner decision Nov 18; policy in F17 8.6a)
**First-release scope (N1 C and N2, Nov 20).** Poll only: `RealtimeTransport` and `PollTransport` (U34) ship; `PushTransport`, `TransportRouter` and the circuit breaker (U35, U36) are after first release. `push_available=false` and effective mode `poll` for every scope in the first release; idle polls use the cached head pointer (`GET /v1/sync/head`, F17-U37, N8 c).

The loops of 8.6 are now two implementations of one interface, chosen per scope by a router from the server-resolved policy. Both feed the **same** `deltaSoon()` / apply pipeline (RULE-13); nothing about entities, tombstones or the mutation queue changes. The mode names `poll|hybrid|push` replace `mode: hybrid|poll|push-all` and `rt.*` of 8.6 and `GET /v1/me .realtime` (R-F26-5): the config now comes from `GET /v1/me/realtime-config` (F17 8.6a).

```ts
// src/platform/sync/realtime/transport.js (JSDoc types)
type Channel = 'issue' | 'inbox' | 'thread' | 'list' | 'presence';
type Scope = 'ws' | `team:${string}` | `issue:${string}` | `thread:${string}`;
interface RealtimeTransport {
  start(config: RealtimeConfig): void | Promise<void>;     // idempotent; config = GET /v1/me/realtime-config
  subscribe(channel: Channel, scope: Scope): () => void;     // returns unsubscribe; ref-counted
  stop(): void;
  status(): { state: 'idle'|'connecting'|'live'|'polling'|'closed'|'failed', intervalS?: number, failures: number, lastOkAt?: number };
}
```
- **`PollTransport`**: one timer for all poll scopes; each tick sends **one batched request** `GET /v1/events/poll?since=<last_sync_id>&channels=<poll channels>` (F17 owns the contract; "nothing new" is a `204`), and a non-empty answer triggers `deltaSoon()` which reads `GET /v1/sync?since=`. Interval (the config value is already `max(requested, instance floor, plan floor)`; the client never goes below it) = max(`poll_interval_s` of the scope with the smallest value, `X-Poll-Interval` hint), clamped 1..60 s; +-10% jitter; single-flight; on 429/5xx or network error x2 backoff up to 60 s (+jitter), reset on success. **Visibility aware**: hidden tab -> 60 s (hint cannot lower it), visible again -> immediate catch-up poll; offline -> paused, resumes with one request. A local mutation ack schedules an immediate poll (own echo and other tabs converge fast).
- **`PushTransport`**: SSE (fetch stream) or WebSocket as decided by F17 (`pushTransport`, ADR-011); one connection for **all** push scopes of the user (subscribe frames add/remove channels, F17 4.1). Frames only produce `deltaSoon()` (0 ms for inbox/open issue, 50 ms others). Honours server `reconnect`/`bye` and close codes `4403` (scope became poll: remove channels, re-fetch config), `4429` (backoff 30 s), `4503` (kill switch: stop push, poll everything), `4401` (new ticket).
- **`TransportRouter`** (`router.js`): given `config`, decides per `(channel, scope)`: effective mode = `config.teams[team]?.effective_mode ?? config.workspace_default.effective_mode` (never `requested_mode`; the server already folded in `features.push`, kill switch and plan); `poll` -> PollTransport; `push` -> PushTransport; `hybrid` -> PushTransport if the channel is in `config.push_channels`, else PollTransport. Subscriptions are reference-counted, so mixed modes (team A poll, team B push) share **one push connection** and **one batched poll request**. Re-evaluates on config change (`version`) and on circuit state change; moving a scope between transports first subscribes on the new one, runs `deltaSoon()` (closes the gap, RULE-42 of F17), then unsubscribes the old one.
- **Circuit breaker + fallback** (`breaker.js`): 3 consecutive push failures (connect error, close before `subscribed`, or no frame for 60 s) -> circuit **open**: if `fallback_to_poll`, the router moves every push scope to the poll transport at that scope's interval (inbox and open issue use `min(interval, 5 s)`), emits `RealtimeFallback{reason}` telemetry; after 15 s the circuit goes **half-open** and tries one connect; success closes it and the scopes move back; failure doubles the wait (15, 30, 60, 120, 240 s cap). With `fallback_to_poll=false` the chip shows an error state and push retries with the same backoff. A `4403`/`4503` is not a failure (it is a policy decision) and never counts toward the breaker.
- **Multi-tab**: only the **leader tab** (U20: Web Locks `draqen:<ws>:<user>:leader`, BroadcastChannel fallback) owns the router, the push connection and the poll timer; follower tabs receive status and applied-delta notifications over the existing BroadcastChannel (no sockets, no timers). Leader hand-over restarts the router in the new leader within 1 s; the new leader runs a catch-up delta.
- **Feature code never sees a transport.** Public API: `useRealtime(channel, scope?)` (returns `{status}` and keeps the channel live while mounted; used for "open issue", "thread", presence) and store subscriptions (entity selectors update when deltas apply). Linting rule `no-restricted-imports` forbids importing `sync/realtime/*` outside `src/platform/sync` and `src/platform/chrome`.
- **Status chip** (`RealtimeChip`, in the top bar next to the sync popover; part of `useSyncStatus().realtime`): `Live` (push connected, mixed scopes still count as Live), `Polling Ns` (N = effective interval incl. floors and server hint; **default deployments show `Polling 5s` permanently, tooltip "Live push is not enabled on this instance" (reason `push_disabled_instance`), "Your plan polls" (`plan`), or "Poll-only team/workspace" (`scope_poll`)**; tooltip names the limiting term, e.g. "requested 1 s, served at 5 s: plan floor"; `Polling 60s` when hidden is not shown because the tab is hidden), `Offline`; fallback state shows `Polling Ns` with a warning tone. Tooltip (and `aria-label`): the reason in one sentence ("Live connection unavailable, polling every 5 s", "Poll-only workspace", "Another tab holds the connection", "You are offline"), a link to Preferences > Sync diagnostics for admins. Changes announced politely (`aria-live=polite`) only for fallback and offline transitions, not for each poll.
- `connection: 'online'|'degraded'|'offline'` (8.6) stays; `degraded` now also covers circuit-open.

```mermaid
stateDiagram-v2
  [*] --> configFetch
  configFetch --> pollOnly: all scopes poll or kill switch
  configFetch --> pushing: some scope push
  pushing --> pushing: frames, mixed scopes poll in parallel
  pushing --> fallback: 3 failures (circuit open)
  fallback --> halfOpen: after 15 s doubling to 240 s
  halfOpen --> pushing: connect ok
  halfOpen --> fallback: connect fails
  pushing --> pollOnly: close 4403 or 4503, config says poll
  pollOnly --> pushing: config version change enables push
  pushing --> offline: navigator offline
  pollOnly --> offline
  fallback --> offline
  offline --> configFetch: back online
```

**Metrics (client telemetry `ui_vital`, scrubbed):** `propagation_ms{kind,mode}`, `poll_requests{mode}` per active hour, `push_connected_ms`, `realtime_fallback{reason=blocked|timeout|overload|closed}`, `circuit_state_changes`, `config_fetches`. They feed F27 12.3 (`PropagationMs`, `PollRequests`, `RealtimeFallback`).

### 8.7 Multi-tab, offline, quota, wipe
- Leader election: `navigator.locks.request('draqen:<db>:leader', {mode:'exclusive'}, holder)` where `holder` never resolves until `pagehide`/unmount. Leader announces `{t:'leader', tabId}`.
- BroadcastChannel `draqen:<db>`: messages `delta {from,to,changes}`, `mut-added {mutation}`, `mut-state {id,state,entityPatch?}`, `prefs {version}`, `signed-out`, `scope {scope_id}`, `ping-leader`. Followers apply broadcast data to memory only. A follower that missed messages (gap in `from`) reloads from IDB (`meta.last_sync_id` is the truth).
- Online detection: `navigator.onLine` + request outcome + SSE state => `connection: 'online'|'degraded'|'offline'`. Offline banner appears after 2 s offline; queue flushes on recovery.
- Eviction and quota per RULE-22/23; `navigator.storage.persist()` requested in standalone after first successful bootstrap.
- **S7 H14 (measured):** two tabs elect exactly one leader (Web Lock); the follower applies broadcast packets with latency p50/p95 1.4/2.1 ms (first run 1.8/8.9 ms), apply 7.6 ms, and writes 0 entity records to IndexedDB (leader 10,020); both reach the same `last_sync_id` and row count; closing the leader promotes the follower. `gcOrphans` runs only in the leader and only for generations older than the active one (8.2.5). Mutation forwarding from follower tabs (`mut-added` to the leader) was NOT in the prototype and is verified by `multitab.spec`; queue state in degraded mode is memory-only (warn the user).
- Wipe (RULE-24): `wipe(reason)` closes worker/db, deletes DBs, clears Cache Storage `draqen-user-*` (shell cache kept), broadcasts `signed-out` so other tabs wipe too, emits `draqen:signed-out`.

### 8.8 Partial scope policy for 1M-issue workspaces
**First-release scope (N2).** The local set follows the rule in 2.3; scope tiers T1-T5 and the multi-team truncation example are after the first release (10.1). A member of a 1M-issue workspace gets `scope.truncated=true` at the cut and everything else is server-driven.
| Parameter | Desktop | Mobile | Customer |
|---|---|---|---|
| `max_issues` | 50 000 default; **up to 100 000 allowed** by setting `sync.max_issues` (S7: 28.5 MB heap, 18-40 MB IDB, queries < 14 ms at 100k) | 15 000 | 5 000 (D-BDB-13) |
| `scope_days` (T5) | 90 (setting `sync.scope_days`) | 30 | 365 for own tickets |
| IDB soft cap | **120 MB, warn at 80%** (100k issues need 18-40 MB, S7) | 120 MB | 25 MB (computed; browser-database.md 9) |
| Bootstrap chunk size | 1 000 rows, 3 parallel (4 with the F17-U31 manifest) | 500 | 500 |

Rules: the local set is cut at `max_issues` (2.3); older data is server-driven (search, `serverQuery`, deep links through `fetchEntity` which stores into the overflow cache). Unfiltered "All issues" lists and counts for teams past the cut use server pagination with local overlay (8.5.6). Counts shown in sidebar badges/tabs for partial scopes come from `useCount` (server, cached 30 s, refreshed by invalidation). UI cue: a quiet "Showing recent items, load more from server" footer is NOT shown (smoothness); instead the list simply continues past the local prefix transparently; the only cue is the Display option "Include older issues" (for closed issues beyond horizon) wired to server queries.
Memory/storage budget summary (desktop): JS heap for engine <= 120 MB at 50 k issues (measured 14.9 MB; 28.5 MB at 100k; budget kept as a ceiling with 8x headroom, tighten in CI to <= 60 MB at 100k, S7 H3); main-thread Redux entities <= 15 MB (windowed rows + metadata); IDB <= 120 MB (soft); worker CPU idle < 1%.

---
## 9. UI design

### 9.1 Repository and module layout (`draqen-ui`)
The repository follows `docs/repo-layout.md`. Platform code lives under `src/platform/` (api, store, sync with `engine/` and `adapters/`, query, router, keymap, command, theme, i18n, shell, prefs-ui, chrome, pwa, perf, telemetry), the element under `src/element/`, the app root under `src/app/`; the kit is `src/ui-kit/` (design-system.md) and features live under `src/features/<name>/` (generated registry `src/features/index.generated.js`, git-ignored and rebuilt by the npm pre-scripts, never edited by hand). Each unit in section 10 names its own files.
Ownership rule: this unit owns `src/main.js`, `src/element/`, `src/app/`, `src/platform/`, `src/features/index.generated.js` generation (`npm run gen:registry`, checked by `npm run check:registry`), `scripts/`, `tools/`, `e2e/` harness. Feature sessions edit only their `src/features/<name>/` folder (and may add e2e specs in `e2e/tests/<name>/`).

### 9.2 The `<draqen-app>` custom element

**9.2.1 Attributes** (all strings; observed; every attribute has a matching property of the camelCase name)
| Attribute | Values / default | Behaviour |
|---|---|---|
| `api-url` | URL, required (e.g. `https://api.example.com/v1`) | Base for all requests; change = full restart of engine (new DB if workspace changes). |
| `workspace` | slug or UUID, optional | Pins the workspace (`X-Draqen-Workspace`), hides the in-app workspace switcher; absent = token's active workspace. |
| `route` | path starting `/`, optional | Current sub-path (`/issues/DQ-123?view=...`); host sets it when its URL changes. |
| `base-path` | path, default `""` | Host prefix (e.g. `/dashboard/draqen`) used for `fullPath` and standalone history. |
| `mode` | `embedded` \| `fullscreen` \| `standalone` | See 9.2.6. **Mount mode (ADR-016): with no `mode` and no `embedded` attribute the element mounts in light DOM (default); `embedded` or `mode=embedded\|fullscreen` selects an open shadow root when `attachShadow` exists; the `mount="shadow\|light"` attribute overrides both.** Reflected; changing it from inside updates the attribute and emits `draqen:mode`. |
| `storage` | `persistent` (default) \| `memory` | `memory` keeps the engine databases out of the host origin storage (embedded hosts that do not trust their own scripts, N12 b); no offline writes survive a reload. |
| `locale` | BCP 47, optional | Overrides language resolution (RULE-40) until user pref exists; host-provided default language. |
| `theme` | `system`(default) \| `light` \| `dark` \| `host` | Initial theme before prefs load; user pref wins afterwards unless `theme-lock` present. |
| `theme-lock` | boolean attribute | Host forces `theme`, preference control hidden. |
| `density` | `compact` \| `comfortable` | Initial density (same override rule). |
| `shortcuts` | `all` (default) \| `modifiers` \| `none` | Host policy: `modifiers` = only keys with Mod/Alt; `none` = no keyboard handling. |
| `offline` | `auto` (default) \| `off` | `off` disables mutation queueing while offline (writes fail fast). |
| `debug` | boolean | Enables dev HUD, verbose logs, `window.__draqen` handle. |
| `sw-url` | URL, standalone only | Service worker URL override. |

**9.2.2 Properties and methods**
```js
el.tokenProvider = async ({forceRefresh} = {}) => string|null   // required (alias el.getToken, ADR-006)
el.hostTheme = { mode:'light'|'dark', tokens:{'--draqen-accent':'#...'} }   // only keys of the design-system 3.2 host surface are honoured   // for theme=host
el.hostUser = { id?, email?, name? }                                      // optional hints for first paint
el.features = { sidebar:true, topbar:true, search:true, bell:true, fullscreen:true, workspaceSwitcher:true }  // host may hide chrome pieces
el.linkHandler = (url, {external}) => boolean                             // return true if host handled the link
el.route (get/set)  el.mode (get/set)  el.ready (Promise<void>, resolves at first usable render)  el.version (static string)
el.navigate(path, {replace=false})   // programmatic internal navigation (emits draqen:navigate)
el.open(kind, ref)                   // kind: 'issue'|'project'|'cycle'|'view'|'doc'; ref: id or key ('DQ-123')
el.refresh()                         // revalidate me/navigation/delta
el.signOut()                         // always wipes local data (RULE-24, no opt-out), emits draqen:signed-out
el.setPrefs(partial)                 // convenience for host-controlled settings (calls PATCH /v1/me/prefs)
el.getDiagnostics() -> {version, db, lastSyncId, pending, failed, connection, scope, storage, leader}
```
**9.2.3 Events** (all `CustomEvent`, `bubbles:true, composed:true`; `detail` shapes are stable API)
| Event | detail |
|---|---|
| `draqen:ready` | `{version, workspace:{id,slug,name}, user:{id,name}, mode, memberType}` |
| `draqen:navigate` | `{path, fullPath, replace, routeId, title}` (path relative to `base-path`) |
| `draqen:mode` | `{mode, previous}` |
| `draqen:auth-error` | `{code:'unauthenticated'\|'forbidden'\|'no_workspace', status, retryable, requestId}` |
| `draqen:unread` | `{count}` (inbox badge for host header) |
| `draqen:title` | `{title}` (document title suggestion, host may apply) |
| `draqen:error` | `{code, message, requestId, fatal, routeId}` |
| `draqen:offline` | `{online, pending}` |
| `draqen:signed-out` | `{reason:'host'\|'user'\|'membership'\|'expired'}` |
| `draqen:external-link` | `{url}`, cancelable: `preventDefault()` = host handles (RULE of `linkHandler`) |

**9.2.4 Mount / unmount**
```
constructor(): attachShadow({mode:'open', delegatesFocus:false}); build static skeleton (<style data-dq-base> + <div id="dq-root" class="dq-root" part="root"> + <div class="dq-layer-root" data-dq-layer-root>); no React yet
connectedCallback(): schedule mount() in a microtask; if already mounted -> cancel pending unmount
mount(): validate api-url; adopt stylesheets (9.2.5); dynamic import('./app/boot.js') -> boot(el): createRoot(dq-root).render(<Providers/>); engine.start()
attributeChangedCallback: route -> router.setHost(path); mode -> modes.apply; others -> store dispatch
disconnectedCallback(): queueMicrotask(() => { if (!el.isConnected) unmount() })
unmount(): engine.stop({flushPersist:true}); release leader lock; close SSE; root.unmount(); remove document fonts style if refcount 0; clear timers
```
Open shadow root (needed for e2e and host debugging; not a security boundary, ADR-003). `el.ready` rejects with `DraqenBootError` when `api-url` missing or boot chunk fails (also emits `draqen:error fatal`).

**9.2.5 CSS injection.** All platform CSS (`tokens.css`, `base.css`, one plain `Component.css` per component compiled by Vite with `?inline`) is built into JS strings. `styles.js` exposes `registerStyles(id, cssText)`; implementation uses constructable stylesheets (`new CSSStyleSheet()` + `shadowRoot.adoptedStyleSheets`), fallback to `<style>` elements when unsupported; dedupe by id; lazy chunks register their CSS at import time. Dynamic tokens (branding, theme, density) live in one dedicated sheet `dq-dynamic` rewritten via `replaceSync`. Fonts are registered once on the document with the `FontFace` API because `@font-face` does not load from shadow roots reliably (design-system 1.5 owns this: no `<style>` injection, idempotent across instances, not removed on unmount). CSS strategy is design-system D-ds-13: plain CSS per component with `dq-` classes and `@layer` plus design tokens (no CSS Modules, no Tailwind runtime, no CSS-in-JS). The host reset and containers are owned by design-system 1.2 rule 2 and 2.13: `:host { all: initial; display:block; contain: content; }` and `.dq-root { container: dq-app / inline-size; }`.

**9.2.6 Modes**
| Mode | Host element styling | Behaviour |
|---|---|---|
| `embedded` | `display:block; height:100%; min-height:0` fills host content area | host header remains; `draqen:navigate` events to host. |
| `fullscreen` | `:host([mode=fullscreen]) { position:fixed; inset:0; z-index:var(--draqen-fullscreen-z,2147483000); }`; additionally `popover="manual"` + `showPopover()` to enter the browser top layer so ancestor `transform`/`overflow` cannot clip it (fallback: fixed position only) | Exit button + `Esc`; `draqen:mode`; toggle `G F`, top-bar button, command `Toggle fullscreen`. |
| `standalone` | `:host{position:fixed;inset:0}` on `index.html` | Own login view (pluggable `AuthProvider`), history router, PWA, SW, push. |

Customer/guest layout is orthogonal (chosen by `navigation.mode`).

**9.2.7 Portals.** `portals.js` creates `<div class="dq-layer-root" data-dq-layer-root>` inside the shadow root (sibling of `.dq-app`, design-system 1.1 and 4.1); `dq-root` has `isolation: isolate`. Overlays use `getLayerRoot(trigger)` = nearest open `<dialog>` or this layer root; `usePortalContainer()` returns the same. The z-index scale is the kit's (design-system 2.12: `--dq-z-sticky:10, -sidebar:20, -topbar:30, -panel:100, -popover:300, -dialog:400, -command:450, -toast:500, -tooltip:600, -drag:700`), not redefined here. One `LayerManager` owns `Esc` order; max two stacked modal levels (command menu is a layer above dialogs). Focus trap uses the shadow-aware `focusables()` (walks `shadowRoot`, respects `inert`). Tooltips use the same container with `pointer-events:none`.

**9.2.8 Host token provider.** `host-token.js` wraps `tokenProvider`: memoises token until near expiry, de-duplicates concurrent calls (single in-flight promise), exposes `getToken({forceRefresh})` to `http.js`, the SSE client and the worker (worker asks main thread via RPC `token.get`; token never stored in IDB; the leader worker keeps it in memory with expiry). Missing provider and no standalone auth -> `draqen:auth-error {code:'unauthenticated'}` and an inline "Sign in required" state (`blocked_auth`; local data is kept).

**9.2.9 Iframe mode bridge (contract only).** Same bundle at `/embed`, parent <-> frame `postMessage` with origin allow-list (`allowedOrigins` from server config): parent -> frame `{dq:1, t:'token', token, exp}` (on request `{t:'token-request'}` from frame), `{t:'route', path}`, `{t:'theme', ...}`; frame -> parent `{t:'navigate', ...}`, `{t:'ready'}`, `{t:'unread'}`, `{t:'resize', height}`. `iframe-bridge.js` adapts these to the same internal calls as the element API. IndexedDB lives in the frame origin.

**9.2.10 Base-path routing and `draqen:navigate`.** Internal router holds `path`. Host -> Draqen: `route` attr/prop (RULE-2). Draqen -> host: `draqen:navigate` after every internal transition with `{path, fullPath = basePath + path, replace}`. Initial route: `route` attr, else (standalone) `location.pathname` minus `base-path`, else user's default home. Echo guard: `route` set to the value equal to current internal path is a no-op. Embedded back/forward buttons in the top bar use Draqen's own history stack (9.8.3); browser back is the host's business (it sets `route`).

### 9.3 Redux Toolkit store layout, selectors, RTK Query
```
state = {
  session:  { status:'booting|ready|blocked_auth|no_access|signed_out', user, workspace, memberType, permissions, entitlements, settings, epochs, locale, rtl },
  sync:     { connection:'online|degraded|offline', leader:boolean, lastSyncId, bootstrap:{phase,loaded,total,error}, scope, pending, failed, conflicts:[], storage:{mode:'persistent|degraded|memory', usedBytes, quotaBytes}, worker:'worker|server_only' },
  entities: { teams, members, groups, statuses, workflows, issueTypes, labels, components, projects, milestones, cycles, releases, views, dashboards,
              favorites, fieldDefs, fieldConfigs, terminology, branding, settings, notifications,        // createEntityAdapter, tier-A, always complete
              issues },                                                                                 // createEntityAdapter, WINDOWED: only materialised rows
  queries:  { byKey: { [queryKey]: { version, total, partial, status, groups, windowStart, windowEnd } } }, // ids themselves live in a ref owned by the hook (not in Redux) to avoid O(n) copies; `version` bumps on change
  ui:       { sidebar:{collapsed,width,edit}, peek:{open,id}, selection:{ids,anchor,scope}, modals:[], toasts:[], commandMenu:{open,mode,query}, mode, bp, topBar:{...}, route:{id,params,path}, history:{stack,index}, hudOpen },
  prefs:    { values, effective, sources, locked, version },
  nav:      { version, mode, items, routes, features, layoutDefault, workspaces },
  i18n:     { lang, loaded:{ns:true}, terms },
  api:      RTK Query reducer (non-synced endpoints),
  [featureKey]: feature reducers via injectReducer
}
```
**Rules.** (1) `entities.*` slices use `createEntityAdapter({selectId: e=>e.id})`; engine writes with `upsertMany/removeMany` inside one `batch` action per animation frame (`entitiesBatch({upserts:{type:[rows]}, removes:{type:[ids]}})` handled by one reducer so 1000 rows = one render pass). (2) Selector factories: `selectIssueById(state,id)` is the direct adapter selector (per-row reference stability; a status change replaces one row object only); list components use `useEntity` per row (`React.memo` rows). (3) Derived selectors use `createSelector` with `weakMapMemoize`; derived values for lists (counts per group) come from the worker, not from selectors. (4) `useMeta('statuses')` returns stable `{ids, byId, all}` referentially stable until the slice changes. (5) The main store never holds more than the materialised window (<= ~600 issue rows typical, hard cap 3 000 with LRU release). (6) Feature slices are injected on route chunk load and must not import `sync` internals. (7) Persistence of Redux state is NOT done (IndexedDB entities are the persistence). (8) Listener middleware reacts to `route/changed`, `prefs/updated`, `session/ready`.

**RTK Query.** One `api = createApi({reducerPath:'api', baseQuery: draqenBaseQuery, tagTypes:[...], endpoints:()=>({})})` in `rtk-base.js`; features add endpoints via `api.injectEndpoints` in their lazy `api.js`. `draqenBaseQuery` uses `http.js` (token, workspace header, `X-Request-Id`, retry on network/5xx for GET only, problem+json mapping). Used only for: admin pages, reports/dashboards, search fallback, comments/attachments lists (ondemand children), notifications actions, exports, integrations. Tag invalidation from SSE: `Job:<id>`, `Config`, `Admin:<area>`. Cache `keepUnusedDataFor` 60 s default, 300 s for admin lists. Mutations in RTK Query use `onQueryStarted` optimistic patches (non-synced only).

### 9.4 Router
Own router (~4 KB gz), no `window.location` dependence in embedded mode (D-F26-3).
```js
RouteDef = {
  id: 'issues.team',                       // appears in navigation.routes allow-list
  path: '/team/:teamKey/issues',           // static, :param, *splat; query string preserved separately
  chunk: () => import('./pages/TeamIssues.jsx'),
  layout: 'shell' | 'bare' | 'customer' | 'fullpage',
  guard: { atom?:'issue.read', entitlement?:'roadmap', memberTypes?:['internal'] },
  prefetch: { data?: (params, ctx) => Promise|void, chunks?: [() => import(...)] },   // run on link hover/focus, idle after route load, and touchstart
  title: (params, t) => string,
  breadcrumbs: (params, ctx) => [{label, to}],
  scrollRestoration: 'top' | 'preserve',
  transition: 'peek' | 'none',             // View Transitions use
}
```
Behaviour: match by specificity (static > param > splat); `navigate()` pushes onto the internal history stack (max 100) and updates `ui.route`; chunk loads with `React.lazy` + `useTransition` so the previous page stays until the new one is ready (no blank flash; show nav progress bar after 300 ms); `prefetch` on hover (150 ms intent delay), focus, and after idle for the sidebar's visible items; View Transitions: `document.startViewTransition` is NOT available inside shadow trees for scoped transitions in all browsers, so use it on the document only in fullscreen and standalone modes (design-system D-ds-10) and fall back to CSS transform/opacity cross-fade (180 ms) otherwise; `prefers-reduced-motion` disables. Guards use the navigation allow-list first (instant, local) then hints; not-found issue keys render NotFound (no leak). Deep link resolution: `/issues/DQ-123` -> `fetchEntity` if not local; `moved_to` response triggers `replace` navigation. Query params are part of route state (`useSearchParams`) and are kept for view filters (`?filter=` base64url JSON, `?layout=board`). Scroll positions for lists are persisted in `kv` per route+params.

**Embedded deep links (owner decision N20: spec only what the embedded first release needs).** In embedded mode the host owns the address bar and `route` is the only channel: a deep link is a `route` value (path plus query) set by the host through the attribute or property and echoed back in `draqen:navigate`. Query parameters the router understands in every mode: `?peek=<issue-id>` opens the peek panel over the current list, `?filter=<base64url JSON filter AST>` applies a filter (invalid values are ignored with a toast), and `/new?title=` opens issue create with a prefilled title. The router never reads or writes `window.location` in embedded mode. Deferred (not specified for the first release, standalone only later): the public share and TV pages (`/s/<token>`, `/tv/<token>`), public KB and portal pages (`/r/...`), and their embedded behaviour.

### 9.5 Keymap provider
- Data: `shortcuts.core.json` (global + navigation, from `08-keyboard-shortcuts.md`) + per-feature `src/features/<name>/shortcuts.json`, merged by `scripts/build-shortcuts.mjs` into `dist/shortcuts.json` (CI fails on duplicate action ids or duplicate default key in the same scope). Schema:
```json
{"v":1,"actions":[
 {"id":"nav.inbox","keys":["g i"],"scope":"global","labelKey":"shortcuts.nav.inbox","group":"navigation","allowInEditor":false,"command":true},
 {"id":"app.command_menu","keys":["Mod+k"],"scope":"global","labelKey":"shortcuts.app.command_menu","group":"general","allowInEditor":true,"command":false},
 {"id":"issue.set_status","keys":["s"],"scope":"issue","labelKey":"shortcuts.issue.set_status","group":"issue","allowInEditor":false,"command":true}]}
```
Scopes: `global`, `list` (list/board), `issue`, `editor`, `inbox`, `triage`, `dialog` (blocks lower scopes), plus features may add scope ids in their manifest.
- Runtime: `KeymapProvider` listens `keydown` on the host element in capture phase; `target = event.composedPath()[0]`; skip when `event.isComposing`; text-entry targets skip bindings without `allowInEditor`. Normalisation: modifiers `Mod` (Cmd on macOS/iOS, Ctrl elsewhere), `Alt`, `Shift`, `Ctrl`; key from `event.key` lower-cased for ASCII letters; if `event.key.length>1` use names (`Enter`, `Escape`, `ArrowUp`, `Backspace`, `Delete`); non-Latin layouts: if `event.key` is not ASCII letter/digit use `event.code` (`KeyG`->`g`). Sequences are space-separated tokens (`g i`).
- Chords: state machine `{buffer:[], timer}`; after first token with a matching prefix, buffer for 1000 ms; show `ChordHint` toast after 300 ms listing completions; `Esc` or timeout clears; a non-matching key clears and is then processed as a fresh key.
- Scope stack: components call `useKeyScope('list', {active})`; resolution picks the highest-priority active scope with a handler for the sequence (dialog > editor > feature scopes > global). Handlers registered with `useShortcut(actionId, fn, {scope, enabled})`; multiple handlers for one action in the same scope: last registered (most recently mounted) wins; handler returning `false` lets the event continue to lower scopes.
- Rebinding: effective map = shipped defaults overlaid with `user_prefs.shortcut_overrides.bindings` (`null` = unbound); conflict detection function `findConflicts(map)` (same sequence+overlapping scope, or prefix collisions); UI in Preferences > Shortcuts: searchable list grouped by `group`, "record" capture button (captures the next sequence, `Esc` cancels), conflict message naming the other action with Swap/Cancel, per-row reset, global reset, toggle "Disable single-key shortcuts" (`disable_single_key_shortcuts`), import/export JSON.
- Help dialog (`Mod+/`): same registry, shows current effective keys, filter box, printable.
- Platform display: `Mod` shown as ⌘ on macOS/iOS else Ctrl; `Alt` as ⌥ on macOS.
- Host policy: attribute `shortcuts` (9.2.1). Keys never captured when focus is outside the element.

### 9.6 Theming, branding, density
- Tokens are defined and owned by `design-system.md` section 2 (`--dq-bg-app|sidebar|surface|raised|sunken|hover|active|selected|scrim`, `--dq-border-subtle|default|strong`, `--dq-text-primary|secondary|tertiary|on-accent|link`, `--dq-accent-solid|-hover|-subtle|-text`, `--dq-focus-ring`, `--dq-danger|success|warning|info-*`, `--dq-status-*`, `--dq-dur-*`, `--dq-z-*`, density tokens, 4 px spacing). F26 only **applies** them: it sets state attributes on `.dq-root` and writes the dynamic sheet; it never declares token values of its own. The host surface is `--draqen-accent|neutral-tint|font-family|radius-scale|density|bg-app|fullscreen-z|header-offset|max-width` plus `color-scheme` (design-system 3.2); `host-theme.js` maps them into `--dq-*` via the kit's ramp derivation (3.3).
- Precedence is owned by design-system 3.1 (user > host theme only when allowed > workspace branding > instance branding > default). Apply order: base sheet -> `[data-theme="light|dark"]` token set -> branding overrides -> user overrides, written to `dq-dynamic` sheet in one `replaceSync` per change.
- `data-theme`, `data-density`, `data-font`, `data-motion`, `data-contrast`, `data-targets`, `data-focus`, `data-bp`, `dir` attributes live on `.dq-root` (never on the host element); a CSS selector per attribute so changes are one attribute flip.
- Density and font size values are owned by design-system 2.8 (compact row 32 / control 28, comfortable row 40 / control 32; customers default comfortable; coarse pointers 44 px hit area). `font_size` `small|medium|large` maps to `--dq-font-scale` (0.875 / 1 / 1.125, N3 b, design-system 1.5).
- Prefs applied live by `theme/apply.js` subscribing to `prefs.effective`. `reduce_motion` or `prefers-reduced-motion` sets `--dq-dur*:0ms`.
- Branding: `app_name` -> `draqen:title` suffix and PWA manifest; `logo_url`/`logo_dark_url` in sidebar header; `favicon_url` only in standalone; `accent_color` fallback when no `tokens`; `custom_theme` validated client-side with the server regex set; a contrast guard warns in dev if text/background < 4.5:1.
- First paint: `theme_cache` in `meta` (tokens + theme) applied before render (async 20-30 ms) to avoid flash; with no cache, `prefers-color-scheme` + defaults.

### 9.7 i18n runtime
- Format: ICU MessageFormat via `intl-messageformat` using precompiled ASTs (build step `formatjs compile --ast`), plural/select/number/date/time/ordinal. Native `Intl` for numbers, dates, relative time, lists, display names.
- Catalogues: `src/platform/i18n/catalogs/<lang>/<ns>.json` and `src/features/<name>/i18n/<lang>/<ns>.json` (namespaces `platform`, `shell`, `prefs`, `errors`, then feature ones). Key pattern `<ns>.<area>.<name>` (e.g. `shell.nav.inbox`). `en` is source; others from translation pipeline; build emits hashed JSON per `(lang, ns)` served next to the bundle; loaded lazily with the feature (declared in `defineFeature({i18n})`) and cached in Cache Storage (standalone) or HTTP cache (embedded).
- Fallback chain: `lang-REGION -> languages.fallback_code -> lang -> workspace default -> en`. **Launch languages (D-i18n-2):** `en`, `en-AU`, `en-GB`, `en-US`, `es`, `es-MX`, `fr`, `fr-CA` (BCP-47). Unsupported regions map through the table in `i18n-keys.md` 8.1 before this chain (`es-AR -> es`, `en-NZ -> en-AU`, `es-419 -> es-MX`, `en-CA -> en-GB`). Regional catalogues contain overrides only and are merged over their base at load (`catalog-loader.js` fetches base then variant; variant wins per key); a dashboard-style id (`en_AU`) passed as `locale` is normalised with `replace('_','-')`. Plural categories for es/fr include `many` (i18n-keys.md 14); term gender injects `termGender_<term_key>`.
- Terminology tokens: syntax, modifiers (`|lower`, `@form`), plural handling and lookup order are defined in `i18n-keys.md` section 4 (`{term.<term_key>.<one|other>}`, for example `{term.issue.one|lower}`); this section does not repeat them. The runtime resolves them from `terminology` per language with the catalogue default `common.term.<term_key>.<one|other>` as fallback; capitalised forms use `toLocaleUpperCase(lang)` on the first grapheme.
- Formatting helpers `useFormat()` honour prefs: `date_format` (`locale|YYYY-MM-DD|DD/MM/YYYY|MM/DD/YYYY`), `time_format` (`locale|12h|24h`), `number_format` locale override, `timezone`, `first_weekday` (date pickers), relative dates ("2 days ago") via `Intl.RelativeTimeFormat`, durations ("1h 30m") via a small formatter honoring terms.
- RTL: `languages.rtl` -> `dir="rtl"` on `.dq-root`; CSS uses logical properties (`margin-inline-start`...), ESLint `stylelint-use-logical`; icons with direction flip class.
- Pseudo-locales: `en-XA` (accented, +35% length) and `ar-XB` (RTL mirrored) generated from `en` at build; selectable in dev via `?lang=en-XA`; CI Playwright runs smoke tests in both.
- Lint/CI: `scripts/check-i18n.mjs` fails on missing keys in `en`, unused keys, ICU syntax errors, placeholder mismatch between languages, and ESLint rule bans literal strings in JSX.

### 9.8 Shell UI (`ui/shell.md` made concrete)
**9.8.1 Components and props**
| Component | Props / data | States |
|---|---|---|
| `Shell` | `layout` from `navigation.mode` + breakpoint; renders Sidebar, TopBar, content outlet, peek/outlets | booting skeleton (first ever load only), ready, no_access, offline, blocked_auth |
| `Sidebar` | `nav`, `layout` (resolved), `collapsed`, `width`, `editMode` | expanded / icon rail / drawer (tablet/phone); items with badge; keyboard roving tabindex; resize handle with pointer capture (min 200, max 400, persists `shell_layout.sidebar.width` debounced 600 ms) |
| `SidebarItem` | `{id, label, icon, route, badge, locked, hidden}` | active (aria-current), hover prefetch, pending badge |
| `TeamTree` | teams with expand/collapse, children list from nav | collapsed state per team in layout |
| `Favorites` | `layout.sidebar.pinned` resolved against entities (issue/project/view/dashboard/doc) via `useEntity` | drag reorder (kit `Sidebar` reorder on the `primitives/dnd` engine) + `Alt+Up/Down`; unresolved entries hidden |
| `WorkspaceSwitcher` | `navigation.workspaces`, hidden when `workspace` attr set or length <= 1 | switching = change DB + re-bootstrap; menu with last-used |
| `CustomizeMode` | toggled by sidebar menu "Customize sidebar"; shows drag handles, eye toggle (hide), lock badge (locked items non-interactive), "Reset to default" | each change optimistic PATCH `shell_layout` (debounced 600 ms), failure rolls back with toast |
| `TopBar` | `useTopBar()` slots: breadcrumbs (route def), view controls (filter `F`, display `Shift+V`, layout `Mod+B` supplied by feature), search box, bell, fullscreen | host may hide pieces via `el.features` |
| `NavHistory` | back/forward buttons + recent-issues clock popover (last 20 visited, from `kv.recents`) | disabled at stack ends |
| `Bell` | unread count from `Notification` entities (badge; max 99+); click opens inbox panel (inbox feature) | emits `draqen:unread` |
| `OfflineBanner` | `useSyncStatus()` | hidden online; "Offline — N changes will sync" ; degraded "Reconnecting…" ; storage degraded "Running in online mode" (dismissible once) |
| `UserMenu` | profile, preferences, theme toggle, language, shortcuts help, sign out (host event) | |

**9.8.2 Sidebar resolution (`resolveSidebar(nav, workspaceDefault, userLayout)`)**
1. Start from `nav.items` (server truth: what exists). 2. Section order/visibility/items order from `userLayout.sidebar.sections` where present else `nav.layout_default.sidebar.sections` else server item order. 3. Remove ids not in `nav.items` (unknown/inaccessible). 4. For ids in `layout.locked` (workspace/role default): force visible and keep default position; ignore user hide/move. 5. Teams: order by `order[]` then default order; per-team `hidden_children`, `collapsed`. 6. Append items present in `nav` but unknown to the layout at the end of their section (new features appear without resets). 7. Pinned: resolve each `{type,id}` through entity hooks; drop unresolved. Pure function, unit tested with 30 fixtures. Writes use RFC-7396-like merge on the client producing a complete `shell_layout` v1 object (server normalises).

**9.8.3 History.** `history-store.js` keeps `stack` (max 100) of `{path, title, at}` and `index`; `back()/forward()` navigate with `replace:false` and without pushing; `recents` (issues) in `kv.recents` (50, deduped, newest first) updated on route changes of `issue.detail`; the clock popover is keyboard-navigable.

**9.8.4 Customer layout.** `CustomerLayout`: top bar with logo/app name, tabs My tickets, New ticket, Knowledge base, profile menu; no sidebar on phone (bottom bar), no command menu entities beyond tickets and KB; sync profile `customer` (small scope) and the worker engine (the inline engine is dropped, N10 c).

### 9.9 Command menu framework
```js
CommandSource = {
  id: 'nav', priority: 100,
  prefix: 'i',                              // optional: "i " scopes to this source
  items: (query, ctx) => Command[] | Promise<Command[]> | AsyncIterable<Command[]>,
}
Command = { id, title, subtitleKey?, icon, keywords:[...], section:'Navigate'|'Issue'|'Preferences'|'Admin'|..., shortcut?:actionId,
            when?:(ctx)=>boolean, atom?:string, entitlement?:string, perform:(ctx, {close, navigate})=>void|Promise, kind:'action'|'nav'|'entity'|'pref' }
ctx = { route, params, selection:{ids,type}, focusedEntity, prefs, can, t, now }
```
- Registered via `registerCommands(source)` from `defineFeature`. Filtered by permission/entitlement hints. Empty input shows recents (`kv`) then context commands; typed input ranks by `fuzzy.js` (subsequence with word-start/camelCase bonus, 3 KB, < 5 ms for 5 000 items); prefixes: `i ` issues, `p ` projects, `u ` users, `t ` teams, `l ` labels, `f ` favorites/views, `d ` documents (per shell.md). Entity sources query the worker token index (`searchLocal`) first (< 20 ms) and, for `partial` coverage or `>=3` chars with no local hit, a debounced (120 ms) server quick-search `GET /v1/search/quick?q=` merged in (cancelable).
- Open performance: component chunk prefetched at idle after boot; the dialog is mounted in a closed state-kept `<CommandMenu/>` with virtualised list; open < 50 ms (Playwright assertion). Actions on selected issues use the same `mutate` paths as shortcuts (so undo and toasts are identical).
- Built-ins (this unit): navigation to all `navigation.items` and admin pages, theme/density/language/fullscreen/shortcut-help/sign-out/reset-layout/toggle sidebar, "Go to <id>" by key, recent items, `Retry failed changes`, `Show sync status` (dev HUD in debug).

### 9.10 Preferences UI (`ui/preferences.md`)
Route `/preferences/:section?` (`id: prefs`, layout `shell`, no atom beyond baseline). `PreferencesPage` tabs: Appearance and regional, Notifications (matrix is owned by the notifications feature; this page hosts its component via `settingsPages`), Shortcuts, Behaviour, Security & access (profile via `PATCH /v1/me`, API keys, connected accounts, sessions: components supplied by identity feature), Translation, Accessibility, Layout.
- Every control writes through `setPref(partial)` = optimistic update of `prefs.effective` (instant apply via tokens) + debounced PATCH (400 ms; coalesce) with `expected_version`; failure rolls back and toasts; `locked` keys render disabled with "Managed by your administrator" tooltip showing `sources`.
- Reduced version for customers: sections limited by `memberType` (appearance, language, notifications, translation, accessibility).
- Live preview: theme/density/font changes preview before leaving the page. There is no user custom-theme editor in v1 (owner decision N4 a, D-ds-18): users choose mode, accent, density, font size (three steps 0.875 / 1 / 1.125, N3), contrast and motion; custom theme JSON is a workspace-admin branding feature.
- Accessibility section: reduce motion, high contrast, larger targets, screen-reader hints (extra `aria-description` verbosity), focus ring `default|strong`.
- Preferences in embedded mode: opened in the content area (not a modal).

### 9.11 Responsive layouts
- `useBreakpoint()` observes `.dq-root` with `ResizeObserver` (container width, not window): `phone < 640`, `tablet 640-1023`, `desktop >= 1024` (design-system 6.10); sets `data-bp`; CSS uses `@container dq-app (...)`.
- Desktop: sidebar + top bar + content (+ peek / details). Tablet: sidebar icon rail (expands as overlay on tap), peek overlays, board horizontal scroll, 44 px hit area on coarse pointers (design-system 2.8, N7). Phone: bottom tab bar (Inbox, My issues, Search, Create, Menu) via `BottomTabs`, sidebar as `Drawer` (swipe from edge), filters in `BottomSheet` (ui-kit), list rows become cards (feature responsibility with `useBreakpoint`), peek/detail full-screen with sticky action bar, safe-area insets (`env(safe-area-inset-*)`).
- Touch: gestures swipe row actions provided by list feature; global long-press disabled on text; `touch-action` set on draggables; hover-only affordances have tap equivalents.

### 9.12 PWA, offline and push (standalone only)
- Service worker `sw.js` (hand-written, ~3 KB, no Workbox): precache app shell (entry, core chunks, CSS, fonts, en catalogue) versioned by build id; runtime cache-first for hashed assets and i18n JSON, network-first for `index.html`; never caches API responses (data lives in IndexedDB). Update flow: new SW waits; `UpdateToast` "Update available — Reload" posts `SKIP_WAITING`; `controllerchange` reloads once.
- `register.js` runs only when `mode==='standalone'` and `window.isSecureContext`; otherwise it is a no-op (RULE-45). Embedded host never gets an SW from us (ADR-003: host controls caching; host must exclude our chunk from its precache).
- Manifest from `/manifest.webmanifest` (R-F26-4), install prompt via `beforeinstallprompt` surfaced in user menu ("Download apps"); iOS: instructions sheet (Add to Home Screen).
- Offline: all data from IDB; offline banner; writes queue; attachments queue to `blobs`; per-item pending state; storage quota per 8.8; `navigator.storage.persist()` requested after first bootstrap.
- Web Push (VAPID): permission requested only after a user action (prefs > Notifications > "Enable push on this device") and, on iOS, only if installed; `push.js` calls `POST /v1/me/push-devices {endpoint, keys, ua}`; SW `push` event shows notification `{title, body, tag, data:{url}}`, `notificationclick` focuses an existing client (`postMessage {t:'open', url}` -> router) or opens `/inbox`; revoke via prefs; payload contains no content for restricted issues (server decides, F-notifications).

### 9.13 Error boundaries and telemetry
- `RootBoundary` (whole app: fallback card with Reload, Copy diagnostics, request id; emits `draqen:error fatal`), `RouteBoundary` (per route; keeps shell alive; "Try again" re-imports; chunk errors per RULE-47), `PanelBoundary` HOC for peek/sidebar widgets, `EngineBoundary` (worker/engine failures: restart, then server-only mode with banner). Boundaries record breadcrumbs (last 50: route changes, mutations, requests (method+path+status), shortcut actions) in a ring buffer.
- Telemetry (`telemetry.track/mark`): batched, sent via `navigator.sendBeacon` or fetch keepalive to `POST /v1/telemetry/ui` every 30 s and on `pagehide`; payload per contract; sampling by `ui.telemetry_sample_rate`; scrubbing per RULE-48; `debug` mode prints instead.

### 9.14 Performance instrumentation
- Marks/measures: `dq:boot` (connected -> `ready`), `dq:meta-hydrate`, `dq:bootstrap:p0`, `dq:bootstrap:p1`, `dq:first-list`, `dq:route:<id>` (navigate -> first paint of page), `dq:query:<name>` (worker eval ms, from worker), `dq:mutate:local` (call -> overlay visible), `dq:mutate:ack`, `dq:cmd:open`, `dq:peek:open`.
- INP: `PerformanceObserver({type:'event', durationThreshold:40, buffered:true})`, track worst interaction per `interactionId`, report p98 per session and per route, attribute `target` selector hash (no text). Long tasks: `longtask` and, where supported, `long-animation-frame` (LoAF) with script attribution, counts of > 50 ms and > 100 ms per route; layout shift `layout-shift`; first-input and LCP-like marker only for first load.
- Dev HUD (`debug`): FPS meter, long-task flashes, INP live, engine stats (rows, indexes, query times), queue size, SSE state. `window.__draqenPerf` exposes the buffered measures for Playwright.
- CI budgets (`perf-budget.json`) in 9.15 and section 11.

### 9.15 Bundle splitting plan and size budget (gzip, Vite library build, ES modules, `build.rollupOptions.output.manualChunks`)
| Chunk | Contents | Loaded | Budget |
|---|---|---|---|
| `draqen-ui.js` (entry) | `main.js` + `element/` + loader | `import()` by host | <= 6 KB |
| `core` | React 19 + react-dom, RTK + immer + reselect, router, store, http, shell, keymap, i18n runtime, telemetry, first-paint CSS | on first connect | entry + core + worker together <= 180 KB hard, <= 160 KB target (design-system 7.5 owns the slices); CSS <= 12 KB |
| `engine.worker` | worker, raw `idb` wrapper (no Dexie), bootstrap, delta, apply, indexes, filter-eval, planner, mutations | parallel to core | 10 KB allocation, owned by design-system 7.5 (S5 stub measured 2.5 KB gz; Dexie would add 29 KB) |
| `route-*` | one per page chunk (issues, detail, board, inbox, ...) | on navigation/prefetch | feature doc budget (default <= 60 KB each) |
| `command-menu` | palette UI + fuzzy | idle after boot | <= 12 KB |
| `prefs` | preferences page | on route | <= 25 KB |
| `customize-sidebar` | edit mode + sortable glue | on edit | <= 8 KB |
| `i18n-<lang>-<ns>` | catalogues | with language/feature | <= 20 KB per language for platform ns |
| heavy libs (`charts`, `editor`, `gantt`, `dnd`) | lazy | on use | owned by feature docs |
| `pwa` (sw, push, install) | standalone only | `mode=standalone` | <= 8 KB |

**Spike patch (Nov 19), S5:** measured first load of the planned core (React 19 + RTK + Floating UI + custom router + sync worker skeleton with raw `idb` + shell + 600-key en catalog + 24 kit primitives + 40 icons + CSS) = **107.8 KB gz / 92.6 KB brotli** (entry 105.4 + worker 2.5). The S5 gate counts entry + static graph + worker: `size-limit` 180 KB hard, 165 KB soft warning, 160 KB target. `core` router = **custom table-driven router (0.7 KB)**; react-router (+12 KB) and TanStack Router (+25 KB) do not fit. Total first-load JS (entry + core + worker, excluding lazy chunks, as counted by the S5 gate) **<= 180 KB gz** (raised from 150 KB, D-ds-4 answered Nov 17; 15-performance-budget.md, design-system 7.5 owns the allocation: 170 KB allocated, 10 KB under the cap usable only with a waiver); CI `size-limit` fails over budget; chunk graph report (`vite-bundle-visualizer` JSON) uploaded on every PR. Dependencies policy: no moment/lodash/Axios; each new dependency > 5 KB gz needs a note in the PR and an entry in `size-limit.json`.

**As built: boot chunk limit and lazy rule (owner decision A2, Dec 10 2026; B57-A2; ui #27; added to this doc on Dec 11 2026).** `.size-limit.json` in `draqen-ui` limits the **boot chunk** to about **32 KB gz** (raised from about 26.4 KB, which had 0.18 KB of headroom after ui #15 to #26). The 180 KB hard first-load budget above is unchanged. Rule: **every new shell piece is lazy-loaded** (dynamic `import()` into its own chunk); nothing joins the boot chunk without a size note. Review the limit again when headroom drops **under 3 KB**. The `rac` chunk limit (68.5 KB) is a separate budget. The target first load of 156 KB per 9.15 stays the aim.

**As built: notes that belong to rows but are kept as text (no row or count is edited).**
- **F26-U42 DOMPurify chunk:** the lazy DOMPurify chunk measures **12.6 KB gz** against the row's `<= 8 KB` (it loads only where the native `setHTML` is missing, Safari). The waiver is an owner item (board section b item 20, recommendation: approve and keep the row text). The gap was found in ui #24 and is not yet decided.
- **Mock identity provider:** ships as a **lazy chunk** until F01-U21 (login views) replaces it; host-mode `currentProfile` uses it; the `mock:<email>` token is honoured in dev builds only (ui #23). Open (OWNER): confirm that a production build must never ship the mock provider, and treats the token as opaque.
- **Router follow-ups (after ui #15 and #16):** `validateBranding` should be stricter; hash on a standalone start, failed `popstate` restore, `base-path` read once, `Link` with `download`, base-path normalisation and the `outside_base_path` dedupe are done.
- **Shortcut follow-ups (ui #16, #26):** the shortcut help dialog and `build-shortcuts` (F26-U07) are done; clear the help-dialog `setTimeout` on unmount (done in ui #16); migrate the auth sign-in form to `useImeSafeEnter` when it lands.
- **Telemetry follow-ups (ui #25, F26-U25 slice):** the `ui.telemetry_sample_rate` setting is not built; the telemetry privacy enum is an owner item (board section b item 21); perf marks, the HUD and the route fallback are partly open (rows stay open).
- CI notes: Playwright runs with `workers=1` in CI until the command-menu reopen timing test is fixed; the scheduled `stories-vrt` failure on `main` is not yet investigated.

### 9.16 Screen states and conflict UI
| Surface | loading | empty | error | forbidden | offline |
|---|---|---|---|---|---|
| Boot | skeleton only if no IDB cache | - | `BootError` with retry + request id | `NoAccess` + admin contact | cached data + banner |
| Sidebar | cached nav instantly | "No teams yet" CTA for admins | stale nav + toast | hidden items | banner |
| Preferences | skeleton rows | - | inline field errors | locked fields disabled | edits queued (prefs sync on reconnect, last write wins) |
| Command menu | recents immediately | "No results" + hint prefixes | local results only | filtered | local only |
| Pending changes panel (`PendingChanges`) | - | "All changes saved" | per row error + Retry/Discard | - | list with offline label |

`ConflictDialog`: header names entity and field, three columns (Base / Theirs / Yours), diff highlighting (text diff via small word-diff, rich text via editor-provided `renderDiff` hook), actions Keep mine, Take theirs, Edit merged (opens editor with merge result), Cancel (leave queued blocked); keyboard: `1/2/3`, `Esc`. `GateDialog` belongs to the workflow feature and listens to `gate:failed`. Toasts: stack bottom-left (RTL: bottom-right), max 3 visible, Undo button 8 s, `aria-live=polite`, actionable errors have Copy request id.

### 9.17 Accessibility, smoothness and Shadow DOM concerns
- A11y: landmarks (`nav`, `main`, `header`), skip link ("Skip to content") first focusable, `aria-current` on active items, roving tabindex in sidebar and lists, focus-visible ring (token), modal focus trap and return, `aria-live` regions for toasts and sync status (polite; offline banner assertive once), reduced motion honoured, high contrast token set (WCAG AA 4.5:1 text, 3:1 UI), targets >= 24 px (44 px phone/larger_targets), no focus loss on re-render (rows keep DOM keys; focus restored by id after list patches), screen-reader labels for pending/failed states, keyboard alternative for every drag.
- Smoothness (ADR-012): local-first reads, no spinners for local data, 120-180 ms popovers, 200 ms layout moves, transform/opacity only, no animation during scroll, routes prefetched on hover/idle, fixed-height rows, `content-visibility:auto` for off-screen panels, engine work in the worker, worker->main updates batched per frame, `startTransition` for non-urgent state, `scheduler.yield()`/MessageChannel slicing for long synchronous work on main.
- **Spike patch (Nov 19), S3 (`F26-U02`):** the shadow root is always created `mode: 'open'` (a closed root breaks ProseMirror selection on WebKit; ADR-003 amendment). The layer root must be reachable by editor popovers (`getLayerRoot` contract of the kit; popovers positioned with Floating UI `computePosition` + `autoUpdate`, 25-line `portal-root.js` pattern from the spike). The global shortcut handler on the host reads `composedPath()[0]` (open root: the real inner element); handlers that hold a root reference scope with `root.activeElement`. Libraries that inject global CSS (TipTap `injectCSS`) are configured with `injectCSS:false` and their sheet is adopted into the root; the U02 leak test asserts `document.head` and `document.adoptedStyleSheets` are untouched and lists the known passive globals (`document` `selectionchange`, `window` `dragstart/dragend`, `ShadowRoot.prototype.getSelection` patch).
- Shadow DOM: focus uses `shadowRoot.activeElement` and `composedPath()`; `document.activeElement` is the host; selection APIs (`getSelection`) need `shadowRoot.getSelection` fallback (Chrome) — a helper `getSelectionSafe()` is provided for the editor; `label for`/`aria-labelledby` ids must be inside the same root; IME composition guarded; browser autofill works inside open roots; `<dialog>` top layer inside shadow works but we use our own portal root to keep tokens/styles; print stylesheet for issue pages lives in the feature; `ResizeObserver`/`IntersectionObserver` root is the shadow container; text selection style `::selection` defined in base.css.

### 9.18 Dev harness, mock server, Playwright harness
- `npm run dev`: Vite dev server serving `index.html` (standalone) and `dev/host-demo.html` (embedded demo: buttons for set token / expire token / set route / toggle fullscreen / switch theme / simulate host CSS leaking (aggressive `* {all:revert}`), `console` log of events).
- `npm run mock` starts `tools/mock-server` (default `http://localhost:4010/v1`): in-memory implementation of `me`, `me/navigation`, `me/prefs`, `sync/bootstrap*`, `sync`, `events` (SSE) and `events/poll`, issues CRUD with `version`, `expected_version` conflicts, `Idempotency-Key` replay, optional `gate_failed`, plus an OpenAPI-driven generic mock (from F2 `openapi.yaml`) for all other endpoints. Control API for tests: `POST /__mock/seed {issues:50000, teams:30, users:500}`, `/__mock/emit-delta`, `/__mock/fail-next {status, code, count}`, `/__mock/latency {ms}`, `/__mock/expire-sync`, `/__mock/revoke-access {teamId}`, `/__mock/set-member-type`, `/__mock/reset`. Generators in `tools/mock-server/gen-issues.mjs` produce deterministic data (seeded PRNG) for 1k / 10k / 50k / 250k rows; fixtures committed for 1k only.
- Dev overlay (`?dq_devtools=1`): sync inspector (last_sync_id, tiers, queue, tombstones, IDB sizes), buttons: force re-bootstrap, wipe, offline toggle, latency slider, drop SSE, show leader tab, export diagnostics.
- Playwright (`playwright.config.js`): projects `chromium`, `firefox`, `webkit`, `mobile-chrome` (Pixel 7), `tablet` (iPad Mini landscape); `webServer` starts mock + dev servers; fixtures: `host` (loads `e2e/fixtures/host.html` with the element and a controllable token), `dq` helper with locators that pierce the open shadow root (`page.locator('draqen-app >> ...')`), `mock` client for the control API, `perf` fixture reading `window.__draqenPerf` and CDP tracing, `axe` (axe-core injected into the shadow root), `offline` (context.setOffline), `multiTab` (two pages same context). Tagging: `@smoke` (every PR), `@perf` (chromium, CPU throttle 4x, nightly + PR on `src/platform/**` changes), `@a11y`, `@pseudo`. Feature sessions import these fixtures from `e2e/fixtures`.

### 9.19 i18n keys (namespace `platform`/`shell`/`prefs`/`errors`; English source in `catalogs/en/`)
`shell.nav.{inbox,my_issues,triage,projects,views,customers,dashboards,roadmap,docs,knowledge_base,settings,help,shortcuts,my_tickets,new_ticket}`, `shell.sidebar.{customize,reset,hide,show,locked,lockedHint,resize,collapse,expand,favorites,teams,workspace,personal}`, `shell.topbar.{back,forward,recent,search,notifications,fullscreen,exitFullscreen}`, `shell.workspace.{switch,current}`, `shell.userMenu.{preferences,theme,language,install,signOut}`, `shell.offline.{banner,pending,reconnecting,degradedStorage}`, `shell.update.{available,reload}`, `shell.states.{noAccess,noAccessHint,notFound,bootError,retry,copyRequestId,empty.teams}`, `shell.pending.{title,allSaved,retry,discard,failed}`, `shell.conflict.{title,base,theirs,mine,keepMine,takeTheirs,editMerged,overwrote,deletedRemote,restore}`, `shell.undo.{done,cantUndo}`, `shell.chord.hint`, `cmd.{placeholder,noResults,recent,sections.*,prefix.*}`, `prefs.{title,sections.*,appearance.*,regional.*,shortcuts.*,behaviour.*,translation.*,accessibility.*,layout.*,managed,saved,saveFailed}`, `errors.{unauthenticated,forbidden,not_found,validation_failed,conflict,gate_failed,ratelimited,cost_exceeded,entitlement_required,internal,network,setting_locked,language_disabled}`, `shortcuts.<action id>` for every shipped action (CI check). Terminology tokens are used in messages for `issue`, `project`, `cycle`, `team`, `customer`, `label`, `component`, `version`, `milestone`, `workspace`, `status`, `priority`, `resolution`.

---
## 10. Work units

Legend: side api/ui/infra/docs; size S (<= half day), M (~1 day), L (2-3 days). Interfaces (section 2.2) are frozen first by U02/U09/U14 stubs so dependants can start on mocks.

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---| --- |---|---|---|---|---|
| F26-U01 | Repo scaffold, Vite lib build, lint, size-limit | infra |  | `package.json vite.config.js vitest.config.js size-limit.json perf-budget.json .eslintrc.cjs src/main.js scripts/check-size.mjs scripts/size.mjs scripts/check-lazy.mjs` | F1 repo | `npm run build` emits entry + core + worker chunks; size-limit gates in CI using the S5 `.size-limit.json` (first load 180 KB hard / 165 KB soft; per-slice limits come from design-system 7.5 (react 66, store+router 14, sync shell 10, shell 18, kit core 35 incl. CSS, slack 27), lazy chunk limits from its lazy chunk map, per-component entries); `scripts/size.mjs` and `scripts/check-lazy.mjs` copied from `spikes-work/S5/scripts/` (static entry graph must not contain route pages, `Command`, editor, charts, diff); `react` stays a single `react@19` copy inside the shell module; kit `package.json` declares `"sideEffects": ["**/*.css"]` and icon factories are `/*#__PURE__*/` (lint rule `no-eager-heavy-import`); ESLint rules (no literal UI strings, no `document.body`, no window key listeners) active (S5 'Doc changes required' 5) | M | all after merge |
| F26-U02 | `<draqen-app>` element, shadow root, CSS injection, portals, modes | ui |  | `src/element/*` `src/app/boot.js App.jsx Providers.jsx` | U01 | Attributes/properties/events per 9.2; mount/unmount leaves no listeners (leak test); fullscreen via top layer; two instances isolated; host CSS bomb page does not alter look | L | U03, U05, U06 |
| F26-U03 | Host bridge: token provider, `http.js`, errors, standalone AuthProvider stub (iframe bridge deferred, see 10.1) | ui |  | `src/platform/host/host-token.js`, `src/platform/api/http.js`, `src/platform/api/errors.js`, `src/platform/api/rtk-base.js`, `src/app/NoAccess.jsx` | U02 stubs, F2 SDK | 401 refresh-once, auth-error event, single in-flight token, `X-Request-Id`, problem+json to `DraqenError`; no iframe code in the first-release bundle (the `postMessage` bridge is in 10.1) | M | U02, U05 |
| F26-U04 | Router, base-path sync, guards, prefetch, transitions | ui |  | `src/platform/router/*` | U02 stubs | RULE-2/9/43; route table matching specificity tests; chunk failure retry; host `route` echo guard; prefetch on hover | M | U05-U08 |
| F26-U05 | Theme, tokens, branding, density, fonts, host theme | ui |  | `src/platform/theme/*` | U02 | tokens.css complete (9.6); live switch < 1 frame; precedence tests; contrast guard enforced in CI by the `contrast-pairs.json` check (unit: every text/background pair of tokens.json in light, dark and high contrast; corrected palette values from the mock recorded in design-system 2.1, N19; the 8 chart series of design-system 2.4 are in `contrast-pairs.json` as non-text pairs >= 3:1 against `#FFFFFF` and `#141517`, final values #6D86CD, #E1760F, #2AA775, #BA2B57, #266D8B, #8525F2, #D31B0C, #8A9099; minimum 3.05 on white and 3.08 on dark; the earlier N19 values #C2890B, #0DA1BD, #F7660D are superseded; the pairs are non-text, so series colours are never used as text); mode, accent, density, font size, contrast and motion only: no user custom theme (D-ds-18, N4), workspace admins keep custom theme JSON; fonts ref-count | M | U02-U04 |
| F26-U06 | i18n runtime, catalogue pipeline, terminology, formats, pseudo-locale, lint | ui |  | `src/platform/i18n/{runtime,catalog-loader,terminology,format,pseudo,rtl}.js` `scripts/check-i18n.mjs` | U01 | ICU plural/select, fallback chain, terminology tokens, RTL attr, `en-XA` build, CI checks | M | U05, U07 |
| F26-U07 | Keymap provider, shortcuts build, help dialog, per-platform bindings, generated 08 tables | ui |  | `src/platform/keymap/*` `src/platform/chrome/ShortcutHelp.jsx` `scripts/build-shortcuts.mjs` `shortcuts/shortcuts.json` (source of truth) `scripts/build-shortcuts-docs.mjs` (generates the 08 tables) | U02 | Chords, scopes, composedPath, rebinding with conflict detection, `shortcuts.json` merge with duplicate check; 40 unit cases; per-platform binding arrays (`mac`, `win`, `linux`) for browser-reserved keys; `Mod+K` command menu wins everywhere, `Mod+Enter` submits in comment composers, checklist toggle is `Mod+Shift+Space` then `X`, link is `Mod+Shift+Space` then `L`; `Mod+Shift+Space` leader verified with `event.code` on QWERTY, AZERTY, QWERTZ and Nordic fixtures; `08-keyboard-shortcuts.md` tables are generated and checked in CI (N6) | L | U08 |
| F26-U08 | Command menu framework + built-in sources | ui |  | `src/platform/command/*` | U06, U07, U09 | Open < 50 ms, prefix modes, fuzzy ranking, source registry, permission filtering | M | U10-U19 |
| F26-U09 | Store layout, session slice, selectors, RTK Query base, feature injection | ui |  | `src/platform/store/*`, `src/platform/index.js`, `src/platform/types.js`, `scripts/gen-feature-registry.mjs`, `src/features/index.js` (generated barrel, never edited by hand: features register through their own manifest) | U01 | Public API barrel exports stubs; `defineFeature`; entity batch reducer; selector stability tests (one row changes -> one re-render) | M | U02-U08 |
| F26-U10 | IndexedDB wrapper, stores, versioning, additive in-place migrations, snapshot check | ui |  | `src/platform/sync/engine/idb.js`, `src/platform/sync/engine/hydrate.js`, `src/platform/sync/schema-version.js`, `src/platform/sync/schema.snapshot.json`, `scripts/schema-snapshot.mjs` | U09 stubs | All stores of 8.2.1; upgrade tests v1->v2 with migration and with drop; VersionError path; hydrate 50k rows < 1.5 s (measured 0.46 s segments, 100k 0.83 s; S7); additive schema changes migrate in place (no wipe), only breaking changes wipe and re-bootstrap (N18 c); a second small database `draqen:<workspace>:<user>:q` holds `mutations` and `blobs` and is never touched by the eviction ladder (N5 b); stores in the first release: metadata, `Notification`, windowed `Issue` set (N1 C) | M | U11, U16 |
| F26-U11 | Engine host: worker creation (same/cross-origin), RPC, crash restart (no inline engine) | ui |  | `src/platform/sync/client.js`, `src/platform/sync/rpc.js`, `src/platform/sync/engine/worker.js` | U10 stubs | Works same-origin and cross-origin (blob wrapper); 3 crash restarts then server-only mode with a "reduced mode" banner; a CSP-blocked worker goes to server-only mode at once (the inline engine is dropped, N10 c; add the size-aware inline ladder only if a target host CSP blocks workers); RPC typed with transferables | S | U10, U16 |
| F26-U12 | Adapter registry + metadata and `Notification` adapters (other entities server-first) | ui |  | `src/platform/sync/adapter.js`, `src/platform/sync/registry.js`, `src/platform/sync/adapters/core/*.js` | U10 | Adapters for the metadata set and `Notification` of 8.3 with normalize/indexes/fields; the remaining adapters of 8.3 are not registered in the first release (those entities load on demand through RTK Query, N1 C) and the registry accepts them later without structural change; registry closed at boot; unit test per adapter with fixture | M | U13, U16 |
| F26-U13 | Bootstrap protocol (manifest, chunks, resume, progress) | ui |  | `src/platform/sync/wire.js`, `src/platform/sync/engine/bootstrap.js`, `src/app/Bootstrap.jsx` | U11, U12, F17-U31 (manifest, scope id, tiers; sequenced first, N22 c) | RULE-10..12; resumable after kill; 50k issues loads usable UI in < 2 s p95 on mock; progress in `useSyncStatus`; scope is metadata + `Notification` + the windowed `Issue` set (list, board, triage, peek), local set follows the 2.3 rule; default `sync.offline_enabled` follows the size rule (N23 policy c: engine on by default only above about 5,000 hot issues, where hot = open or updated within `sync.scope_days`; workspace admins can override; tests with 4,000 and 6,000 hot-issue fixtures; adds 0.5 unit-day inside this unit); client jitter 0-30 s on schema-bump re-bootstrap and honours a server concurrency gate (N18) | M | U14 |
| F26-U14 | Delta, poll loop, apply, tombstones, rescope (issues, metadata, `Notification`) | ui |  | `src/platform/sync/engine/{delta,apply,tombstones}.js` (transports moved to U34-U36) | U13 | RULE-13..18; poll only in the first release: every channel is polled at the effective `poll_interval_s` (default 5 s, 60 s hidden, 8.6a) with server hint and backoff through U34; open-issue invalidation to visible < 6 s p95 on the mock (default 5 s polling); 410 -> re-bootstrap preserving mutations; access_revoked purge; push, SSE and WebSocket parsing are in 10.1 | M | U15 |
| F26-U15 | Issue adapter, materialisation to Redux, `useEntity/useEntityQuery` hooks | ui |  | `src/platform/sync/adapters/issue.js`, `src/platform/sync/hooks.js` | U12, U16 | Row-level subscription (status change re-renders one row), window materialisation, `fetchEntity`, overflow cache | M | U14 |
| F26-U16 | Engine host for `@draqen/query-engine` (F07) + base vectors | ui |  | `src/platform/query/engine-host.js`, `testdata/filter-vectors/*.json` | U01, F07-U18 | Implements `EngineStore`; F07 conformance suite and ~80 base vectors pass; unsupported -> explicit F07 fallback reason | M | U10-U12 |
| F26-U17 | Planner, indexes, sort/group, live queries, coverage, server merge | ui |  | `src/platform/query/{indexes,planner,sort,group,live,coverage,search-index,merge}.js` | U15, U16 | 10k eval < 15 ms, 50k < 60 ms; incremental patch < 0.2 ms; coverage cases (20) incl. partial scope; partial-merge no visual reorder test; feature flag `sync.force_partial` (default off) forces `partial` coverage (server merge) so local results are never treated as authoritative until F17-U31 is deployed (N22 b) | L | U18 |
| F26-U18 | Mutation queue: persist, overlay, send, idempotency, retries, durability prompt, id re-mint | ui |  | `src/platform/sync/engine/{mutations,overlay}.js` | U14, U15 | RULE-28..30,33; survives reload; ordering per entity; coalescing; batch endpoint; offline flush; kill-tab-mid-send then resend dedup via mock idempotency (lost response, retry with the same `Idempotency-Key`: one row on the server; a changed body gets a new key); `tokenProvider` throwing or returning `null` twice gives `blocked_auth` with the `:q` database and queue intact (RULE-7); unsynced durability (N5 b): sign-out and membership removal are blocked by an "N unsynced changes" prompt (discard or stay); queued blobs count toward the separate quota of the `:q` database; expired client-minted ids of entities that still accept client ids (outside +/-24 h of server time) are re-minted before the first send and show a "recreated" state (N17 c); issue creates use `client_id` and the id map (F26-U52) | L | U19 |
| F26-U19 | Conflicts, gate bridge, undo stack, pending panel, toasts | ui |  | `src/platform/sync/engine/{conflicts,undo}.js`, `src/platform/chrome/{ConflictDialog,PendingChanges,Toasts}.jsx` | U18 | RULE-31,32,34,35; LWW retry, manual dialog, deleted-remotely; `gate:failed` bus; Mod+Z inverse; stale-undo message; replay age check (N16 b): a queued scalar edit whose base is older than `sync.manual_conflict_after_minutes` (default 60, setting) opens the manual conflict dialog instead of silently overwriting; scope reduced to the launch entities | L | U20 |
| F26-U20 | Offline, multi-tab (locks, BroadcastChannel, follower mutation forwarding), quota/eviction, wipe | ui |  | `src/platform/sync/engine/{leader,channel,quota,evict,wipe}.js`, `src/platform/chrome/OfflineBanner.jsx` | U14, U18 | RULE-22..27; two-tab e2e: one SSE connection, leader failover < 1 s; quota fault injection degrades; wipe on sign-out/membership removal; follower tabs forward mutations to the leader (prototyped here, N9 a: one engine per tab); `storage="memory"` attribute for embedded mode keeps the engine in memory only (N12 b); eviction ladder never touches the `:q` database; scope tiers T2-T5 are not built in the first release | L | U19 |
| F26-U21 | Shell UI: layout, sidebar (+customise), top bar, history, user menu, customer layout | ui |  | `src/platform/shell/*` | U04, U05, U06, U09 | 9.8; `resolveSidebar` 30 fixtures; reorder persists via prefs; locked items; workspace switcher rules; shell renders from cached nav < 100 ms; one settings shell with a side nav grouped Personal, Issues, Projects, Features, Integrations, Administration and Your teams (`ui/shell.md` 2.4) that links every built settings page, shows planned pages as placeholders and wraps the five Preferences pages; entries filtered by permission and plan | L | U22, U23 |
| F26-U22 | Preferences UI | ui |  | `src/platform/prefs-ui/*` | U21 stubs, U26/U27 or mock | All 8 sections; optimistic apply; locked state; reduced customer version; shortcuts rebinding UI; no user custom-theme editor (N4 a) | M | U21, U23 |
| F26-U23 | Responsive: breakpoints, bottom tabs, drawer, tablet/phone shell | ui |  | `src/platform/responsive/layouts/PhoneLayout.jsx`, `src/platform/responsive/useBreakpoint.js`, `src/platform/chrome/Skeletons.jsx` | U21 | Container-query breakpoints; phone bottom tab bar; drawer swipe; safe-area; Playwright mobile project passes smoke | M | U22, U24 |
| F26-U25 | Error boundaries, telemetry, perf instrumentation, HUD | ui |  | `src/platform/telemetry/*`, `src/platform/perf/*`, `src/app/RootBoundary.jsx` | U09 | Boundaries per 9.13; scrub tests; INP/LoAF collectors; batches sent to mock; HUD in debug | M | U21 |
| F26-U26 | Backend: `GET /v1/me/navigation` | api |  | `internal/shell/handler_me_navigation.go nav_builder.go nav_items.go nav_etag.go` | 01 teams/authz, 03 settings | ETag/304; all item rules of 8.1; customer/guest nav; p95 < 40 ms; tenant isolation | M | U27, U28 |
| F26-U27 | Backend: `GET/PATCH /v1/me/prefs` | api |  | `internal/shell/handler_me_prefs_get.go handler_me_prefs_patch.go prefs_service.go prefs_validate.go prefs_repo.go shortcut_registry.go` | 03 user_prefs | Locks, inheritance sources, expected_version 409, normalise shell_layout, idempotency, outbox event | M | U26, U28 |
| F26-U28 | Backend: `POST /v1/telemetry/ui` | api |  | `internal/shell/handler_telemetry_ui.go telemetry_sink.go` | F3 metrics | Allow-list scrub, sampling, 202 always, size caps | S | U26, U27 |
| F26-U29 | Mock server, seed generator, dev harness | infra |  | `tools/mock-server/*` `dev/host-demo.html host-demo.js` `testdata/seed/*` | U13 wire (draft) | Control API of 9.18; 50k seed deterministic; SSE/poll; idempotency + expected_version + gate_failed scenarios; OpenAPI generic mock fallthrough | L | U10-U20 |
| F26-U30 | Playwright harness + shell/sync/perf/a11y suites | infra |  | `playwright.config.js`, `e2e/fixtures/*`, `e2e/tests/shell/*`, `e2e/tests/sync/*`, `perf/shell/*`, `perf/sync/*`, `e2e/a11y/*` | U02, U29 | Fixtures usable by feature sessions; the specs listed in section 11 green on chromium/firefox/webkit; perf suite enforces budgets | L | U31 |
| F26-U31 | Contract tests (Go + JS) for navigation/prefs/telemetry and filter-vector cross-run | infra |  | `internal/shell/contract_test.go` `src/platform/__tests__/contract.shell.test.js` `internal/views/filter/vectors_test.go` (stub, owned by F-views) | U26-U28, U16 | Responses validate against `contract/shell.yaml`; vectors run in both languages | M | U30 |
| F26-U32 | Developer docs: feature author guide and public API reference | docs |  | `docs/ui-dev/README.md platform-api.md feature-manifest.md sync-for-feature-authors.md testing-ui.md` (in `draqen-ui`) | U09, U15, U18 | A new feature can be scaffolded with `npm run new-feature <name>` (script) and passes lint/e2e smoke | M | after interfaces |
| F26-U33 | i18n launch-language set: locale normaliser, regional merge, term gender args | ui |  | `src/platform/i18n/locale-map.js`, `src/platform/i18n/regional-merge.js`, `src/platform/i18n/term-gender.js`, `src/platform/i18n/__tests__/launch-languages.test.js` | F26-U06 | `en_AU`/`es_MX`/`fr_CA` normalise to BCP-47; fallback table (es-AR->es, en-NZ->en-AU, es-419->es-MX, en-CA->en-GB, fr-BE->fr); variant overrides win per key, missing keys come from base; es/fr plural keys with `many` format 1, 2, 0, 1000000; `termGender_*` injected for es/fr rows; all eight languages load in the language picker | S | F26-U07 |
| F26-U34 | `RealtimeTransport` interface + `PollTransport` + realtime config and `useRealtime` (poll only) | ui |  | `src/platform/sync/realtime/{transport,poll-transport,backoff,visibility}.js`, `src/platform/sync/realtime/__tests__/poll-transport.test.js` `src/platform/sync/realtime/{config,useRealtime,index}.js` | U14 | batched single request for all poll scopes; ETag/`since` cursor; interval clamp 1..60 and `X-Poll-Interval` hint; jitter +-10%; backoff x2 to 60 s; hidden tab 60 s; offline pause + one catch-up; fake-timer tests; idle polls hit the cached head pointer `GET /v1/sync/head` (`last_sync_id` + ETag, F17-U37): a 304 is expected to cost no Lambda duration (unverified, F17 head pointer; N8 c); measure before adding long-poll; `RealtimeTransport` stays the single seam so `PushTransport` can be added without touching callers; config fetch and effective mode with `push_available=false` in the first release | L | U35 |
| F26-U37 | Realtime status chip + tooltip + sync diagnostics | ui |  | `src/platform/chrome/{RealtimeChip,realtimeStatus}.jsx`, `src/platform/chrome/__tests__/RealtimeChip.test.jsx`, `src/platform/chrome/realtime.i18n.json` | U34, U21 | chip `Live` / `Polling Ns` / `Offline` (+ fallback tone), tooltip text per state, polite live-region only for fallback/offline, follower tab shows leader status, axe clean, i18n keys | S | U36 |
| F26-U38 | Mock server poll simulation + Playwright realtime suites | infra |  | `tools/mock-realtime/realtime.js`, `e2e/tests/realtime/transport.spec.js` | U29, U34 | control API: set policy per scope, slow server (`X-Poll-Interval`), overload; specs: poll propagation targets, hidden tab 60 s, offline pause and catch-up, head-pointer 304; the push parts (blocked socket, kill switch, one connection per tab group) are in 10.1 | S | U37 |
| F26-U39 | Chunk-segment persistence: segment records, overlay, batched tombstones, compaction, generation swap, orphan GC, quota degrade (S7) | ui |  | `src/platform/sync/engine/segments.js`, `src/platform/sync/engine/segment-overlay.js`, `src/platform/sync/engine/compaction.js`, `src/platform/sync/engine/generation.js`, `src/platform/sync/engine/gc-orphans.js`, `src/platform/sync/engine/quota-degrade.js` | U10, U13 | One record per 1,000-row chunk (8.2.5); 100k bootstrap persists in <= 10 s under load and <= 3 s unloaded, IDB <= 40 MB; cold open 100k <= 1.5 s; overlay compacts at ~10%; generation swap atomic (queries never see mixed state, worker kill mid-resync leaves old data); `gcOrphans` leader-only and older generations only; `QuotaExceededError` at open or first write degrades to memory-only with a visible "offline writes not durable" warning; tombstone packet records purge rows and are not resurrected by older upserts; follower tabs write 0 entity records | L | U14, U16 |
| F26-U41 | Requested vs effective realtime in the client (router, chip, diagnostics) | ui |  | `src/platform/sync/realtime/effective.js`, `src/platform/chrome/{RealtimeReason.jsx,realtimeReason.js}`, `src/platform/sync/realtime/__tests__/effective.test.js` (U36 router and U37 chip import them) | U34, U37, F17-U41 (mock) | router uses `effective_mode` only; `push_available=false` in the first release and no socket or stream request is made (network log test); chip and sync diagnostics show requested vs effective mode and the reason text (`push_disabled_instance`, `plan`, `scope_poll`); default fixture is `Polling 5s`; i18n keys; axe clean | S | U38 |
| F26-U42 | `sanitize` module (Sanitizer API progressive enhancement, DOMPurify fallback) and render-site migration (modern web audit, design-system 6.14) | ui |  | `src/platform/sanitize/{index.js,allowlist.js,dompurify-lazy.js}`, `src/platform/sanitize/__tests__/{xss-corpus.test.js,parity.test.js}`, `eslint-rules/no-raw-html.js` | U02 | single export `sanitizeHtml(html, {profile})` returning a string/fragment; native `setHTML` when present, else lazy DOMPurify with the same allow-list (no scripts, event handlers, `javascript:`/`data:` URLs; links get `rel=noopener noreferrer`); XSS corpus (OWASP cheat-sheet set, mXSS, SVG, `<style>`, nested forms) passes identically on both paths in Chromium, Firefox, WebKit; lint bans `dangerouslySetInnerHTML`/`innerHTML` outside the module; Trusted Types report-only policy `draqen-sanitize`; DOMPurify chunk <= 8 KB gz lazy | M | U43, U44 |
| F26-U43 | Text-scale tokens: rem font and line-height tokens, stylelint rule | ui |  | `src/platform/textscale/typography.css`, `stylelint-rules/no-px-font-size.js`, `e2e/tests/textscale/text-scale.spec.js` | U02 | `--dq-text-*` and `--dq-font-scale` in rem; no `font-size: Npx` in component CSS (lint error); Playwright at 200 % text zoom and a 24 px root font: no clipped or overlapping text on shell, list, peek, dialog, toast; density sizes unchanged at the default root; anchor rule (N3 b): `.dq-root` takes its font-size from the reset and the `--dq-text-*` tokens are `em` relative to `.dq-root` declared on `.dq-root` only (immune to a host `html { font-size: 62.5% }`, still follows user text zoom); lint rule against nested `em`; three font steps 0.875 / 1 / 1.125 for `small|medium|large` (1.25 dropped, no schema change); `--dq-row-h` and `--dq-control-h` scale with `--dq-font-scale`; shadow-DOM harness test with a 62.5% host | M | U42, U44 |
| F26-U44 | IME-safe input kit: `useImeSafeEnter` and lint | ui |  | `src/platform/input/useImeSafeEnter.js`, `src/platform/input/__tests__/useImeSafeEnter.test.js`, `eslint-rules/ime-safe-enter.js` | U02 | hook ignores Enter while `isComposing` or `keyCode === 229`; `Mod+Enter` exempt; lint flags hand-rolled Enter submit in text inputs; composition test (synthetic `compositionstart`/`end`) passes on three engines | S | U42, U43 |
| F26-U45 | Reorder keyboard and announcement kit | ui |  | `src/platform/dnd/useReorderKeyboard.js`, `src/platform/dnd/moveItem.js`, `src/platform/dnd/__tests__/reorder-keyboard.test.js` | U02 | move up/down by keys or handle buttons, polite live-region message `Moved X to position n of m` (debounced about 500 ms), focus restored on the moved item, `moveBefore()` when present else `before()`/`append()`; used by SortableList, Board, TreeView, WidgetGrid, Timeline, Sidebar reorder; axe clean; the keyboard kit is library-independent and drives the own `primitives/dnd` engine (SL1, Nov 20: no library adopted) | M | U44 |
| F26-U46 | Native dialog and popover spike inside the shadow root | infra |  | `spikes/native-dialog/*`, `e2e/tests/native-dialog/native-dialog.spec.js` | U02 | native `<dialog>` + `showModal()` in the open shadow root: stacked dialogs, focus trap and restore, `closedby` with click-outside fallback, scroll lock, TipTap in dialog; Popover API top-layer vs Floating UI layer root; go/no-go note in the ADR-003 amendment; no production change until go | M | U42 |
| F26-U47 | Modern-web conformance tests (reduced motion, view transition fallback, text scale) | infra |  | `e2e/tests/modernweb/modern-web.spec.js` | U42-U45 | `data-motion=reduce` removes transitions in Drawer, Dialog, Toast, peek and view transitions; `startViewTransition` absent path works; Toast timers pause on hover and focus | S | U46 |
| F26-U48 | Crypto layer in the sync worker: key client, codec, locked state, key sharing, graceful re-key | ui | c | `src/platform/sync/crypto/{codec,aad,keyring,unlock,share,rekey,marker}.js`, `src/platform/sync/engine/encrypted-store.js` | U10, U20, U39, F17-U43 | AES-256-GCM envelope `{_enc,e,iv,ct}` with AAD of db, store, key and epoch for segments, overlay, `e_<Type>`, mutations, drafts, details, comments, query cache and the encrypted `meta` keys; plaintext fields exactly as `browser-database.md` 16.4; `meta[crypto]` marker with `key_check`; unlock `POST /v1/sync/storage-key` in parallel with shell and worker boot, key held in worker memory only and derived per generation (HKDF, non-extractable); `key-request` and key handoff to other tabs over `BroadcastChannel`; Locked state when offline or 429 (no reads, no wipe); wrong key or unknown epoch without `previous` wipes and re-bootstraps; graceful rotation re-encrypts in idle, resumable, mutations preserved; GCM failure takes the corruption path; crc32 skipped for encrypted segments; no key, token or plaintext canary in any store; telemetry `bdb_unlock_*`, `bdb_crypto_ms` (1 in 50), `bdb_rekey_total` | L | U49 |
| F26-U49 | Strict profile applier: policy watcher, plaintext to encrypted generation, caps, memory mode | ui | c | `src/platform/sync/strict/{profile,migrate,policy-watch,memory-mode,idle}.js`, `src/platform/sync/engine/persist-gate.js` | U48, U13, U20, F17-U44 | reads `me.settings.strict_data_rules` and manifest `policy.version` and reacts to the `config` frame; on: new encrypted generation `N+1`, mutations and drafts carried over re-encrypted, old plaintext database deleted after the swap, `blobs` and `draqen-user-thumbs-v1` removed, `persist()` never called, comment cache off, caps applied from the server values; off: queue flushed when online then wipe and normal bootstrap, offline devices wipe at next contact and report lost unsent changes once; `security.strict_local_storage=memory` forces `storage=memory` for the session (no IndexedDB, no Cache Storage, no unlock call); idle wipe default 12 h also in embedded mode; the policy is never inferred client-side | M | U50, U51 |
| F26-U50 | UI: Locked screen, strict banners, devices in Preferences | ui | c | `src/platform/chrome/{LockedScreen,StrictBanner}.jsx`, `src/platform/devices-ui/DevicesSection.jsx` (mounted by the Sessions section of U22), `src/platform/sync/crypto/i18n.en.js` (keys `sync.locked.*`, `prefs.devices.*`) | U48, U21, U22 | Locked screen states (offline with retry, rate limited with countdown, revoked, wrong key, unlocking) with the plain sentence that offline cold start is not available under strict data rules and that unsent changes are kept; non-blocking banner when strict data rules switched on (one-time resync) and when the queue is flushed before a wipe; Preferences > Sessions lists this and other browsers (label, last used) with Remove device (`DELETE /v1/sync/storage-key/{device_id}`); keyboard and axe 0 serious; pseudo-locale; works inside the shadow root | M | U49 |
| F26-U52 | Client-id to server-id map (D-07): `meta[idmap]`, re-key transaction, queue rewrite, crash replay | ui |  | `src/platform/sync/engine/{idmap,rekey}.js`, `src/platform/sync/engine/__tests__/idmap.test.js` | F26-U18, F04-U07, U10 | map persisted with the acked mutation in one transaction; re-key keeps list position and selection with no flicker (render count test); queued child mutations naming the temp id are rewritten; crash after send and before ack replays with the same `client_id` and rebuilds the map from the 200; generic 409 re-mints once; pair dropped when unreferenced and after 7 days; sign-out wipe clears it; fake server returns server ids different from client ids | M | U51 |
| F26-U51 | Encrypted-case test suite and benchmark harness | infra | c | `src/platform/sync/crypto/__tests__/*`, `e2e/strict-data-rules.spec.js`, `tools/engine-bench/crypto-bench.js`, `tools/mock-storage-key/server.js` (plugs into the U29 mock server as a route module) | U48, U49, U50, U29, U30 | Vitest with `fake-indexeddb` and Node `crypto.webcrypto` plus a fake key server covering `browser-database.md` section 19 cases 1-7 (round trip and canary scan, key loss, wrong key and tamper, graceful rotation with kill and resume, crypto-shred, offline relaunch with key handoff, policy transitions); Playwright on Chromium, Firefox and WebKit for the end-to-end cases and the canary scan of the real profile; `crypto-bench` measures hydrate, bootstrap persist, 500-row delta commit and re-key at 10k and 50k issues with and without encryption and writes the budgets back (S13 supplies the first numbers); CI job runs the suite in the enabled configuration | M | none |
| F26-U53 | UI: Help menu and help-link settings (host-configurable, hidden by default) | ui |  | `src/platform/menus/HelpMenu.jsx`, `src/platform/menus/help-links.js`, `src/platform/menus/__tests__/help-menu.test.js`, settings rows `help.docs_url`, `help.contact_url`, `help.community_url`, `help.status_url`, `help.changelog_url` (registry in `data-model/03`, embed `features.help` override) | U21, U07 | 2.3 of `ui/shell.md`: the top-bar help button opens the shortcut dialog when no link is set and a menu (Keyboard shortcuts, Download apps only when the host sets `features.downloadApp` or in standalone PWA mode, Docs, Contact us, Community, Status, What's new) when at least one is; each entry exists only when its URL is set (https only, opened with `rel=noopener noreferrer`, new tab); no link by default; a host `features.help` object overrides the workspace value; entries are not shown to customers unless the host sets `features.help.customers`; keyboard: menu roving, `Esc` returns focus; axe 0 serious; no vendor URL appears in any default | S | U54 |
| F26-U54 | UI: Workspace menu, user menu, `G S` and `O W` | ui |  | `src/platform/menus/{WorkspaceMenu,UserMenu,WorkspaceSwitcher}.jsx`, `src/platform/menus/__tests__/menus.test.js` (data rows `nav.settings` `G S` and `workspace.switch` `O W` go into `shortcuts.json`, owned by U07; command-menu entries Settings, Switch workspace, Log out) | U21, U07 | 2.3 of `ui/shell.md`: workspace menu (Settings `G S`, Invite and manage members shown with `admin.access`, Switch workspace `O W` only with 2 or more workspaces, Log out); user menu (Profile, Preferences, theme, language, Log out); Log out raises the host `draqen:sign-out` event and shows D-F26-5 (pending mutations) first; **no key binding for Log out** (Alt+Shift+letter is forbidden, 08 conflict check), command menu entry only; `G S` and `O W` pass the keymap conflict test and the layout fixtures; customer layout has no workspace menu; axe 0 serious | S | U53 |
| F26-U57 | Command menu context API: `registerContext({scope, targets, pill})` for issue and selection scopes, pill `n issues`, Actions entry from the bulk bar | ui | | `src/platform/command-context/{context.js,pill.jsx}` | F26-U08 | One mechanism for the focused issue and for the selection; actions group first on an issue page; pill removed on selection clear; permission filtering by registry `can()`; axe 0 serious | S | F08-U39 |
| F26-U58 | Preferences: Open in tools (coding tool URL templates) and the Open in submenu entries (after first release, batch 33, proposal) | ui | after | `src/features/preferences/open-in/{OpenInTools,templates}.js` | F26-U57, F26-U22 | `user_prefs.open_in_tools` list `{name, url_template}`; templates use `{key}`, `{branch}`, `{url}`; schemes limited to https and the registered `vscode`, `cursor`, `jetbrains`, `zed`; nothing opens without a click | S | |
| F26-U55 | UI: Agent personalization section in Preferences (after first release, proposal) | ui | after | `src/platform/prefs-ui/AgentSection.jsx`, i18n keys `prefs.agent.*` | F26-U22, F18-31 | One Preferences section "AI" with personal instructions for the agent (text, 2,000 characters) and a switch per AI feature the workspace enabled; hidden unless entitlement `ai` is on and the workspace enabled an AI feature; default off; stored in `user_prefs`; never sent to a provider without the workspace consent in F18-31 | S | none |

Critical path: F17-U31 (manifest) -> U13; U01 -> U09/U10 -> U11 -> U12 -> U13 -> U14 -> U15/U17 -> U18 -> U19/U20; shell/prefs/theme/i18n/keymap run in parallel to the engine. The first-release table is counted by `tools/work-units/build.py`; the deferred units and parts are in 10.1 (the build tool reads only the first table).


### 10.1 After first release: units and parts (decisions N1 C, N2, N10; not built in the first release, not counted by `tools/work-units/build.py`)

The transport interface (U34) stays so push can be added later without changing callers. Titles, key acceptance criteria and sizes are the original ones; `features/DECISIONS-ANSWERED.md` batch 12 lists what moved. The table is parsed by nothing, so these IDs carry no dependency edges until they move back into the table above.

| ID | Title | Why deferred | Depends on | Size |
|---|---|---|---|---|
| F26-U24 | PWA: SW, manifest hooks, install prompt, push registration (standalone). Files `src/platform/pwa/*`, `public/sw.js`. Acceptance: SW only in standalone; offline reload works; update toast; push subscribe/unsubscribe against mock; never active in embedded (test) | N2: standalone PWA and web push | U02, U20 | M |
| F26-U35 | `PushTransport` (SSE fetch-stream and WebSocket adapters). Files `src/platform/sync/realtime/{push-transport,sse,ws,frames}.js`. Acceptance: one connection for all push scopes; subscribe diffs; close codes `4403/4429/4503/4401` mapped to actions; 60 s silence reconnect; `deltaSoon()` only, same apply pipeline | N1 C, N2: push is optional infrastructure (ADR-012 Nov 19) | U14, F17-U32 (mock) | M |
| F26-U36 | `TransportRouter`, circuit breaker, mixed-mode routing. Files `src/platform/sync/realtime/{router,breaker}.js`, `.eslintrc.realtime.cjs`. Acceptance: mixed modes share one push connection and one poll request; fallback after 3 failures, half-open retries 15..240 s, 4403/4503 not failures; leader-only ownership; lint rule blocks transport imports in features; table tests per (mode x channel). Config fetch and `useRealtime` moved into U34 | N1 C, N2 | U34, U35, U20 | L |
| F26-U40 | Engine benchmark and conformance harness promoted from the S7 prototype. Files `tools/engine-bench/*`. Acceptance: seed generator 10k/50k/100k, 20-query naive-evaluator comparison, Playwright bench, CI budgets 50k < 10 ms and 100k < 30 ms per view | N1 C (recommendation drops it from the first release); U17 keeps its timing assertions | U15, U16 | M |
| F26-U03 (part) | iframe `postMessage` bridge `src/platform/host/iframe-bridge.js` and contract tests. The focus-trap question (`modal-open`/`modal-close` bridge messages with a host shim) is decided only if iframe mode ships (ADR-003) | N2 | U03 | S |
| F26-U13/U17/U20 (part) | Scope tiers T1-T5 for 1M-issue workspaces (8.8; the tier text and the 40-team example are below), size-aware inline engine ladder (only if a target host CSP blocks workers, N10 b) | N2, N10 | U13, U17 | M |
| Later (no unit) | Camera and voice input, realtime admin pages (F17-U39), F17-U32 and F17-U36 (WebSocket push fan-out and enforcement) | N2 | | |

**Scope tiers T1-T5 (after first release).** Server tiers for issues (client asks, server decides, deterministic): **T1** assigned to / created by / subscribed by me (all ages, cap 5000); **T2** pinned/favourites and recents (cap 500); **T3** open issues in active cycles and favourite projects; **T4** all other open issues, newest `updated_at` first; **T5** closed/cancelled updated within `scope_days`. Included tiers are cut at `max_issues`; `scope.teams[].complete_open` is true only if T3+T4 of that team were fully included; `complete_since` set only when T5 was fully included back to that instant. Tiers T1..T5 are included in order until `max_issues`. A 1M-issue workspace with 40 teams: a member of 3 teams loads <= 50 000 rows; a member of all teams loads T1-T3 and the newest of T4 up to the cap with `scope.truncated=true` -> `complete_open=false` for those teams, so unfiltered "All issues" lists and counts for them use server pagination with local overlay (8.5.6).

---
## 11. Test plan

**Unit (Vitest, jsdom + happy-dom, `fake-indexeddb`)**
- Filter evaluator: every comparator x type, nested relations (`assignee.email`, `state.type`), `every`/`none`, relative dates with injected `now` and DST boundaries, `custom_fields.<key>`, `or` nesting, unknown field -> unsupported; 80 vectors shared with Go.
- Planner: index choice, intersection order, stable sort with id tiebreak, priority rank (1,2,3,4,0), null ordering, group/sub-group counts; incremental live-query patches fuzzed against full re-evaluation (10 000 random changes, results equal).
- Coverage analysis: 20 cases (team in complete_open + open-only, `updated_at` lower bound vs `complete_since`, `or` with partial branch, personal filters, unsupported).
- Apply/tombstones: out-of-order and duplicate delta pages idempotent; restore after tombstone; `access_revoked` cascade by team; `_sid` guard.
- Mutation queue: persistence across reload (fake-indexeddb), overlay rebase on remote change to another field, coalescing, ordering, retry schedule with fake timers, 409 LWW retry, manual conflict block, gate_failed hand-off, idempotent resend after crash, undo inverse and stale-undo.
- Router, keymap (chords, layouts incl. Cyrillic via `code`, the `Mod+Shift+Space` leader via `code === 'Space'` and the layout fixture table `docs/tools/keymap-layouts/layout-test.mjs` (AZERTY, QWERTZ, Nordic, Spanish, Italian, Dvorak, Colemak; synthetic, real OS unverified), mac Mod, scope stack, conflict detection), i18n (ICU plural for ru/ar/pl, terminology tokens, fallback chain), `resolveSidebar` (30 fixtures), theme precedence.
- Schema snapshot check; IDB upgrade tests (add store, drop store, VersionError).

**Contract (OpenAPI conformance)** `contract/shell.yaml` validated against mock and real server for `me/navigation` (200/304), `me/prefs` (GET, PATCH 200/409/422), `telemetry/ui` (202/400/429); generated SDK compiles; sync expectations (2.3) validated against F17's contract in CI when present (diff job).

**Integration (Playwright against mock server)** minimum specs:
1. `boot.spec`: cold start with empty IDB (skeleton -> usable < 2 s with 50k seed); warm start (no skeleton, first paint < 150 ms).
2. `host-bridge.spec`: attribute/property/event API; token expiry -> 401 -> refresh once; second 401 -> `draqen:auth-error`; `route` echo guard; `draqen:navigate` fullPath with base-path; fullscreen toggle inside transformed ancestor; two instances.
3. `shadow-isolation.spec`: hostile host CSS (`* {all:initial !important}`, global `button{display:none}`) does not affect UI; our CSS does not leak; fonts load; portals inside shadow root; focus trap; `Mod+K` works only with focus inside.
4. `sync-delta.spec`: push invalidation (open issue, inbox; push clauses are after first release, 10.1) -> delta < 1 s; list change by another user arrives by poll within interval + 1 s; push drop -> push channels poll at 2 s then push resumes; hidden tab 60 s cadence; effective mode `poll` polls inbox; resume with `Last-Event-ID`; `410` -> re-bootstrap keeping pending mutation; scope change -> rescope.
5. `mutations.spec`: optimistic edit visible next frame; server 500s retry then fail state; `409` LWW; manual conflict dialog; gate_failed hand-off; offline edit -> reload -> online flush; idempotent resend after killing page during send (mock counts one application); undo.
6. `multitab.spec`: two pages: one poll loop (one push connection after first release, 10.1), delta broadcast, leader close -> failover, mutation from follower sent once.
7. `wipe.spec`: sign-out, membership removal, user switch -> DB deleted and Cache Storage cleared.
8. `quota.spec`: CDP storage override to tiny quota -> degraded mode banner, UI works.
9. `partial-scope.spec`: 250k-row mock with `max_issues=50000`: complete vs partial queries, scroll past local prefix without visual reorder, counts via server.
10. `shell.spec`: sidebar reorder/hide/pin persists and syncs to second tab; locked items; reset; workspace switcher rules; customer layout; keyboard nav of sidebar; `G I` chords.
11. `prefs.spec`: every preference applies instantly and persists; locked shown as managed; rebinding conflict.
12. `pwa.spec` (after first release, 10.1; standalone only): SW registered, offline reload, update toast; embedded never registers SW; push mock.
13. `responsive.spec`: phone/tablet/desktop projects, bottom tabs, drawer, container-based breakpoints inside a 500 px wide host column.

**Security.** Tenant isolation: DB name includes workspace and user; switching users in one tab never exposes other user's data (e2e); no token in IDB/Cache Storage (scan test); `access_revoked` purge verified including `query_cache` and `issue_details`; telemetry payload scrub test (no titles/emails; fuzz with sentinel strings); XSS: branding token injection attempt (`url(javascript:...)`) rejected client-side; open-redirect check on `draqen:external-link` (only http/https); host cannot read engine data except `getDiagnostics()` (no content); `postMessage` bridge origin allow-list; CSP: works with `worker-src blob:` allowed and goes to server-only mode when not.

**Performance (budgets enforced in CI, chromium, 4x CPU throttle, mock latency 50 ms):**
| Scenario | Budget |
|---|---|
| Entry + core + worker JS gz (first load) | <= 180 KB hard, <= 160 KB target; slices in design-system 7.5 |
| Warm boot to interactive shell | <= 150 ms to first paint, <= 400 ms to interactive list |
| Local filter change on 10k rows | <= 50 ms to updated list (p95), worker eval <= 15 ms |
| Local filter change on 50k rows | <= 100 ms (p95) |
| Status/assignee change visible | <= 1 frame (16 ms) local overlay; server ack handled < 300 ms p95 on mock |
| Scroll 10k-row list | >= 58 fps, 0 long tasks > 50 ms (feature suites; engine adds none) |
| Open command menu | <= 50 ms |
| Route change (prefetched) | <= 100 ms perceived, INP < 100 ms |
| Bootstrap 50k issues (mock, 50 Mbps) | usable (p0+p1) <= 2 s; complete <= 20 s; main-thread long tasks > 50 ms: 0 during bootstrap. S7: measured 50k 0.9 s / 100k 2.0 s (segments, local mock, 0 long tasks); **budget 100k <= 10 s (segments), first usable list <= 2 s** |
| Delta apply 500-change page | <= 30 ms worker, <= 1 render pass main; IndexedDB commit p95 <= 150 ms **at normal load only** (S7: 26-67 ms at load < 80, 232 ms at 100k under load 126; asynchronous, never blocks queries; cap the commit unit at 250 changes under pressure) |
| IDB hydrate 50k rows | <= 1.5 s (progressive: shell usable at 300 ms) |
| Memory 50k issues | engine heap <= 120 MB (measured 14.9 MB; 100k 28.5 MB, CI ceiling <= 60 MB at 100k); Redux entities <= 15 MB |
| Cold open 100k issues (hydrate from IDB) | <= 1.5 s (measured 0.83 s; 50k 0.46 s; S7 H4) |

**Accessibility.** axe-core zero serious/critical on shell, preferences, command menu, conflict dialog, pending panel in light/dark/high-contrast; keyboard-only walkthrough (tab order, roving tabindex, focus return); screen-reader labels asserted by role/name locators; reduced-motion run asserts no transitions.

**i18n pseudo-locale.** `en-XA` and `ar-XB` smoke: no truncation of sidebar/top bar/prefs (visual diff within tolerance), RTL mirroring of sidebar/top bar/toasts, ICU plural in a ru run, `check-i18n` passes.

**Migration.** IDB upgrade tests (SCHEMA_VERSION n-1 -> n using committed fixtures of old DBs), server `schema_version` mismatch forcing wipe, `user_prefs` PATCH against old rows with NULLs (Go integration, Floci/docker Postgres).

---
## 12. Observability
- **Client metrics (reported through telemetry, aggregated server side by `ui_vital{name,route_id}`):** `boot_ms`, `meta_hydrate_ms`, `bootstrap_p0_ms`, `bootstrap_p1_ms`, `bootstrap_full_ms`, `inp_ms` (p75/p98), `long_tasks_per_min`, `loaf_ms`, `route_ms{route_id}`, `query_eval_ms{partial}`, `mutation_local_ms`, `mutation_ack_ms`, `mutation_failed_total{code}`, `conflicts_total{kind}`, `queue_depth`, `sync_expired_total`, `rebootstrap_total{reason}`, `sse_reconnects_total`, `poll_mode_seconds`, `quota_degraded_total`, `worker_restarts_total`, `evictions_total`, `i18n_missing_total`.
- **Client error events:** `error{code, route_id, request_id, fatal}` with breadcrumbs (counts only).
- **Server (internal/shell):** log fields `ws, user, route, etag_hit, nav_items, atoms_loaded_ms, request_id`; metrics `shell_nav_ms` histogram, `shell_nav_304_total`, `shell_prefs_patch_total{result}`, `shell_prefs_conflict_total`, `shell_telemetry_events_total{kind}`, `shell_telemetry_dropped_total`; traces: spans `shell.BuildNavigation`, `shell.PatchPrefs`.
- **Alarms:** `nav p95 > 100 ms` 15 min; UI `inp p98 > 200 ms` for 30 min (sampled); `rebootstrap_total` rate spike (> 5% of sessions/hour) = change_log retention or schema bug; `mutation_failed_total{code=internal}` > 2% of mutations; `worker_restarts_total` per session > 1 for > 1% of sessions.
- **Dashboards:** "UI vitals" (INP, long tasks, route times by route id, boot funnel), "Sync health" (bootstrap times, expired syncs, queue depth, conflicts, push vs poll share, propagation by kind), "Shell API" (nav/prefs latency and 304 ratio).
- Client logging: `debug` attribute prints structured logs; production console silent except `console.error` for fatal errors.

---
## 13. Rollout
- Entitlement/flags: none for the shell (core). Settings: `sync.scope_days`, `sync.max_issues`, `sync.offline_enabled`, `ui.telemetry_sample_rate`, `ui.session_idle_wipe_hours` (R-F26-1). Client kill switches via `me.settings`: `sync.engine = 'local' | 'server_only'` (default `local`; `server_only` turns off local indexes and uses `serverQuery` for lists: emergency fallback), `ui.sw_enabled` (standalone SW kill: when false, the SW unregisters itself on next load).
- Order of work: contract (`contract/shell.yaml`, sync expectations agreed with F17) -> backend U26-U28 and mock U29 -> U01-U09 skeleton (interfaces frozen) -> engine and shell in parallel -> feature units start against the published `@draqen/platform` stubs with mock data.
- Backfills: none. Client-side data migration only through `SCHEMA_VERSION` (8.2.2).
- Deploy: bundle is immutable and hashed; entry file short-cache (60 s) behind CDN; `/v1/version` returns `ui_min_version`; a client older than `ui_min_version` shows the update toast and, after 5 minutes idle or next navigation, reloads. additive schema changes migrate in place; breaking changes wipe and re-bootstrap with client jitter (U13, N18 c).
- Host dashboard changes: lazy `import()` for authorised users, exclude our chunk from the host precache (ADR-003), pass `tokenProvider`, forward `route`/`draqen:navigate`, optional `draqen:unread` to its header badge.
- Docs to update on ship: ADR-003/012 (status Accepted, link to F26), `ui/shell.md` status, `08-keyboard-shortcuts.md` (reference to `shortcuts.json` source of truth), `13-ui-pages-inventory.md`, `18-parallel-build-plan.md` (F4 UI kit maps to U01-U25), SDK docs for the element API.

---
## 14. DECISIONS-NEEDED
| ID | Question | Options | Recommended default (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F26-1 | Sync wire shape (delta carries data inline vs ids only) | (a) data inline for in-scope entities, `remove` with reason; (b) ids only + refetch by id | (a) as in 2.3 | (b) multiplies requests; changing later only touches `wire.js` and F17 handlers |
| D-F26-2 | IndexedDB access library | (a) tiny `idb` wrapper inside the worker; (b) Dexie | **(a) RESOLVED (S7 H12 and S5): raw `idb` 2.3 KB vs Dexie 33.4 KB gz, bulk write equal; Dexie adds 29 KB to the first load** | Dexie would break the 180 KB allocation |
| D-F26-3 | Router | (a) own ~4 KB router; (b) `react-router` memory/data router (~20 KB) | (a) **confirmed by S5: custom router 0.7 KB gz, react-router +11.8 KB, TanStack +24.5 KB** | If edge cases (nested layouts, blockers) pile up, swap to (b) behind the same `navigate/Link/useRoute` API |
| D-F26-4 | i18n runtime | (a) `intl-messageformat` + precompiled AST (~8 KB); (b) own mini-ICU; (c) `@lingui` | (a) | Bundle +8 KB; swapping is local to `i18n/runtime.js` |
| D-F26-5 | Pending mutations at sign-out/wipe | (a) wipe unconditionally (embedded), confirm dialog in standalone; (b) export to file; (c) block sign-out | (c) per N5 b: block sign-out and membership removal behind the "N unsynced changes" prompt; forced host sign-out loss accepted (RULE-24) | Possible loss of unsent offline edits on host-driven sign-out |
| D-F26-6 | Client-supplied ids on create | (a) UUIDv7 client ids accepted by API; (b) server ids + `client_id` token and id map | (b) server ids + `client_id` token and id map (D-07, 8.4a, U52) | (a) lets a client mint ids the server must trust and complicates id collision handling |
| D-F26-7 | Worker vs main thread | (a) worker, inline up to 5 000 rows; (b) always worker | (b) (N10 c) | server-only mode on worker failure |
| D-F26-8 | Fullscreen implementation | (a) fixed overlay + Popover top layer; (b) Fullscreen API on host element; (c) fixed only | (a) | (c) breaks inside transformed ancestors; (b) forces OS-level fullscreen UX |
| D-F26-9 | Default sync scope numbers | desktop 50 000 issues (100 000 allowed) / 90 days / 120 MB (S7); mobile 15 000 / 30 days / 120 MB | as listed | Too high: low-end devices slow; too low: more server round trips. Tunable by settings without release |
| D-F26-10 | Styling strategy | (a) CSS Modules + tokens; (b) Tailwind compiled to one sheet; (c) plain CSS per component + tokens | **(c) superseded by design-system D-ds-13** (owner of CSS strategy) | Shadow DOM already isolates; fewer build transforms; stylelint enforces tokens |
| D-F26-11 | LWW notice on 409 auto-retry | (a) quiet toast with Undo; (b) silent; (c) always dialog | (a) | (b) hides overwrites; (c) too intrusive |
| D-F26-12 | Offline writes in embedded mode | (a) allowed (IDB queue) but no SW; (b) only standalone | (a) | Host-managed sessions may expire while offline; queue blocks in `blocked_auth` until token available |
| D-F26-13 | Realtime transport model (the owner's answer logged as D-F26-1 in `DECISIONS-ANSWERED.md` Batch 1; this doc's own D-F26-1 is the wire shape) | (a) SSE for everything; (b) poll only; (c) hybrid | **ANSWERED Nov 17: (c) hybrid**: push for the open issue, inbox and active comment thread; everything else polls within seconds (5 s visible); 8.6, F17 RULE-42/43, ADR-012 item 7 | WS/SSE push availability differs per deployment: client reads `me.realtime` and degrades to polling with no UI change |

---
## 15. Definition of done
- [ ] `contract/shell.yaml` merged; JS SDK regenerated; sync expectations (2.3) agreed with F17 and diff job in CI.
- [ ] `<draqen-app>` API (attributes, properties, methods, events) implemented, documented in `docs/ui-dev/platform-api.md`, and covered by `host-bridge.spec`.
- [ ] Engine: bootstrap, delta (poll), tombstones, mutation queue, conflicts, offline, multi-tab, quota, wipe all pass their specs; no engine API used outside `@draqen/platform`.
- [ ] Filter vectors green in JS and Go; planner/coverage benchmarks meet budgets.
- [ ] Shell, preferences, command menu, keymap, theming, i18n delivered per sections 9.5-9.10 with all i18n keys present in `en` and pseudo-locales passing.
- [ ] PWA and push: after first release (10.1); embedded never registers an SW (test).
- [ ] Size budget (`size-limit`) and perf budgets enforced in CI; chunk report uploaded.
- [ ] Accessibility suite (axe + keyboard) green; focus never lost on list patches.
- [ ] Backend: three endpoints with unit, contract, integration (tenant isolation, locks, 409/422) tests; metrics and alarms registered.
- [ ] Mock server and Playwright fixtures published so feature sessions can build UI without the real API.
- [ ] Decisions D-F26-1..13 reviewed; settings keys (R-F26-1) and API requests (R-F26-2/3/4/5) accepted by owners.
- [ ] Docs updated (section 13), `features/README.md` index lists F26.


## 16. Browser database (reference)
Section 8.2, 8.7 and 8.8 are refined by [`../browser-database.md`](../browser-database.md) (explorer: `../browser-db/index.html`, diagrams: `../diagrams/A13-browser-database.md`). The 11 conflicts with that document were **resolved by the owner on Nov 20 (ADR-012 plus the S7 patch wins; where the ADR is silent the browser-database value applies)** and the text above was aligned: C-1 `sync.max_issues` 1000..100000, `instance_max` 100000 (was 200000); C-2 wipe clears `draqen-user-*` caches and keeps the shell cache (RULE-24); C-3 sign-out always wipes, no `sync.wipe_on_logout` knob (ADR item 10); C-4 `comment_cache` store, switchable by `sync.cache_comments`; C-5 quota ladder 70/85/95% and LRU steps extend RULE-22/23; C-6 `blobs` 200 MB outside the 120 MB soft cap; C-7 8.3 adapter example has no persisted indexes (S7 patch); C-8 DB name carries `:g<N>` (RULE-1); C-9 draft kinds and their server mirroring; C-10 `kv` recents are a local write buffer next to synced `RecentItem`; C-11 followers write 0 entity records, mutation forwarding verified by `multitab.spec`. Table: `../browser-database.md` section 20.2.

**Strict data rules (appended Nov 20, batch 14, D-BDB-8).** Encryption at rest is **off by default**; the workspace policy `security.strict_data_rules` (Enterprise or add-on, default off) forces the strict profile, including AES-GCM over the browser database with a server-issued per-device key held in memory (RULE-51). Design and the honest list of what stays readable: [`../browser-database.md`](../browser-database.md) section 16; key flow diagram: [`../diagrams/A13-browser-database.md`](../diagrams/A13-browser-database.md) section 8; server side and API: F17 8.9a; table: `data-model/06` section 32. New units F26-U48..U51 (crypto layer, strict profile applier, Locked screen and devices UI, encrypted-case tests); the existing 8.2 stores, RULE-1 names and the wipe rules are unchanged except as RULE-51 states. Performance of the enabled case is **estimated, not measured** (spike S13, brief only).


## Round 3 alignment (batch 20)

Applied from R3B-L1, R3B-S4, R3B-C1 and the F30 amendments (`features/F17-notifications-realtime.md`):
- **Sync client (F26-U13 and the cursor-owning unit), one acceptance line:** the inbox cursor is per user (`inbox_seq`, opaque `since` token); the workspace cursor stays for shared data only; clients never do arithmetic on a cursor.
- Frames are wake-only (R3B-S4): the client calls `/v1/sync` to learn what changed; `GET /v1/sync/head` is not served to customers and guests.
- `SyncTombstone.reason`: `deleted` and `access_revoked` only (`out_of_scope` removed); `tiered` is a pending F30 amendment.
- F26-U48 to U51 (strict data rules) are tagged slice `c`, sequenced after the first release (R3B-C1); the units stay in the table and are not counted by `tools/work-units/build.py`.
- Nothing else is needed beyond `sync_id` being nullable on `issues` (DEC-4).

### Batch 27 note (Nov 24 2026): synced metadata registry
Add `ProjectStatus` (tiny, workspace-level), `Initiative`, `InitiativeRelation` and `InitiativeProject` (only when `planning.initiatives_enabled`; internal members only; the hierarchy table of `data-model/04` 5.15 and the project-link table 5.16, Dec 3 2026; an `InitiativeProject` row is delivered only for projects the viewer can read) to the synced metadata entities; providers are F10-U35/U36 and U-F10-38 (`ui/data-access.md`). `InitiativeUpdate` is on demand, like `ProjectUpdate`.
