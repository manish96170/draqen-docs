# 08 Chain: digests, scheduled exports and reports

```mermaid
flowchart TD
  FAN[notifications.fanout marks deliveries digested] --> TD[tick-digest 15 min]
  TD --> DG[notifications.digest builds window]
  DG --> NE[notify-email]
  NE --> ES[email.send]
  ES --> DS[notification.digest_sent]
  VS[views.digest daily weekly] --> VN[view.new_match notification]
  TR[tick-reports 5 min] --> ST[export.schedule_tick]
  TR --> DR[claim dashboard_schedules]
  ST --> EB[export.build on jobs-export]
  DR --> RP[dashboard.report on jobs-reports container renderer]
  EB --> S3[(S3 file)]
  RP --> S3
  S3 --> DEL[email or Slack or Teams to allow-listed recipients]
  DEL --> EV[export_job.completed and report_run.completed]
  S3 --> EXP[export.expire_files via tick-expiry 7 d]
```
