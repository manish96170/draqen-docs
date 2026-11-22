# APPLY-PLAN: Goldfish round 3, triage A (01, 02, 06, F06)

**Status: RESOLVED (Nov 22, 2026).** Owner "take your picks" applied in `features/DECISIONS-ANSWERED.md` batch 19; apply log in `spikes/PATCH-LOG.md` (Nov 22 batch 19); cross-doc items for the next writer in `HANDOFF-TO-B.md`. DDL check: 0 failures on PostgreSQL 16 (`db/ddl-check/check.py`).

Date: 22 Nov 2026. Nothing here has been applied; `docs/` was read-only for this triage. Line numbers are the current files at HEAD 5a0896e. Verdicts and evidence: `RESOLUTION.md`. Choices: `DECISIONS-NEEDED.md` (DEC-1 to DEC-5, Q1 to Q10).

Conventions for the person applying it:
- **APPLY NOW** = mechanical, no decision needed. Order inside a file: edit from the bottom of the file upwards so the line numbers below stay valid.
- **AFTER DEC-n** = depends on a decision; do not start before the owner answers. Per file the order is DEC-5, DEC-1, DEC-2, DEC-3, DEC-4 (splits and tags last, so earlier patches do not need re-basing).
- After any edit run `bash docs/db/build.sh`, then the check below. New names use `<verb>_by_id`; every new feature stays off by default.
- Never hand-edit `docs/db/schema.json` or the explorer; they are generated.

## Check script (reproduces the DDL result)

Not committed, built in a temp folder, about 60 lines of Python (steps; the numbers in `RESOLUTION.md` come from this):
1. `docker run -d -p 55432:5432 -e POSTGRES_PASSWORD=x postgres:16-alpine`.
2. From `docs/db/schema.json` emit one `CREATE TABLE` per table (columns in order, empty type as `text`, PK and plain unique keys, no FKs), skipping columns with source `patch` and, for the three INST tables, the macro `workspace_id`.
3. Extract every fenced `ddl` block of `docs/data-model/0[1-6]-*.md` (587 statements), strip the trailing `-- comment`, run each one alone with `ON_ERROR_STOP=1`; list failures with file and line.
4. Run each `sql` fence of 01, 02, 06 after `DROP TABLE IF EXISTS` of the tables it creates (all applied cleanly; the only errors came from the harness: `$1` placeholders, schemas `control` and `app`, columns already merged into `schema.json`).
5. Extra experiments: multi-event transition trigger, `CREATE INDEX CONCURRENTLY` on a partitioned table, unset GUC under FORCE RLS, `BYPASSRLS` role, `set_config` revoke, `SET LOCAL ROLE`.

Pass criterion after the fixes below: step 3 reports 0 failures for files 01, 02, 06 (03, 04, 05 still list 44 duplicate names until AN-01 is repeated there).

---

## APPLY NOW (mechanical)

### AN-01 Duplicate `CREATE INDEX` names (12 in scope, 44 more in 03-05)
Delete the second of each identical pair, bottom to top.
- `01-identity-access.md`: delete lines **2151**, then **2146**. Then edit l.2076 "24 FK-support indexes" to "22".
- `06-automation-integrations-platform.md`: delete lines **4617, 4612, 4608, 4604, 4598, 4595, 4590, 4588, 4582, 4579**. Then edit l.4469 "46 FK-support indexes" to "36" (35 after AN-06).
- Same generator, outside this scope: 03 (14 pairs, e.g. `ix_branding_favicon_file_id` at l.2002), 04 (9), 05 (21). Repeat the delete rule there, or regenerate (DEC-5 A).

### AN-02 Indexes on columns that do not exist (02)
- l.812 `issue_undo_entries`: replace `(actor_id, created_at DESC) WHERE consumed_at IS NULL` with `(actor_id, expires_at DESC) WHERE consumed_at IS NULL` (the table has no `created_at`, l.1594 keeps it out on purpose; `expires_at` is created plus 24 h so the order is the same).
- l.382 `ix_issues_ws_sync (workspace_id, sync_id)`: the column is missing. **Default patch, confirm in DEC-2:** add to table 3.6 (`issues`) the row `| sync_id | bigint | yes | | allocated from workspace_sync inside the transaction (06 9.5), set by the writer, never by a default; null until the first sync write; not bumped by counter-only updates |`. Until DEC-2 is answered, keep the index statement out of the DDL block (it is in the body list only).

### AN-03 Replace the multi-event transition-table trigger (02 l.145; fails on PG16)
Replace "Implemented as a statement-level `AFTER INSERT OR UPDATE OR DELETE` trigger `issues_counts_maintain` with transition tables (`REFERENCING OLD TABLE AS o NEW TABLE AS n`) grouped by (team, category)" with:

"Implemented as **three** statement-level triggers, because Postgres rejects transition tables on a trigger with more than one event: `issues_counts_ins` (AFTER INSERT, `REFERENCING NEW TABLE AS n`), `issues_counts_upd` (AFTER UPDATE, `REFERENCING OLD TABLE AS o NEW TABLE AS n`), `issues_counts_del` (AFTER DELETE, `REFERENCING OLD TABLE AS o`). Each groups its rows by (team, category) and applies one upsert per group, groups sorted by `(team_id, status_category)` so concurrent statements lock in the same order. Verified on PG16 (the combined form fails with 'transition tables cannot be specified for triggers with more than one event')."
Also fix l.394-399 and the 'issues_counters' bullets if they repeat the single trigger name (grep `issues_counts_maintain`).

### AN-04 Fill 52 blank Type cells (the FKs at 02 l.1504, 1506, 1508, 1525 depend on them)
Add the type to the cell; types follow the shorthand "as issues" and the standard columns of `00-conventions.md`.

| File | Table.column | Type |
|---|---|---|
| 02 | `comments`, `attachments`, `worklogs`: `origin` | text |
| 02 | same: `origin_source` | text |
| 02 | same: `import_job_id` | uuid |
| 02 | `comments.deleted_by_type`, `issue_relations.created_by_type`, `attachments.created_by_type` | text |
| 02 | `comments.deleted_by_id`, `issue_relations.created_by_id`, `attachments.created_by_id`, `checklist_items.done_by_id` | uuid |
| 02 | `checklist_items.done_at` | timestamptz |
| 02 | `created_at` (`issue_subscribers`, `comments`, `external_refs`), `updated_at` (`components`, `issue_subscribers`, `comments`, `checklist_items`, `worklogs`, `issue_templates`, `external_refs`) | timestamptz, `now()` |
| 02 | `version` (`components`, `checklist_items`, `worklogs`, `issue_templates`) | int, default 1 |
| 06 | `integration_event_receipts.id`, `notification_deliveries.id` | uuid (PK part 1) |
| 06 | `integration_event_receipts.created_at`, `notification_deliveries.created_at` | timestamptz (PK part 2, partition key) |
| 06 | `config_enc` (`audit_sinks`, `translation_providers`, `ai_providers`), `value_enc` (`instance_config`) | bytea |
| 06 | `config_dek_wrapped`, `value_dek_wrapped` | bytea |
| 06 | `config_kek_id`, `value_kek_id` | text |
| 03 (outside scope, same pass) | `team_issue_types.created_at/updated_at/version`, `custom_field_defs.created_by_type/created_by_id` | timestamptz / timestamptz / int / text / uuid |

`created_by_*`, `deleted_by_*` pairs keep the polymorphic form; the human-only ones stay `<verb>_by_id`. Run `python3 docs/db/check_actor_names.py` afterwards (expects 0 hits).

### AN-05 Four latent defects in 01
1. l.231 `users` CHECK: change `CHECK (claimed_at IS NOT NULL OR status IN ('placeholder','stub','invited'))` to `... IN ('placeholder','stub','invited','deactivated')` (the merge sets an unclaimed user to `deactivated`; verified that the old form rejects it).
2. l.440 `auth_signing_keys.private_key_enc`: change Null from `no` to `yes` and add `CHECK ((status = 'retired') = (private_key_enc IS NULL))`; replace the l.445 sentence "implies the column is nullable at that point".
3. l.2115 and the `organization_grants` text: delete `fk_organization_grants_scope_id` (composite FK to `teams`; it rejects issue and project grants). Rely on trigger `trg_scope_target_exists` (01 l.108, same polymorphic pattern); the index at l.2145 stays. Update the FK count at l.2076 (43 to 42).
4. l.792 `role_permissions` unique expression index: add `effect` to the key, `(role_id, permission, effect, scope_type, coalesce(scope_id, '0000...'::uuid), md5(coalesce(condition::text,'')))`, so one allow and one deny per scope and condition can coexist.

### AN-06 INST tables used as if they had `workspace_id` (06; 4 failing statements)
- l.4488 delete `uq_deployment_licences_workspace_id_id`.
- l.4504 and l.4570: replace the composite FK with a plain one: `ALTER TABLE ban_events ADD CONSTRAINT fk_ban_events_deployment_licence_id FOREIGN KEY (deployment_licence_id) REFERENCES deployment_licences (id);` and the same for `workspace_account_state`. The two FK-support indexes at l.4574 and l.4616 drop `workspace_id`: `(deployment_licence_id) WHERE deployment_licence_id IS NOT NULL`.
- l.4600 delete `ix_instance_operator_scopes_user_id` (the table has no `workspace_id`; `ix_operator_scopes_user` at l.4163 already covers `user_id`).
- Replace the `Std` row of the INST tables `deployment_licences` (l.3217 area, 28.2), `trial_abuse_signals` and `instance_operator_scopes` with explicit `id`, `created_at`, `updated_at`, `version` rows (the table at l.3208 says INST, no `workspace_id`); `Std` adds `workspace_id`.
- Update l.4469 counts: unique constraints 9 to 8, FKs stay 72, FK-support indexes 46 to 35 (AN-01 and this item).

### AN-07 `CREATE INDEX CONCURRENTLY` on partitioned `notifications` (06 l.2604)
Replace "swap the two inbox indexes with CREATE INDEX CONCURRENTLY" with: "create the two new inbox indexes on the partitioned parent (not concurrent, the parent is created empty in 0005 and the swap runs before launch); for an existing deployment create each index `CONCURRENTLY` on every partition, then `CREATE INDEX ... ON ONLY` the parent and `ATTACH PARTITION INDEX`. Verified on PG16: CONCURRENTLY on a partitioned parent is rejected." Check l.3862 (`git_links`, `user_integration_accounts`) is fine: those tables are not partitioned.

### AN-08 `import_bypass_grants` (06 10.6, 10.7)
- Add to the unique block (after l.4491) `ALTER TABLE import_bypass_grants ADD CONSTRAINT uq_import_bypass_grants_workspace_id_id UNIQUE (workspace_id, id);` (target of the composite FK from `import_bypass_grant_teams`).
- Add `import_bypass_grants` and `import_bypass_grant_teams` to the migration that creates `import_jobs` (grep section 22 for the `import_jobs` line); neither table is in any migration list today.

### AN-09 Extractor and explorer data (tool files, not docs; owner of `docs/db/`)
In `docs/db/extract.py` (do not edit in this triage; list for the person who owns it):
1. Do not add the `Std` macro `workspace_id` when the scope table or heading says INST (`deployment_licences`, `trial_abuse_signals`, `instance_operator_scopes`; check `email_suppressions` in 05, unverified).
2. `oauth_tokens` (01 l.1038-1050): rows `id`, `grant_id`, `kind` are dropped; the table lands without PK. Parse rows whose Notes start with `PK`, `FK` or `CHECK` as columns.
3. PK parse: `issues` is read as `(id, client_id)`; `mcp_usage_log` as `(id)` though the text says `PK (id, created_at)` (06 5.6); an `instance_alerts` index is attached to `automation_detections`.
4. Expected counts after the fix (est.): scope tenant 330 to 327, instance 22 to 25, composite tenant FKs 457 to 455, columns 5,275 net, indexes 822, tables 369.

### AN-10 Wrong cross-references and stale wording (01, 02)
- 01 l.2082, 2090, 2102: "04 composite-FK convention" should read "00-conventions section 2".
- 01 l.516 "3.12" for organizations should be 3.11; l.797 "covered by the first index" is the second.
- 02 l.864 "3.28.5" to 3.28.6, l.874 "3.28.6" to 3.28.8, l.920 "3.28.5", l.230 "s4", l.1470 "section 11 row F25", l.1006 "3.12 note below": correct each to the real target heading.
- 02 l.17 "30 tables" to 32; 03 claim line stays (35 parsed, 35 claimed).

### AN-11 Heading and table rendering defects (06, mechanical)
Blank line before the prose after tables at l.245, 256, 272, 340, 364, 375, 1042, 2196 (and the l.364, 383, 431, 445, 1511-1512 set from the review); escape the pipes at l.2120 and l.2787; strip `//` comments from the two `json` fences (01 l.174-196, 321-330; 06 l.592-605); split the lines over 2,000 characters (06 l.2416, 3191, 3239, 3317, 3492, 4409; the tool cut them during review). Numbering: 3.1.3 before 3.1.2, 14.4 before 14.3, I8b before I8, A6 and A7 before A5 reordered.

### AN-12 Text residue after batches 17 and 18 (02, 06)
- 02 l.996 rule 8 (hidden-count query), l.1254, l.1306, l.1314: change `security.show_hidden_counts` default from true to false and mark rule 8 "not launched (R2-S11)".
- 02 l.222 and l.300 (`client_id`): either add `NULLS NOT DISTINCT` to `ux_issues_client_id` (PG15+) or add `client_payload_hash`; choose with F04 owner (not decided here); until then record the NULL-ids gap in the risk list.
- 02 l.1490-1526: every `fk_*` statement adds the `ON DELETE` action stated in the table text (CASCADE at l.441, 494, 520, 633, 668; SET NULL for `import_job_id` per l.317).
- 02 l.1506, 1511, 1524: `users(id)` FKs for `checklist_items.done_by_id`, `comments.resolved_by_id`, `security_level_members.user_id` change to `(workspace_id, x) REFERENCES workspace_members (workspace_id, user_id)` per the composite rule.
- 06 l.2689: "plain FK, 03 has no unique(workspace_id,id)" is stale; l.4560 already has the composite FK. Fix the sentence.
- 06 28.13.4 cost text: add one sentence citing ADR-011 'Wake' row (the one-minute tick keeps Launch and Scale computes awake; scale-to-zero applies to dev and staging only). P-M6 is then closed.

---

## AFTER DEC-5 (DDL source of truth), all files
1. Create `docs/db/ddl/`; move each `ddl` block out of 01 (l.2086), 02 (l.1489), 03 (l.1922), 04 (l.2897), 05 (l.1631), 06 (l.4480) into `docs/db/ddl/0N-*.sql`; leave a one-line pointer in the doc.
2. `extract.py` reads those files; `docs/db/build.sh` runs the PG16 apply step.
3. Add `docs/db/migrations-order.md` (manifest, dependency order, one global numbering across 01-06; fixes 06 numbering gaps 0023-0031, 0040-0044, 0046 first, 0032-0039 and 0045 unused) with a lint.
4. Do AN-09 first so the first CI run is green.

## AFTER DEC-1 (roles and RLS)
- **01**: new 4.5 role and grant matrix (roles, who runs what, what each may read, `draqen_system` NOINHERIT with column grants); rewrite 3.0.1 rule (2) (l.124): the GUC is not a boundary, delete "Postgres offers no way to forbid it"; move `draqen_authn` into migration 0006 (l.1759, l.1866); definer-function inventory table (`resolve_realm`, `lookup_api_key`, `lookup_realm`, `resolve_share`, `touch_share`, `resolve_kb_site`, `kb_record_*`, `redeem_*`, `bootstrap_workspace`, `create_organization`, `identity.list_workspaces_by_id`) with `SET search_path`, `REVOKE ALL FROM PUBLIC`, owner, and `ws` derived from the GUC; replace the "my workspaces" second policy on `workspace_members` (l.1481 area) with the definer function; Q1 linking rule at 4.6 step 3 and `auth_realms.verified_at`; Q2 revoke on remove and suspend; Q3 escalation rule for role assignment, elevation and access-request approval; column grants for `auth_realms.secret_enc`, `saml_certificates.private_key_enc`, token and key hashes.
- **02**: l.11-12 and l.985: say transaction-local role and GUC, point to 01 4.5; policies use `nullif(current_setting('app.workspace_id', true), '')::uuid` where a zero-row failure is wanted; privileged flag GUCs (`app.security_assign`, `app.bulk_import`, `app.visibility_override`, `app.security_override`) become NOLOGIN roles; one guard-placeholder at l.999 gets a real predicate.
- **06**: rewrite l.16 roles line to match the matrix; remove tenant SELECT on `outbox` (definer debug function behind an admin atom); `support_access_grants` and `instance_operator_scopes` writes only through definer functions (whole feature `Later`, DEC-4); `workspace_account_state` column grants or a view; add `SET search_path` and owner to every `SECURITY DEFINER` function (`next_sync_id`, `audit.write`, `redeem_voucher`, `set_placement`), `ws` taken from the GUC.
- **F06**: one sentence in 1.x tenant isolation (l.1657): the same role rules; no new tables.
- **ADR-011** (outside scope): update the Roles row once the Neon `SET LOCAL ROLE` and BYPASSRLS-via-SQL checks (S4 step 12) have a result.

## AFTER DEC-2 (lock order)
- **02**: add a "Lock order" paragraph to 3.1 `team_counters` with the table from DEC-2; AN-02 `sync_id` column definition; `issues_touch` (l.394): counter-only updates never allocate a `sync_id`; `fillfactor` 85 on `issues`; rollup and `team_issue_counts` upserts sorted by `(team_id, status_category)`.
- **01**: l.200 `authz_version` split into `roles_epoch` and per-subject epoch; remove `issue_shares`, `team_members`, `elevations` from the bump list unless the snapshot reads them; fold the read of the epoch into `app.set_context`'s return (no extra round trip).
- **06**: 9.5 (l.1212) add "lock order step 8, last statement" and the list of what may follow it; 12.2 (l.1625) async sealer (`sealed_at`, hourly batch, anchor over sealed rows) and "audit.write before NextSyncID"; 13.7 quota upserts sorted by key; `reviews.audit_diff_views = all` moves to a non-chained access log or is forbidden.
- **F06**: 4.x `CheckChange` and 5: `FOR KEY SHARE` on the status row in the issue transaction, `FOR UPDATE` in the final deletion or rebind transaction, DB guard rejecting soft-deleted statuses (extend `issues_status_guard`, 03 l.248), dual-workflow validity during rebind (AN-15); RULE-56 note "step 1, never with issue locks".
- **F04, F17, F21** (outside scope): F17 l.857 order of `NextSyncID` (listed first) must follow step 8.

## AFTER DEC-3 (retention, erasure, hold)
- **06 14.3** (l.2270): replace the drop rule with the three classes and the hold-aware drop (skip or copy out to `<table>_held`); add `partition_registry.class`; add a `DEFAULT` partition rule and health gate to every PART-M and PART-D table, 30 days pre-creation; `notification_keeps` for `importance='keep'`; fix retention ranges that contradict (l.312 vs 365 d, l.983, l.2185, l.2241, the 237-row table at l.4599+ regenerated, not hand-edited).
- **06 12** (l.1625-1700): `audit_payloads` side table; `row_hash` over ids and payload hashes (l.1635); anchor lock set to plan retention (l.1665, 2416); update l.3127 "erasure by retention expiry".
- **06 new section 14.5** `erasure_targets` registry and the list of plaintext stores; `webhook_deliveries` and the outbox gain the entity id needed by F19 RULE-13 (`subject_ids` or `(workspace_id, entity_id)` side table).
- **02** (l.753, 762, 765, 1315, 1594): events keep no titles or comment bodies after purge; snapshot redaction path; `issue_undo_entries` retention text reconciled (hourly purge vs "life of the workspace").
- **01**: `users` placeholder and stub purge and `removed` membership rows growth estimate and erasure path.
- **F06**: `field_change_backups` (14 d, up to 1M rows) in the retention matrix.

## AFTER DEC-4 (slices and splits), last
1. **06 extraction** (mechanical): create `06b-account-lifecycle.md` (section 28), `06c-code-reviews.md` (29), `06d-multi-company-control-plane.md` (30), `06e-archive-tiering-and-browser-keys.md` (31, 32) next to `06-...md`; keep the file prefix `06` so `extract.py` assigns domain `06`; update section pointers, ERD blocks, `README-docs-index.md` and `docs/db/README.md` file list. Remove the `0024`/`0029` trial-abuse seeds if the owner accepts "cut until legal sign-off".
2. **Tags**: add a `Tier` line (launch, GA, later) under each table heading in 01, 02, 06 from the lists in DEC-4, and a `tier` field in `extract.py` for the explorer facet; no table removed.
3. **02**: `issue_support` and `issue_stats` 1:1 tables if accepted (move about 25 columns; update the 57-index list); index core subset 15-20 and the 30-day stats review gate; "design in brief" page and a Problem/Goals/Non-goals block.
4. **01**: `01a`/`01b` split at the next version bump; header block (status, owner, supersedes, open items); alternatives and risks tables (snapshot vs SQL vs OpenFGA, global users vs per-workspace, closure table vs recursive CTE).
5. **F06 / F06a / F06b**: add Problem, Goals, Non-goals, Alternatives, Risks (W-B2); glossary of R2, R3, R4, R11, R15, R23, R24, S10, R18, S1, D-sd-12, D-wfc-1, D-F21-15 (W-B4); apply the trim list; unit table re-tagged (23 launch, 6 fields launch, 3 later); `extensions.failures[]` (W-M2); AN-14 below; "requests and fallback" table for the nine items on other features; `f06.gates_enforce` expiry and per-use audit row (Q6); role deletion blocked while referenced (Q7); non-interactive gate failure behaviour (Q10); delete `role_in`, `required_fields` gate types and exemption machinery per the trim list.
6. **Glossary and header** (T11): one `docs/glossary.md` with R-, S-, D-, P-, F-codes; the same header block on every doc.
7. **P-B1 webhook text (Q9)**: 06 4.1 and 4.3 reduced to "F19 normative"; delete l.421 SSRF note, l.459 "resets nothing", l.461 signing text; `custom_headers_enc` and `incoming_webhook_endpoints` bounds come from F19 (AN-13).

### AN-13 Webhook spec alignment (decision-dependent, Q9)
Pointer-only change in 06 4.1 and 4.3; CI diff of the header and signing-string contract between 06 and F19. Not mechanical because F19 has to be read line by line against 06 l.421, 436, 443, 458, 461, 497, 509.

### AN-14 F06 residual contract items (APPLY NOW; small)
- F06 l.252 vs F04 l.312: one `type` base. Use `https://docs.draqen.dev/errors/<code>` (also the form F25 uses); change F04 l.312 `https://draqen.dev/problems/gate_failed` to match (one-line cross-doc patch, F04 owner).
- F06 l.160 and l.1718 `409 field_locked` vs l.276 listing it among `422 validation_failed` codes: remove it from the l.276 list (it is `409`).
- F06 l.1318 `422 type_not_enabled` vs RULE-5 `validation_failed not_enabled_in_team`: use RULE-5 and drop the second spelling.
- F06 l.2072 gate alarm "gate eval p95 > 25 ms" vs `CheckChange` budget p95 8 ms (l.2054): state that the alarm is on gate evaluation alone with its own budget, or set the alarm at 3 times the budget.
- F06 l.2106 "no gate bypass except audited paths": append "and the `f06.gates_enforce` kill switch" until Q6 is applied.
- F06 l.39 contains an editing artefact ("F06 text `Limit(...) int` was wrong"; read the F00 core row); l.155 and l.158 are "not needed" rows in the request table: delete the rows.

### AN-15 F06 status race (decision-dependent, DEC-2)
See AFTER DEC-2, F06 bullet. Test plan gets the case "write into a status while its deletion final transaction commits": expect `status_not_in_workflow` or `422` and no orphaned issue.

---

## Counts after the apply-now set (expected, est.; rerun the build to confirm)
| Metric | Before | After AN-01 to AN-12 |
|---|---|---|
| Hard DDL failures in 01, 02, 06 | 21 | 0 |
| Latent DDL defects | 4 | 0 |
| Blank Type cells | 52 | 0 |
| Duplicate-name statements in 03, 04, 05 | 44 | 0 (after repeating AN-01 there) |
| Explorer tables / columns / indexes | 369 / 5,275 / 822 | 369 / 5,275 / 822 |
| Explorer tenant-scope tables | 330 | 327 (after AN-09) |
| Explorer composite tenant FKs | 457 | 455 (after AN-06 and AN-09) |

Decision effects on the explorer and units are in `DECISIONS-NEEDED.md` per decision.
