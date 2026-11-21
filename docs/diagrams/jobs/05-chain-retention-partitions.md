# 05 Chain: retention purge and partition management

```mermaid
flowchart TD
  T[tick-retention 02:00 UTC] --> P[system.partitions]
  T --> R[system.retention]
  T --> C[system.change_log_purge]
  P --> PR[(partition_registry)]
  PR -->|create 3 months or 7 days ahead| NEW[new partitions]
  PR -->|drop expired never with unrelayed rows| DROP[dropped partitions]
  DROP --> EV1[system.partition_maintained]
  R --> LH{legal hold}
  LH -->|yes| FAIL[purge_runs failed legal_hold]
  LH -->|no| POL[retention_policies per target]
  POL --> NP[notifications.purge]
  POL --> TR[issues.purge_trash and planning.purge_trash]
  POL --> RL[rule runs webhook deliveries sync log purge]
  TR --> IP[issue.purged]
  IP --> IX[index.upsert delete and embeddings.delete]
  NP --> DONE[retention.purge_completed]
  RL --> DONE
  IX --> DONE
  DONE --> PRN[(purge_runs 2 years)]
```
