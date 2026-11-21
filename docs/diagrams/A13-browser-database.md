# A13 Browser database (local-first store)

Diagrams for [`../browser-database.md`](../browser-database.md): the per-user IndexedDB store of the Draqen UI sync engine (ADR-012, F26 8.2/8.7/8.8, S7). This is **not** the server Postgres (see [`../db/README.md`](../db/README.md)) and **not** the mock UI's demo store. Interactive version: [`../browser-db/index.html`](../browser-db/index.html). Size and ladder tables below are generated from `../browser-db/spec.json` (`python3 docs/browser-db/build.py`).

## 1. Layers: UI to IndexedDB

```mermaid
flowchart TB
  subgraph main["Main thread (per tab)"]
    ui["React components<br/>per-row selectors"]
    redux["Redux Toolkit store<br/>entity adapters, visible windows only"]
    facade["Sync client facade<br/>RPC to the worker"]
  end
  subgraph worker["Sync worker (engine)"]
    eng["Columnar entity engine<br/>typed arrays, 290 B per row"]
    idx["In-memory indexes<br/>hash, ordered, token (never persisted)"]
    q["Local query engine<br/>filter AST, sort, group"]
    quota["Quota and eviction manager<br/>leader only"]
    mq["Mutation queue<br/>outbox, Idempotency-Key"]
  end
  subgraph idb["IndexedDB: draqen:ws:user:gN"]
    seg[("e_Issue_seg<br/>1,000-row chunks")]
    ovl[("e_Issue overlay<br/>+ tombstones")]
    meta[("meta<br/>cursor, scope, manifest")]
    ent[("e_Type x24<br/>metadata, per row")]
    ob[("mutations, blobs, drafts")]
    cac[("issue_details, comment_cache<br/>query_cache, kv")]
  end
  cs[("Cache Storage<br/>draqen-user-thumbs-v1")]
  srv["Draqen API<br/>/v1/sync, /v1/sync/bootstrap, mutations"]
  ui --> redux --> facade --> eng
  eng --> idx --> q
  q --> facade
  eng <--> seg
  eng <--> ovl
  eng <--> meta
  eng <--> ent
  mq <--> ob
  quota --> cac
  quota --> cs
  quota --> seg
  eng <--> srv
  mq --> srv
```

## 2. Object stores and keys (ER style)

Database `draqen:<ws>:<user>:g<N>` plus two small helper databases. Keys and indexes are the proposal in the browser-database doc; relations are by id, there are no IndexedDB foreign keys.

```mermaid
erDiagram
  REGISTRY_generation {
    string key PK "active"
    int active "generation N"
    int pending "N+1 during resync"
  }
  DEVICE_INDEX_devices {
    string dbName PK
    string user_id "index"
    int last_active_at "index"
  }
  meta {
    string key PK
    int last_sync_id "cursor"
    string scope_id
    json segments "manifest with crc32"
    json me "permissions snapshot"
    json navigation
  }
  e_Issue_seg {
    int chunk PK "1000 rows"
    int count
    int last_sid
    json rows "list-weight"
  }
  e_Issue {
    string id PK "overlay row"
    int _sid
    int version
  }
  tombstones {
    int seq PK "per delta packet"
    int at "index"
    json ids "type and id pairs"
  }
  e_Type {
    string id PK "24 metadata types"
    int _sid
  }
  issue_details {
    string id PK
    int accessed_at "index"
    json description
  }
  comment_cache {
    string issueId PK
    int accessed_at "index"
    json comments "max 100"
  }
  mutations {
    int seq PK "autoincrement"
    string id "UUIDv7 key"
    string state "index"
    string entity "index type and id"
  }
  blobs {
    string id PK
    string mutation_id "index"
    blob blob "max 50 MB"
  }
  drafts {
    string id PK
    string kind "index"
    int updated_at
  }
  query_cache {
    string key PK
    int at "index"
    json ids "ids only"
  }
  kv {
    string key PK
    json value
  }
  REGISTRY_generation ||--|| meta : "points to"
  DEVICE_INDEX_devices ||--o{ REGISTRY_generation : "lists"
  meta ||--o{ e_Issue_seg : "manifest"
  e_Issue_seg ||--o{ e_Issue : "overlaid by"
  tombstones }o--o{ e_Issue_seg : "purges ids"
  e_Issue ||--o{ mutations : "entityId"
  mutations ||--o{ blobs : "mutation_id"
  drafts ||--o| mutations : "submit promotes"
  issue_details }o--|| e_Issue_seg : "detail of"
  comment_cache }o--|| e_Issue_seg : "comments of"
  query_cache }o--o{ e_Issue_seg : "ids"
  meta ||--o{ e_Type : "per type cursor"
```

## 3. Bootstrap, delta and outbox

```mermaid
sequenceDiagram
  autonumber
  participant UI as UI thread
  participant W as Worker (leader)
  participant I as IndexedDB
  participant A as API
  UI->>W: open app (workspace, user)
  W->>I: open registry, active generation gN
  I-->>W: meta, segments, overlay, tombstones
  W->>W: hydrate columnar engine, build indexes (0.83 s at 100k)
  W-->>UI: first list (no spinner when cache exists)
  W->>A: GET /v1/sync?since=last_sync_id
  alt 410 sync_expired or scope or schema change
    A-->>W: 410
    W->>I: create generation gN+1
    par 4 chunks in parallel
      W->>A: GET bootstrap chunk k
      A-->>W: 1,000 rows gzip
      W->>I: put e_Issue_seg[k]
    end
    W->>I: registry.active = gN+1, delete gN
  else delta packet
    A-->>W: upserts, removes (tombstones), to
    W->>I: one tx: overlay rows, tombstone record, meta.last_sync_id
    W-->>UI: patch for the visible window
  end
  UI->>W: mutate(issue, patch)
  W->>I: mutations.put (strict durability)
  W-->>UI: optimistic row at once
  W->>A: PATCH with Idempotency-Key and expected_version
  A-->>W: 200 entity or 409 or gate_failed
  W->>I: delete mutation (5 s after ack) or mark conflict
```

## 4. Quota and eviction decision flow

```mermaid
flowchart TD
  start(["Boot, every 5 min, after each bootstrap, on write error"]) --> est["navigator.storage.estimate()<br/>and own byte accounting"]
  est --> own{"Own soft cap<br/>120 MB reached?"}
  own -->|"80% warn"| s1["Step 1: drop query_cache, thumbnails"]
  own -->|"100%"| s3
  est --> pct{"usage / quota"}
  pct -->|"below 70%"| ok(["ok, nothing to do"])
  pct -->|"70% to 85%"| s1
  pct -->|"85% to 95%"| s2["Step 2: drop comment_cache,<br/>issue_details to 100"]
  s2 --> s3["Steps 3-4: evict closed issues<br/>older than 30 d, then LRU closed"]
  s3 --> chk1{"below 75%?"}
  chk1 -->|"yes"| done(["banner once, continue"])
  chk1 -->|"no"| s5
  pct -->|"95% and above"| s5["Steps 5-6: shrink scope<br/>open T4 then T3, LRU<br/>(max_issues halves, floor 5,000)"]
  s5 --> chk2{"below 65%?"}
  chk2 -->|"yes"| done
  chk2 -->|"no"| s7["Step 7: stop entity writes<br/>keep mutations and drafts"]
  werr(["QuotaExceededError on any write"]) --> retry{"mutation or draft?"}
  retry -->|"yes"| s2
  retry -->|"no"| s7
  s7 --> mem["memory-only mode<br/>banner: offline edits not durable"]
  never["Never evicted: pending mutations, drafted rows,<br/>opened issues, T1 mine, T2 favourites and recents"] -.-> s3
  never -.-> s5
```

## 5. Multi-tab leader election

```mermaid
sequenceDiagram
  autonumber
  participant T1 as Tab 1
  participant L as Web Lock draqen:db:leader
  participant BC as BroadcastChannel draqen:db
  participant T2 as Tab 2
  participant I as IndexedDB
  T1->>L: locks.request exclusive
  L-->>T1: granted: leader
  T2->>L: locks.request exclusive
  Note over T2,L: pending: follower
  T1->>BC: leader {tabId}
  T1->>I: entity writes, compaction, eviction, GC of old generations
  T1->>BC: delta {from, to, changes}
  BC-->>T2: delta (memory only, 0 entity writes)
  T2->>I: write own mutations and drafts
  T2->>BC: mut-added, ping-leader
  T1->>T1: send queued mutations
  Note over T1: tab closes or crashes
  L-->>T2: granted: new leader (within 1 s)
  T2->>I: read meta.last_sync_id (the truth), resume sync
  T2->>BC: leader {tabId}
  alt gap in delta from
    T2->>I: reload from IndexedDB
  end
```

## 6. Sign-out, wipe, tombstone and revocation

```mermaid
flowchart TD
  subgraph triggers["Triggers"]
    so["Sign-out (user or host)"]
    uc["Different user or realm at boot"]
    mr["403 not_a_member"]
    sv["SCHEMA_VERSION downgrade / VersionError"]
    idle["ui.session_idle_wipe_hours exceeded"]
  end
  subgraph ts["Server tombstones in a delta"]
    del["reason: deleted"]
    rev["reason: access_revoked"]
    oos["reason: out_of_scope"]
  end
  so --> w
  uc --> w
  mr --> w
  sv --> w
  idle --> w
  w["wipe(reason)"] --> a1["broadcast signed-out to all tabs"]
  a1 --> a2["close worker, drop memory (engine, token, overflow)"]
  a2 --> a3["indexedDB.deleteDatabase for every DB of this user<br/>registry, gN, other generations"]
  a3 --> a4["delete caches draqen-user-*<br/>(shell cache kept)"]
  a4 --> a5["clear device index row, emit draqen:signed-out"]
  del --> p["purge row in memory, overlay, segment skip list"]
  rev --> p
  oos --> p
  p --> p2["also purge details, comment_cache,<br/>drafts targets, query_cache ids"]
  p2 --> p3["store tombstone record (35 days)"]
  p3 --> p4{"row had pending mutation?"}
  p4 -->|"yes"| p5["mutation fails 403/404, user told, edit text stays in drafts only if still permitted"]
  p4 -->|"no"| p6(["done"])
  pend["Pending mutations at wipe"] -.-> note["embedded: dropped (D-F26-5 a), standalone: confirm dialog with count"]
  w -.-> pend
```

## 7. Local database lifecycle and degraded modes

```mermaid
stateDiagram-v2
  [*] --> Probe
  Probe --> Memory: IDB unavailable or storage=memory or pii none
  Probe --> Open: probe write ok
  Open --> Corrupt: open error or integrity check fails
  Corrupt --> Rebuild: salvage drafts and mutations
  Rebuild --> Persistent: bootstrap into new generation
  Open --> Persistent: hydrate ok
  Persistent --> Trimming: quota 70%
  Trimming --> Evicting: quota 85%
  Evicting --> Shrunk: quota 95%
  Shrunk --> ServerOnly: 98% or write fails
  ServerOnly --> Memory: QuotaExceededError on mutations
  Trimming --> Persistent: below 65%
  Evicting --> Persistent: below 75%
  Shrunk --> Evicting: below 65% and rescope up
  Persistent --> Resync: 410 or schema change
  Resync --> Persistent: swap generation
  Persistent --> [*]: wipe
  Memory --> [*]: tab closed (nothing left)
```

## 8. Encryption at rest: key flow (strict data rules, D-BDB-8)

Only when the workspace policy `security.strict_data_rules` is on (default off). Text: [`../browser-database.md`](../browser-database.md) section 16; server table `browser_store_keys` (`data-model/06` section 32); API `POST /v1/sync/storage-key` (F17 8.9a).

### 8.1 Unlock, derive, encrypt (and the offline case)

```mermaid
sequenceDiagram
  autonumber
  participant T as Tab (leader)
  participant W as Sync worker
  participant IDB as IndexedDB
  participant API as API (F17 storagekey)
  participant DB as Postgres (browser_store_keys, tenant_data_keys)
  participant T2 as Other tab (same browser)
  T->>W: boot, read meta crypto marker
  W->>IDB: read meta[crypto] (plaintext: epoch, device_id, key_check)
  alt marker present, network up
    W->>API: POST /v1/sync/storage-key {device_id, have_epoch}
    API->>DB: check entitlement and policy, rate limit, upsert device row
    API->>DB: unwrap workspace data key (Keybox), HKDF with key_salt
    API-->>W: 200 {key_epoch, key (device key), previous?, ttl_s}
    W->>W: HKDF to generation key GK_N (non-extractable AES-GCM)
    W->>IDB: read key_check, decrypt, compare
    W->>IDB: read encrypted segments, overlay, mutations
    W->>W: AES-GCM decrypt, build in-memory engine
    W-->>T: ready (key lives in worker memory only)
  else marker present, offline or 429
    W-->>T: Locked screen, nothing read, queue and drafts stay encrypted
    T2-->>W: key-request on BroadcastChannel draqen db key
    T2-->>W: non-extractable CryptoKey (if any tab holds one)
    W->>W: unlock from the shared key
  end
  Note over W,IDB: every write encrypts with a random 12 byte IV and AAD of db, store, key, epoch
```

### 8.2 Key lifecycle: register, rotate, revoke, shred

```mermaid
stateDiagram-v2
  [*] --> Active: first unlock registers device (epoch 1, new salt)
  Active --> Active: scheduled rotation, epoch plus 1, previous key kept 7 days
  Active --> Graceful: security.strict_key_rotate_days reached
  Graceful --> Active: client re-encrypted, previous key dropped
  Active --> Revoked: sign out, device removed, session revoked
  Active --> Revoked: member removed or banned
  Active --> Revoked: admin rotate (shred), no previous key
  Active --> Revoked: policy turned off, all keys of the workspace
  Revoked --> Active: next sign-in, new epoch and new salt
  Revoked --> [*]: row purged 90 days after revoked_at
  note right of Revoked
    key_salt and prev_key_salt are zeroed.
    The device key cannot be derived again,
    so the encrypted disk copy is unreadable.
  end note
```

Legend: `Graceful` is a window, not a stored status (the row stays `active` with `prev_valid_until` set). `Revoked` rows keep their `device_id` so an audit trail exists; a later sign-in creates a new epoch.

## 9. Size budget (generated)

Measured values: segment row 183 B on disk, 290 B in the worker heap (S7, Chromium, 100k rows). Everything else is an estimate built into `spec.json` (see the doc, section 7). Default workload: 12 teams, 300 members, 40 projects, 500 detail records, 300 issues with 8 cached comments.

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

Eviction ladder used by diagram 4:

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
