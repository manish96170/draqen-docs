# Cross-domain reconciliation rulings (binding, Nov 16)

Written after the six domain files and the two catalogues were produced in parallel. Where a domain file says otherwise, this file wins. Each domain owner edits ONLY its own file and its own addenda file.

## A. Ownership rulings
| # | Subject | Ruling |
|---|---|---|
| R1 | `issue_shares` | Owned by **01 identity-access** (guest/customer sharing). Removed from 02 and 05; they reference it. |
| R2 | `team_issue_types` | Owned by **03**. Columns: workspace_id, team_id, issue_type_id, workflow_id, enabled, position, default_template_id null, sla_policy_id null. 02 references it only. |
| R3 | SLA pause | `sla_pause_rules` (05) is authoritative. **03 drops `statuses.pauses_sla`**; the workflow editor toggle writes/reads a pause rule; blueprint seeds create pause rules (e.g. Support "Waiting on customer"). 02 removes any dependence on `statuses.pauses_sla`. |
| R4 | Settings | The registry-driven `settings` table (03, scopes workspace/team/user, value+source+lock) is the **only** store for registry keys. `teams.settings` and `workspaces.settings` jsonb columns are **dropped** (01 edits). `teams.default_workflow_id` (FK) is added by 03's migration. |
| R5 | `issues` columns (02 owns, must include all) | status_category (denormalised, trigger-kept, plus job `issues.recompute_status_category`), created_by_id (was `creator_id` until Nov 20 batch 14, D-DB-3 b; R5 reworded, the column list is otherwise unchanged; the API/UI keep `creator`), reporter_id, reporter_customer_id, visibility (`internal`/`customer_shared`), intake_source_id, channel (`email,form,slack,api,web,import`), sla_next_due_at, sla_state (`none,ok,at_risk,breached,paused`), has_sla (generated: `sla_state <> 'none'`), demand_customer_count, demand_request_count, demand_revenue, last_customer_reply_at, title_text, unique(workspace_id,id), all FKs to 03/04/05 tables with composite tenant FKs. Names from 05/04 win over 02's earlier `sla_due_at`/`customer_count`. |
| R6 | `issue_events` / `comments` extras | `issue_events` gains chain_id, chain_depth (smallint), origin_tag; actor_type values: `user,apikey,app,rule,loop,integration,sync,import,system`. `comments` gains source (`web,email,api,slack,rule`), email_message_id, customer_seen_at. 02 owns. |
| R7 | `sync_id` | `workspace_sync(workspace_id, last_sync_id)` allocated inside the transaction (events.md section 1.4, D-evt-2 default). Owner **06**; no global sequence anywhere. 02 and 06 text corrected. |
| R8 | Plan | `workspace_plans` (06) is authoritative; **`workspaces.plan` removed** (01). |
| R9 | `users.status` | Allowed values: `active, invited, suspended, deactivated, placeholder` (import placeholder, no login), `stub` (unknown email requester, claimable). `placeholder` and `stub` never count as seats until claimed and active. 01 owns. |
| R10 | Business hours | `calendars.is_default` (05) is the single source; **03 drops `workspace_regional.business_hours`** (the regional editor reads/writes the default calendar through 05's API). |
| R11 | Rule timing | Gates and validators run **in-transaction**; automation rules run **after commit** (events D-evt-4). `09-automation-rules-and-loops.md` is corrected by the integrator. |
| R12 | Names | Event types and permission atoms in domain files must be exactly those in `catalogs/events.md` / `catalogs/permissions.md`. Anything missing is **added to your addenda file**, never silently invented. |
| R13 | `team_key_aliases` | Added to **01** (retired team keys for old-link redirects). |
| R14 | `customers` | Owned by 05; adds `organization_id` (null), `unique(workspace_id,id)`; `workspace_members.customer_id` FK lives in 01. Customer auto-join domains live ONLY in 01 `domain_join_rules`. |
| R15 | Gate definitions | Table owned by **03** (name per 03 file, e.g. `workflow_gates`); 06 references it by that exact name; gate type registry code-side (`gate_types` data in 06 if present, otherwise remove). One of the two must be dropped: **keep 03's `workflow_gates`, 06 keeps only a `gate_types` read-only registry table**. |
| R16 | `email_suppressions` | Owned by 05 (add if absent); 06 integrations reference it. |
| R17 | `oauth_apps` | Owned by 01; 06 `webhooks.oauth_app_id` references it. |
| R18 | Registries | 06 owns `entitlements`, `retention_policies`, `jobs` kinds, notification types, usage counters. Other domains list their contributions in a section **"Registry contributions"** (entitlement keys, job kinds, retention keys, notification types, settings keys). 06 consolidates them (reading the other files). |
| R19 | `worklogs` | 02 owns; add `started_at date`, `is_billable bool`; 04 rollups read them. |
| R20 | `mentions`, `external_refs`, `files` | 02 extends: mentions entity types add document, document_comment, project_update, kb_article; external_refs add connector_id, sync_origin_tag, last_synced_at, last_synced_hash and kinds slug/customer/customer_contact/customer_request; files purposes add share_snapshot, dashboard_report, project_resource. |
| R21 | `reassign_user()` | 01 owns the contract; every domain file includes a section **"User reference columns"** (table.column list incl. polymorphic) so the function and GDPR/export tooling can be generated. |
| R22 | Request GUCs | `app.workspace_id`, `app.user_id`, `app.member_type`, `app.actor_type` set per request/worker; 01 specifies; others reference. |
| R23 | Config drafts | `config_drafts.domain` values: `workflow, fields, roles, rules, blueprint`; 03 owns, others call its API. |
| R24 | Customer-facing names | `statuses.customer_label` (03) per R-7 from 05 accepted. |

## B. How to process this reconciliation (for each domain agent)
1. Read ALL six domain files fully for the parts addressed to you (search their "Requests to other domains" sections for your domain number/name) and `catalogs/events.md`, `catalogs/permissions.md`.
2. Apply the rulings above that touch your file; **accept or reject each request addressed to you** and record it in a new section `## Resolved requests` (table: from, request, decision accepted/modified/rejected, where implemented).
3. Fix every FK or table name that points at another domain so it matches the owner's actual table/column names (verify by reading the owner's file; do not guess).
4. Make every event type and permission atom exactly match the catalogues; for anything missing write a row into `catalogs/addenda/<NN>-events.md` and `catalogs/addenda/<NN>-permissions.md` using the catalogue's table formats (events: full payload schema, consumers, visibility; permissions: full row incl. default grants for the 12 roles).
5. Add `## Registry contributions` and `## User reference columns` sections (R18, R21).
6. Keep DECISIONS-NEEDED consistent (renumber nothing; add `D-<domain>-<n>` only for genuinely new questions).
7. Do not edit other files except your own addenda files. Final reply: under 150 words: what changed, counts of events/atoms added, unresolved conflicts you could not settle.

---
# Round 2 rulings (after reconcile pass 1)

| # | Subject | Ruling |
|---|---|---|
| S1 | `sla_stats_daily` | **Owned by 04** (rollup family). 04 and 05 each dropped it; 04 must define it (dimensions: workspace, team, policy, priority, customer, assignee, day; counts: started, responded, resolved, breached, at_risk; sums for response and resolution seconds; percentiles stored as t-digest or p50/p85/p95 columns), 05 only supplies the source events/fields. |
| S2 | BI role | **`draqen_reporting`** (schema `reporting`). 06 renames `draqen_bi`. |
| S3 | Demand revenue column | **`issues.demand_revenue_cents`** (bigint, 05 writes); filter field name `demand.revenue`; widget specs and text in 04 use this. |
| S4 | SLA manage atom | `sla.policy.manage` (catalogue atom). `sla.manage` is not an atom; fix in 03 and its addendum. |
| S5 | Assignee display setting values | `team` (team name only), `names`, `hidden` (catalogue). 03's `team_name` becomes `team`. |
| S6 | Customer org on issue | `issues.customer_id` = the customer organisation the ticket belongs to (visibility input). **`reporter_customer_id` is dropped** (derive from the reporter's membership). 02 and 05 align every predicate and index. |
| S7 | Share vs internal | An explicit `issue_shares` grant makes an `visibility='internal'` issue visible to that grantee (deliberate act, audited, needs `issue.share`); the customer **hide label still wins**. 02 and 05 state the same rule. |
| S8 | Stub requesters | 01 relaxes the `workspace_members` CHECK so `member_type='customer'` stub requesters may have `customer_id` NULL until their domain/contact maps to an org. |
| S9 | Actor type spelling | One list everywhere: `user, api_key, app, rule, loop, integration, sync, import, system, share_link`. R6 and events.md envelope enums use it. |
| S10 | Transition restrictions storage | `workflow_transition_acl` (03) is authoritative; `permissions.md` section 1.6 is a description of how the dynamic atom `workflow.transition.<from>.<to>` is evaluated against that table (no per-transition rows in `role_permissions`). |
| S11 | `rule_run.completed` | Emitted only for persisted runs (D-auto-17 default); catalog text corrected. |
| S12 | Notification type seeds | 06 seeds `project_update`, `view_match`, `release_notes` (and every type listed in 04/05 addenda). |
| S13 | Retention overlap | 06's `deleted_items` policy and settings `issues.trash_retention_days`/`undo_window_hours`: the **setting is the workspace-facing value**, `retention_policies` row reads it (single source). |
| S14 | Job kinds | 06 consolidates job kinds from all `Registry contributions` and marks owners; no `pending` items remain. |
| S15 | `issue_events` team_id | 02 adds `team_id` (denormalised) to `issue_events` (04 flow stats need it). |
| S16 | `app.actor_type` | Only spelling; any `actor_kind` remnant is a bug. |

# Round 3 rulings (after interview patches, Nov 17)
| # | Subject | Ruling |
|---|---|---|
| T1 | Instance admin realm | 01's separate **`instance_auth_realms`** table is authoritative; 06 must not model it as an `auth_realms` row with NULL workspace_id (06 references 01's table). |
| T2 | Job kind enum | `retention_cleanup` is added to the `job.started.kind` enum in `catalogs/events.md` (done via addenda 06; integrator folds it in when catalogs are merged). |
| T3 | Security levels plan | Entitlement `security_levels`: **Plus and above** (Jira-style feature; Free/Pro no). |
| T4 | ADR-006 | Amended for SAML (native SP + OIDC broker) and instance-admin realm. |
| T5 | Catalog merge | A final **catalog merge** step folds `catalogs/addenda/*` into `catalogs/permissions.md` and `catalogs/events.md` (regenerated by script from one machine-readable source) before implementation starts. |
