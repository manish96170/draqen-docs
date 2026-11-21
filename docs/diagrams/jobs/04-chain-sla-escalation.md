# 04 Chain: SLA tick to escalation, notification, email

```mermaid
sequenceDiagram
  participant EB as EventBridge 1 min
  participant SCH as scheduler tick-sla
  participant DB as Postgres
  participant Q as events-sla
  participant WE as worker-events
  participant OB as outbox relay
  participant R as events-rules
  participant N as events-notifications
  participant M as notify-email
  EB->>SCH: tick-sla due
  SCH->>DB: claim_due_sla 500 rows up to 20 batches
  SCH->>Q: sla.check with DelaySeconds
  Q->>WE: batch of 10
  WE->>DB: lock timer, compute step, set next_check_at
  WE->>DB: outbox issue_sla.at_risk breached
  DB->>OB: relay publishes topics
  OB->>R: rules.evaluate escalation rule
  OB->>N: notifications.fanout sla_warning sla_breach
  N->>DB: notifications and deliveries
  N->>M: notification.created email
  M->>M: email.send via SES
  OB->>OB: webhooks and analytics topics
```
