# 01 Runtime topology

```mermaid
flowchart LR
  API[api Lambda] -->|business tx| DB[(Postgres)]
  DB --> OB[outbox rows]
  OB -->|post-commit kick and tick-outbox| RELAY[relay]
  RELAY --> EQ[16 event queues]
  EQ --> WE[worker-events Lambda]
  API -->|jobs.Enqueue in tx| JT[jobs table]
  JT -->|publish and tick-jobs republish| JQ[7 job queues]
  JQ --> WJ[worker-jobs Lambda]
  EB[EventBridge Scheduler 8 schedules] --> SCH[scheduler Lambda]
  SCH -->|claim due rows| DB
  SCH -->|enqueue| JQ
  SCH -->|emit timer events| OB
  SES[SES inbound] --> EMAILIN[email-in Lambda]
  EMAILIN --> API
  WE --> DB
  WJ --> DB
  EQ -.->|maxReceive| DLQ[22 DLQs plus scheduler DLQ]
  JQ -.->|maxReceive| DLQ
  DLQ --> ALARM[AnyDlqNonEmpty alarm]
```
