# Data model: 06b account lifecycle (section 28)

Split out of `06-automation-integrations-platform.md` in round 3 (DEC-4, mechanical, no content change). Section numbers, table names, migration tags and the domain key `06` are unchanged; the DB explorer still shows these tables under domain 06. The generated DDL of all 06 files is `db/ddl/06-automation-integrations-platform.sql`.

## Owner-answer patches (Nov 17)
Source: `features/DECISIONS-ANSWERED.md` batches 1, 2, 3, 5, 6. Sections 28.x continue the numbering of this file; migrations in 28.11. Legal caveats of the ban requirement (hosted deployments only; GDPR access/portability; best-effort detection; hashed identifiers with purpose and retention) are binding and repeated where they change a column.

### 28.1 Overview and ownership
| Table | Level | Purpose |
|---|---|---|
| `deployment_licences` | INST (no `workspace_id`) | one current row per deployment: hosting, trial/grace clocks, enforcement mode, link to the signed `licenses` file (13.6) |
| `workspace_account_state` | INST-with-tenant-read (has `workspace_id`; tenant `SELECT` only) | current base state of a workspace and its read-only exceptions (workspace, team, project) |
| `ban_events` | INST, append-only | ledger of every state transition and exception |
| `account_identifiers` | INST | keyed hashes used by the trial-abuse matcher |
| `trial_abuse_signals` | INST | review queue: new trial resembles an expired/banned/abusive account |
| `automation_detections` | INST | bot/automation signals (best effort), mostly from banned scopes |
| `instance_alerts` | INST | superadmin console feed (ban/abuse/licence items, acknowledge) |

`licenses` (13.6) stays the store of the uploaded signed licence file; `deployment_licences` is the state holder and references it (`license_id`). `workspace_plans.status` (13.4) keeps describing **paid-plan** health (`past_due`, `grace`); the trial -> grace -> ban lifecycle below is a separate, stricter layer evaluated first (`workspace_account_state`), and `plan.changed source=trial|grace_expired` (F25 addendum) is still emitted at the same moments. Roles: DB writes by `draqen_instance` / `draqen_system` only; tenants read their own `workspace_account_state` rows (RLS `workspace_id = app.workspace_id`) so the ban screen and authorizer can render, and nothing else.

### 28.2 `deployment_licences`
**Tier:** GA

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| hosting | text | no | `'ours'` | CHECK in (`ours`,`customer`) (F25 `deployment.hosting`) |
| ban_enforced | boolean | no | | defaults true for `ours`, false for `customer` (instance config `licence.ban_enforced`); false means the lifecycle only gates features (Free limits) |
| source | text | no | `'first_boot_trial'` | `first_boot_trial`, `licence_file`, `subscription`, `manual` |
| license_id | uuid | yes | | FK `licenses(id)` (the active signed file when `source='licence_file'`) |
| state | text | no | `'trial'` | CHECK in (`trial`,`grace`,`banned`,`active`,`free`); `free` = customer-hosted fall-back (no ban), `active` = valid licence or paid |
| trial_started_at | timestamptz | no | now() | first boot; stored once, also inside the signed install record |
| trial_ends_at | timestamptz | no | | `trial_started_at + trial_days` (instance config `licence.trial_days`, 30) |
| grace_ends_at | timestamptz | yes | | `trial_ends_at + grace_days` (`licence.trial_grace_days`, 30) when the trial lapses without licence/payment |
| banned_at | timestamptz | yes | | |
| state_changed_at | timestamptz | no | now() | |
| install_record | bytea | yes | | signed first-boot record (anti clock rollback and re-install) |
| instance_fingerprint | text | yes | | same value as `licenses.instance_id` |
| is_current | boolean | no | true | partial unique `(is_current) WHERE is_current` (one current row); history rows kept |
| created_at | timestamptz | no | now() | instance table: no `workspace_id` |
| updated_at | timestamptz | no | now() | |
| version | int | no | 1 | |

Constraints: `CHECK (state <> 'banned' OR ban_enforced)`; `CHECK ((state IN ('grace','banned')) = (grace_ends_at IS NOT NULL OR state = 'banned'))`. Transitions only through `licensing.Transition()`, daily job `licence.lifecycle_tick` (and on licence install/payment): `trial` -> `grace` (at `trial_ends_at`), `grace` -> `banned` (at `grace_ends_at`; `ban_enforced` true) or `free` (not enforced), any -> `active` (valid licence installed or payment confirmed), `banned` -> `active` only by superadmin action or the automated payment hook. For multi-workspace hosted deployments the trial belongs to the **workspace** (each hosted workspace gets its own base row in `workspace_account_state`, 28.3); the deployment row then tracks the instance's own licence only. Events: `account.trial_started`, `account.grace_started`, `account.banned`, `account.unbanned` (28.9). Retention: forever.

### 28.3 `workspace_account_state`
**Tier:** GA

One **base** row per workspace (scope `workspace`, state `trial|grace|banned|active`) plus any number of **exception** rows (`readonly_exception`) scoped to the workspace, a team or a project.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| workspace_id | uuid | no | | FK `workspaces(id)` (01); composite unique `(workspace_id, id)` |
| scope_type | text | no | `'workspace'` | CHECK in (`workspace`,`team`,`project`) |
| scope_id | uuid | no | | equals `workspace_id` for scope `workspace`; team/project validated by trigger (composite existence check, same pattern as `settings`) |
| state | text | no | `'trial'` | CHECK in (`trial`,`grace`,`banned`,`active`,`readonly_exception`) |
| source | text | no | `'trial_clock'` | `trial_clock`, `deployment_licence`, `subscription`, `superadmin` |
| deployment_licence_id | uuid | yes | | FK `deployment_licences(id)` (propagated state) |
| trial_started_at, trial_ends_at | timestamptz | yes | | base rows only |
| grace_started_at, grace_ends_at | timestamptz | yes | | base rows only |
| banned_at | timestamptz | yes | | |
| ban_reason_code | text | yes | | `trial_expired`, `grace_expired`, `payment_failed`, `abuse`, `manual` (CHECK) |
| ban_note | text | yes | | <= 1000 chars, shown in the console only |
| allow_export | boolean | no | false | exception rows only: lets a read-only grant also export; settable only by an instance admin with a reason; audited |
| granted_by_id | uuid | yes | | `users.id`; **required** for exception rows and superadmin-sourced base transitions |
| granted_at | timestamptz | yes | | |
| expires_at | timestamptz | yes | | exception rows: null = until revoked or reinstated, otherwise <= 365 days ahead (UI default 90) |
| revoked_at / revoked_by_id | timestamptz / uuid | yes | | exception rows only; revocation never deletes the row |
| version | int | no | 1 | optimistic concurrency for console actions |
| Std | | | | |

Tenant read path (DEC-1): `draqen_app` has `SELECT` on the view `workspace_account_state_public` (`workspace_id`, `scope_type`, `scope_id`, `state`, `effective_from`, `expires_at`) and no grant on the table; writes only by `draqen_instance` through the console functions. Constraints: PK(id); unique(workspace_id, id); partial unique `(workspace_id) WHERE state <> 'readonly_exception'` (exactly one base row per workspace; the row is created by `workspaces.Create`, so the table is never empty for a live workspace); `CHECK (state <> 'readonly_exception' OR (granted_by_id IS NOT NULL AND granted_at IS NOT NULL))`; `CHECK (scope_type = 'workspace' OR state = 'readonly_exception')` (base rows are workspace-scoped); `CHECK (state <> 'banned' OR banned_at IS NOT NULL)`; `CHECK (allow_export = false OR state = 'readonly_exception')`.
Indexes: unique base row above (authorizer lookup, hot, cached 5 s); `(workspace_id, scope_type, scope_id) WHERE state = 'readonly_exception' AND revoked_at IS NULL` (exception lookup per request); `(expires_at) WHERE state = 'readonly_exception' AND revoked_at IS NULL` (expiry job); `(state, grace_ends_at)` (lifecycle tick); `(state) WHERE state = 'banned'` (console list).
RLS: SELECT `workspace_id = app.workspace_id`; INSERT/UPDATE/DELETE only `draqen_instance`/`draqen_system` (no tenant write policy). `trg_bump_authz_version` (01) is attached so the authorizer snapshot refreshes within seconds. Events: `account.trial_started` (workspace create, first boot), `account.grace_started`, `account.banned`, `account.unbanned`, `account.readonly_granted`, `account.readonly_revoked`; expiry of an exception emits `account.readonly_revoked` with `reason='expired'` (job `licence.exception_expiry`, hourly). Plan interplay: while the base state is `trial` the workspace's effective plan is `enterprise` (entitlement resolver reads `source='trial'`); after `grace` it keeps entitlements, with a banner; when `banned` every data entitlement is moot (28.8); `unbanned` returns the base row to `active` (paid) or back to `grace` with a fresh `grace_ends_at` (superadmin chooses, default `active`). A hosted workspace is created by the instance superadmin only (D-F03-4; instance config `workspaces.self_service_signup` default false), and the base row starts in `trial` (hosted) or copies the deployment state (single-tenant installs).
Effective state rule (service `accountstate.Effective(ws, scope)`): (1) if base `state <> 'banned'` -> allowed (banner flags per state); (2) if base `banned`: an unrevoked, unexpired exception row whose scope covers the resource (workspace > team > project; a project exception covers only that project's data, a team exception that team's data and projects) -> **read-only allowed**, writes/exports/imports denied unless `allow_export` (exports only); (3) otherwise denied with the banned payload. Result cached with key `(workspace, scope chain)`.

### 28.4 `ban_events` (append-only ledger)
**Tier:** GA

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK (UUIDv7) |
| workspace_id | uuid | yes | null for deployment-level transitions |
| deployment_licence_id | uuid | yes | |
| scope_type, scope_id | text, uuid | yes | exception scope |
| event | text | no | CHECK in (`trial_started`,`grace_started`,`banned`,`unbanned`,`readonly_granted`,`readonly_revoked`,`readonly_expired`,`reinstated`) |
| from_state, to_state | text | yes | |
| actor_kind | text | no | `instance_admin`, `system`, `billing_hook`, `licence_hook` |
| actor_user_id | uuid | yes | `users.id` for `instance_admin` |
| reason_code | text | no | |
| note | text | yes | |
| allow_export | boolean | yes | for readonly grants |
| request_id, ip | text, inet | yes | |
| created_at | timestamptz | no | |

Constraints/indexes: `REVOKE UPDATE, DELETE`; unique `(workspace_id, event, created_at)` not required; index `(workspace_id, created_at DESC)` (console history), `(event, created_at DESC)`. Every row is mirrored by the instance audit (`instance_audit_log`, 17.3) and the workspace `audit_log` (`actor_type='system'`, visible as "Draqen operator"). Retention: 7 years. Not partitioned (volume: tens of rows per workspace in its life).

### 28.5 Trial-abuse matching: moved

Cut from the schema until legal sign-off (round 3, DEC-4). The proposal text is kept in the appendix "Legal sign-off required" at the end of this file; `account_identifiers`, `trial_abuse_signals` and `automation_detections` are not tables of the schema, not in migration `0024` and not in the explorer.

### 28.6 `instance_alerts` and `instance_config` additions
**Tier:** GA

`instance_alerts` (console feed): `id`, `kind` (`ban`, `trial_abuse`, `automation`, `licence`, `exception_expiring`), `severity` (`info`,`warning`,`critical`), `ref_table`, `ref_id`, `title_key`, `payload jsonb {v:1,...}`, `created_at`, `acknowledged_by_id`, `acknowledged_at`; index `(acknowledged_at NULLS FIRST, created_at DESC)`. Notification delivery: in-app plus email to all active `instance_admins` through `system_notice` (deduped by `kind+ref_id`).
**`instance_config` seed keys added** (17.2): `licence.trial_days` (30), `licence.trial_grace_days` (30), `licence.ban_enforced` (true hosted, false customer-hosted), `licence.ban_after_grace` (true), `licence.readonly_after_grace` (false), `account.exception_max_days` (365), `abuse.match.threshold_flag` (5), `abuse.match.threshold_notify` (8), `abuse.match.weights` (json), `abuse.hash_retention_months` (24), `abuse.dismissed_retention_days` (90), `automation.detect_enabled` (true), `automation.block_threshold` (40), `automation.detection_retention_days` (180), `workspaces.self_service_signup` (false), `auth.break_glass_enabled` (false everywhere), `auth.trusted_issuers`, `auth.local_bootstrap_after_sso` (false), `integrations.custom_chat_apps` (false hosted, **true** in the on-prem profile), `reports.renderer_available` (false; deployment flag `reportsRenderer`). `failover`, `primaryRegion` and secondary regions are CDK context (infrastructure), not config rows. `instance_config.key='instance_admins'` mirror stays as in 17.3; the authoritative instance-admin and instance-realm tables are 01's `instance_admins` and `instance_auth_realms` (T1: 17.3's "auth_realms row with null workspace" wording is superseded).

### 28.7 Superadmin console data (per deployment)
Pages and their sources (all through `draqen_instance`, no tenant data): Workspaces (`instance.workspace_summary` + account state), Licences and trials (`deployment_licences`, `licenses`, `workspace_account_state`), Bans (state + `ban_events`), Trial-abuse flags (`trial_abuse_signals` joined to `instance.workspace_summary` for both workspaces), Bot detections (`automation_detections`), Alerts (`instance_alerts`), Vouchers, Usage, Health, Config. Actions require a reason and write both audit logs: ban (`instance.account.ban`), unban/re-enable (`instance.account.unban`), grant/revoke read-only exception (`instance.account.readonly.manage`), dismiss/confirm a trial-abuse flag (`instance.abuse.review`), acknowledge/ignore a detection (`instance.automation.review`). View `instance.workspace_summary` gains `account_state`, `trial_ends_at`, `grace_ends_at`, `banned_at`, `active_exceptions` (count). No new flags are needed on `users`. First-login rules for the bootstrap superadmin are 01 P3.

### 28.8 Enforcement hook points
| # | Hook | Component | Behaviour for a banned scope |
|---|---|---|---|
| H1 | Authorizer (API Gateway Lambda authorizer / middleware) | after token and membership checks, before routing | `accountstate.Effective` (cache 5 s, invalidated by `authz_version`) -> `403 account_banned`; open routes: auth, `/v1/health`, `/v1/version`, billing/payment, `GET /v1/account-state`, console |
| H2 | `authz.Can` / `authz.Plan` (01 P4) | every data atom | deny reason `account_banned` before role evaluation; exception rows allow read atoms only |
| H3 | Export | `export_jobs` create, scheduled export run, file download presign, BI/`reporting` credentials, SIEM `audit_sinks`, report snapshots | refuse with the banned payload; running jobs are cancelled (`job.failed reason=account_banned`); downloads of existing export files denied; `allow_export` exception lifts only this hook |
| H4 | Import and sync | `import_jobs`, `sync_connectors` polling and webhooks (both directions), incoming webhook endpoints | refuse/pause (`sync_connectors.status='paused'` with `status_detail='account_banned'`), inbound events rejected, connector state restored on unban |
| H5 | Egress channels | outbound webhooks, Slack/Teams routes, email out, git links, MCP/OAuth tokens, SSE/realtime | deliveries not attempted (`webhook_deliveries` rows `skipped`), SSE streams closed with `account_banned`, MCP returns the flags |
| H6 | UI | SPA | renders only the ban screen from `GET /v1/account-state`, purges workspace caches and the service worker |
| H7 | Detection | request middleware on banned scopes | collects signals, writes `automation_detections`, alerts superadmin (blocking already happened in H1) |
| H8 | Workers | job runner | jobs for a banned workspace are not dispatched (`jobs.status='deferred'`, reason `account_banned`) except platform jobs (retention, billing, lifecycle tick); data deletion requested by the customer remains possible through the console |

**Denial payload** (`12-api-conventions.md` 15): `{type:"account_banned", status:403, account_banned:true, data_extraction_prohibited:true, instruction:"<plain-language: this account is banned; the data must be deleted and must not be copied, exported or used>", scope:{type,id}, readonly_available:false, contact:"<billing url>"}`; advisory text for well-behaved agents, the control is the denial. Data protection note: for deployments we host, banned customers keep the legal right to access/portability of personal data; the process is a documented off-platform request path (legal review required).

### 28.9 Events, atoms, jobs, entitlements
- **Events** (registered in `catalogs/addenda/Z1-events.md`): `account.trial_started`, `account.grace_started`, `account.banned`, `account.unbanned`, `account.readonly_granted`, `account.readonly_revoked`, `trial_abuse.flagged`, `trial_abuse.reviewed`, `automation.detected`, `automation.blocked`. All internal, instance audit, SIEM. Relayed here to `instance_audit_log` and the workspace `audit_log`.
- **Permission atoms** (`Z1-permissions.md`): `instance.account.ban`, `instance.account.unban`, `instance.account.readonly.manage`, `instance.abuse.review`, `instance.automation.review` (instance scope, never role-grantable, granted to every active `instance_admins` row). (F25's single draft ban-manage atom is superseded by the three `instance.account.*` atoms.)
- **Job kinds** (24.2): `licence.lifecycle_tick` (daily, queue `jobs-maintenance`, event_kind `-`), `licence.exception_expiry` (hourly), `trial_abuse.scan` (event + nightly), `trial_abuse.purge` (daily: identifiers past `retain_until`, dismissed signals past 90 days), `automation.detections_purge` (daily; truncates IPs after 30 days), `identity.expire_org_grants`, `identity.purge_recovery_links` (owner 01).
- **Retention targets** (14.0): `trial_abuse.identifiers` (24 months after last ban/expiry, fixed), `trial_abuse.signals` (dismissed 90 days; others 24 months), `automation.detections` (180 days, instance-configurable), `ban_events` (7 years, fixed).
- **Entitlements**: `reports.snapshots` (boolean; **Enterprise T**, Free/Pro/Plus F, Internal T; requires instance `reports.renderer_available` and workspace `reports.renderer=on`), usage counter `report_renders` (per month, meter row in 24.5; limit `reports.renders_per_month`, unset = unlimited). `members_all_admin` unchanged. D-F25-9: `issues.max` basis **counts archived issues** (the metric query is `deleted_at IS NULL`, archived included) and the UI quota text says so.
- **Free-plan limits (D-F03-5 / D-F06-6)**: in the matrix (section 25) the Free column of `custom_fields.max`, `workflow_custom`, `terminology`, `gates`, `issue_types_custom` and related customisation keys loses any extra cap; Free keeps only Linear's limits (2 teams, 250 issues, 10 MB uploads). Row edits are listed in 28.10.

### 28.10 Integrations: Jira REST adapter and chat tags
- **Jira Server/DC (D-F21-3, both paths).** File path: `import_jobs.source='jira_file'` (unchanged). Direct path: `integrations.type='jira_server'` with `variant='self_hosted'`, `auth_method='pat'` (secret in `config_enc` as `{v:1, pat}`; base URL https only, `custom_ca_pem` allowed), and either an `import_jobs` row with `source='jira_server_rest'` (one-off) or a `sync_connectors` row `system='jira_server'` (ongoing; two-way only when feature flag `f21.sync_two_way` is on for the workspace, D-F21-11). `integrations.config` schema for `jira_server` (additive, `v:1`): `{"api_version":"2","page_size":50,"max_rps":4,"burst":8,"retry":{"honour_retry_after":true,"max_attempts":6,"backoff_s":[1,2,4,8,16,32]},"timeout_s":30,"jql_scope":null,"user_match":"email"}`; pagination `startAt/maxResults` with a stable ordering by `updated`/`id` and the cursor kept in `import_jobs.checkpoint` / `sync_connectors.cursor`; rate-limit handling honours `Retry-After` and slows the shared limiter (`rate_limit_buckets` key `integration:<id>`). No new table: errors land in `import_errors` / `sync_errors`, entity mapping in `external_refs` (02) with connector id.
- **Chat tags (D-F20-2).** `#internal`, `#customer`, `#external` prefix parsing happens in the chat handler (F20); no table. `chat_thread_messages` (6.5) already records the produced comment id and visibility; the tag-stripped text is what is stored in `comments`, the raw message is not kept. Audit: `comment.created` carries `source='slack'|'teams'`.
- **One shared chat app per instance (D-F20-1).** `integrations` rows of type `slack`/`teams` use the shared app credentials from `instance_config` unless `integrations.custom_chat_apps` is true **and** the workspace registered its own (`integrations.config.app_mode='custom'`, new optional key; app secrets in `config_enc`). Always allowed in the on-prem profile.

### 28.11 Resolved requests, requests to others, migrations
| From | Request | Decision | Where |
|---|---|---|---|
| F25 7.11 / U28-U33 | state machine, exceptions, ban ledger, abuse queue, detections, deploy password | Accepted; table names as assigned (`deployment_licences`, `workspace_account_state`, `ban_events`, `trial_abuse_signals`, `automation_detections`) plus `account_identifiers`, `instance_alerts` | 28.1-28.7 |
| F01 U31-U33 | enforcement in authorizer / `authz.Can` | Accepted; 01 P4 | 28.8 |
| F21 U33 | export/import/sync block | Accepted | 28.8 H3, H4 |
| F21 D-F21-3, D-F21-11 | Jira REST adapter, two-way flag | Accepted, no new table | 28.10 |
| F20 D-F20-1, D-F20-2 | shared apps, chat tags | Accepted, config only | 28.10 |
| F23/F27 | renderer default off, entitlement and meter | Accepted | 28.9 |

Requests to other domains: **01** attach `trg_bump_authz_version` to `workspace_account_state` (01 migration 0031); **01** invitation checks read `customers.invite_any_domain` (03); **02** `comments.source` accepts `teams`; **03** registry keys listed in 03 patches; **04** `reports` snapshot path checks `accountstate`; no other domain changes.
User reference columns (R21) added: `workspace_account_state.granted_by_id`, `revoked_by_id` (keep, instance actors), `ban_events.actor_user_id` (keep), `trial_abuse_signals.reviewed_by_id` (keep), `automation_detections.user_id` (rewrite on merge, keep on erasure as hashed reference only), `automation_detections.reviewed_by_id` (keep), `instance_alerts.acknowledged_by_id` (keep).
Migrations (continue section 22):
23. `0023_deployment_licences_account_state`: `deployment_licences`, `workspace_account_state` (+ scope triggers, partial uniques, RLS select policy), `ban_events` (revoke update/delete), first-boot seeding function `licensing.seed_first_boot()` (creates trial row and base rows for existing workspaces with `trial_started_at = workspaces.created_at`, `source='deployment_licence'`; **never retroactively bans**: existing hosted workspaces start a fresh 30-day trial window, flagged for review before release).
24. `0024_instance_alerts`: `instance_alerts`, retention targets, job kinds (the trial-abuse and automation-detection tables were cut until legal sign-off, see the appendix).
25. `0025_instance_config_owner_answers`: seed keys of 28.6; view `instance.workspace_summary` extended; `feature_flags` row `f21.sync_two_way` (disabled, workspace-targeted).
26. `0026_import_jira_rest_pat`: widen `import_jobs.source` and `integrations.auth_method` checks, `integrations.config` JSON schema for `jira_server`, optional `app_mode`.
27. `0027_entitlements_owner_answers`: `reports.snapshots` entitlement and `plan_entitlements` rows, `report_renders` usage counter, Free-plan cap removals in the matrix, `issues.max` metric text.

### 28.12 Owner-answer patches, batches 6-8 (Nov 17)
Source: `features/DECISIONS-ANSWERED.md` batches 6, 7, 8. Additive; continues 28.11 migrations.

| ID | Change | Where |
|---|---|---|
| D-F03-5 / D-F06-6 | Free-plan extra limits **removed** from the plan x entitlement matrix (section 25): `custom_fields.max` 200, `workflows.max` null, `workflow_custom`, `terminology`, `issue_types_custom` T on Free. Free keeps only Linear's limits: `teams.max` 2, `issues.max` 250, `upload.max_bytes` 10 MB. Plan seeds (`plan_entitlements` rows for plan `free`) follow the matrix; no `plan_entitlements` row may carry a Free-only customisation cap | section 25, migration 28 |
| D-F25-9 | `issues.max` basis: **archived issues count**. Usage gauge `issues_active` = `count(*) WHERE deleted_at IS NULL` (archived included); archive/unarchive does not change it; UI quota text says "archived issues count". 02 `issues.CountActive` implements it | 24.5 counter definition |
| D-F25-5 | Flag `billing.credit_removed_seats` (bool, default **false**, already seeded in `instance_config` 17.2; confirmed, no tenant setting): removing a seat mid-term gives no credit; `billing.proration_trueup` adds credit lines only when true | billing job |
| D-F03-2 | Entitlement `sub_teams.max_depth`: Plus 1, Enterprise 5 (matrix row above); service check `422 team_depth_plan_limit` | 01 P5 |
| D-F03-4 | Workspace creation by instance admin only: setting/instance config `workspaces.self_service_create` (bool, default **false**, `instance_config`, 17.2; supersedes the earlier seed key `workspaces.self_service_signup`, which is kept as a read alias); when false `POST /v1/workspaces` answers `403 workspace_creation_instance_only` for non-instance admins and only `instance.workspace.create` actors (console) may create. Signup flow stays hidden. Consumed by 01 bootstrap | 17.2 seed, 01 P6 |
| D-F19-7 | Webhook auto-disable threshold default 5 exhausted deliveries, configurable per webhook 3-20 (`webhooks.auto_disable_after`); the `webhook.auto_disabled` payload (`consecutive_failures`) is unchanged | 6.x webhooks |
| D-F14-5 | CRM connectors Salesforce and HubSpot: `integrations.type` gains `salesforce`, `hubspot` (OAuth 2.0 code flow; secrets in `config_enc`; no DB CHECK, registry validated); `sync_connectors.system` in (`salesforce`,`hubspot`), `entity_scope='customers'`. Connector config schema 11.1.1 gains a `crm` block: `{"v":1,"object_map":[{"remote":"Account|Company","local":"customer"},{"remote":"Contact","local":"customer_contact"}],"field_map":[{"remote":"AnnualRevenue","local":"arr_cents","dir":"in","owner":"source"}],"match_on":"external_id|domain|name","schedule":{"interval_s":3600,"webhook":true},"conflict_policy":"source_wins","delete_policy":"ignore|archive"}`. Links are stored in 02 `external_refs` (kinds `customer`, `customer_contact`, `connector_id`, `last_synced_hash`); **no `crm_sync_links` table is introduced** (reuses `external_refs`); 05 supplies the `Upserter` and customer-side columns. Shared adapter framework with F20: rate limits, backoff, reauth event `sync_connector.reauth_required`. Events: existing `sync_connector.*`; catalogue enum `system` widened to add `salesforce`,`hubspot` (06 addendum) | 11.1, 11.1.1 |
| D-F23-9 | time logged per person visible to anyone with analytics access for the team: noted for 04 (no 06 impact) | 04 |
| D-F25-12 | Usage limits pause the feature and notify; **no overage billing in v1** (no overage columns in `usage_*`) | none |
| D-F22-2 | Audit streaming sinks at launch: S3 and webhook (`audit_sinks.kind` enabled at launch: `s3`, `webhook`; `splunk_hec`, `syslog` stay in the CHECK but are gated by flag `audit.sinks_extended` (off) until "right after" launch) | 12.5 |
| D-F17-3 | SLA breach alerts bypass quiet hours; workspace admin can change (03 setting `notifications.sla_bypass_quiet_hours`, default true; 03 P7) | 03 P7 |

Retention keys unchanged. Migration `0028_owner_answers_batch678`: matrix row edits, `webhooks.auto_disable_after` check 3..20, gauge definition, `instance_config` seed `workspaces.self_service_create=false` (alias of `workspaces.self_service_signup`), `sync_connectors.system` doc/enum widening, `audit_sinks` extended-kind flag.

### 28.13 Jobs and schedulers: resolution of gaps G1-G16 (Nov 18)
Source: `jobs-and-schedulers.md` section 11 (now marked resolved there). Additive to 9.1, 9.8, 9.8a, 9.9 and 24.2; nothing in 24.2 is removed. Rulings use one rule: **the registry (this file) and `catalogs/events.md` win over F-docs; `features/F27` and `ci-cd.md` win for infrastructure (queue topology, schedule groups, backup window); a security or data-correctness requirement of the owning F-doc wins over a looser cadence.** Companion edits: F27 6.4 (schedule table, retry policy), 4.3 (Jobs API), 12.4 (alarms), 16 (units I36-I40); `ci-cd.md` stack table; `catalogs/addenda/Z2-events.md`.

#### 28.13.1 The seven missing job kinds (G1, G2, G3, G4) and three platform kinds this resolution adds
Registry owner column = `job_kinds.owner_domain`; "impl" = doc whose package implements the handler. Class and queue as in `jobs-and-schedulers.md` section 2. Own-row retention = the `jobs` row (succeeded 1 d, failed/dead 14 d, key `jobs`) unless another store is named.
| Kind (aliases) | Owner (impl) | Queue / run mode | Trigger and schedule | Idempotency / lock | Retention of own records | event_kind |
|---|---|---|---|---|---|---|
| `system.republish_jobs` (`platform.republish_jobs`, tick `tick-jobs`) | 06 (F00) | inline in `scheduler`, no queue | every 1 min (`tick-1m`); selects `jobs` with `state='queued' AND dispatched_at IS NULL AND created_at < now()-30 s`, `FOR UPDATE SKIP LOCKED LIMIT 200`, sends to the row's SQS queue, sets `dispatched_at`; no-op in Postgres mode | row `dispatched_at`; a duplicate send is harmless because consumers claim by `jobs.id` | no rows; `job_schedules` row `tick-jobs`; metric `JobsRepublished` | - |
| `system.purge_jobs` (`platform.purge_jobs`) | 06 (F00) | `jobs-maintenance` | hourly, slot `:02` | batches of 5 000 by `(finished_at, id)`; deletes are idempotent; skips rows of a workspace under `legal_hold` only when `workspace_id` is set and the row is `failed`/`dead` (a `jobs` row is not tenant evidence otherwise) | enforces key `jobs` (1 d / 14 d); `purge_runs` row target `jobs` | - |
| `identity.saml_cert_rotate` | 01 (F01 `internal/auth/jobs/saml_cert.go`) | `jobs-maintenance` | class W, daily at local 02:00 + hash offset; state machine of 01 3.5.2: `pending` created `overlap_days` (14) before expiry, `pending -> active` after overlap or admin confirm, old `active -> retiring`, `retiring -> retired` after 30 d and `private_key_enc` nulled | `(realm_id, certificate_id, transition)`; advisory lock per realm | `saml_certificates` rows follow 01 (retired keys nulled, rows kept); event `secret.rotated` | - |
| `identity.saml_cert_expiry_check` | 01 (F01) | `jobs-maintenance` | class W, daily at local 02:00 + hash offset | emits `secret.expiring` at 30, 14 and 7 days before `not_after`, IK `T` per threshold; metric `SamlCertDaysLeft` (F01 alarm `saml_cert_days_left < 14`) | none | - |
| `identity.saml_metadata_refresh` (**canonical**; `secrets.refresh_idp_metadata` is an alias, G2 duplicate resolved: one handler, one `jobs` kind) | 01 (F01) | `jobs-maintenance` | class W, daily; only realms with `idp_metadata_url` | `(realm_id, metadata_sha256)`; unchanged metadata is a no-op; a changed signing cert is staged as `pending` and the admin notified | none | - |
| `issues.reassign_open` | 02 (F02 offboarding) | `jobs-bulk`, priority 5 | admin offboarding action (member removed/suspended with "reassign open issues"); not scheduled | `(offboarding_id)`; keyset batches of 500; per batch one `sync_id`, `via='offboard'`; resumable by cursor, cancellable | `jobs` row; `job.completed` history 1 y | `bulk_batch` |
| `views.reseed_system` | 04 (F07) | `jobs-bulk` | admin action "re-seed system views" for one team or all teams; not scheduled | `(team_id, blueprint_version)`; never overwrites a view with `modified_by_admin` | `jobs` row; `job.completed` 1 y | `bulk_batch` |
| `system.dispatch_due` (new) | 06 | inline in `scheduler` (step 2 of `tick-jobs`) | every 1 min; the cadence dispatcher of 28.13.4 | claims due `job_schedules` rows `SKIP LOCKED`; enqueue idempotency key `<kind>:<ws or ->:<next_run_epoch>` | `job_schedules` | - |
| `system.synthetic_probe` (new; tick `tick-synthetic`) | 06 (F27 12.8) | inline in `scheduler` | every 5 min (`tick-5m`) | none; metric `SyntheticOk` | none | - |
| `system.purge_job_markers` (new) | 06 | `jobs-maintenance` | daily, I-slot 02:44 UTC | batch delete of `daily_job_runs` older than 60 d | enforces new key `daily_job_runs` | - |

Aliases accepted from now on (G1b, G5): `platform.relay_sweep` = `system.outbox_sweep`, `platform.reap_jobs` = `system.jobs_reaper`, `platform.purge_idempotency` = `system.idempotency_purge`, `platform.maintain_partitions` = `system.partitions`, `platform.purge_rate_limit_buckets` = `ratelimit.purge_idle`, `issues.reconcile_counters` = `issues.reconcile_rollups`, `sla.recompute` = `sla.rebase_*` (span name only), `search_reindex` = `search.reindex` (event kind), `secrets.refresh_idp_metadata` = `identity.saml_metadata_refresh`.

#### 28.13.2 One named purge job per retention key (G7e)
Every purge kind has `retention_key` set, `supports_dry_run = true`, and runs as an ordered step of `system.retention` (02:00 UTC, one `purge_runs` row per workspace and target) or as its own scheduled kind where the key is instance-wide. A failed purge ends the `purge_runs` row `failed` and emits `job.failed`; `legal_hold` ends it `failed error='legal_hold'` (14.2). Keys that already had a named job are listed for completeness.
| Retention key (default) | Purge job (owner) | Scheduled by |
|---|---|---|
| `jobs` (1 d / 14 d) | `system.purge_jobs` (06) | hourly `:02` |
| `daily_job_runs` (60 d; **new key, mode S**) | `system.purge_job_markers` (06) | I-slot 02:44 |
| `idempotency_keys` (24 h) | `system.idempotency_purge` (06) | `tick-10m` |
| `outbox`, `change_log`, `consumer_inbox`, `rule_runs` partitions, `mcp_usage_log` (90 d) | `system.partitions`, `system.change_log_purge` (06) | `tick-retention` 02:00 |
| `rule_delays_resolved` (30 d) | `rules.purge_delays` (06, new) | step of `system.retention` |
| `rules.dry_runs` (30 d) | `rules.purge_dry_runs` (06) | I-slot 03:49 |
| `webhook_deliveries` (30 d) | `webhooks.purge_deliveries` (06, new) | step of `system.retention` |
| `incoming_webhook_receipts` (30 d) | `webhooks.purge_receipts` (06, new) | step of `system.retention` |
| `reminders` (90 d after fired) | `notifications.purge_reminders` (06, new) | step of `system.retention` |
| `notification_digests` (90 d) | `notifications.purge_digests` (06, new) | step of `system.retention` |
| `notifications_read`, `notifications_unread` | `notifications.purge` (06) | step of `system.retention` |
| `usage_counters` (25 months) | `usage.purge_counters` (06, new) | I-slot 03:37 (acts only on the 1st of a month) |
| `api_usage_hourly` (35 d) | `apikeys.purge_usage` (06, new) | I-slot 02:47 |
| `audit_verifications` (2 y) | `audit.purge_verifications` (06, new) | I-slot 02:50 |
| `integration_event_receipts` (14 d) | `integrations.purge_receipts` (06, new) | I-slot 02:53 |
| `sync_log` (30 d), `sync_errors` (90 d) | `sync.purge_log` (06, new; both keys) | step of `system.retention` |
| `channel_route_posts` (180 d) | `chat.purge_posts` (06, new) | I-slot 02:56 |
| `import_logs`, `import_source_files` | `import.purge_logs` (06) | I-slot 04:04 |
| `export_files` (7 d) | `export.expire_files` (06) | `tick-expiry` |
| `translation_cache` | `translate.cache_purge` (06) | I-slot 04:01 |
| `planning.dashboard_schedule_runs` (90 d) | `dashboard.purge_runs` (04, new) | step of `system.retention` |
| `planning.report_files` (30 d) | `dashboard.purge_report_files` (04, new) | I-slot 02:59 |
| `kb.feedback` (2 y) | `kb.purge_feedback` (04, new) | I-slot 03:02 |
| `kb.search_log` (180 d), `kb.deflections` (365 d) | `kb.aggregate_stats`, `kb.deflection_sweep` (04) | W daily |
| `email_raw` (180 d) | `email.purge_raw` (05, new) | step of `system.retention` (honours `importance='keep'`) |
| `email_quarantine` (30 d) | `email.purge_quarantine` (05) | I-slot 04:07 |
| `customers_deleted`, `customer_requests_deleted`, `customer_notes_deleted` (30 d) | `customer.purge` (05) | W daily |

Not a job: `files.*` keys are covered by `files.purge_deleted` and `files.reap_orphans` (28.13.3).

#### 28.13.3 Cadence enum, slots for the kinds that had none (G7, G8, G9)
Enum is `1m,5m,10m,15m,hourly,daily,nightly,weekly,monthly`. Normalisations (G8): `60 s` and `30 s` -> `1m`; `2 min` (`git.poll_checks`) -> `5m` (webhooks are primary, the poll is a fallback; PR check lag up to 5 min is acceptable); `10 min` is added to the enum. `monthly` kinds (`billing.proration_trueup`, `usage.purge_counters`) are class W/I rows whose `next_run_at` is the first run day; no EventBridge schedule exists for them. Slots are UTC unless marked local.

**A. Every-minute to 15-minute kinds (G7a).** `run_mode inline` = runs inside the `scheduler` Lambda within the 25 s tick budget (<= 5 s each); `queued` = enqueued on the queue named.
| Kind | Cadence / slot | Mode, queue | Note |
|---|---|---|---|
| `kb.stats_flush` | 1m | inline | flush `kb_event_buffer` |
| `desk.template_usage_fold` | 1m | inline | |
| `presence.sweep` | 1m (was 60 s) | inline | |
| `doc.sweep_rooms` | 1m | inline | kill switch `docs.collab.enabled` |
| `email.sweep_retries` | 1m | inline | kill switch `f16.email_outbound` |
| `csat.send` | 1m via `tick-expiry-content` (`claim_due_csat`) | inline | SQS delay only for the last seconds |
| `rules.reap_stuck_runs` | 5m, offset `:02` | queued `jobs-maintenance` | |
| `git.poll_checks` | 5m (was 2 min), offset `:03` | queued `jobs-maintenance` | |
| `domain.verify_poll`, `email.domain_verify`, `customer.domain_verify` | 5m inside `tick-integrations-health` | queued | after 72 h pending the cadence drops to daily by row `next_check_at` |
| `rules.purge_chain_visits` | 10m, offset `:03` | inline | `DELETE .. LIMIT 5000` |
| `chat.audience_sweep` | 15m, offset `:07` | queued `jobs-maintenance` | |

**B. Hourly kinds (G7b), minute offset inside the hour** (spread 3 min apart so no two heavy kinds start together; `tick-1h` itself runs at `:00`).
`:02` `system.purge_jobs` · `:05` `identity.expire_members` · `:08` `identity.expire_invitations` · `:11` `identity.expire_access_requests` · `:14` `issues.expire_undo` · `:17` `fields.rollback_expire` · `:20` `rules.expire_delays` · `:23` `webhooks.suppressed_aggregate` · `:26` `voucher.expire` · `:29` `licence.exception_expiry` · `:32` `planning.reconcile` · `:35` `email.loop_state_cleanup` · `:38` `email.suppression_expire` · `:41` `identity.gc_challenges` · `:44` `auth.gc_sessions` · `:47` `auth.purge_tokens` · `:50` `issuecontent.strip_stale_anchors` · `:53` `files.reap_orphans` · `:56` `ratelimit.purge_idle` · `:58` `integrations.expire_prev_secret` sweep (rows whose previous secret is due to expire, due column added by F20 with the job). All `queued` on `jobs-maintenance` except `issues.expire_undo` and `voucher.expire` (inline).

**C. Daily kinds.** Class I = one instance-wide row at a fixed UTC time; class W = one row per workspace at the workspace-local `daily_hour` (setting, default 02:00) plus `hash(workspace_id, kind) mod 50` minutes (so 50 workspaces spread over about 50 min; kinds with a documented local time use that time plus 0-19 min). Existing EventBridge groups keep their kinds: `tick-daily-0200` = `system.partitions`, `system.retention`, `system.change_log_purge`, `notifications.purge`; `tick-daily-0330` = `usage.rollover`, `usage.storage_recompute`, `notifications.reconcile_counters`, `issues.reconcile_rollups`, `license.verify`, `issues.purge_trash`, `issues.expire_drafts` (**`files.reap_orphans` removed from this group: hourly wins**); `tick-weekly` = `issues.thin_text_versions`.
| Class I slot (UTC) | Kinds (one per slot, 3 min apart) |
|---|---|
| 02:44 `system.purge_job_markers`, 02:47 `apikeys.purge_usage`, 02:50 `audit.purge_verifications`, 02:53 `integrations.purge_receipts`, 02:56 `chat.purge_posts`, 02:59 `dashboard.purge_report_files` | purge family after `tick-retention` (starts 02:00, expected done by 02:40) |
| 03:02 `kb.purge_feedback`, 03:05 `files.purge_deleted`, 03:08 `issues.purge_comment_bodies`, 03:11 `config.purge_drafts`, 03:14 `config.prune_versions`, 03:17 `planning.purge_trash`, 03:20 `planning.share_cleanup`, 03:23 `doc.purge_updates`, 03:26 `analytics.purge_cache` | purge family, ends before the 03:30 batch |
| 03:37 `usage.purge_counters`, 03:40 `usage.gauges_recompute`, 03:43 `webhooks.cancel_stale`, 03:46 `oauth.purge`, 03:49 `rules.purge_dry_runs`, 03:52 `trial_abuse.purge`, 03:55 `automation.detections_purge`, 03:58 `trial_abuse.scan` | after the 03:30 batch |
| 04:00 `customer.demand_reconcile` (documented, unchanged), 04:01 `translate.cache_purge`, 04:04 `import.purge_logs`, 04:07 `email.purge_quarantine`, 04:10 `identity.gc_users`, 04:12 `identity.sweep_scopes`, 04:14 `identity.expire_org_grants`, 04:15 **`customer.counters_reconcile` (moved from 04:30, G9)**, 04:17 `identity.purge_recovery_links`, 04:19 `secrets.purge_retired`, 04:21 `fields.suggest_index`, 04:23 `security.reconcile_levels`, 04:25 `kb.review_due`, 04:27 `blueprint.check_updates` | last slot 04:27; the RDS backup window is 04:30-05:30; batch loops yield before their 810 s limit |
| Class W kinds | `licence.lifecycle_tick`, `billing.seat_snapshot`, `billing.reconcile`, `billing.invoice_sync` (daily leg), `plan.expiring_timer`, `secrets.rotate_due`, `secrets.expiry_warn`, `integrations.expiry_warn`, `git.verify_hooks`, `identity.access_review_run`, `identity.api_key_expiry_warning`, `identity.saml_cert_rotate`, `identity.saml_cert_expiry_check`, `identity.saml_metadata_refresh`, `auth.rotate_signing_keys` (daily check), `issues.reconcile_team_counts` (S8, 28.13.9), `planning.snapshot_nightly` (local midnight, `daily_hour=0` override), `planning.auto_health` (local 02:00), `sla.reconcile` (local 02:30), `kb.aggregate_stats`, `kb.deflection_sweep`, `doc.thin_versions`, `views.thin_versions`, `views.digest`, `recents.prune`, `customer.health_recompute`, `customer.purge`, `planning.completion_items_purge`, `trial_abuse.scan` hosted legs, `billing.proration_trueup` (monthly: billing-cycle day) | all marker-guarded by `daily_job_runs(job, day, workspace_id)` |

**D. Conflicting cadences, one value each (G9).** Winner stated.
| Item | Value chosen | Winner and why |
|---|---|---|
| `identity.expire_assignments` | 1 min in `tick-expiry-security` | events.md 6 + this registry; F02 "5 min" superseded (revert lag <= 1 min) |
| `identity.expire_shares` | 1 min in `tick-expiry-security` | events.md 6; F02 "15 min" superseded |
| `auth.gc_sessions` | hourly `:44` | registry 24.2; F01 "daily" superseded |
| `auth.purge_tokens` | hourly `:47` | F01 (rotated API key grace must end within an hour); registry "daily" superseded |
| `issuecontent.strip_stale_anchors` | hourly `:50` | F05 (anchors older than 10 min); registry "daily" superseded |
| `files.reap_orphans` | hourly `:53`, not in `tick-daily-0330` | 02 + registry; F27 listing corrected |
| `planning.snapshot_nightly` | class W, local midnight | F10 and F11 agree once `tick-daily` is the W-class dispatch; no separate hourly job |
| `planning.cycles_tick` (tick `tick-cycles`) | `scheduler` Lambda in `tick-1h`, not an SQS-triggered `jobs-maintenance` message | events.md 6 + F27; F11 text superseded (G14); long work goes to `jobs-bulk` rollover |
| `sla.tick` | 1 min on AWS; the container in-process ticker may run at 30 s | registry cadence stays `1m`; 30 s is a container-only detail of F15 |
| `customer.counters_reconcile` | 04:15 UTC | F27/ci-cd backup window 04:30-05:30 wins over F14 04:30 |
| `queue name spellings` | `jobs-bulk`, `jobs-maintenance` (no `dq-jobs-*`, no `jobs-interactive`) | events.md 5.2; F06 8.9 wording is stale (G14) |

**E. Further rulings.** G12: all six missing `job.started.job.kind` values are registered by existing addenda (`workflow_rebind`, `field_recompute`, `field_index_build` in F06-events; `release_announce` in 04-/06-events; `analytics_rebuild` in F23-events; `retention_cleanup` in 06-events; `licence_lifecycle` in Z1-events); nothing more to add. G15: `jobs-reports` is one of the 7 ESMs on `worker-jobs`; `worker-jobs` does not render PNG/PDF but invokes the `reports-renderer` container Lambda (F27 I32, F23 8.7); with `reportsRenderer: off` the handler renders CSV only and ends PNG/PDF runs `report_run.failed reason=renderer_off`. G16: `tick-expiry` is split into `tick-expiry-security` (role assignments, elevations, guests, invitations, access requests, shares, api keys; per-tick budget 10 s, own heartbeat) and `tick-expiry-content` (export files, `kb_articles.publish_at`, CSAT; budget 10 s); both run concurrently in the `tick-1m` invocation, so a slow content selector can no longer delay elevation revert. `events.md` section 6 keeps `tick-expiry` as the umbrella name.

#### 28.13.4 Schedule groups and tick fan-out design (cost-aware)
Cost note (closes P-M6): the one-minute tick keeps Launch and Scale computes awake (ADR-011 'Wake' row); scale-to-zero applies to dev and staging only, so the 1,440 daily wake-ups cost no cold start in production and the table below prices Lambda and Scheduler invocations only.
Decision: **8 EventBridge Scheduler schedules in group `dq-<stage>` (unchanged count) plus one `scheduler` Lambda that dispatches everything else by `job_schedules.next_run_at`.** Not one schedule per kind.
| Option | Schedules | Invocations per day | Cost at 200 and 10 000 users | Verdict |
|---|---|---|---|---|
| One schedule per kind and tick | about 110 (19 one-minute, 6 five-minute, 20 hourly, 60+ daily, per-workspace daily x workspaces) | about 30 000 (1-minute ones dominate), plus per-workspace daily x 50 | Scheduler free (14 M free per month), Lambda about $0.5/mo, but 19 separate DB connections/wake-ups every minute and 110 targets to alarm, retry and disable | rejected |
| **8 grouped schedules + `tick-jobs` dispatcher (chosen)** | 8 | 1 994 (1440 + 288 + 144 + 96 + 24 + 2 + 1 weekly, unchanged) | free; one DB round trip per minute for the due query; per-workspace fan-out is rows, not schedules | chosen |
| One schedule per workspace | 50 at 10 k users | grows with tenants | still free, but no benefit over rows | rejected |

Mechanics. (1) `tick-1m` invokes `scheduler` with `{"ticks":[...]}`; ticks run concurrently under per-tick budgets and a failing tick never blocks others (F27 6.4). (2) `tick-jobs` is a tick like any other with two steps: `system.republish_jobs`, then `system.dispatch_due`. (3) `system.dispatch_due`: `UPDATE job_schedules SET next_run_at = <next>, last_run_at = now() WHERE (key, workspace_id) IN (SELECT .. WHERE enabled AND next_run_at <= now() ORDER BY next_run_at LIMIT 200 FOR UPDATE SKIP LOCKED) RETURNING ..`; for each row `inline` kinds run in process (<= 5 s, concurrently), `queued` kinds get one `jobs` insert (multi-row) and one SQS `SendMessageBatch`, idempotency key `<kind>:<ws>:<epoch>`. (4) Missed-run policy: lateness over one period is `coalesced` (run once, not N times); class W daily kinds catch up once because `daily_job_runs` prevents duplicates; `system.daily` (hourly, `tick-1h`) is retained only as the catch-up sweep with the same code path. (5) Seeding: `job_schedules` rows for class I are inserted from `job_kinds` by the deploy-time `settings.sync_registry` step; class W rows are inserted on `workspace.created` and on first run after deploy (`ON CONFLICT DO NOTHING`), removed by `identity.purge_workspace`. (6) Container/on-prem: the in-process ticker calls the same `Handle("tick-jobs")` under an advisory lock per tick name; Helm `CronJob scheduler` runs it every minute. (7) Each tick and each kind writes `last_status`/`last_duration_ms` into its `job_schedules` row, which is what the Jobs page and `system.health` read.
Ticks added to the schedule table (G6): `tick-jobs` (`tick-1m`), `tick-synthetic` (`tick-5m`, registered kind `system.synthetic_probe`), `tick-expiry-security` and `tick-expiry-content` (`tick-1m`, G16). `tick-synthetic` is a platform probe, not a domain timer, so it does not belong in `events.md` section 6.

#### 28.13.5 Retry, attempts and DLQ: one value each (G13)
Winner: `catalogs/events.md` 5.1/5.2 and `features/F27` 6.4 (queue-level `maxReceiveCount`); `jobs.max_attempts` default is lowered from 8 to **5** so Postgres and AWS modes behave the same.
| Scope | Attempts, then DLQ / `dead` | Backoff |
|---|---|---|
| Event queues | 5, except `events-rules` 3, `events-publish` 3, `notify-push` 3 (events.md 5.1) | SQS visibility; Postgres mode `backoff_s` |
| Job queues (`jobs-*`) | **5** for every queue (import chunk 5 as before) | 30 s, 60 s, 120 s, 240 s; cap 1 h; in SQS mode the handler calls `ChangeMessageVisibility` with this schedule |
| Kind overrides (lower only) | `integrations.refresh_token` 4; `integrations.expire_prev_secret`, `integrations.expiry_warn` 3 | enforced in the handler from `ApproximateReceiveCount` (SQS redrive is per queue); the message is acked and a DLQ record written |
| Schedule ticks (EventBridge target) | 2 retries, max event age 300 s (`tick-1m`, `tick-5m`) or 3 600 s | scheduler DLQ `dq-<stage>-scheduler-dlq` |
| Permanent errors (`jobs.Permanent`) | 0 retries, acked, DLQ record, `system.dlq_message_received` once | n/a |

#### 28.13.6 Admin Jobs page: API and permissions (G11)
Page `/instance/jobs` (Admin > Instance > Jobs; areas Queues, Ticks, Kinds, Runs) and CLI `dq job|tick|queue` specified in `features/F27` 4.3 (API) and units I36-I40. Permissions use **existing atoms only**: view = `instance.health.read`; act (run now, retry, cancel, pause/resume, redrive, enable/disable) = `instance.settings.manage`. Both are instance-scope atoms of the superadmin console; no tenant role holds them. A dedicated jobs-management atom is **not** created in this pass (the permission addenda are outside this resolution); if one is added later, `instance.settings.manage` stays as a superset. Every act requires a `reason` (>= 10 chars), writes `instance_audit_log` and one event of `Z2-events` (`job.run_requested`, `job.retried`, `job.canceled`, `job_kind.toggled`, `queue.paused`, `queue.resumed`, `queue.redriven`, `tick.toggled`, `tick.run_requested`). Banned workspaces show `deferred`; purge kinds refuse under `legal_hold`; kinds with `supports_dry_run` must be run with `dry_run=true` first and the live run quotes that run's id (`estimate_of`, as 14.4). Kill switches are `instance_config` keys `jobs.kind.<kind>.enabled`, `jobs.queue.<queue>.paused`, `jobs.tick.<tick>.enabled`, read with a 30 s cache by `jobs.Run` and `scheduler.Handle`; on AWS a paused queue also disables its event source mapping so receive counts are not burned.

#### 28.13.7 Alarms (summary; thresholds in F27 12.4 numbers 33-40)
`JobKindsFailing` (failed/started > 10 % over 1 h, min 20 runs, computed by `system.health` into one metric, not one alarm per kind), `TicksLagging` (any tick without success for 3 x cadence, from `job_schedules.last_success_at`), `JobsStuckRunning` (`state='running' AND heartbeat_at < now()-10 min`), `WorkerJobsSaturated` (reserved concurrency 5 for 10 min while jobs queue age > 5 min), `DailyJobsMissing` (no `daily_job_runs` row for an enabled W/I daily kind by 06:00 UTC), `PurgeVolumeAnomaly` (rows purged > 10 x trailing 7-day median), `RetryStorm` (SQS received/sent > 3 for 15 min), `LegalHoldPurgeBlocked` (info, once per day). `system.health` writes these metrics once a minute from one query set (no extra alarms per queue or kind: about $0.8/month for 8 alarms).

#### 28.13.8 Migration and registry changes
Migration `0029_job_schedules`: `CREATE TABLE job_schedules` (9.8a) with index and `draqen_system` grants; `ALTER TABLE job_kinds ADD COLUMN schedule_slot, schedule_class, run_mode default 'queued', supports_dry_run default false, retention_key, enabled default true`; widen the cadence CHECK by `10m`; `ALTER TABLE jobs ALTER COLUMN max_attempts SET DEFAULT 5` (queued rows keep their value); seed the 10 kinds of 28.13.1, the 15 new purge kinds of 28.13.2 and the slots of 28.13.3; `retention_targets` insert `daily_job_runs` (60 d, mode S); `instance_config` seeds for the three kill-switch key families (no rows, absent = enabled); backfill `job_schedules` for existing workspaces. Expand-only; contract: none.

#### 28.13.9 `issues.reconcile_team_counts` (S8 spike request, registered Nov 19)
Request source: `data-model/02-issues-core.md` 3.1b and section 8 (spike S8 H6: exact team and sidebar counts come from `team_issue_counts`; a non-zero drift is a bug). The kind is registered here and is owned by 02 (handler `internal/issues/jobs/reconcile_team_counts.go`, package `issues`).
| Field | Value |
|---|---|
| `key` / `owner_domain` | `issues.reconcile_team_counts` / `02` |
| `queue` / `run_mode` | `jobs-bulk` (queue names are the catalogue's; the `dq-jobs-bulk` spelling of the first request is superseded, 28.13.3 D) / `queued` |
| `cadence` / `schedule_class` | `daily` / `W`: one `job_schedules` row per workspace, due at the workspace-local `daily_hour` (default 02) plus `hash(workspace_id, kind) mod 50` minutes; it therefore runs inside the class W dispatch of `system.daily`, **not** in `tick-daily-0330` (F27 list unchanged) and about 90 minutes before the instance-wide `issues.reconcile_rollups` (03:30) in the default UTC deployment |
| `schedule_slot` | `local+hash` |
| `timeout_s` / `max_attempts` | 900 / 5 (queue `maxReceiveCount`) |
| `supports_dry_run` / `retention_key` | `true` (reports drift without correcting; first run of a workspace after deploy is forced to dry run) / none (not a purge kind) |
| `event_kind` | `-` (silent maintenance; no `job.*` events) |
| `enabled` | `true`; kill switch `jobs.kind.issues.reconcile_team_counts.enabled` (instance_config, cached 30 s) |
| Owner of alarm | 02: metric `issues_team_counts_drift` (count of corrected `(team, status_category)` rows per run), alarm when > 0 two days in a row (a single correction is logged at WARN; drift is a bug in the maintenance trigger) |

**Idempotency.** Marker `daily_job_runs(job, day, workspace_id)` written in the same transaction as the last batch; the recompute is absolute (sets `n` to the observed `count(*)`), so a retry or a double run converges to the same rows. Work is keyset-batched by `team_id` (50 teams per batch, one transaction per batch, resumable from the `jobs` row cursor).
**Algorithm and concurrency (no advisory lock).** Per batch, under `REPEATABLE READ`: read `count(*) ... GROUP BY team_id, status_category` from `issues` (visibility override on, `app.actor_type='system'`) and the counter rows in the same snapshot (the trigger `issues_counts_maintain` updates them in the writer's transaction, so a snapshot sees both or neither). For each differing row issue `UPDATE team_issue_counts SET n = $observed WHERE team_id = $t AND status_category = $c AND n = $seen` (compare and set): a concurrent writer changes `n` and the correction affects 0 rows, which is re-checked once in the next pass; rows missing in the counters are inserted, stale zero rows deleted. Cost: one index-only aggregate per team (the 100k-row team measured 69-114 ms in S8, up to 1.28 s cold); the job is paced to at most 2 batches per second per workspace.
**Retention of own records.** The `jobs` row (succeeded 1 d, failed/dead 14 d, key `jobs`); the drift detail (team, category, expected, observed) goes to the structured log and the metric only, no table.
**Related edits (this pass):** `data-model/02-issues-core.md` 3.1b and section 8 now point here (request resolved); `jobs-and-schedulers.md` section 4 catalogue row added next to `issues.reconcile_rollups`.



## Legal sign-off required: trial-abuse and automation detection proposal (not part of the schema)

> **Legal sign-off required.** The proposals below store hashed device, IP-prefix and card-fingerprint signals to match new trials with banned accounts, and detection rows with IP and user agent. They have a privacy and consent impact. Nothing here is built, migrated, tagged `launch` or shown in the schema until counsel signs off (**needs counsel review**: lawful basis, retention, notice to users, objection rights). Tables named here (`account_identifiers`, `trial_abuse_signals`, `automation_detections`) were removed from migration `0024` and from the generated DDL.

### Proposal A: trial-abuse matching (legal sign-off required)
**Tier:** cut

Privacy design (binding): only **keyed hashes** (HMAC-SHA-256, per-deployment pepper in `managed_secrets`, `pepper_version` stored so a rotation re-hashes by job) are stored; no reversible identifier, no raw card data (the billing provider's card fingerprint is itself hashed again). Purpose: fraud prevention and licence enforcement (legitimate interest), documented in the privacy policy and DPA; access limited to `instance.abuse.review`, every read is audited; needs legal/privacy sign-off before shipping.
`account_identifiers`:
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | **plain column, no FK** (evidence survives workspace deletion) |
| kind | text | no | CHECK in (`company_name`,`company_domain`,`email`,`email_domain`,`billing_name`,`tax_id`,`postal_address`,`card_fingerprint`,`ip_prefix`,`device_fingerprint`); IP stored as /24 (IPv4) or /48 (IPv6) prefix before hashing; names normalised (lowercase, strip legal suffixes and punctuation) |
| hash | bytea | no | 32 bytes |
| pepper_version | smallint | no | |
| standing | text | no | `active`, `trial`, `expired`, `banned`, `abusive`; updated on every transition by trigger from `workspace_account_state` / console confirmation; the matcher compares new trials only against `expired`, `banned`, `abusive` |
| first_seen_at, last_seen_at | timestamptz | no | |
| retain_until | timestamptz | yes | set when `standing` becomes `expired`/`banned`/`abusive`: last ban or expiry + 24 months (`abuse.hash_retention_months`) |

Constraints: unique `(workspace_id, kind, hash)`. Indexes: `(kind, hash) WHERE standing IN ('expired','banned','abusive')` (matcher), `(workspace_id)`, `(retain_until) WHERE retain_until IS NOT NULL` (purge job).
`trial_abuse_signals` (review queue; never auto-bans):
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| new_workspace_id | uuid | no | | the trial that resembles an older account (plain column) |
| matched_workspace_id | uuid | no | | the expired/banned/abusive account it resembles (plain column) |
| matched_standing | text | no | | snapshot of `standing` |
| score | numeric(5,2) | no | | sum of weights of distinct matching kinds: card_fingerprint 5, tax_id 5, company_domain 4, email 4 (exact address; email_domain alone 1), company_name 2, device_fingerprint 2, ip_prefix 1 (instance config `abuse.match.weights`) |
| evidence | jsonb | no | | `{v:1, matches:[{kind, weight, identifier_id}], computed_at}` (identifier ids only, no values) |
| status | text | no | `'open'` | `open`, `dismissed`, `confirmed` |
| needs_review | boolean | no | false | true when `score >= abuse.match.threshold_notify` (8): trial continues, superadmin notified |
| notified_at | timestamptz | yes | | |
| reviewed_by_id | uuid | yes | | `users.id` (instance admin) |
| reviewed_at | timestamptz | yes | | |
| review_note | text | yes | | |
| retain_until | timestamptz | yes | | dismissed: `reviewed_at + 90 days`; open/confirmed: last related ban + 24 months |
| created_at | timestamptz | no | now() | instance table: no `workspace_id` |
| updated_at | timestamptz | no | now() | |
| version | int | no | 1 | |

Constraints: unique `(new_workspace_id, matched_workspace_id)`; `CHECK (score >= 0)`; only rows with `score >= abuse.match.threshold_flag` (5) are inserted. `confirmed` sets `account_identifiers.standing='abusive'` for the new workspace (strengthens future matches) and may be followed by a manual ban (no automatic ban). Indexes: `(status, score DESC, created_at DESC)` (queue), `(new_workspace_id)`, `(retain_until)`. Triggers: computed on trial creation, on billing detail entry and when a member with a new email domain joins (job `trial_abuse.scan`, event-driven plus nightly re-scan of trials younger than 30 days). Events: `trial_abuse.flagged`, `trial_abuse.reviewed`. Retention keys (14.0): `trial_abuse.signals`, `trial_abuse.identifiers`.

### Proposal B: automation detections (legal sign-off required)
**Tier:** cut

`automation_detections` (best effort; server-side denial of every data endpoint is the real control):
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| workspace_id | uuid | yes | | plain column; null for pre-auth traffic |
| scope_type, scope_id | text, uuid | yes | | banned scope that triggered it |
| user_id | uuid | yes | | `users.id` when authenticated |
| session_id | uuid | yes | | `user_sessions.id` |
| api_key_id | uuid | yes | | |
| actor_type | text | no | `'user'` | S9 vocabulary |
| signals | jsonb | no | | `{v:1, signals:[{key, weight, detail}]}`; keys: `webdriver`, `headless_ua`, `cdp_devtools`, `impossible_timing`, `non_browser_on_ui_route`, `scripted_api_pattern` (fixed-interval polling, id enumeration, bulk GET bursts) |
| score | smallint | no | | sum of weights, 0..100 |
| client_fingerprint_hash | bytea | yes | | HMAC of the client-signal hash (F01-U34); same pepper as 28.5 |
| ip | inet | yes | | full address kept 30 days then truncated by the purge job |
| user_agent | text | yes | | truncated to 300 chars |
| method, route | text | yes | | route template, not the URL with ids |
| was_banned_scope | boolean | no | false | true when raised on a banned scope (these are the ones notified) |
| action_taken | text | no | `'logged'` | `logged`, `blocked`, `blocked_notified`, `rate_limited` |
| dedupe_key | text | no | | `<workspace or ip>:<fingerprint>:<10-minute bucket>`; unique; repeat hits increment `occurrences` and `last_seen_at` |
| occurrences | int | no | 1 | |
| first_seen_at, last_seen_at | timestamptz | no | now() | |
| review_status | text | no | `'new'` | `new`, `acknowledged`, `ignored`, `escalated` |
| reviewed_by_id / reviewed_at | uuid / timestamptz | yes | | |
| retain_until | timestamptz | no | | default created + 180 days (`automation.detection_retention_days`) |

Constraints: unique(dedupe_key); `CHECK (score BETWEEN 0 AND 100)`. Indexes: `(review_status, last_seen_at DESC)` (console queue), `(workspace_id, last_seen_at DESC)`, `(retain_until)`. Detection runs for every request on a banned scope; for non-banned scopes only ordinary abuse rate limiting applies (no rows). The request is **always blocked first** (403 `account_banned`), then recorded and the superadmin notified (`instance_alerts`). Events: `automation.detected`, `automation.blocked` (a blocked request with `score >= automation.block_threshold` or any request from an already-flagged fingerprint). Retention key `automation.detections`.