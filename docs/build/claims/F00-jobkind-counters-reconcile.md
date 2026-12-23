# Claim F00-jobkind-counters-reconcile

- Unit: platform job_kinds seed fix (uncounted follow-up): add job kind `customer.counters_reconcile` to the `job_kinds` seed by a forward platform migration (the applied seed stays immutable). Routed from lane D (QD-5), Michael's call derived from B93.
- Lane: A
- Session: Britani
- Date: 2026-12-23
- Branch: lane-A/jobkind-counters-reconcile
- Status: merged
- Counted: no (uncounted)
- Note: the other four seeded customer kinds (`customer.domain_verify`, `customer.counters_refresh`, `customer.arr_rebase`, `customer.import_apply`) keep their queue names: they match `jobs-and-schedulers.md` (jobs-maintenance, jobs-maintenance, jobs-bulk, jobs-bulk). The F14 addendum (`docs/catalogs/addenda/F14-events.md`) names `dq-jobs-default` and `dq-jobs-bulk`, which are not among the seven job queues; the addendum is the side that changes (lane D). Slot for the new kind: 04:15 UTC (06b), queue `jobs-bulk`, nightly, class B. No schedule row here (F27-I36).
- PR: api #252 (merge `0168fce2`)
