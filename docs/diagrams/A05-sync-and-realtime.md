# A05 Sync and realtime

The local-first sync engine (ADR-012, F26 section 8, F17 section 8.6-8.7). The server decides what a client may receive; the client applies everything through one path (`GET /v1/sync?since=`).

## 1. Components

```mermaid
flowchart LR
  subgraph tab["Browser tab (UI thread)"]
    comp["React components<br/>per-row selectors"]
    redux["Redux store<br/>createEntityAdapter slices"]
    facade["sync client facade<br/>rpc to worker"]
  end

  subgraph wk["Sync worker (leader tab only)"]
    mem["In-memory entity maps<br/>+ indexes"]
    qe["Local query engine<br/>filter AST, sort, group, search"]
    mq["Mutation queue<br/>persisted, idempotent"]
    delta["Delta applier<br/>tombstones, _sid guard"]
    push["push session<br/>WS or SSE"]
    poll["poll loop<br/>GET /v1/events/poll"]
  end

  idb[("IndexedDB<br/>draqen:workspace:user<br/>entities, mutations, meta")]
  bc["BroadcastChannel<br/>followers apply to memory"]

  subgraph srv["Draqen API"]
    boot["GET /v1/sync/bootstrap"]
    sync["GET /v1/sync?since="]
    mut["Mutation endpoints<br/>Idempotency-Key, expected_version"]
    ev["events push + poll<br/>reads change_log"]
    q["POST /v1/issues/query<br/>server fallback"]
  end

  comp --> redux
  redux <--> facade
  facade <--> wk
  mem <--> idb
  mq <--> idb
  delta --> mem
  delta --> bc
  qe --> mem
  mq -->|"send"| mut
  boot --> delta
  sync --> delta
  ev -->|"invalidate hints"| push
  ev --> poll
  push -->|"deltaSoon"| delta
  poll -->|"deltaSoon"| delta
  qe -.->|"partial coverage"| q
```

## 2. Bootstrap and first sync

```mermaid
sequenceDiagram
  autonumber
  participant UI as UI thread
  participant W as Sync worker
  participant I as IndexedDB
  participant A as API
  UI->>W: start(workspace, user)
  W->>I: open DB, read meta.last_sync_id and schema version
  alt empty or schema changed
    W->>A: GET /v1/sync/bootstrap?scope=teams
    Note over A: metadata, my permissions, open issues<br/>of my teams + updated in last 90 d,<br/>favorites. Visibility applied server side
    A-->>W: chunks (gzip, cursor paged) + last_sync_id
    W->>I: write entities in one tx
  else warm start
    W->>I: hydrate memory
    W->>A: GET /v1/sync?since=last_sync_id
  end
  W-->>UI: ready, query patches
  Note over UI,W: Lists render from local data, no spinner
```

## 3. Delta sync and hybrid push / poll

`realtime.mode` is only the **requested** mode (default `hybrid`). The server computes the **effective** mode: `push`/`hybrid` only if the deployment flag `features.push` is on (off in template deployments, on in our production) AND `realtime.instance_push_enabled` AND the plan/connection cap allows; otherwise `poll`, with reason `push_disabled_instance`, `plan` or `scope_poll`. In effective `hybrid`, push is used only for the open issue (with comments), the inbox and the active comment thread; everything else polls. Collaborative editing has its own transport and never depends on this. Both only trigger a delta fetch, so there is a single apply path.

```mermaid
flowchart TB
  conn["connect"] --> cfg{"GET /v1/me/realtime-config<br/>EFFECTIVE mode?<br/>(server computed from requested<br/>mode, features.push, plan)"}
  cfg -->|"effective poll<br/>(features.push off, kill switch,<br/>plan, or scope requests poll)"| pollall["Poll everything<br/>inbox too, every 5 s"]
  cfg -->|"effective hybrid"| hyb["Push channels:<br/>inbox, issue id (max 5),<br/>thread (max 3)"]
  cfg -->|"effective push (container mode)"| pall["SSE for all channels"]

  hyb --> ps["Push session<br/>separate push WebSocket API (features.push=ws)<br/>or SSE; never the collab API"]
  hyb --> pl["Poll channels:<br/>ws, user, sys, queue, job"]
  ps -->|"invalidate frame"| ds["deltaSoon"]
  pl -->|"non-empty poll"| ds
  pollall --> ds
  pall --> ds

  ds --> get["GET /v1/sync?since=last_sync_id<br/>loop while has_more"]
  get --> expired{"410 sync_expired?"}
  expired -->|"yes (older than 30 d change_log)"| rebs["Re-bootstrap"]
  expired -->|"no"| apply["Apply page<br/>tombstone and _sid guards,<br/>write IDB, update indexes,<br/>rebase overlays, notify queries"]

  ps -->|"3 failures"| fall["Move push channels to 2 s polling<br/>retry push every 60 s"]
  fall -.-> pl
```

Poll cadence: `realtime.poll_interval_s` (default 5 s) visible, 60 s hidden, effective value = max(requested, instance floor, plan floor, server hint) clamped to 1-60 s, back-off to 60 s on 429 or 5xx. Targets: pushed objects < 1 s p95 (effective hybrid/push only), polled data and default deployments <= interval + 1 s p95 (about 6 s).

## 4. Optimistic mutation queue

```mermaid
stateDiagram-v2
  [*] --> queued: mutate() applies overlay at once
  queued --> sending: next sendable per entity, deps acked
  sending --> acked: 2xx, base row from response
  sending --> queued: network error, retry with backoff
  sending --> failed: 4xx, user may retry
  sending --> conflict: 409 expected_version mismatch
  sending --> blocked_gate: 422 gate_failed
  sending --> blocked_auth: 401 or 403
  conflict --> queued: user picks merge or reload
  blocked_gate --> queued: user fixes gate dialog
  blocked_auth --> queued: token refreshed
  failed --> queued: retry
  queued --> cancelled: undo or discard
  failed --> cancelled: discard
  acked --> [*]: row deleted after 5 s
  cancelled --> [*]
```

Each mutation carries a UUIDv7 that is also its `Idempotency-Key`. Overlay math: `effective(row) = reduce(queued mutations for row, base)`; incoming deltas rebase the overlay so remote edits to other fields show immediately while my pending fields stay mine.

## 5. Conflict handling

```mermaid
flowchart TB
  m["Mutation sent with expected_version"] --> srv{"Server version matches?"}
  srv -->|"yes"| okc["Commit, version + 1<br/>response carries last_sync_id"]
  srv -->|"no, simple field"| lww["Per-field last-writer-wins<br/>by server order"]
  srv -->|"no, rich text or config"| conf["409 version conflict"]
  conf --> ui["Conflict dialog<br/>merge or reload"]
  ui -->|"merge"| resend["New mutation with fresh base"]
  ui -->|"reload"| drop["Drop local change, take server"]
  srv -->|"entity deleted"| del["Deletion wins unless restored"]
  srv -->|"gate failed"| gate["422 gate_failed -> gate dialog"]
  okc --> echo["Own echo in delta dropped<br/>by actor and origin"]
```

Documents use Yjs collaborative editing over the WebSocket API (`doc_updates`); issue descriptions and comments stay last-write-wins with a `version` check and text version history.

## 6. Tombstones and access revocation

```mermaid
sequenceDiagram
  autonumber
  participant Adm as Admin
  participant A as API
  participant DB as Postgres
  participant W as Client worker
  participant I as IndexedDB
  Adm->>A: remove member from team or revoke share
  A->>DB: tx: change + authz_version bump + change_log(action=remove, reason=access_revoked)
  A-->>W: push or poll hint (sys channel)
  W->>A: GET /v1/sync?since=n
  A-->>W: remove packets (ids only, no data)
  W->>W: tombstone entity, purge from memory and indexes
  W->>I: delete rows, keep tombstone for _sid guard
  W->>A: rescope(): GET /v1/me/permissions and navigation
  A-->>W: new scope
  W->>A: bootstrap sections for added teams, purge removed teams
```

Hidden or restricted items never appear in bootstrap or deltas for non-members. A visibility change emits a removal packet so the local copy is purged; nothing sensitive is filtered on the client.

## 7. Offline, quota and wipe

```mermaid
stateDiagram-v2
  [*] --> online
  online --> degraded: push down but polling works
  degraded --> online: push restored
  online --> offline: navigator offline or requests fail
  degraded --> offline
  offline --> online: queue flushes, delta catch-up
  online --> serverOnly: IndexedDB quota error
  serverOnly --> online: space freed, rehydrate
  online --> wiped: sign out or realm change
  offline --> wiped: signed-out broadcast
  wiped --> [*]
```

Offline banner appears after 2 s. Writes queue in IndexedDB (a separate offline feature is not needed). Soft caps: 50k issues in memory, 250 MB storage, LRU eviction of old or closed items. Multi-tab: `navigator.locks` elects one leader tab; followers read from BroadcastChannel and IndexedDB.

## 8. Realtime transport router, fallback and multi-tab (owner decision Nov 18)

One server-resolved policy (`realtime.mode` poll / hybrid / push, F17 8.6a) and one client router (F26 8.6a). Feature code never sees a transport; both transports feed the same delta-apply pipeline. Effective poll interval = max(requested 1..60 s, instance floor, plan floor, server back-off hint); hidden tabs poll every 60 s.

```mermaid
sequenceDiagram
  autonumber
  participant UI as Feature code (useRealtime)
  participant R as TransportRouter (leader tab)
  participant API as GET /v1/me/realtime-config
  participant PT as PollTransport
  participant PU as PushTransport
  participant S as stream / WebSocket route
  participant SY as GET /v1/sync?since=
  UI->>R: subscribe(inbox, ws), subscribe(list, team A)
  R->>API: fetch config (ETag)
  API-->>R: workspace hybrid 5 s, team A poll 10 s, push_channels issue,inbox,thread, version 42
  R->>PU: start, subscribe(inbox, ws)
  PU->>S: connect with ticket, subscribe inbox
  S-->>PU: subscribed (refused: none)
  R->>PT: start, subscribe(list, team A) at the smallest interval
  loop every effective interval (jitter, hidden 60 s)
    PT->>SY: one batched request, If-None-Match
    SY-->>PT: 204/200 + X-Poll-Interval + X-Realtime-Config-Version
  end
  S-->>PU: invalidate inbox
  PU->>R: deltaSoon()
  R->>SY: delta since last_sync_id
  SY-->>R: packets, same apply pipeline for push and poll
  Note over R,SY: X-Realtime-Config-Version greater than cached: refetch config and re-route scopes
```

```mermaid
sequenceDiagram
  autonumber
  participant R as TransportRouter
  participant PU as PushTransport
  participant PT as PollTransport
  participant S as stream / WebSocket route
  R->>PU: connect
  PU-xS: blocked by proxy or timeout (failure 1, 2, 3)
  PU->>R: 3 consecutive failures
  Note over R: circuit OPEN (fallback_to_poll = true), RealtimeFallback metric
  R->>PT: move push scopes to polling (inbox and open issue at min(interval, 5 s))
  R->>R: deltaSoon() closes the gap
  loop retry 15 s, 30 s, 60 s, 120 s, 240 s
    R->>PU: half-open: one connect attempt
    PU->>S: connect
    alt success
      S-->>PU: subscribed
      Note over R: circuit CLOSED
      R->>PT: unsubscribe the moved scopes after deltaSoon()
    else failure
      PU-xS: still blocked, double the wait
    end
  end
  S-->>PU: close 4403 (scope is poll now) or 4503 (kill switch)
  Note over R: policy decision, not a failure: re-fetch config, poll
```

```mermaid
flowchart TD
  subgraph Tabs
    T1["Tab 1 (leader: Web Lock held)"]
    T2["Tab 2 (follower)"]
    T3["Tab 3 (follower)"]
  end
  T1 -->|"one connection, one poll loop"| NET["stream / WebSocket and GET /v1/sync"]
  T1 -->|"BroadcastChannel: applied deltas and status"| T2
  T1 -->|"BroadcastChannel"| T3
  T2 -.->|"no sockets, no timers"| NET
  T1 -->|"tab closed: lock released"| E["Next tab acquires the lock, catch-up delta, restarts router"]
  CH["Status chip: Live / Polling Ns / Offline"] --- T1
```

## Legend

| Item | Meaning |
|---|---|
| `last_sync_id` | Per-workspace monotonic id from `workspace_sync`, allocated inside each write transaction |
| `change_log` | Compact invalidation rows, 30 day retention, source for poll, push and `GET /v1/sync` |
| `_sid` | Per-row sync id the client stores to ignore stale packets |
| Leader tab | The only tab running worker loops, the router, the push connection and the poll timer, and sending mutations |
| `realtime.mode` | `poll` (no sockets), `hybrid` (push for `realtime.push_channels`, poll the rest), `push` (all channels); resolved by `PolicyFor(workspace, team, user)` |
| `X-Poll-Interval` | Seconds the server asks a client to wait; part of the effective interval |
