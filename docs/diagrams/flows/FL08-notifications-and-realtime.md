# FL08 Notifications and realtime

Features: F17 (primary), F26 (client sync), F20 (Slack/Teams DM). ADR-012 (sync engine). UI: `ui/inbox.md`, `ui/preferences.md`, `ui/responsive-pwa.md`, `ui/shell.md`.

---

## 1. Event to recipients to channels

```mermaid
flowchart TD
    A["Source event on dq-events-notifications"] --> B["Derive candidate types and recipients: subscribers, assignees, mentions, owners"]
    B --> C{"Recipient has read permission under current state"}
    C -- no --> X["Drop"]
    C -- yes --> D{"Actor or machine actor or suppress notifications"}
    D -- "own action without notify_own_changes" --> X
    D -- ok --> E["Pick highest priority type: sla_breach, sla_warning, mention, assignment, customer_reply, reply"]
    E --> F["dedupe_key notif user source_event type, ON CONFLICT DO NOTHING"]
    F --> G["Resolve prefs: user lock, team lock, workspace lock, then user, team, workspace, defaults"]
    G --> H["Insert notifications row and inbox_counters upsert same tx"]
    H --> I["Plan channels: inbox, email, push, slack, teams"]
    I --> J{"Storm guard over 30 rows in 5 min"}
    J -- yes --> K["Restrict to inbox, one system_notice, rest in digest"]
    J -- no --> L["notification_deliveries claim per channel"]
```

**What the user sees:** one inbox row per relevant event with grouped counts per issue; admins can lock a cell so users cannot turn it off.

**What the system does:** consumer is idempotent and ordered per issue (message group `scope.issue_id`); customers get `visibility='customer'` rows, email-first; mention of a customer in an internal comment notifies nobody; retractions delete unread rows on `comment.deleted` and `issue.deleted`.

**Touches:** tables `notifications`, `notification_deliveries`, `notification_defaults`, `user_prefs`, `inbox_counters`, `issue_subscribers`; events `notification.created`, `notification.deleted`; permissions `notification.defaults.manage`, `notification.lock.manage`, `notification.override.user`; RULE-1..17 (F17).

---

## 2. Inbox lifecycle: read, snooze, archive, reminders

```mermaid
stateDiagram-v2
    [*] --> Unread: notification.created
    Unread --> Read: open row or issue opened elsewhere after 2 s
    Read --> Unread: mark unread
    Unread --> Snoozed: snooze until time up to 1 year
    Read --> Snoozed: snooze
    Snoozed --> Unread: tick-snooze 1 min, snooze_woken_at set
    Unread --> Archived: archive or Shift S unsubscribe
    Read --> Archived: archive
    Archived --> Deleted: retention 30 d
    Read --> Deleted: retention 60 d
    Unread --> Deleted: retention 365 d
    Deleted --> [*]
```

**What the user sees:** Unread, All and Snoozed tabs with counters, group by issue toggle, keyboard triage (`E` archive, `H` snooze, `Shift+S` unsubscribe).

**What the system does:** counters updated in the same transaction as every state change and reconciled nightly; `Shift+S` unsubscribes and archives reply and status rows but keeps mentions; `importance='keep'` exempts rows from retention; reminders (one per user and issue) create a `reminder` notification even for archived issues.

**Touches:** tables `notifications`, `inbox_counters`, `reminders`, `issue_subscribers`; events `notification.read|unread|all_read|snoozed|unsnoozed|archived|deleted`, `subscriber.removed`; jobs `tick-snooze`, `retention`; RULE-25..32 (F17).

---

## 3. Delivery: email grace, quiet hours, digests

```mermaid
sequenceDiagram
    autonumber
    participant N as Notifier
    participant D as Dispatcher queue
    participant DB as Postgres
    participant M as Mail provider
    participant TD as tick-digest
    N->>DB: notification_deliveries email scheduled_for now plus 120 s
    D->>DB: at due time re-read notification
    alt read, archived, snoozed or access lost
        D->>DB: status skipped_read (mandatory rows still send)
    else in quiet hours or muted_until
        D->>DB: reschedule to end of window
    else digest_mode not off
        D->>DB: status digested
        TD->>DB: build one digest per user and window, skip empty
        TD->>M: send digest mail
    else
        D->>DB: claim row then send
        D->>M: email, rate limit 20 per hour per user
        M-->>D: ok or retry 30 s 120 s 600 s then failed
    end
```

**What the user sees:** no email for things they already read in the app within two minutes; a daily or weekly digest if chosen; nothing during quiet hours.

**What the system does:** claim-then-send (a crash may duplicate at most one email); overflow beyond rate limits joins the next digest; mandatory (locked) rows skip the read check; recipient language and timezone from `user_prefs`.

**Touches:** tables `notification_deliveries`, `notification_digests`, `user_prefs`; events `notification.digest_sent` and delivery status updates (not webhooked); jobs `tick-digest`, `email.send`; RULE-18..23 (F17).

---

## 4. Web push subscription and delivery

```mermaid
sequenceDiagram
    autonumber
    participant SW as Service worker
    participant UI as App
    participant API as Push API
    participant DB as Postgres
    participant PS as Push service
    UI->>SW: request permission and subscribe
    SW-->>UI: endpoint and keys
    UI->>API: POST push subscription
    API->>DB: push_subscriptions row
    Note over DB: Later a notification with push planned
    DB->>API: dispatcher claims delivery
    API->>PS: send payload with tag group_key (30 per hour, 6 per 5 min)
    alt 404 or 410
        PS-->>API: gone
        API->>DB: failure_count + 1, after 3 revoke, push_subscription.revoked
    else ok
        PS-->>SW: show notification
        SW->>UI: click opens /inbox?n=id
    end
```

**What the user sees:** an optional browser notification that opens the exact inbox row; a banner to re-enable when revoked.

**What the system does:** push needs at least one active subscription; collapse with `tag = group_key`; payload text never contains restricted issue titles.

**Touches:** tables `push_subscriptions`, `notification_deliveries`; events `push_subscription.registered|revoked`; RULE-14, 21, 22, 24 (F17); PWA notes in `ui/responsive-pwa.md`.

---

## 5. Realtime: SSE with poll fallback and delta sync

```mermaid
sequenceDiagram
    autonumber
    participant C as Client leader tab
    participant S as GET /v1/events
    participant P as GET /v1/events/poll
    participant Y as GET /v1/sync
    participant DB as change_log
    C->>Y: bootstrap sections, last_sync_id L
    C->>S: connect with Last-Event-ID L
    S->>S: authenticate, compute filter from authz snapshot
    S->>DB: replay change_log after L
    S-->>C: invalidations type, id, sync_id
    C->>Y: GET sync since L
    Y-->>C: upserts, removes (reason deleted, access_revoked, out_of_scope)
    alt effective mode poll (features.push off, plan, scope), or push blocked
        C->>P: poll since sync_id
        P-->>C: batch of invalidations
    end
    alt 410 sync_expired or schema change
        C->>Y: re-bootstrap, keep pending mutations
    end
```

**What the user sees:** with push deployed (`features.push` on) and effective mode `hybrid`/`push`, changes to subscribed objects show up within about a second; in a default deployment (effective `poll`) everything shows up within about 6 s (poll every 5 s); a connection indicator when offline.

**What the system does:** invalidations carry no data, deltas are visibility filtered, one leader tab per DB (Web Locks) syncs and broadcasts to followers; own mutation echoes are dropped by `_sid`; `access_revoked` tombstones purge restricted rows and detail caches.

**Touches:** tables `change_log`, `outbox`; endpoints `GET /v1/events`, `GET /v1/events/poll`, `GET /v1/sync`, `GET /v1/sync/bootstrap`; client DB `draqen:<ws>:<user>`; RULE-13..16, 25, 26 (F26), stream behaviour F17 section 5.2.

---

## 6. Preference resolution and admin lock

```mermaid
flowchart TD
    A["User toggles a cell in the preference matrix"] --> B["PATCH prefs"]
    B --> C{"Cell locked at workspace, team or user level"}
    C -- yes --> D["422 pref_locked, UI shows Managed by your admin"]
    C -- no --> E{"Channel available: entitlement, linked account, push subscription"}
    E -- no --> F["Cell shown unavailable, deliveries skipped_not_linked"]
    E -- yes --> G["Write user scope row set_by_type user"]
    G --> H["Next event uses resolved value"]
    I["Admin locks cell"] --> J["Applies from next event, past rows untouched"]
```

**What the user sees:** a matrix of notification types by channel with lock icons and explanations.

**What the system does:** resolution order is admin-locked user, locked team, locked workspace, then user, team, workspace, defaults; admin override writes user rows with `set_by_type='admin'`, still editable unless locked.

**Touches:** tables `notification_prefs`, `notification_defaults`, `user_prefs`; events `notification_default.updated`, `user_prefs.updated`; permissions `notification.defaults.manage`, `notification.lock.manage`; RULE-13..17 (F17).

## 7. Realtime transport policy: router and fallback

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
  API-->>R: workspace requested hybrid and effective hybrid (push deployed) 5 s, team A requested poll and effective poll 10 s (scope_poll), push_channels issue,inbox,thread, version 42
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

**What the user sees:** a chip in the top bar: `Live`, `Polling 5s` (the effective interval) or `Offline`; a tooltip says why (live push not enabled on this instance, plan polls, poll-only scope, live connection blocked, another tab holds the connection).

**What the system does:** `GET /v1/me/realtime-config` returns the per-scope decision as requested mode, effective mode and reason (`push_disabled_instance` when `features.push` is off or the kill switch is on, `plan`, `scope_poll`); the client acts on the effective mode only and never opens a socket when it is `poll`; the router keeps one push connection and one batched poll request for all scopes, opens a circuit breaker after 3 push failures and polls instead, retries push with growing waits, pauses when hidden (60 s) or offline, and lets only the leader tab hold connections. The server refuses channels of poll scopes (`4403`), caps connections (`4429`), honours the kill switch (`4503`, push only; collab is unaffected) and can slow polls with `X-Poll-Interval`.

**Touches:** settings `realtime.*`; event `realtime_policy.updated`; endpoints `GET /v1/me/realtime-config`, `GET /v1/sync`; metrics `PropagationMs`, `PollRequests`, `RealtimeFallback`.
