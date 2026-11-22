# Browser database: the local-first store of the Draqen UI

Status: proposed for owner review; the 11 conflicts with F26/ADR-012 were resolved Nov 20 in favour of ADR-012 (section 20.2) (design refinement of F26 8.2, 8.7, 8.8 and ADR-012 items 9-10). Numbers marked **measured** come from spike S7 (Chromium only, loaded machine). Everything else is an estimate or a proposal and is labelled **estimate**, **proposal** or **UNVERIFIED**. Where this document differs from F26 or ADR-012 the difference is listed in section 20 and nothing in F26 was silently changed. **Nov 20 (batch 14): D-BDB-8 resolved**: no encryption by default; the workspace policy `security.strict_data_rules` (default off, Enterprise or add-on) switches encryption at rest on and forces the strict profile (section 16). Everything about the strict profile is a design proposal; nothing is built or measured.

Related: [A13 diagrams](diagrams/A13-browser-database.md) (eight Mermaid diagram groups, the last one the encryption key flow, and a size budget table), [interactive explorer with size calculator and eviction simulator](browser-db/index.html), source of all tables below: [`browser-db/spec.json`](browser-db/spec.json) built by `python3 docs/browser-db/build.py`.

> **Which database is this?** Draqen has three things that are easy to confuse. (1) The **server Postgres** (361 tables, documented in [`db/README.md`](db/README.md), explorer `db/explorer/index.html`). (2) The **mock UI demo store** (`draqen-mock-ui`, seed data and `usePersistentState`, only to click through the design; not the real design). (3) **This document: the real browser-side database**, one IndexedDB per user and workspace, used by the sync engine of `draqen-ui` (F26). Only (3) ships to users' browsers.

## 1. Purpose

The browser database makes the UI instant and offline-tolerant. It holds a scoped, permission-filtered copy of the data the signed-in user may see, plus the user's unsent work. The in-memory engine in a Web Worker answers lists, filters and search without the network (S7: cold open 100k issues 0.83 s, widest local query p95 13.8 ms). IndexedDB is the durable copy used to start fast and to survive reloads, offline periods and crashes.

Layers (diagram 1 in A13): React components, Redux Toolkit entity slices (visible windows only), sync client facade, sync worker (columnar engine, in-memory indexes, query engine, mutation queue, quota manager), IndexedDB stores, API. Components never open IndexedDB or call `fetch` (F26 section 1 rule 1).

Principles:
1. **The server decides what leaves.** Permissions, customer visibility, security levels and hidden statuses are applied before the bytes are sent (ADR-012 item 5). The client never filters sensitive data, so nothing sensitive is ever in this database.
2. **The cache is disposable, the outbox is not.** Entity data can always be rebuilt by a bootstrap. Mutations and drafts are the only data that exist nowhere else and are protected from eviction.
3. **Never break the UI because storage failed.** Every write path catches `QuotaExceededError`; the worst case is memory-only mode with a banner.
4. **One owner.** One leader tab writes entities; the whole set is wiped as a unit.

## 2. What is NOT stored locally

| Never stored (any store, Cache Storage, localStorage, service worker cache) | Why / where it lives instead |
|---|---|
| Access and refresh tokens, API keys, OAuth client secrets, webhook secrets, integration credentials, passwords, MFA and passkey material, session ids | The host `tokenProvider` hands out a token; it is held in memory until `exp - 60 s` (F26 RULE-7). F26 security tests scan IndexedDB and Cache Storage for tokens. |
| Anything the user cannot see: items above their security level, hidden statuses, other teams' private data, internal notes when the viewer is a customer member, customers for non-staff, audit log, billing and admin configuration | Filtered **in SQL on the server** before sending (F17, ADR-012 item 5, S1). Admin screens use server-driven RTK Query (memory only). |
| Code content from reviews: file contents, diffs, threads, AI guide text | F29 9.7: in-memory LRU only, cleared on route leave, sign-out and after 5 minutes hidden. The service worker bypasses those endpoints. **Decision (binding): code diffs are not stored, not even as thumbnails.** Only PR metadata (`ReviewPr`: number, title, state, review state) is cached. |
| Attachment files, except (a) files the user chose while offline and that wait for upload (`blobs`), and (b) thumbnails of images the user viewed (`draqen-user-thumbs-v1`, 50 MB LRU) | The S3 object store. |
| Search index over comments and attachments, reports, analytics results, exports | Server query fallback (`POST /v1/issues/query`, search). Only result ids may sit in `query_cache`. |
| Other users' presence, IP addresses, device fingerprints, abuse signals | Server only. |
| The device key or any key derived from it (strict data rules) | Worker memory only (and a non-extractable `CryptoKey` handed to other tabs of the same browser over `BroadcastChannel`). Never in IndexedDB, Cache Storage, `localStorage`, `sessionStorage`, cookies or the service worker; the key scan in the F26 security tests covers it. Section 16. |
| Data of workspaces or users other than the current pair | One database per `(workspace, user)`; see section 3 and 14. |

## 3. Naming, isolation, generations

| Database | Name | Purpose |
|---|---|---|
| Main | `draqen:<workspaceId>:<userId>:g<N>` | The active generation. A new generation (`N+1`) is written on every full re-bootstrap (410, schema change, rescope) and swapped atomically. F26 RULE-1 names the base `draqen:<workspace_id>:<user_id>`; the `:g<N>` suffix comes from F26 8.2.5 (C-8). |
| Registry | `draqen:<workspaceId>:<userId>:registry` | One store `generation` with `{active, pending}`. Flipping `active` is the atomic swap. |
| Device index | `draqen:_index` | Proposal D-BDB-12: lists the DB names of this browser (`workspace_id`, `user_id`, `last_active_at`, `bytes_est`) so wipe, idle wipe and account switch can enumerate databases even where `indexedDB.databases()` is unavailable (UNVERIFIED which browsers lack it). Contains ids only, no names or content. |

Isolation rules (F26 RULE-1, RULE-4, design-system rule 5): the module never touches host `localStorage`, `sessionStorage`, cookies or host IndexedDB names; all persisted client data lives in the databases above and in `draqen-user-*` caches; two `<draqen-app>` elements with the same workspace and user behave like two tabs (shared leader), different workspaces use different databases. IndexedDB is origin-scoped, so in **embedded mode the quota and eviction behaviour are shared with the host application** (section 11).

## 4. Versioning and migrations

- IndexedDB version = `SCHEMA_VERSION` (integer constant in `src/platform/sync/schema-version.js`). Each entity adapter has a `shapeVersion`; every row carries `_v`.
- `onupgradeneeded(old, new)` runs `migrations[v]` (pure functions over the upgrade transaction) for each version in `(old, new]`. If a migration is missing or a store's `_v` changed incompatibly, that store is dropped and `meta.bootstrap_state = 'stale:<Type>'` re-fetches just that type. Budget: upgrade < 2 s; anything heavier is a re-fetch (F26 8.2.2).
- An older bundle opening a newer database throws `VersionError`: delete the database and bootstrap fresh (salvaging drafts and mutations first, section 13).
- CI: `npm run schema:snapshot` writes `schema.snapshot.json` (stores, indexes, adapter shape hashes); CI fails if it differs from the committed file without a `SCHEMA_VERSION` bump (F26 8.2.3). Upgrade tests use committed fixtures of version n-1 databases.
- Server side: `GET /v1/version` `schema_version` mismatch forces a wipe and re-bootstrap (RULE-15). Registry database has its own tiny version that never changes shape.
- **Persisted secondary indexes are not part of the schema** (S7: four persisted indexes cost +20% write time and +90% size; nothing queries them). The F26 8.3 adapter example that marks `team_id`, `status_id`, `assignee_id`, `updated_at` as `persist: true` is stale (C-7).

## 5. Stores and key layout

<!-- GEN:counts -->
**37 IndexedDB object stores** in 3 databases (13 core stores below plus 24 metadata stores `e_<Type>`) and **2 Cache Storage caches**.
<!-- /GEN:counts -->

Group by purpose: control (registry, device index, meta), entities (issue segments, overlay, tombstones, 24 metadata types), caches (details, comments, query results, thumbnails, shell), outbox (mutations, blobs, drafts), UI state (`kv`). Total: **37 IndexedDB object stores in 3 databases** (1 registry, 1 device index, 35 in the main database) and **2 Cache Storage caches**.

### 5.1 Core stores

<!-- GEN:stores -->
| Store | DB / area | Key | Indexes | Holds |
|---|---|---|---|---|
| `generation` | registry | `'active'` | none | Pointer to the active generation and the pending one during a resync. |
| `devices` | index | `dbName (string)` | `user_id`, `last_active_at` | Which DBs exist on this browser, for wipe, account switch and idle wipe. |
| `meta` | main | `key (string)` | none | Sync cursor and scope, bootstrap state, schema version, segment manifest, cached /v1/me with the permissions snapshot, navigation allow-list, prefs, theme cache, LRU access map. |
| `e_Issue_seg` | main | `chunk index (integer)` | none | One record per 1,000 list-weight issue rows (bootstrap chunk). No persisted secondary indexes: the worker loads everything and builds indexes in memory. |
| `e_Issue (overlay)` | main | `id` | none | Per-row overlay of delta changes written after the segments (row wins over the segment). Compacted into new segments when it exceeds about 10% of the rows, idle, leader only. |
| `tombstones` | main | `seq (autoincrement, one record per delta packet)` | `at` | Deleted and access_revoked ids so an older upsert cannot resurrect a row. In-memory set rebuilt at hydrate. |
| `issue_details` | main | `id` | `accessed_at` | Detail-weight data of recently opened issues: description JSON, relations, long custom fields, attachment metadata (name, size, mime, id; not the file). |
| `comment_cache` | main | `issueId` | `accessed_at` | Last up to 100 comments of the 300 most recently opened issues so a reopened issue paints with comments offline. Proposal: F26 keeps Comment on-demand without a persisted cache. |
| `mutations` | main | `seq (autoincrement)` | `state`, `entity [type,entityId]`, `group` | Outbox: every optimistic mutation is written here (strict durability) before the request is sent. Same queue is offline write support. |
| `blobs` | main | `id` | `mutation_id` | Attachments chosen while offline, waiting for upload (presign, PUT, complete). |
| `drafts` | main | `id` | `kind`, `updated_at` | Unsent work: issue-create drafts, comment composer drafts per (issue, visibility), lock-mode document drafts (autosave buffer, <= 256 KB per server draft). |
| `query_cache` | main | `key (hash of filter+order)` | `at` | Server-fallback and search results (ids and cursor only, never row data): lets a repeated server query paint instantly. |
| `kv` | main | `key (string)` | none | UI local state: recents write buffer (50), last-used team and type, sidebar width, per-view scroll, command-menu history, collapsed groups. |
| `draqen-user-thumbs-v1` | Cache Storage | `request URL (signed URL stripped to attachment id + size)` | none | Thumbnails and avatars of attachments the user actually viewed. No review, diff or source content ever. |
| `draqen-shell-<build>` | Cache Storage | `request URL` | none | Service worker app shell precache (hashed JS/CSS, fonts, en catalogue). Not user data. |
<!-- /GEN:stores -->

### 5.2 Keys inside `meta`

`meta` is one store keyed by string. The sync cursor, the permissions snapshot, the navigation allow-list and the LRU map are keys of it, not stores:

<!-- GEN:metakeys -->
| Key in `meta` | Content | Example |
|---|---|---|
| `meta[sync_cursor]` | The truth for delta resume: written in the same transaction as each applied delta page (RULE-13). | `{"last_sync_id":48211930,"scope":{"teams":["t1","t2"],"days":90,"member_type":"staff"},"scope_id":"h:9c1f2e","bootstrap_state":"done"}` |
| `meta[idmap]` | Client-id to server-id map for rows created offline or optimistically (D-07): the client sends client_id, the server generates the primary key; the map re-keys the optimistic row on ack and rewrites queued mutations that name the temporary id. Entries are dropped once no queued mutation or open route names the client id (and always after 7 days). | `{"v":1,"pairs":{"0192fa10-1111-7000-8a01":"0192fa10-9c42-7000-b3de"},"updated_at":"2026-11-20T10:21:04Z"}` |
| `meta[crypto]` | Plaintext marker present only in an encrypted database (strict data rules). Tells the client the DB is locked until a key arrives, which epoch and device id to ask for, and carries key_check, an AES-GCM encryption of a constant used to detect a wrong key before any record is read. No key material. | `{"v":1,"epoch":3,"device_id":"0192f200-7a3c","alg":"A256GCM","kdf":"HKDF-SHA256","key_check":{"iv":"b64","ct":"b64"},"policy_version":7}` |
| `meta[me]` | Effective permission atoms and settings for UI hints (useCan). A hint only: the server enforces. Refetched at boot; older than 24 h is revalidated before use and offline use is read-only for admin atoms. | `{"user":{"id":"0192a4c1","name":"Priya N","member_type":"staff"},"permissions":["issue.read","issue.update","comment.create"],"settings":{"sync.max_is` |
| `meta[navigation]` | Route allow-list and sidebar tree (teams, projects, favorites layout) for instant shell paint. | `{"etag":"W/\"22ac\"","routes":["inbox","my-issues","team/ENG/active"],"sidebar":[{"type":"team","id":"t1","children":["active","backlog"]}]}` |
| `meta[lru]` | Last-opened times for eviction ordering. Written lazily every 30 s and on pagehide. | `{"Issue":{"0192b001":1763626364,"0192b002":1763620011}}` |
<!-- /GEN:metakeys -->

### 5.3 Metadata entity stores (`e_<Type>`)

Tier `full` (always complete), per-row records keyed by `id`, no persisted secondary indexes. They are small (F26: under 20k rows, at most 8 MB in total). `Issue` is the only **windowed** type and is stored as segments; `Comment`, `Attachment`, `Worklog`, `Document`, `KbArticle`, `Rule`, `Webhook`, `Job` are on-demand and never bulk synced (`Comment` has the optional `comment_cache`). `ReviewPr` is registered by F29 (metadata only, up to 1,000 PRs). Features add stores only by registering an adapter and bumping `SCHEMA_VERSION`.

<!-- GEN:entity_types -->
| Store | Key | Grows with | Bytes per unit (estimate) | Example (shortened) |
|---|---|---|---|---|
| `e_Team` | `id` | teams | 700 | `{"id":"t1","key":"ENG","name":"Engineering","_sid":480001}` |
| `e_Member` | `id` | members | 480 | `{"id":"0192a4c1","name":"Priya N","email":"priya@example.com","avatar_id":"av1","type":"staff"}` |
| `e_Group` | `id` | fixed | 10000 | `{"id":"g1","name":"Support leads","member_count":8}` |
| `e_Status` | `id` | teams | 1840 | `{"id":"s3","team_id":"t1","name":"In Progress","category":"started","position":2}` |
| `e_Workflow` | `id` | teams | 1600 | `{"id":"w1","team_id":"t1","transitions":[["s2","s3"]]}` |
| `e_IssueType` | `id` | teams | 600 | `{"id":"it1","name":"Bug","icon":"bug"}` |
| `e_Label` | `id` | teams | 3400 | `{"id":"l1","team_id":null,"name":"regression","color":"#dc2626"}` |
| `e_Component` | `id` | teams | 1200 | `{"id":"c1","team_id":"t1","name":"Board"}` |
| `e_Project` | `id` | projects | 900 | `{"id":"p1","name":"Launch","status":"active","lead_id":"0192a4c1"}` |
| `e_Milestone` | `id` | projects | 1040 | `{"id":"m1","project_id":"p1","name":"Beta","target_date":"2026-12-15"}` |
| `e_Cycle` | `id` | teams | 4480 | `{"id":"cy1","team_id":"t1","number":14,"starts_at":"2026-11-16","ends_at":"2026-11-29"}` |
| `e_Release` | `id` | teams | 900 | `{"id":"r1","name":"2026.12","state":"planned"}` |
| `e_View` | `id` | teams | 4800 | `{"id":"v1","name":"My open bugs","filter":{"and":[]},"owner_id":"0192a4c1"}` |
| `e_Dashboard` | `id` | teams | 800 | `{"id":"d1","name":"Sprint health"}` |
| `e_Favorite` | `id` | fixed | 20000 | `{"id":"f1","target_type":"Project","target_id":"p1","sort_key":"a0"}` |
| `e_RecentItem` | `id` | fixed | 18000 | `{"id":"ri1","target_type":"Issue","target_id":"0192b001","at":"2026-11-20T08:10:00Z"}` |
| `e_CustomFieldDef` | `id` | fixed | 20000 | `{"id":"cf1","name":"Customer impact","type":"number"}` |
| `e_FieldConfig` | `id` | teams | 2500 | `{"id":"fc1","team_id":"t1","required":["priority"],"hidden":[]}` |
| `e_Terminology` | `id` | fixed | 6000 | `{"id":"term","issue":"Ticket"}` |
| `e_Branding` | `id` | fixed | 3000 | `{"id":"brand","app_name":"Acme Tracker","accent":"#2563eb"}` |
| `e_Setting` | `key` | fixed | 8000 | `{"key":"sync.max_issues","value":50000,"locked":false}` |
| `e_Prefs` | `id` | fixed | 4000 | `{"id":"me","theme":"system","density":"compact","version":12}` |
| `e_Notification` | `id` | fixed | 120000 | `{"id":"n1","type":"mention","issue_id":"0192b001","read":false,"excerpt":"..."}` |
| `e_ReviewPr` | `id` | fixed | 500000 | `{"id":"pr1","number":482,"title":"Fix board drag","state":"open","review_state":"none","no_diff":true}` |
<!-- /GEN:entity_types -->

### 5.4 Segment, overlay, compaction (S7 patch)

- **Segments:** one record per 1,000-row bootstrap chunk (`e_Issue_seg`, key = chunk index). Hydrate reads all segments (read 0.4-0.8 s plus apply 0.22 s at 100k), then the overlay and tombstones. **measured:** bootstrap 100k 2.0 s as segments versus 24.7 s as per-row records (threshold 30 s).
- **Overlay:** deltas after the bootstrap are per-row records in `e_Issue`; a row there wins over the segment.
- **Compaction:** when overlay rows exceed about 10% of the segment rows, in idle time and in the leader only, rewrite overlay and segments into new segment records and clear the overlay in one transaction.
- **Tombstones:** one record per delta packet; the in-memory id set is rebuilt at hydrate; an older upsert (`sync_id <= tombstone sid`) never resurrects a row (RULE-14).
- **Write discipline (F26 8.2.4):** one transaction per delta page together with `meta.last_sync_id` (RULE-13); `durability: 'relaxed'` for entity stores, `'strict'` for `mutations`; access times (LRU) written lazily every 30 s and on `pagehide`. Delta commit is asynchronous and never blocks queries; cap a commit unit at 250 changes under pressure (S7: IndexedDB commit p50/p95 79/232 ms at 100k under load, 26-67 ms at normal load).

## 6. Record shapes (examples)

The examples are what is stored. Rows are list-weight (no description, no comments); detail data is fetched on open (RULE-20). `_sid` is the per-entity watermark, `_v` the row shape version.

<!-- GEN:examples -->
**`generation`**
```json
{
  "active": 7,
  "pending": null,
  "created_at": "2026-11-20T08:12:44Z",
  "schema": 1
}
```
**`devices`**
```json
{
  "dbName": "draqen:0192f1e8:0192a4c1",
  "workspace_id": "0192f1e8",
  "user_id": "0192a4c1",
  "last_active_at": "2026-11-20T08:12:44Z",
  "bytes_est": 31457280
}
```
**`meta`**
```json
{
  "schema": 1,
  "last_sync_id": 48211930,
  "scope_id": "h:9c1f2e",
  "bootstrap_state": "done",
  "segments": {
    "Issue": [
      {
        "chunk": 0,
        "count": 1000,
        "last_sid": 48200112,
        "bytes": 181004,
        "crc32": "a91c03fe"
      }
    ]
  },
  "epochs": {
    "Issue": 3
  },
  "device_id": "0192f200-7a3c",
  "last_active_at": "2026-11-20T08:12:44Z"
}
```
**`e_Issue_seg`**
```json
{
  "chunk": 12,
  "count": 1000,
  "last_sid": 48200112,
  "rows": [
    {
      "id": "0192b001",
      "identifier": "ENG-1042",
      "team_id": "t1",
      "status_id": "s3",
      "assignee_id": "0192a4c1",
      "priority": 2,
      "title": "Board drag drops card in wrong column",
      "updated_at": "2026-11-19T14:02:11Z",
      "version": 7,
      "_sid": 48199801
    }
  ]
}
```
**`e_Issue (overlay)`**
```json
{
  "id": "0192b001",
  "status_id": "s4",
  "version": 8,
  "updated_at": "2026-11-20T08:11:02Z",
  "_sid": 48211001,
  "_v": 1
}
```
**`tombstones`**
```json
{
  "seq": 311,
  "sid": 48210001,
  "reason": "access_revoked",
  "at": "2026-11-20T07:58:00Z",
  "ids": [
    [
      "Issue",
      "0192b777"
    ],
    [
      "Comment",
      "0192c010"
    ]
  ]
}
```
**`issue_details`**
```json
{
  "id": "0192b001",
  "description": {
    "type": "doc",
    "content": []
  },
  "relations": [
    {
      "type": "blocks",
      "issue_id": "0192b0aa"
    }
  ],
  "attachments": [
    {
      "id": "att1",
      "name": "trace.png",
      "size": 48211,
      "mime": "image/png"
    }
  ],
  "accessed_at": 1763626364,
  "_sid": 48199801
}
```
**`comment_cache`**
```json
{
  "issueId": "0192b001",
  "comments": [
    {
      "id": "0192c010",
      "author_id": "0192a4c1",
      "visibility": "public",
      "body": {
        "type": "doc",
        "content": []
      },
      "created_at": "2026-11-19T10:00:00Z",
      "version": 1
    }
  ],
  "last_sid": 48199801,
  "accessed_at": 1763626364
}
```
**`mutations`**
```json
{
  "seq": 88,
  "id": "0192f9a0-7e21-7000-9a1b",
  "type": "Issue",
  "entityId": "0192b001",
  "op": "update",
  "patch": {
    "status_id": "s4"
  },
  "base": {
    "status_id": "s3"
  },
  "baseVersion": 7,
  "state": "queued",
  "attempts": 0,
  "nextAt": 0,
  "createdAt": 1763626364000,
  "origin": "ui"
}
```
**`blobs`**
```json
{
  "id": "0192fa01",
  "mutation_id": "0192f9a0-7e21",
  "name": "screenshot.png",
  "mime": "image/png",
  "size": 482113,
  "blob": "<Blob>",
  "presign": null
}
```
**`drafts`**
```json
{
  "id": "comment:0192b001:public",
  "kind": "comment",
  "issue_id": "0192b001",
  "visibility": "public",
  "doc": {
    "type": "doc",
    "content": []
  },
  "updated_at": 1763626364000,
  "base_version": 7
}
```
**`query_cache`**
```json
{
  "key": "q:7f21ab",
  "ids": [
    "0192b001",
    "0192b002"
  ],
  "cursor": "eyJvIjoxMDB9",
  "fetched_at": 1763626364000,
  "total": 412
}
```
**`kv`**
```json
{
  "key": "recents",
  "value": [
    {
      "type": "Issue",
      "id": "0192b001",
      "at": 1763626364000
    }
  ]
}
```
<!-- /GEN:examples -->

Tiering of rows is a server decision (F26 2.3): **T1** assigned to, created by or subscribed by me (all ages, cap 5,000); **T2** favourites and recents (cap 500); **T3** open issues in active cycles and favourite projects; **T4** all other open issues, newest first; **T5** closed or cancelled within `scope_days`. Tiers are included in order until `max_issues`.

## 7. What lives in memory only

Indexes are never persisted: the worker loads everything and builds them, so IndexedDB holds data and the worker holds derived structures.

<!-- GEN:memory_only -->
| Structure | Size at default workload | Notes |
|---|---|---|
| Columnar entity engine (worker) | 13.8 MB | Typed arrays, interned ids, packed sort orders, Map<int,Set> hash indexes. Measured 28.5 MB at 100k. Rebuilt from IDB at hydrate (0.83 s at 100k). |
| Search token index (worker) | 0 B | Planned in F26 8.5.2; S7 scanned lower-cased titles without a token index. +60 B/row is an UNVERIFIED estimate; off by default in the calculator. |
| Overflow cache (server rows outside scope) | 3.1 MB | 5,000 rows LRU, never persisted except query_cache ids. |
| Redux windows (main thread) | 1.9 MB | Only the visible window plus overscan and metadata; budget 15 MB. All rows in Redux cost +65 MB at 100k. |
| Live queries, sorted id arrays | 977 KB | Per open view; coalesced patches. |
| Queue mirror, undo stack, overlays | 293 KB | Mirrors the mutations store; undo stack is memory-only. |
| Access token, session key (if encryption on) | 4 KB | Never written to any storage. Re-requested from the host tokenProvider after reload. |
| Review diffs, threads, AI guide text | 0 B | F29 9.7: in-memory LRU only, cleared on route leave, sign-out and after 5 min hidden. Never in IndexedDB, Cache Storage or the sync store. |
<!-- /GEN:memory_only -->

In-memory indexes built in the worker (F26 8.5.2): hash indexes `Map<value, Set<id>>` (team, status, assignee, project, cycle, parent, label), ordered indexes (sorted arrays with binary search), token index for search (prefix tokens, planned). IndexedDB indexes exist only where the stores need lookups of their own: `mutations` (`state`, `entity`, `group`), `blobs` (`mutation_id`), `drafts` (`kind`, `updated_at`), `issue_details` and `comment_cache` (`accessed_at`), `tombstones` (`at`), `query_cache` (`at`), device index (`user_id`, `last_active_at`).

## 8. Size model

**measured (S7, 100k rows, Chromium):** 183 B/row on disk as segments (18.3 MB), 380-480 B/row as per-row records (38-48 MB, 73 MB with 4 indexes), 290 B/row worker heap (4.0 MB at 10k, 14.9 MB at 50k, 28.5 MB at 100k), 112 B/row gzip on the wire (11.2 MB at 100k). Object-per-row heap would add +23.7 MB; all rows in Redux adds +65 MB page heap and 16-20 long tasks, so entities stay in the worker. **estimate:** all other stores (the per-unit bytes are in `spec.json`; the explorer's size calculator lets you change workload and quota).

Units: MB in the tables below means MiB (1,048,576 B); S7 reports decimal MB, so its 18.3 MB at 100k shows as 17.5 MiB here. Default workload for the tables below: 12 teams, 300 members, 40 projects, 500 detail records, 300 issues with 8 cached comments, 5% overlay, 20 queued mutations, 15 drafts, 2 document drafts, 10 MB thumbnails, 200 removals per day.

<!-- GEN:size_default -->
| Store | Disk | Heap |
|---|---|---|
| `draqen-user-thumbs-v1` | 10.0 MB | 0 B |
| `e_Issue_seg` | 8.7 MB | 13.8 MB |
| `draqen-shell-<build>` | 2.1 MB | 0 B |
| `issue_details` | 1.6 MB | 2.5 MB |
| `comment_cache` | 1.5 MB | 2.7 MB |
| `e_Issue (overlay)` | 1.0 MB | 0 B |
| `query_cache` | 840 KB | 0 B |
| `e_ReviewPr` | 488 KB | 1.0 MB |
| `tombstones` | 308 KB | 410 KB |
| `drafts` | 275 KB | 275 KB |
| `meta` | 225 KB | 469 KB |
| `e_Member` | 141 KB | 309 KB |
| all other stores | 660 KB | 1.3 MB |
| memory-only structures | - | 20.1 MB |
| **Total (50,000 issues, 12 teams, 300 members)** | **27.8 MB** | **42.9 MB** |
<!-- /GEN:size_default -->

Projection by number of issues (disk and heap of everything under the default workload; the segment column and the heap of the engine are measured, the rest is estimate; 1k is derived, not measured):

<!-- GEN:projections -->
| Issues | Segment records (disk, measured 183 B/row) | All stores, default workload (disk) | Engine heap (worker, measured 290 B/row) | Heap incl. metadata and caches | Bootstrap wire (gzip) | Chunks |
|---|---|---|---|---|---|---|
| 1,000 | 179 KB | 18.2 MB | 283 KB | 15.8 MB | 109 KB | 1 |
| 2,000 | 357 KB | 18.4 MB | 566 KB | 16.3 MB | 219 KB | 2 |
| 10,000 | 1.7 MB | 20.0 MB | 2.8 MB | 20.8 MB | 1.1 MB | 10 |
| 30,000 | 5.2 MB | 23.9 MB | 8.3 MB | 31.8 MB | 3.2 MB | 30 |
| 50,000 | 8.7 MB | 27.8 MB | 13.8 MB | 42.9 MB | 5.3 MB | 50 |
| 100,000 | 17.5 MB | 37.5 MB | 27.7 MB | 70.6 MB | 10.7 MB | 100 |
<!-- /GEN:projections -->

**Archived stubs and search (D-F30-3, Nov 20).** Archived stubs, `issue_external_ids` and `issue_archive_search` are not part of any sync scope, bootstrap, delta or IndexedDB store; local search and the quick-open index never contain them. Searching with "Include archived" calls the server (`GET /v1/search?include_archived=true`), which matches title, Draqen key and source ids (Jira, Linear, GitHub and others); the result row opens the restored read-only issue by a server fetch. The local `issues` store keeps no external ids for archived issues. Local indexing of source ids for hot issues is not part of this change (open item for F26, no store change planned).

**Effect of archive tiering (F30, owner decision Nov 20, batch 13).** Issues closed longer than `archive.after_days` (default 365) are moved out of Postgres into archive storage and are excluded from the sync bootstrap, the delta feed and the local store; they appear only as server-fetched, read-only records. Sizing consequences, using the owner's numbers (median workspace about 2,000 issues; 90th percentile about 100,000 to 130,000 issues over 5 years, most of them archived):
- Median workspace: 2,000 issues, 0.35 MB of segment records, whole database about 18-19 MB of which 12 MB is thumbnails and shell cache (new 2,000 row below). Nothing to optimise.
- p90 workspace: the hot set is what is open or closed within the last year. **ASSUMPTION (not an owner number):** about 20,000 issues are created per year at 100,000 over 5 years, about 10,000 are open, so the hot set is roughly 30,000 issues (new 30,000 row below), not 100,000.
- The default local scope (`sync.scope_days` = 90) already excluded closed issues older than 90 days, so for most workspaces archiving changes the local store little; its job is to bound the server-side hot table (Neon storage, index sizes, S8 query plans) and to cap the local scope: `sync.scope_days` may not exceed `archive.after_days`, and an archived issue is never a local row (D-BDB-16).
- The 100,000 ceiling (`sync.max_issues`) keeps its role as a safety limit for workspaces that keep very many issues open; the archive does not touch open issues.

Reading the table: even at 100k issues the whole database is far below the 120 MB soft cap (about 38 MB including 10 MB of thumbnails and the 2 MB shell cache), so quota pressure comes from **other data in the origin** (embedded host app, large offline attachments, thumbnails) or from **small quotas**, not from issue rows. Memory: the engine at 100k is 28.5 MB against a 60 MB CI ceiling (F26 8.8), main-thread Redux at most 15 MB.

Per-store budgets (disk): entity and cache stores together 120 MB soft cap on desktop, 120 MB mobile, 25 MB customer (computed, see below); `blobs` 200 MB total (50 MB each) outside that cap; thumbnails 50 MB; `query_cache` 2 MB; `comment_cache` 300 issues x 100 comments (about 20 MB worst case at 650 B/comment, estimate); `issue_details` 500 entries (about 1.7 MB); `kv` 90 KB; `meta` about 230 KB with the 5,000-entry LRU map. Worst-case disk at all caps: 120 + 200 + 50 = 370 MB, still a small fraction of any realistic origin quota.

**Customer soft cap, computed (D-BDB-13, Nov 20 batch 14).** Inputs are the S7 per-issue numbers of this section (183 B/row as segments) and the size model of `browser-db/spec.json`. At 5,000 issues the segments take 0.87 MiB. All entity and cache stores of the default workload at 5,000 issues take 19.0 MiB on disk, of which 10.0 MiB thumbnails and 2.1 MiB shell cache sit outside the cap, so the standard profile uses **6.9 MiB** inside the cap. With `pii_mode = minimal` (no `issue_details`, no `comment_cache`, no customer entities, 50 members, 10 projects, 2 teams) the model gives **3.4 MiB**. The cap keeps three times the standard figure (generation swap holds old and new segments, compaction, eviction slack): 3 x 6.9 = 20.7 MiB, rounded up to **25 MB** (warn at 80% = 20 MB). It replaces the 40 MB that was sized for 2,000 issues. Status: computed, not measured on a device; the bootstrap wire size is 0.53 MiB gzip (112 B/row, 5,000 rows) in 10 chunks of 500 rows.

## 9. Limits

<!-- GEN:limits -->
| Limit | Desktop | Mobile | Customer member | Source |
|---|---|---|---|---|
| `max_issues` | 50,000 (ceiling 100,000) | 15,000 | 5,000 | ADR-012 item 9, S7 |
| `scope_days` | 90 | 30 | 365 | F26 8.8 |
| Own soft cap (entity and cache stores) | 120 MB, warn at 80% | 120 MB | 25 MB | F26 8.8 |
| Origin quota thresholds (`storage.estimate`) | 70 / 85 / 95 % | same | same | this doc |
| Bootstrap chunk | 1,000 rows, 4 parallel | 500 | 500 | F26 8.8, S7 |
| Overlay compaction | when overlay > 10% of rows | same | same | F26 8.2.5 |
| `issue_details` | 500 entries LRU | 200 | 100 | F26 8.2.1 |
| `comment_cache` | 300 issues x 100 comments | 100 issues | off | this doc |
| `blobs` | 50 MB each, 200 MB total | 25 / 50 MB | 10 / 25 MB | F26 8.2.1 |
| Thumbnails (Cache Storage) | 50 MB | 25 MB | off | this doc |
| `query_cache` | 200 entries, TTL 24 h | 100 | 50 | F26 8.2.1 |
| Overflow cache (memory) | 5,000 rows | 2,000 | 500 | F26 8.5.6 |
| Tombstone retention | 35 days | same | same | F26 RULE-17 |
| Pressure horizon for closed issues | 30 days (`sync.evict_closed_days`) | same | same | this doc |
| Reserved write headroom | 5 MB for mutations and drafts | same | same | this doc |
<!-- /GEN:limits -->

`sync.max_issues` default **50,000**, setting range 1,000 to **100,000** (ceiling measured in S7). Beyond the cap older and out-of-scope data is server-driven (search, `serverQuery`, deep links via `fetchEntity` into the memory-only overflow cache). A 1M-issue workspace loads at most `max_issues` rows for a member of many teams and sets `scope.truncated`, so unfiltered lists and counts use server pagination with a local overlay (F26 8.5.6, 8.8).

**Scope policy (what is bootstrapped):** teams the user belongs to; open issues; issues updated in the last `scope_days` (90); favourites and recents; always T1. Customer members: 5,000 issues (owner raised it from 2,000, D-BDB-13), own tickets, 365 days, `pii_mode = minimal`. Mobile: 15,000 issues, 30 days.

## 10. Eviction

Two independent triggers, the stricter wins: (1) **own accounting** against the soft cap (120 MB, warn at 80%, F26 8.8), (2) **origin quota** from `navigator.storage.estimate()` at **70 / 85 / 95%** (section 11). Eviction runs in the leader tab, in idle time, cutting by tier **while streaming** during bootstrap (S7 D7 found the prototype evicted only after loading everything).

**Never evicted** (F26 RULE-22 plus drafts):

<!-- GEN:never -->
- rows with a pending mutation
- rows referenced by a draft
- currently opened issues (peek, detail, board card in edit)
- T1: assigned to, created by or subscribed by me
- T2: favourites and recents
<!-- /GEN:never -->

**Ladder** (each step runs only if the previous steps did not reach the target; targets: 75% after an evict, 65% after a shrink):

<!-- GEN:ladder -->
| Step | Name | What goes | Starts at |
|---|---|---|---|
| 1 | Caches without data value | query_cache, thumbnails (Cache Storage), avatars | 70% quota or soft cap warn |
| 2 | Comment and detail caches | comment_cache (all), issue_details down to 100 entries | 85% quota |
| 3 | Closed issues older than N days | closed or cancelled and updated more than sync.evict_closed_days (30) ago, oldest first | 85% quota |
| 4 | Closed issues, least recently opened | remaining closed, LRU by accessed_at then updated_at | 85% quota, still above target |
| 5 | Open T4 issues, least recently opened | open issues of other teams outside tiers 1-3, LRU | 95% quota (scope shrink) |
| 6 | Open T3 issues, least recently opened | open issues in active cycles and favourite projects, LRU | 95% quota (scope shrink) |
| 7 | Server-only mode | stop entity writes; keep mutations and drafts; or memory-only on QuotaExceededError | 98% or QuotaExceededError |
<!-- /GEN:ladder -->

Policy detail:
- LRU key: `accessed_at` from the `meta.lru` map (written lazily), tie-break `updated_at`, then id. Opening an issue, favouriting it or editing it refreshes `accessed_at`.
- "Closed issues older than N days first": closed or cancelled and `updated_at` older than `sync.evict_closed_days` (30 under pressure; the bootstrap horizon `scope_days` stays 90). Relation: an evicted row is still reachable by id through the server fallback and is re-fetched into the overflow cache when opened.
- A row with a pending mutation or a draft target is skipped by every step, even in server-only mode.
- Shrinking the scope halves `max_issues` for the session (floor 5,000 desktop, 500 mobile) and sets `scope.complete_open=false` for affected teams, so lists use the server prefix (RULE-19). The user's configured `max_issues` is restored when usage returns below 65% at next boot.
- Evicted rows are removed from memory and IndexedDB (segment skip list immediately, physical rewrite at compaction).

## 11. Quota, persistence, browser behaviour

**Quota measurement.** `navigator.storage.estimate()` returns origin-wide `usage` and `quota` (it is an estimate, and browsers may pad cross-origin data; MDN, verified). It is read at boot, every 5 minutes, after each bootstrap and after any write error, in the worker (`navigator.storage` is available in workers; MDN). Own byte accounting per store is kept in `meta` as `sizes` (sum of written record sizes, corrected at compaction), because the estimate includes host data.

**Thresholds (proposal D-BDB-3):**

| Usage / quota | State | Action |
|---|---|---|
| < 70% | ok | none |
| 70-85% | trim | step 1 of the ladder (query cache, thumbnails), defer compaction |
| 85-95% | evict | steps 2-4, banner once ("Storage is getting full, older items were removed from this device") |
| >= 95% | shrink | steps 5-6, halve `max_issues`, stop caching comments and details |
| >= 98% or write fails | server-only | stop entity writes, keep mutations and drafts (5 MB reserved headroom) |
| `QuotaExceededError` on mutations or drafts | memory-only | session in memory, banner "offline edits are not durable" |

**`QuotaExceededError` degradation steps** (generalises RULE-23, which only had the memory-only step): (1) stop writing `comment_cache` and `issue_details`, clear `query_cache` and thumbnails; (2) evict by the ladder and retry the failed write once; (3) shrink scope; (4) server-only (no new entity persistence, reads served from memory); (5) memory-only (no IndexedDB writes at all, including the outbox). Every step is a banner state in `sync.storage.mode` (`persistent | degraded | memory`) and a telemetry event. Writes at DB open and first write are guarded too (S7 iteration 4: an uncaught error at open was the one real bug found). The next open retries persistence after clearing caches first (RULE-23).

**Persistence request.** `navigator.storage.persist()` is requested **in standalone mode only, after the first successful bootstrap** (F26 8.7, D-BDB-7); it is never requested while `security.strict_data_rules` is on (a persistent origin would keep encrypted data longer than the strict profile wants), and it is not requested in embedded mode, because the host owns the origin and Firefox shows a permission prompt (MDN, verified) while Chromium and Safari decide silently from interaction history. Granted persistent storage skips eviction under storage pressure (MDN, verified). Quota facts (MDN, verified): Chromium up to 60% of total disk per origin, Firefox best effort min(10% of disk, 10 GiB group limit), persistent up to 50% of disk; Safari browser apps up to about 60% of disk, embedded WebViews about 15%; older Safari prompts above 1 GiB.

**Browser eviction.** When the browser evicts an origin it deletes **all** of its data at once (MDN, verified), so a missing database at open is a normal case: bootstrap again. Under storage pressure the least recently used non-persistent origins go first.

**Safari 7-day rule.** With cross-site tracking prevention on, Safari deletes script-writable storage of an origin without user interaction for 7 days of browser use (MDN, verified); server-set cookies are exempt. Consequences: IndexedDB and Cache Storage can vanish, including **unsent mutations and drafts**. Mitigations: (a) a Home Screen web app is reported to be exempt (**UNVERIFIED** here, check the WebKit blog before relying on it); (b) in Safari, when the outbox is not empty for more than 24 hours show a non-blocking banner "These edits are only stored on this device" (D-BDB-14); (c) flush the queue as soon as the network returns; (d) embedded in a host that users use daily the rule rarely triggers.

**Private browsing.** Browsers may apply different quotas and delete data at the end of the session (MDN, verified); the exact behaviour per browser is **UNVERIFIED**. A boot probe opens a scratch database and writes 64 KB; on failure or with a clearly smaller quota the session starts in memory-only mode, no banner about storage but a one-line notice that this window will not keep data (`bdb_private_mode`).

## 12. Multi-tab coordination

(Diagram 5; F26 8.7, RULE-25/26; S7 H14 measured.) One **leader** per database holds the Web Lock `draqen:<db>:leader` (exclusive, never released until `pagehide`/unmount). The leader owns network sync, entity writes, compaction, eviction, tombstone purge and orphan-generation GC (older generations only). Followers receive `delta {from,to,changes}` over `BroadcastChannel draqen:<db>`, apply to memory only (measured: follower latency p50/p95 1.4/2.1 ms, 0 entity writes), write their own mutations and drafts to IndexedDB and ping the leader. Closing the leader promotes a follower (lock released on close or crash, target within 1 s). A follower that detects a gap in `from` reloads from IndexedDB (`meta.last_sync_id` is the truth). Without `navigator.locks` or `BroadcastChannel` every tab is standalone: own sync, queue sending guarded by `Idempotency-Key`, chattier but safe. Eviction decisions are broadcast (`evict {ids}`) so followers drop rows from memory too. **With encryption at rest (strict data rules, section 16)** every tab needs the key: the leader (or the first tab) performs the unlock, derives the non-extractable per-generation `CryptoKey` and answers `key-request` messages from other tabs of the same browser on a second channel `draqen:<db>:key` (a `CryptoKey` can be structured-cloned over `BroadcastChannel`; the raw key bytes are not sent). A new tab therefore opens an encrypted database **offline** as long as any tab of this browser is still alive. If no tab answers, the new tab does its own unlock (needs the network). A leader that closes does not lose the key for the followers (each holds its own copy); a promoted follower continues. A `locked` message from any tab (revoked, wrong key) locks all tabs. `navigator.locks` is not used for the key.

## 13. Corruption recovery, 410 resync, tombstones, revocation

**Corruption (proposal).** Detected by: open errors (`UnknownError`, `InvalidStateError`, `DataError`), `meta.schema` mismatch, segment manifest mismatch (record count, `last_sid`) at hydrate, per-segment `crc32` verified in idle time after hydrate (about 30 ms per 18 MB, **estimate**). Recovery: (1) try to **salvage** `drafts` and `mutations` by reading just those stores; (2) create generation `N+1`, bootstrap into it, copy the salvaged stores in, flip the registry, delete the old database; (3) if even that fails go memory-only; (4) emit `bdb_corruption_total{kind}` and a toast only when something was lost. A pure cache problem never blocks the app.

**410 `sync_expired`** (F26 RULE-15, S7 H15 measured): `since` older than change_log retention (30 d) or manifest `schema_version` or `scope_id` change with removed teams triggers a re-bootstrap into a new generation, atomic registry swap, old DB deleted. Queries during resync see only the old state (259-447 samples, never mixed). A worker killed mid-resync reopens the complete old data; a stale pending generation is destroyed before the next attempt. Pending mutations are preserved (RULE-15).

**Tombstones** (RULE-14, RULE-17): reasons `deleted`, `access_revoked`, `out_of_scope`. Applying one removes the row from memory, queries, overlay and segment skip list **and** from `issue_details`, `comment_cache`, `query_cache` ids and cached thumbnails of that entity; drafts for it are kept only if the user can still write (otherwise offered for copy, then removed). **measured:** 1,950 removals in 20 packets left 0 rows anywhere; an older upsert does not resurrect them. Retention 35 days (30 d change_log plus margin), purged in idle.

**Locked and wrong-key states (strict data rules).** An encrypted database without a key is not corrupt, it is **locked**: the app shows the Locked screen and reads nothing; unsent mutations and drafts stay on disk (encrypted) and are not wiped. A key that fails `meta[crypto].key_check`, or an epoch the server no longer has a previous key for, is the intended crypto-shred outcome: wipe the database and bootstrap a new generation (unsent mutations in it are lost, which is why a graceful rotation returns the previous key for 7 days, 16.7). A GCM tag failure on a single record is handled as corruption above. The segment `crc32` check is skipped for encrypted segments because the GCM tag already authenticates them.

**Access revocation.** `access_revoked` for a security level, team or customer removes exactly the affected rows; losing workspace membership (`403 not_a_member`, RULE-8) deletes the whole database and shows the "No access" state.

## 14. Sign-out, realm change, account switch, shared computers

- **Wipe** (`wipe(reason)`, RULE-24, diagram 6): close worker, delete **all** `draqen:*:<userId>` databases (registry, current and other generations), delete caches `draqen-user-*` (the `draqen-shell-*` cache has no user data and is kept, proposal C-2), remove the device index row, broadcast `signed-out` so other tabs wipe too, emit `draqen:signed-out`. Triggers: sign-out (user or host), realm or user change, membership removal, `SCHEMA_VERSION` downgrade, `ui.session_idle_wipe_hours` exceeded at next open (standalone).
- **Strict data rules and wipes:** the idle wipe default is 12 h (cap 72 h) and runs also in embedded mode (at the next open of `<draqen-app>`, own databases only); sign-out, device removal and member removal additionally revoke the server-side device key (`DELETE /v1/sync/storage-key/{device_id}` before the token is dropped, best effort; the server also revokes on `auth.session_revoked`), so a disk copy taken before the wipe stays unreadable. Turning the policy off shreds all device keys (16.7).
- **Pending mutations at wipe:** embedded = wipe unconditionally, standalone = confirm dialog with the number of unsent changes (F26 D-F26-5 default a). The loss is documented, not hidden.
- **Account switch isolation:** the database name contains the user id; a worker only opens its own pair. At boot with user B, databases of other users found in the device index are **deleted** (D-BDB-6), never read. Tested by an end-to-end test that switches users in one tab and scans for foreign ids.
- **Shared-computer mode:** `storage="memory"` host attribute, a "This is a shared computer" checkbox on the standalone sign-in page (D-BDB-15), and forced when `sync.offline_enabled` is false or `sync.pii_mode = none`. Memory mode means: no IndexedDB, no Cache Storage, no `persist()`, no device index row; the outbox is memory-only (a `beforeunload` guard warns "N unsent changes"); every reload bootstraps again (S7: 2 s at 100k excluding network). The kiosk case never leaves a trace on disk except the service worker shell cache.

## 15. Admin policy knobs

Existing keys come from F26 R-F26-1; **NEW** keys are proposals for the settings registry (`data-model/03`, 3.29), registered there on Nov 20 for the strict data rules (`security.strict_data_rules`, `security.strict_local_storage`, `security.strict_key_rotate_days`, `sync.at_rest_encryption`). Effective values arrive in `GET /v1/me` `me.settings` and in the bootstrap manifest.

<!-- GEN:settings -->
| Key | Type | Default | Scope | Effect | Source |
|---|---|---|---|---|---|
| `sync.offline_enabled` | bool | true | workspace, team override (NEW scope) | Off: no entity persistence for the scope (memory only). Server marks chunks persist:false in the bootstrap manifest (F17-U31 addition). | F26 R-F26-1 (workspace only today) |
| `sync.max_issues` | int | 50000 (1,000 to 100,000) | workspace; mobile 15,000; customer 5,000 | Rows kept in memory and on disk (open or recently updated issues, newest first, until the cap; F26 2.3). Strict data rules: capped at 20,000. | ADR-012 item 9 (F26 R-F26-1 aligned to 100,000 on Nov 20) |
| `sync.scope_days` | int | 90 (7 to 365) | workspace, lockable | Bootstrap horizon for closed and recently updated issues. Strict data rules: capped at 30. | F26 R-F26-1 |
| `sync.evict_closed_days` | int | 30 (7 to 365) | workspace | Pressure-time horizon: closed issues older than this go first at 85% quota. NEW. Strict data rules: capped at 14. | this doc |
| `sync.cache_comments` | bool | true | workspace | Off: comment_cache and issue_details bodies are not persisted. NEW. Strict data rules: forced off. | this doc |
| `sync.pii_mode` | enum | standard (customer members: minimal) | workspace | standard: as designed. minimal: no member email or phone, no customer entities, no description or comment bodies persisted (issue_details and comment_cache off). none: memory only. NEW. Strict data rules: customers and guests locked to minimal; staff unchanged (encryption protects what staff persist). | this doc |
| `sync.at_rest_encryption` | enum | off | workspace; forced to device_key while security.strict_data_rules is on | off \| device_key (was session_key in the proposal). device_key: segments, overlay, metadata entities, mutations, drafts, details, comments, query cache and cached me, navigation and prefs are AES-GCM encrypted with a key derived from a server-issued per-device key (HKDF), held in worker memory and obtained by an online unlock; see section 16. Read-only and shown as "Strict data rules" while the policy is on. | this doc, D-BDB-8 resolved Nov 20 (owner, batch 14) |
| `security.strict_data_rules` | bool | false | workspace only (no team override); needs entitlement strict_data_rules (Enterprise, or add-on) | On: the strict profile for the whole workspace (section 16.2): encryption at rest on, shorter local retention, no persist() request, no blobs or thumbnails cache, idle wipe on, customers minimal. Audited (strict_data_rules.enabled / .disabled). Turning it off crypto-shreds every device key. Writer: security_policy.manage. | owner decision Nov 20 (batch 14), D-BDB-8 |
| `security.strict_local_storage` | enum | encrypted | workspace; only read while strict_data_rules is on | encrypted: persistent encrypted store (default). memory: no IndexedDB, no Cache Storage, no keys issued, for shared devices (forces the storage=memory attribute for every member). | owner decision Nov 20 (batch 14) |
| `security.strict_key_rotate_days` | int | 90 (0 to 365, 0 = never) | workspace; only read while strict_data_rules is on | Age after which the server rotates a device key gracefully at the next unlock (previous key returned for 7 days so the client re-encrypts; nothing is lost). Crypto-shred rotation (admin remote wipe) ignores it. | this doc (D-BDB-17, owner-approved Nov 21) |
| `ui.session_idle_wipe_hours` | int | 0 (never) | workspace, standalone | Wipe all local data after this many hours without use, at next open. Strict data rules: 0 becomes 12, cap 72, also in embedded mode. | F26 RULE-50 |
| `storage (attribute)` | enum | persistent | host element | persistent \| memory. memory = shared-computer mode: no IndexedDB, no Cache Storage, no persist(). Strict data rules with security.strict_local_storage = memory: forced to memory for every member. | F26 9.2 `storage` |
| `archive.after_days` | int | 365 (90 to 1825) | workspace; needs `features.archive` | Issues closed longer than this are moved to archive storage (F30) and never enter the sync bootstrap or the local store. `sync.scope_days` is capped at this value. Archived stubs are server-only; opening one is a server fetch. | F30, owner decision Nov 20 (batch 13) |
| `archive.stub_search_fields` | json | facets on, excerpt off (N 200) | workspace; needs `features.archive` | Server-side only: which fields stay searchable for archived stubs (title, Draqen key and source ids are always on). No effect on the local store: archived stubs and their source ids are never synced, local search does not find archived issues, the server search does (F30 D-F30-3). | F30, owner decision Nov 20 (D-F30-3 resolved) |
<!-- /GEN:settings -->

**Strict data rules** are an overlay on these keys, not a second set: while `security.strict_data_rules` is on, the server resolver applies the caps and forced values of section 16.2 as the last step, the response says `source: strict_data_rules`, and the admin UI shows the rows read-only with that badge. The client never computes the profile itself.

Team override of `sync.offline_enabled` works through the **server**: the bootstrap manifest marks each section or team `persist: true|false` (extension of F17-U31). The worker writes only persistable chunks to IndexedDB and keeps the rest in memory. PII restriction `minimal` removes the fields listed in the field registry as `pii: true` from persisted rows (member email and phone, customer entities) and turns off `issue_details` and `comment_cache`.

## 16. Privacy and security

**What is sensitive.** Issue titles and descriptions, comments (can contain customer data), attachment names, member names and emails, drafts and queued mutation patches (can contain anything the user typed). Not secret material: no tokens or credentials are stored (section 2). The database is readable by any script on the same origin (the host app in embedded mode, an XSS) and by anyone with the user's OS profile.

**Controls that exist by design:** server-side filtering before data leaves; per-user databases; wipe on sign-out, membership loss and idle; no host storage keys; open shadow DOM is not a security boundary (ADR-003) so the host is trusted; `Cache-Control: no-store` on code endpoints; CSP and XSS hygiene per the security docs.

### 16.1 D-BDB-8 resolved: default stays unencrypted, strict policy turns encryption on

Owner decision, Nov 20 (batch 14). **Default: no encryption at rest.** The browser database relies on OS disk encryption plus the sign-out, idle and revocation wipes. **Option (c) becomes a workspace policy**: `security.strict_data_rules` (feature `strict_data_rules`, default **off**, plan gate **Enterprise or add-on**, see `16-editions-and-plans.md`). When an admin switches it on, the whole workspace (every member type) gets the **strict profile** (16.2), whose core is encryption at rest with a server-issued per-device key. Option (b) stays rejected.

| Option | How | Pros | Cons | Verdict |
|---|---|---|---|---|
| A. None | OS disk encryption plus wipe | Simple, fastest, offline cold start | A copy of the profile on disk shows titles and comments | **Default** |
| B. WebCrypto key never stored | non-extractable AES-GCM key in worker memory | Disk copy unreadable | After a reload the data is unreadable, so it equals memory mode | Rejected |
| C. Server-issued per-device key | `POST /v1/sync/storage-key` returns an HKDF-derived key; held in memory; AES-GCM per record | Disk copy unreadable without a live session; **crypto-shred by rotating the epoch**; remote wipe | One online unlock per page lifetime; no offline cold start; extra endpoint and lifecycle; no protection against same-origin script (the key is in memory) | **Strict profile** |
| D (rejected here) | Non-extractable `CryptoKey` stored in IndexedDB | Offline cold start works | The key sits next to the data in the profile, so a disk copy gets both; breaks crypto-shred | Rejected |

### 16.2 The strict profile (what `security.strict_data_rules` forces)

Effective values are computed by the server (overlay stage of the settings resolver, `data-model/03` 3.29.1 note 12) and delivered in `me.settings`, the bootstrap manifest and the `config` invalidation frame. The overlay is an upper bound or a forced value; an admin can still choose stricter, never looser. The numbers are **owner-approved Nov 21 (D-BDB-17 resolved)**.

| Item | Normal | Strict | Operator |
|---|---|---|---|
| Encryption at rest (`sync.at_rest_encryption`) | `off` | `device_key` | forced |
| `sync.scope_days` | 7..365, default 90 | at most **30** | cap |
| `sync.max_issues` | 1,000..100,000, default 50,000 | at most **20,000** | cap |
| `sync.evict_closed_days` | 7..365, default 30 | at most **14** | cap |
| `sync.cache_comments` (`comment_cache`) | on | **off** (comments are fetched on demand) | forced |
| `sync.pii_mode` | standard (customers minimal) | customers and guests locked to **minimal**; staff unchanged because what they persist is encrypted (D-BDB-17) | floor for customer member types |
| `ui.session_idle_wipe_hours` | 0 (never) | **12** when 0, at most **72**; also applied in embedded mode | default and cap |
| `storage.persist()` request | after first bootstrap, standalone | **never** | forced |
| Offline attachment `blobs` and thumbnails cache `draqen-user-thumbs-v1` | on | **off** (no blob or thumbnail ever persisted; attaching a file needs a connection) | forced |
| `storage` mode | persistent | persistent encrypted, or **memory** when `security.strict_local_storage = memory` (shared devices: no IndexedDB, no Cache Storage, no keys issued) | workspace choice |
| Device key rotation (`security.strict_key_rotate_days`) | n/a | 90 days graceful | default |
| Export and print restrictions | n/a | **flagged as future** (16.10); nothing is enforced at launch | not built |
| Audit | n/a | `strict_data_rules.enabled` / `.disabled` (security level), key events 16.7 | always |

Everything else (query engine, delta, multi-tab, eviction ladder, quota thresholds) behaves as in the other sections; the strict caps simply make the store smaller. With 20,000 issues, no comment cache and no thumbnails the size model gives **10.4 MB** on disk and **23.6 MB** of worker heap, against 27.8 MB and 42.9 MB for the default 50,000-issue workload (spec calculator, estimates; unencrypted figures, encryption adds about 1% to 2%).

**Turning it on** is a policy change on a device that already has plaintext data: the client treats it like a rescope. It writes a **new generation `N+1` encrypted**, carries over the unsent `mutations` and `drafts` (re-encrypted), swaps the registry pointer, deletes the old plaintext database and removes `blobs` and `draqen-user-thumbs-v1`. Nothing unsent is lost. **Turning it off** revokes every device key (16.7); online devices flush their queue first, then wipe the encrypted database and bootstrap a normal profile.

### 16.3 Key design

```
tenant_data_keys (generation G, KMS-wrapped workspace data key, F00-U48 tenantkms / Keybox)
   | HKDF-SHA256   ikm  = workspace data key G (unwrapped in memory by the server, never stored)
   |               salt = browser_store_keys.key_salt (32 random bytes, per device and epoch)
   |               info = "draqen/bdb/device-key/v1|<workspace_id>|<user_id>|<device_id>|<key_epoch>"
device key DK (32 bytes; returned over TLS by the unlock call; the server never stores it, the browser never persists it)
   | HKDF-SHA256 in the browser (WebCrypto deriveKey), info = "draqen/bdb/gen/v1|g<N>"
generation key GK_N (non-extractable AES-256-GCM CryptoKey, one per IndexedDB generation)
```

- **Why a per-generation key:** random 96-bit IVs are safe only for a limited number of encryptions per key (NIST SP 800-38D sets 2^32 invocations; **UNVERIFIED here, check before build**). A new generation (every full re-bootstrap) gets a fresh key, so no key sees more than a few million writes.
- **Rotation and shred state live in one row** per (workspace, user, device): `key_epoch`, `key_salt`, optional previous epoch and salt (`data-model/06` section 32, table `browser_store_keys`). Deriving needs the salt; **zeroing the salt is the crypto-shred** (the data key alone cannot recreate the device key). Retiring and shredding a workspace data generation (`tenant_data_keys`) shreds every device key derived from it.
- **The device id** is a random uuid the client creates once per browser profile and stores in `meta` and in the device index (`draqen:_index`); it is not a fingerprint and carries no information.
- **Cipher:** AES-256-GCM, 12-byte random IV per record, 16-byte tag. Per-record overhead 28 bytes plus the envelope fields (about 40 B). Segments are encrypted as one record per 1,000-row chunk, so the overhead is negligible there; per-row records (overlay, `e_<Type>`, `mutations`) pay 28-40 B each (about 8% of a 430 B overlay row, estimate).

### 16.4 What is encrypted and what stays readable (honest list)

| Store | Encrypted fields | Readable on disk (needed for keys, indexes, eviction and wipe) |
|---|---|---|
| `e_Issue_seg` | the whole segment record | chunk index, sizes |
| `e_Issue (overlay)` | the row | issue id, `_sid` |
| `e_<Type>` metadata (members, teams, labels, ...) | the row (member names and emails are inside) | primary key (id) |
| `tombstones` | none (ids and reasons only; no content) | id, reason, `at` |
| `issue_details`, `comment_cache` | the value (comment cache is off under strict) | issue id, `accessed_at` |
| `mutations` | patch, payload, idempotency key, base values | `seq`, `state`, `entity [type,entityId]`, `group` (so the queue can be ordered and retried without a key) |
| `drafts` | the draft body | id, `kind`, `updated_at` |
| `query_cache` | the value | key (a hash), `at` |
| `meta` | `me`, `navigation`, `prefs`, `theme_cache`, `lru` | `crypto` marker, `schema`, `sync_cursor` (last_sync_id, scope ids, state), `device_id` |
| `generation`, `devices` (registry, device index) | none | pointer, db names (workspace id, user id), `last_active_at`, `bytes_est` |
| `kv` | sidebar and view state only (no content) | encrypted as one value |

So an attacker with the disk copy still learns: that the user has a workspace store, the ids of the workspace and user, how many records and bytes, the entity ids of queued mutations and their types, and timestamps. They do not get titles, descriptions, comments, names, emails, drafts or mutation patches. AAD binds each record to its database, store, key and epoch, so records cannot be swapped between stores or users.

### 16.5 Record format and the `meta[crypto]` marker

```
{ "_enc": 1, "e": 3, "iv": <12 bytes>, "ct": <ArrayBuffer ciphertext || tag>, ...plain index fields }
AAD  = "draqen/bdb/v1|<dbName>|<store>|<primary key>|<epoch>"
meta[crypto] = { v:1, epoch:3, device_id, alg:"A256GCM", kdf:"HKDF-SHA256", key_check:{iv,ct}, policy_version }   // plaintext
key_check = AES-GCM(GK_N, plaintext = "draqen-ok", AAD = "...|meta|crypto|3")
```
The marker is plaintext on purpose: without it a locked database could not be told from a plaintext one. Removing the marker does not help an attacker (the records stay `_enc`) and a client that finds `_enc` records without a marker treats the database as corrupt. A plaintext database next to a strict policy is migrated (16.2).

### 16.6 Unlock, lock and offline relaunch (what really happens)

The key is held in worker memory. **A page reload, a browser restart or closing the last tab loses it.** That is the price of option C, and it is stated plainly:

| Situation | Behaviour |
|---|---|
| Tab stays open and the network drops | Everything works: the key is in memory; mutations queue (encrypted) and replay later. No time limit. |
| New tab opened while any other tab of this browser holds the key (offline or online) | The tab asks `draqen:<db>:key` and receives the non-extractable key; opens offline. |
| Reload or new session, **online** | One `POST /v1/sync/storage-key` before hydrate (about one round trip, **estimate** 100-300 ms; it runs in parallel with the shell and worker boot, so the added latency is `max(0, RTT - boot)` plus the decrypt cost, 16.9). |
| Reload, browser restart or last tab closed, then **offline** | **Locked screen**: the shell loads from the shell cache, the app says "Connect to unlock your offline data" and shows nothing from the database. Unsent mutations and drafts stay encrypted on disk and are sent after the unlock. **There is no offline cold start under strict data rules.** |
| Key lifetime | `ttl_s` 86,400 in the response; an open tab re-unlocks quietly when online after that, to learn about revocation; offline tabs continue. |
| Revocation while offline | Not noticed until the next contact (the server cannot reach the device); a key that was in memory keeps working until the tab ends. The disk copy is unreadable the moment the tab ends. |
| iOS and Safari tab discard | A discarded tab reloads like a restart: needs the network to unlock. |

Product text for the Locked screen: `sync.locked.*` keys (i18n). Admins see this limitation on the toggle page before they enable the policy.

### 16.7 Rotation, revoke, crypto-shred

| Event | What the server does | What the client does |
|---|---|---|
| First unlock of a device | inserts `browser_store_keys` (epoch 1, new salt, `status=active`), emits `browser_store_key.registered`; if the user already has 10 active devices, the least recently used one is revoked (`cap_evicted`) | creates the generation key, writes `meta[crypto]`, encrypts as it writes |
| Scheduled rotation (`security.strict_key_rotate_days`, default 90) | at the next unlock: epoch+1, new salt, previous epoch and salt kept 7 days (`prev_valid_until`), `browser_store_key.rotated` kind `graceful` | receives `previous`, re-encrypts all records to the new epoch in idle time (leader, resumable by epoch tag per record), then drops the previous key; nothing is lost |
| User signs out, removes a device (Preferences > Sessions), or the session is revoked | `DELETE /v1/sync/storage-key/{device_id}` or the `auth.session_revoked` consumer sets `status=revoked`, zeroes `key_salt` and `prev_key_salt`, `browser_store_key.revoked` | wipe as in section 14 |
| Admin remote wipe ("Rotate all device keys now", or one user) | rotation kind `shred`: salts zeroed, no previous key; keys reissued only at the next sign-in | online tabs lock at the next config frame (immediate), then wipe and re-bootstrap; offline devices wipe at next contact; unsent mutations in a shredded database are lost (the confirmation dialog says so) |
| Member removed or banned | all that user's keys revoked (`member_removed`, `banned`) | existing `403 not_a_member` wipe path |
| Policy turned off | all keys of the workspace revoked and salts zeroed in one statement, `strict_data_rules.disabled` with `keys_shredded` | online tabs flush the queue, wipe, bootstrap normally; offline devices lose unsent changes at next contact |
| Workspace deleted or its data key generation shredded | keys die with `tenant_data_keys` | n/a |

Rate limits and abuse controls: unlock 20 per user per hour (burst 10), 6 per device per minute, 60 per IP per minute (`rate_limit_buckets`); `429` with `Retry-After`; denials are sampled into `browser_store_key.denied`. Responses are `Cache-Control: no-store`; the key is never logged (the log scrubber has the field name `key`).

### 16.8 Where the server side lives

Owner of the endpoint, table access and policy resolver: **F17** (it already owns the sync API, the bootstrap manifest and the policy delivery path `me.settings` and the `config` frame; F01 only owns `user_sessions` and calls a hook). Table `browser_store_keys` is `data-model/06` section 32. API fragment: F17 section 8.9a. Client: the appended reference of F26. Units F17-U42..U45, F26-U48..U51. Events: `catalogs/addenda/F17-events.md` (6 events). Atoms: none new (`security_policy.manage` writes, `security_policy.read` reads). Entitlement and add-on: `strict_data_rules` (`16-editions-and-plans.md`).

### 16.9 Performance cost (estimate, measurement needed)

Inputs: S7 segments are 183 B/row; at 50,000 issues that is **about 9 MB** of segment data in 50 records of 1,000 rows. Nothing below is measured; the AES-GCM throughput figures are **UNVERIFIED**.

| Step | Without encryption (S7, measured at 100k, Chromium) | Added by encryption (estimate at 50k) | Notes |
|---|---|---|---|
| Cold open hydrate (read segments, decode) | 0.83 s at 100k, so about 0.4 s at 50k | +10 to +50 ms: 9 MB at 0.2 to 1 GB/s plus 50 async calls at 30 to 100 us | WebCrypto runs off the main thread; in a worker it competes with the engine build |
| Bootstrap persist (50 segment writes) | about 1 s at 50k (2.0 s at 100k) | +10 to +50 ms | encrypt in the same worker, batched per chunk |
| Delta commit (500 overlay rows) | p95 <= 150 ms budget | +15 to +50 ms (500 calls at 30 to 100 us) | the one place where per-record calls hurt; mitigation: one record per delta packet if the spike shows it matters |
| Unlock round trip | n/a | +100 to +300 ms on every reload, hidden behind the shell and worker boot where possible | this, not the cipher, dominates |
| Compaction and re-key | idle | decrypt plus encrypt of all 9 MB, about 2x the hydrate cost, idle only | graceful rotation runs the same loop |
| Disk size | 9 MB segments | +0.1% on segments, about +8% on overlay rows | negligible |

**Measurement needed: spike S13** (`spikes/S13-aes-gcm-segment-overhead.md`, brief only, not run) measures the real numbers in a worker on Chromium, Firefox and WebKit. Until then the budget gates for the enabled case are the same as the normal ones plus the estimate above (cold open at 50k <= 0.6 s excluding the unlock round trip; delta commit p95 <= 150 ms unchanged).

### 16.10 Future hooks (not built, not scheduled)

The strict policy is one policy object with a hook registry so more strict behaviours can attach to the same switch later: `internal/strictdata` exposes `Overlay()` (declarative `{key, op force|cap_max|floor, value, appliesTo}` rows, the ones in 16.2) and `Hook` (`OnEnable`, `OnDisable`, `Name`) implementations registered at start-up. Candidate hooks, **future only**: server-side export off (`export` and `export_full` entitlements forced false, scheduled exports paused); print, copy and screenshot hints in the UI; shorter access-token TTL for the realm; IP allow-list required (`security_policy.ip_allowlist.enabled` must be true with at least one CIDR); stricter session (`session_max_age_s` cap, step-up MFA age); public share links and customer portals off; disable attachment downloads to unmanaged devices; webhook and integration egress review. None of them is in the unit list.

### 16.11 What this does not protect

Same-origin script (the host app in embedded mode, an XSS) can call the same APIs and read the key from memory; a compromised browser profile with a running session; metadata listed in 16.4; data on the wire or on the server (separate controls); a memory capture (or a disk image taken together with RAM) while a tab is unlocked. Disk copies taken **after** the last tab ended, or after sign-out, revocation or a shred, are unreadable.

## 17. Observability

Counters and histograms are sent through `POST /v1/telemetry/ui` (ids and counts only, sampled, never content; F26 section 12). Client vitals already planned: `boot_ms`, `meta_hydrate_ms`, `bootstrap_*_ms`, `inp_ms`.

<!-- GEN:telemetry -->
| Counter | Type | Emitted | Dimensions |
|---|---|---|---|
| `bdb_quota_pct` | gauge | boot and every 5 min | state (ok, warn, evict, shrink, degraded) |
| `bdb_usage_bytes` | gauge | boot | none (own accounting, not origin estimate) |
| `bdb_evictions_total` | counter | each eviction run | reason (quota70, quota85, quota95, cap, manual), tier (cache, closed_old, closed_lru, open_t4, open_t3) |
| `bdb_evicted_rows` | counter | each eviction run | tier |
| `bdb_quota_exceeded_total` | counter | QuotaExceededError caught | store |
| `bdb_degraded_sessions` | counter | session enters degraded or memory mode | reason (quota, private, blocked, corrupt, policy) |
| `bdb_bootstrap_bytes` | histogram | bootstrap done | kind (full, resync, rescope) |
| `bdb_bootstrap_ms` | histogram | bootstrap done | kind |
| `bdb_hydrate_ms` | histogram | cold open | rows bucket |
| `bdb_commit_ms` | histogram | delta commit | none |
| `bdb_corruption_total` | counter | integrity check fails | kind (open_error, manifest, crc, schema) |
| `bdb_resync_410_total` | counter | 410 sync_expired | none |
| `bdb_wipe_total` | counter | wipe() | reason (sign_out, user_change, membership, schema, idle, policy) |
| `bdb_persist_granted` | counter | storage.persist() result | granted (true, false) |
| `bdb_private_mode` | counter | probe says ephemeral storage | none |
| `bdb_leader_changes` | counter | leader election | none |
| `bdb_compaction_ms` | histogram | overlay compaction | none |
| `bdb_unlock_total` | counter | each unlock attempt | result (ok, offline, revoked, policy_off, rate_limited, error) |
| `bdb_unlock_ms` | histogram | unlock response received | none |
| `bdb_locked_sessions` | counter | app shows the Locked screen | reason (offline, revoked, wrong_key, rate_limited) |
| `bdb_crypto_ms` | histogram | sampled 1 in 50 encrypt or decrypt batches | op (seg_decrypt, seg_encrypt, rec_encrypt, rec_decrypt), batch bucket |
| `bdb_rekey_total` | counter | graceful re-encryption finished | result (done, resumed, failed) |
<!-- /GEN:telemetry -->

The dev overlay (`?dq_devtools=1`, F26) shows the same data: IndexedDB sizes per store, tiers, queue, tombstones, leader, quota state; buttons: force re-bootstrap, wipe, simulate quota.

## 18. Failure matrix

<!-- GEN:failures -->
| Case | Detected by | Result |
|---|---|---|
| IndexedDB blocked or unavailable (private mode, policy, Firefox ephemeral) | open or probe write throws | memory-only mode for the session; non-blocking banner; mutations not durable (warn) |
| QuotaExceededError on a write | catch at every write path | degradation ladder (section 8): stop comments, shrink scope, then memory-only; mutations and drafts retried first |
| Quota exceeded already at DB open | open or first write throws | memory-only, retry persistence at next open after clearing caches (S7 iteration 4) |
| Disk or profile corruption (UnknownError, bad manifest, CRC mismatch) | open error, integrity check | salvage drafts and mutations, delete generation, rebuild from bootstrap, telemetry |
| 410 sync_expired | HTTP 410 from /v1/sync | new generation bootstrap, atomic swap, queries see old state until done, queue preserved |
| Schema version older bundle on newer DB (VersionError) | open error | delete DB, bootstrap fresh (drafts and mutations lost unless salvaged first) |
| Tab crash mid-resync | stale pending generation in registry | old generation intact; pending destroyed before the next attempt |
| Two tabs write at once | Web Lock leader | only the leader writes entities; followers write mutations and drafts they own |
| navigator.locks or BroadcastChannel missing | feature test | each tab standalone (own sync); chattier but safe through Idempotency-Key |
| Safari 7-day script-writable storage cap | meta missing at open on a known device | silent re-bootstrap; unsent mutations are lost (warn in Safari when queue not empty) |
| Browser evicts the origin under disk pressure | DB missing at open | re-bootstrap; persist() reduces the chance (standalone only) |
| Membership removed or access revoked | 403 not_a_member or tombstone reason access_revoked | delete DB or purge rows, cache entries and drafts for that scope |
| Sign-out in another tab | BroadcastChannel signed-out | all tabs wipe and close the worker |
| Different user opens the same browser | user id differs from index DB entries | delete other users' DBs unless kept by policy (D-BDB-6) |
| Segment CRC mismatch after hydrate | idle CRC check | treated as corruption: rebuild |
| Clock skew breaks TTL logic | now < fetched_at | treat entry as expired |
| Encrypted DB, no key yet and offline (strict data rules) | meta[crypto] present, unlock request fails or is skipped offline | Locked screen "Connect to unlock"; shell loads, nothing from the DB is read, queue and drafts stay encrypted and are sent after unlock; no data is wiped |
| Wrong key or epoch (rotated, revoked or shredded device key) | key_check fails, or unlock returns an epoch with no previous key | The encrypted database is useless by design: wipe it, bootstrap a new generation; unsent mutations in a shredded DB are lost (graceful rotation keeps them through the previous key) |
| AES-GCM tag failure on one record (tamper or disk damage) | decrypt throws for a record or segment | Same as corruption: salvage readable drafts and mutations, rebuild; telemetry kind=auth_tag |
| Strict data rules switched on or off while a device holds data | policy_version in me.settings, manifest or config frame changes | On: new encrypted generation, old plaintext database deleted after the swap, mutations and drafts carried over. Off: key revoked, online devices flush the queue then wipe, offline devices lose unsent changes at next contact |
| Unlock rate limited or server unreachable on a reload | 429 or network error | Locked screen with retry and Retry-After; online clients retry with backoff |
<!-- /GEN:failures -->

## 19. Test plan

- **Unit (Vitest + `fake-indexeddb`, already a mock UI dev dependency):** schema upgrade n-1 to n with fixture databases, `VersionError`, segment write/read round trip (2,000 rows without loss, as in S7 `node-check`), overlay precedence, compaction at 10%, tombstone and `_sid` guards (out of order and duplicate pages idempotent), generation swap and orphan GC (only older generations), eviction ladder with synthetic tiers (never-evict set verified: pending mutations, drafts, opened issue, T1, T2), LRU ordering, policy knobs (`offline_enabled` team override, `pii_mode`), encryption round trip (option C), device index cleanup, shared-computer mode writes nothing.
- **Strict data rules enabled (encryption at rest, option c).** Harness: Vitest with `fake-indexeddb` plus Node `crypto.webcrypto` installed as `globalThis.crypto` (jsdom has no `subtle`); a fake key server (`POST /v1/sync/storage-key`) with controllable epoch, previous key, rate limit and revocation. Cases: (1) **round trip** of every encrypted store (segments 2,000 rows, overlay, `e_<Type>`, mutations, drafts, details, `meta`) and the **canary scan**: after a full bootstrap and edit session, scan every raw record of every store, the registry and the device index (and Cache Storage) for the F29 canary strings, titles, member emails and comment text: none may appear except the plaintext fields listed in 16.4; no key bytes and no token anywhere. (2) **Key loss**: reload with the key server unreachable gives the Locked screen, zero reads of `_enc` records, `mutations` and `drafts` still present and sent after unlock; killing the worker mid-write leaves a decryptable store. (3) **Wrong key**: random key, key of another epoch, key of another device, key of another user: `key_check` fails before any record is read, no partial decrypt, no plaintext fallback; a flipped byte in one record gives a GCM failure that takes the corruption path; swapping two records between stores fails on AAD. (4) **Graceful rotation**: epoch n to n+1 with `previous`: all records re-encrypted, killed mid-way and resumed (mixed epochs readable, mutations intact), previous key dropped after completion, `bdb_rekey_total` recorded. (5) **Crypto-shred rotation** (no previous key): the database is wiped and a new generation bootstrapped; the test asserts unsent mutations are reported lost, drafts too, and that nothing readable remains. (6) **Offline relaunch**: tab closed, reopened offline: Locked; second tab opened offline while the first is alive: key arrives over `BroadcastChannel`, opens; closing the first tab keeps the second working. (7) **Policy transitions**: off to on migrates a plaintext database to an encrypted generation carrying over mutations and drafts, deletes the plaintext database, removes blobs and thumbnails; on to off revokes, flushes the queue online and wipes; strict caps are applied (scope_days 30, max_issues 20,000, comment cache off, idle wipe 12 h, no `persist()` call, `memory` mode writes nothing). (8) **Server** (Go): HKDF known-answer vectors, per-device derivation stability across restarts, epoch bump, salt zeroing, device cap eviction, rate limits (user, device, IP), `Cache-Control: no-store`, RLS (user sees only own rows), revoke on `auth.session_revoked`, member removal and ban, shred on disable, entitlement refusal (`403 entitlement_required`), idempotent DELETE, audit rows and event payloads. (9) **Playwright on Chromium, Firefox and WebKit**: unlock, reload online, offline relaunch, rotation, sign-out revoke, memory mode, with the canary scan on the real profile directory. (10) **Performance on 50,000 issues** (**measurement needed**, estimates in 16.9): hydrate, bootstrap persist, 500-row delta commit and re-key with and without encryption, one run per browser; spike S13 supplies the first numbers and the budgets are then written into F26-U51.
- **Quota simulation:** a `fake-indexeddb` wrapper that throws `QuotaExceededError` after N bytes (also at open and on first write, the S7 bug); assert the ladder order and the final memory-only state; assert mutations and drafts are retried first.
- **Playwright (Chromium, plus Firefox and WebKit which S7 did not cover):** `Storage.overrideQuotaForOrigin` (CDP) with 8, 20 and 100 MB quotas on a 50k and 100k bootstrap: UI usable, banner shown once, no uncaught exception; `storage.estimate` thresholds 70/85/95 with a seeded usage; persist granted and denied; private context; the 7-day Safari case cannot be simulated, so test "database missing at open" instead.
- **Multi-tab:** two pages, one leader (Web Lock), follower 0 entity writes, leader close promotes follower, gap in `from` triggers reload, mutation forwarding from a follower (not covered by S7), eviction broadcast.
- **Corrupted database:** truncate or overwrite an IndexedDB file in the profile directory (Playwright persistent context), flip a byte in a segment record; expect salvage of drafts and mutations, rebuild, telemetry; manifest mismatch; deleted registry.
- **Wipe and isolation:** sign-out, membership removal, user switch: all databases and `draqen-user-*` caches deleted, shell cache kept, no foreign user ids anywhere (scan), canary strings not found (F29 `CANARY-7f3a` diff canary must not appear in any store), no token in any store (scan).
- **Performance gates (S7 harness; F26-U40 deferred post-launch, F26 10.1):** cold open 100k <= 1.5 s (0.83 s measured), bootstrap 100k <= 10 s with segments (2.0 s), worker heap 100k <= 60 MB (28.5 MB), delta IndexedDB commit p95 <= 150 ms at normal load.
- **This repository:** the explorer is tested headlessly (`docs/browser-db/test_explorer.js`, screenshots in `docs/browser-db/screens/`); the size calculator is compared with the Python model on four presets so the doc and the explorer cannot drift.

## 20. Decisions and resolved conflicts with F26 / ADR-012

### 20.1 DECISIONS-NEEDED

Each has a default that this document assumes; nothing is built on an open question.

<!-- GEN:decisions -->
| ID | Question | Options | Default | Why |
|---|---|---|---|---|
| D-BDB-1 | Hard ceiling of sync.max_issues | (a) 100,000 (ADR-012, measured); (b) 200,000 (F26 R-F26-1 registry) | DECIDED Nov 20 (owner): (a) 100,000; registry max lowered to 100,000 (F26 R-F26-1, data-model/03), server fallback beyond | S7 measured up to 100k only; 200k is unmeasured (28.5 MB heap, 18 MB disk extrapolate to about 57 and 37 MB but queries and boot are not measured). |
| D-BDB-2 | Persist comments? | (a) no (F26: on-demand only); (b) cache for the 300 latest opened issues; (c) cache all comments of synced issues | ACCEPTED Nov 20 (owner, batch 14): (b), switch sync.cache_comments | Fast reopen offline at small cost (about 1.5 MB for 300 issues x 8 comments); (c) would add roughly 260 MB at 50k x 8 comments and breaks the 120 MB cap. |
| D-BDB-3 | Quota thresholds | 70/85/95% of navigator.storage.estimate (this doc) with the F26 own soft cap 120 MB, warn at 80% | ACCEPTED Nov 20 (owner, batch 14): both active, the stricter wins | Estimate is origin-wide (host app data counts, embedded mode), own accounting is per DB. |
| D-BDB-4 | Eviction order | F26 RULE-22 (closed beyond horizon, then open beyond tier 3) vs this doc (adds LRU steps and N=30 days at pressure) | ACCEPTED Nov 20 (owner, batch 14): this doc | Gives a predictable ladder and keeps what the user touched most. |
| D-BDB-5 | Cache Storage on sign-out | (a) clear all draqen-* (RULE-24); (b) clear draqen-user-* only, keep draqen-shell-* | ACCEPTED Nov 20 (owner, batch 14): (b) | Shell has no user data; keeping it allows offline relaunch of the sign-in screen. |
| D-BDB-6 | Other users' DBs at boot | (a) delete them; (b) keep for fast switching | ACCEPTED Nov 20 (owner, batch 14): (a) | Shared computers; account switch isolation; a re-bootstrap is seconds. |
| D-BDB-7 | When to call storage.persist() | (a) standalone after first bootstrap (F26); (b) also embedded; (c) never | ACCEPTED Nov 20 (owner, batch 14): (a) and not in embedded mode (host decides; Firefox shows a prompt) | Avoid surprise prompts inside a host app. |
| D-BDB-8 | Encryption at rest | (a) none, rely on OS disk encryption plus wipe; (b) WebCrypto with a session key never stored; (c) server-issued per-device key (HKDF, rotatable = crypto-shred) | RESOLVED Nov 20 (owner, batch 14): (a) stays the default (no encryption, rely on OS disk encryption plus the sign-out wipe); (c) becomes the encryption of a new workspace policy security.strict_data_rules (default off, Enterprise or add-on) that forces the strict profile for the whole workspace | (b) makes the DB unreadable after reload so it equals memory mode and is rejected; (c) works offline only inside a page lifetime or while another tab holds the key, a cold start offline shows a locked screen (section 16.6). Same-origin script is out of scope for every option. |
| D-BDB-9 | Offline cache switch per team | workspace only (F26) vs workspace plus team override | ACCEPTED Nov 20 (owner, batch 14): workspace plus team override via manifest persist:false | Regulated teams can opt out without turning offline off for everyone. |
| D-BDB-10 | sync.wipe_on_logout | always wipe (ADR-012 item 10, RULE-24) vs admin knob | DECIDED Nov 20 (owner): always wipe, no knob | ADR-012 wins; avoids weakening the default without a driver. |
| D-BDB-11 | Offline attachment blobs vs the 120 MB soft cap | (a) blobs inside the cap; (b) blobs outside the cap (F26 200 MB total) but refused at >= 85% quota | ACCEPTED Nov 20 (owner, batch 14): (b) | Keeps the entity budget independent of user uploads. |
| D-BDB-12 | Device index DB for enumerating DBs | (a) indexedDB.databases() only; (b) own index DB | ACCEPTED Nov 20 (owner, batch 14): (b) with (a) as a cross-check | databases() availability differs by browser (UNVERIFIED for Firefox and older Safari). |
| D-BDB-13 | Customer (portal) members | persist normally vs pii_mode minimal with 2,000 issues, 40 MB cap (proposal) vs minimal with 5,000 issues, 25 MB cap (owner) | DECIDED Nov 20 (owner, batch 14): pii_mode minimal, 5,000 issues (raised from 2,000), soft cap 25 MB (computed, 40 MB before) | Customers use unmanaged devices more often. |
| D-BDB-14 | Safari without Home Screen install | (a) ignore; (b) banner when the queue is not empty and the browser is Safari | ACCEPTED Nov 20 (owner, batch 14): (b) | 7-day cap can silently drop unsent edits. |
| D-BDB-15 | Shared-computer toggle | (a) host attribute only; (b) also a sign-in checkbox in standalone | ACCEPTED Nov 20 (owner, batch 14): (b), default off; forced on when sync.offline_enabled is false | Users know when a device is shared; the admin cannot. |
| D-BDB-16 | Archived issues in the local store | (a) never synced, server fetch on open (read-only); (b) sync stubs (key, title) so local search finds them | ACCEPTED Nov 20 (owner, batch 14): (a); archived stubs, their source ids and the optional excerpt stay on the server only and are searchable there by title, Draqen key and every external source id (F30 D-F30-3 resolved Nov 20); local search never finds archived issues, the Archived results come from `GET /v1/search?include_archived=true` | Archive tiering (F30) already keeps the local scope small: with the default `sync.scope_days` 90 the archive removes nothing from a typical local store; it only guarantees that no workspace can pull more than `archive.after_days` of closed history, and it caps the p90 hot set (assumption: about 30,000 issues at a 100,000 total over 5 years). |
| D-BDB-17 | Strict profile values | max_issues 20,000, scope_days 30, evict_closed_days 14, comment cache off, idle wipe 12 h (cap 72), key rotation 90 days; staff pii_mode unchanged vs minimal for staff too | APPROVED Nov 21 (owner, as proposed): caps as listed, staff pii_mode unchanged because the data is encrypted, customers locked to minimal | Smaller local copies shorten the exposure window and the crypto-shred blast radius; staff need titles and comments offline, which minimal removes. Resolved Nov 21. |
<!-- /GEN:decisions -->

### 20.2 Resolved conflicts (Nov 20)

Owner decision (binding): the 11 conflicts with F26 and ADR-012 are resolved in favour of ADR-012 plus its S7 patch; where the ADR is silent this document's value stays and F26 was made consistent.

<!-- GEN:conflicts -->
| ID | Conflict | Before (F26) | ADR value (resolved) | Files changed |
|---|---|---|---|---|
| C-1 | `sync.max_issues` ceiling | 1000..200000, instance_max 200000 | 100,000 (instance_max 100,000) | features/F26-ui-shell-sync-engine.md; data-model/03 (registry row); browser-database.md; spec.json |
| C-2 | Cache Storage on wipe | `draqen-*` | `draqen-user-*` wiped, shell cache kept (ADR silent, browser-database value) | features/F26-ui-shell-sync-engine.md (RULE-1, RULE-24, 8.7) |
| C-3 | Sign-out wipe | always wipes (F26) vs knob `sync.wipe_on_logout` (browser-database) | always wipes, no knob (ADR-012 item 10); `sync.wipe_on_logout` removed | features/F26-ui-shell-sync-engine.md (RULE-24); browser-database.md (settings, D-BDB-10); spec.json |
| C-4 | Comment persistence | on-demand, no persisted cache | `comment_cache` store, switch `sync.cache_comments` (ADR silent) | features/F26-ui-shell-sync-engine.md (8.3 note, 8.2.1 note); browser-database.md |
| C-5 | Eviction and quota | RULE-22 order, RULE-23 single degrade step | RULE-22 = ladder steps 3 and 5; ladder 70/85/95% with the 120 MB cap warn at 80% (ADR item 9: 120 MB, warn 80%) | features/F26-ui-shell-sync-engine.md (RULE-22, RULE-23) |
| C-6 | `blobs` 200 MB vs 120 MB soft cap | ambiguous | blobs outside the 120 MB cap, refused at >= 85% quota (ADR silent) | features/F26-ui-shell-sync-engine.md (8.2.1 blobs row) |
| C-7 | Adapter example persisted indexes | `persist:true` on team_id, status_id, assignee_id, updated_at | no persisted secondary indexes (ADR-012 S7 patch) | features/F26-ui-shell-sync-engine.md (8.3 adapter example) |
| C-8 | DB name | `draqen:<ws>:<user>` | `draqen:<ws>:<user>:g<N>` plus registry DB (ADR-012 S7 patch, generation swap) | features/F26-ui-shell-sync-engine.md (RULE-1) |
| C-9 | Drafts | all drafts synced via PUT /v1/drafts/{id} | one local store; issue drafts yes, comment drafts no, doc drafts yes (ADR silent; F05, F12) | features/F26-ui-shell-sync-engine.md (8.2.1 drafts row) |
| C-10 | `kv` recents | 50 local recents | `kv` = local write buffer, `RecentItem` = synced list (ADR silent; F09) | features/F26-ui-shell-sync-engine.md (8.2.1 kv row) |
| C-11 | Follower mutation writes | followers write mutations to IDB themselves | followers write 0 entity records, forward `mut-added` to leader, gated by multitab.spec (ADR-012 S7 patch: not implemented in prototype) | features/F26-ui-shell-sync-engine.md (RULE-25) |
<!-- /GEN:conflicts -->

## 21. Verification status of facts used

| Fact | Status |
|---|---|
| 183 B/row segments, 290 B/row heap, 28.5 MB heap and 18.3 MB IndexedDB at 100k, bootstrap 2.0 s, cold open 0.83 s, follower latency, 410 swap, tombstone purge, quota degradation without exception | **measured** in S7 (Chromium only, loaded machine; Firefox and WebKit NOT measured) |
| Browser quotas (Chromium 60%, Firefox 10%/10 GiB, persistent 50%, Safari 60% and about 15% embedded), persist prompt in Firefox, LRU origin eviction, whole-origin eviction, Safari 7-day cap on script-writable storage, `QuotaExceededError`, `storage.estimate` is only an estimate | **verified** against MDN "Storage quotas and eviction criteria" (page modified Jan 5 2026) |
| Home Screen web app exempt from the 7-day cap; private mode quotas per browser; `indexedDB.databases()` support in Firefox and older Safari; `navigator.storage` in workers on Safari; AES-GCM throughput; CRC32 timing | **UNVERIFIED** |
| Bytes per record of metadata stores, comments (650 B), drafts, `meta` size, thumbnails | **estimate** (spec.json), to be replaced by measurements in F26-U40 |
| Settings keys marked NEW, `comment_cache`, quota ladder, device index, bootstrap manifest `persist` flag | **proposal**, none built yet |
| Strict data rules: profile numbers (D-BDB-17), HKDF derivation, per-generation key, record format, unlock flow, rotation windows, rate limits, endpoint shape | profile numbers **owner-approved Nov 21**; the rest (HKDF derivation, record format, unlock flow, rotation windows, rate limits, endpoint shape) is **proposal** (owner decided the policy and the option on Nov 20; the design is mine) |
| AES-GCM throughput in a worker per browser, cost of 500 `subtle.encrypt` calls, `CryptoKey` transfer over `BroadcastChannel` in Firefox and WebKit, NIST 2^32 random-IV limit wording, `subtle` availability in workers on Safari | **UNVERIFIED**, spike S13 |
