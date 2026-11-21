# 11 Operations: observe, alarm, kill switch

```mermaid
flowchart LR
  subgraph Signals
    M1[EMF metrics JobsRunning JobDurationS QueueHandlerFailures TickHeartbeat OutboxLagSeconds]
    M2[SQS age and DLQ depth]
    M3[system.dlq_message_received]
    M4[job.failed events]
  end
  subgraph Alarms
    A1[AnyDlqNonEmpty crit]
    A2[QueueAgeHigh warn]
    A3[SchedulerHeartbeatMissing crit]
    A4[OutboxLagCrit crit]
    A5[proposed JobFailureRate and DailyJobMissed]
  end
  subgraph Admin
    P1[Instance Health page existing]
    P2[proposed Jobs page queues ticks kinds runs]
    P3[Settings Data import export pages existing]
  end
  subgraph Controls
    K1[feature flags and settings kill switches]
    K2[outbox_relay_state paused]
    K3[SSM maintenance flag]
    K4[proposed jobs.queue paused and jobs.kind enabled]
  end
  M1 --> A3
  M1 --> A4
  M2 --> A1
  M2 --> A2
  M3 --> A1
  M1 --> A5
  A1 --> SNS[SNS dq-stage-alarms]
  A2 --> SNS
  A3 --> SNS
  A4 --> SNS
  A5 --> SNS
  M4 --> P3
  M1 --> P1
  P2 -->|run now retry pause| K4
  SNS --> OPS[on call]
  OPS --> K1
  OPS --> K2
  OPS --> K3
  OPS --> P2
```
