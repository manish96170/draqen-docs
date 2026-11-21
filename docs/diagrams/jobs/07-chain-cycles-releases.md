# 07 Chain: cycle auto-create and release jobs

```mermaid
flowchart TD
  H[tick-cycles hourly] --> CT[planning.cycles_tick per team advisory lock]
  CT --> CC[cycle.created and cycle.started]
  CT --> CD[cycle.cooldown_started]
  CT --> CX[cycle.completed with undo_until 24 h]
  CX -->|more than 200 unfinished| RO[planning.cycle_rollover on jobs-bulk]
  RO --> ICC[issue.cycle_changed events]
  ICC --> RQ[events-rollups]
  D[tick-daily local midnight] --> SN[planning.snapshot_nightly]
  SN --> SE[cycle.snapshot_taken]
  PURGE[planning.completion_items_purge daily] --> CI[(cycle_completion_items 30 d)]
  REL[release complete or move] -->|more than 100 unresolved| RM[planning.release_move]
  RM --> RIM[release.issues_moved]
  PUB[release notes published] --> PRE[kb.prerender events-publish]
  PUB --> RA[planning.release_announce]
  RA --> CH[notify-slack notify-teams notify-email]
```
