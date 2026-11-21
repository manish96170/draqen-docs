# A07 Data flow: write path

From HTTP request to committed state, outbox relay and consumers. Source: `catalogs/events.md` section 1, ADR-004, F00 8.2-8.3 and 8.9, F17.

Rule: **one Postgres transaction does the business change, allocates `sync_id`, writes the history row, the `outbox` rows and the `change_log` rows. Nothing outside the database is touched inside it.** If it rolls back, no event exists. If it commits, the event is guaranteed to be relayed.

## 1. Request to commit

```mermaid
sequenceDiagram
  autonumber
  participant UI as Client (mutation queue)
  participant R as Router and middleware
  participant H as Handler (service)
  participant TX as db.WithTx
  participant PG as Postgres
  participant RL as Relay (in-process kick)
  UI->>R: PATCH /v1/issues/DQ-123 + Idempotency-Key + expected_version
  R->>R: authenticate, tenancy, account gate, rate limit, entitlement
  R->>R: idempotency.Begin (replay stored response if key seen)
  R->>H: validated request
  H->>TX: WithTx(fn)
  TX->>PG: BEGIN
  TX->>PG: SELECT app.set_context(ws, user, member_type, actor_type)
  H->>PG: authz.Can + load row with visibility fragment
  H->>H: gates in transaction (workflow_gates, required fields, issue cap)
  alt gate fails
    H-->>TX: error gate_failed
    TX->>PG: ROLLBACK
    TX-->>UI: 422 gate_failed (nothing emitted)
  else ok
    H->>PG: UPDATE issues SET ..., version = version + 1 WHERE version = expected
    H->>PG: UPDATE workspace_sync SET last_sync_id = last_sync_id + 1 RETURNING
    H->>PG: INSERT issue_events (fine grained history)
    H->>PG: INSERT audit_log if event marked AU (hash chain)
    H->>PG: INSERT outbox rows (envelope, seq 0..n)
    H->>PG: INSERT change_log (one row per changed entity)
    TX->>PG: COMMIT
    TX->>RL: OnCommit hook: kick relay (best effort)
    H-->>UI: 200 {success, entity, lastSyncId}
  end
  R->>R: idempotency.Complete, settle limiter, flush usage
```

## 2. The three writes in one transaction

```mermaid
flowchart LR
  subgraph tx["One transaction (RLS context set)"]
    biz["Business change<br/>rows + version bump"]
    sid["Allocate sync_id<br/>workspace_sync.last_sync_id + 1<br/>row lock until commit"]
    hist["History row<br/>issue_events, audit_log,<br/>rule_runs, webhook_deliveries ..."]
    ob["outbox rows<br/>one per event, full envelope"]
    cl["change_log rows<br/>one per changed entity<br/>action create update remove"]
  end
  biz --> sid
  sid --> hist
  sid --> ob
  sid --> cl
  tx --> commit["COMMIT"]
```

Granularity: fine-grained events (`issue.status_changed`, `issue.assignee_added`) feed notifications, rules, SLA and analytics. One rollup event per entity per transaction (`issue.updated`, with snapshot, `changed[]`, `updated_from`) feeds webhooks, realtime, sync connectors and indexers. Bulk paths (importer, batch update of 250) allocate one `sync_id` per chunk.

## 3. Outbox relay and queue adapters

```mermaid
flowchart TB
  commit["API tx commit"] -->|"kick, best effort"| relay
  tick["Scheduler tick-outbox every 1 min<br/>sweeps rows unrelayed over 5 s"] --> relay
  relay["Relay<br/>SELECT outbox WHERE relayed_at IS NULL<br/>ORDER BY workspace_id, sync_id, seq<br/>FOR UPDATE SKIP LOCKED LIMIT 100"]
  relay --> route["route(type) -> topics<br/>static table routes_gen.go from events.md section 4"]
  route --> pub["Queue.Publish(topic, envelope ref)"]
  pub --> mark["UPDATE outbox SET relayed_at = now()"]
  pub --> mode{"Queue adapter"}
  mode -->|"AWS serverless"| sqs["SQS standard queues<br/>FIFO only events-audit-siem.fifo"]
  mode -->|"container / on-prem"| jobs["Postgres jobs table<br/>SKIP LOCKED, 200 ms idle back-off"]
  mode -->|"GCP serverless"| ct["Cloud Tasks or Pub/Sub"]
  sqs --> we["worker-events Lambda<br/>batch 10, partial batch failure"]
  jobs --> wc["cmd/worker --role=events"]
  we -->|"5 receives"| dlq["DLQ<br/>system.dlq_message_received"]
  purge["retention timer<br/>drop outbox partition 7 d after relayed_at"] -.-> mark
```

Delivery is **at-least-once**: a crash after publish and before `relayed_at` publishes the row again, so every consumer is idempotent. Envelopes above 200 KB travel by reference (`outbox.id`, `payload_ref` in S3).

## 4. Consumers

```mermaid
flowchart LR
  outbox[("outbox")]
  changelog[("change_log")]

  outbox --> q1["events-webhooks"] --> c1["webhooks<br/>sign, POST, retry<br/>webhook_deliveries"]
  outbox --> q2["events-notifications"] --> c2["notify.Fanout<br/>prefs, locks, quiet hours<br/>notifications"]
  c2 --> q2b["notify-email / slack / teams / push"] --> c2b["channel dispatchers"]
  outbox --> q3["events-rules"] --> c3["rules.Evaluate<br/>loop guard, rule_runs"]
  outbox --> q4["events-sla"] --> c4["sla recompute<br/>issue_sla"]
  outbox --> q5["events-index"] --> c5["index.Upsert<br/>tsvector, trigram, embeddings"]
  outbox --> q6["events-rollups"] --> c6["rollups.Recompute<br/>progress, cycle_snapshots"]
  outbox --> q7["events-analytics"] --> c7["analytics sink"]
  outbox --> q8["events-sync"] --> c8["Linear / Jira connectors"]
  outbox --> q9["events-views / publish / config"] --> c9["view-matcher, public-site,<br/>cache-invalidator"]
  changelog --> rt["realtime<br/>SSE or WebSocket frames,<br/>GET /v1/events/poll, GET /v1/sync"]
  c3 -->|"actions run as new transactions"| outbox
```

`audit` is not a queue consumer: AU events write `audit_log` inside the transaction. `realtime` reads `change_log` directly (ordered by `sync_id`), not a queue.

## 5. Loop guard and chained writes

```mermaid
flowchart TB
  root["Root event<br/>human, API key, email, git, chat,<br/>webhook in, importer, timer<br/>chain_id new, depth 0"] --> rules
  rules["rules consumer"] --> chk{"depth below max_depth (5)?<br/>rule not in chain_rules?<br/>origin not same rule?<br/>no revisit of same entity + fields?"}
  chk -->|"no"| skip["rule_runs.skipped with reason"]
  chk -->|"yes"| act["Run actions in new tx<br/>Idempotency-Key = run_id:step_index<br/>re-reads current state under lock"]
  act --> child["Child events<br/>same chain_id, depth + 1,<br/>chain_rules + rule_id, origin.type rule"]
  child --> rules
  note1["Never trigger on rule_run.*, notification.*,<br/>webhook_delivery.*, email_message.*"] -.-> rules
  sync1["Sync connector drops events with<br/>origin = this connector (no echo)"] -.-> child
```

## 6. Idempotency summary

| Consumer | Key | Ordering |
|---|---|---|
| webhooks | `uuidv5(webhook_id, event_id)`, unique `(webhook_id, event_id)` | best effort per entity, receivers dedupe by delivery id |
| notifications | unique `(user_id, type, source_event_id)` | per user only for retraction |
| rules | unique `(rule_id, trigger_event_id)` | serial per issue (group key issue id) |
| sla | state based recompute guarded by `issue_sla.version` | none |
| index | upsert by entity and `version` | none, debounced 2 s |
| realtime | client dedupes by `sync_id` | total per workspace |
| siem | audit row id | FIFO group = `workspace_id` |

## Legend

| Item | Meaning |
|---|---|
| `outbox` | Transactional event queue table, relayed asynchronously |
| `change_log` | Compact per-entity invalidation records, 30 day retention |
| `sync_id` | Per-workspace monotonic commit order |
| DLQ | Dead-letter queue after 5 receives (3 for rules, publish) |
| Ephemeral channels | Presence, typing, collab updates, import progress touch no `sync_id` and no outbox |
