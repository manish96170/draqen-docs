# Spike patch log (Nov 19)

Applies the doc recommendations of `reports/S7-report.md`, `S8-report.md`, `S3-report.md`, `S5-report.md` and the non-F27 parts of `S1-report.md`. Every change carries a "Spike patch (Nov 19)" note citing the report section. After the pass: `python3 tools/work-units/build.py` = 1028 units, only 3 `unresolved_dep` problems, all in F12 units (another writer: `F25:38`, `F27:43`, `F25:40`); `python3 catalogs/tools/merge.py` = 0 conflicts, 0 errors.

## Patches applied

### S7 (sync engine)
| File | Patch |
|---|---|
| `adr/012-ui-sync-engine.md` | Item 1: raw `idb`, chunk-segment persistence; item 9: 50k default, 100k allowed, IDB soft cap 120 MB (warn 80%), memory-only degrade; Open list resolved; new amendment with all measured thresholds (segments vs per-row, worker vs inline <= 5k, heap/IDB per row, delta commit only at normal load, mutation queue, multi-tab, 410 resync, quota, scroll) |
| `features/F26-ui-shell-sync-engine.md` | 8.2.1 stores (`e_Issue_seg`, overlay `e_Issue` without persisted indexes, tombstones per packet); 8.2.4; new 8.2.5 (segments, compaction ~10%, generation swap, leader-only orphan GC, quota, streaming eviction); 8.3 planning numbers replaced by measured; 8.5.3 CI budgets 50k < 10 ms / 100k < 30 ms; 8.7 multi-tab latency and gcOrphans rule; 8.8 table (max_issues up to 100k, IDB cap 120 MB, chunk 4 parallel); 9.1 layout; 9.15 engine.worker <= 17 KB and S5 first-load text; perf table rows (bootstrap 100k, delta IDB commit, memory, cold open); D-F26-2, -3, -7, -9; U01 row (size-limit config, check-lazy, sideEffects); U10 acceptance; **new units F26-U39** (chunked IDB persistence, `src/platform/sync/engine/{segments,segment-overlay,compaction,generation,gc-orphans,quota-degrade}.js`) and **F26-U40** (engine bench/conformance harness under `tools/engine-bench/`); 9.17 S3 shadow note |
| `features/F17-notifications-realtime.md` | 8.7 bootstrap manifest `chunks`/`chunk_size`/`last_sync_id` and chunk addressing (U31 extended, `chunks.go`), order by `sync_id` on `ix_issues_ws_sync`, measured chunk/delta numbers |
| `features/F07-filters-search-views.md` | 8.10 note: prototype results, ms tie-break, CI budgets |
| `15-performance-budget.md` | Rows: local engine 100k (cold open, bootstrap, heap, view query, delta commit at normal load), editor |
| `testing-strategy.md` | Section 13: segment persistence, generation swap, quota, multi-tab, differential test, Firefox/WebKit still required; scale budgets tightened |

### S8 (visibility perf and schema)
| File | Patch |
|---|---|
| `data-model/02-issues-core.md` | New 3.1b `team_issue_counts` (full DDL, RLS, same-tx maintenance by statement-level trigger `issues_counts_maintain`, reads, reconcile job, shard fallback); indexes 43-45 with exact DDL (list now ~57); index budget note (1.34x heap, 1.48x with the new ones, insert/update rates, bulk-update time); item 33 trigram demoted (FTS prefix for titles; kept for duplicate hints and fuzzy keys); section 5 map rows; 3.28.6 constant-`workspace_id` rule, `ia.workspace_id` fix, RLS guard cost; 6.2 customer predicate rewritten as the two-branch UNION; section 8 request to 06 for job `issues.reconcile_team_counts`; job list and migration plan (002, 003, 008) updated |
| `data-model/01-identity-access.md` | 4.4: effective team set / pinned team compile rules, constant `workspace_id`, array form normative, compile cost, `dynamic_key` -> `dynamic_kind` fix, L2 customer predicate replaced by the UNION shape |
| `data-model/05-service-desk.md` | 7.2 predicate rewritten as the UNION shape (semantics unchanged), 7.3 measured cost note |
| `data-model/04-planning-views-content.md` | Section 12 rollup note: team/sidebar counts come from `team_issue_counts`, not from analytics rollups |
| `features/F07-filters-search-views.md` | Compile notes (8.2.3 note 0), index map rows 43-45, title `contains` no longer assumes trigram (RULE-6, operator table), search SQL branch B replaced by FTS prefix, Quick mode without rank, D-F07-13 and D-F07-14 (proposed), U04/U12 acceptance |
| `features/F00-platform-kit.md` | sync_id counter p99 hotspot note with mitigations (position in tx, one id per bulk chunk, no sequence), gate prefetch contract, U11 golden SQL for the S8 shapes, U12 acceptance |
| `features/F17-notifications-realtime.md` | delta/bootstrap measured numbers, sync_id hotspot mitigation |
| `adr/001-database.md` | Appendix with measured visibility and index facts; Neon pending |
| `15-performance-budget.md`, `testing-strategy.md` | list p95 baseline, counts, search via FTS prefix, bootstrap/delta server budgets, count-accuracy test |

### S3 (editor in Shadow DOM)
| File | Patch |
|---|---|
| `adr/003-ui-embedding.md` | Amendment: open root only, `injectCSS:false`, verified browsers, known globals waiver wording, iframe fallback and its focus-trap limit, leak item |
| `adr/007-rich-text.md` | Amendment: measured editor bundle (143.4 KB + 14.3 KB tables), budget 140-160 KB, decisions |
| `design-system.md` | 5.26 shadow bullet rewritten; D-ds-8 resolved |
| `features/F05-issue-detail-collaboration.md` | 9.8 chunk size; 9.9 eight S3 decisions (open root, `injectCSS:false`, popovers in layer root, lazy chunk, iframe fallback, globals, leak, manual cells); U16 acceptance; **new unit F05-U29** (3-browser P0 matrix and mount/unmount leak test, `e2e/rich-text/*`) |
| `features/F26-ui-shell-sync-engine.md` | 9.17 note (open root, layer root reachable, shortcut scoping, no document.head mutation) |
| `testing-strategy.md` | Editor-in-shadow test item |

### S5 (bundle)
| File | Patch |
|---|---|
| `design-system.md` | 7.5 allocation table re-based (React 66, RTK+custom router 14, sync shell 10, shell 18, kit 35, slack 27 = 170) with measured column; first-load budget statement (180 hard, 165 soft, 160 target; skeleton 107.8 KB); router/IDB matrix; kit tree-shaking rules; lazy chunk map (editor 140-160, editor-extras 16, charts 12/21); per-component note; D-ds-4 closed, D-ds-11 amended |
| `features/F26-ui-shell-sync-engine.md` | 9.15, U01 (size-limit config, scripts), D-F26-3 |
| `15-performance-budget.md`, `ci-cd.md` (stage 6, checklist), `testing-strategy.md` | first-load statement |

### S1 (Floci, non-F27)
| File | Patch |
|---|---|
| `ci-cd.md` | Stage 7 row (env, digest, gaps, DB container); section 17 result block (scoreboard 9/8/1 of 18, GO-WITH-FALLBACK, override marked **proposed, owner to confirm**), gap table, nightly real-AWS smoke contents; decision-rule note; Spike A result; checklist items; D-ci-15 (proposed) |
| `testing-strategy.md` | AWS emulation row, D-test-9 resolved (small `ci` account), Go testcontainers generic container |
| `features/F00-platform-kit.md` | `dq up` row (51 s, SES rule set outside CDK, testcontainers DB, container cleanup, WebSocket host URL), `FLOCI_BASE_URL`, U30 documented skips |
| `features/F01-auth-realms-sessions.md` | 8.6: authorizer result cache not emulated locally, no test may depend on it |
| `features/F17-notifications-realtime.md` | stream function uses an own streaming helper locally (Go `lambdaurl` broken), abort untestable locally |

## Recommendations deliberately NOT applied (reason)
1. **S7: persisting the F26 8.2 `Issue` indexes** and **columnar chunks**: not adopted by the report either (-24% gzip, under the 25% rule); recorded as not adopted, nothing to patch.
2. **S7: F26 8.5.1 title `contains` semantics.** Left as case-insensitive substring in the local engine; F07 gets D-F07-13 (proposed) instead of a silent change of the operator to word-prefix (would break conformance vectors).
3. **S7: Firefox/WebKit, real device and Chrome trace** were not measured; kept as acceptance gates (testing-strategy section 13), not as claims.
4. **S8: removing index 33 (`ix_issues_title_trgm`)** : the report only says to stop using it for title search; kept for duplicate hints and fuzzy keys, listed as first drop candidate in D-issues-10.
5. ~~S8: deciding counter row vs sequence for `sync_id` (R2)~~ **DECIDED in the second pass (below):** counter row kept, sequence not adopted.
6. **S8: `list_my_assigned` for admin principals (O1/R3)**, cold-cache RDS numbers (R4), Neon parity (H14), count query `count(DISTINCT i.id)` over the UNION: not measured by S8; recorded as pending/open in `adr/001-database.md`, 05 7.2 and 02 notes, no design change made.
7. **S8: lowering the 1.2x index budget**: measured 1.48x, accepted as is (D-issues-10 review stays the gate); no index was dropped.
8. **S8 'F00:U12: allocate sync_id as the last statement'**: already the F00 emission order (after authz, gates and the business change, before history/outbox/change_log); documented as confirmation plus rules, no reorder.
9. **S3: slot / light DOM** : rejected by the report (hostile-CSS case); documented as non-options.
10. **S3: strict "zero document-level listeners" criterion** : failed (passive React/ProseMirror/TipTap listeners); a waiver wording was added to ADR-003 instead of changing the criterion.
11. **S3: editor chunk <= 130 KB target** : dropped for a 140-160 KB waiver (never in first load); reduction options listed in ADR-007.
12. **S5: Preact compat alias (-56 KB)** : not adopted (would break ADR-003 own-React-copy rule); recorded as an escape hatch needing a product owner decision.
13. **S5: sync shell allocation of 10 KB vs report text "17 KB can be 10 KB"** : applied as 10 KB in design-system 7.5, but the `.size-limit.json` entry keeps 17 KB as in the report's pasted config; engine.worker chunk budget in F26 9.15 set to 17 KB.
14. **S1: `98-decisions-register.md`**: the file does not exist in `docs/` (integrator owns it); the adoption-rule override stays "proposed, owner to confirm" in `ci-cd.md`. ADR-011 section 6 (applied in the second pass), the `spikes/floci.md` pointer (exists) and F27 8.3a, I15, I22, I35 (verified applied) are closed.
15. **S1: upstream issues** : listed by reference in `ci-cd.md` only; not filed.
16. **Events/permissions addenda (`Z3-events.md`, `Z3-permissions.md`)**: not needed; `team_issue_counts` emits no events and no permission atoms were added.
17. ~~Job registry (06)~~ **DONE in the second pass (below)**: `issues.reconcile_team_counts` registered in 06; F27 `tick-daily-0330` list is NOT edited on purpose (class W kind, dispatched by `system.daily`).

## Second pass (Nov 19, remaining spike patches: S2b, sync_id decision, job registry, README)
After the pass: `python3 tools/work-units/build.py` = 0 problems; `python3 catalogs/tools/merge.py` = 0 conflicts, 0 errors. `docs/spikes/reports/S4` and `S6` do not exist yet (Saturday sandbox).

### S2b (lock mode default and polling)
| File | Patch |
|---|---|
| `features/F12-documents-collab-editing.md` | New 12.15 "Measured defaults and conditions": settings table with ranges (heartbeat 30 s, expiry 90 s, takeover timeout 60 s with `grant`/`deny`, draft autosave 5 s, follower poll 5 s, hidden x4), rules L1-L8; **condition 1** draft cap 256 KB per autosave request, gzip/zstd, delta autosave, skip unchanged, coalesce, WAL math (100 KB x 100 editors = 72,000 drafts/h x 22.8 KB = 1.6 GB/h; target about 210 MB/h with deltas, to be measured) and tests; **condition 2** heartbeat in Worker/SharedWorker, Page Visibility handling, "lock about to expire" banner, tests; **condition 3** real-AWS polling confirmation PENDING (Saturday sandbox). R-F12-7 keys and ranges (`docs.lock.heartbeat_s`, `ttl_s` 90, `takeover_on_timeout`, `draft_interval_s`, `draft_max_kb`, `docs.poll.interval_s`, `ui_warn_s`; `draft_ms` replaced), R-F12-15 columns, new R-F12-19; LOCK-2/3/16, 12.4, 12.5 text aligned; OpenAPI `putDocumentDraft` (Content-Encoding, `413 draft_too_large`); i18n keys; D-F12-16 updated, D-F12-19, D-F12-20; **new units F12-U40** (draft cap, compression, delta, WAL test) and **F12-U41** (worker heartbeat, visibility, expiry banner); test plan and Definition of done lines |
| `data-model/04-planning-views-content.md` | 13.1 lock columns (`edit_lock_since|epoch|idle_since|last_beat_at`, `content_version`, `content_mode`, `mode_handover`) and trigger rule; lock stays on `documents` (decision from S2b L-1); new 13.12 sweeper index and `doc_edit_requests` (incl. `notified_at`), 13.13 `doc_drafts` (size/compressed/encoding/seq/hash columns, WAL budget), 13.14 `doc_draft_deltas`; settings keys in section 4; migration plan 073/074; request table row (request from the F12 owner, applied directly) |
| `catalogs/addenda/Z5-events.md` (new) | one audit event `document.edit_lock_taken_over`; no permission atom needed (`doc.edit`, `doc.lock` reused) |
| `features/F27-infra-deploy-observability.md` | 6.7a: hourly polling cost table for 200 and 1,000 clients at 1/2/5/10 s (HTTP and REST API), labelled unverified and PENDING for the sandbox (not present before) |

### sync_id counter vs sequence (S8 R2/H11) and job registry
| File | Patch |
|---|---|
| `catalogs/events.md` 1.4 and D-evt-2 | **Decision: keep the per-workspace counter row; a sequence is not adopted** (not commit-ordered; measured p99 263 ms at 200 tx/s vs 14 ms). Rules: allocate last, one id per chunk, no advisory lock, no I/O between allocation and commit, `SyncAllocMs` alarm; escape hatch = sequence + visibility horizon behind the same `last_sync_id` contract (not built); per-team counters rejected; trade-offs written out |
| `data-model/06` 9.5 | same decision, `fillfactor 50`, autovacuum, alarm, `sync.alloc_mode` escape setting |
| `features/F00-platform-kit.md`, `features/F17-notifications-realtime.md` | "decision pending" replaced by the decision; U12 acceptance adds the commit-order property test and the no-I/O lint |
| `data-model/06` 24.2, 28.13.3 class W list, new 28.13.9 | job kind `issues.reconcile_team_counts`: owner 02, queue `jobs-bulk`, class W (local `daily_hour` + hash, slot `local+hash`), 900 s, 5 attempts, dry run, idempotency (`daily_job_runs`, absolute recompute, compare-and-set under `REPEATABLE READ`), retention (own `jobs` row, drift in log and metric `issues_team_counts_drift`), kill switch |
| `jobs-and-schedulers.md`, `data-model/02-issues-core.md` | catalogue row; the 02 request marked done |
| `adr/011-serverless-architecture.md` section 6 | S1 verified/failed facts replace "Phase 0 spike must verify" |
| `spikes/README.md` | final go/no-go table (S1, S2, S2b, S3, S5, S7, S8 final; S4, S6 PENDING) and the section "AWS sandbox plan for Saturday" (rules, IAM proposal JSON, CDK and teardown plan, checklist, cost cap USD 80 hard, about 30-35 expected); no AWS resource created |

### Still NOT applied after the second pass (reason)
1. **S4 and S6 reports, S2/S2b real-AWS confirmations, Neon parity (S8 H14)**: need real AWS and a Neon project; scheduled in the Saturday plan. The F12 12.15 condition 3, F27 6.7a and `adr/001-database.md` stay marked PENDING.
2. **S2b: `GET /v1/changes?scope=<doc|ws>` with `X-Visibility`**: not introduced; F12 lock followers poll `GET .../content` with `If-None-Match` and the workspace feed is the F17 poll/sync endpoints (`events.md` 1.4 `change_log` is already the commit-ordered cursor). `X-Poll-Interval` is the F17 8.6a hint; the hidden-tab x4 rule is recorded in F12 12.15, the F17 header contract is not renamed.
3. **S2b: separate `edit_lock_gen`, `edit_lock_name` columns**: replaced by the existing `edit_lock_epoch` (fencing) and the holder name read from the user row; no extra column.
4. **S2b caveat 1 (writer ordering by advisory lock in the polling cursor)**: not adopted; the cursor is `sync_id` from the counter row (decision above), which already serialises per workspace.
5. **S2b: no `docs.autosave.interval_s` key**: kept as an alias of `docs.lock.draft_interval_s` to keep the `docs.lock.*` namespace.
6. **S2 (earlier pass)**: connect-race rule, thresholds, measured counts, D-F12-5, `collab_connections.connected_at` and F27 I15 note were applied earlier (F12 10.7, RULE-46, R-F12-18); S-4 threshold 8 s for V1 stays as written there. Real-AWS confirmation PENDING (item 1).
7. **S1: `98-decisions-register.md`** (file absent, integrator), upstream floci issues (not filed), F27 CDK-bootstrap volume cache wording (kept in 8.3a prose, no unit change).
8. **S8 items unchanged**: `list_my_assigned` for admins, cold-cache RDS, `count(DISTINCT i.id)` over the UNION, index 33 drop (D-issues-10), 1.2x index budget: see items 4, 6 and 7 above.


## Collab policy conflicts resolved (Nov 19)
Follow-up to the default-off collab pass. Owner ruling (binding): `realtime.mode` is a per-scope **requested** setting (default `hybrid`); the **effective** mode is computed by the server: `push`/`hybrid` only if deployment flag `features.push` is on AND `realtime.instance_push_enabled` AND the plan/connection cap allows, else `poll`. Template deployments ship `features.push=off` (poll every 5 s); our production turns it on. Push never uses the collab WebSocket API; collab never depends on push.

| File | Patch |
|---|---|
| `features/F17-notifications-realtime.md` | summary and targets per effective mode; 8.6a requested vs effective algorithm, `Reason` enum (`push_disabled_instance`, `plan`, `scope_poll`), `GET /v1/me/realtime-config` returns `requested_mode`, `effective_mode`, `reason`, `push_available`; kill switch no longer touches collab; failure-matrix row for `features.push=off`; R9 and U32 point at the separate push API (U32 now depends on F27-I43, not I15); RULE-RT5; **new units F17-U40, F17-U41**; acceptance item |
| `features/F26-ui-shell-sync-engine.md` | `GET /v1/me` realtime object, router uses effective mode only, client default before config is `poll`, chip texts per reason; **new unit F26-U41** |
| `adr/012-ui-sync-engine.md` | amendment "Requested vs effective realtime mode" |
| `ui/admin-workspace.md`, `ui/admin-teams.md` | Realtime sections show requested vs effective with reason badge and an infra-off hint; permission spelled `workspace.settings.edit` (the only catalogue atom) |
| `15-performance-budget.md` | rows per effective mode, default deployment = poll row, closing paragraph |
| `diagrams/A05-sync-and-realtime.md`, `diagrams/flows/FL08-notifications-and-realtime.md` | decision node on effective mode, separate push API, poll targets; all 19 diagrams of both files render (mermaid-cli 12.2) |
| `data-model/03-workflow-fields-config.md` | `docs.collab.enabled` (default false, W and T), `docs.collab.max_editors_per_room` (10; admins 2-20, above only instance superadmin), `docs.collab.instance_max_editors` (instance, 25), `docs.mode` computed note, `docs.collab.max_editors` deprecated alias; note that `features.push` and `features.collab` are non-registry deployment flags; `realtime.*` kill-switch wording |
| `data-model/06-automation-integrations-platform.md` | 13.5a `workspace_addons` (full DDL, RLS exception, indexes, rules), entitlement `docs.collab` as own key (Enterprise and Internal true, others add-on only; alias to `documents` removed), usage meter `docs_editor_seconds`, retention row |
| `catalogs/addenda/Z4-events.md`, `Z4-permissions.md` | five add-on events (names as in F25: `workspace.addon_enabled|disabled|expiring|expired|requested`; the shorthand `workspace_addon.*` is not created); no new permission atom: `instance.plan.assign` reused (instance superadmin only), a second `instance.addon.manage` rejected |

**Unit references:** `F25-U38`, `F25-U40` (stored as `U38`, `U40` in F25), `F27-I15`, `F27-I43`, `F27-I46` all resolve; no edit to F12, F25, F27 or 16 was needed. Open note for those owners: F25 RULE-53 and F17 used the non-catalogue atom spelling `workspace.settings.manage`; the catalogue name is `workspace.settings.edit` (fixed in files owned here only).


## Modern web guidance audit applied (Nov 19)
Source: `draqen-mock-ui/MODERN-WEB-AUDIT.md`. Owner decision: best option for the product.
- `design-system.md`: new 6.9 Modern web platform policy, rem typography note, headless-library row, D-ds-10, D-ds-14, D-ds-20 updated, new D-ds-23.
- `adr/003`: ARIA-in-one-root, native dialog target, Trusted Types amendment. `adr/007`: sanitisation amendment (server email HTML, `platform/sanitize`).
- New units: F26-U42 to U47 (sanitize, rem tokens, IME kit, reorder kit, dialog spike, conformance tests), F05-U30, F29-U41. `testing-strategy.md` section 25.
- `draqen-ui/CONTRIBUTING.md` and `draqen-mock-ui/README.md`: support policy lines.

## S9 and S10 briefs added (Nov 20)
New briefs `S9-tier-move-logical-replication.md` (pooled to silo move, logical replication with row filters, freeze < 5 s, replica identity, rollback, epoch and pools, RDS/Neon) and `S10-fair-queueing.md` (SQS fair queues vs FIFO groups vs table dispatcher, 50 tenants, 100k noisy burst, DLQ, concurrency per tier, cost); `README.md` updated (index, dependencies, launch order, go/no-go rows 9 and 10 = NOT RUN, sandbox plan, caps USD 10 and 8). Numbering note for the integrator: `multi-company-deployment.md` section 15 calls the replication spike "S10" and the 200-schema DDL spike "S9"; in this folder S9 is the replication spike and S10 is fair queueing; the 200-schema/fleet-migration time claim (item 3) has no brief yet. Fair queues documented by AWS (Nov 20) for standard queues; region availability in `us-east-2` still to verify in S10 H0. No other doc was edited.


## Neon default (Nov 20)
Owner decisions (binding): Neon is the DEFAULT database for ALL environments including production (`dbAccess=neon`); pooled multi-company tenancy is the default tier; AWS Lambda is the primary launch target; RDS direct and RDS Proxy stay selectable; single-VM/on-prem profiles use self-hosted Postgres. Seat policy "everyone counts" confirmed (alternatives via `seat_policy`). Neon facts fetched from neon.com on Nov 20 2026 (pricing, plans, connection pooling, regions, extensions, roles, private networking, IP allow, connection latency, compatibility, logical replication); everything not fetched is marked U. **No Neon project or API key exists: Neon-default behaviour is UNMEASURED until S4 (Neon arm) and S8 H14 run.**
| File | Patch |
|---|---|
| `adr/011-serverless-architecture.md` | section 5 rewritten (default `neon`; `rds`, `rds-proxy`, `pg` alternatives and when to pick them; Neon operating rules: endpoints, `SET LOCAL`, exec mode, locks, LISTEN/NOTIFY, roles, extensions, `max_connections`, wake, regions incl. no ap-south-1, network stance, compliance, backups/DR, branching); decisions table; new section 11 amendment |
| `adr/001-database.md`, `adr/001-addendum-neon.md` | status, cost line, open question closed, S8 H14 now REQUIRED and PENDING, Appendix B (Neon default, limits, exit plan, unmeasured list); addendum rewritten (dev Free, staging Launch, prod Scale) |
| `adr/013-multi-company-tenancy-tiers.md` | section 9 appended: Neon mapping per tier (one project pooled, project per silo), tier move via Neon logical replication, project limits, cost |
| `features/F00-platform-kit.md` | DB layer: modes `neon` (default) / `rds` / `rds-proxy` / `pg`; new pool and mode rules table (exec mode `CacheDescribe`, pool 2, `ConnectTimeout` 5 s, wake retry, whole-tx retry, role-level + per-tx `statement_timeout`, idle handling, direct host for migrations, no LISTEN); roles `draqen_owner/app/system/reporting` created by SQL (BYPASSRLS rule on Neon); `db.Config` fields; D-F00-3 changed; test 8; env default; **new unit F00-U55** |
| `features/F27-infra-deploy-observability.md` | env contract, CDK keys (`neon.plan/regionId/minCu/maxCu/suspendSeconds/historyDays/consumptionLimit`, `networkMode: none` default, `vpc-privatelink`), stacks (no VPC/NAT/RDS in default), 6.9 defaults, 6.10 Postgres row, 6.12 idle-cost table, 6.13 checklist, 8.6 Neon provisioning, 10.1 network stance (public pooled endpoint vs PrivateLink vs NAT+IP Allow), 10.3a connection budget, 10.4/10.5 secrets and `NEON_API_KEY`, 11.1 DR profiles on Neon, runbook C-Neon, drills, 15 cost model, D-F27-14, D-F27-NEON-1/2; **new units I70, I71, I72**; I05/I06 re-scoped |
| `ci-cd.md` | Neon default banner, environments, stacks, matrix, branching section rewritten (TTL, secrets, PENDING annotation without key, nightly-neon), DR targets, Spike C, D-ci-1 answered |
| `pricing-and-cost-model.md`, `pricing-model.csv` | database lines replaced by Neon plan fees (compute CU-hours, storage, history, egress); recomputed 10/30/50/100 tables, pooled C=10/50/200, silo, margins, break-even; RDS kept as comparison rows/columns; risk R12 (lock-in, price risk, exit plan); seat policy chosen with quantified risk and `seat_policy` switch; D-PRC-1, -3 answered, D-PRC-10..12 added |
| `16-editions-and-plans.md` | note only: seat policy decided, database note |
| `multi-company-deployment.md` | section 10a Neon placement mapping and 10a.1 Neon API provisioning (`NEON_API_KEY`), pooler row in section 5, tier move notes, unverified list items 1 and 8 updated |
| `spikes/S4-lambda-coldstart-db.md` | Neon is the primary arm (PENDING), RDS arms first; new hypotheses H12-H14, step 12 (role/extension/platform checks), decisions per outcome, cost, report template |
| `spikes/README.md` | S4/S8 rows, sandbox plan changes, new section "Neon arms: PENDING plan" with the exact owner checklist (project in the chosen region, `NEON_API_KEY` / `NEON_DATABASE_URL` as environment variables only) |
| `HANDOFF.md` | sections 1, 3b and 5: decisions and Neon prerequisites, run order |
Not edited (outside the allowed file list, to be aligned by their owners): `spikes/S8-gate-and-visibility-perf.md` and its report (H14 wording), `data-model/00-conventions.md` (roles list `draqen_migrate` vs `draqen_owner`), `diagrams/A02`, `portability.md`, `testing-strategy.md` (arms table), `jobs-and-schedulers.md` 9.3 (idle-aware ticks, D-PRC-10), F25 (provisioning calls the Neon API, section 10a.1 of the multi-company guide).

## Nov 20: browser-database conflicts C-1..C-11 resolved (owner, ADR-012 plus S7 patch wins)
| File | Change |
|---|---|
| `features/F26-ui-shell-sync-engine.md` | R-F26-1 `sync.max_issues` 1000..100000, `instance_max` 100000 (was 200000); RULE-1 DB name `:g<N>` and `draqen-user-*`; RULE-22/23 ladder references; RULE-24 `draqen-user-*`, always wipes, no knob; RULE-25 follower writes; 8.2.1 blobs, drafts, kv rows; 8.3 adapter example no persisted indexes; 8.7 wipe; appended reference section rewritten |
| `adr/012-ui-sync-engine.md` | appended Browser database section only: 100,000 ceiling alignment, no wipe knob |
| `data-model/03-workflow-fields-config.md` | settings registry row `sync.max_issues` range/`instance_max` 100000 |
| `browser-database.md`, `browser-db/spec.json`, `browser-db/build.py`, `browser-db/index.html` | `sync.wipe_on_logout` removed, D-BDB-1 and D-BDB-10 marked decided, section 20.2 now "Resolved conflicts (Nov 20)" table; explorer rebuilt and tested (30/30) |

## Nov 20: API conventions review (Goldfish) applied to `12-api-conventions.md`
Docs only. Reports in `review/api-conventions/`; resolution table is section 19 of doc 12. `DECISIONS-ANSWERED.md` untouched.
| File | Patch |
|---|---|
| `12-api-conventions.md` | source-of-truth and precedence note (openapi.yaml is generated, feature fragment wins); gates defined (F06); idempotency aligned to F00; error table with retry flags; rate limits relabelled Linear-inspired UNVERIFIED, cost computation, `cost_exceeded` worked example, Settle; webhooks defer to F19 (22 types, 2xx, timestamps/retries); `last_sync_id` allocation and watermark (F17 8.7); sections 14 and 15 reduced to pointers; new sections 16 alternatives, 17 risks and limits, 18 open conflicts X1-X10, 19 findings status |
| `features/F21-import-sync-export.md` | section 16 appended (import path, origin, Migrated label); D-F21-15 `bypass_gates` owner approval |
| `features/F25-billing-plans-instance-admin.md` | section 17 appended (banned-account payload, SDK/CLI/MCP behaviour) |

## Nov 20: owner decisions batch 11 (D-F21-15, X4, X7)
Docs only. Recorded in `features/DECISIONS-ANSWERED.md` batch 11.
| File | Patch |
|---|---|
| `features/F21-import-sync-export.md` | D-F21-15 answered; new section 17 (import bypass grants) |
| `catalogs/addenda/F21-permissions.md`, `F21-events.md` | atom `import.bypass_grant.manage`; events `import_bypass_grant.issued|revoked|expired`, `gate.bypass_recorded`; catalogues re-merged |
| `features/F06-workflow-fields-gates.md`, `F04-issues-core.md` | BypassGates needs a grant; F04 cost_exceeded row |
| `features/F19-webhooks-api-keys-oauth.md` | `Draqen-Delivery-Attempt`, new signing string, verification examples, X4 row, RULE-45 per parent |
| `features/F28-sdks-cli-mcp-explorer.md` | RULE-19 verify, RULE-35a cost auto-size |
| `12-api-conventions.md` | sections 8, 9, 14, 17, 18 (X4, X7 resolved), 19, new 20 |
| `i18n-keys.md` | `errors.cost_exceeded.message` wording |
Open follow-ups: data-model 06 table `import_bypass_grants`, setting `import.bypass_grant.max_hours`, `testing-strategy.md` webhook vectors.


## Nov 20: batch 11 follow-ups closed (import bypass grants data model, X4 confirmed)
Docs only. Owner chose the recommended options.
| File | Patch |
|---|---|
| `data-model/06-automation-integrations-platform.md` | new tables `import_bypass_grants` (10.6: expires_at NOT NULL, 168 h CHECK, granted_by/granted_to, scope_kind, reason, revoked_at, first/last_used_at, gates_bypassed_count, issues_bypassed_count, RLS, indexes, FKs) and `import_bypass_grant_teams` (10.7); ERD lines |
| `data-model/03-workflow-fields-config.md` | settings registry key `import.bypass_grant.max_hours` (int 1..168, default 72, workspace scope, `instance_max` 168, sensitive, `workspace.settings.edit`) |
| `features/F21-import-sync-export.md` | section 17 points to the tables and setting |
| `features/DECISIONS-ANSWERED.md`, `12-api-conventions.md` | D-F21-15 follow-up marked done; X4 wider signature `delivery.attempt.timestamp.body` confirmed by owner |
| Counts | tables 359 -> 361, columns 5,099 -> 5,127, explicit FKs 583 -> 587 (tenant composite 449 -> 452), indexes 798 -> 803; updated in `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `README-docs-index.md`, `browser-database.md`, `db/README.md` (generated) |
| Rebuilt | `db/build.sh` (explorer 29/29; Mermaid check had 2 puppeteer render failures on unrelated 01 ER files, skipped on rerun), work units, catalog merge (0 errors), `hub:sync` |
Open follow-up: `testing-strategy.md` webhook vectors.


## Nov 20: Mermaid validation failures on 01 identity-access ER files diagnosed
Docs only. Cause: transient puppeteer launch failures under 4-way parallel rendering (tooling, not source). Diagram sources are valid.
| File | Patch |
|---|---|
| `db/validate_mermaid.py` | one retry per block on render failure |
| Verified | `db/validate_mermaid.py` 34/34 valid; `diagrams/render.sh --check` 85/85 (needs `PUPPETEER_EXECUTABLE_PATH` set to Chrome) |

- diagrams/README.md: added "Running the Mermaid check" note (PUPPETEER_EXECUTABLE_PATH, flakiness, retry in db/validate_mermaid.py). Docs only.


## Nov 20: Goldfish UI design review verified against the originals and resolved
Docs only. Findings from `draqen-ui/egm-review/` (4 reports) checked against current originals; 114 confirmed (57 fixed, 42 owner decisions, 15 listed), 1 already fixed, 2 rejected. Table: `review/ui-design/RESOLUTION.md`; owner choices: `review/ui-design/DECISIONS-NEEDED.md` (22 items, N1 = sync engine scope).
| File | Patch |
|---|---|
| `design-system.md` | rem text rule (D-ds-23) in header, 1.5, 2.6/2.8, sample CSS; theme precedence one rule (user > host when allowed > workspace > instance > default) and layer order; localStorage never; fullscreen API removed; Board `[` `]`; modal cap refused; native `<dialog>` gated on U46; focus ring `default\|strong`; second 6.9 renumbered 6.14 and refs updated; 20 table rows with unescaped pipes; stray questions; lazy chunk sizes point to 7.5; `shortcuts="none"`; section 9 renamed decision log |
| `features/F26-ui-shell-sync-engine.md` | CSS Modules, `<style>` fonts and `all: initial` text replaced by design-system owners; `dq-app` container; poll cadence 5 s / 60 s hidden, `GET /v1/events/poll`, `GET /v1/me/realtime-config` in the interface table, R-F26-5 superseded; RULE-11/12 bootstrap aligned (3 parallel, 4 with manifest); `signOut()` always wipes; budgets point to design-system 7.5; `--draqen-fullscreen-z`; view transitions standalone and fullscreen; precedence, density, font size point to design-system; SortableList; garbled sentences |
| `features/F17-notifications-realtime.md`, `F27-infra-deploy-observability.md` | poll cadence text (section 1, RULE-43, 6.7 table) points to `realtime.poll_interval_s` |
| `adr/003-ui-embedding.md` | body folded into amendments (FontFace API, own primitives, plain CSS, 66 KB React, 180 KB, 9 + `color-scheme`) |
| `adr/012-ui-sync-engine.md` | items 1, 7, 10 aligned; new "Alternatives considered" (A full, B server-first + SWR, C partial, D existing sync layer), decision unchanged |
| `08-keyboard-shortcuts.md` | `Mod+\`, scoped `Mod+Shift+Enter`, open conflict rows for `Mod+K` and `Mod+Enter`, 4-column row |
| `13-ui-pages-inventory.md`, `tools/pages-inventory/build.py` | inventory regenerated from the mock route list (98 routes, 10 doc-only pages, mock-only pages); script added |
| `ui/*.md` (23) | routes aligned to the mock, 15 specs "reviewed" in H1, realtime/409/offline wording, `admin.md` section 4, new "Data access (F26 contract)" section in every spec; `responsive-pwa.md` embedded offline and breakpoints; `reviews.md` row height and channel |
| `testing-strategy.md` | section 25 heading refs 6.14 |
| Rebuilt | `tools/work-units/build.py` (1103 units, 0 problems), `catalogs/tools/merge.py` (0 errors), `npm run hub:sync` (48 cards, 257 links) |
Open: F27 cost model still uses the 4 s poll cadence; `SortableList` has no design-system section; mock divergences (HTML5 DnD, Floating UI dialog, localStorage, `Alt+Left/Right`) tracked in DECISIONS-NEEDED N14.


## Nov 20: UI design set decisions N1-N22 applied (batch 12)
Docs only. Owner "take your picks" on `review/ui-design/DECISIONS-NEEDED.md` (22 items): recommendations applied with the clarifications recorded in `features/DECISIONS-ANSWERED.md` batch 12. Units 1,103 to 1,096; critical path 22.5 to 22.0 days (now through F29; the F26 engine chain ends at day 16.5); F26 47 to 43 launch units, F17 36 to 33.
| File | Patch |
|---|---|
| `features/F26-ui-shell-sync-engine.md` | launch scope (N1 C, N2), units U03/U05/U07/U10-U14/U17-U20/U22/U34/U37/U38/U41/U43/U45 edited, U24/U35/U36/U40 moved to new 10.1 deferred table, F17-U31 added as U13 dependency, RULE-23/24/25/27/31 notes, `storage` attribute, 8.3/8.6a/8.8 launch notes, 9.4 embedded deep links, `custom_theme` reserved, new settings in R-F26-1 |
| `features/F17-notifications-realtime.md` | U31 sequenced before F26-U13, U37 head pointer (`GET /v1/sync/head`, S to M), U38 deps, U32/U36/U39 moved to 10.1 deferred table, head-pointer note in the poll section |
| `features/F23-dashboards-analytics.md` | rule 28 per-token cache, per-widget timeout, rate limits; U15 acceptance; R-F23-6 two settings |
| `features/F27-infra-deploy-observability.md` | 6.7 poll cost recomputed at 5 s (leftover), `poll` row, I35 dependency on deferred F17 push unit removed |
| `adr/003-ui-embedding.md`, `adr/012-ui-sync-engine.md` | ADR-003 alternatives table, both Accepted; ADR-012 scope decision C in the Decision section |
| `design-system.md` | anchor rule and three font steps (1.5), 44 px, palette corrections and CI contrast, no user custom themes, library choices for DnD/charts/diff (N11), new 5.37 mock-proven layers and component layering, D-ds-24 |
| `08-keyboard-shortcuts.md` | Mod+K and Mod+Enter resolved, editor link `Mod+;` then `L`, checklist `Mod+;` then `X`, generated-tables and per-platform bindings section |
| `ui/README-ui-set.md` (new), `ui/preferences.md`, `ui/responsive-pwa.md`, `ui/shell.md`, `ui/dashboards.md`, `ui/admin.md`, `ui/admin-*.md` (9) | set-level page, launch slice, pattern notes, post-launch marks |
| `browser-database.md` | setting `sync.manual_conflict_after_minutes` |
| `spikes/SL1-dnd-library.md`, `SL2-charts-library.md`, `SL3-diff-library.md`, `spikes/README.md` | one-day library spike briefs (not run) |
| `review/ui-design/DECISIONS-NEEDED.md`, `RESOLUTION.md`, `MOCK-TODO.md` (new) | all items marked resolved, follow-ups, mock to-do (code not edited) |
| Rebuilt | see the entry totals in `HANDOFF.md` section 3 |
Open follow-ups: (`user_prefs.theme` CHECK follow-up resolved Nov 20, see below); spikes SL1-SL3 not run; `Mod+;` layouts unverified; Windows/Linux alternatives for three bindings; F27-I35 deferral; owner TBD numbers; admin spec text slimming.

## Nov 20: N4 follow-up (theme CHECK, user custom themes extension path)
Docs only. `data-model/03` 3.34 (`theme` CHECK without `custom`, `custom_theme` reserved, extension path note) and registry row `ui.user_custom_themes` (default off); `design-system.md` 3.1 new "Extension path: user custom themes"; `ui/preferences.md`, `i18n-keys.md` (`prefs.theme.custom` marked reserved), `features/F26-ui-shell-sync-engine.md` PrefsValues comment, `features/DECISIONS-ANSWERED.md` batch 12 addendum. Registry key count +1. Rebuilt db, work units, catalogs, mock hub.

## Nov 20: batch 13 applied (keys, archive tiering, sizing)
Docs only. See `features/DECISIONS-ANSWERED.md` batch 13.
| File | Patch |
|---|---|
| `08-keyboard-shortcuts.md` | binding rule "never override browser/OS defaults"; leader `Mod+;` to `Mod+Shift+Space`; eight replaced Linear bindings; conflict table rewritten; new "Layout check" section with the manual checklist |
| `tools/keymap-layouts/layout-test.mjs` (new) | synthetic layout fixture test, 301 assertions |
| `features/F04,F05,F07,F08,F09,F10,F12,F13,F16,F24,F26`, `ui/*`, `design-system.md`, `catalogs/permissions.md`, `catalogs/events.md` | key renames applied by script (`Mod+;` to `Mod+Shift+Space` etc.) |
| `features/F30-archive-tiering.md` (new), `spikes/S12-archive-restore-latency.md` (new, brief), `spikes/README.md` | archive tiering feature, 15 units, spike S12 |
| `data-model/06` section 31 | `archive_manifests`, `archive_runs`, `archive_tombstones`, additive `issues` columns, trigger, indexes (364 tables) |
| `jobs-and-schedulers.md` 4.9a, `pricing-and-cost-model.md` 2.6, `16-editions-and-plans.md`, `02-feature-catalog.md` | jobs (240 kinds), cost model (Neon vs S3, unverified), entitlement, catalogue |
| `catalogs/addenda/F30-permissions.md`, `F30-events.md` | `archive.manage`; five events (438 atoms, 815 events) |
| `browser-database.md`, `browser-db/spec.json`, `browser-db/build.py` | archive effect text, setting `archive.after_days`, D-BDB-16, projection rows 2,000 and 30,000 |
| `adr/012-ui-sync-engine.md`, `review/ui-design/DECISIONS-NEEDED.md`, `ui/README-ui-set.md`, `review/ui-design/MOCK-TODO.md` | sizing check, N23, owner numbers and assumptions, mock to-do rows 11-14 |
| Rebuilt | `tools/work-units/build.py` (1,111 units, 0 problems, critical path 22.0 d), `catalogs/tools/merge.py` (0 errors), `db/build.sh` (364 tables) and explorer test 29/29, `browser-db/build.py` and test 32/32 |
Open: manual keyboard-layout verification (U07), S12 not run, D-F30-3 body search of archived issues, N23.


## Nov 20 (SL1-SL3 library spikes)
Docs only. Reports `reports/SL1-report.md`, `SL2-report.md`, `SL3-report.md`; code `spikes-work/SL1..SL3`.
| File | Patch |
|---|---|
| `design-system.md` 4.4, D-ds-3, D-ds-24 | SL1 NO-GO: own DnD engine confirmed; render order and no native HTML5 drag rule |
| `design-system.md` 5.35, 7.5 `charts` row, D-ds-11 | d3-shape + d3-array + own scales, 12.2 KB gz measured; fill patterns; plot a11y structure |
| `design-system.md` D-ds-12 | own layered layout confirmed (0.6 KB gz); dagre rejected; elkjs needs licence decision |
| `design-system.md` 5.36, 5.37, 7.5 `diff` row | jsdiff engine with `maxEditLength` guard, `rowgroup` ARIA, own viewer, 9.4 KB gz |
| `features/F26` U45, `F29` 9.4 highlighting, `DECISIONS-ANSWERED.md` N11, `spikes/README.md` | verdicts and result text |
| Not applied (listed in reports): `reuse-architecture.md` FE-C15 (already own `SortableList`). The 2.4 palette fix, 5.24 cycle text and F29-U31 bullets were applied later the same day (see "SL follow-ups" below) |
| Work units | no unit size changed (savings 0 / 0.25 / 0.5 d not booked) |
Open (as of that pass; SL3b was run later and the palette decided, see batch 16 below): SL3b Shiki warm-up, real-pointer and screen-reader checks, owner decision on palette fix.

## Nov 20: D-F30-3 resolved (searching archived issues)
Docs only. Owner decision: archived issues are not full-text searchable at launch; stubs searchable by title, Draqen key and every external source id; admin chooses extra searchable fields in the migration wizard (`archive.stub_search_fields`). D-F30-6 (Plus and above) unchanged. See `features/DECISIONS-ANSWERED.md` batch 13 addendum.
| File | Patch |
|---|---|
| `data-model/06` 31.1, 31.6-31.11 and DDL fix-pass block | tables `issue_external_ids`, `issue_archive_search`, setting schema, invariants A6 and A7, migration `0042` (366 tables) |
| `data-model/03` registry | rows `archive.after_days`, `archive.restore_cache_ttl_s`, `archive.include_in_search_default`, `archive.stub_search_fields` |
| `features/F30-archive-tiering.md` | scope, API (`by-external-id`, `StubSearchFields`, `matched_on`, error codes), RULE-11 rewritten, RULE-21..24, UI rows, units U16..U18 (18 units, 23.0 days), D-F30-3 resolved, D-F30-6 note, D-F30-10, tests, metrics |
| `features/F21-import-sync-export.md` | R-F21-13, option `stub_search_fields`, RULE-57, wizard step `StubSearchStep`, units U35 and U36 |
| `features/F07-filters-search-views.md`, `features/F22-audit-retention-security-levels.md` | RULE-22 extended, search i18n keys, erasure of the excerpt |
| `ui/views-search-home.md`, `ui/admin-data.md`, `i18n-keys.md` | archived results, wizard step 4b, `archive` namespace (24 keys) |
| `jobs-and-schedulers.md` 4.9a, `catalogs/addenda/F30-events.md`, `F30-permissions.md` | job `archive.rebuild_stubs` (241 kinds), events `archive.stub_search_changed` and `archive.stub_rebuild_completed` (817), atom text |
| `browser-database.md`, `browser-db/spec.json` | archived stubs and source ids not synced; setting row; D-BDB-16 text |
| `spikes/S12-archive-restore-latency.md`, `spikes/README.md` | hypothesis H9 stub search latency, method step 5b, 1.75 days |
| `features/DECISIONS-ANSWERED.md`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `README-docs-index.md`, `02-feature-catalog.md` (AR5) | decisions and counts |
| Rebuilt | `db/build.sh` (366 tables, 5,196 columns, explorer 29/29), `tools/work-units/build.py` (1,116 units, 0 problems, critical path 22.0 d), `catalogs/tools/merge.py` (438 atoms, 817 events, 0 errors), `browser-db/build.py` (up to date), mock hub sync |
Open: S12 not run (H9 added), explicit owner confirmation of D-F30-6, N23, manual keyboard-layout verification (U07).

## Nov 20: N23 resolved and SL follow-ups applied
Docs only. Owner decisions: N23 keep C (sizing check confirmed); apply the three items the SL patch left open. See `features/DECISIONS-ANSWERED.md` batch 13 addendum 2.

| File | Patch |
|---|---|
| `review/ui-design/DECISIONS-NEEDED.md`, `RESOLUTION.md`, `adr/012-ui-sync-engine.md`, `ui/README-ui-set.md` | N23 resolved: keep C; ADR-012 sizing check "confirmed by owner" |
| `design-system.md` 2.4 chart palette, 2.2 table | amber `#C2890B`, cyan `#0DA1BD`, orange `#F7660D` (SUPERSEDED the same day by the final palette, batch 16; all >= 3:1 on white and on `#141517`); redundancy mandatory; contrast ratios from `tools/chart-palette/contrast.py` (new) |
| `design-system.md` 5.24 | cycle handling, long-edge dummy nodes, measured size, chunk wording |
| `features/F29-code-reviews.md` U31, U32, D-F29-8 | acceptance bullets (`maxEditLength` guard, `rowgroup` ARIA, no global listeners, fixtures), default highlighter Lezer or highlight.js-core |
| `features/F26-ui-shell-sync-engine.md` U05 | chart palette pairs in `contrast-pairs.json` |
| `review/ui-design/MOCK-TODO.md` | item 15 chart palette (no mock code edited) |
| `spikes/SL3b-shiki-cold-start.md` (new, not run) | Shiki warm-up and precompile follow-up |
| Rebuilt | `tools/work-units/build.py` (1,116 units, 0 problems, 0 file conflicts, critical path 22.0 d), `catalogs/tools/merge.py`, `npm run hub:sync` |
Open (as of that pass, since resolved: SL3b run, see batch 16): SL3b not run, real-pointer and screen-reader checks, manual keyboard-layout verification (U07), S12 not run.


## Nov 20 (SL1-SL3 follow-ups)
| File | Patch |
|---|---|
| `design-system.md` 2.4, `tools/chart-palette/cvd.py` (new), `review/ui-design/MOCK-TODO.md` 15 | final chart palette `#6D86CD #E1760F #2AA775 #BA2B57 #266D8B #8525F2 #D31B0C #8A9099`: >= 3:1 on white and dark, colour-blind dE >= 12 (was 1.7); supersedes the N19 values |
| `design-system.md` 5.36 Engine row, `features/F29` U31 | `keyOrder: 'ignore' (default) \| 'respect'` for JSON and config diffs |
| `features/F29` 9.4 highlighting row and U31, `design-system.md` 7.5 `diff`/`highlight` | SL3b: Shiki kept with ES2018 regex target, idle warm-up, plain text first; precompiled rejected |
| `spikes/README.md` | SL3b row; SL1 repeated runs note |
| Reports | addenda: SL1 (N=10, no verdict change), SL2 (real pointer p95 <= 6 ms; resize and legend toggle remount 10 to 35 ms at 100k x 8), SL3b report |
Open: manual device and screen reader checks (`spikes/MANUAL-CHECKS.md`).

## Nov 20, batch 14: one actor-column scheme (D-DB-3 b) and customer browser cache

| File | Change |
|---|---|
| `db/ACTOR-COLUMN-RENAME.md` (new), `db/check_actor_names.py` (new) | complete rename map (108 columns, 86 tables or objects), scheme, exceptions, DB-to-API mapping, grep proof |
| `data-model/01..06, 96, 98, 99` | columns, DDL, FKs (`fk_<table>_<col>`), indexes, RLS text, R21 lists and decision rows renamed; `issues.creator_id` -> `created_by_id` (R5 reworded); `doc_snapshots.created_by` and `control.fleet_migration_runs.started_by` (text) became polymorphic pairs; `notification_prefs.set_by`/`set_by_user_id` -> `set_by_type`/`set_by_id` |
| `features/F01..F29`, `ui/`, `diagrams/`, `adr/012`, `11-data-model.md`, `testing-strategy.md`, `16-editions-and-plans.md` | SQL snippets, OpenAPI mirrors and prose use the new names; event payloads and Linear-style API names unchanged |
| `jobs-and-schedulers.md` 11.6, `data-model/02` 8c | `reassign_user` column list |
| `db/DATA-MODEL-FIX-LIST.md`, `db/audit.py` | D-DB-1..9 resolved; drift pattern updated |
| `browser-database.md`, `browser-db/spec.json`, `browser-db/index.html`, F26 8.8, ADR-012 | customer members 5,000 issues, soft cap 25 MB (computed), D-BDB decisions marked |
Old column names in earlier entries of this log are historical and were not edited.

## Nov 20, batch 14 addendum 2: D-BDB-8 resolved, strict data rules (browser encryption at rest as a workspace policy)

| File | Change |
|---|---|
| `browser-database.md` (header, 2, 11-16, 19, 21), `browser-db/spec.json` (+ regenerated section 15, 17, 18, 20.1, explorer) | D-BDB-8 resolved (default none; option c under the policy); new section 16 (16.1-16.11: profile, key design, what stays readable, record format, unlock and offline relaunch, rotation and shred, server pointer, performance estimate, future hooks, limits); D-BDB-17 (strict values, proposal); settings rows `security.strict_data_rules`, `security.strict_local_storage`, `security.strict_key_rotate_days`, `sync.at_rest_encryption` (value `device_key`, was `session_key`); `meta[crypto]`; 5 telemetry counters; 5 failure rows; key handoff between tabs (section 12); test plan case list |
| `diagrams/A13-browser-database.md` | new section 8 (8.1 unlock sequence, 8.2 key lifecycle states); size budget renumbered to 9; Mermaid check 9 diagrams, 0 failures |
| `data-model/06` section 32 (new), 13.5a, 24.1, 24.6, 25, 26, DDL block | table `browser_store_keys` (1 table, 27 columns, 6 indexes, 3 FKs), registry contributions, invariants K1-K7, migrations 0043 and 0044; add-on key `strict_data_rules` |
| `data-model/03` 3.29.1 | rows `security.strict_data_rules`, `security.strict_local_storage`, `security.strict_key_rotate_days`, `sync.at_rest_encryption`, `sync.evict_closed_days`, `sync.cache_comments`, `sync.pii_mode`; idle wipe note; note 12 strict overlay stage |
| `features/F17` (header, 2.1, 4 YAML, 8.9a, 10, 11, 14), `features/F26` (RULE-51, U48-U51, appended reference), `adr/012` (appended paragraph) | API fragment (4 operations, 5 schemas), design, 4 F17 units and 4 F26 units, D-F17-9 |
| `ui/admin-workspace.md` 6a, `ui/admin-data.md` 3a, `i18n-keys.md` | toggle page and local data section spec; 77 keys, namespace `sync` |
| `catalogs/addenda/F17-events.md`, `F17-permissions.md` | 6 events, 2 amendments, plan key `strict_data_rules` (no new atom) |
| `16-editions-and-plans.md`, `pricing-and-cost-model.md` 2.7 and D-PRC-6 | plan gate Enterprise or add-on, price proposal 49 per workspace (**superseded Nov 20 by about 15 per user, configurable, owner-approved Nov 21**, see batch 15), cost about 0 |
| `spikes/S13-aes-gcm-segment-overhead.md` (new, not run), `spikes/README.md` | brief |
| Rebuilt | `db/build.sh` (367 tables, 5,223 columns, 593 FKs, 820 indexes, explorer 29/29), `tools/work-units/build.py` (1,124 units, 0 problems, 0 file conflicts, critical path 22.0 d, 1,370.0 session-days), `catalogs/tools/merge.py` (438 atoms, 823 events, 0 conflicts, 95 entitlement keys), `browser-db/build.py` (up to date, explorer 32/32), `render.sh --check A13` (9 diagrams, 0 failures), `npm run hub:sync` |
Open: S13 not run (all performance numbers for the enabled case are estimates), D-BDB-17 values, `crypto.subtle` and `CryptoKey` over `BroadcastChannel` on Firefox and WebKit unverified.


## Batch 15 (Nov 20): API docs review applied (D-01..D-19) and strict data rules pricing correction

| Doc | Change |
|---|---|
| `12-api-conventions.md` | top note (D-14), section 3 (X2 narrowed), section 6 idempotency scope and reveal-once (D-01), gate wording, section 7 codes, X2 and X3 resolved, section 21 |
| `features/F04-issues-core.md` | scope slice and non-goals; `client_id` (D-07); omit-not-placeholder rule, derived-values rule, actor-aware resolver (D-08); batch chunks and `NextSyncID` last (D-11); merge across customers (D-17); schemas fixed; 4.13 `issues.port` (U31 review); RULE-41 renumber; undo 24 h; 14.1-14.3 |
| `features/F19-webhooks-api-keys-oauth.md` | D-01, D-02, D-03, D-04, D-06, D-09, D-11, D-15, D-18 rules; labels table; units F19-28..30; tests; 14.1-14.3 |
| `features/F28-sdks-cli-mcp-explorer.md` | D-04, D-05, D-06, D-10, D-13, D-14, D-16; explorer token endpoint; units U36..U40; `draqen-ops`; 14.1-14.3 |
| `features/F00-platform-kit.md` | idempotency credential scope and `Withhold`; codes; open `Problem.code`; U56 |
| `features/F26-ui-shell-sync-engine.md`, `adr/012-ui-sync-engine.md`, `browser-database.md`, `browser-db/spec.json` | client-id to server-id map (8.4a, U52, amendment, `meta[idmap]`) |
| `data-model/01`, `02`, `06` | `oauth_auth_requests` (new), `oauth_grants/codes.audience`, `api_keys.kind='explorer'` + `session_id`, `allow_key_minting_via_api`, `team_key_aliases.reserved_only`, `issues.client_id`, `idempotency_keys.credential_ref/response_withheld`, `webhook_deliveries` encryption columns, `import_jobs.submitted_via`, `mcp_settings`/`mcp_usage_log` changes, migration `0046` |
| `features/F29-mock-coverage.md` | **not renamed** (H5 deferred: `draqen-mock-ui/scripts/hub-sync.mjs` names the path) |
| `adr/008`, `adr/010`, F02, F03, F25 | addenda and notes (visibility backstop, X10 pointer, escalation reuse, reserved keys, per-user add-ons RULE-55a) |
| Pricing | `strict_data_rules` add-on: flat 49 per workspace **withdrawn**; per user, about 15 per month, configurable, owner-approved Nov 21 (`pricing-and-cost-model.md` 2.7, 5.2, D-PRC-6; `16-editions-and-plans.md`; the batch 14 rows above are superseded) |

Counts: tables 368, columns 5,256, indexes 821, FKs 595; units 1,134, 1,378.0 session-days, critical path 22.0 days (16 units); atoms 438, events 823.


## Nov 20 batch 16: SL verdicts recorded, palette reconciled
| File | Patch |
|---|---|
| `design-system.md` 2.2 table row "chart yellow", 2.4 | N19 chart values superseded by the final palette; contrast recomputed by script (white: 3.53, 3.09, 3.05, 5.88, 5.76, 5.93, 5.34, 3.22; dark: 5.17, 5.92, 5.99, 3.11, 3.17, 3.08, 3.42, 5.68); non-text 3:1 note |
| `features/F26` U05, `F23` chart palette line, `review/ui-design/DECISIONS-NEEDED.md` N19, `RESOLUTION.md` D-1-40 and Z8, `MOCK-TODO.md` 15 | aligned to the final palette; `C2890B`, `0DA1BD`, `F7660D` marked superseded; status fixes kept |
| `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `spikes/README.md`, `DECISIONS-ANSWERED.md` batch 16 | SL1 NO-GO, SL2 charts GO-with-fallback, SL2 graph NO-GO, SL3 GO with guard, SL3b GO conditional, `keyOrder: 'ignore'`; stale "SL3b not run" and "Lezer default" text fixed (`SL3b-shiki-cold-start.md` header, SL-2 and SL-4 rows, PATCH-LOG notes) |
| Numbers | `build.py` 1,134 units, 0 problems, critical path 22.0 d; `merge.py` 438 atoms, 823 events, 0 conflicts; db 368 tables |
Open: incremental chart update (proposal), SL2 newer-chart-options research UNVERIFIED (HTTP 402), owner device checks, mock palette change.

## Nov 21: strict_data_rules add-on price owner-approved (D-PRC-6 resolved)
Docs only. UNVERIFIED/proposal marks on the about-15-per-user-per-month price replaced by "owner-approved Nov 21" in `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `pricing-and-cost-model.md` (2.7, 5.2, D-PRC-6), `16-editions-and-plans.md`, `F25` RULE-55a, `DECISIONS-ANSWERED.md`, this log. Competitor and market UNVERIFIED marks kept. Recorded in `DECISIONS-ANSWERED.md` batch 16 addendum. `browser-database.md`, F27 and the multi-company doc carried no mark on this price.

## Nov 21: owner decisions recorded (D-BDB-17 resolved)
Docs only. D-BDB-17 strict numbers marked "owner-approved Nov 21" in `browser-database.md` (16.2, settings row, D-BDB-17 row, status table), `browser-db/spec.json` (regenerated via `browser-db/build.py`), `data-model/03` (`security.strict_key_rotate_days`), `PLAN-FOR-REVIEW.md`, `HANDOFF.md`; estimates stay estimates. `HANDOFF.md` section 5 records the Nov 21 decisions (manual checks to build/test, GitHub private repos, Neon key Nov 22, Goldfish re-review before Wave 1, step order). Logged in `DECISIONS-ANSWERED.md` batch 16 addendum.

## Nov 22 batch 17: UI design review round 2 applied
Docs only. Owner "take your picks" on `review/ui-design-round2/DECISIONS-NEEDED.md` (D1 to D8) and the apply-now groups of `APPLY-PLAN.md`.
| File | Patch |
|---|---|
| `tools/pages-inventory/build.py`, `13-ui-pages-inventory.md` | five-item template sentence, no `(customer shell)` in route cells, TV row split, new rows (Strict data rules, Local data on devices, Sessions/devices, Organisations > Sharing, review settings routes, Archive), Tier column |
| `tools/work-units/build.py` | `DEFERRED_DOCS = {"F30"}`: F30 is not counted |
| `08-keyboard-shortcuts.md` | `Mod+;` to `Mod+Shift+Space`, `H` in inbox, K1 wording, legend, blank lines |
| `design-system.md` | `em` tokens (1.5), pointers 2.1, history deleted, one budget table (7.5), kit-only checklists, code blocks removed, text fixes |
| `features/F26-ui-shell-sync-engine.md` | D1 rule 2.3, 8.8, U13 (N23 size rule), tiers T1-T5 to 10.1; D2 stable key; D3 `blocked_auth`; D8 no scroll lock, no dashboard header adapter; client ids, inline engine, history tags, headings, tests and DoD, file trees and pseudocode, D-F26-5/6/7 |
| `features/F30-archive-tiering.md`, `features/F21-import-sync-export.md` | F30 after first release (1.5 entry criteria), F21-U35, U36 in 10.1 |
| `adr/008`, `adr/010`, `adr/012`, `browser-database.md`, `features/F00`, `11-data-model.md`, `features/F17` 10.1 | role list and status Accepted, wording, sizing check, idempotency key, "after first release" |
| `ui/*.md`, new `ui/data-access.md` | front page, 1b tiers, one shared Data access page, route and text fixes, Tier lines, blank lines |
| `features/DECISIONS-ANSWERED.md` | batch 17; `B13-` prefix on S1..S9 and A1..A4; pointers 2.1 |
| `00-vision.md`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `review/ui-design/*` | non-goals conflict flagged, counts, stale text |
| Numbers | `build.py` 1,114 units, 1,353.5 session-days, critical path 22.0 d (16 units), 0 problems; `merge.py` 438 atoms, 823 events, 0 conflicts |
Open for the API writer (done in batch 18): D2 clause in `12-api-conventions.md` section 6, F04 RULE-23, F04-U14, F04 checklist; F19 and F28 not touched. Not applied: `draqen-ui/size-limit.json` and `perf-budget.json` (A8, separate repo); the F02 role seeds were not checked against the 12-role list (`11-data-model.md` lists 8 built-ins).

## Nov 22 batch 18: API docs review round 2 applied
Docs only. Owner "take your picks" on `review/api-docs-round2/DECISIONS-NEEDED.md` (every recommended option) and all apply-now groups AN-01..AN-20 of `APPLY-PLAN.md`; also the D2 clause of batch 17 on the API side.
| File | Patch |
|---|---|
| `12-api-conventions.md` | rewritten to cross-cutting rules: source-of-truth note (doc normative until paste check), uniform workspace `403`, forward-only pagination, `x-write-envelope`, one idempotency key per logical mutation, ids-only replay and canonical hash, chunk atomicity, credential-kind matrix (7.1), tiered limiter and aggregate bucket, one visibility rule, minting; history moved to `features/DECISIONS-ANSWERED.md` |
| `features/F04-issues-core.md` | slices (`Slice` column, U37..U41 split halves, U36 backstop), viewer-computed counts, no rollups or demand at launch, generic `409`, `resolveVisible`, RULE-1 gaps, RULE-22/23/26/32/40/41, 4.7 chunks, `content_version`, core and fast-follow DoD, error list, YAML fixes and `x-slice` and `x-write-envelope` |
| `features/F19-webhooks-api-keys-oauth.md` | three slices and units F19-31..39, rotate is minting (`x-mints-secret`, `x-escalation-check`), `allow_webhook_create_via_api`, reference closure and 22-type matrix, stub delivery rows, symmetric internal enabler, offboarding, `ClaimDue()` ids only, shared payloads, queue-only dispatch, tiered limiter, no refresh grace, flags default off, ms timestamps, contract nits |
| `features/F28-sdks-cli-mcp-explorer.md` | slices and units U41..U47, MCP `include_restricted` and `include_internal` and facade, `/mcp` audience `mcp` only, `target_count` only, presets and separate customer-visible write tools, sandboxed iframe explorer, explorer token limits, `GET /v1/capabilities`, host binding, `incremental-sync.md`, ms `verify` sample, v1.0.0 scope |
| `features/F00-platform-kit.md`, `F05`, `F17`, `F26`, `F02`, `F23`, `S1` | idempotency store shape and U17 acceptance, new U57 oracle suite; `x-write-envelope` on F05 and F17 operations, `content_version` on `PUT /content`; route request R-F28-8; member-removal consumer note; hidden-count figure not launched |
| `data-model/01, 02, 03, 04, 06` | `webhook_policy.allow_webhook_create_via_api`; `issues.content_version`; `security.show_hidden_counts` default false; `webhooks.internal_enabler_lost_access`; new `webhook_event_payloads` (4.3a) and `webhook_deliveries.payload_ref`; `mcp_settings` +2 booleans; `mcp_usage_log` no `args_hash`; `idempotency_keys` resource and chunk columns; `workspace_aggregate` bucket kind |
| `adr/008`, `ci-cd.md`, `catalogs/addenda/F19-events.md` | one visibility sentence and fail-closed backstop; contract version tag plus CI artefact; reference-closure matrix (no new atoms or events) |
| `tools/work-units/build.py` | `Slice` column parsing and the CI rule (a unit may depend only on units of the same or an earlier slice; F04 core < ff, F19 {a, c} < b, F28 a < b < c; allow-list `SLICE_ALLOW` empty) |
| Numbers | `build.py` 1,137 units, 1,368.0 session-days, critical path 22.0 d (16 units), 0 problems, 0 slice violations; `merge.py` 438 atoms, 823 events, 0 conflicts; `db/build.sh` 369 tables, 5,275 columns, 822 indexes, 595 FKs, 29/29 explorer tests; `check_actor_names.py` 0 hits |
Not applied: the 35 `draqen-api/contract` fragments stay placeholders until the paste check (R2-X4); no code.

## Nov 22 batch 19: Goldfish round 3, triage A applied (data model 01, 02, 06, F06)
Docs and tooling only. Owner "take your picks" on every item of `review/round3/triage-a/DECISIONS-NEEDED.md` (DEC-1 to DEC-5, Q1 to Q10) and the `APPLY-PLAN.md` AN list, applied in plan order (mechanical items first).
| File | Patch |
|---|---|
| `db/ddl/0[1-6]-*.sql`, `db/ddl-check/check.py` | the six generated `ddl` fences moved out of the design docs (pointer left); all 21 failing statements fixed in place (duplicate index names removed in 01, 06 and in 03, 04, 05; `sync_id` and `issue_undo_entries` index; INST tables without `workspace_id`; `organization_grants` composite FK dropped; `import_bypass_grants` unique key; blank-type cells filled in 02, 03, 06); `ON DELETE` actions and member-row FKs added in 02. Scratch PostgreSQL 16 apply: **60 statements failing in the all-files harness before (21 in scope 01, 02, 06, plus 44 duplicates in 03 to 05 as triage A counted), 0 after** (525 statements) |
| `db/extract.py`, `db/build_explorer.py`, `db/explorer-src/app.js`, `db/build.sh`, `db/migrations_manifest.py`, `db/migrations-order.md` | reads `ddl/*.sql`; `FILES` (06 split files share domain 06); `**Tier:**` parse and explorer facet; sections under "Legal sign-off required" skipped; `INSTANCE_NO_WORKSPACE_ID`; `oauth_tokens` columns no longer leak into `oauth_auth_requests`; PK parsing of `issues` and `mcp_usage_log`; manifest (12 migrations) and its lint; PG16 apply step |
| `data-model/01` | header block (problem, goals, non-goals, alternatives, risks); 3.0.3 definer inventory; 4.5 roles, grants and RLS matrix; `roles_epoch` and per-subject `authz_epoch`; `draqen_authn` in 0006; `list_workspaces_by_id`; Q1, Q2, Q3; `auth_realms.verified_at`; users CHECK, `auth_signing_keys` nullable key, `role_permissions` key with `effect`; tier tags (27 launch, 10 GA, 8 later) |
| `data-model/02` | section 0 (problem, goals, design in brief); lock order table (3.1); three transition-table triggers; `issues.sync_id`; `issue_support` (3.6a) and `issue_stats` (3.6b); core index subset and review gate; roles instead of GUC flags; undo retention; erasure of events; tier tags (31 launch, 3 GA) |
| `data-model/06`, `06b` to `06e` | sections 28 to 32 split into four files (domain key 06 kept); roles and shorthand; `ops.next_sync_id` and lock order step 8; async audit sealer, `audit_payloads`; retention classes and 14.1 table; hold-aware drop and default partitions (14.3); `erasure_targets`, `notification_keeps` (14.5); `webhook_deliveries.entity_id`; outbox without tenant `SELECT`; support grants through definer functions; webhook "F19 normative"; migration collapse note; three tables cut until legal sign-off; tier tags (57 launch, 57 GA, 23 later) |
| `features/F06-workflow-fields-gates.md`, `features/F06b-fields-and-field-config.md` | F06a/F06b split (numeric ids kept, new F06-41), header sections and glossary, trim list, `extensions.failures[]`, status race (`FOR KEY SHARE`), Q6, Q7, Q10, AN-14 items |
| `features/F00-platform-kit.md`, `adr/011`, `adr/001` | units U58 to U71; roles wording |
| `tools/work-units/build.py` | `F06b-*.md` adds its units to feature F06 |
| `features/DECISIONS-ANSWERED.md`, `review/round3/triage-a/*`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `README-docs-index.md`, `glossary.md` | batch 19, statuses resolved, `HANDOFF-TO-B.md`, numbers, glossary |
| Numbers | `build.py` 1,152 units, 1,382.5 session-days, critical path 22.0 d (16 units), 0 problems; `merge.py` 438 atoms, 823 events, 0 conflicts; `db/build.sh` 372 tables, 5,262 columns, 812 indexes, 596 explicit FKs (459 composite tenant), 858 edges, explorer 29/29, Mermaid 34/34, DDL 0 errors |

## Round 3 triage B apply (Nov 22, batch 20)
| File | Change |
|---|---|
| `features/S1-issue-security-levels.md` | rewritten: one leak rule, 30-row leak matrix, launch slice, roles instead of flags, non-goals, alternatives, risks |
| `features/F05`, `F17`, `F21`, `F30` | R3B decisions, AB-01 to AB-15, standard sections, slice columns (F05, F17, F21, F26), new units F05-U31, U32, F21-U37 to U40 |
| `features/F04`, `F14`, `F15`, `F19`, `F22`, `F23`, `F26`, `F27`, `F29`, `F01`, `F02`, `F06`, `data-model/02`, `03`, `04`, `05` | handoff items (side tables, issue URL base, default level, retention matrix, webhook entity id, trim list, tier tags 03 to 05) |
| `catalogs/addenda/F31-*` | events `system.partition_default_used`, `erasure.completed`; permission mapping note |
| `diagrams/flows/FL13-admin-config.md`, `db/ddl/03-*.sql` | field requirement exemptions removed |
| `tools/work-units/build.py` | `after` slice and F17c, F26c excluded from the count; slice ranks for F05, F17, F21 |
| Numbers | 1,142 units, 1,369.5 session-days, critical path 22.0 d (16 units), 0 problems; `db/build.sh` 371 tables, 5,256 columns, DDL 0 errors; `merge.py` 438 atoms, 825 events, 0 conflicts |

## F00 interfaces synced after PR 1 reviews (Nov 23)
`draqen-api` PR 1 (F00-U00, frozen interfaces) merged to main at `76833b7` after two independent reviews (`review/pr1-f00-u00/RESOLUTION.md`, `REVIEW.md`, `REVIEW-2.md`). The code is the contract; docs aligned. No owner decision changed.

| File | Change |
|---|---|
| `features/F00-platform-kit.md` | 2.2 aligned: `idempotency` (Key, Claim, Handle{Claim,Replay,Checkpoints}, Extend, claim-taking Withhold/Complete/Release/Checkpoint, Options{Lease}, NewPostgres, errors, crash and resume protocol); `reqctx` without `Actor.Epochs`, new `db.TxInfo`, line 383 versus 390 clarification; `authz` epoch validation, `ErrNoTxContext`, `InvalidateActor`, `SnapshotLoader.Epochs`, deferred `Plan` terms; `events` staged `Emitter` (Emit stages, `Seal`, `SyncID() (id, sealed)`, no `UnitOpts.Bulk`, `ErrSealed`); `syncid.NextSyncID(ctx, tx, n)`; `queue` batch types, error-returning `Delivery` callbacks, SQS `Subscribe` unsupported; `tenancy` with `identity.*`; forward-only `Pagination`; `Cost.Total/Count`, `Items(n)` = n units; `apperr.Policy/Render`, `router.Deps.Problem`, `Code` prefix; `App.Files` removed (F05-U05); `authz_version` replaced by the epoch pair in the text; U17 crash and takeover matrix, U62 `NextSyncID`, U66 pair per transaction |
| `data-model/06` 9.4, 9.5 | `idempotency_keys.claimed_until` (lease), `generation` (fencing), checkpoint note on `chunk_results` (written before `next_sync_id`, no `sync_id`), takeover and release semantics, `last_sync_id` from `change_log`; 9.5 bulk-path wording |
| `features/F04-issues-core.md` | 4.7 resume protocol, F04-U14 acceptance |
| `features/F02-members-roles-access.md` | 2.2 note: `identity.Principal/Workspace/Membership` declared by F00-U00, `SnapshotLoader.Epochs` |
| `12-api-conventions.md` | section 7 `entitlement_required` default 403 (402 by instance config, X5 still open), section 8 `Items(n)` |
| `repo-layout.md`, `ci-cd.md` | module path `github.com/manish96170/draqen-api`, Go 1.26, bootstrap package path, anchored `/bootstrap` gitignore rule |
| `features/DECISIONS-ANSWERED.md` | batch 21: review rounds, M06 rejection, deferrals (Plan terms, module path and Go version, `App.Files`), X5 row |
| Numbers | units 1,142 (unchanged), 1,369.5 session-days, critical path 22.0 days (16 units), 0 problems; `db/build.sh` 371 tables, 5,258 columns (+2: `claimed_until`, `generation`), 810 indexes, DDL 0 errors, explorer 29/29; `merge.py` 438 atoms, 825 events, 0 conflicts; `hub:sync` 48 cards |

## Nov 23 2026: sync after Wave 1 batch 1 (batch 22)

| File | Change |
|---|---|
| `features/F00-platform-kit.md` | 2.2: `clock.WithContext`, ids without `iface.go`, `fracindex` 64-char limit; apperr codes +`key_minting_disabled`, +`account_banned`; `Forbidden` vs `ForbiddenExplained`; `GateInfo` OPEN note (M04, proposed, awaiting owner); `IsSystem` rule; constraint allowlist; `Idempotent` bool or `claim-only`; `ResponseSchemas` format; unknown `x-*` error; Internal response description quoted; 8.13 merged-YAML input, `catverify`, derived `Topics` (OPEN, proposed, awaiting owner); 16.2 additions (`TxOptions.Placement`, `ReadOnlyHint`, `Config.Router`, `Placement.Epoch` via `Resolve`, frozen minimal types); U42 card; new rows U72 (fanout freeze) and U73 (tenantcache freeze), deps added to U48 and U49 |
| `features/F08-list-board-layouts.md` | 8.2: `Try*` and `ErrTooLong` for callers |
| `features/F19-webhooks-api-keys-oauth.md` | `key_minting_disabled` is its own 403 code (line 151, RULE-25 text) |
| `features/DECISIONS-ANSWERED.md`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md` | batch 22, event count 825, Wave 1 status, open owner items |
| `build/WAVE1-BATCH2.md` | new: batch 2 proposal |
| Numbers | `build.py` 1,144 units, 1,370.5 session-days, critical path 22.0 d (16 units), 0 problems, 0 file conflicts; `merge.py` 438 atoms, 825 events, 0 conflicts; `hub:sync` 48 cards |

## Nov 23 2026: skip list and sequence tracker (batch 23)

| File | Change |
|---|---|
| `build/SKIP-LIST.md`, `build/SEQUENCE.md` | new: skipped, deferred and held-back items, spike gates and state, open owner decisions with proposed picks, waves and batches in order |
| `tools/work-units/skiplist.py` | new: regenerates the unit-based parts (skipped units, spike-gated units, report presence, critical path and levels); `--check` mode |
| `HANDOFF.md`, `README-docs-index.md`, `features/DECISIONS-ANSWERED.md` | links and batch 23 |
| Numbers | not changed: `build.py` 1,144 units, 1,370.5 session-days, critical path 22.0 d (16 units); skip list: 36 units, 41.5 days not counted; no spike verdict changed; spike reports present 11 of 17 briefs plus S11 missing |

## Nov 23 2026 (later): F00 batch 2 sync and batch 3 plan (batch 24)

| File | Change |
|---|---|
| `features/F00-platform-kit.md` | U05, U08, U25, U41, U56, U72, U73 rows: merged state, review additions, proposals awaiting owner; 2.2 `entities.yaml` format and `handler-no-authz` rule; settings registry path; 16.2 `fanout` default and `Result`, `tenantcache.MustKey`, batch 2 frozen additions (keybox `aad`, `Caps.Validate`, `router.Deps` fields); new rows U75 to U79 |
| `features/F27-infra-deploy-observability.md` | I47 row: merged state and open sign-offs |
| `portability.md`, `features/F17-notifications-realtime.md`, `features/F30-archive-tiering.md` | Keybox signature (`aad`) and the real method names |
| `12-api-conventions.md` | section 7: `setting_disabled` (403) row |
| `build/WAVE1-BATCH3.md`, `build/SEQUENCE.md`, `build/SKIP-LIST.md` | batch 3 plan, batch 2 done, O18 to O20 |
| `features/DECISIONS-ANSWERED.md`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `README-docs-index.md` | batch 24 |
| Numbers | `build.py` 1,149 units, 1,373.5 session-days, critical path 22.0 d (16 units), 0 problems; `merge.py` 438 atoms, 825 events, 0 conflicts; skip list 36 units, 41.5 days not counted |

## Nov 23 2026 (evening): F00 batch 3 sync and batch 4 plan (batch 25)

| File | Change |
|---|---|
| `features/F00-platform-kit.md` | U06, U09, U10, U12, U22, U48, U75 rows: merged state, review additions, proposals awaiting owner; U77 row batch 3 evidence; new rows U80 to U84; RULE-21 (`SET NOT NULL`); 8.6 lock key, roles and tokenizer; tenancy rule `workspace_inactive`; 2.2 `platform/db` (`Participating` pre-commit hook), `platform/events` (Unit on the Tx, envelope size), `platform/authz` (`Plan.Terms()`, fail-closed catalogue, expiry-bounded cache), `platform/router` (`Deps.Middleware`, `guardMW`), `platform/obs` (allow-list redaction, default Minimal); 16.2 batch 3 frozen additions and `tenantkms` `Revalidate`, shred fence |
| `ci-cd.md`, `diagrams/A09-environments-and-cicd.md`, `features/F27-infra-deploy-observability.md` | Migration role (`draqen_migrate`, `draqen_owner`), advisory lock as built (`hashtext('draqen-migrate')`), `SET NOT NULL` contract-only |
| `12-api-conventions.md` | Credential and endpoint matrix as enforced by U09; `workspace_inactive` |
| `data-model/06-automation-integrations-platform.md` | Outbox envelope bound measured on the full envelope |
| `build/WAVE1-BATCH4.md`, `build/SEQUENCE.md`, `build/SKIP-LIST.md` | Batch 4 plan, batch 3 done, H16 to H18, O21 to O24 |
| `tools/work-units/*`, `19-build-order.md` | Regenerated: 1,154 units, 1,377.5 session-days, critical path 22.0 days (16 units), 0 problems |
| Numbers | 438 atoms, 825 events, 0 conflicts; skip list 36 units, 41.5 days |

## Nov 23 2026 (night): Linear settings parity, menus and settings shell (batch 26; proposals awaiting owner)

| File | Change |
|---|---|
| `08-keyboard-shortcuts.md` | `O W` (Switch workspace) and `G S` (Settings) rows; conflict check rows for `G S`, `O W` and the rejected `Opt+Shift+Q` (Log out has no key binding) |
| `ui/shell.md` | 2.1 sidebar blocks; new 2.3 Menus (workspace, help, user; host-configurable help links) and 2.4 Settings shell (groups, planned placeholders, Your teams) |
| `ui/preferences.md`, `ui/admin.md`, `ui/admin-workspace.md` (1a), `ui/planning.md` (4a, Initiative mapping, fixed project statuses), `ui/admin-teams.md` (1a), `ui/admin-integrations.md` (6a: Applications, Asks, MCP connectors, Google Sheets), `ui/knowledge-docs.md` | Parity additions |
| `data-model/03-workflow-fields-config.md` | Settings rows `help.docs_url`, `help.contact_url`, `help.community_url`, `help.status_url`, `help.changelog_url` |
| `features/F26-ui-shell-sync-engine.md` | F26-U53, U54 (counted, S each), U55 (after, S); U21 acceptance |
| `features/F18-rules-engine.md` | Slice column added to the unit table; 9.6 AI and agents settings and Loops; F18-30 to F18-36 (after) |
| `features/F28-sdks-cli-mcp-explorer.md`, `F29-code-reviews.md`, `F17-notifications-realtime.md`, `F10-projects-roadmap.md`, `F05-issue-detail-collaboration.md`, `F21-import-sync-export.md` | 9.5 MCP connectors and F28-U48 to U50; F29 boundary; Pulse definition; Initiative note; F05-U33 to U35; F21-U41 to U43 (all after) |
| `glossary.md`, `07-linear-deep-dive.md`, `02-feature-catalog.md` | Linear and Jira naming table; Initiative is the Plans initiative level, not Epic; E5 note |
| `i18n-keys.md` | 39 keys (968 total): `shell` +31, `admin` +6, `prefs` +2 |
| `13-ui-pages-inventory.md`, `tools/pages-inventory/build.py` | Regenerated (100 mock rows); stale "no mock" rows removed; settings placeholders added |
| `review/linear-settings-parity.md` | Resolution column on all 58 rows, section 7 |
| `tools/work-units/*`, `19-build-order.md`, `build/SKIP-LIST.md`, `build/SEQUENCE.md`, `tools/work-units/skiplist.py` | Regenerated: 1,156 units, 1,378.5 session-days, critical path 22.0 days (16 units), 0 problems; skip list 53 units, 60.0 days; group `parity-later`; O25 |
| `features/DECISIONS-ANSWERED.md`, `HANDOFF.md` | Batch 26; handoff numbers |
| `draqen-mock-ui` (own repo) | Menus, side nav, `/settings`, `/settings/planned/:item`, keymap `G S` and `O W`, 152 tests, `smoke:settings`, hub card |
| Numbers | 438 atoms, 825 events, 0 conflicts; mock first load 159.5 KB gzip |


## Batch 27 (Nov 24 2026): hierarchy, Initiatives, admin tier deferrals, project statuses, parity gaps (docs only)
Owner decisions applied (see `features/DECISIONS-ANSWERED.md` batch 27; autopilot picks flagged there). `draqen-api` and `draqen-mock-ui` untouched (hub:sync output in the mock left uncommitted).

| File | Patch |
|---|---|
| `adr/015-work-hierarchy.md` | Status line (direction approved, refinements autopilot, initiatives GA counted and seats owner-approved), 5.3 initiative shape, section 12 applied list |
| `data-model/04-planning-views-content.md` | New 5.12 `project_statuses`, 5.13 `initiatives`, 5.14 `initiative_updates`, 7.4 `release_pipelines` (later); `projects.status` replaced by `status_id` and `status_category`, `projects.initiative_id`, `versions.pipeline_id`; settings keys; 4 tables, FKs and indexes in `db/ddl/04-planning-views-content.sql` |
| `data-model/02`, `03`, `01` | Same-team parent guard and move rule; Software blueprint epic off; settings `planning.*`, `pulse.*`, `team_defaults.*`; tier notes for deferred items |
| `features/F02`, `F10`, `F25` | Slice column added; deferrals tagged `after`; F10 scope, status category, units U-F10-34 to U-F10-44 |
| `features/F03`, `F04`, `F11`, `F17`, `F20`, `F21`, `F26` | New units F03-36, F04-U42 to U44, F11-32, F11-33, F17-U46 to U48, F20-U38, F21-U44; RULE-6, RULE-31, move endpoint (F04); notes |
| `catalogs/addenda/F10-permissions.md`, `F10-events.md` | 9 atoms, 18 events |
| `ui/planning.md`, `admin-workspace.md`, `admin-teams.md`, `preferences.md`, `reviews.md`; new `ui/admin-notifications.md`, `ui/admin-billing.md` | Specs |
| `multi-company-deployment.md`, `adr/013`, `16-editions-and-plans.md`, `pricing-and-cost-model.md` | Tier deferrals, no company layer, seat scope |
| `review/linear-settings-parity.md` | Observed facts in 58 rows, section 7a, section 8 |
| `tools/work-units/skiplist.py` | Groups `tiers-later`, `b27-later` |
After: `build.py` 1,159 units, 0 problems; `db/build.sh` 375 tables, 0 DDL failures, explorer 29/29, Mermaid 34/34; `merge.py` 447 atoms, 843 events, 0 conflicts.

## Batch 28 (Nov 24 2026): naming pass, Linear names first (docs only, proposals)
| File | Change |
|---|---|
| `glossary.md` | New "Names: Linear first" table (Draqen UI name, Jira alias, internal identifier, notes), Templates and Blueprints definitions, retired-names list |
| `tools/naming-check.py` (new) | Fails on retired user-facing names outside the allow-list; clean after this batch |
| `tools/pages-inventory/build.py`, `13-ui-pages-inventory.md` | Display-name overrides (Linear first) and the batch 27 table moved into the generator; regenerated |
| `ui/shell.md`, `ui/admin.md`, `ui/admin-*.md`, `ui/preferences.md`, `ui/planning.md`, `ui/issue-detail.md`, `ui/views-search-home.md` | Page names, nav lists (2.3, 2.4), titles; one Release; one Download apps entry; Profile and Security & access entries; Asks overview |
| `i18n-keys.md` | String values (Workspace security, Usage & limits, SLAs, Import & export, Members and permissions, Release term default, Download apps) |
| `features/F01`, `F02`, `F03`, `F07`, `F11`, `F17`, `F18`, `F19`, `F20`, `F21`, `F22`, `F24`, `F25`, `F26`, `F28`, `F29`, `F30`, `S1` | Names in prose and unit titles; F11 one Release; F21 Jira vocabulary and project template to Blueprint; F03 and `ui/admin-workspace.md` Blueprint or template rule |
| `02-feature-catalog.md`, `04-phases.md`, `08-keyboard-shortcuts.md`, `12`, `14`, `16`, `reuse-architecture.md`, `testing-strategy.md`, `multi-company-deployment.md`, diagrams, catalogs sources | Names |
| `review/linear-settings-parity.md` | The 8 "other name" rows now "name aligned", summary counts, section 9 |
| `review/ui-design/MOCK-TODO.md` | Row 16: mock strings to change (mock not touched) |
| Generated | `19-build-order.md`, `tools/work-units/*`, `build/*`, `catalogs/*.merged.*` regenerated (titles only) |
After: `build.py` 1,159 units, 0 problems; `merge.py` 447 atoms, 843 events, 0 conflicts; `skiplist.py` unchanged (72 units); `naming-check.py` clean; data-model and `db/` untouched, so `db/build.sh` was not run.

## Nov 24 2026 (later): F00 batch 4 sync and batch 5 plan (batch 29)

| File | Change |
|---|---|
| `features/F00-platform-kit.md` | U07, U11, U17, U18, U40, U52, U80, U82 rows: merged state, review fixes, proposals awaiting owner; U77 and U67 rows extended; U81 row corrected (file name, no `partition_registry`, `applied`); new rows U85 to U95; RULE-21 (partitioned unique, FORCE RLS on partitions); 2.2 `platform/db` (`TxFence`), `idempotency`, `events`, `usage`/`entitlements`, `authz` (permcat adapter, gate gap), `visibility` (`PinTeam`, `NewComposerWith`, audit per issue); 16.2 batch 4 additions |
| `data-model/06-automation-integrations-platform.md`, `01-identity-access.md`, `98-decisions-register.md`, `diagrams/A06-security-layers.md` | Partition and tenant unique rule, `partition_registry` owner, `consumer_inbox` claim and retention proposal, `idempotency_keys.applied` and generation token, `change_group_id` proposal, audit per issue (proposal) |
| `testing-strategy.md` | testkit and testdb as built, privileged-role refusal, tenant-bug-hiding rule, `draqen_migrate` |
| `build/WAVE1-BATCH5.md`, `build/SEQUENCE.md`, `build/SKIP-LIST.md` | Batch 5 plan, batch 4 done, H7, H9, H10, H16 to H18 updated, O26 and O27 |
| `db/*` | Regenerated by `db/build.sh` (375 tables, 5,347 columns; ddl-check 0 failures on PostgreSQL 16; explorer 29/29) |
| `features/DECISIONS-ANSWERED.md`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `README-docs-index.md`, `tools/work-units/*`, `19-build-order.md` | Batch 29; regenerated: 1,170 units, 1,385.0 session-days, critical path 22.0 days (16 units), 0 problems; 447 atoms, 843 events, 0 conflicts; skip list 72 units, 82.0 days |

## Nov 24 2026 (late): F00 batch 5 sync and batch 6 plan (batch 30)

| File | Change |
|---|---|
| `features/F00-platform-kit.md` | Rows U14, U19, U29, U55, U62, U76, U77, U81 (merged state, proposals; U29 not merged), U13, U16, U20, U63, U79, U88, U95 (batch 6 notes), U58 rewritten (roles migration, L, `20260101000500_roles_and_grants.sql`); new rows U96 to U99; as-built paragraphs in 2.2 `platform/db` (U55), `platform/pgtx` (U62), `platform/queue` (U14), `platform/ratelimit` (U19); 16.2 batch 5 frozen additions; 8.6, 8.10 (RULE-47: 60 s then 50 percent, replaces the five-minute text), 8.14 (lints fail closed); RULE-22 |
| `features/DECISIONS-FDOCS.md` | D-F00-5 marked superseded by RULE-47 |
| `features/F27-infra-deploy-observability.md` | `0000_roles` text, I02 split (SQL script to F00-U58), I25 and I71 notes |
| `data-model/06-automation-integrations-platform.md`, `06d`, `00-conventions.md`, `98-decisions-register.md` | U81 as built (15 relations, seeds, no grants), surrogate-id convention proposal D-conv-1, 13.8 bucket key conflict, 17.1 NULL-workspace flags, 25 placeholders, `rings` type proposal (prose only: 375 tables, 5,347 columns unchanged) |
| `ci-cd.md`, `testing-strategy.md` (new section 26), `jobs-and-schedulers.md` | Snapshot CI without a secret, lints fail closed, failing-fixture job, Docker rules, false-pass classes, group serialisation and load-failure policy, seed counts |
| `db/ddl-check/check.py` | removes its container with `docker rm -fv` (no leaked anonymous volume) |
| `build/WAVE1-BATCH6.md`, `build/SEQUENCE.md`, `build/SKIP-LIST.md` | Batch 6 plan (8 units, 7.0 days, roles migration first), batch 5 done (U29 held), H16 to H18 updated, O28 |
| `features/DECISIONS-ANSWERED.md`, `HANDOFF.md`, `PLAN-FOR-REVIEW.md`, `README-docs-index.md`, `tools/work-units/*`, `19-build-order.md`, `db/*` | Batch 30; regenerated: 1,174 units, 1,388.5 session-days, critical path 22.0 days, 0 problems; 447 atoms, 843 events, 0 conflicts; skip list 72 units, 82.0 days; `db/build.sh` 375 tables, 5,347 columns, ddl-check 0 failures on PostgreSQL 16 (542 statements), explorer 29/29 |


## Dec 5 2026: S9 local part run (docs-only, no ADR or feature doc edited)

| File | Change |
|---|---|
| `reports/S9-local-report.md` (new) | Local report of the tier-move spike: method, measured numbers per hypothesis H1..H13, role matrix, replica identity table, cut-over freeze table, findings F1..F9, doc changes required, proposal on ADR-013 and ADR-014 (status lines unchanged) |
| `s9-local/` (new) | SQL, scripts, Go harness and one JSON per run |
| `README.md` | Go/no-go row 9 (S9): "local part run", RDS/Neon/1M still PENDING |
| Not changed | ADR-013, ADR-014 (status stays Proposed), `multi-company-deployment.md`, F00, F25, data-model docs: the report lists the proposed edits for the integrator |

### Dec 5 2026 (revision 2, PR #19 review)

H7 re-run (the 15 mismatching lines were foreign-row lines of the pooled source, a comparison artefact; 10 clean runs 0 differences, 8/8 faults detected on independent clean targets); oracle extended (exactly-once row counts, commit-timestamp placement windows, negative control) and H6/H8/H9 re-run (21 cut-overs, 0 lost / 0 duplicate / 0 outside-window); cut-over and reverse-replication claims restricted to PG 16; drain clock bug (client clock) found and fixed; scripts scoped to `dqs9-` names and to their own run's objects. No ADR or feature doc edited.

### Dec 5 2026 (revision 3, PR #19 round 2)

Scripts made run-owned (unique `dqs9-<runid>-*` names, random ports, refuse existing names before touching anything, drop/remove only recorded resources, prefix guard in `common.sh` and `sql/setup_db.sh`); H1 evidence wording corrected (static 15-table + foreign-row check added, load runs cover 10 tables); exactly-once claim qualified to the marker row groups with a duplicate-application control; freeze ranges now include 1.685 s and 2.174 s; H7 artefact explanation softened and the old-style comparison reproduced and archived. No ADR or feature doc edited.

### Dec 5 2026 (revision 4, PR #19 round 3)

Strict ownership model for scripts and harness (create-and-record before any mutation, abort if a name exists, cleanup only of recorded objects, SRC/DST from the run's `.s9env` + record); report H1/H4/H5/H7 numbers aligned to the archived logs; unarchived 100k verify timing withdrawn. No ADR or feature doc edited.

### Dec 5 2026 (revision 5, PR #19 round 4)

Per-invocation moves (unique id in object names, own record file, cleanup only of that record, per-tenant lock), ports/hosts derived from recorded containers with port/host/identity flags rejected, connection-identity comment check, `ownership_tests.sh` and one H6-style re-run; numbers and verdicts unchanged. No ADR or feature doc edited.

### Dec 5 2026 (revision 6, PR #19 round 5)

16-hex move id and exclusive record creation, ownership recorded only on a successful CREATE, ownership test with random names and conditional cleanup (+ T7 record collision), trailing whitespace stripped; test log and one H6-style run regenerated. Numbers and verdicts unchanged. No ADR or feature doc edited.

### Dec 5 2026 (revision 7, PR #19 round 6)

Subscription/slot recorded only on a successful CREATE (exit status), harness-dropped objects marked `dropped` in the move record and skipped by cleanup, T7 sentinel created exclusively, new T8, move record archived; numbers and verdicts unchanged. No ADR or feature doc edited.

### Dec 5 2026 (revision 8, PR #19 round 7)

Per-invocation temp dirs (mktemp -d + trap) instead of fixed /tmp paths, verify.sh refuses overwrites, T8 removes only what it created; H7, H1 exactness and ownership tests re-run and re-archived; numbers and verdicts unchanged. No ADR or feature doc edited.

### Dec 5 2026 (batch 46)

ADR-014 and ADR-013 status lines changed from Proposed to Accepted per `reports/S9-local-report.md` (recommendation and its three conditions copied into the ADR-013 status line). No S9 numbers changed. D-MC-12 and D-MC-16 stay open until S11.
