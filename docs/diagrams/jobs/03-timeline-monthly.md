# 03 Monthly and long-cycle timeline

```mermaid
gantt
  title Draqen monthly cycle (example month)
  dateFormat YYYY-MM-DD
  axisFormat %d
  section Billing and usage
  billing proration trueup and usage rollover day 1 :crit, b1, 2026-12-01, 1d
  daily seat snapshot and billing reconcile :active, b2, 2026-12-01, 31d
  section Weekly
  thin text versions Sunday 1 :w1, 2026-12-06, 1d
  thin text versions Sunday 2 :w2, 2026-12-13, 1d
  thin text versions Sunday 3 :w3, 2026-12-20, 1d
  thin text versions Sunday 4 :w4, 2026-12-27, 1d
  section Retention windows
  partition create ahead and expired drop every night :active, r1, 2026-12-01, 31d
  trash purge 30 day window rolling :r2, 2026-12-01, 31d
  section Longer cycles
  signing key rotation every 90 days :milestone, k1, 2026-12-15, 0d
  restore drill quarterly :milestone, q1, 2026-12-20, 0d
  workspace purge 30 days after request :r3, 2026-12-05, 30d
```

| Cycle | Jobs |
|---|---|
| Day 1 | `billing.proration_trueup`, `usage.rollover` (period roll-over), `usage.limit_cleared` events, `rules.clear_limit_pause` |
| Weekly (Sunday 04:00) | `issues.thin_text_versions` |
| 30 days | trash purge (`issues.purge_trash`, `planning.purge_trash`, `customer.purge`), `identity.purge_workspace`, partitions older than 60 days dropped for `change_log` |
| 90 days | `auth.rotate_signing_keys`, origin-verify rotation, `rule_runs` and `mcp_usage_log` partition drop |
| Quarterly | restore drill |
| 24 months | trial abuse identifiers, `usage_counters` 25 months |
