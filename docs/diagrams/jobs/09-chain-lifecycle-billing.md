# 09 Chain: trial and ban lifecycle, seat snapshots, billing

```mermaid
flowchart TD
  SD[system.daily hourly driver] --> LT[licence.lifecycle_tick]
  LT --> TR[trial]
  TR --> GR[grace]
  GR --> BN[banned]
  BN --> EN[authorizer deny and jobs deferred]
  BN --> AL[instance_alerts and system_notice to instance admins]
  EX[licence.exception_expiry hourly] --> BN
  TA[trial_abuse.scan on event and nightly] --> AL
  MEM[member events] --> SC[seat.changed]
  SC --> SQ[billing.sync_seat_quantity]
  SD --> SS[billing.seat_snapshot daily]
  SS --> UC[(usage_counters seats gauges)]
  UC --> UL[usage.limit_warning and limit_reached]
  UL --> PL[rules.pause_for_limit]
  MS[month start] --> PT[billing.proration_trueup]
  MS --> UR[usage.rollover]
  UR --> CLR[rules.clear_limit_pause]
  PW[provider webhook] --> SY[billing.sync_subscription and invoice_sync]
  SD --> RC[billing.reconcile]
```
