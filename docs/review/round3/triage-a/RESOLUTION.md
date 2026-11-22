# RESOLUTION: Goldfish round 3, triage A (01, 02, 06, F06)

**Status: RESOLVED (Nov 22, 2026).** Owner "take your picks" applied in `features/DECISIONS-ANSWERED.md` batch 19; apply log in `spikes/PATCH-LOG.md` (Nov 22 batch 19); cross-doc items for the next writer in `HANDOFF-TO-B.md`. DDL check: 0 failures on PostgreSQL 16 (`db/ddl-check/check.py`).

Date: 22 Nov 2026. Scope: `data-model/01`, `02`, `06` and `features/F06`, checked against the current originals (HEAD 5a0896e, batches 1-18). Nothing in `docs/` was edited. Sources: `review/round3/{DM01,DM02,DM06,F06}.md` and `consolidated-dependency-docs-review.md`.

## How each row was checked

- **V** = verified now: grep of the current file, a script over `docs/db/schema.json`, or a run on a scratch PostgreSQL 16 (`postgres:16-alpine`) in Docker (docker was available; no psql installed, container removed afterwards).
- **D** = the reviewed passage is unchanged: `git diff 6cb5c22 HEAD` touches only the lines named under P; I did not re-read it, the reviewer's evidence stands.
- **P** = batches 17 and 18 (commit 5a0896e, API review round 2 `R2-*`, applied after the reviewers read their snapshot) changed part of it; the row says what.
- **U** = unverified recall.

Verdicts: **confirmed** (still in the current text), **already fixed** (by batches 11-18 or an ADR; residuals listed), **rejected** (the proposed fix would not work), **unverified**. Partly fixed items are counted as confirmed unless the main defect is gone.

Reviewer totals (non-deduplicated): 01 8B/57M, 02 4B/54M, 06 8B/62M, F06 7B/53M. The tables below carry one row per merged finding id plus 4 new mechanical findings (N-xx). One row can cover several reviewer reports.

## Tally

| Verdict | Rows |
|---|---|
| confirmed | 89 |
| already fixed | 6 |
| rejected | 1 |
| unverified | 2 |
| **total** | **98** |

## Postgres claims the reviewers could not check (now run on PG 16)

| Claim | Result |
|---|---|
| Multi-event trigger with transition tables (02 l.145) | **Fails.** `transition tables cannot be specified for triggers with more than one event`; also fails for `INSERT OR UPDATE`. Three triggers (insert, update, delete) work. |
| `CREATE INDEX CONCURRENTLY` on a partitioned parent | **Fails** (`cannot create index on partitioned table ... concurrently`). Create indexes on the parent non-concurrently while empty, or per partition then attach. |
| Policy without `app.workspace_id` | **Raises** (`unrecognized configuration parameter`) before any set; after a transaction-local set the setting stays as `''` in the session and the cast raises `invalid input syntax for type uuid`. Fail-closed by error, which breaks every no-context query (switcher, login). `current_setting(..., true)` with `nullif` fails closed to zero rows instead. |
| BYPASSRLS role vs FORCE RLS | **Bypassed** (a BYPASSRLS role sees all rows). `SET LOCAL ROLE draqen_app` inside the transaction drops the bypass: 0 rows with no workspace set, 1 row with it set. |
| Session settings any statement can set | **Confirmed.** `SELECT set_config('app.workspace_id', ..., false)` by the app role is accepted and exposes the row. |
| Revoke EXECUTE on `set_config` | **Does not work as a boundary**: the function call is denied but `SET app.workspace_id = 'x'` still succeeds. Not verified on RDS, Aurora or Neon. |
| CHECK that rejects its own transition (01 `users`) | **Fails** for the same shape of constraint. |
| ADD CONSTRAINT / CREATE INDEX of all 587 `ddl` statements in the six files | 21 hard failures in 01/02/06 (list below), plus 44 duplicate-name statements in 03/04/05 (14, 9, 21). Harness: `CREATE TABLE` per table from `schema.json` with PK and plain unique keys, then each statement alone. |

## DDL that fails on first apply (01, 02, 06)

Counts: **21 hard failures** (18 run on PG16, 3 by static check) and **4 latent** (statement applies, behaviour breaks). Line numbers are the current files.

| # | File line | Statement | Result | Run |
|---|---|---|---|---|
| 1 | 01:2146 | `CREATE INDEX ix_organization_grants_scope_id` (twice, l.2145-2146) | relation already exists | PG |
| 2 | 01:2151 | `CREATE INDEX ix_view_as_sessions_target_customer_id` (twice) | already exists | PG |
| 3 | 02:382 | `CREATE INDEX ix_issues_ws_sync ON issues (workspace_id, sync_id)` | column `sync_id` absent from `issues` | static |
| 4 | 02:812 | `issue_undo_entries` index `(actor_id, created_at DESC)` | column `created_at` absent (l.1594 says on purpose) | static |
| 5 | 02:145 | `AFTER INSERT OR UPDATE OR DELETE ... REFERENCING OLD TABLE ... NEW TABLE` | transition tables with more than one event | PG |
| 6-15 | 06:4579, 4582, 4588, 4590, 4595, 4598, 4604, 4608, 4612, 4617 | second copy of ten `ix_*` statements | already exists | PG |
| 16 | 06:4488 | `uq_deployment_licences_workspace_id_id UNIQUE (workspace_id, id)` | INST table has no `workspace_id` | PG |
| 17 | 06:4504 | `fk_ban_events_deployment_licence_id (workspace_id, ...)` to `deployment_licences (workspace_id, id)` | column missing | PG |
| 18 | 06:4570 | `fk_workspace_account_state_deployment_licence_id` same shape | column missing | PG |
| 19 | 06:4600 | `ix_instance_operator_scopes_user_id (workspace_id, user_id)` | table has no `workspace_id` (l.4153 fence) | PG |
| 20 | 06:2604 | `CREATE INDEX CONCURRENTLY` on `notifications` (partitioned) | not supported | PG |
| 21 | 06:1431 | `import_bypass_grant_teams` composite FK to `import_bypass_grants (workspace_id, id)` | target has no unique key; neither table is in a migration | static |
| L1 | 01:231 | `users` CHECK on `claimed_at` | rejects merge to `deactivated` | latent |
| L2 | 01:440, 445 | `auth_signing_keys.private_key_enc` NOT NULL with CHECK needing NULL when retired | retirement update fails | latent |
| L3 | 01:2115 | composite FK `organization_grants.scope_id` to `teams` | rejects issue and project grants | latent |
| L4 | 01:792 | `role_permissions` unique key without `effect` | allow and deny collide | latent |

Not counted as failures: 02 l.1504, 1506, 1508, 1525 (four FKs on columns whose Type cell is blank, so the type cannot be checked; 52 blank-type columns exist in total, see N-04). Duplicate names in 03 (14), 04 (9), 05 (21) are outside this scope; they come from the same generator, so fix them in the same pass.

## Findings table

Owner decision column: `yes (DEC-n)` means the fix depends on a decision in `DECISIONS-NEEDED.md`.

| Id | Doc | Finding | Verdict | Evidence | Fix location | Needs owner decision |
|---|---|---|---|---|---|---|
| I-B1 | 01 | Role model contradicts RLS headline; BYPASSRLS workers; GUCs forgeable | confirmed | V: PG16 run shows BYPASSRLS ignores FORCE RLS and any role can set the GUC with set_config or bare SET; ADR-011 l.68-72 already fixes transaction-local setting and NOBYPASSRLS app roles (P); 06 l.16 workers still on `draqen_system` | DEC-1; 01 3.0.1 rule (2) and 4.5, 06 l.16, 02 l.11-12 | yes (DEC-1) |
| I-B1a | 01 | Option 'revoke EXECUTE on set_config' (l.124 asks to verify) | rejected | V on PG16: revoking set_config does not stop `SET app.x = ...`; option cannot work as a boundary (RDS/Aurora/Neon behaviour U) | DEC-1 option notes | no |
| I-B2a | 01 | Duplicate CREATE INDEX names l.2146, l.2151 | confirmed | V: PG16 'relation already exists' on both | APPLY-PLAN AN-01 | no |
| I-B2b | 01 | Composite FK from polymorphic `organization_grants.scope_id` to `teams` (l.2115) | confirmed | V: statement applies but would reject every non-team grant (runtime defect) | APPLY-PLAN AN-05 | no |
| I-B2c | 01 | `role_permissions` unique expression omits `effect` (l.792) | confirmed | V: text l.792 says one allow and one deny per scope+condition, key has no `effect` | APPLY-PLAN AN-05 | no |
| I-B2d | 01 | `users` CHECK `claimed_at IS NOT NULL OR status IN (placeholder,stub,invited)` rejects merge to `deactivated` (l.231) | confirmed | V: PG16 reproduces the failing UPDATE for the same CHECK shape | APPLY-PLAN AN-05 | no |
| I-B2e | 01 | `auth_signing_keys.private_key_enc` NOT NULL (l.440) vs CHECK requiring NULL at retirement (l.445) | confirmed | V: both lines present | APPLY-PLAN AN-05 | no |
| I-B2f | 01 | `oauth_auth_codes.oauth_app_id` NOT NULL blocks first-party clients | already fixed | V: l.988 now `yes`, null for first-party instance clients | none | no |
| I-B2g | 01 | `saml_certificates` CHECK conflicts with rotation of retired SP certs (l.383) | unverified | l.383 CHECK text is cut; not re-derived | owner of 01 to check at rewrite | no |
| I-B3 | 01 | Undefined codes used as authority (R1-R23, S*, D-*) | confirmed | D: l.3-7, 19-40 unchanged | DEC-4 glossary, editing pass | no |
| I-M1 | 01 | 'Exact, sub-second' staleness claim false; expiry never bumps | confirmed | D: l.35, 472, 934, 1377 unchanged | 01 4.4 budget table, DEC-2 note | no |
| I-M2 | 01 | `authz_version` hot row, over-broad bump list | confirmed | D: l.200 unchanged | DEC-2 (lock order, segmented epoch) | yes (DEC-2) |
| I-M3 | 01 | Visibility contract in three shapes; enforcement per handler | confirmed | P: R2-X1 added one visibility sentence (conventions 12, ADR-008) and F04-U36; L1b text still triplicated | 01 4.4 vs 02 3.28.6 | no |
| I-M4 | 01 | Pre-tenant definer surface uninventoried; `draqen_authn` ships last; 'my workspaces' policy raises | confirmed | V: l.1759, 1866 say authn may ship later; PG16 shows unset GUC raises; D: l.1481 unchanged | DEC-1 (function inventory, 0006) | yes (DEC-1) |
| I-M5 | 01 | Tenant IdP can link to a victim's global user | confirmed | D: l.250, 331, 390-391 unchanged | 01 4.6 step 3 (linking rule) | yes (linking rule, T9) |
| I-M6 | 01 | Member removal does not revoke keys, grants, sessions; seat race | confirmed | P: R2-S7 covers webhooks only; D rest | 01 3.x lifecycle, F19 | yes (revoke on suspend) |
| I-M7 | 01 | Session and key revocation windows, throttled writes on serverless | confirmed | D: l.472, 521, 923, 934 unchanged | 01 + F00 `begin_request` | no |
| I-M8 | 01 | Audit amplification; no escalation rule on role assignment and elevation | confirmed | P: R2-S1 added rotate-is-minting for keys; roles and elevation still open | 01 5.x | yes (escalation rule) |
| I-M9 | 01 | Secrets readable by tenant role; view-as read-only is middleware | confirmed | D: l.123, 287, 302, 379 unchanged | DEC-1 grant matrix | no |
| I-M10 | 01 | Instance realm and SAML schema inconsistent; break-glass lockout | confirmed | D: l.339-340, 1226, 2010 unchanged | 01 section 28/P3 merge | no |
| I-M11 | 01 | Over-scope, no phase tags, no alternatives/risks | confirmed | D | DEC-4 tags (P1/P2/P3) then split | yes (DEC-4) |
| I-M12 | 01 | Layered patches, misplaced blocks, migration order | confirmed | V: DDL block dup names; D rest | DEC-5, DEC-4 editing pass | no |
| I-M13 | 01 | Contradictions needing choice (Free behaviour, rejoin, `issue.delete`) | confirmed | D | 01 editing pass | no |
| S8-01a | 01 | 01 owns instance/platform concerns (seat trigger, ban check, `instance_*`) | confirmed | D | DEC-4 split 01a/01b | yes (DEC-4) |
| S8-01b | 01 | Derived columns stored (`counts_as_seat`, `is_instance_admin`, `last_seen_at`) | confirmed | D | 01 editing pass | no |
| D-B1 | 02 | Isolation foundation unspecified (roles, GUC scope) | confirmed | Same as I-B1; V: ADR-011 states transaction-local; 02 l.11-12 still defers to 01 | DEC-1 | yes (DEC-1) |
| D-B2 | 02 | Hidden-count query is a content oracle | already fixed | P: R2-S11 not launched, `show_hidden_counts` default false (02 l.48). Residual stale text: 02 l.996 rule 8, l.1254, l.1306, l.1314 still default true | APPLY-PLAN AN-12 | no |
| D-B3 | 02 | Undefined identifiers used as authority | confirmed | D | DEC-4 glossary | no |
| D-M1a | 02 | `issues.sync_id` used (index l.382) but no column | confirmed | V: 'sync_id' not in `issues` columns; index statement fails | APPLY-PLAN AN-02, DEC-2 | yes (add column or drop index) |
| D-M1b | 02 | `client_id` unique key never applies to non-user actors (NULL ids) | confirmed | D: l.222, 300 unchanged; PG treats NULLs as distinct unless NULLS NOT DISTINCT | APPLY-PLAN AN-12 | no |
| D-M2a | 02 | Write serialisation (team counter, `workspace_sync`, rollup rows) with no lock order | confirmed | P: F04 l.2157 fixes team counter then NextSyncID last; rollup ancestors, audit head, authz not ordered | DEC-2 | yes (DEC-2) |
| D-M2b | 02 | Multi-event transition-table trigger `issues_counts_maintain` (l.145) | confirmed | V: PG16 'transition tables cannot be specified for triggers with more than one event' (also rejects insert-or-update) | APPLY-PLAN AN-03 | no |
| D-M3 | 02 | Gap-free numbering is a false requirement | already fixed | V: R2-O2 applied, 'gap-free' no longer in 02; l.119 says gaps allowed | none | no |
| D-M4 | 02 | Rollups viewer-independent, customer leak | confirmed | P: R2-S3 dropped rollups from launch in F04; 02 columns l.250-256 unchanged | DEC-4 tag rollups later; 02 3.6 | no |
| D-M5 | 02 | Event write amplification, retention conflict with erasure | confirmed | D | DEC-3 | yes (DEC-3) |
| D-M6 | 02 | Index budget unproven (45 vs 57; duplicates) | confirmed | D: l.394 count unchanged; spike numbers l.122 | DEC-4 core-index subset, 30-day stats gate | no |
| D-M7 | 02 | Defence in depth uneven; children inherit by join discipline | confirmed | P: R2-X1 oracle suite F00-U57 planned | 02 3.28, DEC-1 grants | no |
| D-M8 | 02 | Default level fails open; fragment omission | confirmed | D | S1/02 3.28.7 | no |
| D-M9 | 02 | Contradictions with F04 and S1 (placeholders, `sla.Stop`, tier) | confirmed | P: D-08 vs hidden counts resolved by R2-S11; S-6 placeholders and `storage_tier` still open | 02 3.28, 06 31 | no |
| D-M10a | 02 | Fix-pass FKs drop `ON DELETE` | confirmed | V: l.1490-1526 statements carry no ON DELETE | APPLY-PLAN AN-12 | no |
| D-M10b | 02 | Plain `users(id)` FKs on tenant tables (l.1506, 1511, 1524) | confirmed | V | APPLY-PLAN AN-12 | no |
| D-M10c | 02 | Index `(actor_id, created_at DESC)` on `issue_undo_entries` (l.812), column absent | confirmed | V: table has no `created_at` (l.1594 says absent on purpose) | APPLY-PLAN AN-02 | no |
| D-M10d | 02 | Four FKs on columns with blank Type cells (l.1504, 1506, 1508, 1525) | confirmed | V: 31 blank-type columns in 02; harness defaulting to text breaks the FKs | APPLY-PLAN AN-04 | no |
| D-M11 | 02 | Over-scope, ~90 columns on `issues`, no alternatives | confirmed | D | DEC-4 (`issue_support`, tags) | yes (DEC-4) |
| D-M12 | 02 | Estimates have no scale | confirmed | D: l.246, 250 | 02 3.6, F04 | yes (scale placement) |
| D-M13 | 02 | Self-containment, wrong cross-references, patch layers | confirmed | D | DEC-5 editing pass | no |
| S8-02a | 02 | Derived state on hottest row (about 25 columns) | confirmed | D | DEC-4 (`issue_stats`), DEC-2 | yes (DEC-4) |
| S8-02c | 02 | Measurements and patch history inside normative text | confirmed | D: l.3, 122, 367 | DEC-5 editing pass | no |
| S8-02d | 02 | Index list at weeds level | confirmed | D | DEC-4 | no |
| S8-02e | 02 | No problem statement, goals, alternatives | confirmed | D | DEC-4 (design-in-brief) | no |
| P-B1 | 06 | Webhook security weaker than F19 (SSRF, signature, resets nothing) | confirmed | P: R2-S7 added `internal_enabler_lost_access` and `owner_removed` (06 l.427, 435); V: l.421 SSRF one-liner, l.459 'resets nothing', l.461 HMAC of raw body still present | 06 4.1, F19 normative link; APPLY-PLAN AN-13 | yes (option 2 'see F19, normative') |
| P-B2 | 06 | Retention, hold, erasure inconsistent over shared partitions | confirmed | V: l.2270 drop rule uses max retention over all workspaces and ignores holds (D-auto-8 (a) l.2562); l.3127 erasure 'by retention expiry' | DEC-3 | yes (DEC-3) |
| P-B3a | 06 | Ten duplicate CREATE INDEX names (l.4579, 4582, 4588, 4590, 4595, 4598, 4604, 4608, 4612, 4617) | confirmed | V: PG16 'already exists' x10 | APPLY-PLAN AN-01 | no |
| P-B3b | 06 | INST tables used with `workspace_id`: l.4488, 4504, 4570, 4600 | confirmed | V: PG16 'column workspace_id does not exist' x4 once the three INST tables lose the extractor's Std column | APPLY-PLAN AN-06 | no |
| P-B3c | 06 | `CREATE INDEX CONCURRENTLY` on partitioned `notifications` (l.2604) | confirmed | V: PG16 'cannot create index on partitioned table concurrently' | APPLY-PLAN AN-07 | no |
| P-B3d | 06 | `import_bypass_grant_teams` FK target has no unique `(workspace_id, id)`; no migration lists either table | confirmed | V: l.1429-1431, no migration line; extractor shows no unique | APPLY-PLAN AN-08 | no |
| P-B3e | 06 | `rules.config_version_id` plain FK text (l.2689) vs composite FK (l.4560) | confirmed | V: both present; stale text | APPLY-PLAN AN-12 | no |
| P-B3f | 06 | Migration numbering gaps (0023-0031, 0040-0044, 0046 first), global order missing | confirmed | D: l.2604-2605, 3386-3390 | DEC-5 manifest | no |
| P-B3g | 06 | `webhooks`->`oauth_apps` FK in 0011 while F19 says P2 | unverified | not traced across F19 | 06 22 editing pass | no |
| P-B4 | 06 | Scope: six more domains, trial-abuse hashing seeded though unapproved | confirmed | D: l.3259-3319, migration 0024 | DEC-4 | yes (DEC-4, legal sign-off) |
| P-M1 | 06 | Write amplification and double queue | confirmed | P: R2-O7 shared payload table removes per-delivery payload copies (06 4.3a); outbox, change_log, inbox, jobs duplication unchanged | 06 9, 4.3; DEC-2 note | no |
| P-M2 | 06 | Two workspace-wide locks, no stated order, chain sealing in business tx | confirmed | V: 06 l.1212, 1625 say nothing on order; F04 l.2157 only covers counter then sync | DEC-2 | yes (DEC-2) |
| P-M3 | 06 | 'Exact' quota counting not exact; seeded rules exhaust Free | confirmed | D: l.316-321, 1857 | 06 3.9, 13.7 | yes (exempt system rules) |
| P-M4 | 06 | External-id claim before the transaction can lose events | confirmed | P: R2-X3 chunk atomicity and claim row recorded; release-on-failure still unstated | 06 9.4 | no |
| P-M5 | 06 | Partitioning mismatched to retention; upkeep failure stops writes | confirmed | V: l.14 PART-D 7 days ahead, D-auto-8 (a); default partition only stated in 02 l.746 | DEC-3 | yes (DEC-3) |
| P-M6 | 06 | Scale-to-zero defeated by one-minute ticks | already fixed | V: ADR-011 'Wake' row (l.72 area) already states the 1-minute tick keeps hosted computes awake; residual: 06 28.13.4 cost text does not cite it | APPLY-PLAN AN-12 (link only) | no |
| P-M7 | 06 | In-process counter buffers lose data on serverless; unauthenticated bucket upserts | confirmed | P: R2-X6 marks buckets measure-first (persisted bucket only for key and OAuth, edge limits); in-process usage buffers l.1857 unchanged | 06 13.8 | no |
| P-M8 | 06 | Twelve copies of one envelope, two key models | confirmed | P: R2-O7 removes per-delivery wrapped DEK; `tenant_data_keys` vs per-row KMS still unreconciled | 06 4, 32 | yes (one key model) |
| P-M9 | 06 | Egress and SSRF only for outbound webhooks | confirmed | D: l.193, 229, 566, 1698 unchanged | 06 + F19 shared `egress.Dial` | no |
| P-M10 | 06 | RLS and role gaps (`outbox` tenant SELECT, `support_access_grants` writable, definer args) | confirmed | V: 06 l.16 role text, sql fence l.4122; D rest | DEC-1 | yes (DEC-1) |
| P-M11a | 06 | Per-delivery encrypted payload copy | already fixed | V: R2-O7 applied, 06 l.486-491 and 4.3a | none | no |
| P-M11b | 06 | Webhook fan-out unbounded; relay fairness; one global HNSW | confirmed | D; HNSW filtered-ANN behaviour is recall (U) | 06 4, 16 | no |
| P-M12 | 06 | Self-containment, generated decision table contradicts body, stale text | confirmed | D: l.4599+ table, undefined codes | DEC-5 | no |
| S8-06a | 06 | Generated DDL block and 237-row decision table drift from prose | confirmed | V: dup names and INST errors come from the block | DEC-5 | yes (DEC-5) |
| S8-06b | 06 | No root problem for the platform half; cross-cutting decisions made here by default | confirmed | D | DEC-1, DEC-4 | yes (DEC-4) |
| S8-06c | 06 | Trial-abuse hashing seeded in migrations 0024, 0029 before legal sign-off | confirmed | D: l.3260, 3387 | DEC-4 (cut until sign-off) | yes (legal) |
| W-B1 | F06 | Wire contract for field-requirement failures contradictory | already fixed | P: F04 l.299 and l.325 now return `gate_failed` and say F06 wins. Residual: `type` URL differs (`docs.draqen.dev/errors/` F06 l.252 vs `draqen.dev/problems/` F04 l.312); `field_locked` 409 (l.160) vs 422 code list (l.276); zero-UUID pseudo gate kept | APPLY-PLAN AN-14 | no (option (a) taken) |
| W-B2 | F06 | No Problem, Goals, Alternatives, Risks | confirmed | V: grep finds none | DEC-4 header block, F06 | no |
| W-B3 | F06 | Race: write into status being deleted or rebound | confirmed | V: no FOR KEY SHARE in F06; l.1858 only SKIP LOCKED on issues | DEC-2 lock 2; APPLY-PLAN AN-15 | yes (DEC-2) |
| W-B4 | F06 | Not self-contained (R2, R3, S10, D-wfc-1...) | confirmed | D | DEC-4 glossary | no |
| W-M1 | F06 | Gate evaluation inside the issue transaction (I/O, isolation, drift) | confirmed | D | F06 4.3, DEC-2 | no |
| W-M2 | F06 | Failure payload shape: `gate` duplicates `gates[0]`, sentinels in `missing[].field` | confirmed | D | F06 4.3 (`failures[]`) | yes (option a recommended) |
| W-M3 | F06 | Leakage through extensions, counts, referrers | confirmed | P: R2-S3, R2-X1 fix F04 side; F06 transitions and usage lists untouched | F06 4.3, 6 | no |
| W-M4 | F06 | Override, bypass and kill switch audit | confirmed | V: l.2077 `f06.gates_enforce`, l.2106 'no gate bypass except audited paths' | F06 section 12 | yes (kill switch expiry) |
| W-M5 | F06 | One `fields_epoch`, one shared draft, recompute size | confirmed | D: l.143, 1901 | F06 5 | no |
| W-M6 | F06 | Backfill, exemptions and publish-wait machinery | confirmed | D | DEC-4 trim | yes (DEC-4) |
| W-M7 | F06 | Duplicated mechanisms; per-workspace indexes; four entitlement keys | confirmed | V: l.1723, 1926 `CREATE INDEX CONCURRENTLY` per field | DEC-4 trim | yes (DEC-4) |
| W-M8 | F06 | No launch slice; missing condition/validator split | confirmed | V: all 32 units in one table; S8 reviewer found same | DEC-4 | yes (DEC-4) |
| W-M9 | F06 | Bulk jobs write amplification and sync fan-out | confirmed | P: R2-X6 lists 250-item batch and `workspace_sync` at 200 tx/s as measure-first | F06 9 | no |
| W-M10 | F06 | Validation cost on every save | confirmed | D: l.1909-1920 | F06 5 | no |
| W-M11 | F06 | Role or group deletion leaves unreachable transition | confirmed | D | F06 RULE-11 | yes (block or cascade) |
| W-M12 | F06 | Non-interactive actors and `run_as` | confirmed | D | F06 3, F20 | no |
| W-M13 | F06 | Comprehension gaps, migration list inconsistent, test counts | confirmed | D | editing pass | no |
| S8-F06b | F06 | No fallback for nine 'request' items to other features | confirmed | D | F06 2.1 table | no |
| N-01 | explorer | INST tables get `workspace_id` from the Std macro: `deployment_licences`, `trial_abuse_signals`, `instance_operator_scopes` (scope shows tenant); `email_suppressions` in 05 unchecked | confirmed | V: schema.json scope and macro source | APPLY-PLAN AN-09 | no |
| N-02 | explorer | `oauth_tokens` loses `id`, `grant_id`, `kind` (rows parsed away); FK to `oauth_tokens(id)` flagged missing | confirmed | V: schema.json columns vs 01 l.1038-1050 | APPLY-PLAN AN-09 | no |
| N-03 | explorer | `issues` PK parsed as (id, client_id); `mcp_usage_log` PK parsed as (id) though text says (id, created_at); `instance_alerts` index attributed to `automation_detections` | confirmed | V | APPLY-PLAN AN-09 | no |
| N-04 | explorer | 52 columns with a blank Type cell (02: 31, 06: 16, 03: 5) | confirmed | V | APPLY-PLAN AN-04 | no |

## Not re-derived

- Reviewer performance and cost figures (spike p99 263 ms at 200 tx/s, Lambda dollars, argon2id cost, KMS per delivery): not measured here. Unverified.
- Neon: whether a SQL `CREATE ROLE` may grant BYPASSRLS (ADR-001 appendix B and ADR-011 list it as U), pooler behaviour of `SET LOCAL ROLE`, storage reclaim after partition drop. Unverified.
- Filtered HNSW behaviour (P-M11b), GitHub and Jira webhook timestamp rules, Linear and Jira comparisons in F06 W-M8: recall only.
- Items marked D were not re-read; 5 round-3 documents (S1, F05, F17, F21, F30) are out of scope for this triage.
