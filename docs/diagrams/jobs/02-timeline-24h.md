# 02 What runs when: 24 hours (UTC)

Bars marked "proposal" are slots assigned by this doc (see main doc 6.1). Continuous ticks are drawn as a full-day bar.

```mermaid
gantt
  title Draqen jobs in 24 hours UTC
  dateFormat HH:mm
  axisFormat %H:%M
  section Every minute
  tick-1m group outbox sla rules snooze expiry webhooks health imap :done, m1, 00:00, 24h
  minute sweeps kb stats template fold presence rooms :done, m2, 00:00, 24h
  section Every 5 to 15 minutes
  tick-5m reports views sync integrations synthetic :active, f1, 00:00, 24h
  tick-10m idempotency purge chain visits :active, f2, 00:00, 24h
  tick-15m digest audience sweep :active, f3, 00:00, 24h
  section Hourly at minute 00
  tick-1h cycles daily driver audit anchor :crit, h1, 00:00, 24h
  section Nightly batch
  tick-retention partitions retention change log :crit, n1, 02:00, 30m
  planning auto health workspace tz :n2, 02:00, 60m
  sla reconcile workspace tz :n3, 02:30, 30m
  tick-daily-0330 usage rollover storage recompute purge trash :crit, n4, 03:30, 30m
  instance wide daily kinds proposal :n5, 03:45, 40m
  customer demand reconcile :n6, 04:00, 30m
  customer counters reconcile :n7, 04:30, 30m
  RDS backup window :done, n8, 04:30, 60m
  weekly thin text versions Sunday :n9, 04:00, 20m
  section Local time
  digests and guest warnings 08:00 per tz :l1, 08:00, 30m
  project snapshots local midnight :l2, 00:00, 30m
```

| Slot (UTC) | Jobs |
|---|---|
| 00:00 to 24:00 every minute | `tick-outbox`, `tick-sla`, `tick-rule-delays`, `tick-rule-schedules`, `tick-snooze`, `tick-expiry`, `tick-webhook-retries`, `tick-health`, IMAP poll, `tick-jobs` |
| every 5 min | `tick-reports`, `tick-views`, `tick-sync`, integration health, `tick-synthetic` |
| every 10 min | `system.idempotency_purge`, `rules.purge_chain_visits` |
| every 15 min | `tick-digest`, `chat.audience_sweep` |
| :00 hourly | `tick-cycles`, `system.daily`, `system.audit_anchor` |
| 02:00 | `system.partitions`, `system.retention`, `system.change_log_purge`, `notifications.purge` |
| 03:30 | `usage.rollover`, `usage.storage_recompute`, `notifications.reconcile_counters`, `issues.reconcile_rollups`, `license.verify`, `issues.purge_trash`, `issues.expire_drafts` |
| 04:00 | `customer.demand_reconcile`; Sundays `issues.thin_text_versions` |
| 04:30 | `customer.counters_reconcile` (overlaps RDS backup window) |
