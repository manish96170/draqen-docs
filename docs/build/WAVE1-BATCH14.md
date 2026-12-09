# Wave 1, batch 14: results of api #89, #90, #91, #92 and #94 (documentation only)

Written Dec 8 2026. Scope: record what merged in `draqen-api` after `08cf6e76`, what stays unwired, what is parked, and the open owner items. **This file changes no unit count.** Heads read with `git ls-remote`: `draqen-api` main `a1b6be37`.

## 1. Merged
| PR | Unit | Result |
|---|---|---|
| #89 | F00-U74 | Extension names normalised as decided in B48-1: canonical `x-permissions`, `x-cost`, `x-entitlement`; an allow-list; a validation walker with a position table. The aliases (`x-rate-limit-cost`, prose `x-rate-cost`, `x-atom`) and `x-rate-limit` are rejected on purpose. |
| #92 | F00-U113 | `PgSource` (Postgres `flags.Source`) reads `feature_flags` through the `feature_flags_effective` view (effective-row semantics). `Load(uuid.Nil)` in a workspace-bound actor context fails closed with `flags.ErrWorkspaceActor`. **Not wired** into a binary. |
| #91 | F00-U116 | SQS DLQ recorder `adapters.DeadRecorder`. It trusts IAM-restricted producers; the workspace must exist and be active; error classes use fixed codes; delivery is at least once. **Not wired:** `cmd/worker` still returns `ErrNoDeadRecorder`. Deployment needs `ReportBatchItemFailures`, `maxReceiveCount` equal to `MaxReceive`, and a visibility timeout longer than the invocation timeout. |
| #94 | F00-U118 | Module consumer registry: `App.RegisterConsumer`, a sealed registry, a spill resolver bounded by `events.MaxSpillBytes` (64 MiB), `ErrPayloadTooLarge` and `ErrPayloadCorrupt` as permanent failures, and a tick-jobs republish dispatcher in SQS mode. `OnCatchUp` and `CatchUpDue` are **still not wired**. |
| #90 | security fix | Contract merge tool: `x-internal` operations and internal-only schemas could reach the public file through `$ref` path items, YAML merge keys and aliases, encoded refs and payload `$ref`. One position-table walker now decides. Fail-closed codes: `E_YAML_MERGE_KEY`, `E_YAML_KEY_NOT_PLAIN`, `E_INTERNAL_NOT_BOOL`, `E_INTERNAL_OVERRIDE`, `E_PUBLIC_UNPRUNABLE`, `E_REF_UNSUPPORTED` (`$dynamicRef`, `$anchor`, and local `#...` in URI fields such as `externalValue`, `externalDocs.url`, info URLs). The real contract is unaffected; outputs are byte-identical. |

Known limit of #90: a fragment-only URL such as `externalDocs.url: '#details'` is rejected, although OpenAPI 3.1 allows it (relative to the server URL).

## 2. Parked
api #93 (F00-U114 `LimiterStore`, draft). An independent review found six defects of the in-process bucket design: unbounded memory, usage lost on rollback, a mixed-workspace flush that wedges, a replay that counts twice, a hidden lock-order violation, and no accuracy across instances. Recommended direction: a migration with `SECURITY DEFINER` limiter functions that the app role runs inside the request transaction (the transaction-only counterpart of `PgStore`). That changes the row scope and probably its size (S to M). **Owner decision; no count change was made.**

## 3. Documentation corrections in this batch (wording only)
- F00-U74 acceptance named the legacy extensions as accepted; it now names the decided canonical names and states that the legacy names are rejected under B48-1.
- F00-U113 row said it reads "entitlement and settings tables"; flags live in `feature_flags` and are read through `feature_flags_effective`; the row now also says the server wiring is not part of the unit.

## 4. Process lessons
- Reviews took 3 to 9 rounds per pull request.
- CI timing flake: `internal/platform/obs` `TestReloadWithin60s`.
- GitHub Actions sometimes does not start on a push.
- staticcheck QF findings show only in CI, not in a local run.
- The OpenAI review model refuses prompts framed as adversarial attacks. Use neutral correctness-review wording.

## 5. Open owner items
1. U114 design (see section 2).
2. U113: the system path for a nil workspace (`Load(uuid.Nil)` fails closed for a workspace-bound actor; which actor may load instance flags is not decided).
3. U116: the trust boundary (IAM-restricted producers) and events without a workspace.
4. U118: SQS job messages carry a pointer payload `{v:1, job_id}` and the system role cannot read `jobs.payload`; the SQS-side runner is not part of the unit (counted later as F00-U120, batch 54). Review note: a spill above 64 MiB written earlier would now fail permanently; no such data exists.
5. **Proposal, not counted:** a wiring unit that connects `OnCatchUp`, `CatchUpDue`, `DeadRecorder` and `PgSource` into the `cmd/` binaries has no unit row today. Proposed as a new row for the owner to count; no row or count was added here.

# Part 2: results of api #95 and #96 (documentation only)

Heads read with `git ls-remote`: `draqen-api` main `51d287d2`. **No unit count or row changed.**

## 6. Merged
| PR | Unit | Result |
|---|---|---|
| #95 | F00-U117 | `migrate.Up` is the single code path for `dq migrate up`, the Lambda custom-resource profile (`DB_PROFILE=migrate`) and `MIGRATE_ON_BOOT`. The custom resource handles Create and Update only, with strict event decoding; Delete is a no-op that returns the incoming `PhysicalResourceId`. `MIGRATE_ON_BOOT` acts only on an explicit `true` in dev, local and test, and unsets the owner DSN afterwards. Runtime profiles refuse `DB_MIGRATE_DSN*` and any `PG*` environment variable. Runtime DSNs are parsed against an allow-list and verified after the pgx parse (no ambient `.pgpass`, certificate or host). |
| #96 | F00-U115 | S3 adapter `objectstore.Store` over `aws-sdk-go-v2` s3. Object lock COMPLIANCE or GOVERNANCE for configured lock buckets; every locked write is create-only (`If-None-Match: *`). SHA-256 checksum on every Put. Conditional conflicts (412, 409) map to `KindConflict`. Put cap 64 MiB (= `events.MaxSpillBytes`). Plain Put and Delete on a lock bucket keep a best-effort, non-atomic HEAD check, so **F27 must restrict writers under lock prefixes**. Legal hold and `presign_post` are unsupported. **Not wired:** `cmd/scheduler` still returns `ErrNoObjectStore`. |

Dependencies: four AWS modules added for #96; see `DEPENDENCY-LICENCE-AUDIT.md`.

## 7. Process lessons
- The model cyber filter refused a review prompt with credential-bypass wording. Use neutral configuration-hygiene wording, or the other model.
- Reviews took 3 to 4 rounds each.
- An empty commit re-triggers CI when Actions does not start.
- staticcheck and gosec findings appear only in CI, not in a local run.

## 8. What is unblocked and what is blocked
- **F00-U30 Floci e2e** needs real-server ports that are not there yet: `LimiterStore` is parked (api #93 draft, owner decision on a migration with `SECURITY DEFINER` limiter functions); `authz.SnapshotLoader` is owned by F02 and needs F02-48; and the wiring of `OnCatchUp`, `CatchUpDue`, `DeadRecorder`, `PgSource` and S3 into the `cmd/` binaries is not a unit row (proposed, not counted).
- F00-U108 to U111 stay held on F03-37.
- `draqen-ui` stays closed.
- The F07 and F08 first-release units and the feature docs of batch 50 follow the base units.

## 9. Open owner items (all of batch 14)
1. U114 design (section 2): `SECURITY DEFINER` limiter migration; row scope and size.
2. U113: which actor may load instance flags (nil workspace).
3. U116: trust boundary (IAM-restricted producers) and events without a workspace.
4. U118: SQS-side runner and the pointer payload (closed: counted as F00-U120, batch 54).
5. Proposal: a wiring unit for `OnCatchUp`, `CatchUpDue`, `DeadRecorder`, `PgSource` and S3 (not counted).
6. U117: F28-U19 says "no database import", but `dq migrate` links pgx.
7. U117: F00 section 11 says `MIGRATE_ON_BOOT` defaults to true in dev; the server acts only on an explicit `true` (fail closed; `dq dev` runs `dq migrate up` itself). Owner to confirm.
8. U117: the CDK Provider owns the ResponseURL response and the timeout margin against the advisory lock. The "schema unchanged on failure" guarantee holds per transactional migration file.
9. U115: F27 must restrict writers under lock prefixes (plain Put and Delete check is best effort).
10. U115: CI policy. The emulator conformance test uses the build tag `s3emu` because the vacuous-jobs guard treats integration-tagged files as making `integration-postgres` real. Owner or assistant to decide; later, add a tagged integration test before 2027-01-31 and the allow rows.

# Part 3: results of api #97 to #104 (documentation only)

Heads read with `git ls-remote`: `draqen-api` main `c71817cf` (part 2 was `51d287d2`). **No unit count or row changed** (1,259 units, 1,468.0 session-days).

## 10. Merged
| PR | Unit | Result |
|---|---|---|
| #97 | F00-U119 | Wiring. Catch-up (`EVENTS_CATCHUP`), the DLQ recorder as `OnDead`, `FLAGS_SOURCE=pg` through a system-pool path (migration `20260101000755_flags_system_read.sql`: exact `SELECT` grant on `feature_flags_effective` to `draqen_system`; `migrationlint` third window), `OBJECT_STORE=s3` with lock-bucket validation in the scheduler. The default `dq` build links no pgx; `-tags ops` adds `dq migrate`. `lockorderlint` budget raised 8M to 24M; four obs redaction helpers are acknowledged in `unanalysed.allow` (P2 follow-up: replace with a structural proof). |
| #98 | F00-U114 (redo) | Migration `20260101000757_limiter_tenant_functions.sql`: `SECURITY DEFINER` `ops.limiter_merge`, executable by `draqen_app`, bound to `app.workspace_id`. Receipts kept 35 days (34-day age bound). `APIStore` is a `TxStore`; `Engine.Attach` gives before-commit and on-commit hooks; new lock-order class `limiter`. #93 and #87 closed as superseded. |
| #99 | F24-02 | Glossary automaton (`internal/translation/glossary`). `Match` returns `([]Match, error)`; `ErrTooManyCandidates` cap `min(250000, 8*runes+64)`; equal-span dedup. |
| #100 | F18-03 | Smart-value engine (`internal/rules/smart`). `Provider.Lookup(ctx, path)`; `MaxInflightLookups` 32 process-wide; `SinkHTML` contract: text and quoted attribute values only; conservative opener rule; URL attributes need `urlencode` last and a safe static prefix; final-value scheme check in `Eval`. |
| #101 | obs test | Reload test determinism. A real race: the reloader released its in-flight flag after publishing. Ordering fixed, plus a test seam. |
| #102 | F00-U120 | SQS jobs pointer runner. Migration `20260101000758_jobs_claim_by_id.sql`: `SECURITY DEFINER` `ops.claim_job_by_id` for the system role, token-fenced like U14, payload only to the claimant, tenant from the job row. `tick-jobs` publishes only due jobs; requeue, nack and release clear `dispatched_at`; the scheduler runs `tick-reap` every minute in SQS mode and Platform refuses `tick-jobs` without it. `JOBS_SQS_POINTER` is off by default and needs `JOBS_SQS_VISIBILITY_TIMEOUT` between the 5 min lease and 12 h. |
| #103 | F05-U02 | Markdown and email-HTML serialisers (`internal/richtext`, `service_markdown*.go`, `service_email_html*.go`). goldmark v1.8.7 (MIT) is a test-only dependency, recorded in `THIRD-PARTY-NOTICES.md`. |
| #104 | F24-04 | Segment extract and rebuild (`internal/translation/segment`). Unicode-aware URL, email, handle and hashtag protection; URL cap 8 KiB; limits 1 MiB per text node, 10,000 matches per rule, 2 MiB per document, 20,000 nodes, depth 32. `ValidateBlock` and `RequireText` helpers. |

## 11. Contracts later units must keep
- **F24-13** must pass `clock.System()` to `ValidateRegex`.
- **F18-08** must keep its concurrency below `MaxInflightLookups` (32, process-wide).
- **F18-06** must call `SinkErrors` for HTML params.
- **F05-U37** needs a resolved Markdown variant: `ToMarkdown` has no resolver parameter (owner decision).
- **Limiter use (U114):** `Attach` must be the first call in a read-write tenant transaction.

## 12. Follow-ups (none counted)
1. U119: replace the `unanalysed.allow` acknowledgements with a structural proof (P2).
2. U114: a fresh instance admits from an empty local bucket until its first write transaction; global buckets are not persisted in the api profile; `PgStore` and `APIStore` taking locks in opposite order could deadlock.
3. F24-02: none beyond the contracts in section 11.
4. F18-03: the strict test model against static hosts containing `:` or `@`; a template that ends inside an open URL value is accepted at publish and fails at every evaluation; `srcset` is refused wholesale.
5. U120: `TestDefinerFunctionsReadingJobsPayloadFilterThemselves` guards the obvious case only (follow-up: a `pg_catalog`-based dbtest). The dedicated `run_at` index was dropped (a `notx` migration limitation): add a partial index on `run_at`. The producer IAM policy is the trust boundary.
6. F05-U02: marks CommonMark cannot express are dropped; panic recovery catches all panics (narrow it).
7. F24-04: other schemes (`ftp:`, `tel:`, `file:`, `//host`) are not protected (owner question: add `ftp:`, `tel:`, `sms:`?); RULE-16 deviation: `image.alt`, `link.title` and table captions are not translated; XML unescape decodes `&quot;`, `&apos;` and numeric references, which changed one F24-01 `TestEscape` assertion.

## 13. Process lessons
- The OpenAI reviewer models refuse prompts about injection or credentials with a `cyber_policy` error. Use neutral correctness wording, or the default model.
- Reviews took 2 to 5 rounds per pull request.
- Many pull requests needed an empty commit or a merge of main to start Actions.
- golangci-lint, staticcheck and gosec findings (QF, G602, G101) appear only in CI, not in a local run.
- A fixer session must not push when a fuzz or soak run failed.

## 14. Next READY units (api side, proposal for the owner)
Method: units of `work-units.csv` on the api side whose prerequisites are all built (built = named in a `draqen-api` main commit), not blocked by an owner decision and not held on F03-37 or F02-48. Check each against main before starting (the built set comes from commit text, not from a status column).

| Unit | Size | Conflict surface | Note |
|---|---|---|---|
| F24-03 Protect, Restore, validate, retry | M | `internal/translation/glossary/{protect,restore,translate_segment}.go` | F24-01, F24-02 and F24-04 are built; use the segment helpers; pseudocode 8.4 verbatim |
| F18-04 Registries (triggers, actions skeleton, namespaces) and `/rules` registry route | S | `internal/rules/registry/*`, `internal/rules/http/registry.go` | F18-02 and F18-03 built; no overlap with `internal/rules/smart` |
| F24-05 Provider interface, registry, errors, chain and breaker | S | `internal/translation/providers/*` | disjoint from F24-03 (other directory) |
| F00-U69 `audit_payloads` writer and retention matrix test | M | `internal/platform/audit/payload.go`, matrix test | **READY once F00-U110 is built (updated Dec 8 2026, batch 55):** the owner answered section 15 ("take all recommended"), so the values are decided (provisional until counsel review, B50-9); it still needs the tables of U110 (edge U110 added, same date); U64 is built |

The four share no files. Not proposed: F02-48, F03-37 and the other base migration units (owner order), F28 SDK units (UI closed), and units whose tables are not yet migrated.

## 15. Retention values: owner decision (answered Dec 8 2026, batch 55)
**Answered Dec 8 2026:** the owner replied "take all recommended" to R1 to R10; every recommended answer below is adopted (`features/DECISIONS-ANSWERED.md` batch 55). The wording below is the analysis as written before the answer and is kept as the record. All numbers stay provisional until counsel review (B50-9) before a hosted launch.

Written Dec 8 2026 after the implementer of F00-U69 stopped. **Docs analysis only: no retention value is changed in `data-model/06`, the unit tables or the seeds until the owner answers.** The only edit made with this section is the dependency below.

### 15.1 Plan gap (count-neutral fix applied)
U69 says the class table of `data-model/06` 14.1 must equal the seeded `retention_targets`. Those tables (`retention_targets`, `retention_policies`, `purge_runs`) are created by F00-U110 (`<ts>_retention.sql`), which was not a prerequisite of U69. **Assistant proposal for awareness (precedent B47-5), applied:** edge `F00:U69 -> F00:U110` in the F00 unit table. Result of `build.py`: 1,259 units, 0 problems, 1,468.0 session-days, **critical path unchanged (28.5 days, 19 units)**. Generated files changed for real: U69 moves from level 6 to 9 and U70 (its dependant) from level 7 to 10, so the level tables of `19-build-order.md` shift; no unit is added or removed. A run without the edge flips two tied critical-path members in the JSON (non-deterministic noise, reverted, not committed).

### 15.2 What the code does today (`draqen-api` main)
- `consumer_inbox` is partitioned daily; the claim function `ops.claim_consumer_inbox` treats a claim younger than **48 hours** as a duplicate (migration `20260101000650_consumer_inbox_window.sql`).
- **No purge or partition-drop job exists** (U67 is not built; `system.partitions` is text only). So no row of `consumer_inbox` is purged today and no retention value is enforced for any class. The only guard is a test (`eventqueue/inbox_retention_dbtest_test.go`) that pins the rule a future job must follow: drop a daily partition only when its **upper** bound is at least the retention old, so a row lives between 48 and 72 hours with a 2-day retention.
- The migration comment requires window <= retention. With 2 days the window (48 h) equals the guaranteed minimum life, which is enough; it leaves no room to widen the window.
- Separate fact: `ops.limiter_merge` receipts are rows of `idempotency_keys` with `expires_at = now() + 35 days` (U114), while the key class says 24 h (see 15.3, item 9).

### 15.3 Every retention class in the docs, with all values found
Sources: A = 14.1 table (DEC-3, later: it states it reverses older settings), B = 24.4 (R18 contribution, earlier), O = other docs or code. `fixed` = not workspace-configurable. Rows marked **CONFLICT** need an answer.

| Class | A (14.1) | B (24.4) | O | Status |
|---|---|---|---|---|
| `webhook_deliveries`, `webhook_event_payloads` | M, 90 d fixed | 30 d, mode C | 30 d, policy range 7 to 90: 06 section 5 table text, F19 RULE-19, 06b 28.13.2, `db/tables`, events.md D-evt-9; succeeded payload blanked after 7 d by workspace policy `webhook_payload_days` | **CONFLICT** (1) |
| `incoming_webhook_receipts` | M, 90 d fixed | 30 d, mode C | 30 d in 06b 28.13.2; F18 section 12: drop > 90 d; generated reference matrix: "dies with the parent" | **CONFLICT** (2) |
| `integration_event_receipts` | M, 90 d fixed | 14 d, mode S | 14 d in 06 5.3 and 06b 28.13.2; generated matrix: "dies with the parent" | **CONFLICT** (3) |
| `consumer_inbox` | S, 2 d | 3 d, mode S | 2 d in 06 9.7 (owner decision Dec 4, U85) and F22 RULE-34a; the U80 note records 2 vs 3 as open; code window 48 h, no purge job | **CONFLICT** (4) |
| `rule_runs`, `rule_run_actions` | M, 90 d fixed | 90 d, mode C | 90 d in F18, events.md, 06b; dry-run rows 30 d (`rules.dry_runs`, F18 RULE-30, 24.4 F-docs row, mode S) | values agree; **mode label CONFLICT** (5) |
| `notification_deliveries`, `mcp_usage_log` | M, 90 d fixed | `mcp_usage_log` 90 d (F28, S) | 06b 90 d | agree |
| `outbox` | S, 7 d | 7 d after relay, S | 06 outbox table text: daily partitions dropped 7 d after the last row was relayed | agree (basis differs: after relay; a matrix test must say which) |
| `change_log`, `sync_log` | S, 30 d | 30 d, S | events.md 30 d | agree |
| `notifications_read` | L, 60 d, **configurable** 7 to 730 (setting `retention.notification_days`) | 60 d, C | events.md D-evt-9 says 90 d (older; D-auto-7 resolved 60 on Nov 17) | stale text only (10) |
| `notifications_unread` | L, 365 d fixed (partition drop at 13 months) | 365 d, C | D-auto-7, 14.4: 365 d | label CONFLICT (5); 365 d row rule vs 13 month partition drop is by design |
| `audit_log`, `audit_payloads` | L, plan `audit.retention_days`, configurable 30 to plan limit | audit_log: plan, C | F22 RULE-34a and `db/tables`: `audit_payloads` also has its own setting `audit.payload_days` (default = the log) | **CONFLICT** (6): second knob not allowed by "only two knobs" |
| `deleted_items` | batch, 30 d, configurable 1 to 365 (setting `issues.trash_retention_days`) | 30 d, C | aliases `issues.trash`, `planning.trash`, 05 `*_deleted` (30 d) | agree; but breaks the "only two knobs" sentence (5) |
| `closed_issue_archive` | batch, off, configurable 30 to 3650 | off, C | | agree; breaks the "only two knobs" sentence (5) |
| `email_raw` | via setting `retention.email_raw_days`, 180 d, admin-configurable (14.1 prose, 14.4) | 180 d, S with T | 05 | breaks the "only two knobs" sentence (5) |
| `export_files` | batch, 7 d fixed | 7 d, C | F21 RULE-53: "7 days (`export_files` retention, configurable)" | **label CONFLICT** (5) |
| `import_logs` | batch, 180 d fixed | 180 d, C | | label CONFLICT (5) |
| `sync_errors` | batch, 90 d fixed | 90 d, C | 06b 90 d | label CONFLICT (5) |
| `translation_cache` | batch, 90 d idle, fixed | 90 d idle, C | | label CONFLICT (5) |
| `channel_route_posts` | batch, 180 d fixed | 180 d, C | 06 channel route posts text: 180 d | label CONFLICT (5) |
| `import_source_files` | batch, 30 d after job finish, fixed | 30 d, **C** (F-docs row) | F21 | label CONFLICT (5) |
| `jobs` | not in 14.1 | 1 d succeeded / 14 d failed, C | 06 jobs table text, 06b | label CONFLICT (5) |
| `idempotency_keys` | not in 14.1 | 24 h, S | 06b 24 h; U114 receipts of scope `system` use 35 d (`expires_at`) | **CONFLICT** (9) |
| `usage_counters` 25 months; `api_usage_hourly` 35 d; `rule_delays_resolved` 30 d; `audit_verifications` 2 y; `reminders` 90 d after fired; `notification_digests` 90 d | not in 14.1 | as listed, S | 06b same values | agree (generated reference matrix says `api_usage_hourly`, `idempotency_keys`, `sync_errors`, `translation_cache` live "for the life of the workspace": mechanical defaults, not decisions; see 15.5) |
| 01 `identity.invitations` 180 d, `access_requests` 2 y, `elevations` 2 y, `role_assignments` 2 y, `view_as` 1 y, `api_keys` 1 y, `sessions` 90 d, `shares` 1 y, `access_reviews` 2 y (up to 7 y), `users_gc` 180 d | not in 14.1 | S; `access_reviews` C | | label: `access_reviews` C (5) |
| 02 `issues.undo_entries` 24 h, `drafts` 30 d, `text_versions` thinning, `comment_bodies` 30 d after delete, `files.deleted_objects` 7 d, `files.pending_orphans` 24 h, `external_refs.old_key` 1 y; `issue_events.detach` off | not in 14.1 | S; `issue_events.detach` C | | label: `issue_events.detach` C (5) |
| 03 `config.drafts` 30 d, `versions` last 50 + 12 months, `status_deletion_plans` 2 y, `field_change_jobs` 1 y, `field_change_backups` until the rollback window ends | not in 14.1 | S | | agree |
| 04 `planning.*` (events keep, project_snapshots active + 2 y, cycle_completion_items 30 d, share_links 90 d after expiry, view_versions 50 or 30 d, view_subscription_seen 90 d, recent_items 100 per user and 90 d, recent_searches 20 per user, dashboard_schedule_runs 90 d, report_files 30 d), `analytics.rollups` 800 d, `docs.updates` 24 h, `docs.snapshots` newest 2, `docs.versions` 7 d / 90 d daily / monthly, `kb.articles_trash` 90 d, `kb.search_log` 180 d, `kb.feedback` 2 y, `kb.deflections` 365 d | not in 14.1 | S | | agree |
| 05 `email_quarantine` 30 d, `csat_*` 2 y, `customer_merges` 1 y, `sla_overrides` 2 y, `template_usage_daily` 400 d, `email_suppressions_released` 1 y, `holidays_past` 5 y, `email_loop_state` 24 h | not in 14.1 | S | | agree |
| F-docs: `auth.refresh_tokens` 30 d after expiry, `auth.challenges` 1 d, `rules.dry_runs` 30 d, `planning.bi_credentials` 180 d (revoked), aliases | not in 14.1 | S | | agree |
| `sync_tombstones` (client delete markers) | not in 14.1 | not in 24.4 | F22 R-7 and F22 section 6: 90 d; F26 RULE-17: 35 d (change_log 30 d + margin) | **CONFLICT** (7) |
| `workspace_addons`, `docs_editor_seconds` | | life of workspace / 25 months | | agree |
| F30 archive copies | | | non-current object versions at most 30 d, backups at most 35 d: proposals, counsel sign-off (R3B-R1, B50-9) | not a `retention_targets` row; counsel item (8) |

### 15.4 Recommendations and the questions for the owner
Principle behind every recommendation: **14.1 is authoritative where it names a key.** It is the later text (DEC-3, a binding owner batch; it says in so many words that it reverses the earlier 365-day `rule_runs` and 3 to 90 day `webhook_deliveries` settings), the U69 test compares exactly that table, and one drop rule per partition family is only possible if the class value is one number. 24.4 (R18) keeps the earlier contributions and should shrink to keys that 14.1 does not name. Legal: B50-9 sends the retention numbers to counsel **before any hosted launch**, so every number below is provisional until then and counsel may only shorten them; no answer here is a compliance claim.

| # | Question for the owner | Recommended answer and reasons |
|---|---|---|
| R1 | `webhook_deliveries` and `webhook_event_payloads`: 90 d fixed (14.1) or 30 d (24.4, F19, 06b, events.md)? | **90 d fixed.** DEC-3 reversed the 7 to 90 day setting on purpose; the two tables share one monthly partition family with `rule_runs`. Cost: bodies (encrypted) live 60 days longer; counsel may later request a shorter fixed value for the family. Fix F19 RULE-19, 06 section 5 text, 06b, events.md D-evt-9 and `db/tables` in the PR that applies the answer. |
| R2 | `incoming_webhook_receipts`: 90 d fixed or 30 d? | **90 d fixed**, same family as `rule_runs` (F18 already drops at more than 90 d). Remove the "30 d, mode C" entries. |
| R3 | `integration_event_receipts`: 90 d fixed (14.1) or 14 d (24.4, 06 5.3, 06b)? | **90 d fixed.** Dedupe is done by `idempotency_keys` (24 h), so the receipts are diagnostic only and a shorter value gains little; a 14 d rule would need a batch-delete job outside the monthly M family. If the owner prefers data minimisation, answer 14 d and move the key out of class M (new job, one more row to seed). |
| R4 | `consumer_inbox`: 2 d (14.1, 06 9.7, F22, owner decision Dec 4) or 3 d (24.4)? | **2 d.** Already decided on Dec 4 (U85) and built as a 48 h window; with the upper-bound drop rule a row lives 48 to 72 h, so a 48 h window is always covered. 3 d is only needed if the window is later widened beyond 48 h (then change both together). Close the open note on U80 (M01 retention days) and correct 24.4. |
| R5 | Which targets are workspace-configurable? The row says "only `notifications_read` and `audit_log`", yet 14.1 itself marks `deleted_items`, `closed_issue_archive` and `email_raw` configurable, and 24.4 marks about 15 keys `C`. | **Keep two retention-policy knobs (`notifications_read`, `audit_log`) plus three named, setting-backed or feature-backed exceptions: `deleted_items` (setting), `email_raw` (setting), `closed_issue_archive` (archive action).** Every other `C` in 24.4 becomes `S`: `webhook_deliveries`, `incoming_webhook_receipts`, `rule_runs`, `notifications_unread`, `export_files`, `import_logs`, `sync_errors`, `translation_cache`, `channel_route_posts`, `jobs`, `import_source_files`. Open: `identity.access_reviews` (up to 7 y) and `issue_events.detach` are product switches; keep them `C` as named exceptions (rec). The U69 matrix test then asserts the set `is_workspace_configurable = true` equals this list of five plus those two; the U69 acceptance sentence must name them. Also F21 RULE-53 "configurable" for `export_files` is wrong under this answer. |
| R6 | `audit_payloads` has a second knob `audit.payload_days` (F22, `db/tables`), against "only two knobs". | **Drop the second knob:** `audit_payloads` follows the `audit_log` policy (14.1 already pairs them in one row, and partitions share the drop rule). Erasure of personal fields is the `erasure.redact` job (14.5), not a shorter age. |
| R7 | `webhook_payload_days` (blank succeeded payloads after 7 d when a workspace sets it). | **Remove the workspace policy.** Payloads are encrypted and live under R1. If counsel wants earlier blanking, add one fixed instance rule then. |
| R8 | `idempotency_keys`: 24 h or the 35 days that U114 writes for `system` receipts? | **Both, stated by scope:** 24 h for request idempotency; 35 d for scope `system` limiter receipts (34 d age bound). Write the per-scope values in 24.4 and in the seed; purge job `system.idempotency_purge` uses `expires_at`, so no code change. |
| R9 | `sync_tombstones`: 90 d (F22) or 35 d (F26)? | **35 d.** `change_log` (the sync window) is 30 d, so a client older than 30 d already gets `410 resync_required`; 90 d of tombstones protects nothing. Counsel check applies (B50-9 mentions the 30 and 35 day numbers). |
| R10 | Does 24.4 lose the keys that 14.1 names? | **Yes (precedence rule):** the seed of `retention_targets` takes the 14.1 row for every key it names and 24.4 only for the rest; the duplicates in 24.4 are deleted and the table in 14.1 gains the batch keys it lacks (`jobs`, `idempotency_keys`, `import_source_files` already listed) so U69's "14.1 equals the seed" is testable. `notifications_read` 60 d stands (D-auto-7, newer than events.md D-evt-9 90 d). |

### 15.5 Not decided here
- No value in `data-model/06` 14.1 or 24.4, the unit tables, DDL or seeds was edited. The only unit-table edit is the dependency in 15.1.
- The generated reference matrix at the end of `data-model/06` section 27 ("Reference decisions", rows with kind `retention` and decision `default`) records mechanical defaults ("life of the workspace", "dies with the parent") that contradict the values above for `api_usage_hourly`, `idempotency_keys`, `sync_errors`, `translation_cache`, `channel_route_posts` and the receipts. Treat it as non-authoritative; regenerate it after the answers.
- Until the owner answers, U69 stays not READY; U110 can be built on its own (its acceptance copies the DDL, not the values).

# Part 4: results of api #105 to #114 (documentation only)

Heads read with `git ls-remote`: `draqen-api` main `83d10707` (part 3 was `c71817cf`). **No unit count or row changed** (1,259 units, 1,468.0 session-days); the only unit-table text edit is the F27-I01 row (paths: `config/environments.json` instead of three per-stage files). F00-U69 (`audit_payloads` writer) is being built and is not in this part.

## 16. Merged
| PR | Unit | Result |
|---|---|---|
| #105 | F24-05 | Providers (`internal/translation/providers`): `Translator` interface, registry, chain, circuit breaker and a privacy filter in front of every provider call. |
| #106 | F24-03 | Glossary protect, restore, validate and retry on top of the F24-04 segment helpers; the result carries a `Retried` flag. |
| #107 | F18-04 | Registries (triggers, actions skeleton, namespaces) from `contract/rules.yaml` and `GET /v1/rules/registry`. Taints are static and fail closed. No cache header on the route. |
| #108, #109, #110, #101 | test and CI reliability | `lockorderlint` heavy tests skip under `-short` and run through `make lint-lockorder-full` in `platform-checks`; one shared `GO_TEST_TIMEOUT` of 30 minutes (#109 fixed the unit job timeout); timing tests converted to counters and polling (#108, #110); the obs reload race fix (#101, already in part 3). |
| #111 | F28-U01 | Developer-platform contract paste: 11 operations merged with a root `x-draqen-stability: designed` marker, so no routes are generated; `contract/PASTE-LOG.md` records the paste. |
| #112 | F24-09 | Translation cache, budget and usage metering. Dedupe keys cover hits and commit or close. Reserve takes an advisory lock `translation-budget:<ws>:<yyyy-mm>`; Commit never does (lock-order note: `data-model/02` section 3.1). |
| #113 | F00-U110 | Migration `20260101000759_retention.sql`: `retention_targets` seeded with the 94 keys of batch 55, `retention_policies` for the seven configurable keys, `purge_runs`. Foreign keys to `teams`, `users` and `workspaces` wait for F02-48. `audit_payloads` is seeded fixed (min 30, max 2555, no default). |
| #114 | F27-I01 | CDK scaffold in `deploy/cdk` (TypeScript). `config/environments.json` is `default` plus a free-named `environments` map `{stage, accountId?, primaryRegion?, secondaryRegions?, stackLayout? split|single, tags?}`. Account from the entry, then `DRAQEN_ACCOUNT_ID_<NAME>`, then `DRAQEN_ACCOUNT_ID`. Select with `-c env=<name>|all` (`-c stage=` is an alias). Stacks `dq-<name>-security|data|compute`. Tag prefixes `aws:` and `dq:` are rejected. Synth only, no AWS calls. The `cdk-synth` CI job is real. `go.mod` has `ignore ./deploy/cdk/node_modules`. |

## 17. Follow-ups (none counted)
**Engineering follow-ups**
1. F24-05: an unsettled breaker probe ticket wedges the half-open state after a panic or hang: add a probe lease and settle in a `defer`. A provider that ignores `ctx` blocks the chain (adapters must honour `ctx`; F24-06 to F24-08 must test it). Provider error text may carry segment text: document the adapter contract or wrap and truncate. `Request.Hint`, `Source` and `NativeGlossaryID` skip the privacy filter (callers must pass no user content). Caps are not enforced in the chain (F24-10).
2. F24-03: more than 10,000 matches of one term exceed the segment token scan limit (protect fewer or none). `Validate` accepts whitespace-tolerant tokens: confirm that `Rebuild` normalises them.
3. F18-04: pin the 402 and 403 statuses in a test; add a customer and guest actor test when the real authorizer is wired.
4. F28-U01: mixed absolute and `/v1`-relative paths with a path-item `servers` override (check the SDK generator); the public file advertises unimplemented operations (carry a per-operation stability marker, or a note in the contract README); the `designed` value is not validated against an allowed set; `/v1/version` shape against the F00 `Version` schema; the F28-U39 and F28-U37 checks were not run.
5. F24-09: add the advisory lock `translation-budget:<ws>:<yyyy-mm>` and `usage.cross` to the lock-order table (done in this docs PR, marked review needed).
6. F00-U110: U69 wording `audit_log (with audit_payloads)` clarified in the F00 unit text (this PR). U67 may need a grant or a definer function to write `retention_policies.last_estimate` and `estimate_ack_at`.
7. F27-I01: `npm audit` on the lockfile: the PR tracked 2 `minimatch` advisories with no fix inside the pinned aws-cdk-lib major; a re-run on Dec 9 reports 19 (mostly dev, the jest, `glob` and `minimatch` chain). See `DEPENDENCY-LICENCE-AUDIT.md`. Add a CI audit step with a reviewed exception list.

**Owner decisions** are in section 20.

## 18. Process lessons
- The OpenAI reviewer models refuse prompts about injection or credentials with a `cyber_policy` error. Use neutral correctness wording, or the default model.
- A machine restart happened under heavy CPU stress loops. Limit stress loops (few iterations, one package at a time).
- Unit job timeouts were fixed by #109 (`lockorderlint` heavy tests behind `-short`, one shared `GO_TEST_TIMEOUT`).
- Fixers sometimes pushed after a failed fuzz run. Tell them not to push until the run passes.

## 19. Docs changed by this part
F27 section 4.2 and its file and stack naming lines now use the environment map (no per-stage config files); `DEPENDENCY-LICENCE-AUDIT.md` lists the `deploy/cdk` npm tree and goldmark; `data-model/02` section 3.1 lists the two advisory lock classes; F00, F24, F18 and F28 feature docs got short as-built notes; `data-model/03` line on `features.*` points at the environment map.

## 20. Open owner questions
1. Translation request-id idempotency (F24-09) is process-local. Make it durable (consumer inbox of `translation.completed`, or a new table)?
2. Which plan-usage source does the translation cap read: the ledger or `usage.Meter`?
3. F18-04: confirm the git fields and the `rule.name` taints.
4. `x-permissions`: a convention for public (`[]`) and authenticated-only operations (the `[none]` and `[authenticated]` pseudo-atoms in the F28-U01 paste).
5. SDK path convention (absolute against `/v1`-relative paths with path-item `servers`).
6. F00-U67: grants or a definer function for writing `retention_policies.last_estimate` and `estimate_ack_at`.
7. F24-04: protect `ftp:`, `tel:` and `sms:` URLs (carried over from part 3).
8. F05-U37: a `ToMarkdown` resolver variant (carried over from part 3).

## 21. Next READY units (api side, proposal for the owner)
Method as in section 14, re-run on main `83d10707` (dependencies read from `work-units.csv`; the built set comes from commit text, so check each unit against main before starting). F00-U69 is excluded because it is being built; F00-U67 follows after U69 (partition and retention job; same `internal/platform` area).

| Unit | Size | Package | Conflict surface and note |
|---|---|---|---|
| F24-06 LibreTranslate and DeepL adapters | M | `internal/translation/providers/libretranslate`, `.../deepl` | Only new directories under the F24-05 package; adapters must honour `ctx` and keep segment text out of error strings (section 17, item 1). F24-07 and F24-08 (Google, AWS, Bedrock) are the same shape and can follow. |
| F27-I48 Runtime config `draqen.yaml` | M | `internal/platform/runtimecfg`, `contract/draqen-config.schema.json`, `deploy/examples/*` | New package and a new schema file; no overlap with the adapters. Needs the capability matrix of `portability.md` 3.12. |
| F27-I51 Local filesystem object store | S | `internal/platform/adapters/localfs` | New directory. Acceptance says "passes I49" (conformance suites, unit F27-I49, L): write the adapter against the `ports` interface and run the conformance once I49 lands, or build the object-store suite first. |
| F27-I58 Local-key and Vault keybox adapters | M | `internal/platform/adapters/localkey`, `internal/platform/adapters/vault` | New directories; same I49 note for the keybox suite. Shares nothing with I51 except that both appear in the I59 allow list. |
| F27-I59 Lint: no provider SDK outside adapters | S | `tools/lint/providerimports` (plus `dq lint` and CI stage 1 wiring) | New directory; the CI workflow and `allow.txt` are shared with units that add adapters, so merge it before or after I51 and I58 rather than beside them. Existing tree violations are listed in its first run. |
| F20-U01 Integrations contract and DTOs | S | `contract/integrations.yaml`, `internal/integrations/api` | Side is `docs/api`. `contract/integrations.yaml` already exists on main from the initial import: check what is left to build. Contract files are merged by the contract tool, so avoid parallel edits to other `contract/*.yaml`. |

Also ready, not proposed now: F00-U69 after its PR, then F00-U67 (purge job; see section 20 item 6), F24-07, F24-08, F27-I49, F27-I50. Blocked as before: F02-48, F03-37 and the other base migration units (owner order), and F28 SDK units (UI closed).


# Part 5: results of api #115 to #120 (documentation only)

Heads read with `git ls-remote`: `draqen-api` main `b35b46eb` (part 4 was `83d10707`). **No unit count or row changed** (1,259 units, 1,468.0 session-days).

## 22. Merged
| PR | Unit | Result |
|---|---|---|
| #115 | F00-U69 | `audit_payloads` writer. Migration `20260101000810_audit_payload_writer.sql`: 13-argument `audit.write` overload, `SECURITY DEFINER` for `draqen_app`, workspace from context; the database computes `payload_hash` through `audit.canon_json`; `audit.payload_canonical` covers before and after. Bounds: 256 characters (labels, user agent), 16 KB (before, after). Secret-key redaction with one parts list (Go `secretKeyParts` = SQL `audit.secret_key`; 84 parts, English and about 25 languages, NFKC fold, script-mixing rule) and a parity test. Replay with different content raises 23505; the idempotency id needs READ COMMITTED (else 0A000). Truncation shrinks the longest strings and keeps the hash valid. Retention matrix test typed from the docs (94 keys, exactly 7 configurable). |
| #116 | F24-06 | LibreTranslate and DeepL adapters. |
| #117 | F27-I48 | Runtime config `draqen.yaml`: `internal/platform/runtimecfg`, schema `contract/draqen-config.schema.json`, examples. |
| #118 | F00-U67 | Partition job as written in the row: classes S, M, L; 30-day creation (daily), 3 months (monthly); DEFAULT partition gate (migration `20260101000820_partition_classes.sql`: `partition_gate`, trigger counting rows, counter starts from the catalog size: empty heap 0, else blocked); the creator needs the table OWNER; `lock_timeout` retries; bounds verification. |
| #119 | F27-I51, I58 | Local filesystem ObjectStore and local-key keybox (`internal/platform/adapters/{localfs,localkey}`). Vault, the I49 conformance suite, `cmd/server` wiring and the single-replica startup refusal are NOT done. |
| #120 | F27-I59 | Provider-imports lint (`tools/lint/providerimports`, `allow.txt`, rule table). |

**Naming lesson.** Earlier notes used "U67" loosely for "the partition and retention job". The row says otherwise: U67 is the partition job; the retention PURGE job is **F22 U-10** (retention tick, purge age jobs, partitions), blocked on F22 U-3 (`audit.delete_prefix`, `draqen_retention` role) and U-9 (retention service, policies, estimate). The same happened with U110, U69 and U67 before. Unit rows can be misnamed in notes: always read the row.

**The 2026-12-23 cliff.** Bootstrap daily partitions end 2026-12-23. A follow-up (uncounted hardening) PR must run the creator from the migrate entrypoint and alert below 14 days of coverage.

## 23. Follow-ups (none counted)
- **#115:** truncation marker not in metadata (`audit.check_metadata` allows ids and enums only: needs a migration and an owner decision); Go and PG normalisation tables may differ for new code points; token-shaped values under innocent keys are redacted in Go only; the `erasure.redact` grant is U70's.
- **#116:** glossary TSV newline-only test gap; LibreTranslate html mode for XML-marked segments needs a real-instance check; `allow_http` for self-hosted is unsupported (safehttp is https-only); `NativeGlossary` has no language pair; hints must not carry user content.
- **#117:** `objects.path` `..` check; https-only and metadata-host warning for endpoints; `kek_ref` validation for KMS providers; `Compile` denied filter untested. Values needing sign-off: `mail.out.provider`, observability kinds, `queue.url_prefix`, `objects.path`, replicas, `scheduler.tick_secret_ref`. The `portability.md` 6.3 sample dropped `migrate_dsn_ref`; the push default for the `lambda` profile is marked "confirm".
- **#118:** the cliff above; the creator needs the table OWNER (migrate role).
- **#119:** `BestEffortRetention` is an opt-in deviation from the port doc (owner decision); `MasterKeyEnv` must be `DRAQEN_*` and not `PG*`, `DB_MIGRATE_DSN*` or `AWS_*`; upload tokens optionally create-only.
- **#120:** segment-aware match for `cloud.google.com/go`; add `hashicorp/vault` with the vault adapter; document the literal-only env detection; restrict the `node_modules` skip to `deploy/**`; decide the `allow.baseline`.

## 24. Process lessons
- A machine restart happened under heavy stress loops: no stress loops now.
- Always check migration timestamps (HHMMSS must be valid) and remote branches.
- Fixers must not push after a failed fuzz run.
- Unit rows can be misnamed in notes (U110, U69, U67): read the row first.

## 25. Docs changed by this part
F00 as-built notes (U69, U67); F24 note (F24-06); F27 section 20 note (I48, I51, I58, I59); `portability.md` 6.3 sample (no `migrate_dsn_ref`) and the 3.12 push cell for `lambda` ("confirm"); `data-model/06` partition job line names F00-U67 and F22 U-10; HANDOFF, TODO, ROADMAP section 0 lines.

## 26. Open owner questions
1. Translation request-id idempotency (F24-09): make it durable?
2. Plan-usage source for the translation cap: ledger or `usage.Meter`?
3. F18-04: git fields and `rule.name` taints.
4. `x-permissions` convention for public and authenticated-only operations.
5. SDK path convention (absolute against `/v1`-relative paths).
6. U67 grants for the estimate flow (`retention_policies.last_estimate`, `estimate_ack_at`), when F22 U-9 is scoped.
7. F22 U-3, U-9 and U-10 (the purge job): build the F22 retention now or after F02?
8. F24-04: protect `ftp:`, `tel:` and `sms:` URLs.
9. F05-U37: a `ToMarkdown` resolver variant.
10. `allow_http` for a self-hosted LibreTranslate.
11. `BestEffortRetention` for localfs.
12. `allow.txt` baseline (I59).
13. The audit truncation marker and the metadata migration.
14. Counsel review of the retention numbers.

## 27. Next READY units (api side, proposal)
Read from `work-units.csv` on main `b35b46eb`; the built set comes from commit text, so check each unit against main before starting.

| Unit | Size | Note |
|---|---|---|
| F24-10 Service orchestration and detect | L | Its dependencies F24-03, F24-04, F24-05 and F24-09 are built; the caps of the chain land here (part 4, section 17). |
| F24-07, F24-08 Google, AWS Translate and Bedrock adapters | M, S | Same shape as F24-06; honour `ctx`. |
| F27-I49 Adapter conformance suites | L | Unblocks the I51 and I58 acceptance and the I50 run. |
| F27-I50 S3-compatible ObjectStore adapter | L | Needs the ports package (built). |
| F20-U01 Integrations contract and DTOs | S | `contract/integrations.yaml` exists: check what is left. Avoid parallel edits of other `contract/*.yaml`. |
| F27-I02 `migrate` bootstrap action for the DB roles | S | Close to the cliff hardening (migrate entrypoint). |

Also ready, not proposed now: F04-U01 and F19-F19-01 contract pastes (after the F28 PASTE-LOG); the base migrations F03-37, F02-48, F04-U50, F10-92 and F14-44 (ready by dependency but they need a design note on timestamps and module order: owner and assistant decision); F18-05 and later are blocked; F05-U03 and later need F04-U50. Held: F00-U30.


# Part 6: results of api #121 to #123 (documentation only)

Heads read with `git ls-remote`: `draqen-api` main `632c0b93` (part 5 was `b35b46eb`). **No unit count or row changed** (1,259 units, 1,468.0 session-days).

## 28. Merged
| PR | Unit | Result |
|---|---|---|
| #121 | F00-U67 hardening (uncounted) | `migrate.Up` runs the partition creator after the migration files, on the owner connection. Fail closed (code `partition_step_failed`); skipped when `partition_registry` is missing; 2-minute budget. `dq migrate partitions` (ops tag) runs only that step. `partitions.Coverage` and `ReportCoverage` raise an alert for daily tables with under 14 days of coverage. The write gate and tick moved to package `partitions/gate`. `LockTimeout` is clamped to half of `Step`. Runbook `docs/runbooks/partitions.md`. Correction: the bootstrap partitions end 2026-12-24 00:00 UTC (last partition `_2026_12_23`). |
| #122 | F27-I49 (PARTIAL) | `internal/platform/ports/conformance` with `RunObjectStore`, `RunKeybox`, `RunPushFan`, `RunAIProv`. Wired for fakes, localfs (unsigned and signed), localkey and the awssdk S3 adapter through an in-process stand-in (Floci run once by hand; MinIO not run; neither is in CI). NOT built: queue, scheduler, mailout and mailin suites and the three `.eml` fixtures (no Go port interfaces exist), the Postgres queue suite, the secretstore suite, Keybox on awssdk (no KMS adapter), Vault. |
| #123 | F24-07, F24-08 | Google (plain HTTPS v3, service account only, no SDK), AWS Translate (SDK, per segment, concurrency 4 by default and 16 at most, `ImportTerminology`; Detect bills a translation) and Bedrock (Converse, strict JSON, hint allowlist; no price table, so cost is nil unless configured). Two `providerimports` allow rows; SDK bumps. |

## 29. Open after #121 and follow-ups (none counted)
- **#121 OPEN:** no scheduled owner job between deploys (the creator runs only at migrate time); re-homing is only outlined; the coverage alert is not wired to the outbox or to `system.partition_default_used`. Follow-ups: confirm the Lambda or custom-resource timeout is above about 8 minutes plus the file time; `Up` adds no context timeout of its own around the partition step; the `gate` package has no unit tests. The retention PURGE job stays F22 U-10 (not U67).
- **#122:** localfs best-effort retention past-date `KindInvalid` and the `Head` retain-date checks are no longer covered by tests.
- **#123:** the adapter cannot verify that placeholders survive (the engine does); token exchange queues concurrent callers.

## 30. Docs changed by this part
F00 as-built note (U67 hardening, cliff corrected); F27 as-built note (I49 partial); F24 as-built note (F24-07, F24-08); HANDOFF, TODO and ROADMAP lines.

## 31. Open owner questions (new)
1. Google API key option: unsupported (v3 needs OAuth). Accept service account only?
2. Assume-role (`role_arn`) for AWS Translate and Bedrock: not built (needs STS). Build it?
3. Bedrock price and model defaults.
4. Should the I49 queue suite target `internal/platform/queue` now (no Go port interfaces exist for the other channels)?
5. A scheduled owner job for partitions between deploys: build now or with F22 U-10?

## 32. Next READY units (api side, proposal)
| Unit | Size | Note |
|---|---|---|
| F24-10 Service orchestration and detect | L | Being built. |
| F27-I50 S3-compatible ObjectStore adapter | L | Conformance wiring exists for the awssdk stand-in. |
| F20-U01 Integrations contract and DTOs | S | Check what is left in `contract/integrations.yaml`. |
| F27-I02 `migrate` bootstrap action for the DB roles | S | Next to the partition step in `migrate`. |
| F04-U01 and F19-01 contract pastes | S | After the F28 PASTE-LOG. |
| Base migrations F03-37, F02-48, F04-U50, F10-92, F14-44 | | Ready by dependency; need a design note (timestamps, module order). |
