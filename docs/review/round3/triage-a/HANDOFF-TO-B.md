# HANDOFF TO TRIAGE B APPLY: items from the triage A apply (round 3 data-model decisions)

Date: 22 Nov 2026. Written by the triage A apply (owner "take your picks", `features/DECISIONS-ANSWERED.md` batch 19). This pass edited `data-model/01, 02, 06` (now `06`, `06b` to `06e`), `F06` (F06a), the new `F06b`, `F00` units, ADR-011 and ADR-001 text and `docs/db`. It did **not** edit S1, F05, F17, F21, F30 or any other file listed here. Lock order and retention classes are shared decisions: the canonical tables are `data-model/02` 3.1 (lock order) and `data-model/06` 14.1 and 14.3 (retention classes S, M, L).

## Shared rules to apply in your files

1. **Lock order** (`02` 3.1): config publish, status `FOR KEY SHARE`, `team_counters`, issue rows, other rows, epochs, **`NextSyncID` as the last locking statement**; `audit.write` before it; consumers in their own transactions, upserts sorted by key.
2. **Retention classes** (`06` 14.1): S (outbox 7 d, consumer_inbox 2 d, change_log 30 d, sync_log 30 d), M (90 d fixed: rule_runs, rule_run_actions, webhook_deliveries, webhook_event_payloads, receipts, notification_deliveries, mcp_usage_log), L (notifications 13 months, audit by plan, issue_events per 02). Per-workspace knobs only for `notifications_read` and `audit_log`.
3. **Roles, not flags** (`01` 4.5): `app.bulk_import`, `app.security_assign`, `app.security_override`, `app.visibility_override` are NOLOGIN roles entered with `SET LOCAL ROLE`. No runtime role has BYPASSRLS. The GUC is not a boundary.
4. **`authz_version` is gone as one counter** (`01` 3.1.2): the snapshot key is `(workspaces.roles_epoch, workspace_members.authz_epoch)`, both returned by `app.set_context`.
5. **Moved columns** (`02` 3.6a, 3.6b): `sla_next_due_at`, `sla_state`, `has_sla`, `demand_*`, `last_customer_reply_at`, `last_agent_reply_at` now live on `issue_support`; `child_count`, `child_done_count`, `comment_count`, `external_comment_count`, `attachment_count`, `customer_attachment_count`, `time_spent_s`, `rollup_*` on `issue_stats`. API and event field names are unchanged. `issues.is_support_item` is a plain column set by the service, and `issues.sync_id` is a defined nullable column.

## Per file

| File | What B must change | Source |
|---|---|---|
| F17 | `NextSyncID` position (was listed first, l.857 area) must follow step 8; user-private state (read, unread, snooze) uses the per-user cursor (F00 U65) not `workspace_sync`; the apply path reorder; `issues.sync_id` now defined; `authz_version` text; async audit sealer does not touch the request path | DEC-2, N-M1 |
| F21 | importer chunk order (`NextSyncID` last, once per chunk); `BulkWriter` runs as role `draqen_bulk_import` instead of `app.bulk_import='on'`; `import_bypass_grants` and `import_bypass_grant_teams` are in migration 0015 (06 22); `import_created_entities.before` and `sync_errors.payload` are in the erasure registry (06 14.5) | DEC-1, DEC-2, DEC-3 |
| F05 | comment, attachment and worklog counters go to `issue_stats`, never `issues`; the reply timestamps go to `issue_support`; estimate scale on the team with a conversion job (Q8); `security.show_hidden_counts` is false and not launched | DEC-4, Q8 |
| S1 | replace the flags `app.security_assign`, `app.security_override` and any `security_level_override` GUC wording with the NOLOGIN roles `draqen_security_assign` and `draqen_security_override`; `security_level_guard` policy now uses `pg_has_role(current_user, 'draqen_security_override', 'member')`; the hidden-count query stays not launched | DEC-1 |
| F30 | archive tables fall under class L and the hold-aware drop; `archive_tombstones` and `issue_archive_search` are erasure targets (06 14.5); erasure tombstones use the registry | DEC-3 |
| F04 | one `type` base `https://docs.draqen.dev/errors/<code>` (F04 l.312 still has `https://draqen.dev/problems/gate_failed`); `issues.sla_*`, `demand_*`, counters live on side tables; counter-only updates allocate no `sync_id`; `NULLS NOT DISTINCT` or `client_payload_hash` for `ux_issues_client_id` (AN-12, owner choice open) | AN-12, AN-14, DEC-4 |
| F15 / 05 (SLA engine) | `sla.Recompute` writes `issue_support`, not `issues`; the generated `has_sla` is on `issue_support`; index 14, 16, 20, 41 moved with it | DEC-4 |
| F19 | RULE-13 uses `outbox.entity_id` and the new `webhook_deliveries.entity_id`; 06 section 4 now says "F19 normative"; add the CI contract diff (header list and signing string, F19 vs `12-api-conventions`) | DEC-3, Q9 |
| F22 | retention matrix is the 06 14.1 table (classes, only two per-workspace knobs); legal hold: batch purge skips, partition drop copies out; `audit_payloads` and `audit.payload_days`; `notification_keeps`; legal wording is "needs counsel review" | DEC-3 |
| F01 | authorizer connects as `draqen_authn` from migration 0006 (no `draqen_app` fallback); linking rule Q1; `auth_realms.verified_at`; `auth.redeem_refresh` in the inventory | DEC-1, Q1 |
| F02 | Q2 (revoke keys, grants, sessions on remove and suspend, no revival) and Q3 (granter holds every atom; `owner` never eligible); role assignment uses the per-subject epoch | Q2, Q3 |
| F03 / data-model 03 | drop `field_requirement_exemptions` (F06b trim list) and the `block_publish` and `waiting_backfill` states; extend `issues_status_guard` (03, l.248 area) with `FOR KEY SHARE` and the soft-deleted status check (F06-41); `field_change_backups` is 14 d, up to 1M rows; `workflow_transition_acl` bumps `roles_epoch` | DEC-4, DEC-2 |
| data-model 04, 05 | no tier tags yet (this pass tagged 01, 02, 06 only; the extractor and manifest treat untagged tables as launch for ordering); duplicate `CREATE INDEX` names of 03, 04, 05 were removed from the generated DDL; SLA and demand writers move to `issue_support`; `customer_request_issues` rollup target | DEC-4, DEC-5 |
| F26 / F27 | F27: partition job 30 days ahead, default partitions and the write gate alarm, the sealer schedule (`audit.seal` hourly), no BYPASSRLS role in CDK; F26: nothing beyond `sync_id` nullable | DEC-2, DEC-3 |
| F28 / F29 | `reviews.audit_diff_views = all` no longer writes one chained audit row per view (06 12.2, counter `review_diff_views`); the `06c` file now holds section 29 | DEC-2 |
| catalogs | the tool run (`merge.py`) is unchanged, but atoms `ops.outbox.debug`, `support.*` and events `system.partition_default_used`, `erasure.completed` are named in 06 and need an addendum entry in B's pass | DEC-1, DEC-3 |

## Not fully applied here (open for the next writer)

- AN-11 formatting: only the blank line after tables was fixed in 01, 02, 06; escaped pipes at the two table cells, the `//` comments in `json` fences (01, 06 5.x) and the over-2,000-character lines were not touched.
- AN-10 cross-reference corrections: done for the clear cases (01 3.11, 02 3.28.6, 02 table count); the remaining section pointers in 02 (l.230 "s4", l.1006 "3.12 note below", l.1470 row F25) were not re-verified.
- AN-12 `client_id` null gap in `ux_issues_client_id`: needs the F04 owner.
- Webhook alignment (AN-13): pointer paragraph and two deletions only; the line by line comparison of 06 4.1 and 4.3 with F19 is open.
- Explorer: 03, 04, 05 have no `tier`; the facet shows "tier: launch/GA/later" for 01, 02, 06 only.
- The `SET LOCAL ROLE` through the Neon pooler check (S4 step 12) is still U; the fallback (two connection pools) is written in ADR-011.
