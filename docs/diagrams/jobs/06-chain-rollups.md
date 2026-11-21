# 06 Chain: rollup refresh

```mermaid
flowchart LR
  EVT[issue and cycle events] --> OB[outbox relay]
  OB --> RQ[events-rollups]
  OB --> AQ[events-analytics]
  RQ --> RC[rollups.Recompute counters]
  AQ --> DIRTY[analytics.Append marks dirty keys in analytics_watermarks]
  DIRTY --> AR[analytics.rollup at most 1 per 60 s per workspace]
  AR --> RT[(rollup tables)]
  H[hourly planning.reconcile] --> RT
  N[nightly issues.reconcile_rollups] --> RT
  M[admin analytics.rebuild] --> AR
  SECEV[security_level events] --> CACHE[analytics.purge_cache]
```
