# F17 Notifications, inbox and realtime (hybrid push + poll, sync delta, presence)

- Status: draft (conventions v2; round 3 applied Nov 22, batch 20).
- Phase: 1 (inbox, poll, sync server side; push is built behind `features.push=off`), 2 (push, Slack/Teams, digests polish). Priority: P0. Stream: S6 backend + U3 UI.
- Slices (R3B-C1): **a** notifications and inbox; **b** sync and poll; **c** strict data rules (U42 to U45 with F26-U48 to U51), sequenced after first release; units carry a `Slice` column. One file until the next version bump.
- Round 3 decisions: R3B-S2 (ids not titles), S4 (wake-only frames), L1 (per-user cursor), R1 (retention), C1 (slices).
- Depends on: F16 (email sender), F20 (Slack/Teams poster), F26 (UI sync engine, client of the sync endpoints), 01 authz, 02 issues, 06 platform tables.

**F30 note (Nov 20, batch 13):** sync bootstrap, Hydrate and delta exclude `storage_tier = 'archived'` issues; tiering emits one tombstone (`reason=tiered`) per issue. See `F30-archive-tiering.md` section 5 and F30-U07.
**Strict data rules note (Nov 20, batch 14, D-BDB-8):** F17 also owns the server side of browser-side encryption at rest: endpoint `POST /v1/sync/storage-key`, table `browser_store_keys` (`data-model/06` section 32), the workspace policy `security.strict_data_rules` and its settings overlay, key rotation and revocation, and the admin toggle page. Design: section 8.9a; client and format: `browser-database.md` section 16.
Blocks: every UI feature (they subscribe to invalidations and deltas), F26 end-to-end.

Inputs read: `ui/inbox.md`, `ui/shell.md`, `ui/preferences.md`, `ui/responsive-pwa.md`, `catalogs/events.md` (1.1-1.8, 3.16, 4.2, 4.4, 5, 7), `data-model/06` sections 8 and 9.5-9.6, `data-model/05` 6.8 (presence), `data-model/02` 3.13 (subscribers) and 3.28 (S1), `12-api-conventions.md` 4-10, ADR-004/008/011/012, `15-performance-budget.md`, `08-keyboard-shortcuts.md`, `catalogs/permissions.md` 2.11.

---

## 1. Summary and scope

**In scope (launch)**
- **Generation**: the `events-notifications` consumer (`notify.Fanout`): event -> candidate recipients -> read-permission and S1 re-check -> prefs/locks -> dedupe -> `notifications` + `notification_deliveries` rows -> channel jobs. Types: the 17 of `notification_types` (06 8.1).
- **Prefs**: matrix type x channel at workspace, team, user scope; admin override and locks; digests; quiet hours; DND (`muted_until`); snooze presets; reminders.
- **Inbox API + UI** (`/inbox`, list + live preview, group by issue, filters, shortcuts), **bell panel**, customer notification centre (minimal).
- **Channels**: inbox (the row), email (via F16), Slack/Teams DM (via F20), web push (VAPID, service worker).
- **Retention and importance marking** (60 d read default, `not_important`/`keep`).
- **Realtime (hybrid, D-F17-1 / D-F27-5 answered Nov 17)**: **push** only for the open issue (`issue:<id>`, with its comments), the user's `inbox` and the active comment thread (`thread:<type>:<id>`); **everything else polls** within seconds (`GET /v1/events/poll`; cadence is the effective `realtime.poll_interval_s`, default 5 s visible and 60 s hidden, section 8.6a and ADR-012 amendments). **First release: poll, `/v1/sync` and `/v1/sync/head`; push (SSE container mode, WebSocket) is built behind `features.push=off` and verified in container mode.** Push transport is SSE (`stream` Lambda Function URL with response streaming; always in container/on-prem mode) or, on Lambda by default, the WebSocket events route (`pushTransport`, F27 6.7, unit U32). Channel filtering, customer/guest audience filtering, coalescing, resume by `Last-Event-ID` unchanged. Targets: subscribed objects < 1 s p95, lists/boards < 5 s p95 **when the effective mode is `hybrid`/`push`**; with effective `poll` everything is < 5-6 s p95 (poll every 5 s). **Requested vs effective (Nov 19, binding, 8.6a):** `realtime.mode` (default `hybrid`) is only what a scope asks for; the server computes the effective mode and it is `push`/`hybrid` only if the deployment flag `features.push` (F27 6.11; **off in template/default deployments**, on in our production) is on AND `realtime.instance_push_enabled` is true AND the workspace plan/connection cap allows; otherwise `poll`. Push uses its own transport (never the collab WebSocket API of F12) and collab never depends on push.
- **Server side of sync**: `GET /v1/sync` (delta packets), `GET /v1/sync/bootstrap` (cursor-paged scoped snapshot), visibility filtering, tombstones, `sync_expired`; provider registry other modules plug into. F26 owns the client engine and consumes exactly these shapes.
- **Presence** client contract (heartbeat response lists others) on top of 05's `presence` table; rate limiting of push/email/chat.

**Pulse (after first release, proposal batch 26):** Linear's Pulse is defined here as a feed of project and initiative updates plus the notification digest (`notification_digests`); catalog M2, P3, about 4 to 6 units, no unit yet. **Out of scope**: email template rendering and SES delivery (F16); Slack/Teams OAuth, linking and posting internals (F20); the client sync engine, IndexedDB, local query engine (F26); collaborative document WebSocket (`doc_updates`, F12; separate API, gated by `features.collab`, never carries push frames); webhook delivery (webhooks module); email-in. Triage inbox keys `1..3` (triage feature) only share the inbox shell route; this doc exposes `snooze` for them (same `snoozed_until`).

**Links**: UI `ui/inbox.md`; ADR-004 (queues), ADR-008 (visibility in the query), ADR-011 (`stream` Lambda), ADR-012 (sync engine); data model 06 sections 8, 9.5, 9.6.

---

### 1.1 Problem statement, goals, non-goals, terms (AB-12, AB-05)

**Problem.** Users need to learn what changed (inbox, email, push, chat) and clients need a delta feed, without any of that becoming a path to restricted data or a lock on the shared workspace counter.

**Goals.** Ids-only notifications; per-user cursor for private data; wake-only frames; every channel authorised; poll and `/v1/sync` verified in the first release; push built behind `features.push=off`.

**Non-goals.** Email template rendering and SES (F16); Slack/Teams internals (F20); the client engine (F26); collaborative documents (F12); push for customers; presence for customers.

**Terms.** `SYS` claim function: the cross-tenant function that claims due rows with `FOR UPDATE SKIP LOCKED` for tick jobs. `AU` in the audit column of the permission table: the audit row kind written for that action (see `catalogs/permissions.md`). R13, R14, N8 c, N22 and `CI`: references into the decision log (`features/DECISIONS-ANSWERED.md`) and `data-model/06`; definitions not restated here (open: a shared glossary entry, `glossary.md`). VAPID (RFC 8292 application server keys), EMF (CloudWatch Embedded Metric Format), DLQ (dead-letter queue) and Floci (the local AWS emulator used in tests) are standard terms.

**Alternatives considered.**

| Alternative | Outcome |
|---|---|
| Titles in the payload (render speed) | rejected: leaks after narrowing; a join per page replaces it (R3B-S2) |
| Workspace counter for private rows, allocate last | kept only as the fallback with load gates (R3B-L1 b) |
| Sequence plus visibility horizon | rejected: `pg_snapshot_xmin` is database-wide (UNVERIFIED reviewer recall) |
| Per-entity frames everywhere | rejected: the coarse filter cannot prove no restricted id was sent (R3B-S4 c) |
| Split into three files now | deferred to the next version bump (R3B-C1 b) |

**Risks and mitigations.**

| Risk | Impact | Mitigation | Decision | Test |
|---|---|---|---|---|
| Restricted title in inbox | leak | ids only, join under predicate | R3B-S2 | F17-U06, S1-T13 |
| Frame leak on coarse filter | leak | wake-only, fail-closed providers | R3B-S4 | F17-U14 |
| Counter lock pile-up | latency | per-user cursor, `NextSyncID` last | R3B-L1 | load gate (UNVERIFIED) |
| Push SSRF | host access | F19 egress client at registration and send | AB-07 | F17-U10, U22 |
| Erased user stays in `change_log` scope | privacy | scrub in partition-drop job | R3B-R1 | F17-U11 |

## 2. Dependencies

### 2.1 Consumed

| From | Interface (assumed exactly) | Use |
|---|---|---|
| 01 authz | `authz.CanReadMany(ctx, ws uuid.UUID, userIDs []uuid.UUID, ref authz.EntityRef) ([]uuid.UUID, error)` returns the subset that may read `ref` under the **current** permission state including S1 predicate L1/L1b and customer-visibility (events 4.2 step 3) | recipient filter |
| 01 authz | `authz.Plan(actor, atom) Plan`, `authz.SQL(plan, alias, cols) (frag string, args []any)`, `authz.SQLChild(plan, 'i', 'c.issue_id')`, `authz.Snapshot(ctx, actor) Snapshot{TeamIDs []uuid, MemberType, CustomerIDs []uuid, ContactIDs []uuid, LevelIDs []uuid, Version int64}` | list/sync/stream filters |
| 02 issues | tables `issue_subscribers(issue_id,user_id,state,source)`, `issue_assignees`, `comments`, `mentions`; service `issues.port.Unsubscribe(ctx, tx, issueID, userID, reason string)` emits `subscriber.removed` | recipients, `Shift+S` |
| 06 platform | tables `notification_types`, `notifications`, `notification_deliveries`, `notification_prefs`, `notification_user_settings`, `notification_digests`, `inbox_counters`, `push_subscriptions`, `reminders`, `workspace_sync`, `change_log`, `outbox`, `jobs`; `platform.NextSyncID(ctx, tx, ws, n int) (int64, error)`; `platform.Outbox.Write(ctx, tx, []Event)`; `platform.Setting(ctx, ws, key) (any, error)`; `platform.RateLimit.Take(ctx, key string, cost int, rate Rate) (ok bool, retryAfter time.Duration)` | storage, events |
| F16 email | **missing in F16 until unit F16-U30 lands (INTEGRATION-REPORT)**: `email.Outbound.Enqueue(ctx context.Context, tx pgx.Tx, m email.Outbound) (messageID uuid.UUID, err error)` with `Outbound{WorkspaceID, TemplateKey string, To []Address, Language string, Params map[string]any, IssueID *uuid.UUID, NotificationID *uuid.UUID, DigestID *uuid.UUID, Headers map[string]string, Priority int}`; F16 writes `email_messages`, honours `email_suppressions`, emits `email_message.*`. Templates owned by F16: `notification_instant`, `notification_digest`, keyed per type via `Params.type`. | email channel |
| F20 chat | `chat.Sender.Send(ctx, r SendRequest) (SendResult, error)` with `SendRequest{WorkspaceID, UserID, Provider (slack|teams), Card, DedupeKey}`; errors `chat.ErrNoLinkedAccount`, `chat.ErrIntegrationDown` (F20 section 2.2; F20 wins; there is no `chat.DM`, `ErrNotLinked`, `ErrRateLimited` or `chat.Linked`: linked-state is read from the `Send` error, rate limiting is handled inside F20's sender queue) | Slack/Teams channel |
| 05 presence | table `presence`; `presence.Upsert(ctx, ws, issueID, userID, clientID, state, composingVis)`; `presence.List(ctx, ws, issueID, excludeUser) []PresenceRow` | presence |
| Entity owners | register `syncapi.Provider` (2.2) | sync |
| F00 tenant KMS | `ports.Keybox` / `tenantkms` (`tenantkms.Provider.DataKey(ctx, placement, generation)` returns the plain workspace data key in memory only; the port itself offers `GenerateDEK`, `Unwrap`, `Rewrap` with an aad; F00-U48, F27-I47) | HKDF root of device keys (8.9a) |
| F01 sessions | table `user_sessions`, event `auth.session_revoked`, job `auth.gc_sessions`, `auth.revoke_sessions_for_member` | revoke device keys on sign-out, session revoke, member removal |
| F03 settings | resolver and write path (F03-04, F03-05), registry loader (F03-03) | strict overlay stage, `security.strict_*` keys |
| F25 entitlements | `entitlements.Has(ws, 'strict_data_rules')`, `workspace_addons` (13.5a) | plan gate (Enterprise or add-on) |
| F26 | consumes `SyncPacket`, `BootstrapPage`, SSE message shapes below | client |
| Issue detail (F05) | React component `<IssueDetail host="peek" ref="DQ-123" onClose listContext />` from `src/features/issue-detail` (F05 section 9; there is no `IssuePeek`) | inbox preview |

### 2.2 Provided

```go
// internal/syncapi/provider.go  — implemented by each entity owner, registered at startup
type Provider interface {
    Type() string                         // "Issue", "Comment", "Label", ... = change_log.entity_type
    Bootstrap(ctx context.Context, a Actor, sc Scope, cur Cursor, limit int) (Page, error)
    // Hydrate returns the entities the actor may see right now. Ids missing from Visible are tombstoned.
    Hydrate(ctx context.Context, a Actor, ids []uuid.UUID) (Hydrated, error)
    // Coarse is a cheap SQL fragment over change_log columns (scope/audience) that never excludes a row the actor
    // may see. It may include extras ONLY inside the server: nothing derived from an extra row ever reaches the client
    // (R3B-S4). A provider that cannot evaluate a row drops it (fail closed); the provider contract test fails a
    // provider that emits an id it cannot authorise. Used to skip other teams' rows before hydration.
    Coarse(a Actor, alias string) (frag string, args []any)
}
type Hydrated struct{ Visible map[uuid.UUID]Entity; Version func(Entity) int64 }
type Entity struct{ ID uuid.UUID; Version int64; Data json.RawMessage } // Data = customer/guest-projected for those members
type Actor struct{ UserID, WorkspaceID uuid.UUID; MemberType string; Snap authz.Snapshot }
type Scope struct{ Teams []uuid.UUID; Days int; Sections []string }  // from query
type Page struct{ Rows []Entity; Next *Cursor }

// internal/realtime
type Tailer interface { // change_log tail; container mode adds LISTEN/NOTIFY wake
    Since(ctx context.Context, ws uuid.UUID, after int64, limit int) ([]ChangeRow, error)
    Latest(ctx context.Context, ws uuid.UUID) (int64, error)       // SELECT last_sync_id FROM workspace_sync
    Oldest(ctx context.Context, ws uuid.UUID) (int64, error)       // retention floor
    Wake(ctx context.Context, ws uuid.UUID) <-chan struct{}        // may be nil in Lambda mode
}

// internal/notify
type Fanout interface{ Handle(ctx context.Context, ev outbox.Event) error }          // queue handler
type Recipients interface{ Resolve(ctx context.Context, ev outbox.Event) ([]Candidate, error) }
type Candidate struct{ UserID uuid.UUID; Type string; GroupKey string; Reason string; Mandatory bool; Subject Subject }
```

Events provided: `notification.*`, `notification_prefs.updated`, `notification_default.updated`, `reminder.*`, `push_subscription.*` (names exactly as catalogue 3.16). Store entities provided to F26: `Notification`, `NotificationPrefs`, `InboxCounters`, `Reminder`.

---

## 3. Data

All tables exist in `data-model/06` (8.1-8.9, 9.5, 9.6); nothing is redefined here. Requests (migration additions, owner 06; **ordering**: after 06 migrations for `notifications`/`change_log`, before this feature's code):

| # | Request | Why |
|---|---|---|
| R1 | `notifications.surfaced_at timestamptz not null` (set = `created_at` on insert, = `now()` by the wake sweep). Replace the two inbox indexes with `(workspace_id, user_id, surfaced_at desc, id desc) WHERE archived_at IS NULL` and `... AND read_at IS NULL` | a woken snooze reappears at the top without rewriting the partition key |
| R2 | `notification_user_settings.notify_own_changes boolean not null default false` | events 4.2 step 2 "notify me of my own changes" |
| R3 | `notification_deliveries.status` check extended with `skipped_read`, `rate_limited`, `skipped_not_linked`, `skipped_expired`; same enum extension for `notification.dispatched.status` (see `catalogs/addenda/F17-events.md`) | read-before-send, rate limits |
| R4 | `change_log.action` check extended with `revoke` (access lost, tombstone) and `scope` may carry `prev_team_id`, `prev_security_level_id`, `prev_customer_ids` (set by the emitting module on visibility-changing updates) | tombstones for users who lost access (ADR-012) |
| R5 | `change_log.security_level_id uuid null` plus index `(workspace_id, sync_id) WHERE security_level_id IS NOT NULL` not needed; filter evaluated in hydration (restricted issues are never frame ids, S1 L26). Column only so the server can skip restricted rows for non-members cheaply | S1 |
| R6 | `notification_types.min_plan_channels` seed: `slack`,`teams` -> entitlement `chat_integrations`; `email`,`push`,`inbox` -> none | plans |
| R7 | `POST /v1/presence` response gains `others[]` (05 owner) | presence without a second call |
| R8 | settings keys (03 `settings`): `notify.email_grace_seconds` (default 120), `notify.push_grace_seconds` (15), `notify.group_mention_cap` (200), `notify.storm_threshold` (30 per user per 5 min), `retention.notification_days` (exists, 60), `rt.sse_enabled` (true), `rt.poll_interval_ms` (750), `sync.bootstrap_days` (90) | tunables |
| R9 | `stream_connections.transport text not null default 'sse' check in ('sse','ws')`, `channels text[] not null default '{}'`; WebSocket mode stores the API Gateway `connection_id` of the **separate push API** (`features.push=ws`, F27 6.11; never the collab API) in `conn_id` (F27 6.7); no row is ever written when `features.push=off` | hybrid push transport, per-channel fan-out |

| R10 | Global snooze index `notifications (snoozed_until) WHERE snoozed_until IS NOT NULL AND read_at IS NULL` (cross-tenant `tick-snooze`; one workspace per transaction) | timers |
| R11 | `notifications.inbox_seq bigint not null` (per-user cursor value from `inbox_counters.inbox_seq`, R3B-L1) with partial index `(workspace_id, user_id, inbox_seq) WHERE archived_at IS NULL`; replaces `change_log` rows for private rows | per-user sync |
| R12 | `inbox_counters.inbox_seq bigint not null default 0` (bumped in the user's existing counters row, F00 U65 per-user cursor) | per-user sync |

Hot queries rely on these indexes (all in 06): `notifications (workspace_id,user_id,surfaced_at desc,id desc) WHERE archived_at IS NULL` (R1), unique `(workspace_id,user_id,dedupe_key,created_at)`, `(workspace_id,user_id,snoozed_until)`, `(workspace_id,user_id,issue_id,created_at desc)`, `notification_deliveries (scheduled_for) WHERE status='queued'`, `change_log (workspace_id,sync_id,seq)`, `push_subscriptions (workspace_id,user_id) WHERE revoked_at IS NULL`, `reminders (remind_at) WHERE state='pending'`.

---

## 4. API contract

Conventions per `12-api-conventions.md`: keyset cursors, `nodes/page_info` shape, `Idempotency-Key` on POST/PATCH (24 h), error codes (`unauthenticated forbidden not_found validation_failed conflict ratelimited entitlement_required`, `sync_expired` 410). `gate_failed` never occurs on this surface (no workflow transitions); notification endpoints are not gated. All `/v1/notifications*`, `/v1/me/*` operations require only baseline `me.notifications.manage` (or `me.reminders.manage` for reminders, batch 33), allowed for staff, customers and guests; customers only ever see `visibility='customer'` rows.

Rate-limit cost (leaky bucket 8): list 1 + 0.1/row, counts 1, PATCH/batch 1, mark-all-read 5, prefs 1, sync delta 2 + 0.05/entity, bootstrap page 5, poll 1 (0 when 204), SSE connect 5. Per-user SSE connections: max 6 (older closed with `event: bye`).

**Idempotency / concurrency**: PATCH of a notification is idempotent by state (setting `read=true` twice is a no-op). Prefs PATCH accepts `expected_version` (the `version` of the matrix) and answers `409 conflict` with the current object. Delete/archive of a missing id answers 204 (idempotent).

```yaml
# contract/notifications-realtime.yaml
openapi: 3.1.0
info: {title: Draqen notifications, realtime and sync, version: 0.1.0}
paths:
  /v1/notifications:
    get:
      operationId: listNotifications
      summary: Inbox list (own rows only). Group-by-issue is a server fallback; the UI normally groups locally.
      x-permission: me.notifications.manage
      x-rate-cost: "1 + 0.1/row"
      parameters:
        - {name: filter, in: query, schema: {type: string, enum: [unread, all, snoozed, archived], default: all}}
        - {name: types, in: query, schema: {type: array, items: {$ref: '#/components/schemas/NotificationType'}}, style: form, explode: false}
        - {name: issue_id, in: query, schema: {type: string, format: uuid}}
        - {name: group, in: query, schema: {type: string, enum: [none, issue], default: none}}
        - {name: q, in: query, schema: {type: string, maxLength: 200}, description: "match over payload summary/issue key/title (trigram on payload->>'issue_title' and key)"}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 100, default: 50}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPage'}}}}
        '400': {$ref: '#/components/responses/ValidationFailed'}
        '429': {$ref: '#/components/responses/RateLimited'}
  /v1/notifications/{id}:
    parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
    get:
      operationId: getNotification
      x-permission: me.notifications.manage
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Notification'}}}}
        '404': {$ref: '#/components/responses/NotFound'}
    patch:
      operationId: patchNotification
      x-write-envelope: issue-family
      summary: Read/unread, snooze/unsnooze, archive/unarchive, importance. Idempotent.
      x-permission: me.notifications.manage
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              minProperties: 1
              properties:
                read: {type: boolean}
                snoozed_until: {type: [string, 'null'], format: date-time, description: "must be in the future and <= 1 year; null cancels"}
                archived: {type: boolean}
                importance: {type: string, enum: [normal, not_important, keep]}
                via: {type: string, enum: [open, key, preview], description: "recorded in notification.read"}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [success, notification, last_sync_id], properties: {success: {type: boolean}, notification: {$ref: '#/components/schemas/Notification'}, counters: {$ref: '#/components/schemas/InboxCounters'}, last_sync_id: {type: integer, format: int64}}}}}}
        '404': {$ref: '#/components/responses/NotFound'}
        '422': {$ref: '#/components/responses/ValidationFailed'}
    delete:
      operationId: deleteNotification
      x-write-envelope: bare
      summary: "Backspace = archive; ?hard=true deletes (Shift+Backspace on read rows). Idempotent."
      x-permission: me.notifications.manage
      parameters: [{name: hard, in: query, schema: {type: boolean, default: false}}]
      responses: {'204': {description: Deleted or archived}}
  /v1/notifications/batch:
    post:
      operationId: batchNotifications
      x-write-envelope: issue-family
      summary: Bulk operation on up to 200 ids, or on a filter (delete_read, archive_read).
      x-permission: me.notifications.manage
      x-rate-cost: 2
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [op]
              properties:
                op: {type: string, enum: [read, unread, archive, delete, snooze, importance, delete_read, unsubscribe_issues]}
                ids: {type: array, maxItems: 200, items: {type: string, format: uuid}}
                snoozed_until: {type: string, format: date-time}
                importance: {type: string, enum: [normal, not_important, keep]}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {success: {type: boolean}, affected: {type: integer}, counters: {$ref: '#/components/schemas/InboxCounters'}, last_sync_id: {type: integer, format: int64}}}}}}
  /v1/notifications/mark-all-read:
    post:
      operationId: markAllRead
      x-write-envelope: bare
      x-permission: me.notifications.manage
      x-rate-cost: 5
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                before: {type: string, format: date-time, description: "defaults to now(); newer rows stay unread"}
                types: {type: array, items: {$ref: '#/components/schemas/NotificationType'}}
                issue_id: {type: string, format: uuid}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {count: {type: integer}, counters: {$ref: '#/components/schemas/InboxCounters'}}}}}}
  /v1/notifications/counts:
    get:
      operationId: notificationCounts
      x-permission: me.notifications.manage
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/InboxCounters'}}}}
  /v1/me/notification-prefs:
    get:
      operationId: getMyNotificationPrefs
      summary: Effective matrix (type x channel) with provenance, digest, quiet hours, snooze presets.
      x-permission: me.notifications.manage
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPrefs'}}}}
    patch:
      operationId: patchMyNotificationPrefs
      x-write-envelope: bare
      x-permission: me.notifications.manage
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPrefsPatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPrefs'}}}}
        '409': {$ref: '#/components/responses/Conflict'}
        '422':
          description: "validation_failed; code `pref_locked` when a cell is locked (details.cells[])"
          content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}
  /v1/admin/users/{id}/notification-prefs:
    parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
    get:
      operationId: adminGetUserNotificationPrefs
      x-permission: notification.override.user
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPrefs'}}}}
        '403': {$ref: '#/components/responses/Forbidden'}
    patch:
      operationId: adminPatchUserNotificationPrefs
      x-write-envelope: bare
      summary: Writes user-scope rows with set_by_type='admin' (shown to the user as "managed"); audited (security-level audit not required, `log`).
      x-permission: notification.override.user
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPrefsPatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationPrefs'}}}}
  /v1/workspace/notification-defaults:
    get:
      operationId: getNotificationDefaults
      x-permission: notification.defaults.manage
      parameters: [{name: team_id, in: query, schema: {type: string, format: uuid}}]
      responses: {'200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationDefaults'}}}}}
    patch:
      operationId: patchNotificationDefaults
      x-write-envelope: bare
      x-permission: notification.defaults.manage
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/NotificationDefaultsPatch'}}}
      responses: {'200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationDefaults'}}}}}
  /v1/workspace/notification-locks:
    put:
      operationId: putNotificationLocks
      x-write-envelope: bare
      summary: Replace the set of mandatory (locked) type x channel cells. Only types with notification_types.lockable.
      x-permission: notification.lock.manage
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [locks]
              properties:
                team_id: {type: [string, 'null'], format: uuid}
                locks: {type: array, items: {type: object, required: [type, channel], properties: {type: {$ref: '#/components/schemas/NotificationType'}, channel: {$ref: '#/components/schemas/Channel'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/NotificationDefaults'}}}}
        '422': {$ref: '#/components/responses/ValidationFailed'}
  /v1/me/push-subscriptions:
    get:
      operationId: listPushSubscriptions
      x-permission: me.notifications.manage
      responses: {'200': {description: OK, content: {application/json: {schema: {type: object, properties: {vapid_public_key: {type: string}, nodes: {type: array, items: {$ref: '#/components/schemas/PushSubscription'}}}}}}}}
    post:
      operationId: registerPushSubscription
      x-write-envelope: bare
      summary: Upsert by endpoint. Auth secret is envelope-encrypted server side and never returned.
      x-permission: me.notifications.manage
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [endpoint, keys]
              properties:
                endpoint: {type: string, format: uri, maxLength: 2048, description: "https only; validated at registration and at send with the F19 egress client (RULE-1: dial-time IP pinning, no redirects, global unicast addresses only, default allow-list of known push services)"}
                keys: {type: object, required: [p256dh, auth], properties: {p256dh: {type: string}, auth: {type: string}}}
                device_label: {type: string, maxLength: 80}
                expiration_time: {type: [string, 'null'], format: date-time}
      responses:
        '201': {description: Registered, content: {application/json: {schema: {$ref: '#/components/schemas/PushSubscription'}}}}
        '422': {$ref: '#/components/responses/ValidationFailed'}
  /v1/me/push-subscriptions/{id}:
    delete:
      operationId: revokePushSubscription
      x-write-envelope: bare
      x-permission: me.notifications.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses: {'204': {description: Revoked}}
  /v1/me/push-subscriptions/test:
    post:
      operationId: testPush
      x-write-envelope: bare
      summary: Sends one test push to all own devices (rate limit 3/hour).
      x-permission: me.notifications.manage
      responses: {'202': {description: Accepted}, '429': {$ref: '#/components/responses/RateLimited'}}
  /v1/issues/{id}/reminder:
    parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
    put:
      operationId: setReminder
      x-write-envelope: bare
      summary: One pending reminder per (user, issue); replaces the pending one. Issue must be readable.
      x-permission: me.reminders.manage
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [remind_at], properties: {remind_at: {type: string, format: date-time}, note: {type: string, maxLength: 500}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Reminder'}}}}
        '404': {$ref: '#/components/responses/NotFound'}
    delete:
      operationId: cancelReminder
      x-write-envelope: bare
      x-permission: me.reminders.manage
      responses: {'204': {description: Canceled or none}}
  /v1/me/reminders:
    get:
      operationId: listReminders
      x-permission: me.reminders.manage
      parameters: [{name: state, in: query, schema: {type: string, enum: [pending, fired, canceled], default: pending}}]
      responses: {'200': {description: OK, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Reminder'}}}}}}}}
  /v1/events:
    get:
      operationId: streamEvents
      summary: >
        SSE invalidation stream served by the `stream` Lambda Function URL (also routed here in container mode). **Hybrid**: only push channels `inbox`, `issue:<uuid>` and `thread:<type>:<uuid>` are streamed (plus all channels when instance setting `rt.mode=push-all` or container mode); `ws`, `user`, `sys`, `queue`, `job` are polled and are answered in the first `subscribed` event as `poll_channels`.
        Content-Type text/event-stream. Resume with Last-Event-ID (= sync_id). Closed by the server after <= 14 min
        with `event: reconnect`; client reconnects immediately with Last-Event-ID.
      x-permission: workspace.read
      x-rate-cost: 5
      parameters:
        - {name: channels, in: query, schema: {type: string, default: "ws,inbox,user"}, description: "comma list of inbox, issue:<uuid>, thread:<type>:<uuid> (push in hybrid mode); ws, user, sys, queue:<uuid>, job:<uuid> accepted but moved to poll_channels in hybrid mode; max 20 entries"}
        - {name: since, in: query, schema: {type: integer, format: int64}, description: "used when Last-Event-ID header is absent"}
        - {name: Last-Event-ID, in: header, schema: {type: integer, format: int64}}
      responses:
        '200':
          description: "Events: invalidate | resync | reconnect | bye | ping(comment). See section 5.2."
          content: {text/event-stream: {schema: {type: string}}}
        '401': {$ref: '#/components/responses/Unauthenticated'}
        '410': {description: "sync_expired: since older than change_log retention; client must bootstrap", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
        '429': {$ref: '#/components/responses/RateLimited'}
  /v1/events/poll:
    get:
      operationId: pollEvents
      summary: Same objects as the stream as a JSON array; the primary transport for non-push channels in hybrid mode. 204 (empty body, headers `X-Last-Sync-Id` and `X-Poll-After-Ms`) when nothing. wait>0 long-polls up to 20 s (not used by the web client in hybrid mode; plain short polls).
      x-permission: workspace.read
      parameters:
        - {name: since, in: query, required: true, schema: {type: integer, format: int64}}
        - {name: channels, in: query, schema: {type: string, default: "ws,inbox,user"}, description: "poll covers the non-push channels in hybrid mode (ws, user, sys, queue, job) and may also include the push channels as a safety net"}
        - {name: limit, in: query, schema: {type: integer, minimum: 1, maximum: 500, default: 200}}
        - {name: wait, in: query, schema: {type: integer, minimum: 0, maximum: 20, default: 0}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/PollResponse'}}}}
        '204': {description: Nothing new within wait}
        '410': {description: sync_expired, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
  /v1/sync:
    get:
      operationId: syncDelta
      summary: Delta packet of visibility-filtered entities changed after `since`.
      x-permission: me.drafts.manage
      x-rate-cost: "2 + 0.05/entity"
      parameters:
        - {name: since, in: query, required: true, schema: {type: integer, format: int64, minimum: 0}}
        - {name: types, in: query, schema: {type: string}, description: "comma list of entity types; default = all synced types for the member"}
        - {name: limit, in: query, schema: {type: integer, minimum: 1, maximum: 1000, default: 500}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/SyncPacket'}}}}
        '400': {description: "since greater than last_sync_id", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
        '410': {description: "sync_expired (since < retention floor): full bootstrap required", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
  /v1/sync/bootstrap:
    get:
      operationId: syncBootstrap
      summary: Scoped snapshot, cursor-paged; `last_sync_id` is read BEFORE any data page and repeated in every page.
      x-permission: me.drafts.manage
      x-rate-cost: 5
      parameters:
        - {name: sections, in: query, schema: {type: string}, description: "comma list: meta, notifications, issues, comments, planning, views, customers; default per member type"}
        - {name: teams, in: query, schema: {type: string}, description: "comma uuids, intersected with the member's visible teams"}
        - {name: days, in: query, schema: {type: integer, minimum: 1, maximum: 365}, description: "issues open or updated in the last N days; default setting sync.bootstrap_days (90)"}
        - {name: cursor, in: query, schema: {type: string}}
        - {name: limit, in: query, schema: {type: integer, minimum: 50, maximum: 2000, default: 1000}}
      responses:
        '200': {description: OK (gzip), content: {application/json: {schema: {$ref: '#/components/schemas/BootstrapPage'}}}}
  /v1/sync/storage-key:
    post:
      operationId: issueStorageKey
      x-write-envelope: bare
      summary: "Strict data rules only. Registers the browser profile (first call) and returns the per-device key the client uses to encrypt its local database. The key is derived, never stored, and the response is never cached."
      x-permission: me.drafts.manage
      x-rate-cost: 3
      x-rate-limits: "user 20/h (burst 10), device 6/min, ip 60/min (dimension endpoint:sync.storage_key)"
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/StorageKeyRequest'}}}
      responses:
        '200': {description: OK, headers: {Cache-Control: {schema: {type: string, example: "no-store"}}}, content: {application/json: {schema: {$ref: '#/components/schemas/StorageKey'}}}}
        '403': {description: "strict_data_rules_off (policy disabled: wipe and bootstrap normally), storage_key_memory_only (strict_local_storage=memory: do not persist), forbidden, not_a_member", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
        '422': {description: validation_failed (device_id not a uuid, label too long), content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
        '429': {description: "ratelimited, with Retry-After", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
  /v1/sync/storage-key/{device_id}:
    delete:
      operationId: revokeStorageKey
      x-write-envelope: bare
      summary: "Revoke the caller's own device key (sign-out, remove device). Idempotent; zeroes the salt, so the local encrypted copy can never be opened again."
      x-permission: me.sessions.manage
      parameters:
        - {name: device_id, in: path, required: true, schema: {type: string, format: uuid}}
      responses:
        '204': {description: Revoked (or already revoked or unknown)}
  /v1/workspace/strict-data-rules:
    get:
      operationId: getStrictDataRules
      summary: "Policy, effective profile, entitlement state and aggregate device counts (no ids, no keys)."
      x-permission: security_policy.read
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/StrictDataRules'}}}}
    put:
      operationId: setStrictDataRules
      x-write-envelope: bare
      summary: "Enable or disable the policy and set `local_storage` and `key_rotate_days`. Enabling needs the entitlement or an active add-on (403 entitlement_required); disabling is always allowed and crypto-shreds every device key of the workspace before the setting commits."
      x-permission: security_policy.manage
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/StrictDataRulesWrite'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/StrictDataRules'}}}}
        '403': {description: entitlement_required, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
        '409': {description: "version_conflict (expected_version) or confirmation_mismatch (typed workspace name wrong on disable)", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
  /v1/workspace/strict-data-rules/rotate-keys:
    post:
      operationId: rotateStorageKeys
      x-write-envelope: bare
      summary: "Admin remote wipe: shred (no previous key) the device keys of one user or of the whole workspace. Online devices lock at the next config frame and wipe; offline devices wipe at next contact."
      x-permission: security_policy.manage
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [scope], properties: {scope: {type: string, enum: [user, workspace]}, user_id: {type: string, format: uuid}, confirm: {type: string, description: "workspace name, required for scope=workspace"}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {keys_revoked: {type: integer}, users: {type: integer}}}}}}
        '409': {description: confirmation_mismatch, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
  /v1/presence:
    post:
      operationId: heartbeatPresence
      x-write-envelope: issue-family
      summary: "Owned by 05; F17 adds `others[]` to the response (request R7). Customers get 403."
      x-permission: servicedesk.presence
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [issue_id, state, client_id], properties: {issue_id: {type: string, format: uuid}, state: {type: string, enum: [viewing, composing]}, composing_visibility: {type: string, enum: [external, internal]}, client_id: {type: string, maxLength: 64}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, properties: {others: {type: array, items: {$ref: '#/components/schemas/PresenceRow'}}, ttl_s: {type: integer, example: 30}}}}}}
components:
  schemas:
    StorageKeyRequest:
      type: object
      required: [device_id]
      properties:
        device_id: {type: string, format: uuid, description: "created by the browser once per profile"}
        have_epoch: {type: integer, minimum: 1, description: "epoch recorded in the local meta[crypto]; absent for a new database"}
        label: {type: string, maxLength: 80}
    StorageKey:
      type: object
      required: [device_id, key_epoch, key, alg, kdf, ttl_s, policy_version]
      properties:
        device_id: {type: string, format: uuid}
        key_epoch: {type: integer}
        key: {type: string, description: "base64url, 32 bytes; derived with HKDF-SHA256; hold in memory only"}
        alg: {type: string, enum: [A256GCM]}
        kdf: {type: string, enum: [HKDF-SHA256]}
        previous: {type: object, nullable: true, description: "graceful rotation window", properties: {key_epoch: {type: integer}, key: {type: string}, valid_until: {type: string, format: date-time}}}
        ttl_s: {type: integer, example: 86400}
        policy_version: {type: integer}
        registered: {type: boolean, description: "true on the first call for this device"}
    StrictDataRules:
      type: object
      required: [enabled, entitled, local_storage, key_rotate_days, version, effective]
      properties:
        enabled: {type: boolean}
        entitled: {type: boolean}
        entitlement_source: {type: string, enum: [plan, addon, license_override, none]}
        local_storage: {type: string, enum: [encrypted, memory]}
        key_rotate_days: {type: integer}
        version: {type: integer}
        effective: {type: object, description: "the overlay applied: key, operator, value, source", additionalProperties: true}
        devices: {type: object, properties: {active: {type: integer}, users: {type: integer}, oldest_epoch_age_days: {type: integer}}}
        future_hooks: {type: array, items: {type: string}, description: "names of hooks registered but not implemented (always empty at launch)"}
    StrictDataRulesWrite:
      type: object
      required: [enabled]
      properties:
        enabled: {type: boolean}
        local_storage: {type: string, enum: [encrypted, memory]}
        key_rotate_days: {type: integer, minimum: 0, maximum: 365}
        expected_version: {type: integer}
        confirm: {type: string, description: "workspace name, required when enabled=false"}
    NotificationType: {type: string, enum: [mention, reply, assignment, status_change, customer_reply, sla_warning, sla_breach, rule_notice, system_notice, access_request, project_update, view_match, reminder, ticket_reply, ticket_status, ticket_survey, release_notes]}
    Channel: {type: string, enum: [inbox, email, slack, teams, push]}
    Notification:
      type: object
      required: [id, type, group_key, payload, created_at, surfaced_at, is_mandatory, importance, visibility]
      properties:
        id: {type: string, format: uuid}
        type: {$ref: '#/components/schemas/NotificationType'}
        issue_id: {type: [string, 'null'], format: uuid}
        subject_type: {type: [string, 'null']}
        subject_id: {type: [string, 'null'], format: uuid}
        group_key: {type: string}
        actor: {type: [object, 'null'], properties: {type: {type: string}, id: {type: string, format: uuid}, name: {type: string}, avatar_url: {type: [string, 'null']}}}
        visibility: {type: string, enum: [internal, customer]}
        payload: {type: object, description: "{v:1, summary_key, params, issue_id, actor_id, also:[types merged into this row]}; ids only, never `key` or `title` (R3B-S2); about 0.5 KB, UNVERIFIED; the key, title and actor name are joined from the live issue under the viewer's predicate at read time"}
        read_at: {type: [string, 'null'], format: date-time}
        snoozed_until: {type: [string, 'null'], format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
        is_mandatory: {type: boolean}
        importance: {type: string, enum: [normal, not_important, keep]}
        created_at: {type: string, format: date-time}
        surfaced_at: {type: string, format: date-time}
        version: {type: integer}
    NotificationGroup:
      type: object
      required: [group_key, count, unread_count, latest]
      properties:
        group_key: {type: string}
        issue: {type: [object, 'null'], properties: {id: {type: string, format: uuid}, key: {type: string}, title: {type: string}}}
        count: {type: integer}
        unread_count: {type: integer}
        latest: {$ref: '#/components/schemas/Notification'}
    NotificationPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {oneOf: [{$ref: '#/components/schemas/Notification'}, {$ref: '#/components/schemas/NotificationGroup'}]}}
        page_info: {$ref: '#/components/schemas/PageInfo'}
        counters: {$ref: '#/components/schemas/InboxCounters'}
    InboxCounters:
      type: object
      required: [unread_count, snoozed_count]
      properties: {unread_count: {type: integer}, snoozed_count: {type: integer}}
    PageInfo:
      type: object
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    PrefCell:
      type: object
      required: [type, channel, enabled, source, locked]
      properties:
        type: {$ref: '#/components/schemas/NotificationType'}
        channel: {$ref: '#/components/schemas/Channel'}
        enabled: {type: boolean}
        source: {type: string, enum: [default, workspace, team, user, admin], description: "provenance of the effective value; `admin` shows as managed"}
        locked: {type: boolean}
        available: {type: boolean, description: "false when the plan or integration does not provide the channel (e.g. slack not linked)"}
    NotificationSettings:
      type: object
      properties:
        digest_mode: {type: string, enum: [off, daily, weekly]}
        digest_time: {type: string, pattern: '^\d{2}:\d{2}$'}
        digest_weekday: {type: [integer, 'null'], minimum: 1, maximum: 7}
        quiet_hours: {type: object, properties: {enabled: {type: boolean}, start: {type: string}, end: {type: string}, days: {type: array, items: {type: integer}}, channels: {type: array, items: {$ref: '#/components/schemas/Channel'}}}}
        snooze_defaults: {type: object}
        group_by_issue: {type: boolean}
        muted_until: {type: [string, 'null'], format: date-time}
        notify_own_changes: {type: boolean}
    NotificationPrefs:
      type: object
      required: [version, cells, settings]
      properties:
        version: {type: integer}
        cells: {type: array, items: {$ref: '#/components/schemas/PrefCell'}}
        settings: {$ref: '#/components/schemas/NotificationSettings'}
    NotificationPrefsPatch:
      type: object
      additionalProperties: false
      properties:
        expected_version: {type: integer}
        cells: {type: array, maxItems: 200, items: {type: object, required: [type, channel, enabled], properties: {type: {$ref: '#/components/schemas/NotificationType'}, channel: {$ref: '#/components/schemas/Channel'}, enabled: {type: boolean}}}}
        reset_cells: {type: array, items: {type: object, required: [type, channel], properties: {type: {$ref: '#/components/schemas/NotificationType'}, channel: {$ref: '#/components/schemas/Channel'}}}}
        settings: {$ref: '#/components/schemas/NotificationSettings'}
    NotificationDefaults:
      type: object
      properties:
        scope: {type: string, enum: [workspace, team]}
        scope_id: {type: [string, 'null'], format: uuid}
        cells: {type: array, items: {allOf: [{$ref: '#/components/schemas/PrefCell'}]}}
    NotificationDefaultsPatch:
      type: object
      properties:
        team_id: {type: [string, 'null'], format: uuid}
        cells: {type: array, items: {type: object, required: [type, channel, enabled], properties: {type: {$ref: '#/components/schemas/NotificationType'}, channel: {$ref: '#/components/schemas/Channel'}, enabled: {type: boolean}}}}
    PushSubscription:
      type: object
      properties: {id: {type: string, format: uuid}, device_label: {type: string}, user_agent: {type: string}, created_at: {type: string, format: date-time}, last_success_at: {type: [string, 'null'], format: date-time}, expires_at: {type: [string, 'null'], format: date-time}}
    Reminder:
      type: object
      properties: {id: {type: string, format: uuid}, issue_id: {type: string, format: uuid}, remind_at: {type: string, format: date-time}, state: {type: string, enum: [pending, fired, canceled]}, note: {type: [string, 'null']}}
    PresenceRow:
      type: object
      properties: {user_id: {type: string, format: uuid}, display_name: {type: string}, avatar_url: {type: [string, 'null']}, state: {type: string, enum: [viewing, composing]}, composing_visibility: {type: [string, 'null']}}
    ChangeMessage:
      type: object
      required: [type, id, sync_id]
      properties:
        type: {type: string, description: "entity type per events 4.4"}
        id: {type: string, format: uuid}
        sync_id: {type: integer, format: int64}
        action: {type: string, enum: [create, update, remove, revoke]}
        scope: {type: object}
    PollResponse:
      type: object
      required: [nodes, last_sync_id]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ChangeMessage'}}, last_sync_id: {type: integer, format: int64}, has_more: {type: boolean}, poll_after_ms: {type: integer, description: "server hint for the next poll (default 4000 visible; the server may raise it under load; client clamps to 2000..60000)"}}
    SyncPacket:
      type: object
      required: [since, to, last_sync_id, has_more, upserts, removes]
      properties:
        since: {type: integer, format: int64}
        to: {type: integer, format: int64, description: "highest sync_id fully covered; client stores this as its cursor; never splits a transaction"}
        last_sync_id: {type: integer, format: int64}
        has_more: {type: boolean}
        upserts: {type: array, items: {$ref: '#/components/schemas/SyncEntity'}}
        removes: {type: array, items: {$ref: '#/components/schemas/SyncTombstone'}}
        resync_types: {type: array, items: {type: string}, description: "types the server could not diff (provider overflow); client refetches via bootstrap section"}
    SyncEntity:
      type: object
      required: [type, id, version, sync_id, data]
      properties: {type: {type: string}, id: {type: string, format: uuid}, version: {type: integer, format: int64}, sync_id: {type: integer, format: int64}, data: {type: object}}
    SyncTombstone:
      type: object
      required: [type, id, sync_id, reason]
      properties: {type: {type: string}, id: {type: string, format: uuid}, sync_id: {type: integer, format: int64}, reason: {type: string, enum: [deleted, access_revoked]}}
    BootstrapPage:
      type: object
      required: [last_sync_id, section, entities, done]
      properties:
        last_sync_id: {type: integer, format: int64}
        section: {type: string}
        entities: {type: array, items: {$ref: '#/components/schemas/SyncEntity'}}
        next_cursor: {type: [string, 'null']}
        done: {type: boolean}
        scope: {type: object, properties: {teams: {type: array, items: {type: string, format: uuid}}, days: {type: integer}}}
    Error:
      type: object
      required: [code, message]
      properties: {code: {type: string, description: "validation_failed | pref_locked | conflict | not_found | forbidden | ratelimited | sync_expired | entitlement_required"}, message: {type: string}, i18n_key: {type: string}, details: {type: object}}
  responses:
    ValidationFailed: {description: validation_failed, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
    NotFound: {description: not_found (also for other users' rows), content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
    Forbidden: {description: forbidden, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
    Unauthenticated: {description: unauthenticated, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
    Conflict: {description: "conflict (expected_version mismatch; body has current prefs)", content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
    RateLimited: {description: ratelimited (Retry-After), content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
```

### 4.1 SSE wire format (contract with F26)

```
retry: 2000
id: 482913
event: invalidate
data: {"type":"Issue","id":"0192...","sync_id":482913,"action":"update","scope":{"team_id":"0191...","issue_id":"0192..."}}

event: subscribed      data: {"channels":["inbox","issue:0192..."],"poll_channels":["ws","user","sys"],"poll_after_ms":4000}   # first frame, tells the client what is pushed vs polled
event: resync          data: {"reason":"overflow","last_sync_id":483500}      # >500 rows in one tick: client calls /v1/sync
event: reconnect       data: {"after_ms":0}                                    # lifetime reached
event: bye             data: {"reason":"connection_limit"}                     # do not auto-reconnect for 30 s
: ping                                                                          # comment every 15 s
```
**Wake-only (R3B-S4).** A stream or poll message carries `{sync_id}` or a channel name and nothing else; the example above is an `inbox`-channel frame (per-entity frames exist only on `inbox` and on `issue:<id>` and `thread:` channels that passed `CanReadOne`). Every channel named by the client (`issue`, `thread`, `queue`, `job`) is authorised at subscribe **and on every poll that names it**; an unauthorised channel is answered like an unknown one. `GET /v1/sync/head` and `X-Last-Sync-Id` are not served to customers and guests (they poll `/v1/sync` only).

`id` is the highest `sync_id` of the message. One message per `(type,id)` per 250 ms window (coalesced, the latest `sync_id` and `action` win, `remove`/`revoke` beat `update`).

---

## 5. Events, notifications, webhooks, realtime

### 5.1 Events

**Emitted** (exact catalogue 3.16 names; bookkeeping events never feed rules/webhooks): `notification.created`, `.read`, `.unread`, `.all_read`, `.snoozed`, `.unsnoozed`, `.archived`, `.deleted`, `.dispatched`, `.digest_sent`, `notification_prefs.updated`, `notification_default.updated`, `reminder.set`, `reminder.due`, `reminder.canceled`, `push_subscription.registered`, `push_subscription.revoked`. Payload deltas: `notification.dispatched.status` gains `skipped_read`, `rate_limited`, `skipped_not_linked`, `skipped_expired` (`catalogs/addenda/F17-events.md`); `notification.created` is written in the same tx as the row with `channels_planned` after prefs/locks/quiet-hours are applied.

**Consumed** (via `dq-events-notifications`, message group `scope.issue_id`): every source event in catalogue 4.2 (list in 8.2), plus retraction sources `comment.deleted`, `issue.deleted`, `issue.security_level_changed`, `subscriber.removed (reason access_lost)`, `member.removed`, `role_assignment.*`/`authz.invalidated` (re-check pending queued deliveries), `email_message.bounced` (flag delivery), `reminder.due` (from `tick-snooze`), `view.new_match`, `push_subscription.*`. Also the timers `tick-snooze` (1 min), `tick-digest` (15 min), `tick-retention` (daily).

**Realtime (change_log rows written by this feature)**: `Notification` (channel `inbox`, `scope.user_id`), `Prefs`/`Favorite` (channel `user`), `Config` for `notification_default.updated` (`sys`, `ws`). `reminder.*` writes `Reminder` on `user`. Channel semantics exactly as catalogue 4.4.

### 5.2 Stream behaviour (summary; algorithm in 8.6)
Connect -> authenticate -> compute `Filter` from `authz.Snapshot` -> replay `change_log` after `Last-Event-ID` -> tail. Audience rules: staff channel `ws` rows pass the entity coarse filter; `inbox`/`user` rows only when `scope.user_id = me`; customers only rows whose `audience.customer_ids`/`contact_ids` contain them, guests `shared_user_ids`; `sys` admins and the `Config`/`Authz` types for all (no data). Events 7 R13 and R14 apply (gain = create, loss = `revoke`/`remove`).

### 5.3 Webhooks
None (notifications are never webhooked). Slack/Teams digests of channel-routing messages are F20.

---

## 6. Permissions and visibility

| Operation | Atom (existing) | Scope/notes | Audit |
|---|---|---|---|
| Own inbox, prefs, push devices | `me.notifications.manage` | BASELINE; all member types; own rows only (RLS + `user_id = actor`) | none |
| Reminders | `me.reminders.manage` (new, batch 33, proposal W1B7-R1; it replaces the borrowed `me.favorites.manage`) + `issue.read` on the issue | baseline, internal members | none |
| Admin read/override user prefs | `notification.override.user` | Owner, Admin; writes `set_by_type='admin'`, `set_by_id` (admin user) | `log` + `AU` row |
| Workspace/team defaults | `notification.defaults.manage` | team scope allowed | `log` |
| Lock/unlock mandatory | `notification.lock.manage` | only `lockable` types (`sla_breach`, `sla_warning`, `system_notice`, `access_request`) | `log` |
| Stream, poll | `workspace.read` | channel `sys` requires `me.permissions.read`; admin-only types need `integration.read`/`rule.read` per 4.4 (checked by type allow-list) | none |
| Sync, bootstrap | `me.drafts.manage` (baseline) plus per-provider read atoms inside `Hydrate` | each provider applies its own read atom and the S1/L1/customer predicate | none |
| Presence | `servicedesk.presence` + `issue.read` | internal members only | none |

No new atoms (`catalogs/addenda/F17-permissions.md` records the mapping and states none are added).

Visibility rules:
- A user never reads another user's notification row, not even Owner/Admin (admins override prefs only).
- **Issue security levels (S1)**: Fanout re-checks each recipient with `authz.CanReadMany` (includes L1b). Rows hold ids only (R3B-S2): the inbox list, bell, counts and the sync provider join the live issue through the viewer's visibility predicate; a row whose issue the viewer cannot see is returned as a **redacted row** (`summary_key='notification.redacted'`, no key, no title) or omitted from lists and counts (the unread counter is computed from visible rows). `GET /v1/notifications?q=` searches the live visible title. Retraction (`DELETE`, `notification.deleted reason=retracted`) is a **backstop** for deleted issues, not an access control. Narrowing is atomic in the level-change transaction (S1 3.4): subscribers who lose access are removed and `access_revoked` tombstones are written there; queued deliveries re-check at send. A sent email or push cannot be recalled (stated limit, S1 section 8). Email/push/chat bodies are rendered per recipient after the check, again at **send time** (permission may have changed during the grace delay).
- **Customers/guests**: only `ticket_*`, `release_notes` rows with `visibility='customer'`; no group-by, no admin overrides visible, no snooze presets editing beyond snooze; stream limited per R13; `/v1/sync` customer scope = their requests, own notifications, KB (providers decide) and never staff members list beyond R6 projection.
- Tenant isolation: RLS standard on every table; stream and poll set `app.workspace_id` per query; workspace id taken from the token never from the URL.

---

## 7. Business rules and edge cases

Generation
- RULE-1 One notification row per `(user, source_event, chosen type)`: unique `dedupe_key = notif:{user_id}:{source_event_id}:{type}`; replays are no-ops (`ON CONFLICT DO NOTHING`).
- RULE-2 If one source event yields several types for one user, the highest priority wins and the others are listed in `payload.also` (no second row). Priority: `sla_breach > sla_warning > mention > assignment > customer_reply > reply > ticket_reply > ticket_status > status_change > project_update > rule_notice > access_request > reminder > view_match > system_notice > release_notes > ticket_survey`.
- RULE-3 Same `(user, issue, type)` within the same `chain_id` produces one row (the first). Cascades from rules do not multiply notifications.
- RULE-4 The actor is never notified of their own action unless `notify_own_changes`; machine actors (rules, loops, sync) are not "actors", so the human who owns the rule is notified only via `rule_notice`.
- RULE-5 Recipients lacking read permission on the entity under the **current** state are dropped (also customers on internal text; mention of a customer in an internal comment notifies nobody).
- RULE-6 Mentions: only **new** mentions notify (diff in `comment.updated` payload / `issue.content_changed.added_mention_user_ids`); group mentions expand to at most `notify.group_mention_cap` (200) users; the rest are dropped and `payload.params.truncated=true`.
- RULE-7 `suppress` contains `notifications` (importer/bulk jobs): no rows are created. `import_job.*` summary still yields one `system_notice` to the requester.
- RULE-8 Retraction (backstop for deleted issues; access is enforced by the join, R3B-S2): `comment.deleted` and `issue.deleted` delete **unread** rows whose `subject_id`/`issue_id` match; read rows stay (history), archived ones too. Retraction arriving before creation (reordering): the consumer records a tombstone in `consumer_inbox` and skips creation (the unique key is the same).
- RULE-9 Storm guard: a user receiving more than `notify.storm_threshold` (30) rows in 5 min from one `group_key` gets rows with `channels_planned` restricted to `inbox` (email/push/chat collapse into the digest) and no `system_notice` is created (silent); the counter metric increments.
- RULE-10 Subscribers: recipients of `reply`/`status_change` are `issue_subscribers.state='subscribed'` only; a user with `state='unsubscribed'` (Shift+S) is never notified for that issue except `mention` and `assignment` (explicit actions override mute). Auto-subscription (creator, assignee, mentioned, commenter) is owned by 02 and arrives as `subscriber.added` before later events (ordering by message group).
- RULE-11 `assignment` unassigned variant uses `summary_key=notif.assignment.removed`; `sla_*` go to assignees, plus team support lead for breach.
- RULE-12 Customer rows: `visibility='customer'`; staff rows `internal`. Email-first for customers: default channels for `ticket_*` are `inbox`, `email`.

Prefs and locks
- RULE-13 Effective value resolution order (06 8.4): admin-locked user > locked team > locked workspace > user > team > workspace > type defaults. A locked cell cannot be changed by lower scope: PATCH answers 422 `pref_locked` with `details.cells`.
- RULE-14 Channel availability: `slack`/`teams` need entitlement `chat_integrations` and a linked account (`chat.Linked`); otherwise the matrix cell is `available=false`, delivery status `skipped_not_linked`. `push` needs at least one active subscription, else cell shown with "enable on this device" CTA.
- RULE-15 `inbox` can be disabled per type by the user (disabling inbox suppresses the row entirely) except locked/mandatory (`is_mandatory=true`).
- RULE-16 Locking a cell does not rewrite past rows; it applies from the next event. Unlocking leaves values as they are (set_by_type stays `admin` until the user changes; shown as editable).
- RULE-17 Admin override writes user-scope rows with `set_by_type='admin'`; the user sees "Managed by your admin" on those cells and can still change them unless locked.

Delivery
- RULE-18 Email: delivered after `notify.email_grace_seconds` (120 s) only if the notification is still unread, not archived/snoozed, and recipient still has permission; else `skipped_read`. Mandatory (locked) rows skip the read check. Push: grace 15 s with the same check.
- RULE-19 Quiet hours and `muted_until`: `email`, `push`, `slack`, `teams` (configured `channels`) get `scheduled_for = end of window` (user timezone from `user_prefs`); status `suppressed_quiet_hours` is only written if the item expires (older than 24 h at wake) or has been read. `sla_breach` bypasses quiet hours (D-F17-3, confirmed batch 7); workspace admins can change this with setting `notifications.sla_bypass_quiet_hours` (default true, workspace scope, audited); `muted_until`/DND on the user still defers other types. Inbox is never deferred.
- RULE-20 Digest: `digest_mode != off` converts non-mandatory email deliveries to `status='digested'`; `tick-digest` builds one digest per user per window (`notification_digests` unique key), skipping empty windows (`status=empty`, no email). Mandatory rows are sent instantly regardless. Digest lists up to 50 items, grouped by issue, with "and N more".
- RULE-21 Rate limits: email per user 20/h (overflow joins the next digest), push per user 30/h and 6 per 5 min with `tag = group_key` replacement, Slack/Teams 1 msg/s per recipient channel (F20 token bucket) and 30/h per user; exceeded => `rate_limited` with no retry (the inbox row stays).
- RULE-22 Retries: send failures retry 3 times with 30/120/600 s backoff (dispatcher queue visibility), then `failed`. Web Push `404/410` increments `failure_count`, revoke after 3 consecutive (event `push_subscription.revoked reason=gone`); `429`/`5xx` retries honour `Retry-After`.
- RULE-23 Claim-then-send: insert/claim `(notification_id, channel)` before calling the provider; a crash can duplicate one email (accepted, 1.5 of events).
- RULE-24 Slack/Teams DM text is rendered in the recipient's language; links open `/inbox?n=<id>` or the issue; restricted-issue titles follow the S1 rule.

Inbox
- RULE-25 Snooze: `snoozed_until` in the future (<= 1 year). Snoozed rows are excluded from All/Unread counts (`inbox_counters.snoozed_count` counts them). `tick-snooze` (1 min) sets `snooze_woken_at = now()`, `surfaced_at = now()`, `read_at = NULL`, emits `notification.unsnoozed`, bumps counters; the row reappears unread at the top.
- RULE-26 Counters (`inbox_counters`) are updated in the same tx as every state change (single upsert with deltas); nightly reconcile fixes drift; clients also recompute from the local store.
- RULE-27 Group-by-issue is read-time: group key `group_key`; per group count, unread count and latest event; expand shows rows. Toggle per user (`group_by_issue`).
- RULE-28 `Shift+S` on a row unsubscribes from the issue (`issues.port.Unsubscribe reason=inbox`) and archives that issue's notifications of types `reply|status_change` (not mentions).
- RULE-29 Reading: opening a row or preview marks read (`via`); opening the issue elsewhere marks that issue's unread rows read after 2 s (client mutation `batch read` by `issue_id` through `mark-all-read` with `issue_id`).
- RULE-30 Retention (one table, R3B-R1; `data-model/06` 14.1): class S: `change_log` 30 d and `outbox` 7 d; class L: `notifications` 13 months, with the read-row rule below (the per-workspace knob `notifications_read` and the notification setting default 60 d for read rows; UNVERIFIED legal claims need counsel review); the `change_log` scope arrays (`prev_customer_ids`, `prev_team_id`, `audience.shared_user_ids`) are scrubbed on erasure in the partition-drop job. Read rows deleted after `retention.notification_days` (60 d), archived after 30 d, unread after 365 d; `importance='keep'` exempt from all; `not_important` removed by `retention.purge_not_important`. Users mark own rows without audit; admin bulk marking needs `retention.cleanup`.
- RULE-31 Deleted ids: PATCH of a purged row answers 404; DELETE answers 204.
- RULE-32 Reminders: one pending per `(user, issue)`; setting again replaces; `remind_at` must be 1 minute to 1 year ahead (`422` codes `remind_at_past`, `remind_at_too_far`; batch 33); atom `me.reminders.manage`; due creates a `reminder` notification (dedupe key by `reminder_id`) even if the issue was archived (summary shows state); if the user lost read access the reminder is canceled silently (`reminder.canceled`).

Realtime/sync
- RULE-33 `sync_id` monotonic: client applies messages with `sync_id <= its cursor` as no-ops. `change_log` retention 30 d; `since` older than the floor => `410 sync_expired`; `since` greater than `last_sync_id` => 400.
- RULE-34 Delta packet is built from **current state** of the changed ids, never from stored payloads: each id is hydrated with the actor's predicate; ids not visible produce a tombstone (`deleted` if the change action was `remove`, else `access_revoked` when coarse-visible-before-or-now; otherwise nothing is emitted).
- RULE-35 A packet never splits a transaction: `to` is the last complete `sync_id`; `limit` counts entities, may be exceeded by one transaction (cap 5000 then `resync_types`).
- RULE-36 Bootstrap reads `last_sync_id` first, pages the data, and the client then calls `/sync?since=<last_sync_id>`; entities changed meanwhile arrive again and are applied only if `version` is greater (idempotent).
- RULE-37 Customers/guests never receive entity types outside their provider allow-list; `Config` types are projected (customer-visible fields only).
- RULE-42 Hybrid channels (answered Nov 17): push channels are exactly `inbox`, `issue:<id>` (includes comments, attachments, presence of that issue) and `thread:<type>:<id>`; a client holds at most 1 `inbox` + 5 `issue` + 3 `thread` subscriptions; all other change_log rows reach the client only through `/v1/events/poll` + `/v1/sync` (same `Filter`, same visibility rules). Subscription changes (user opens another issue) are sent over the open connection (`POST /v1/events/subscriptions` for WebSocket mode, reconnect with new `channels` for SSE), never by opening extra connections. Opening an issue always triggers an immediate delta fetch so no gap exists between the poll cursor and the push start.
- RULE-43 Poll cadence is a server-hinted value: default `realtime.poll_interval_s` (5 s visible, +-10% jitter; 60 s hidden; section 8.6a and ADR-012 amendments), paused offline/`bye`; in effective mode `poll` the inbox is polled too. Propagation targets: push < 1 s p95, poll interval + 1 s (about 6 s by default) commit -> client.
- RULE-38 Limits: 6 SSE per user overall (1 `inbox` + 5 `issue` + 3 `thread` subscriptions inside it, RULE-42), `sync.bootstrap` 3 concurrent per user, delta `limit` max 1000, stream connection lifetime 14 min, `channels` max 20 including `issue:<id>` (max 5 concurrent open issues).
- RULE-39 Push fallback: the client uses the instance's push transport for the push channels when the first frame arrives within 5 s; otherwise it moves those channels to polling at 2 s (visible; inbox and open issue must still feel live) with exponential backoff on errors 2 s -> 30 s, 60 s hidden, paused offline, and retries push every 60 s; every poll hit runs the same delta flow.
- RULE-RT1 (Nov 18) Transport is a setting, not code: the effective mode, interval and push channels come only from `PolicyFor(workspace, team, user)` (8.6a). No handler, Lambda or client chooses a transport on its own; the client config document is advisory and the server re-checks every connect and subscribe.
- RULE-RT2 A channel in a `poll` scope is refused with `4403`/`reason` (never silently dropped); the kill switch refuses everything with `4503`; both leave polling fully working.
- RULE-RT5 (Nov 19) Requested vs effective: `realtime.mode` is a request; handlers, the stream/push Lambdas and clients act only on the effective mode of `PolicyFor` (8.6a). With `features.push=off` no push route, Lambda, connection table row or Function URL exists, so the code paths must degrade to poll without errors. Push and collab are independent: no push frame travels over the collab API and no collab feature reads `realtime.*` or `features.push`.
- RULE-RT3 Poll responses always carry `X-Poll-Interval` (seconds, `max(policy, load hint)`) and `X-Realtime-Config-Version`; a larger version than the cached one makes the client re-fetch `GET /v1/me/realtime-config`.
- RULE-RT4 `list` and `presence` can be pushed only in `push` mode; in `hybrid` the push set is a subset of `issue`,`inbox`,`thread` (RULE-42 caps unchanged).
- RULE-40 Presence: heartbeat every 10 s while an issue is open and visible, TTL 30 s, two tabs of one user are one entry; customers get 403 and never see presence; stopping heartbeat (tab hidden > 60 s) drops presence.
- RULE-41 Embedded mode (ADR-003): no service worker is registered; push is unavailable in embedded mode (CTA hidden), SSE/poll work; DB/storage keys namespaced.
- RULE-44 i18n: notification text is stored as `summary_key` + `params`, rendered at read time in the viewer's language; email/push/chat are rendered at send time in the recipient's language; fallback English.
- RULE-45 Workspace/user disabled or removed: `member.removed` deletes pending deliveries, push subscriptions are revoked, SSE connections receive `bye`; inbox rows are retained per retention (hidden, as the user cannot sign in).

---

## 8. Backend design

### 8.1 Package layout (one handler per file, ~80 lines)

```
internal/notify/
  fanout/        consumer.go (queue entry, idempotency), plan.go (event->Candidates), apply.go (tx writer), retract.go, chunk.go
  recipients/    mention.go reply.go assignment.go status.go customer_reply.go sla.go rule_notice.go system_notice.go
                 access_request.go project_update.go view_match.go reminder.go ticket.go resolve.go (shared filters)
  prefs/         effective.go (resolution), repo.go, service.go, admin.go, defaults.go, locks.go, settings.go
  inbox/         list.go get.go patch.go batch.go mark_all.go counts.go groups.go repo.go counters.go
  dispatch/      plan.go (channels, grace, quiet hours, digest), email.go chat.go push.go claim.go ratelimit.go
  digest/        tick.go build.go
  push/          vapid.go webpush.go subs.go (register/revoke)
  reminders/     api.go tick.go
  retention/     purge.go importance.go
  timers/        tick_snooze.go tick_digest.go tick_retention.go
internal/realtime/
  stream/        handler.go (Lambda URL streaming), auth.go, filter.go, loop.go, coalesce.go, sse.go, limits.go
  poll/          handler.go
  tail/          pg.go (Tailer), listen.go (container wake)
  presence/      api.go
internal/syncapi/
  registry.go provider.go delta.go bootstrap.go cursor.go tombstone.go coarse.go gzip.go
  providers/     notification.go meta_stub.go (meta/others live in owner modules)
cmd/stream/main.go   (lambdaurl.Wrap with streaming in AWS; container mode uses the same handler under chi. Spike patch (Nov 19), S1: locally (Floci) `aws-lambda-go/lambdaurl` returns an empty 200 on RESPONSE_STREAM, so `dev-local` uses an own ~40-line streaming helper on the custom runtime loop (reference `spikes-work/S1/lambda/cmd/rawstream`) behind the same `handler.go`; client abort is not propagated locally and is covered only by the nightly real-AWS smoke)
```

### 8.2 Event -> candidates (`recipients`)
Pseudocode of `fanout.Handle`:
```go
func (f *Fanout) Handle(ctx, ev outbox.Event) error {
  if slices.Contains(ev.Suppress, "notifications") { return nil }
  if retractor, ok := retractions[ev.Type]; ok { return retractor(ctx, ev) }
  specs := mapping[ev.Type]                        // from catalogue 4.2, compiled table
  cands := []Candidate{}
  for _, s := range specs { cs, _ := s.Resolve(ctx, ev); cands = append(cands, cs...) }
  cands = dropActor(cands, ev.Actor, ev.Origin)    // RULE-4
  cands = collapse(cands)                          // RULE-2 priority, merge `also`
  ref   := entityRef(ev)
  ok    := authz.CanReadMany(ctx, ev.WorkspaceID, ids(cands), ref)   // RULE-5, S1, customers
  cands = keep(cands, ok)
  for chunk := range chunks(cands, 200) { if err := f.apply(ctx, ev, chunk); err != nil { return err } } // idempotent
  return nil
}
```
`apply` (one tx per chunk), in this order (`data-model/02` 3.1 lock order; AB-03, R3B-L1): `SET LOCAL app.workspace_id`; load prefs for the chunk in **one** query (matrix resolution, 8.3); for each candidate compute `channels_planned`; multi-row `INSERT ... ON CONFLICT (workspace_id,user_id,dedupe_key,created_at) DO NOTHING RETURNING id,user_id` (rows that conflicted are skipped everywhere below); `INSERT notification_deliveries` for planned non-inbox channels; `INSERT inbox_counters ... ON CONFLICT DO UPDATE SET unread_count = unread_count + EXCLUDED.unread_count`; write one `notification.created` outbox row per inserted row; **user-private rows take no workspace counter** (R3B-L1): the `inbox_seq` of each recipient is bumped in the same `inbox_counters` upsert (R11, R12), the row itself is the feed, and no `change_log` row is written for private data; the workspace `platform.NextSyncID(ctx, tx, ws, n)` is allocated **last**, once per chunk, and only for shared entities when the chunk writes any; the audit write (if any) precedes it; commit; **`NextSyncID` is the last locking statement of the transaction (test, F17-U04)**; then enqueue channel jobs (`SendMessageBatch`, delay = grace/quiet-hours offset) using `jobs` rows so a crash after commit is recovered by the `jobs` sweeper. More than 2000 recipients: `apply` is called for the first 2000 and the consumer re-enqueues itself with a cursor (`jobs.payload.cursor`).

Recipient SQL (examples, all `ws` bound, parameters `$1=ws, $2=issue_id`):
```sql
-- reply: subscribers + thread participants + assignees + reporter (mute respected: RULE-10)
SELECT s.user_id, 'subscriber' AS reason FROM issue_subscribers s
  WHERE s.workspace_id=$1 AND s.issue_id=$2 AND s.state='subscribed'
UNION SELECT c.author_id, 'thread' FROM comments c
  WHERE c.workspace_id=$1 AND c.id = ANY($3::uuid[])            -- parent + previous repliers (<=50)
UNION SELECT ia.user_id, 'assignee' FROM issue_assignees ia WHERE ia.workspace_id=$1 AND ia.issue_id=$2
UNION SELECT i.reporter_id, 'reporter' FROM issues i WHERE i.workspace_id=$1 AND i.id=$2 AND i.reporter_id IS NOT NULL;
-- then: drop users with an explicit 'unsubscribed' row (anti-join), drop actor, drop customer members for internal comments.
-- customer_reply fallback when unassigned: team queue watchers
SELECT m.user_id FROM team_members m JOIN issue_subscribers q ON q.user_id=m.user_id AND q.source='queue'  -- exact table per 01/05
WHERE m.workspace_id=$1 AND m.team_id=$2;
```
Type mapping table (compiled from catalogue 4.2, one Go file per type under `recipients/`): `mention` (mention_user_ids from event payload, falls back to `mentions` rows), `reply`, `assignment` (`issue.assignee_added|removed`, `project.lead_changed`, `project.member_added`, `customer.owner_changed`), `status_change`, `customer_reply`, `sla_warning`, `sla_breach`, `rule_notice` (rule owner plus action targets from `payload.targets`), `system_notice` (actor or tenant admins: `role_assignments` with role Owner/Admin), `access_request`, `project_update`, `view_match`, `reminder`, `ticket_reply`, `ticket_status` (only when status visible to the customer, else drop), `ticket_survey`, `release_notes`. Group keys per catalogue.

### 8.3 Prefs resolution (SQL, one round trip per chunk)
```sql
-- cells for users $2[] and types $3[] ; user team ids come from a lateral over team_members
WITH u AS (SELECT unnest($2::uuid[]) AS user_id),
cand AS (SELECT p.*, p.scope_type AS st,
               CASE WHEN p.locked_by_admin THEN 0 ELSE 1 END AS lk,
               CASE p.scope_type WHEN 'user' THEN 3 WHEN 'team' THEN 2 ELSE 1 END AS sp
         FROM notification_prefs p
         WHERE p.workspace_id=$1 AND p.type = ANY($3) AND
           ( (p.scope_type='workspace')
          OR (p.scope_type='user' AND p.scope_id = ANY($2))
          OR (p.scope_type='team' AND p.scope_id = ANY($4)) ))   -- $4 = union of recipients' team ids
SELECT ... ;  -- resolved in Go: locked rows first (user>team>workspace), then user>team>workspace, then types.default_channels
```
The resolution is a pure function `prefs.Effective(cells []Cell, defaults map[Type]Channels, team ids) Effective` (unit tested exhaustively). Result cached per request only (no cross-request cache; `notification_prefs.updated` is rare, cache TTL 30 s in-process with invalidation through `CI` consumer is allowed).

### 8.4 Dispatch
`dispatch.Plan(candidate, effective, settings, now)` returns `[]Delivery{Channel, ScheduledFor, Status}`:
```
for ch in [email, slack, teams, push]:
  if !effective[type][ch]            -> Status suppressed_by_pref (row written only for locked-audit? no: not written; metric only)
  if ch unavailable (plan/link/subs) -> skipped_not_linked (written, visible in admin diagnostics)
  at := now + grace(ch)              // email 120s, push 15s, chat 0
  at  = deferQuiet(at, settings)     // RULE-19
  if ch==email && settings.digest!=off && !mandatory -> Status digested, ScheduledFor=null
```
Queue jobs `notify-email|slack|teams|push` carry `delivery_id`. Handler steps (shared in `dispatch/claim.go`): load delivery + notification (`FOR UPDATE SKIP LOCKED` on the delivery); if status != queued return; **recheck** read/archive/snooze (RULE-18), recipient permission (`CanReadMany` for 1 user), pref still enabled, rate limit (`platform.RateLimit.Take("notify:email:{user}", 1, 20/h)`), then render and send:
- email: `email.Outbound.Enqueue(tx, ...)` with `Params = {type, summary_key, params, issue, actor, url}` -> status `sent`, `provider_message_id` = email message id (F16 later reports bounces).
- slack/teams: `chat.Sender.Send`; `chat.ErrNoLinkedAccount` -> `skipped_not_linked`; `chat.ErrIntegrationDown` -> retry with backoff (max 3).
- push: `push.Send(sub, payload)` with VAPID (`github.com/SherClockHolmes/webpush-go` or stdlib JWT ES256 + RFC 8291 aes128gcm), TTL 4 h, `Urgency: normal` (`high` for `sla_breach`, `mention`), `Topic` = hash(group_key) so the push service collapses; payload `{title, body, url, tag, notification_id, lang}` <= 2 KB, no restricted content for non-members (already filtered by recipient check).
Writes `notification.dispatched` after each attempt with the status.

### 8.5 Timers
- `tick-snooze` (every minute, SYS claim function with `FOR UPDATE SKIP LOCKED LIMIT 500`):
```sql
UPDATE notifications SET snooze_woken_at=now(), surfaced_at=now(), read_at=NULL, snoozed_until=NULL
WHERE (workspace_id,id,created_at) IN (
  SELECT workspace_id,id,created_at FROM notifications
  WHERE snoozed_until <= now() AND archived_at IS NULL ORDER BY snoozed_until LIMIT 500 FOR UPDATE SKIP LOCKED)
RETURNING workspace_id,user_id,id;  -- per user: inbox_seq, counters (snoozed_count -1, unread_count +1), notification.unsnoozed
-- reminders: same shape on reminders (remind_at <= now() AND state='pending') -> reminder.due -> Fanout creates `reminder` row
-- R3B-L1: snooze wake is user-private: it bumps the user's `inbox_seq` only and takes no workspace counter. Rows are grouped by workspace and processed one workspace per transaction in ascending workspace id order (AB-04); `tick-reminders` follows the same rule.
```
Index used: `(workspace_id,user_id,snoozed_until) WHERE snoozed_until IS NOT NULL AND archived_at IS NULL`; the sweep query is cross-tenant, so the SYS function uses a second global partial index `(snoozed_until) WHERE snoozed_until IS NOT NULL AND archived_at IS NULL` (request R9 to 06).
- `tick-digest` (15 min): select `notification_digests` pending with `next_send_at <= now()` plus users whose local `digest_time` passed (`ensureWindows` creates the next pending window on first delivery that is `digested`). Builder: `SELECT ... FROM notification_deliveries d JOIN notifications n ... WHERE d.user_id=$1 AND d.status='digested' AND d.digest_id IS NULL AND n.created_at >= $window_start AND n.read_at IS NULL AND n.archived_at IS NULL ORDER BY n.group_key, n.created_at LIMIT 200` -> grouped by issue; if empty set `status='empty'`; else `email.Outbound.Enqueue(template notification_digest)` and mark deliveries `sent` with `digest_id`; emit `notification.digest_sent`.
- `tick-retention` (daily, batches of 5000): deletes per RULE-30; emits one `notification.deleted reason=retention` per user batch (ids truncated to 100 in payload plus `count`); partitions monthly (partition job is 06's).
- `reconcile-counters` (nightly): `UPDATE inbox_counters c SET unread_count = x.u, snoozed_count = x.s FROM (SELECT ... count(*) FILTER ...)` per user with drift only (sampled by `updated_at`).

### 8.6 Realtime: stream Lambda, poll, filter
`cmd/stream`: Lambda Function URL, `RESPONSE_STREAM`, AuthType NONE with in-handler auth (`Authorization: Bearer` via fetch-streaming, no cookie; the stream closes on `auth.session_revoked`; a single-use stream ticket only if fetch-streaming cannot work on the target transport, decided in the push addendum); CloudFront/API route `/v1/events` points to it. Timeout 15 min; memory 256 MB; reserved concurrency from the plan (`rt.max_connections`).

```go
func (h *Handler) Serve(ctx context.Context, w io.Writer, req Request) error {
  sess := auth.Verify(req)                                  // 401 else
  if !limits.Acquire(sess.UserID, 6) { writeBye(w); return }  // connection count kept in the `stream_connections` table (R9), oldest evicted
  snap := authz.Snapshot(ctx, actor)
  flt  := NewFilter(snap, ParseChannels(req.Query, snap))   // allow-list per member type
  cur  := ParseLastEventID(req)                              // header > ?since > Latest()
  if cur < Oldest(ws) { return http410(w) }
  deadline := time.Now().Add(14*time.Minute)
  tick := time.NewTicker(pollInterval)                      // container mode only, 750 ms +-20% jitter, adaptive 3 s after 60 s idle; the poll default is `realtime.poll_interval_s` = 5 s
  co := NewCoalescer(250*time.Millisecond)
  for {
    select {
    case <-ctx.Done(): return nil
    case <-wake:                                            // container mode LISTEN/NOTIFY
    case <-tick.C:
    }
    latest := Tailer.Latest(ctx, ws)                        // PK lookup on workspace_sync (cheap probe)
    if latest > cur {
       rows := Tailer.Since(ctx, ws, cur, 500)
       if len(rows) == 500 && more { writeResync(w, latest); cur = latest; continue }
       for _, r := range rows { if flt.Allows(r) { co.Add(r) } }
       cur = rows[len(rows)-1].SyncID
    }
    co.Flush(func(m Msg){ writeInvalidate(w, m) })          // flush every 250 ms
    if heartbeatDue() { w.Write(": ping\n\n") }
    if flt.Stale(roles_epoch or authz_epoch changed) { writeReconnect(w); return }   // re-evaluate permissions
    if time.Now().After(deadline) { writeReconnect(w); return }
  }
}
```
`Tailer.Since` SQL (keyset on PK order):
```sql
SELECT sync_id, seq, entity_type, entity_id, action, scope, audience, channels
FROM change_log
WHERE workspace_id=$1 AND sync_id > $2
ORDER BY sync_id, seq LIMIT $3;
```
`Filter.Allows(row)`: (1) channels intersection with subscribed; (2) staff: `Coarse` by type: `inbox`/`user` rows require `scope.user_id == me`; `ws` rows: `scope.team_id ∈ snap.TeamIDs` or no team and workspace-wide, `audience.internal=true`, `audience.shared_user_ids ∋ me` for guests; `security_level_id` null or ∈ `snap.LevelIDs` (or `prev_security_level_id` ∈ levels, so loss produces a message); admin-only types require admin atom set; (3) customers: `audience.customer_ids ∩ snap.CustomerIDs` or `contact_ids ∋ me`; (4) `issue:<id>` channels are only accepted if `authz.CanReadOne` passes at connect and on `Authz` change. Messages are **wake-only** (R3B-S4): `{sync_id}` or a channel name and nothing else; per-entity frames `{type,id,sync_id,action}` exist only on `inbox` and on `issue:<id>` and `thread:` channels that passed `CanReadOne`; the client calls `/v1/sync` (hydrate-authoritative, predicate per viewer) to learn what changed. `Filter.Allows` fails closed: a provider that cannot evaluate a row drops it. Connection counting: table-free approximation using a small `UNLOGGED` table `stream_connections(workspace_id,user_id,conn_id,started_at,expires_at)` (request R10, 05-style; swept by `presence.sweep`); `Acquire` inserts and evicts the oldest above 6 (the evicted stream notices by polling its row and sends `bye`).

Poll handler: same `Filter` and `Tailer`; `wait>0` loops with 500 ms probes up to `wait` seconds; returns 204 when nothing; always `last_sync_id` so the client can advance its cursor after an empty page.

Hybrid scope: `ParseChannels` accepts for the stream only the push set of RULE-42 (others are returned in `subscribed.poll_channels`), so a stream connection's `Filter` is tiny (user id + at most 9 ids) and the per-connection probe is the only DB cost; the poll handler serves `ws`/`user`/`sys` with one indexed `change_log` query per request (a `204` costs one PK probe of `workspace_sync`; `X-Poll-After-Ms` lets the server stretch the interval under load, e.g. when DB CPU > 70%). WebSocket transport (unit U32): the fan-out runs after commit in `worker-events` (outbox relay hook), evaluates the same `Filter` per registered connection from `stream_connections` and posts `invalidate` frames via `ManageConnections`; the wire frames are identical to 4.1.

Propagation budget: push path: commit -> `change_log` visible immediately (same tx) -> next 750 ms probe -> coalesce window 250 ms -> client; p95 < 1 s (budget 15, subscribed objects). Poll path: commit -> next poll (<= 4.4 s with jitter) -> delta fetch (< 300 ms p95); p95 < 5 s (budget 15, lists). At 500 connected users the probe load is ~670 PK lookups/s plus ~125 poll requests/s (500 / 4 s), acceptable on the pooler; adaptive back-off when idle and `Wake` in container mode reduce it. Alternative (D-F17-1 answered: hybrid, push over WebSocket on Lambda when `features.push=ws`). **Nov 19:** the push path applies only to scopes whose *effective* mode is `hybrid`/`push`; in a default deployment (`features.push=off`) every scope is effective `poll` and the poll path below (every 5 s, p95 < 5-6 s) is the only path; the 500-user poll load is then ~100 poll requests/s at 5 s.

### 8.6a Realtime transport policy (owner decision Nov 18, binding; configurable in ONE place)

The way a client receives live updates (poll, hybrid, push) is a **setting**, resolved by one server function and published to clients by one endpoint. No other doc, handler or client module decides a transport. Supersedes the instance-only `rt.mode` / `rt.push_enabled` / `rt.poll_interval_ms` keys (mapping at the end of this section).

**Settings (registered in `data-model/03` 3.29.1; owner 06 (F17); scope chain I (instance default) -> W -> T):**

| Key | Type / values | Default | Scopes | Notes |
|---|---|---|---|---|
| `realtime.mode` | e `poll`,`hybrid`,`push` (**requested** mode; effective mode is computed, see below) | `hybrid` | I, W, T; **U only for debugging**, accepted only when the dev flag `realtime.allow_user_override` (instance, default false, never on hosted) is on | `poll` = sockets/streams disabled for the scope: no live connection, no connection cost. `hybrid` = push only for `realtime.push_channels`, everything else polled. `push` = push for all channels |
| `realtime.poll_interval_s` | i 1..60 | 5 | W, T | visible-tab interval for polled channels; hidden tabs use 60 s regardless (client rule). **Effective interval = max(requested, `realtime.min_poll_interval_s`, plan floor, server back-off hint)**; the UI shows which limit applied. Values below 2 s show a cost warning |
| `realtime.push_channels` | set of `issue`,`inbox`,`thread`,`list`,`presence` | `['issue','inbox','thread']` | W, T | used by `hybrid`; `list` and `presence` are only allowed in `push` mode (validation 422 `realtime_channel_not_allowed` if added to a hybrid set) |
| `realtime.min_poll_interval_s` | i 1..60 | 1 | I only | **instance floor**; only the instance admin (`instance.settings.manage`) can raise it; a requested interval below it is accepted but served at the floor. Plan floors (proposal, `16-editions-and-plans.md`) apply on top |
| `realtime.fallback_to_poll` | b | true | W | clients move failed push channels to polling (F26 8.6a); false = show "Live updates unavailable" and keep retrying |
| `realtime.max_connections_per_user` | i 1..10 | 3 | I, W | simultaneous push connections per user (several devices; one per browser because of the tab leader); over the cap the oldest is closed with code `4429` |
| `realtime.instance_push_enabled` | b | true | I only | **push kill switch**: false makes every scope resolve to effective `poll` (reason `push_disabled_instance`) and closes all push sockets with `4503`. It does **not** touch collaborative editing (F12 gates itself with `features.collab` and `docs.collab.*`; Nov 19). Operator-only (`instance.settings.manage`) |
| `realtime.max_connections_per_workspace` | derived | by plan, see `16-editions-and-plans.md` (proposal) | entitlement, not a setting | enforced at connect (`4429` `workspace_cap`); excess clients poll |

**Requested vs effective mode (owner ruling Nov 19, binding).** `realtime.mode` stays a per-scope *requested* setting with default `hybrid`. The server computes the **effective** mode once per (workspace, team, user) in `PolicyFor`:

```
effective = requested
if deployment flag features.push == off                             -> effective = poll, reason = push_disabled_instance
elif realtime.instance_push_enabled == false                        -> effective = poll, reason = push_disabled_instance
elif plan floor / plan connection cap forbids push (Free, cap = 0, or workspace_cap exhausted at resolve time) -> effective = poll, reason = plan
elif requested == poll                                              -> effective = poll, reason = scope_poll
else effective = requested (hybrid or push), reason = null
```
`features.push` (`off` | `ws` | `sse`) is **deployment configuration** (CDK context, env `DRAQEN_FEATURES_PUSH`, read at boot through `internal/platform/transports`), not a settings-registry key. Template/default deployments ship `features.push=off` (cheapest: no push API, no `push`/`stream` Lambda, all channels polled every 5 s); our own production sets it on in `config/prod.json`. When it is off, `hybrid` is a policy waiting for a transport: it is stored, shown as *requested*, and takes effect the moment the flag is turned on (no data migration). Push never uses the collab WebSocket API and collab never depends on push; the two flags are independent. The plan check reads entitlement `realtime.max_connections` (0 on Free per D-RT-1; see `16-editions-and-plans.md`).

Poll interval for an effective `poll` scope is the normal interval rule below (default 5 s); clients never open a socket, `stream_url` is absent and `GET /v1/version` advertises `transports.push = none`.

Writing the keys needs the existing atoms: workspace scope `workspace.settings.edit`, team scope the team settings atoms (`team.settings.collaboration.edit`), instance scope `instance.settings.manage`. No new atoms. Every change emits `setting.updated` and the new `realtime_policy.updated` (addendum F17, payload `scope_type`, `scope_id`, `mode`, `poll_interval_s`, `push_channels`, `version`), audited (`AU`).

**Resolver (`internal/realtime/policy`, the only reader of the keys).**
```go
// PolicyFor resolves the effective policy for one (workspace, team, user); pure over the settings snapshot, cached 30 s per workspace, invalidated by realtime_policy.updated
func PolicyFor(ws WorkspaceID, team *TeamID, user UserID) Policy
type Policy struct { RequestedMode Mode; Mode Mode /* EFFECTIVE */; PollIntervalS int; RequestedIntervalS int; IntervalLimit string; PushChannels []Channel; FallbackToPoll bool; MaxConnPerUser int; Version int64; Reason string }
```
**Effective poll interval** = `max(requested team/workspace value, realtime.min_poll_interval_s, plan floor, server back-off hint)`; `Policy.PollIntervalS` is the effective value and `Policy.IntervalLimit` says which term won (`requested`, `instance_floor`, `plan_floor`, `load_hint`). Hidden tabs add the client rule (60 s). Saving a value below the floor is allowed (422 is not raised) but the admin UI shows "served at N s (instance floor)".

Precedence of the requested value follows the scope chain below; the effective computation above is applied on top and wins. Precedence: instance push gates (`features.push`, kill switch; force `poll`) > dev user override (only with the flag) > team > workspace > instance default. `Channel` allow-list per mode: `poll` none; `hybrid` = `push_channels` filtered to `issue,inbox,thread`; `push` = all five. Customers and guests: only `inbox` (and `thread` of their own tickets) can ever be pushed (RULE-42 caps unchanged: 1 inbox, 5 open issues, 3 threads). `Reason` is the single enum `push_disabled_instance` (deployment flag `features.push=off` or `realtime.instance_push_enabled=false`), `plan` (plan or connection cap, including `workspace_cap`), `scope_poll` (the scope itself requests `poll`), or null when effective equals requested. `Source` (`team`, `workspace`, `instance_default`, `dev_override`) says which scope supplied the requested value. The kill switch is `push_disabled_instance`; there is no separate `kill_switch` reason.

**Endpoint `GET /v1/me/realtime-config`** (auth: any member; ETag; `Cache-Control: private, max-age=<ttl_s>`):
```json
{ "workspace_default": {"requested_mode":"hybrid","effective_mode":"poll","reason":"push_disabled_instance","mode":"poll","poll_interval_s":5,"interval_limit":"requested"},
  "teams": {"team_01H...": {"requested_mode":"poll","effective_mode":"poll","reason":"scope_poll","mode":"poll","poll_interval_s":10}, "team_01J...": {"requested_mode":"push","effective_mode":"poll","reason":"plan","mode":"poll","poll_interval_s":5}},
  "push_available": false,
  "push_channels": ["issue","inbox","thread"],
  "stream_url": "wss://ws.example.com/events",
  "ttl_s": 300, "version": 42, "fallback_to_poll": true }
```
`requested_mode`, `effective_mode` and `reason` (enum above, null when equal) are returned for every scope; `mode` is a legacy alias of `effective_mode` that clients use to pick a transport (clients never recompute it); `push_available` is false when `features.push=off`, the kill switch is on or the plan forbids push. `teams` contains only the user's teams that differ or are listed; `stream_url` is absent when every scope is `poll` (the client then never opens a socket). `version` increases on every policy change. Clients re-fetch on (a) the `config` invalidation frame / `realtime_policy.updated` delta, (b) response header `X-Realtime-Config-Version` of any poll or sync response that is greater than the cached one (this reaches poll-only clients, which have no socket), (c) `ttl_s` expiry. Server code that needs the same decisions calls `PolicyFor`; handlers never read the settings.

**Enforcement (server never trusts the client config).**
- `stream` Lambda (SSE) and the WebSocket `subscribe` route call `PolicyFor` on connect and on every subscribe: a channel whose scope is in `poll` mode (or not in the push set) is **refused**, not silently ignored. WebSocket: the connection stays for the allowed channels and the `subscribed` ack lists `refused:[{channel,code,reason}]`; if nothing is allowed the socket is closed. Close codes (application range): `4403` `channel_poll_only` (scope is poll), `4429` `connection_cap` (`user_cap` or `workspace_cap`), `4503` `push_disabled` (kill switch), `4401` ticket expired. SSE sends `event: bye` `{code,reason,retry_after_s}` then ends; HTTP 403 `realtime_poll_only` for a stream request when the whole workspace is poll. Clients treat `4403`/`4503` as "do not retry before the next config fetch", `4429` as backoff 30 s.
- On `realtime_policy.updated` the fan-out closes now-disallowed subscriptions with `4403` `reason=policy_changed`; the client re-fetches the config and falls back to polling.
- `GET /v1/sync?since=` (and `GET /v1/events/poll`) return `X-Poll-Interval: <seconds>` and `Retry-After` on 429/503, `X-Realtime-Config-Version`. The server can **slow clients down** under load: the value is `max(requested, instance floor, plan floor, load hint)` (the `PollIntervalS` of the policy already includes the floors) where the load hint is computed from the poll rate vs capacity (`poll_qps / poll_budget_qps`, steps 5 -> 10 -> 20 -> 60 s at 70/85/95 %). The client clamps to `[1, 60]` and honours it on the next request (`X-Poll-After-Ms` stays as an alias `X-Poll-Interval x 1000`).
- **Head pointer (owner decision N8 c, Nov 20).** `GET /v1/sync/head` returns `{last_sync_id}` with a strong ETag (derived from `last_sync_id` and the realtime config version) and `Cache-Control: private, max-age=0, must-revalidate`. The client polls this first; `If-None-Match` hits answer 304 from the cache layer without a Lambda duration; only a changed head triggers `GET /v1/sync?since=`. Long-poll (`wait`, up to 20 s) stays available but is not used by the client until the head-pointer idle cost is measured. Owner unit: F17-U37.
- Cost guard: kill switch (`realtime.instance_push_enabled`), per-user cap (`realtime.max_connections_per_user`), per-workspace cap by plan, alarms in F27 12.4 (`RealtimeConnectionsNearCap`, `RealtimeFallbackRate`).

**Failure matrix (server + client behaviour; client side in F26 8.6a).**

| Failure | Detection | Behaviour | User sees |
|---|---|---|---|
| Socket blocked by corporate proxy or TLS inspection | `$connect` never completes, or 3 consecutive immediate closes | circuit opens after 3 failures; push scopes poll at the policy interval; push retried (half-open) after 15 s, then 30, 60, 120, 240 s; `RealtimeFallback{reason=blocked}` | chip `Polling 5s`, tooltip "Live connection unavailable" |
| `stream` Lambda times out or recycles (14 min SSE, 2 h WS cap) | `reconnect`/`bye` frame or abrupt close | immediate reconnect with `Last-Event-ID`/delta catch-up (not a failure while < 3 in 60 s) | no change |
| Server overload (poll storm or push fan-out lag) | p95 poll latency or `OutboxLag` high | server raises `X-Poll-Interval` (load shedding), may refuse new push with `4429`; fan-out coalesces | chip `Polling 20s`, updates a bit later |
| Policy changed to `poll` while connected | `realtime_policy.updated` | close `4403`, client re-fetches config | chip changes to `Polling Ns` |
| Kill switch on | `realtime.instance_push_enabled=false` | all push sockets closed `4503` within 30 s; every scope resolves to effective `poll` (`push_disabled_instance`); collab is unaffected | banner "Live updates are off for this instance" in the admin only |
| `features.push=off` (default deployment) | deployment flag read at boot | no push infrastructure exists; effective mode is `poll` for every scope, reason `push_disabled_instance`; no socket or stream request is ever made | admin Realtime section: "Live push is not deployed on this instance; clients poll every Ns" |
| Offline | `navigator.onLine=false` or fetch failures | all loops paused, mutation queue keeps writing, delta catch-up on reconnect | chip `Offline` |

**Metrics (EMF, F27 12.3):** `PropagationMs{Kind=push|poll,Mode}` (commit -> applied, from client telemetry), `PollRequests{Mode}`, `PollIntervalServed` (distribution of `X-Poll-Interval`), `PushConnections{Plan}`, `PushConnectionRejected{Code}`, `RealtimeFallback{Reason}` (count of circuit-open events from telemetry `ui_vital`), `RealtimeConfigFetches`. Alarms: see F27 12.4 rows 41-44 (rolled up in section 12 of this doc).

**Legacy key mapping (read compatibility through the first release; removed in the next release, tracked as a task):** `rt.mode` -> `realtime.mode` (`push-all` -> `push`); `rt.push_enabled` -> `realtime.instance_push_enabled`; `rt.poll_interval_ms` (750..10000, ms) -> `realtime.poll_interval_s` (seconds, 1..60); `rt.sse_enabled` is unchanged (it chooses SSE vs WebSocket as the push implementation, deployment flag `features.push=ws|sse`; legacy name `pushTransport`), it is not a policy key. Where older text in this doc says `rt.mode`, read `realtime.mode`.

### 8.7 Sync delta and bootstrap (`internal/syncapi`)
**Cursors (R3B-L1).** `since` is an **opaque token** in `/v1/sync` and poll responses (clients never do arithmetic on it). Shared entities use the workspace cursor; the notification provider (and other user-private data: read state, snooze, archive, favorites, reminders, prefs) uses the user cursor `inbox_seq` (R11, R12) read as `WHERE user_id = me AND inbox_seq > cursor`; the bootstrap `last_sync_id` stays the workspace cursor for shared data only. One acceptance line goes to the F26 sync-client unit: inbox cursor per user (the unit owner decides wording).

Delta algorithm:
```go
func (s *Sync) Delta(ctx, a Actor, since int64, types []string, limit int) (SyncPacket, error) {
  floor := tail.Oldest(ws); last := tail.Latest(ws)
  if since < floor-1 { return 410 sync_expired }; if since > last { return 400 }
  // 1. changed ids since cursor, grouped, bounded at transaction boundary
  rows := q(`SELECT entity_type, entity_id, max(sync_id) AS sid,
                    (array_agg(action ORDER BY sync_id DESC, seq DESC))[1] AS last_action
             FROM change_log
             WHERE workspace_id=$1 AND sync_id > $2 AND sync_id <= $3 AND entity_type = ANY($4)
               AND (` + coarseUnion(a, providers) + `)
             GROUP BY entity_type, entity_id
             ORDER BY sid, entity_type, entity_id LIMIT $5`, ws, since, last, types, limit+1)
  to := cut(rows, limit, last)        // last complete sync_id; if len(rows) <= limit => to = last
  // 2. hydrate per type in parallel (<= 4 goroutines), batches of 200 ids
  for t, ids := range byType(rows[:to]) {
     h := providers[t].Hydrate(ctx, a, ids)              // applies authz.SQL / S1 / customer projection
     for id in ids { if e, ok := h.Visible[id]; ok { upserts = append(upserts, e) } else { removes = append(removes, tomb(id, last_action)) } }
  }
  return SyncPacket{Since: since, To: to, LastSyncID: last, HasMore: to < last, ...}
}
```
- Tombstone reason: `deleted` when `last_action='remove'`; `access_revoked` when `last_action='revoke'` or entity exists but is no longer visible (provider returns the id in `Hydrated.Hidden` via a cheap existence check restricted to coarse-visible-before rows); `out_of_scope` is not a value of the enum: rows the actor never could see are **not emitted** (coarse filter excluded them: no existence leak, D-F17-7 suppress). The provider returns an id in a separate existence-check result (`Hydrated.Hidden`) for `access_revoked`. The bootstrap cursor is HMAC-signed and **bound to (user, workspace, `roles_epoch`, `authz_epoch`)** (`data-model/01` 3.1.2); a mismatch answers `410 sync_expired` (contract test in F17-U22).
- Child changes (comments, attachments, ...) arrive as their own entity types (change_log writes the child and the parent `Issue` row per catalogue 4.4), so one transaction usually yields 1 Issue + n children.
- A user who gains access (added to a team, level membership) gets the new content via the `Authz`/`Member` change: the coarse filter returns nothing for old rows, so on `Authz` change for the actor the server sets `resync_types=[Issue,...]` in the next packet (provider list of "membership-sensitive" types) and the client re-bootstraps those sections. The same path covers removal (client purges types it re-bootstraps).
- Payload size guard: packet gzip, target < 512 KB; the `limit` shrinks automatically when `sum(len(Data)) > 2 MB`.

Bootstrap: sections by order `meta` (teams, statuses, workflows, labels, issue types, field configs, settings, my permissions, users-lite, config version), `notifications` (last 500 unread-or-recent rows + counters + prefs), `planning` (projects/cycles/milestones/components of visible teams), `views` (own + shared + favorites), `issues` (open or updated in `days` for visible teams, keyset by `(updated_at desc, id)`, children of those issues' comments for the most recent 200 issues only), `customers` (staff, lite). Customers/guests: `meta` (customer projection), `notifications`, `issues` of their requests. Each provider implements `Bootstrap(cur, limit)`; the engine concatenates sections, encodes the cursor `{L: last_sync_id, section, inner}` (HMAC signed, base64url, valid 30 min) and returns `done=true` after the last section. Server-side parallelism: client may call different `sections` concurrently.

Visibility and performance: `Hydrate` for issues uses `authz.SQL` on `issues i WHERE i.id = ANY($ids)`; 500 ids p95 < 120 ms (index PK + predicate). Bootstrap issues page 1000 rows p95 < 250 ms with the keyset index `(workspace_id, team_id, updated_at desc, id)` (02).

**Spike patch (Nov 19), S8 H7/H8/R2 and S7 'Parallel chunk fetch needs a manifest' (sync endpoints only):**
- **Bootstrap manifest and chunk addressing (F17-U31).** The client needs parallel chunk fetch (4 in flight, S7), so `GET /v1/sync/bootstrap?sections=manifest` also returns `chunks` (array of `{index, cursor, approx_rows}`, built from a single ordered keyset pass over the issue scope), `chunk_size` (1,000; mobile and customer 500) and `last_sync_id` (read BEFORE any data page, repeated in every page, RULE-36); a data page is addressable by `cursor` (opaque keyset on the same order), so pages of one section can be fetched in parallel without a sequential cursor chain. Optional `X-Encoded-Length`-style size hints stay optional. The existing sequential `cursor` flow stays valid.
- **Order and index.** Issue pages order by `sync_id` using `ix_issues_ws_sync` (02 3.6.1 item 45; before it the sync_id order was a BitmapOr + Sort, 0.3-6 s per chunk) or by `(updated_at, id)`. Measured at 1M issues, 50k-row scope, RLS on, 2 vCPU: chunk of 1,000 rows p95 7-180 ms (c=1; 41-173 ms at c=8), whole 50k scope 0.3-3.8 s (<= 4.5 s at c=8); budget (chunk p95 < 300 ms, 50k < 20 s) met.
- **Delta read.** `change_log` joined with the visibility predicate in the select list (not visible = tombstone): 500 rows p95 4.8-9.8 ms (c=1), 48-73 ms (c=8); poll probe `max(sync_id)` p95 0.30 ms and the `workspace_sync` row 0.19 ms. The 150 ms budget holds (c=32 saturates at 93-235 ms).
- **`sync_id` allocation hotspot (S8 R2, decided Nov 19: keep the counter row).** The one-row `workspace_sync` counter measured p99 263 ms at 200 tx/s (p95 18 ms; sequence p99 14 ms) because of lock and commit stalls above 100 ms. Mitigations adopted here: allocate `sync_id` as the **last statement of the transaction** (UNVERIFIED for notification writers; the S8 R2 run did not include them, so load gates apply: 32 concurrent creators and 200 tx/s with notification writers must stay under the S8 budget before launch) and **batch per chunk** (`platform.NextSyncID(ctx, tx, ws, n)` once per fan-out chunk or per `MoveBatch`/import batch, never per row); consider per-team counters later. A plain sequence is NOT adopted: its values are not commit-ordered, so a slow transaction can commit after a reader advanced past its id and the delta would miss a change; moving to sequences would need a visibility horizon (read only ids below the oldest in-flight xmin). **Decided (Nov 19): keep the counter row** (events.md 1.4, D-evt-2 resolved; escape hatch = sequence plus visibility horizon behind the same `last_sync_id` contract, not built now).

### 8.8 Presence
`presence.Heartbeat` upserts (05 SQL), then `presence.List(exclude self)` and returns `others[]` joined with `users` for name/avatar in one query. No SSE message (events 1.8: no `sync_id`); clients rely on the 10 s response; composing banner "Maria is writing a reply to the customer" uses `composing_visibility`. Customers 403.

### 8.9 Web push client side contract
`public/sw-push.js` (registered only in standalone, not embedded): `push` event -> `registration.showNotification(title, {body, tag, data:{url}, icon, badge, lang})`; `notificationclick` focuses an existing client and posts `{type:'open', url}` else `clients.openWindow(url)`; `pushsubscriptionchange` re-registers via `POST /v1/me/push-subscriptions`. VAPID keys per instance (`instance_config`, ES256), `sub:` = instance contact; rotation procedure in rollout.

### 8.9a Strict data rules: device keys, policy, revocation (Nov 20, D-BDB-8; units F17-U42..U45)

Owner decision (batch 14): browser storage is unencrypted by default; `security.strict_data_rules` (entitlement `strict_data_rules`, Enterprise or add-on, default off) forces the strict profile and with it **encryption at rest with a server-issued per-device key**. Why F17 owns it (and not F19 or F01): the unlock call is part of the sync start-up path (it runs next to the bootstrap manifest and returns with the same policy version), the policy reaches clients through the F17 channels (`me.settings`, manifest, `config` frame, `X-Realtime-Config-Version`), and F19 (keys, OAuth, webhooks) is about credentials of integrations, not of a browser cache. F01 keeps `user_sessions` and only emits the revoke signals F17 consumes.

Package `internal/strictdata` (policy, overlay, hooks, enable, disable, delivery) and `internal/syncapi/storagekey` (derive, store, epoch, rotate, revoke, handlers).

**Derivation (K3).** `dk = HKDF-SHA256(ikm = workspace data key of generation root_generation, salt = browser_store_keys.key_salt, info = "draqen/bdb/device-key/v1|ws|user|device|epoch", L = 32)`. The workspace data key comes from `tenantkms` (unwrapped in memory, cached for the request only). The derive function is the only reader of `key_salt`.

**Unlock** (`POST /v1/sync/storage-key`; and the rotate endpoint): the operation carries `x-reveal-once: true` and `x-mints-secret: true` (F28-U02 lint, R2-S1); a replay of the idempotency key answers `409 replay_unavailable` (batch 15 D-01); the key is not stored by the idempotency layer (test in F17-U43). In one transaction with the caller's tenant context:
1. Resolve the effective policy (`strictdata.Policy(ws)`); `enabled=false` returns `403 strict_data_rules_off` with the current `policy_version` (the client wipes the encrypted database and bootstraps normally); `local_storage=memory` returns `403 storage_key_memory_only`.
2. Rate limit (user, device, IP) with `rate_limit_buckets`; refuse with `429` and `Retry-After`; sampled `browser_store_key.denied`.
3. Upsert `(workspace, user, device)`: new row = epoch 1, random 32-byte salt, `registered=true`, `browser_store_key.registered`; cap 10 active devices per user (least recently issued is revoked, `cap_evicted`). A `revoked` row is reactivated with `key_epoch + 1` and a new salt (so an old database can never be opened again).
4. Rotation check: if `now - rotated_at > key_rotate_days` (and the value is not 0), or the workspace data key generation changed policy (`root_generation` retired), rotate gracefully: `prev_*` = current, epoch + 1, new salt, `prev_valid_until = now + 7 days`, event `browser_store_key.rotated` kind `graceful`. If the client sent `have_epoch` equal to `prev_key_epoch`, the response carries `previous`.
5. Update `session_id`, `last_ip`, `label`, `last_issued_at`, `issue_count`, `policy_version`; derive `dk`; respond `200` with `Cache-Control: no-store`. The key is never logged; the audit event for a plain re-issue is **not** written (metric `bdb_unlock_total{result}` only), registration, rotation, revocation and denial are.

**Revocation signals** (consumers in `storagekey/hooks.go`): `DELETE /v1/sync/storage-key/{device_id}` (own device, sign-out and "remove device"); `auth.session_revoked` (by `session_id`); `auth.revoke_sessions_for_member` and member removal or ban (all keys of the user); `strict_data_rules.disabled` and workspace deletion (all keys). Revoking sets `status='revoked'`, zeroes `key_salt` and `prev_key_salt`, writes `revoke_reason`, emits `browser_store_key.revoked` (one event per call with `keys` count).

**Policy delivery.** `me.settings` gains `strict_data_rules: {enabled, version, local_storage, key_rotate_days}` plus the effective overlay values (`sync.scope_days` and the others already show their capped value and `source: strict_data_rules`); the bootstrap manifest carries `policy: {strict, version}`; a change bumps the config epoch and `X-Realtime-Config-Version`, and the `config` frame lets online clients react within seconds. Order guarantee for disable (K5): the transaction first revokes all keys, then writes the setting.

**Enable and disable** (`PUT /v1/workspace/strict-data-rules`): needs `security_policy.manage` and, to enable, `entitlements.Has(ws,'strict_data_rules')` (plan, active add-on or license override, else `403 entitlement_required`); disabling needs the typed workspace name (`confirm`) because it shreds device keys (`409 confirmation_mismatch`). Both write the `settings` rows with `expected_version`, bump `policy_version`, emit `strict_data_rules.enabled|disabled` (security level, audit, SIEM) and `setting.updated`. Entitlement loss (downgrade, add-on expiry): the policy stays on (fail secure); only the disable direction is accepted (`lock_mode` exception, `data-model/06` 32.2).

**Overlay and future hooks.** `internal/strictdata/overlay.go` is one declarative table `{key, op, value, appliesTo}` (browser-database 16.2) read by the F03 resolver as its last stage; `hooks.go` defines `type Hook interface{ Name() string; OnEnable(ctx, tx, ws) error; OnDisable(ctx, tx, ws) error }` and a registry the policy runs inside the enable and disable transactions. At launch exactly one hook is registered (`browser_keys`). **Future hooks, not built:** server-side export off, shorter token TTL, IP allow-list required, stricter session, public links and portals off, UI export/print restrictions (`browser-database.md` 16.10). `GET .../strict-data-rules` returns `future_hooks: []` so the admin page never promises one.

**Failure and observability.** Metrics: `strict_unlock_total{result}`, `strict_unlock_ms`, `strict_keys_active`, `strict_rotate_total{kind}`, `strict_revoke_total{reason}`, `strict_denied_total{reason}`; alarms: unlock error rate > 2% for 10 min, 429 rate > 5%, unlock p95 > 300 ms. Failure of the key service means clients show the Locked screen (no data loss); the unlock path has no dependency on the sync cursor, so a sync outage does not block unlock and vice versa.

---

## 9. UI design

Feature folders: `src/features/inbox/` (page, list, row, preview, shortcuts), `src/features/notifications/` (bell panel, prefs, push enable, reminders picker), `src/shell/realtime/` is **F26's**; this doc supplies `src/features/inbox/sync/` entity definitions.

### 9.1 Components

| Component (path) | Props | States |
|---|---|---|
| `InboxPage` (`inbox/InboxPage.tsx`) | route `/inbox`, `?n=<notification id>`, `?filter` | loading (first load skeleton only), empty ("You are all caught up", per filter variants), error (retry), forbidden n/a, offline (banner, local data shown, actions queued) |
| `InboxToolbar` | `filter`, `types[]`, `groupByIssue`, `unread`, handlers | chips for types, toggle Unread/All/Snoozed, mark-all-read (`Alt+U`), search (`Mod+F`) |
| `InboxList` | `items`, `activeId`, `onActivate` | virtualised fixed-height rows (56 px, 44 px compact), roving tabindex, `content-visibility`, no animation while scrolling |
| `InboxRow` | `notification`, `group?`, `selected`, `expanded` | unread dot, actor avatar, summary (`summary_key` + params rendered by i18n), issue key + title, project/customer chip, relative time, hover actions (read, snooze, delete), group count badge, `also` types icons, mandatory lock icon |
| `GroupRow` | `group` | collapsed row (count, latest summary), expands inline to child rows |
| `InboxPreview` | `notification` | renders `<IssueDetail host="peek">` (F05) or a type-specific card for non-issue types (SLA, rule notice, system notice with job link, project update, view match); loading skeleton only first time |
| `SnoozePicker` | `onPick(date)`, `presets` | presets from `snooze_defaults`, "Pick date and time", keyboard `1..4`, `Enter` |
| `BellButton` / `BellPanel` (`notifications/Bell*.tsx`) | `count` from `InboxCounters` | popover 360 px, last 10 (from store), "Open inbox" (`G I`), "Mark all read", empty and offline states; panel opens < 50 ms from local data |
| `NotificationPrefsPage` (`notifications/prefs/`) | route inside Preferences | matrix type x channel with switches, lock/managed badges (`source=admin` or `locked`), unavailable cells with CTA (link Slack, enable push), digest, quiet hours, DND, snooze presets, "notify me of my own changes" |
| `AdminNotificationDefaults` | route in admin | defaults matrix (workspace/team scope), lock toggles for lockable types, per-user override drawer (`GET/PATCH /v1/admin/users/{id}/notification-prefs`) with managed indicator |
| `PushEnableCard` | | permission states (default/granted/denied/unsupported/embedded), registered devices list with revoke, test button |
| `ReminderPopover` | `issueId` | `Shift+H` on an issue (row, board card, peek, detail; plain `H` stays Snooze in inbox, triage and reviews, batch 33): presets, parser input and custom date as `ui/issue-context-menu.md` 4.11; shows the existing reminder with cancel |
| `PresenceStack` | `issueId` | avatars of `others` (max 3 + N), composing banner; hidden for customers |

### 9.2 Sync-store entities, indexes, mutations
- Entities: `Notification` (key `id`, fields exactly the `Notification` schema), `InboxCounters` (singleton), `NotificationPrefs` (singleton, version), `Reminder`, `PushSubscription` (fetched server-driven, not synced).
- Local indexes (worker): `notifications by surfaced_at desc`, `by issue_id`, `by (read_at is null)`, `by type`, `by snoozed_until`. Filter chips, unread/all/snoozed, group-by-issue and in-inbox search over `payload` strings all execute **locally** over the bootstrap window (last 500 rows or 60 days); "Load older" falls back to `GET /v1/notifications?after=` and merges.
- Mutations (optimistic, persisted queue, `Idempotency-Key`): `markRead/unread` (patch), `snooze`, `archive`, `deleteRead` (`batch delete_read`), `markAllRead`, `importance`, `unsubscribeIssue`. On failure: rollback + toast; `404` on purged row => local remove. Counters are recomputed locally immediately and reconciled with the server `counters` in the response.
- Realtime: the SSE `Notification` messages with `channel inbox` trigger `GET /v1/sync` (F26); own echoes are idempotent by version. Bell badge updates from the counters entity; document title shows `(n)`; favicon badge optional via `navigator.setAppBadge`.
- Server fallbacks: older pages, counts if store cold, prefs.

### 9.3 Keyboard shortcuts (`08-keyboard-shortcuts.md`, scope Inbox)
`G I` open inbox; `J/K` move; `Enter` open (focus preview); `U` toggle read; `H` snooze picker; `Backspace` archive/delete; `Shift+Backspace` delete read; `Shift+S` unsubscribe from issue; `Alt+U` mark all read; `Mod+F` search; `Esc` close preview on phone; `Space` toggle group expand; `1..` are **not** bound here (Triage inbox only). All actions also in the command menu ("Inbox: ...").

### 9.4 i18n keys
`inbox.title`, `inbox.filter.unread|all|snoozed`, `inbox.empty.unread|all|snoozed|search`, `inbox.markAllRead`, `inbox.search.placeholder`, `inbox.group.toggle`, `inbox.group.moreEvents` (ICU plural), `inbox.row.actions.read|unread|snooze|delete|unsubscribe`, `inbox.snooze.title|1h|3h|tomorrow|nextWeek|custom`, `inbox.undo.deleted|snoozed|read`, `inbox.mandatory.tooltip`, `inbox.managed.badge`, `bell.title`, `bell.openInbox`, `bell.empty`, `bell.unreadCount` (plural), `notif.type.<type>` (17), `notif.summary.<type>.<variant>` (e.g. `notif.summary.mention.comment`, `notif.summary.assignment.added|removed`, `notif.summary.sla_breach`, `notif.summary.system_notice.<source>`), `prefs.notifications.title|matrix.*|digest.*|quietHours.*|dnd.*|snooze.*|ownChanges`, `prefs.notifications.locked`, `prefs.notifications.managedByAdmin`, `prefs.notifications.channel.<ch>.unavailable|link|enable`, `push.enable.title|denied|unsupported|embedded|test|devices|revoke`, `reminder.title|set|cancel|presets`, `presence.viewing|composing.external|composing.internal`, `rt.connection.live|reconnecting|offline`, `err.pref_locked`, `err.sync_expired`.

### 9.5 Accessibility
List is `role="listbox"` with `aria-activedescendant`, rows `role="option"`, group rows `aria-expanded`; unread state announced ("unread"); `aria-live="polite"` region announces new notifications count (throttled to 1 per 10 s, never for own actions); snooze picker is a focus-trapped dialog; switches in the prefs matrix have row+column labels (`aria-labelledby` both); contrast >= 4.5:1, focus-visible rings; `prefers-reduced-motion` removes row-slide animations (otherwise 120 ms opacity/transform); desktop notifications respect OS DND.

### 9.6 Responsive and smoothness
- Desktop two panes (list 380 px, preview flex); tablet: list + overlay preview; phone: list then full-screen preview with back; swipe left = archive, swipe right = read/unread (pointer events, 8 px threshold, haptic optional), tap targets >= 44 px.
- ADR-012 rules: no spinner for local data; interaction < 100 ms; 60 fps virtual scroll; preview morph via View Transitions when supported; toasts with Undo (`Mod+Z`) for archive/delete/snooze/mark-all-read (undo = inverse mutation within 10 s).
- Customer mode: `CustomerNotificationCentre` (simple list of `ticket_*` rows, mark read, email prefs toggles per type, no groups, no admin badges).
- Shadow DOM: popover/dialog portals render inside the module's shadow root container; `Notification.requestPermission` and service worker registration are host-level, so embedded mode hides the push card (RULE-41); keyboard handlers attach to the module root, not `document`, and ignore events from inputs; focus restoration after snooze picker closes.

---

## 10. Work units

| ID | Title | side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---| --- |---|---|---|---|---|
| F17-U01 | Migration requests + seeds | infra | a | `migrations/F17_0001_notify_requests.sql` (R1 surfaced_at+indexes, R2, R3, R4, R5, R9, R10), `internal/notify/seed/types.go` | 06 tables | migration up/down on empty and populated DB; `notification_types` seeded with 17 types, lockable flags, `min_plan_channels` | S | U02, U03 |
| F17-U02 | Prefs resolution library | api | a | `internal/notify/prefs/effective.go`, `effective_test.go` | U01 (types) | table-driven tests for all 7 precedence levels, locks, team/user overlap; 100% branch | S | U01, U03 |
| F17-U03 | Recipients resolvers (all types) | api | a | `internal/notify/recipients/*.go` (see 8.1) | 02 tables, 01 authz | each type's mapping from 4.2 with fixtures; RULE-4,5,6,10,11,12 tests | L | U02 |
| F17-U04 | Fanout consumer + apply tx | api | a | `internal/notify/fanout/{consumer,plan,apply,chunk}.go` | U02, U03 | idempotent replay (RULE-1), collapse (RULE-2/3), counters (incl. per-user `inbox_seq`) + outbox in one tx, no `NextSyncID` for private rows, ids-only payload (R3B-S2), `NextSyncID` is the last statement of the apply transaction (test), 2000-recipient chunking | L | U05 |
| F17-U05 | Retraction + S1 handling | api | a | `internal/notify/fanout/retract.go` | U04 | RULE-8 incl. out-of-order (backstop for deleted issues; access is enforced by the read-time join, R3B-S2) | M | U04 |
| F17-U06 | Inbox read APIs | api | a | `internal/notify/inbox/{list,get,groups,counts,repo}.go`, handlers | U01 | list/filter/group keyset; visibility join and redacted row; `q=` searches the live visible title; p95 < 80 ms with 20k rows/user (join over 50 rows per page UNVERIFIED, measure first); no cross-user leakage | M | U07 |
| F17-U07 | Inbox write APIs + counters | api | a | `internal/notify/inbox/{patch,batch,mark_all,counters}.go` | U06 | read/snooze/archive/importance/unsubscribe on the per-user cursor; counters computed from visible rows or corrected on read; idempotent; events emitted | M | U06 |
| F17-U08 | Prefs/defaults/locks/admin API | api | a | `internal/notify/prefs/{service,repo,admin,defaults,locks,settings}.go`, handlers | U02 | `pref_locked` 422, `expected_version` 409, admin `set_by_type`, audit rows | M | U06 |
| F17-U09 | Dispatch core + email + chat | api | a | `internal/notify/dispatch/*.go` | U04, F16, F20 interfaces (mocks) | grace/read-skip, quiet hours (SLA breach bypasses them by default, deferred when `notifications.sla_bypass_quiet_hours=false`; test both), rate limit, claim-then-send, retries; statuses recorded | L | U10 |
| F17-U10 | Web push (VAPID) | api | a | `internal/notify/push/*.go`, handlers | U09 | register/revoke/test; 410 handling; payload encryption verified against RFC 8291 vectors | M | U09 |
| F17-U11 | Timers: snooze, reminders, digest, retention, reconcile | api | a | `internal/notify/timers/*.go`, `internal/notify/digest/*.go`, `internal/notify/reminders/*.go`, `internal/notify/retention/*.go` | U04 | RULE-20,25,30,32; sweep idempotent under concurrent workers | L | U12 |
| F17-U12 | Tailer + stream Lambda | api | b | `internal/realtime/{tail,stream}/*.go`, `cmd/stream/main.go`, CDK stub reference | U01 | SSE resume, coalescing, 14-min reconnect, filters, connection limit; hybrid channel set (RULE-42) with `subscribed` frame; Floci streaming test | L | U11 |
| F17-U13 | Poll endpoint (hybrid: `poll_after_ms`, 204 headers, non-push channels) | api | b | `internal/realtime/poll/handler.go` | U12 (tailer, filter) | 204 with `X-Last-Sync-Id`/`X-Poll-After-Ms`, 200 with `poll_after_ms`, `sync_expired`; non-push channels served only by poll in hybrid mode; stretch-under-load test | S | U14 |
| F17-U14 | Sync registry, delta, tombstones | api | b | `internal/syncapi/{registry,provider,delta,tombstone,coarse}.go` | U12 filter | RULE-33..36; leak tests; fail-closed provider contract suite (a provider that cannot evaluate a row drops it); wake-only frames | L | U13, U15 |
| F17-U15 | Bootstrap engine + notification provider | api | b | `internal/syncapi/{bootstrap,cursor,gzip}.go`, `internal/syncapi/providers/notification.go` | U14 | signed cursor bound to (user, workspace, `roles_epoch`, `authz_epoch`), `last_sync_id` first, resumable, section parallelism; notification provider on the user cursor and hydrating under the predicate | M | U14 |
| F17-U16 | Presence response + SSE-less client contract | api | b | `internal/realtime/presence/api.go` | 05 | `others[]` in heartbeat; customers 403 | S | any |
| F17-U17 | Inbox page, list, row, preview, shortcuts | ui | a | `src/features/inbox/{InboxPage,InboxList,InboxRow,InboxPreview,inboxShortcuts}.tsx`, `src/features/inbox/index.ts` | U06, U07 (mock server), F26 store mock | shortcuts table 9.3, local filtering, virtualised 5k rows 60 fps, a11y | L | U18 |
| F17-U18 | Bell panel + badge | ui | a | `src/features/notifications/Bell*.tsx` | U17 store entity | opens < 50 ms offline, count updates by SSE | S | U17 |
| F17-U19 | Prefs UI + admin defaults/override UI | ui | a | `src/features/notifications/prefs/*`, `src/features/notifications/admin/*` | U08 | matrix with locks/managed badges, digest, quiet hours | M | U17 |
| F17-U20 | Push enable UI + service worker + reminders UI | ui | a | `src/features/notifications/push/*`, `public/sw-push.js`, `src/features/notifications/reminder/*` | U10, U11 | permission flows; embedded hides; reminder `H` | M | U19 |
| F17-U21 | Customer notification centre | ui | a | `src/features/inbox/customer/*` | U06 | only `ticket_*`; no group/admin UI | S | any |
| F17-U22 | Contract tests (OpenAPI) | api | b | `test/contract/notifications_realtime_test.go`, `contract/notifications-realtime.yaml` | all API units | every path/response validated against the YAML | M | U23 |
| F17-U23 | Seeds, fixtures, mocks | infra | a | `testdata/notify/*.json`, `ui/mocks/notifications.ts`, `ui/mocks/sse.ts` | U01 | 3 workspaces, 40 users, 20k notifications; SSE mock with replay | S | U22 |
| F17-U24 | E2E | infra | a | `e2e/notifications.spec.ts`, `e2e/realtime.spec.ts` | U17-U20 | comment -> bell +1 < 1 s p95; offline mark-read replays; push mock delivery; list change by another user visible < 5 s p95 (poll), open issue comment visible < 1 s p95 (push) | M | after UI |
| F17-U25 | Observability + CDK + dashboards | infra | a | `deploy/stream.ts`, `deploy/dashboards/notify.json`, alarms | U12 | alarms in section 12 present in synth | S | any |
| F17-U31 | Bootstrap manifest, scope id, tiers, parallel chunk addressing | api | b | `internal/syncapi/{manifest,scope,tiers,chunks}.go` | F17-U15 | Adds `GET /v1/sync/bootstrap?sections=manifest&profile=desktop\|mobile\|customer&scope_days=&max_issues=` returning `{bootstrap_id, last_sync_id, chunks[{index, cursor, approx_rows}], chunk_size (1000; 500 mobile/customer) with chunk addressing by opaque keyset cursor so 4 pages fetch in parallel, order by sync_id on ix_issues_ws_sync, chunk p95 < 300 ms at 1M issues (Spike patch (Nov 19), S7/S8), scope_id (hash of sorted team ids, days, member_type, authz_version), schema_version, scope{profile, team_ids, issue_scope_days, max_issues, truncated, teams[{team_id, complete_open, complete_since, estimated_total}], tiers[{tier,name,count,included}]}}` and adds `scope_id` to `SyncPacket`; issue tiers T1-T5 as in F26 2.3 (cap 5000/500/..., cut at `max_issues`). Test: changing team membership changes `scope_id`; tiers deterministic; shipped before F26-U13 so the client never derives scope, tiers or coverage itself (owner decision N22) | M | blocks F26-U13 (sequenced first, N22 c) |
| F17-U33 | Hybrid channel policy (`realtime.mode`; legacy name `rt.mode`) | api | b | `internal/realtime/policy/{channels,mode}.go`, `internal/realtime/policy/policy_test.go` | U12 | `realtime.mode` = requested `hybrid` (default) / `poll` / `push` (legacy `rt.mode=push-all`); effective mode computed by U40; channel allow-list per mode (resolved by U34); push set caps (1/5/3); container mode forces push-all; table-driven tests incl. customers/guests | S | U13 |
| F17-U34 | Realtime policy settings and `PolicyFor` resolver | api | b | `internal/realtime/policy/{resolver,settings,reason}.go`, `internal/realtime/policy/resolver_test.go`, `migrations/F17_0002_realtime_settings.sql` | U33, 03 registry | six keys seeded in `setting_defs` (defaults, ranges, scopes); `PolicyFor` precedence kill switch > dev override > team > workspace > instance with table tests (all combinations, interval clamp 1..60, hybrid cannot contain `list`/`presence`, customers inbox-only); cached 30 s and invalidated by `realtime_policy.updated`; `Reason` filled | M | U35, U37 |
| F17-U35 | `GET /v1/me/realtime-config` | api | b | `internal/realtime/configapi/{handler,etag,version}.go`, `contract/realtime-config.yaml`, `internal/realtime/configapi/handler_test.go` | U34 | returns the 4.x shape (`workspace_default`, `teams`, `push_channels`, `stream_url`, `ttl_s`, `version`); ETag/304; `stream_url` absent when every scope is poll; version bumps on any setting change; `config` invalidation frame emitted; no other user's teams leak | S | U34, U36 |
| F17-U37 | Poll interval hints, load shedding and head pointer | api | b | `internal/realtime/poll/{hints,loadshed}.go`, `internal/realtime/poll/hints_test.go` `internal/realtime/poll/head.go`, `internal/realtime/poll/head_test.go` | U34, U13 | `X-Poll-Interval`, `Retry-After`, `X-Realtime-Config-Version` on `GET /v1/sync` and `/v1/events/poll`; `X-Poll-After-Ms` alias kept; load steps 5/10/20/60 s at 70/85/95 % of the poll budget with hysteresis; never below the policy interval; `GET /v1/sync/head` returns `{last_sync_id}` with a strong ETag derived from `last_sync_id` and `X-Realtime-Config-Version`, `Cache-Control: private, max-age=0, must-revalidate`; an idle poll with `If-None-Match` is a 304 served from the cache layer without a Lambda duration (N8 c); long-poll `wait` stays unused until measured | M | U34, U36 |
| F17-U38 | Connection caps, kill switch, metrics | api | b | `internal/realtime/caps/{user,workspace,plan}.go`, `internal/realtime/metrics.go`, `internal/realtime/caps/caps_test.go` | U34, U12 | per-user and per-plan caps enforced at connect (oldest closed first for the user cap); plan table read from entitlements; metrics of 8.6a emitted; Free plan resolves to `poll` (proposal D-RT-1) | S | U36, U37 |
| F17-U40 | Effective-mode computation and `features.push` gate | api | b | `internal/realtime/policy/{effective,gates}.go`, `internal/realtime/policy/effective_test.go` | U34, U38, F27-I43 | `PolicyFor` returns `RequestedMode`, effective `Mode` and `Reason` (`push_disabled_instance`, `plan`, `scope_poll`, null); table tests: flag off, kill switch, Free plan, workspace cap, requested poll, hybrid and push with everything on; `features.push=off` => every scope `poll` and no socket row; default deployment still stores requested `hybrid`; collab flags have no effect on the result | S | U35, U41 |
| F17-U42 | Browser store keys: table, derivation, epochs, rotation and revoke core | api | c | `db/migrations/platform/0043_browser_store_keys.sql`, `db/migrations/platform/0044_strict_data_rules_seed.sql`, `internal/syncapi/storagekey/{derive,store,epoch,rotate,revoke}.go`, `internal/syncapi/storagekey/derive_test.go` | F00-U48, F01-U10, F17-U15 | table 32.1 up and down, CHECKs and RESTRICTIVE RLS tested (a user never reads another user's row, salts absent from every list query and view); HKDF known-answer vectors for derivation; the same inputs give the same key across restarts and the key changes with workspace, user, device, epoch or generation; revoke zeroes both salts and the key can no longer be derived; graceful rotation keeps `prev_*` 7 days and clears it by `auth.gc_sessions`; device cap eviction; add-on CHECK extended and 0044 seeds entitlement, matrix row, rate-limit dimension; log scrubber test (no key, salt or data key in any log line or event payload) | M | U43, U44 |
| F17-U43 | Storage-key endpoints, rate limits, revoke consumers, events | api | c | `internal/syncapi/storagekey/{handler_unlock,handler_delete,handler_admin_rotate,ratelimit,hooks,events}.go`, `contract/strict-data-rules.yaml`, `internal/syncapi/storagekey/handler_test.go` | F17-U42, F17-U22, F01-U10 | `POST /v1/sync/storage-key` and `DELETE` per 4 and 8.9a with exact status codes, `Cache-Control: no-store`, no key in logs; unknown device registers (`registered=true`), a revoked device is reactivated with epoch + 1; `have_epoch` equal to the previous epoch returns `previous`; 429 with `Retry-After` per user, device and IP; 403 `strict_data_rules_off` and `storage_key_memory_only`; consumers revoke on `auth.session_revoked`, member removal, ban and workspace delete; admin rotate shreds one user or the workspace with typed confirm; events `browser_store_key.registered|rotated|revoked|denied` with the payloads of `catalogs/addenda/F17-events.md` (denied is sampled 1 per minute per user); contract tests; tenant isolation | L | U44 |
| F17-U44 | Strict data rules policy: overlay, enable and disable, delivery, entitlement gate, hook registry | api | c | `internal/strictdata/{policy,overlay,hooks,enable,disable,delivery}.go`, `internal/strictdata/policy_test.go`, `internal/settings/registry/strict_data_rules.json`, `internal/http/strict_data_rules.go` | F17-U42, F17-U31, F03-04, F03-05 | registry rows (`security.strict_data_rules`, `security.strict_local_storage`, `security.strict_key_rotate_days`, `sync.at_rest_encryption` forced, `sync.evict_closed_days`, `sync.cache_comments`, `sync.pii_mode`) validate against the schema; overlay stage returns capped or forced values with `source: strict_data_rules` and `locked: true` for every key of 16.2, never loosens an admin's stricter value, applies the customer floor only to customer and guest member types; enable needs `security_policy.manage` plus entitlement (plan, add-on, licence override) else `403 entitlement_required`; disable needs typed name and revokes all keys in the same transaction before the setting commits (K5, tested with a crash between); entitlement loss keeps the policy on and only accepts disable; `me.settings`, manifest `policy` and the config epoch change; `strict_data_rules.enabled|disabled` events; `GET` returns aggregate counts only and `future_hooks: []`; a second registered dummy hook runs in the enable and disable transactions in tests (proves the extension point) | L | U45 |
| F17-U45 | Admin UI: Strict data rules page and Data > Local data section | ui | c | `src/features/admin-workspace/StrictDataRulesPage.tsx`, `src/features/admin-workspace/strict/{EffectiveProfileTable,EnableDialog,DisableDialog,RotateKeysDialog,DeviceStats,FutureRestrictions}.tsx`, `src/features/admin-data/LocalDataSection.tsx`, `src/features/admin-workspace/strict/i18n.en.js` (keys `admin.strict.*`) | F17-U44, F03-23, F03-20 | page per `ui/admin-workspace.md` 6a and `ui/admin-data.md` 3a: toggle with the plain explanation (what changes, no offline cold start, unsent changes on offline devices are lost on disable), entitlement lock state with "Ask your instance operator" and request button, read-only effective profile table with source badges, local storage radio (encrypted or memory), rotation days field, enable confirm and typed-name disable and rotate dialogs, aggregate device counts, disabled future-restrictions list; all states (loading, no entitlement, enabled, disabling, error); keyboard and axe 0 serious; pseudo-locale; Playwright against the mock covers enable, disable with wrong name, rotate | M | none |
| F17-U41 | Realtime config API: requested, effective, reason | api | b | `internal/realtime/configapi/{effective,schema}.go`, `internal/realtime/configapi/effective_test.go` (fields are added to the realtime-config contract owned by U35) | U35, U40 | every scope carries `requested_mode`, `effective_mode`, `reason`, plus legacy `mode` = effective and `push_available`; `stream_url` absent when no scope is pushable; ETag changes when effective mode changes because of a deployment flag (version bump on boot config change); contract validated | S | U39 |
| F17-U46 | Pulse feed and summary schedule (workspace default plus personal override) (after first release, batch 27, proposal) | api | after | `internal/notifications/pulse/{feed,schedule,digest_job}.go` | F17-U11, U-F10-10 | feed of project and initiative updates the viewer may read (keyset); summary digest at the workspace default or the personal schedule (`never` allowed); settings `pulse.enabled`, `pulse.default_schedule`, user preference `pulse.schedule`; off by default | M | F17-U47 |
| F17-U47 | UI: Pulse page and Settings > Features > Pulse, personal schedule in Preferences (after first release, batch 27, proposal) | ui | after | `src/features/pulse/{PulsePage,PulseItem,PulseSettings}.tsx` | F17-U46, F26-U21 | hidden when disabled; schedule picker for workspace and personal; axe clean | S | F17-U46 |
| F17-U48 | UI: Admin Notifications page (workspace defaults, channels, digest, quiet hours, per-team overrides) | ui | b | `src/features/admin-notifications/{AdminNotificationsPage,DefaultsMatrix,ChannelsCard,DigestCard,QuietHoursCard}.tsx` | F17-U11, F26-U21 | spec `ui/admin-notifications.md` (file missing: Missing specification; interim `ui/admin.md` section 4); users may only narrow the workspace defaults; locked types cannot be switched off by users; axe clean | M | none |
| F17-U49 | API: Reminders atom switch (`me.reminders.manage`), bounds validation, `GET /v1/me/reminders` filters, fire and silent cancel on access loss, events | api | a | `internal/notify/reminderapi/{api,validate,fire}.go`, `catalogs/addenda/M01-*.md` | F17-U11, F17-U06 | Atom checked on all three endpoints (`me.favorites.manage` no longer sufficient); past and over-one-year `remind_at` rejected; replace keeps one pending row; due creates one `reminder` notification, dedupe by `reminder_id`; access loss cancels with reason `access_lost`; events `reminder.set`, `reminder.due`, `reminder.canceled`; purge 90 days after firing | S | F17-U50 |
| F17-U50 | UI: Remind me submenu and `ReminderPopover` (presets, parser, custom, Remove reminder), Reminders filter in Inbox, `G Shift+H` | ui | a | `src/features/notifications/remind-menu/{RemindMenu,ReminderPopover,RemindersFilter}.tsx` | F17-U20, F17-U49, F08-U33 | Presets of `ui/issue-context-menu.md` 4.11 (evening row omitted after 17:00, next cycle row hidden without a cycle); shared `dateparse`; heading shows the pending time; bulk sets one reminder per issue in a change group; Inbox Reminders filter lists pending and fired; axe 0 serious | M | F17-U49 |


### 10.1 After first release units (owner decisions N1 C and N2, Nov 20; not built in the first release, not counted by `tools/work-units/build.py`)

| ID | Title | Why deferred | Depends on | Size |
|---|---|---|---|---|
| F17-U32 | Hybrid push over WebSocket (fan-out + subscriptions): `internal/realtime/wspush/*`, `cmd/worker-events/ws_push_hook.go`; acceptance as designed (frames identical to 4.1, subscription change without reconnect, GoneException cleanup, 200-connection p95 < 1 s, kill switch, no hook when `features.push=off`) | Launch realtime is poll only; `features.push` stays off by default | U12, U01, F27-I43 | M |
| F17-U36 | Stream/WebSocket enforcement and close codes: `internal/realtime/enforce/*` (`4403`, `4503` within 30 s, `4429`, SSE `bye` + 403 `realtime_poll_only`) | Depends on push | U34, U32, U12 | M |
| F17-U39 | Admin Realtime settings section (workspace + team): `src/features/admin/realtime/*` (mode radio, effective-mode line, interval slider, channel picker, cost hint, test connection) | N2: realtime admin pages later; the poll interval stays a setting and a config key | U35 (mock), F26 shell | M |

Slice **c** (F17-U42 to U45 with F26-U48 to U51, 11.0 session-days, strict data rules, batch 14) is sequenced after the first release (R3B-C1, confirmed) and is not counted by `tools/work-units/build.py`. Unit numbers U26 to U30 are reserved (never allocated). In the first release the stream Lambda (U12, container mode; with `features.push=off` nothing opens a socket) and the poll endpoint (U13) stay; U33-U35, U37, U38, U40, U41 stay (requested versus effective mode, `push_available=false`).

---

## 11. Test plan

- **Unit**: prefs precedence (all combos, locks), recipients per type, priority collapse, quiet-hours date math across DST and time zones (Europe/Berlin spring-forward, Asia/Kolkata no DST), digest windowing, coalescer (remove beats update), cursor signing, tombstone reason selection.
- **Contract**: all paths in `notifications-realtime.yaml` validated (requests/responses/status codes), SSE frames parsed against 4.1, `410 sync_expired` shape.
- **Integration (Floci/docker)**: outbox -> SQS -> fanout -> rows -> email job (F16 mock) -> `notification.dispatched`; `stream` Lambda with response streaming through the Function URL emulation (own streaming helper, not the `lambdaurl` package; first chunk 4.8 ms, 20 chunks and a 70 s stream verified in S1, abort untestable locally; Spike patch (Nov 19)): connect, replay from `Last-Event-ID`, 14-min lifetime simulated with clock, 7th connection evicts the oldest; `tick-snooze` wake; digest at 08:00 local; retention batches; web push to a local push-service stub (201, 410, 429).
- **Security**: tenant isolation (workspace B events never reach workspace A streams; RLS); IDOR on `/notifications/{id}`, `/admin/users/{id}/...` (needs `notification.override.user`), `/issues/{id}/reminder`; S1: restricted issue comment notifies only level members, level change retracts and tombstones; customer connection never gets internal rows or ids (R13), customer cannot read presence; guests only `shared_user_ids`; admin cannot read another user's notifications; injection: `q`, `types`, `channels` fuzz; push endpoint SSRF guard (`endpoint` host must be https and not private IP; allow-list of known push services configurable); VAPID private key never logged; email body escape.
- **Performance**: list p95 < 80 ms @ 20k rows/user; counts O(1); fanout 5000 recipients < 20 s; 500 push connections (SSE or WS): propagation p95 < 1 s, DB probe load < 800 qps; 500 pollers at 4 s: list propagation p95 < 5 s, poll p95 < 60 ms, `204` costs one PK probe; delta packet for 500 changed issues p95 < 300 ms; bootstrap issues page (1000) p95 < 250 ms, full bootstrap of 50k issues < 10 s over 4 parallel sections; mark-all-read of 10k rows < 1 s.
- **Accessibility**: axe on inbox, bell, prefs; keyboard-only run of every shortcut; screen reader announcement test for new items; reduced-motion.
- **i18n**: pseudo-locale for all keys; ICU plurals (ru, ar), RTL layout; recipient-language rendering for email/push.
- **Migration**: up/down with 1M notification rows (surfaced_at backfill = created_at in batches), partition compatibility.
- **Strict data rules (Nov 20)**: unit and contract tests of U42-U44 (HKDF known-answer vectors, epoch and salt lifecycle, RESTRICTIVE RLS, rate limits per user, device and IP, no secret in logs or events, `Cache-Control: no-store`, revoke consumers for sign-out, session revoke, member removal, ban, disable, workspace delete; disable-before-setting transaction under a simulated crash; entitlement loss keeps the policy on; overlay never loosens). The client half (fake-indexeddb with WebCrypto, key loss, rotation, wrong key, offline relaunch, 50k performance) is `browser-database.md` section 19 and units F26-U48..U51.
- **Specific scenarios**: (1) comment with mention + subscribed user -> one `mention` row with `also:[reply]`; (2) 40 comments in 2 min by a rule -> storm guard; (3) comment deleted before consumer runs -> no row; (4) user with email read-before-send in grace -> `skipped_read`; (5) SLA breach during quiet hours -> sent immediately; (6) client offline 40 days -> 410 -> bootstrap; (7) user removed from team -> next delta has `access_revoked` tombstones for that team's issues (via `resync_types`); (8) Slack unlinked -> `skipped_not_linked`.

---

## 12. Observability

- **Log fields** (structured): `ws`, `user`, `notif_id`, `type`, `source_event_id`, `chain_id`, `channel`, `delivery_id`, `status`, `attempt`, `conn_id`, `sync_id_from/to`, `provider_ref`. Never log endpoint/keys/body text.
- **Metrics**: `notify_fanout_latency_ms` (event commit -> row), `notify_rows_created{type}`, `notify_suppressed{reason}`, `notify_delivery{channel,status}`, `notify_send_latency_ms{channel}`, `notify_queue_age_s{queue}`, `push_failures{code}`, `inbox_counter_drift` (reconcile), `sse_connections`, `sse_propagation_ms` (commit to write, via `created_at`), `sse_resync_total`, `sse_reconnects`, `poll_requests`, `sync_delta_ms`, `sync_delta_entities`, `sync_410_total`, `sync_tombstones{reason}`, `bootstrap_ms{section}`, `presence_upserts`.
- **Traces**: span `fanout.handle` (children: resolve, authz, apply), `dispatch.send{channel}`, `stream.session`, `sync.delta`, `sync.hydrate{type}`; propagate `trace_id` from outbox envelope.
- **Alarms**: fanout queue age > 60 s (5 min); `RealtimeFallbackRate` (circuit-open events / active clients > 10 % for 10 min = socket blocked or `stream` unhealthy); `RealtimeConnectionsNearCap` (> 85 % of the plan workspace cap); `PollIntervalServed` p95 > 20 s for 10 min (load shedding active); `PropagationMs` p95 above the mode target (F15 table) for 10 min; DLQ depth > 0; `sse_propagation_ms` p95 > 1500 for 10 min; `sync_delta_ms` p95 > 800; email `failed` ratio > 5%; push `410` ratio > 20% (stale subs); counter drift > 0.1%; stream Lambda concurrency > 80% of reserved; `tick-*` job lag > 3 intervals.
- **Dashboards**: "Notifications" (volumes by type/channel, latency, suppression reasons), "Realtime" (connections, propagation, resyncs, poll fallback share), "Sync" (delta sizes, 410s, bootstrap times). Admin diagnostics page: last 100 deliveries per user (admin with `notification.override.user`, no bodies).

---

## 13. Rollout

- **Flags/settings**: `realtime.mode` (`hybrid` default | `poll` | `push`; scopes instance/workspace/team, 8.6a, U33-U34; replaces `rt.mode`), `realtime.poll_interval_s`, `realtime.push_channels`, `realtime.fallback_to_poll`, `realtime.max_connections_per_user`, `realtime.instance_push_enabled` (kill switch for all push transports, WS and SSE, replaces `rt.push_enabled`: sockets closed `4503`, clients fall back to poll within 30 s; does not affect collab), deployment flag `features.push` (`off` default | `ws` | `sse`, F27 6.11, not a registry key), `rt.sse_enabled` (SSE only: `GET /v1/events` 503 + `Retry-After`), `notify.push_enabled`, `notify.chat_enabled`, `notify.digest_enabled`, `sync.delta_enabled` (server returns `resync_types=*` / client uses refetch when off, F26 flag). Entitlements: `chat_integrations` for Slack/Teams cells; no plan gate for inbox, email, push, digests.
- **Migration order**: 06 base tables -> F17-U01 (R1-R10) -> backfill `surfaced_at` (batch 50k by partition) -> deploy consumer in dark mode (writes rows, dispatch disabled) -> enable dispatch for internal workspace -> enable for all. Stream Lambda deployed with reserved concurrency from the plan; CloudFront behaviour `/v1/events` with `ResponseStreaming` and idle timeout 60 s with pings every 15 s.
- **VAPID**: key pair generated on instance install (`dq admin push-keys rotate`); rotation keeps old key as `previous` for 30 days (subscriptions re-register on next app open); `sub` contact configurable.
- **Backfills**: none for history (notifications start at deploy); counters initialised by reconcile job.
- **Docs to update**: `ui/inbox.md` (retention 60 d, reminder, push), `12-api-conventions.md` section 10 (sync packet + stream wire), `data-model/06` (requests R1-R10), `ui/preferences.md`, admin guide "Notifications", runbook for stuck queues and rotating VAPID.

---

## 14. DECISIONS-NEEDED

| ID | Question | Options | Default used | Impact if wrong |
|---|---|---|---|---|
| D-F17-1 | Wake-up source / realtime model | (a) poll `workspace_sync` every 750 ms per connection; (b) SNS/Redis fan-in; (c) API Gateway WebSocket; hybrid push+poll | **ANSWERED Nov 17: hybrid** (push for open issue, inbox, active comment thread; everything else polls within seconds). Push transport: WebSocket on Lambda (default, F27 6.7, U32; spike S-RT), SSE `stream` Lambda alternative and always in container mode ((a) + LISTEN/NOTIFY) | WS fan-out latency/cost unproven until the spike; fallback SSE is ~$210/mo at 200 users (UNVERIFIED, no derivation; S13 and the stream cost spike not run; reviewer arithmetic gives about 10 times this) |
| D-F17-2 | Email grace before sending | none / 120 s read-check / 10 min | 120 s with read-check, mandatory bypass | more or fewer emails for active users; setting `notify.email_grace_seconds` tunes |
| D-F17-3 | Does `sla_breach` bypass quiet hours | yes / no | **ANSWERED (batch 7): yes; admin can change per workspace** | none |
| D-F17-4 | One notification per source event per user vs one per type | merge (`also`) / separate rows | merge | UI shows one row where users may expect two; data kept in `also` |
| D-F17-5 | Read-retention days | 60 (06 binding) / 90 (inbox.md and catalogue key note) | 60, setting `retention.notification_days`; one retention table in RULE-30 (R3B-R1) | small, tunable |
| D-F17-6 | Delta packet carries entity `data` (ADR-012) vs ids only | data (visible fields) / ids + client refetch | data, with ids-only fallback via `types` allow-list per provider | payload size; provider can opt out |
| D-F17-7 | Tombstone for lost access when the client never held the entity | emit / suppress | suppress `out_of_scope` (no leak) and emit `access_revoked` only for coarse-visible rows or via `resync_types` on Authz change | extra bootstrap after permission changes |
| D-F17-8 | Push for customers | enable / email-only | email-only at launch; push cells hidden for customer members | customers may want portal push in Phase 3 |
| D-F17-9 | Where device keys come from and who owns the endpoint (D-BDB-8, Nov 20) | F17 `POST /v1/sync/storage-key` (derived from the workspace data key, HKDF, one table) / F19 next to API keys / F01 next to sessions | **F17**: it sits on the sync start-up path and the policy delivery path; F01 only signals revokes; F19 is about integration credentials. Owner confirmation of the endpoint name not needed (no external contract). | moving it later changes one handler and the route |

---

## 15. Definition of done

- [ ] Migration requests R1-R12 merged by 06; seeds present; down migrations tested.
- [ ] Fanout creates exactly-once rows for every mapping in 4.2 with RULE-1..12 tests green; S1 retraction verified.
- [ ] Prefs matrix with locks/overrides works through API and UI; `pref_locked`, `expected_version` paths tested.
- [ ] Email (F16), Slack/Teams (F20), web push deliver with grace, quiet hours, digest and rate limits; every outcome recorded in `notification_deliveries` and `notification.dispatched`.
- [ ] Inbox UI covers list, preview, group, filters, all shortcuts, snooze, reminders, bell, customer centre, offline queue; a11y and i18n suites green.
- [ ] **First release:** poll and `/v1/sync` verified; `stream` Lambda in container mode only; no socket opens by default. **Push addendum (slice after first release):** `stream` Lambda streams over Floci with resume, coalescing, 14-min recycle, limits; hybrid verified (push set only, poll for the rest, `subscribed` frame); push propagation p95 < 1 s, poll propagation p95 < 5 s.
- [ ] `/v1/sync` and `/v1/sync/bootstrap` serve F26 with visibility filtering, tombstones, `sync_expired`; leak tests (S1, customer, guest, team change) pass.
- [ ] Contract tests pass against `contract/notifications-realtime.yaml`; performance numbers in section 11 met.
- [ ] Effective-mode ruling (Nov 19): default deployment (`features.push=off`) resolves every scope to `poll` with reason `push_disabled_instance`, `GET /v1/me/realtime-config` shows requested and effective mode, and nothing opens a socket; with `features.push=ws` the requested `hybrid` takes effect without a migration; collab on/off does not change either result.
- [ ] Metrics, alarms, dashboards deployed; kill switches verified; docs updated.
- [ ] `catalogs/addenda/F17-events.md` and `F17-permissions.md` in place and consistent with this doc.

### Batch 27 notes (Nov 24 2026)
- **Pulse** (observed: a feed of project and initiative updates plus a summary digest with a workspace default schedule and a personal override that may be "never"): units F17-U46 and F17-U47 (`after`), settings `pulse.enabled`, `pulse.default_schedule`, preference `pulse.schedule`; proposal awaiting owner.
- **Admin Notifications page**, unit F17-U48 (counted, slice b). The spec file `ui/admin-notifications.md` does not exist yet (Missing specification, Stage 1 review Dec 4 2026); interim text: `ui/admin.md` section 4.
- Initiative updates and project updates share one update model (`data-model/04` 5.14); notification type `initiative_update`.
