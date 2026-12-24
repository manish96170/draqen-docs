# Decisions, Lane A: platform, infra, SDKs, billing

Scope: F00 platform kit (34.5 days), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52).
Remaining: ~228 session-days (Dec 9 2026 snapshot). Migration hours 00 to 03.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

- **Dec 24 (owner answer, 'privileged database path A is ok', D24-2, B96-PRIVPATH1):** one `SECURITY DEFINER` function per privileged operation: a no-login owner role, `EXECUTE` granted only to the worker role, `search_path` pinned, the workspace id checked inside the function, one reviewed definerlint allow-list row per function; each function needs its own migration and an independent security review. Not chosen: Option B (broad grants to the system role) and Option C (insert-only RLS policies on the tenant role) as the general pattern. Applies here to F25-U04 (Store and Crossings) and F25-U05 (SeatStore) Postgres adapters: ledger writes go through append-only definer functions, one migration and one security review each. Michael's reading (derived, not owner words): the pattern is the default for future privileged platform-job operations; Option C may still be used where an operation is strictly per-workspace and already runs under the tenant role (that is lane A's recommendation, not decided by the owner).


### Dec 24 2026: APPROVED, extra dimension table rows (QA-9, QA-11)
- **Approved by Michael (derived from B93), built in api PR #262 (F27-I10-dims2).** The rows recommended below are confirmed and added to the confirmed table of the Dec 17 entry; the six core metrics and the 13 existing rows are untouched, so M06 is untouched. The text below is the original proposal, kept as the record.
- **Original proposal (now approved, see above).** Nothing here was decided at the time, no code changes, the existing 13-row table and the confirmed six metrics are untouched. Derived from B93 and QA-9, read on api origin/main after api #256.
- **Problem:** `metricSpecs` (`internal/platform/obs/metric_dims.go`) has 13 rows. A metric outside the table is dimensionless: every dimension key it emits is dropped. Live code emits the metrics below with dimensions, so after api #256 they export one undimensioned series each. Every one of them is also at the default minimum level `Standard` (not listed in `metricDefaultLevel`), so none is on at `Minimal`.
- **The exporter is OFF** (no CloudWatch export in any environment), so nothing changes in production while this is open. Adopting a row later is an additive edit of `metricSpecs` plus a test; MaxSeries is data, not enforced.
- Units are as the emitter sends them (`Count` for `Count()`, `Milliseconds` for `Timing()`). The dimension value filter (`reDimValue`) only limits the character set to 128 characters, so boundedness below comes from the emitter, not the exporter.

| Metric (emitted name) | Unit | Emitter dimension keys | Value set and bound | MaxSeries | Recommendation |
|---|---|---|---|---|---|
| `http.requests` (router `mw_obs.go`) | Count | `operation`, `method`, `status` | operation = contract operation id (52 in `routes_gen.go`) or `unmatched`; method = request method as received (unbounded for an unmatched route); status = exact HTTP code, a few dozen at most, an assumption | about 40 with `status` only (about 2000 with `operation`, `status`, an estimate) | Add a row with `status` only. Drop `method` (implied by operation, client-controlled when unmatched). Per-operation detail already exists as `http_5xx_rate` and `http_p95_ms` (route, 12). Add `operation` only if Michael wants per-operation error counts, at about 2000 series |
| `http.request_duration` (same) | Milliseconds | `operation`, `method`, `status` | as above | 1 | Keep dimensionless: `http_p95_ms` (route, 12) already covers latency per route; per-status latency series add cost, not signal |
| `consumer_events_total` (`consumer_run.go`) | Count | `consumer`, `outcome` | consumer = registered consumer name (2 today: `billing.seats`, `customers.counters`; grows with modules; 24 is an assumed bound); outcome = closed list of 5: handled, duplicate, suppressed, withheld, failed | 24 x 5 = 120 | Add a row with `consumer`, `outcome`. Both bounded by code, not by input |
| `consumer_catchup_*_total` (11 names: needed, bootstrap_replayed, permanent, abandoned, unresolved, abandoned_rows, abandoned_overflow, recovered, abandoned_forgotten, poison, orphans_leaked, rejected) | Count | `queue`; `consumer_catchup_needed_total` also `reason` | queue = registered queue name (same set as `dlq_depth`, 12); reason = the single constant `gap` | 12 per name | Add one row shape (`queue`) for each name; drop `reason` (one value, no information). Alternative: keep dimensionless, they are alerts for rare events |
| `ratelimit.denied` (`ratelimit/admit.go`) | Count | `code`, `kind` | code = apperr code (rate_limited, service_unavailable, cost_exceeded: 3); kind = subject kind (ui, oauth_app, app_user, user, ip, workspace_aggregate: 6; empty for cost_exceeded) | 18 | Add a row with `code`, `kind`. Both are closed lists set by the engine, not by callers |
| `ratelimit.*` operational counters (usage_dropped, usage_flush_failed, flush_failed, batch_dropped, plan_read_failed, override_read_failed, override_invalid, store_failopen) | Count | none | none | 1 | Nothing to add: already dimensionless in the emitter. Listed so the table is complete. Note `ratelimit_store_errors` (in the 13) is a different name |
| `entitlement_denied` (`platform/entitlements/service.go`) | Count | `reason` | closed list of 7: unknown_key, epoch_error, source_error, revoked_during_load, kind_mismatch, denied, limit; no free text | 7 | Add a row with `reason` |
| `entitlement_unknown_key_total` (`internal/entitlements`, `MetricUnknownKey`) | Count | none | none | 1 | Nothing to add |
| `flag_evaluations` (`platform/flags/service.go`) | Count | `result` | `on` or `off` (one emitter, a two-value map) | 2 | Add a row with `result`. Do not add the flag key: it is workspace-configurable and unbounded |
| `usage_flush_failed`, `usage_flush_rows`, `usage_batch_expired`, `usage_limit_unreadable`, `usage_threshold_read_failed`, `usage_threshold_failed` (`platform/usage`) | Count | `area` | one constant: `usage` | 1 per name | Keep dimensionless: a one-value dimension carries no information. Drop `area` |
| `SyncAllocMs` (`events/seal.go`) | Milliseconds | `unit` | one constant: `events` | 1 | Keep dimensionless, drop `unit` (one value). Note the name is the only CamelCase metric name; renaming is a code change and out of scope here |
| `events_detached_failed_total` (`events/detached.go`, `FailedMetric`) | Count | `code` | closed list of 7: timeout, unknown_type, missing_ik, workspace, invalid, no_db, db; error text never reaches it | 7 | Add a row with `code` |
| Queue metrics: `queue_claimed_total`, `queue_lease_lost_total`, `queue_life_errors_total`, `queue_poison_total`, `queue_claim_errors_total`, `queue_reaped_total`, `queue_reap_errors_total`, `queue_byid_skipped_total`, `queue_byid_not_ready_total` (`platform/queue`) | Count | `queue` | registered queue name, same set as `dlq_depth` and `job_dead_total` (12); some sites pass the empty string when no queue is known | 12 per name | Add a row with `queue` for the names that carry a queue (claimed, lease_lost, poison, claim_errors, reaped). Keep `queue_reap_errors_total`, `queue_byid_skipped_total` and `queue_byid_not_ready_total` dimensionless (always empty queue). Empty value must stay a dropped dimension, not a series named empty |
| Relay and outbox counters (`relay_*_total`, `outbox_lag_alert_errors_total`) | Count | none | none | 1 | Nothing to add |

- **Recommendation summary:** add rows for `http.requests` (status), `consumer_events_total`, `consumer_catchup_*_total` (queue), `ratelimit.denied`, `entitlement_denied`, `flag_evaluations`, `events_detached_failed_total`, and the queue metrics that carry a queue. Keep `http.request_duration`, the usage metrics and `SyncAllocMs` dimensionless. Drop `method`, `reason` on catch-up and the constant `area` and `unit` keys.
- **Decision for Michael:** accept, change or reject each row. If accepted, the follow-up is one api PR that edits `metricSpecs` and its test (a code change, not part of this PR). If nothing is accepted, the metrics stay dimensionless, which is harmless while the exporter is off.
- **OWNER items:** none new. Whether any of these should be on at `Minimal` is a separate level question and is not proposed here.

### Dec 17 2026: OWNER-pending, proposed six core metrics, one dimension table, F27 12.3 vs F00 naming gap (api #208, F27-I10; M03, M06; B81-METRICSET1)
- **Michael's confirmation (Dec 17 2026, derived, not owner words), api #232:** (1) the six core metrics of the proposal below are confirmed: `outbox_lag_seconds`, `outbox_unrelayed`, `db_connect_errors`, `dlq_depth`, `rls_violation_total`, `migration_dirty`; (2) one minimum level per metric, no runtime per-metric setting and no "enable by setting" override; (3) the 13 built metrics stay; (4) the duplicate name `rate_limit_store_errors` / `ratelimit_store_errors` is one signal under two names and is kept as built until a later rename is decided. The dimension table stays a proposal until confirmed separately.
- **Owner-given (D17-5, "Option A"):** keep the 13 built metrics; the six core metrics are on by default at `minimal`, the other seven are available but off by default; one table records the dimensions of every metric. **Derived, not owner words:** everything below. **OWNER:** Michael confirms or changes the six and the table; nothing here is decided.
- **PROPOSAL (Britani, not a decision): the six.** "Core" means default-enabled at `minimal` (the flag built in the companion api PR, `metricDefaultLevel` in `internal/platform/obs/metrics_emf.go`). Rule used: a metric is core if it is an alarm signal that AWS built-in metrics at `minimal` cannot give (F27 12.1 keeps AWS built-in metrics at `minimal`), and it has a near-zero baseline so the alarm is cheap to read.

| # | Metric | Why core |
|---|---|---|
| 1 | `outbox_lag_seconds` | F27 12.3 `M` row (`OutboxLagSeconds`); F00 alarm at 300 s and 600 s |
| 2 | `outbox_unrelayed` | F27 12.3 `M` row (`OutboxUnrelayed`); pairs with 1 |
| 3 | `db_connect_errors` | F27 12.3 `M` row (`DbConnectErrors`); F00 alarm above 5/min |
| 4 | `dlq_depth` | F00 alarm above 0; no AWS built-in at `minimal` covers the app queues' dead-letter state per queue |
| 5 | `rls_violation_total` | F00 alarm on any; a tenancy breach signal that no built-in metric shows |
| 6 | `migration_dirty` | F00 alarm at 1; a deploy-safety signal, one value |

  The other seven stay off at `minimal` and are emitted from `standard`: `http_5xx_rate` and `http_p95_ms` (API Gateway and Lambda built-in metrics already give 5xx and latency at `minimal`), `job_dead_total` (overlaps `dlq_depth`), `rate_limit_store_errors` and `ratelimit_store_errors` (two spellings of one signal), `db_pool_in_use` (F27 12.3 lists `DbPoolInUse` at standard), `authz_cache_hit_ratio` (a tuning signal, not an alarm). Alternatives for Michael: swap 6 for `http_5xx_rate` if the 5xx alarm must not depend on API Gateway built-ins; swap 3 for `rate_limit_store_errors` if the limiter fail-closed alarm matters more. The six fit the "10 free custom metrics" budget with room for the AWS-built-in-free extras of 12.3.
- **PROPOSAL (Britani, not a decision): ONE dimension table (M03).** Replaces the single global `dimKeys` list for the 13 metrics. Unit is what `emf.go` writes today (`Count` for counts and ratios, `Milliseconds` for timings). Cardinality is the maximum number of series per metric. A dimension outside the row is dropped (id-like keys still go to EMF properties only, never to dimensions). The table is a proposal; the code keeps the global list until Michael confirms it (so no behaviour change in this step).

| Metric | Unit | Allowed dimensions | Cardinality bound | Default level |
|---|---|---|---|---|
| `outbox_lag_seconds` | Count (seconds, value) | none | 1 | minimal |
| `outbox_unrelayed` | Count | none | 1 | minimal |
| `db_connect_errors` | Count | `service` | at most 8 (function roles) | minimal |
| `dlq_depth` | Count | `queue` | at most 12 (queues of events.md) | minimal |
| `rls_violation_total` | Count | none | 1 | minimal |
| `migration_dirty` | Count (0 or 1) | none | 1 | minimal |
| `http_5xx_rate` | Count (ratio) | `route` (route group, not the full template) | at most 12 groups | standard |
| `http_p95_ms` | Milliseconds | `route` (route group) | at most 12 groups | standard |
| `job_dead_total` | Count | `queue` | at most 12 | standard |
| `rate_limit_store_errors` | Count | none | 1 | standard |
| `ratelimit_store_errors` | Count | none | 1 | standard |
| `db_pool_in_use` | Count | `service` | at most 8 | standard |
| `authz_cache_hit_ratio` | Count (ratio) | none | 1 | standard |
| `http.requests` | Count | `status` | about 40 | standard |
| `consumer_events_total` | Count | `consumer`, `outcome` | 24 x 5 = 120 | standard |
| `consumer_catchup_needed_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_bootstrap_replayed_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_permanent_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_abandoned_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_signal_dropped_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_unresolved_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_abandoned_rows_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_abandoned_overflow_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_recovered_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_abandoned_forgotten_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_poison_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_orphans_leaked_total` | Count | `queue` | 12 | standard |
| `consumer_catchup_rejected_total` | Count | `queue` | 12 | standard |
| `ratelimit.denied` | Count | `code`, `kind` | 18 | standard |
| `entitlement_denied` | Count | `reason` | 7 | standard |
| `flag_evaluations` | Count | `result` | 2 | standard |
| `events_detached_failed_total` | Count | `code` | 7 | standard |
| `queue_claimed_total` | Count | `queue` | 12 | standard |
| `queue_lease_lost_total` | Count | `queue` | 12 | standard |
| `queue_poison_total` | Count | `queue` | 12 | standard |
| `queue_claim_errors_total` | Count | `queue` | 12 | standard |
| `queue_reaped_total` | Count | `queue` | 12 | standard |

  Rows added Dec 24 2026 (QA-11, Michael's call, derived from B93; api PR #262): the metrics above the line "authz_cache_hit_ratio" are the 13 of Dec 17. `http.requests` drops `operation` and `method`; `consumer_catchup_needed_total` drops `reason`; `consumer_catchup_signal_dropped_total` is included because the code emits it with `queue`. An empty dimension value is dropped, not exported. Kept dimensionless: `http.request_duration`, `usage_*`, `SyncAllocMs`, relay and outbox counters, `queue_reap_errors_total`, `queue_byid_*`.

  Worst case 1 + 1 + 8 + 12 + 1 + 1 + 12 + 12 + 12 + 1 + 1 + 8 + 1 = 71 series; at `minimal` 24. Notes: (a) the bounds are assumptions to check against the real queue and service lists; (b) `http_5xx_rate` and `http_p95_ms` today receive `route` templates and `method` from the middleware callers (dimension value collapses ids to `{id}` but not to a group), so a route-group mapping is an open item; (c) `rate_limit_store_errors` and `ratelimit_store_errors` are the same signal under two names in the built map (F00 spells it `rate_limit_store_errors` in the metric list and `ratelimit_store_errors` in the alarm list); proposal: keep both as built, emit one, retire the other in a later PR after the owner agrees; (d) per-route dimension metrics stay a `full` feature (F27 12.1) and are not in this table.
- **DOC GAP (Britani, B81-METRICSET1): F27 12.3 vs F00 section 12 metric names. Nothing is renamed.** F27 12.3 uses PascalCase and marks seven rows `M`; F00 section 12 and the built map use snake_case. F27 12.1 says "6 core EMF metrics" while 12.3 marks seven. Case-only matches are kept apart from missing ones:

| F27 12.3 name (`M` rows) | F00 section 12 / built name | Match type | Recommendation (not a decision) |
|---|---|---|---|
| `OutboxLagSeconds` | `outbox_lag_seconds` | case only | keep snake_case as the code name; add a "code name" column to F27 12.3 |
| `OutboxUnrelayed` | `outbox_unrelayed` | case only | same |
| `DbConnectErrors` | `db_connect_errors` | case only | same |
| `FailoverState` | none | no counterpart | not built; mark "not built, F27 follow-up" in 12.3 or move to `S`; do not add to the 13 |
| `TickHeartbeat` | none | no counterpart | same |
| `AuditAnchorAgeSeconds` | none | no counterpart | same |
| `SyntheticOk` | none | no counterpart | same (needs the 12.8 probe first) |

  Related findings: (1) F27 12.3 lists `DbPoolInUse` at standard while F00 section 12 calls `db_pool_in_use` core; the proposal follows F27 (standard). (2) F00 lists `authz_cache_hit_ratio`, `http_5xx_rate`, `http_p95_ms`, `job_dead_total`, `dlq_depth`, `rls_violation_total`, `migration_dirty` with no F27 12.3 row; recommendation: add them to 12.3 with their level. (3) Recommendation for 12.1 versus 12.3: once the six are confirmed, change 12.3 so exactly six rows carry `M` (the four unbuilt `M` rows become `S` or "not built"). Docs under `features/` are changed only by Michael's docs sync; this entry is the record until then.

### Dec 15 2026: KB-1 eval gate ratchet (Michael's own call, not an owner decision)
- **MICHAEL (CEO), Dec 15 2026:** the KB-1 eval gate starts at hit@3 >= 0.8. It may only be raised (ratchet up) by a docs PR that shows the measured score. It is never lowered without an owner decision.

### Dec 14 2026: OWNER ANSWERED (Option A), contract guard of F27-I19 without live version probes
- **OWNER (answered Dec 14 2026, "Option A"; recorded as B60-I19 and D14-1):** accept the merged guard (api #205, merge `768150d4`: migration ledger plus `platform.app_releases.min_compatible_release`, as `up with allow_contract` already enforces) as a first version. The live probes of F27 9.3 (list live Lambda alias versions, query the container fleet's `/v1/version`) are the uncounted follow-up unit F27:I19-probes (lane A, Britani), gated behind the AWS spike (A1, B58-SPIKES). Claim: `docs/build/claims/F27-I19-probes.md`. Counts unchanged.

### Dec 13 2026: which tick carries the four 02:00 kinds (not an owner question)
- **LANE PROPOSAL (Britani, Dec 13 2026, not owner words):** F27-I36 seeds `system.partitions`, `system.retention`, `system.change_log_purge` and `notifications.purge` under the schedule `tick-daily-0200`, whose payload is `["tick-daily-0200"]` per the confirmed payload shape (the docs settle the cadence, daily 02:00 UTC, but not a per-kind slot, so no finer slot is invented). This supersedes the earlier open question that pointed at `tick-retention`: the schedule name stays `tick-daily-0200` as built in api #194 and #199. Michael can overrule in the F27-I36 review. No owner answer is needed.
- **Open, no owner answer needed yet:** unregistered ticks (`tick-10m`, `tick-daily-0330`, `tick-weekly`, `tick-daily`) are skipped via `testdata/ticks/feature_owned.json` until F27-I36 registers them.

### Dec 12 2026 owner decision: dotted names are job kinds, not ticks
- **DECIDED B59-TICK1 (owner, Dec 12 2026):** `system.daily`, `usage.rollover` and the other dotted names are JOB KINDS run by ticks (`tick-jobs`, `tick-1h`, `tick-daily-0330`), not schedulable ticks. The scheduler tick-name rule (`tickName` in `internal/platform/scheduler/sched.go`) must NOT accept dotted names. The eight AWS schedules stay; see B59-TICK1b below for the CDK `ticks` arrays and golden payload. Sources: `F27` Schedules table; `docs/jobs-and-schedulers.md` sections 4 and 5.
- **Britani, action:** the widening (regexp `^[a-z][a-z0-9_.-]{0,62}$`, "dotted tick names", merged with api #194, F27:I08) is reverted, and the dotted names are registered as job kinds dispatched by the right tick (for example `system.daily` by `tick-1h`, `usage.rollover` by `tick-daily-0330`; this mapping is derived from the docs, not owner words). No open api PR does this yet; it is a follow-up unit. Doc and test text that names dotted ticks is corrected in the same PR.
- **DECIDED B59-TICK1b (owner, Dec 12 2026, clarification of B59-TICK1):** api #194 also put dotted names into the CDK `ticks` arrays and the golden payload, so the revert unit F27:I08-fix must (1) restore the strict `tick-*` regexp in `internal/platform/scheduler/sched.go` and remove `dotted_names_test.go`; (2) change `lib/config/ticks.ts` and the golden payload so job kinds no longer travel in `ticks` (the eight AWS schedules stay; the earlier wording that CDK and golden are unchanged is superseded); (3) Britani proposes the payload shape and Michael confirms. Proposal, not owner words: option 2, the physical tick (`tick-jobs` or the named batch tick) resolves due job kinds from `job_schedules`, so no kind names travel in the payload; option 1 is a separate `kinds` field. Not allowed: a compatibility translator that leaves non-ticks in `ticks`, unless Michael approves.

### Dec 12 2026: tick payload shape confirmed (F27:I08-fix, B59-TICK1b step 3)
- **CONFIRMED by Michael (CEO), Dec 12 2026:** Britani's payload shape from api #199 (a lane proposal under B59-TICK1b, not a new owner decision). `ticks` holds only `tick-*` names; a schedule that would be empty lists its own name (`tick-daily-0330` sends `["tick-daily-0330"]`, `tick-10m` and `tick-weekly` likewise); `tick-1h` lists `["tick-cycles","tick-audit-anchor","tick-daily"]`; the physical tick resolves due job kinds from `job_schedules`. The separate `kinds` field is rejected. F27 section 6.4 and the F27:I08 acceptance row now say this.
- **Derived from the docs, not owner words:** `tick-daily` in the `tick-1h` list (events.md section 6 defines `tick-daily` as the hourly tick that dispatches `system.daily`).
- **OPEN QUESTION (lane A, Britani to settle with Michael):** which tick dispatches the four `tick-daily-0200` kinds `system.partitions`, `system.retention`, `system.change_log_purge`, `notifications.purge`. Docs finding: events.md section 6 has a tick `tick-retention` (daily 02:00 UTC, retention policies, partition create/drop) and jobs-and-schedulers sections 4 and 5 attribute those kinds to `tick-retention`; F27 6.4 lists `tick-retention` as the schedule's tick and the four kinds as its work. So the docs point to `tick-retention` (payload `["tick-retention"]`) rather than `tick-daily-0200`, but they never say it in one place, and the schedule name `tick-daily-0200` is not an events.md tick. Not put in the owner queue because the docs nearly settle it; confirm in the F27:I08-fix review.

### Dec 11 2026 sync 10: owner answers and implementations
- **DECIDED B58-PERM1 (owner "ok", Dec 11 2026):** implemented in api #186. The owner CONFIRMED both readings on Dec 11 2026 (B58-PERM1-CONFIRM): `submitReview` `any` over `[review.comment, review.approve]` and `listSlaOverrides` `[sla.report.read]` with `sla.override` as a scope filter.
- **DECIDED B58-CI3:** implemented by api #183 and ui #29; `CI_IMPACT_MODE=select` set on both repositories (Dec 11).
- **DECIDED B58-EMAIL1:** implemented in api #185. **OWNER:** approve the narrow role-switch allowlist entry `f16ResolverFile` / `providerResolverWindow`.
- **APPROVED-pending-access B58-SPIKES ("ok for spikes", Dec 11):** week of Dec 21; owner provides a dev AWS account and role and a Neon project.
- **RECOMMENDATION awaiting owner OK B58-SUPPORT-BP:** unchanged, no answer.
- **OWNER or lane F:** commit the `stories-vrt` baselines of ui #30.

### Dec 11 2026 owner answer: U108 hard-coded months KEEP
- **DECIDED (owner answer given by Michael on Dec 11 2026):** the hard-coded partition months 2026_12 to 2027_02 of F00-U108 (`integrations_core`, `rule_runs`) KEEP. No contract-phase drop now. Revisit when the contract phase for `platform` is opened. Context: the partition creator bootstrap (api #184) leaves them in place; DROP is refused in an expand file by migrationlint (`expand-drop`).

### Dec 11 2026 sync 8: DECIDED owner decisions A1, A3, A4, A5 (given Dec 10 2026, batch 57; landed)
- **DECIDED A1:** F00-U43 (tenant resolver) is released by the owner and is merged (api #158). F00-U44 and F00-U30 stay gated until the AWS and Neon spikes run. Still OWNER from #158: the error mapping for suspended and pending_deletion writes (built as `ErrTenantReadOnly`, `ErrPlacementFailed` added).
- **DECIDED A3:** multi-atom `x-permissions` lists ALL atoms; `x-permissions-mode: any|all` (default `all`, valid only with two or more atoms) is a canonical extension (api #166). Every lane sweeps its own fragments; swept so far: kb, reviews, customers (api #177), integrations, webhooks-apikeys-oauth, platform, developer-platform, rules (api #176). Open: lane C sweep (api #175), the sla and docs sweep (in flight), identity, issues, issue-detail (lane B, not started).
- **DECIDED A4:** `[none]` for public operations (only with `x-auth: public` or `security: []`); `[authenticated]` for any signed-in user (only with `x-auth: bearer`, no atom). Both must be the only entry. The three `authenticated` rows left the allowlist in api #166.
- **DECIDED A5:** catalogue keys `sla.policies.max`, `sla.calendars.max` and `docs.collab` exist (docs #97; snapshot sync api #168, 96 to 99 keys).
- PROPOSED-BY-LANE-A, awaiting owner OK (B58-PERM1, Dec 11 2026): body-dependent atoms stay out of `x-permissions` (only always-required atoms), documented and handler-checked, `x-permissions-conditional` later. Until then the sweeps record the stricter `all` where neither any nor all fits. Still OWNER: `x-source`, `x-audit`, `x-write-envelope`, docs entitlement gating versus RULE-10, the batch maximum.

### Dec 11 2026 owner answers (batch 58)
- DECIDED B58-CI3: `CI_IMPACT_MODE=select` now on api; FULL on every push to `main` and merge group; scheduled run second net; rollback `CI_IMPACT_MODE=full`. DECIDED B58-CI4: scheduled full run report-only. DECIDED B58-EMAIL1 (delegated to lane A). PROPOSED B58-PERM1 and RECOMMENDATION B58-SPIKES await owner OK. TODO lane A: fill in the api PR number of B58-EMAIL1 at the next sync.

### Dec 11 2026 owner decisions that touch lane A (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A1: F00-U43 released; F00-U44 and F00-U30 gated until the AWS and Neon spikes run. A3 and A4: `x-permissions-mode: any|all`, `[none]`, `[authenticated]`. A5: catalogue keys `sla.policies.max`, `sla.calendars.max`, `docs.collab` (lane A). Q1: `roleswitch.go` exception accepted, narrow and named. Q2: partition creator bootstrap before any F04 writer.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- DECIDED A3 (Dec 10 2026; see the sync 8 entry; `x-permissions-conditional` stays OWNER) (convention, all contract pastes): multi-atom `x-permissions`: all-of or any-of? The pastes keep the first atom plus a comment (identity 26 operations, issue-detail 13, kb 9, docs 7, customers 6, F06 6, sla 4, issue-views 3, issues 8, reviews 2). The identity and issues fragments carry the first atom only; `webhooks-apikeys-oauth.yaml` (and `integrations.yaml`) list all atoms, so the fragments are inconsistent today. The first-atom lists are in `tools/gen/routes/catalogue_firstatom_*_test.go`; the doc text for identity says ANY-of. Also decide an `x-permissions-conditional` extension for body-dependent atoms (F06 `patchWorkflowDraft`, `createField`).
- DECIDED A4 (Dec 10 2026; api #166 dropped the three `authenticated` allowlist rows) (convention): public operations `[none]` versus authenticated-only `[authenticated]`. Three operations use the atom `authenticated`, which is not in the catalogue (`acceptInvitation`, `getCapabilities`, `getMyPermissions`; api #163 allowlist, expires 2027-03-01): use `none` plus a bearer convention, or add the atom.
- DECIDED A5 for the three keys (Dec 10 2026; api #168); docs entitlement gating versus RULE-10 stays OWNER (catalogue gaps): `sla.policies.max` and `sla.calendars.max` (limit keys, not entitlement keys; `x-limit` is not an allowed extension) and `docs.collab` (RULE-41; `createCollabTicket` uses `documents` with a comment) are not in the catalogue snapshot. Docs entitlement gating (`listDocuments` gated by the source, other writes ungated) versus RULE-10 (writing and creation answer `402` below `documents`, reading stays allowed): decide.
- OWNER (conventions): `x-source` is not canonical (moved into descriptions in the reviews paste); `x-audit` classes beyond the single ones set (reviews writes `log`, code access and purge `security`; kb publish and delete; customers `log`); `x-write-envelope` for non-issue families (`{success, <entity>, last_sync_id}` of kb, docs, customers). Decide whether they become canonical.
- OWNER (F04 4.11): batch maximum 500 versus 250 (`batchUpdateIssues`); also still open from sync 5.
- OWNER (api #148): the two config readers (`config.branding_public`, `config.list_blueprints`) live in `platform` because of the migration hour band. Move them into the config module later (lane B task for Chanel, a config migration newer than the newest config version). `auth.resolve_kb_site` (host-based) must set the workspace context before calling `branding_public`: note for the handler unit; the alternative is a workspace-row definer policy in a config migration.
- OWNER (api #152): approve the `lint.allow` row (1 to 2) for `Verifier.checkPayloads`; Neon pooler measurement (S4 step 12) before any `set-local-role` switch. RECOMMENDATION awaiting owner OK (B58-SPIKES, Dec 11 2026): run the AWS and Neon spikes the week of Dec 21 2026 when a dev AWS account and a Neon project exist, before F00-U44; not needed for local-first work.
- DECIDED A1 for the hold (Dec 10 2026; api #158 merged); the error mapping stays OWNER (api #158): F00-U43 hold (OWNER-DECISION-PACK row 5, WAVE1-BATCH7, SKIP-LIST H11/H12); error mapping for suspended and pending_deletion writes.
- OWNER (api #151): who ships `PlatformApply`; the member count reconciliation (`extra_members`).

### Dec 10 2026 sync 6 owner-queue additions (no owner answers recorded)
- OWNER (F00-U89, F00-U90, F00-U92, F00-U93; api #133, #134): the rows are labelled PROPOSAL awaiting owner and were built as recommended (option (a) for the Owner exception). Confirm or change; `authz.TermUnset` extends the closed term vocabulary additively.
- OWNER (api #133): may a personal API key hold `security.level.override` (U11)?
- OWNER (F00-U108, api #140): should `workspace_id` of the new integrations and rules tables reference `workspaces`; surrogate `id` convention for tables whose model key has no `id`.

### Dec 9 2026 sync 4 owner-queue additions (no owner answers recorded)
- OWNER (F27-I02, api #129): `DB_AUTH=iam` fails closed. Options: allow exactly `rds_iam` in `deploy/sql/draqen_roles.sql` plus a new `ops.role_report` migration, or another IAM design.
- OWNER (F27-I02): row item 2 (`ALTER DATABASE ... SET draqen.migration_roles`, printed `GRANT draqen_definer` for a non-standard migration owner) stays manual; accept, or add a unit.
- OWNER (F27-I02): row item 5 deferred (the bootstrap principal cannot execute `ops.role_report`, so `db.AssertRoles` runs and `AssertRoleGraph` runs at every process start); accept.
- OWNER (F27-I02): passwords are re-set on every run (new salt each time); accept or require a change flag. The exact bootstrap order stays a proposal awaiting the owner.
- OWNER (F27-I50): run the I49 suite on MinIO with object lock (the capability row stays UNVERIFIED until then).
- OWNER (costs and accounts for native release, ADR-016; amounts not stated here, to be quoted by the owner): Apple Developer Program membership, Google Play developer account, Windows code-signing certificate.
- OWNER (native test devices): the device-test list required by ADR-016 for the PWA, Capacitor and Tauri targets; owner provides or approves devices.
- OWNER (repository settings): branch protection and a merge queue on the three repositories (not configured; the "merge only on green CI" rule is by convention).

