# Data model v0.4: 06 automation, integrations, platform

Domain: `automation-integrations-platform`. Postgres 16+ (pgvector 0.8+). Binding rules: `00-conventions.md`. Status: **v0.4 (Nov 17): v0.3 reconciled with `99-reconciliation.md` (Nov 16) plus interview patch P06 of `96-interview-patches.md`** (vouchers, billing/seat accounting, Linear-aligned plan matrix, evaluation-based rule quota, retention importance, webhook `include_restricted`, secrets/cert rotation, instance admin; S1 security-level touchpoints). R7, R8, R11, R15, R16, R17, R18, R21 applied; see `## Resolved requests`. Supersedes sections 3.8, 3.10, 3.11, 3.12, 3.16 and the notification parts of 3.7 of `11-data-model.md`.

## 0. Shorthand used in this file
| Token | Expands to |
|---|---|
| `STD` | `id uuid PK` (UUIDv7, app-generated), `workspace_id uuid not null`, `created_at timestamptz not null default now()`, `updated_at timestamptz not null default now()` (trigger `set_updated_at`). Plus `unique (workspace_id, id)` so children can use composite FKs. |
| `ACTOR` | `<prefix>_by_type text not null check (in ('user','api_key','app','rule','loop','integration','sync','import','system','share_link'))` (S9 vocabulary), `<prefix>_by_id uuid null`. |
| `RLS-STD` | `ENABLE` + `FORCE ROW LEVEL SECURITY`; policy `ws_isolation USING (workspace_id = current_setting('app.workspace_id')::uuid) WITH CHECK (same)`. |
| `SYS-ONLY` | Table has no tenant policy: `REVOKE ALL FROM draqen_app`; only role `draqen_system` (BYPASSRLS, narrow GRANTs) reads/writes it. Used for cross-tenant machinery. |
| `INST-RO` | Instance-level table: no `workspace_id`, `GRANT SELECT` to `draqen_app`, writes only by `draqen_system`/migrations. |
| `PART-M` | Range-partitioned by month on `created_at`, partitions pre-created 3 months ahead by the partition job (`partition_registry`, section 14.3). PK is `(id, created_at)` because Postgres requires the partition key in every unique constraint. |
| `PART-D` | Same as `PART-M` but daily partitions pre-created 7 days ahead (only `outbox`, `consumer_inbox`). |

Roles: `draqen_app` (API/worker handlers; RLS applies; `SET LOCAL app.workspace_id` per transaction), `draqen_system` (relay, scheduler sweeps, queue claim; BYPASSRLS; after claiming a row the handler re-enters `draqen_app` context with that row's `workspace_id`), `draqen_reporting` (read-only, `reporting` schema views only).

**Documented exception to the composite-FK rule.** Partitioned log tables (`rule_runs`, `webhook_deliveries`, `notifications`, `audit_log`, `outbox`, `change_log`, `sync_log`, ...) use *logical* references (no FK) to non-partitioned parents (rules, webhooks, users, issues). Reasons: insert cost on hot append paths, independent partition drop, and the log must survive deletion of the parent. Child partitioned tables of the same family (e.g. `rule_run_actions` -> `rule_runs`) do use a composite FK including the partition key, with the child's `created_at` set equal to the parent's `created_at` so both partitions drop together.

Actor type vocabulary (S9), one list for columns, GUC `app.actor_type` and the event envelope: `user, api_key, app, rule, loop, integration, sync, import, system, share_link`. `audit_log.actor_type` additionally allows `customer, guest, anonymous` (audit only). No mapping layer exists; `catalogs/events.md` section 2 envelope enums follow the same list.

## 1. Scope and decisions

Covers: `workspace_sync`/`change_log`/`outbox`/`consumer_inbox` (events.md sections 1.2-1.5), rules engine storage (rules, runs, delays, loop guard, counters, incoming webhooks), outbound webhooks, integrations (Git/Slack/Teams/email provider credentials), git links, channel routes, notifications and preferences, queue/outbox/idempotency, import/sync/export, audit, retention/purge, plans/entitlements/license/usage, API rate limits, translation/glossary, AI providers, embeddings, feature flags, instance config.

Not covered (other domains): gate *definitions* (`workflow_gates`, 03) and transition config (03), config drafts/versions tables (03), `issue_events`, `external_refs`, `issues` (02), `email_messages`, `email_addresses`, `intake_sources`, SLA (05), users/roles/api_keys/oauth_apps (01).

| # | Decision | Source |
|---|---|---|
| 1 | Rules are JSON step graphs (list of steps now, nodes/edges later, no migration); form editor first | 14 R7.3, ui/admin-automation 2 |
| 2 | Rule scopes: workspace, teams, issue types, projects (+ actor group); explicit order + stop flag | ui/admin-automation 3 |
| 3 | Loop guard: max chain depth 5 (instance cap 10), same rule cannot re-enter a chain, `rule`-origin events do not retrigger unless allowed | ui/admin-automation 4 |
| 4 | Run history retained 90 days; auto-disable a rule after 10 consecutive failures; failures notify owner | ui/admin-automation 4 |
| 5 | Run-as: `system` (default), `owner`, `role` (restricted role actor); cannot exceed owner permissions at publish | ui/admin-automation 4, 14 R7.6 |
| 6 | Delay step: `rule_delays` + scheduler; default max 30 days (workspace-configurable lower; instance cap 365); canceled if condition no longer holds | ui/admin-automation 8 |
| 7 | Limits: 20 actions/rule, 500 rules/workspace by default; raising is audited; monthly rule **evaluations** per plan (100 / 5,000 / 50,000 / 500,000 / unlimited; **every evaluation counts**, see 3.5.1) | 16, D-auto-1 answer (Nov 16), D-auto-1b |
| 8 | Draft/publish for rules via `config_drafts` / `config_versions` (domain 03) | 14 R15 |
| 9 | Outbound webhooks like Linear: resource types, team scope, HMAC, retries 1m/1h/6h, auto-disable; `include_internal` opt-in, audited, atom `webhook.internal.enable` | 12 sec 9, 14 R14 |
| 10 | Incoming webhook per rule: secret, `Webhook-Id` idempotency, 202, payload mapping, IP allow-list | 12 sec 11, ui/admin-automation 6 |
| 11 | Credentials encrypted with KMS envelope encryption, never returned by API | ui/admin-integrations 1 |
| 12 | Git: GitLab/GitHub/Bitbucket incl. self-hosted + custom CA; per-repo branch format; status mappings implemented as seeded rules; create-PR deferred | 14 R4.5, R6.5, ui/admin-integrations 2, 8 |
| 13 | Channel routing = text conditions (ALL/ANY, title/description) + filter AST -> Slack/Teams targets; stored as normal rules; dedupe once per issue per rule | ui/admin-integrations 3 |
| 14 | Notifications: all types on by default; user/admin/locked prefs; group-by-issue; snooze; digests; push (VAPID); read retention **60 days** (setting `retention.notification_days`), mark "not important" + purge | ui/inbox, preferences, D-auto-7 answer |
| 15 | Queue = Postgres `jobs` (SKIP LOCKED) or outbox -> SQS; outbox always written in the business transaction (ADR-004) | ADR-004, ADR-011 |
| 16 | Import: one engine, dry run toggle default off, private fast path default, `bypass_gates` audited, rollback, incremental via `external_refs`, placeholder users do not count as seats | 14 R13, ui/admin-data 1, 8 |
| 17 | Sync connectors: Linear/Jira in, out, two-way per field set; conflict policies; health + error queue | 14 R13.3, ui/admin-data 2 |
| 18 | Export: full workspace, view export, compatible formats, scheduled with recipient allow-list, per-team permission atoms | ui/admin-data 3 |
| 19 | Audit: append-only, hash chain, hourly anchor to S3 Object Lock (default 1 year), verify button, SIEM sinks (Enterprise) | ui/admin-data 4, 8 |
| 20 | Entitlements checked server-side by feature key; on-prem uses signed license file with same keys | 16 |
| 21 | API limits: Linear numbers/headers; leaky bucket in Postgres with batched writes; cost accounting | 12 sec 8, ADR-011 sec 7 |
| 22 | Translation: provider chain, own glossary layer (placeholders), cache keyed by hash + glossary version, monthly char cap | ADR-009 |
| 23 | AI providers: Bedrock (IAM) or BYO key, per-workspace token budget; embeddings in pgvector HNSW | 14 R7.5 |
| 24 | `sync_id` is a per-workspace counter row `workspace_sync` incremented inside the business transaction; no global sequence anywhere (outbox `seq` is the in-transaction order) | 99 R7, events 1.4, D-evt-2 |
| 25 | Outbox, change_log, consumer_inbox, jobs shaped exactly as requested by `catalogs/events.md` ("Requests to other domains") | events 1.2, 5.2 |
| 26 | `workspace_plans` is the only place a workspace's plan lives (`workspaces.plan` removed by 01) | 99 R8 |
| 27 | Gates and validators run in the issue transaction (03/02); automation rules run after commit from the outbox | 99 R11, D-evt-4 |
| 28 | Entitlement keys: one canonical namespace (boolean keys = `catalogs/permissions.md` 1.7 names, limits = `<area>.<limit>`), aliases for other files' spellings | 99 R18, section 25 |
| 29 | Plan matrix follows Linear's structure (teams 2/5/unlimited, issues 250 on Free, upload 10 MB Free, API multipliers 1x/1x/2x/5x, features per plan); earlier Draqen decisions that conflict stay and are marked `*` | D-auto-13 answer, 16 "Linear-aligned plan limits" |
| 30 | Seats: every active (unsuspended) human of any member type counts; policy `seat_policy` (`all_active_humans` default, `internal_only`, `weighted`); daily `seat_snapshots`, `billing_events` for monthly proration true-ups, provider-agnostic `subscriptions` mirror, read-only `invoices` mirror | D-identity-2 answer, P06.2, 16 "Seats and discounts" |
| 31 | Vouchers/discounts are instance-level, created by instance admins, only effective on our hosted deployment (licence deployments ignore them) | D-identity-2 answer, P06.1 |
| 32 | Rule quota counts every evaluation (matching or not) exactly; dry runs, tests and gate checks are free; warnings at 80 % and 100 %; never silent pause; no sampling | D-auto-1, D-auto-1b, P06.4 |
| 33 | Retention importance (`normal`/`not_important`/`keep`) on notifications (here) and on the markable targets of 02 `files`/`attachments` and 05 `email_messages`; job `retention.purge_not_important`; permission `retention.cleanup`; defaults notifications read 60 d, raw email 180 d | D-sd-11 / D-auto-7 answer, P06.5, P06.11 |
| 34 | Outbound webhooks never receive events of security-level (restricted) issues unless created/edited with `include_restricted` by a user who can see the level | S1 section 3, P06.6 |
| 35 | Instance super admin is not a workspace role; separate `instance` auth realm, no access to tenant business tables | P01.6, P06 instance admin (17.3) |

## 2. ERD
```mermaid
erDiagram
  rules ||--o{ rule_scope_items : scoped_by
  rules ||--o{ rule_references : refers
  rules ||--o| rule_schedules : scheduled
  rules ||--o| incoming_webhook_endpoints : receives
  rules ||--o{ rule_runs : executes
  rule_runs ||--o{ rule_run_actions : performs
  rules ||--o{ rule_delays : waits
  rules ||--o{ rule_stats_daily : counted
  webhooks ||--o{ webhook_deliveries : sends
  webhooks ||--o{ webhook_teams : scoped
  integrations ||--o{ git_repo_links : links
  integrations ||--o{ user_integration_accounts : accounts
  git_repo_links ||--o{ git_status_mappings : maps
  git_repo_links ||--o{ git_links : produces
  integrations ||--o{ channel_route_targets : posts_to
  channel_routes ||--o{ channel_route_targets : has
  channel_routes ||--o| rules : generates
  channel_routes ||--o{ channel_route_posts : dedupes
  notification_types ||--o{ notifications : typed
  notifications ||--o{ notification_deliveries : delivered
  notification_prefs }o--|| notification_types : for
  import_jobs ||--o{ import_errors : logs
  import_jobs ||--o{ import_created_entities : rollback
  import_jobs ||--o{ import_placeholder_users : placeholders
  import_jobs ||--o{ import_bypass_grants : job_scoped
  import_bypass_grants ||--o{ import_bypass_grant_teams : covers
  integrations ||--o{ sync_connectors : credentials
  sync_connectors ||--o{ sync_field_sets : fields
  sync_connectors ||--o{ sync_errors : queue
  sync_connectors ||--o{ sync_conflicts : review
  export_schedules ||--o{ export_jobs : runs
  audit_chain_heads ||--o{ audit_log : chains
  audit_log }o--o{ audit_anchors : anchored
  retention_policies ||--o{ purge_runs : runs
  plans ||--o{ plan_entitlements : grants
  feature_registry ||--o{ plan_entitlements : keys
  plans ||--o{ workspace_plans : assigned
  workspace_plans ||--o{ workspace_entitlement_overrides : overridden
  glossaries ||--o{ glossary_entries : has
  translation_providers ||--o{ translation_usage : metered
  job_kinds ||--o{ jobs : typed
  workspace_sync ||--o{ change_log : numbers
  workspace_sync ||--o{ outbox : numbers
  retention_targets ||--o{ retention_policies : typed
  users ||--o{ reminders : sets
```

## 3. Rules engine

### 3.1 `rules`
Purpose: one automation (deterministic trigger/conditions/actions). Also holds rules *generated* by channel routes and git status mappings (`kind` tells). Gate rules are NOT here (domain 03). Live (published) definition is stored here; the draft lives in `config_drafts`, history in `config_versions` (`domain='rules'`, `subject_id = rules.id`, per-rule drafts as accepted by 03 R23).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | 1..120 chars |
| description | text | yes | | |
| kind | text | no | `'automation'` | check in (`automation`,`channel_route`,`git_mapping`,`system`). Generated kinds are read-only in the rule editor (`managed_by_*`). |
| managed_by_type | text | yes | | check in (`channel_route`,`git_status_mapping`,`blueprint`) |
| managed_by_id | uuid | yes | | id of the generator row (no FK, polymorphic) |
| is_enabled | boolean | no | false | user switch |
| pause_reason | text | yes | | check in (`plan_limit`,`consecutive_failures`,`owner_lost`,`broken_reference`,`admin`); non-null = engine will not run it even if `is_enabled` |
| paused_at | timestamptz | yes | | |
| trigger_type | text | no | | trigger id from `catalogs/events.md` 4.3: `issue_created`, `issue_updated`, `issue_status_changed`, `issue_field_changed`, `comment_added`, `schedule`, `sla_warning`, `sla_breached`, `git_pr_event`, `incoming_webhook`, `issue_triage_entered` (F09, entitlement `triage_rules`; after commit) (check list; Phase 4 loop triggers reserved); denormalised from `definition.trigger.type` for the dispatch index |
| definition | jsonb | no | | published definition, schema in 3.1.1 |
| definition_schema | smallint | no | 1 | mirror of `definition.v` |
| definition_hash | bytea | no | | sha256 of canonical JSON, detects no-op publishes |
| config_version_id | uuid | yes | | -> `config_versions(id)` (domain 03), the published version row; null only for system-seeded rules before first publish |
| published_version_no | int | no | 0 | version number inside `config_versions` stream |
| has_draft | boolean | no | false | mirrors existence of a `config_drafts` row |
| sort_key | text collate "C" | no | | order among rules of the same `trigger_type` (drag order) |
| stop_processing | boolean | no | false | "stop processing further rules" after this one applied |
| run_as_type | text | no | `'system'` | check in (`system`,`owner`,`role`) (envelope `run_as.kind`) |
| run_as_role_id | uuid | yes | | -> `roles(workspace_id,id)` (01); required when `run_as_type='role'` |
| owner_id | uuid | no | | -> `users(id)`; receives failure alerts |
| owner_lost_at | timestamptz | yes | | set when owner loses membership/permission |
| max_chain_depth | smallint | yes | | null = workspace default (5); check 1..10 and <= instance cap |
| allow_rule_origin_events | boolean | no | false | may be triggered by events whose actor is a rule |
| consecutive_failures | int | no | 0 | reset on a successful run |
| auto_disable_after | int | no | 10 | check 1..100 |
| debug_until | timestamptz | yes | | when in the future, `no_match` evaluations are persisted (explainer) |
| last_run_at | timestamptz | yes | | |
| last_run_status | text | yes | | copy of last `rule_runs.status` |
| is_template | boolean | no | false | saved as workspace template; never dispatched |
| template_key | text | yes | | key of instance template it was created from |
| step_count | smallint | no | 0 | for limits and list |
| action_count | smallint | no | 0 | check `<=` entitlement `rules.actions_per_rule` unless raised (section 3.1.2) |
| version | int | no | 1 | optimistic lock for editable metadata |
| ACTOR created_by_id | | | | |
| deleted_at | timestamptz | yes | | soft delete, purge after retention (30 d); no archive state (catalog has no `rule.archived`) |

Constraints: `unique (workspace_id, id)`; unique `(workspace_id, lower(name)) WHERE deleted_at IS NULL AND NOT is_template`; `check (run_as_type <> 'role' OR run_as_role_id IS NOT NULL)`; `check (NOT (is_template AND is_enabled))`; FKs `(workspace_id, run_as_role_id) -> roles`, `owner_id -> users(id)`, `config_version_id -> config_versions(id)`.

Indexes:
| Index | Serves |
|---|---|
| `(workspace_id, trigger_type, sort_key, id) WHERE is_enabled AND pause_reason IS NULL AND deleted_at IS NULL AND NOT is_template` | dispatcher: rules for an event (result also cached per instance 30 s, invalidated by max(updated_at) poll) |
| `(workspace_id, owner_id) WHERE deleted_at IS NULL` | rules list filter "owner" |
| `(workspace_id, last_run_status, last_run_at desc) WHERE deleted_at IS NULL` | list filter "last run result" |
| `(workspace_id, pause_reason) WHERE pause_reason IS NOT NULL` | paused badge / limit page |
| `gin (name gin_trgm_ops)` | rules list search |
| `(workspace_id, managed_by_type, managed_by_id) WHERE managed_by_id IS NOT NULL` | generator -> rule lookup |

RLS: RLS-STD. Retention: soft delete; hard purge 30 d after `deleted_at` (policy `deleted_items`); runs keep `rule_id` logically.
Events (all from `catalogs/events.md` 3.17): `rule.created`, `rule.updated` (metadata incl. owner change, scope, stop flag), `rule.published`, `rule.version_restored`, `rule.enabled` / `rule.disabled` (payload `by` = `user` or `system`; a `plan_limit` pause is `rule.disabled by=system` and its clearing `rule.enabled by=system`), `rule.auto_disabled` (`consecutive_failures >= auto_disable_after`, sets `pause_reason='consecutive_failures'`), `rule.invalidated` (`pause_reason` `broken_reference` / `owner_lost`), `rule.reordered` (`sort_key`, `stop_processing`), `rule.deleted`, `rule.imported`. Raising limits: `plan_limit.override_set` (section 13.5). A rule `kind` maps to the catalog `rule.kind` as: `automation`,`git_mapping`,`system` -> `rule`; `channel_route` -> `channel_route`.
Permission atoms (catalog 2.12): `rule.read`, `rule.create`, `rule.edit`, `rule.delete`, `rule.publish`, `rule.enable`, `rule.test`, `rule.test.live` (run once for real), `rule.order.manage`, `rule.runas.system`, `rule.runas.restricted` (owner/role/allowed groups), `rule.template.use`, `rule.limit.raise`. Entitlement `rules`.

#### 3.1.1 JSONB: `rules.definition` (schema key `v`, current `1`)
Graph-compatible step list: every node has a unique `id`; control flow is explicit via `if` nodes with `then`/`else` arrays (tree now); `layout` is reserved for the canvas editor (nodes/edges are derived from the tree, so no migration).

```
definition := {
  v: 1,
  trigger: { type: <registry key>, filters: <filter AST of trigger payload, optional>,
             schedule?: {...} (only for schedule triggers, mirrored into rule_schedules) },
  steps: Node[],            // max 20 actions total (entitlement), max 8 nested depth
  layout?: { nodes: { [id]: {x,y} } } | null
}
Node := ConditionNode | IfNode | ActionNode | DelayNode
ConditionNode { id, kind:"condition", filter: <filter AST + changed/from/to ops>, on_false: "stop"|"else" }   // guard; false => stop this rule
IfNode        { id, kind:"if", filter: <AST>, then: Node[], else?: Node[] }
DelayNode     { id, kind:"delay", duration: <ISO-8601, e.g. "PT2H"|"P3D">, recheck: bool }   // recheck=true: re-evaluate nearest enclosing condition(s) at resume; cancel if false
ActionNode    { id, kind:"action", type: <action registry key>, params: {...}, run_as?: "system"|"owner"|"role", on_error: "stop"|"continue" }
```
Action registry keys (v1): `issue.set_fields` (incl. status, priority, assignee, labels, custom fields), `issue.comment.add` (internal|external), `notify` (channels: inbox/email/slack/teams), `webhook.call`, `issue.create` (issue/sub-issue/linked), `issue.cascade` (parent/children, e.g. `parent_done_when_children_done`), `issue.label.add`, `issue.label.remove`, `run_macro` (runs a 05 `macros` row; accepted from 05 R-8), `triage.accept` (F09 5.4: accept a triage item into a status; actor type `rule`, gates apply). Trigger registry (`trigger.type`) is exactly the eleven ids of `rules.trigger_type`; each lists the catalog events feeding it (events.md 4.3); trigger filters (team, type, source, project, `changed` field, `from/to`, `visibility`, `author_type`, `pr_event`, repo, base branch) use the same filter AST. Condition filter operators extend the view filter AST (12-api-conventions sec 5) with `changed: true`, `changed_from: v`, `changed_to: v`, `age: {gt:"P7D"}`. F18 additive schema keys inside `definition.v = 1` (no version bump): filter leaf `{"$text": {...}}` (text match used by channel routes, F18 8.3) and `ConditionNode.label` (string <= 120, UI display for the explainer).
Smart values: `{{namespace.path}}` inside any string param. Namespaces: `issue.*` (key, title, status.name, assignee.name, priority, labels, custom.<field_key>, roles.<role_field_key>), `trigger.*` (comment.body, comment.visibility, event.type, git.pr.url, webhook.body.<jsonpath>), `actor.*`, `rule.*`, `workspace.*`, `now`, `step.<id>.result.*`. Validated at publish; unknown namespaces/fields reject the publish; referenced ids extracted into `rule_references`.

Full example (auto-escalate when a customer replies to a waiting ticket, wait, then re-notify):
```json
{
  "v": 1,
  "trigger": {
    "type": "comment_added",
    "filters": { "comment": { "visibility": { "eq": "external" }, "author_member_type": { "eq": "customer" } } }
  },
  "steps": [
    { "id": "c1", "kind": "condition", "on_false": "stop",
      "filter": { "status": { "name": { "eq": "Waiting on customer" } } } },
    { "id": "a1", "kind": "action", "type": "issue.set_fields", "on_error": "stop",
      "params": { "status": { "name": "In Progress" }, "priority": { "lte_to": 2 } } },
    { "id": "i1", "kind": "if",
      "filter": { "customer": { "tier": { "eq": "gold" } } },
      "then": [
        { "id": "a2", "kind": "action", "type": "notify", "on_error": "continue",
          "params": { "to": ["{{issue.assignee.id}}", "role:support_lead"],
                      "channels": ["inbox", "slack"],
                      "message": "Gold customer replied on {{issue.key}}: {{trigger.comment.body}}" } }
      ],
      "else": [
        { "id": "a3", "kind": "action", "type": "issue.comment.add", "on_error": "continue",
          "params": { "visibility": "internal", "body": "Customer replied at {{now}}." } }
      ] },
    { "id": "d1", "kind": "delay", "duration": "PT4H", "recheck": true },
    { "id": "a4", "kind": "action", "type": "notify", "on_error": "continue",
      "params": { "to": ["{{issue.assignee.id}}"], "channels": ["email"],
                  "message": "{{issue.key}} still has no reply 4h after the customer wrote." } }
  ],
  "layout": null
}
```
Limits validated server-side: actions <= entitlement `rules.actions_per_rule` (default 20), delay <= `min(workspace setting, entitlement rules.max_delay_days)`, no action may target a field/status the `run_as` actor could not write (checked at publish with the owner's permissions).

#### 3.1.3 Delegation to team leads (P06.7, D-perm-10 answer)
Rules have scope `workspace`, `team` or `project` (`rule_scope_items`). Admins create rules at any scope. Developer lead and Support lead may create, edit, publish and enable rules **in their own team (and its projects)** only when the team setting `rules.leads_can_manage` (03 registry, scope team, default false) is true; the atom is `rule.manage.team` (addendum; the lead roles carry it but it is effective only while the setting is true; evaluation reads the effective setting at check time). Leads never get `rule.runas.system`, `rule.limit.raise` or workspace-scope rules. Turning the setting off keeps existing rules (owner unchanged) but leads can no longer edit them (admins can). The setting change is audited (03 `setting.updated`); the admin-automation page shows the toggle per team.

#### 3.1.2 Limit overrides
Raising actions-per-rule or rules-per-workspace above defaults is stored as a `workspace_entitlement_overrides` row (section 13.5) with `audit_ack = true` and the cost-warning acknowledgement (atom `rule.limit.raise`, event `plan_limit.override_set`); the check reads effective entitlements, not constants.

### 3.2 `rule_scope_items`
Purpose: queryable scope of a rule. No rows = workspace-wide.
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| rule_id | uuid | no | |
| scope_type | text | no | check in (`team`,`issue_type`,`project`,`actor_group`) ; `actor_group` = fire only for changes made by members of the group (R7.6 "automations scoped to groups") |
| scope_id | uuid | no | team/issue_type/project/group id; polymorphic, validated in service, tracked by `rule_references` |
PK `(rule_id, scope_type, scope_id)`; FK `(workspace_id, rule_id) -> rules ON DELETE CASCADE`. Index `(workspace_id, scope_type, scope_id)` (overlap checker, "rules touching this team"). RLS-STD. Events: part of `rule.updated`. Atoms: `rule.edit`.
Semantics: multiple scope types AND together; multiple ids of one type OR.

### 3.3 `rule_references`
Purpose: every entity a rule's definition/scope points at, to power "referenced field/status deleted" alerts, the `field_usage` view and delete-blocking.
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id, rule_id | uuid | no | |
| ref_type | text | no | check in (`field`,`custom_field`,`status`,`label`,`team`,`user`,`group`,`role`,`issue_type`,`project`,`integration`,`channel_target`,`webhook`) |
| ref_id | uuid | no | |
| path | text | no | JSON pointer into definition, e.g. `/steps/1/params/status` |
PK `(rule_id, ref_type, ref_id, path)`; index `(workspace_id, ref_type, ref_id)`. Rebuilt on publish in the same tx. RLS-STD. When a referenced entity is deleted/archived the owning domain calls `rules.markBroken(ref)` -> `pause_reason = 'broken_reference'` + owner notification.

### 3.4 `rule_schedules`
Purpose: next-fire state for `schedule` triggers.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| rule_id | uuid PK | no | | FK composite |
| workspace_id | uuid | no | | |
| kind | text | no | | check in (`cron`,`interval`,`relative_to_field`) |
| cron | text | yes | | 5-field cron, min granularity 5 min (instance config) |
| timezone | text | no | `'UTC'` | IANA |
| interval_s | int | yes | | check >= 300 |
| relative | jsonb | yes | | `{v:1, field:"due_date", offset:"-P1D", at:"09:00", filter:{...}}` evaluated as a bounded batch query each tick (no per-issue rows) |
| next_fire_at | timestamptz | yes | | null when the rule is disabled/paused (kept in sync by the enable/disable path) |
| last_tick_at | timestamptz | yes | | window start for the next relative query |
| claimed_by / claimed_until | text / timestamptz | yes | | sweep lease |
Index `(next_fire_at) WHERE next_fire_at IS NOT NULL` (SYS sweep `tick-rule-schedules` every minute; EventBridge Scheduler invokes `scheduler` which claims due rows with SKIP LOCKED; the catalog (events.md 6) names this column `rules.next_fire_at`, it lives here in the 1:1 table so the hot update does not touch the wide `rules` row; see Resolved requests). Events: `rule_schedule.fired` (IK `T`: `rule_schedule.fired:{rule_id}:{fire_epoch_s}`). RLS-STD (sweep uses `draqen_system`).

### 3.5 `rule_runs` (PART-M)
Purpose: one execution of a rule for one trigger event (history page, explainer, billing meter).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK part 1 |
| created_at | timestamptz | no | now() | PK part 2, partition key; set to trigger event time for idempotent re-insert |
| workspace_id | uuid | no | | |
| rule_id | uuid | no | | logical ref |
| rule_version_no | int | no | | `rules.published_version_no` at execution time |
| config_version_id | uuid | yes | | logical ref |
| trigger_type | text | no | | |
| trigger_event_id | uuid | yes | | `issue_events.id` / outbox event id; "link to trigger event" |
| subject_type | text | yes | | `issue`,`comment`,`project`,`cycle`,... |
| subject_id | uuid | yes | | |
| chain_id | uuid | no | | root event chain (loop guard) |
| chain_depth | smallint | no | 0 | |
| parent_run_id | uuid | yes | | run whose action produced the trigger event |
| actor_type / actor_id | text / uuid | no / yes | | effective actor of the run (`rule`, id = rule id) |
| caused_by_actor_type / caused_by_actor_id | text / uuid | yes | | who made the change that triggered it |
| run_as_type | text | no | | resolved value |
| status | text | no | | check in (`running`,`applied`,`partial`,`error`,`blocked_loop`,`blocked_limit`,`waiting`,`canceled`,`dry_run`,`skipped_no_match`); `skipped_no_match` persisted only when `debug_until` active or dry run. Event mapping: `applied`/`partial`/`waiting`/`skipped_no_match` -> `rule_run.completed` (catalog `status` success/partial/no_match, `waiting` = success with a pending delay), `error` -> `rule_run.failed`, `blocked_*` -> `rule_run.skipped`, `dry_run` -> `rule_run.dry_run_completed` |
| skip_reason | text | yes | | check in (`depth`,`reentry`,`origin`,`disabled`,`limit_throttled`,`cascade_cycle`) (events.md `rule_run.skipped`); set when status is `blocked_*`; `blocked_loop` = `depth`/`reentry`/`origin`/`cascade_cycle`, `blocked_limit` = `limit_throttled` |
| is_dry_run | boolean | no | false | test mode: no side effects, not counted |
| counted_toward_quota | boolean | no | false | informational: true when this evaluation was counted in the quota (all non-dry-run persisted rows; D-auto-1 answer). The quota itself is read from `usage_counters` (3.5.1), not from this column, because non-persisted no-match evaluations count too |
| conditions_trace | jsonb | yes | | `{v:1, nodes:[{id, kind, result:true|false, reason}]}` (explainer) |
| duration_ms | int | yes | | |
| error_code / error_message | text | yes | | message truncated to 2 KB |
| finished_at | timestamptz | yes | | |
PK `(id, created_at)`; `unique (workspace_id, id, created_at)` (target of child FK). Indexes (local per partition):
| Index | Serves |
|---|---|
| `(workspace_id, rule_id, created_at desc, id desc)` | per-rule run history (keyset) |
| `(workspace_id, created_at desc, id desc)` | global run history |
| `(workspace_id, status, created_at desc) WHERE status IN ('error','partial','blocked_loop','blocked_limit')` | failure filter, owner alert badge |
| `(workspace_id, trigger_event_id)` | event -> "which rules ran" |
| `(chain_id)` | chain inspection / debugging |
| `(workspace_id, subject_type, subject_id, created_at desc)` | "automations that touched this issue", explainer lookup (F18) |
| `(workspace_id, rule_id, created_at desc, id desc) WHERE status IN ('error','partial','blocked_loop','blocked_limit')` | per-rule failure filter (F18) |
`running` (F18): non-terminal; the run row is inserted before the first action so `rule_run_actions` can reference it, and replaced at finish. Job `rules.reap_stuck_runs` (5 min) marks runs `running` for more than 15 min as `error` with `error_code='run_abandoned'`. Dry-run rows (`is_dry_run`) are deleted after 30 days by job `rules.purge_dry_runs` (daily, batches of 5,000); the partition horizon stays 90 days.
RLS-STD. Idempotency (IK `run:{rule_id}:{trigger_event_id}`): `id = uuidv5(rule_id, trigger_event_id)` and `created_at` = trigger event time, so a replayed event hits the same partition and PK and the insert is `ON CONFLICT DO NOTHING` (a cross-partition unique constraint is impossible). Retention: 90 days via partition drop (policy `rule_runs`, configurable per plan, min 7 d). Events: `rule_run.completed`, `rule_run.failed`, `rule_run.skipped`, `rule_run.dry_run_completed` (webhook resource `RuleRun/create` from completed and failed, never for dry runs). Per D-auto-3 a run that matched nothing is persisted and emitted only under `debug_until` or dry run (catalog text says "matched or not"; see Resolved requests). Atoms: `rule.run.read` (history; before/after of issues the viewer cannot read is filtered by the service), `rule.test`, `rule.test.live`.

#### 3.5.1 Quota metering: every evaluation counts (D-auto-1 answer, D-auto-1b, P06.4)
- **What counts as one evaluation:** the engine loads an enabled, published rule whose trigger type matches an event (or a schedule fires, or an incoming webhook hits) and evaluates its scope and conditions, **whatever the result** (matched, not matched, error, waiting). Persisted or not (D-auto-3 persistence is unchanged: no-match rows are not written to `rule_runs` unless `debug_until`).
- **Free (never counted):** dry-run/test runs (`rule.test`), live test confirmed with `rule.test.live` (counted once, it is a real run), gate and validator checks (03 `workflow_gates`, in-transaction), loop-blocked and depth-blocked attempts (`blocked_loop`, never evaluated), delay-resume re-checks (the originating evaluation already counted), rules paused or disabled, and the "why did it not run" explainer.
- **Exactness:** counts are exact; per-rule sampling is not allowed. The `events-rules` consumer accumulates counts per `(rule_id)` for the batch of events it handles and applies one `INSERT ... ON CONFLICT DO UPDATE SET value = value + n` into `usage_counters` (metric `rule_evaluations`, dimension `''` for the workspace total and `rule:{rule_id}` per rule) **in the same transaction as the `consumer_inbox` rows of that batch**, so redelivery of an event cannot double count and a crash cannot lose counts. This path is not the 5 s in-memory buffer of 13.7.
- **Meter and warnings:** the usage page and rules page read the counters (`rule.usage.read`): used / limit, per-rule top consumers, projected exhaustion date. `usage.limit_warning` at 80 % (and 95 %, catalogue) and `usage.limit_reached` at 100 % (resource `rule_runs`); `system_notice` to Owners/Admins and `rule_notice` to rule owners at each step.
- **At the limit (never silent):** the first evaluation over the limit pauses all rules of the workspace with `pause_reason='plan_limit'` (so no further evaluation work is done), admins and owners are notified immediately, the rules list shows a banner with "N events not evaluated since {time}" (counted in `rule_stats_daily.blocked_limit_count`, no per-event rows), and the pause clears at the period roll-over or on upgrade (`usage.limit_cleared`). Gates are never paused. A workspace may buy more only through a plan change or an override (`workspace_entitlement_overrides`, `instance.plan.assign`).
- **Risk acknowledged (D-auto-1b):** the old numbers are kept although non-matching evaluations count; Free (100) and Pro (5,000) can be exhausted quickly. Limits are data in `plan_entitlements` and can be raised without code or migration; revisit before launch.

### 3.6 `rule_run_actions` (PART-M, same `created_at` as parent run)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK part 1 |
| created_at | timestamptz | no | = parent run `created_at`; PK part 2 |
| workspace_id | uuid | no | |
| run_id | uuid | no | |
| seq | smallint | no | 0-based order inside the run |
| step_id | text | no | node id in definition |
| action_type | text | no | registry key, or `condition`/`delay` for trace rows |
| target_type / target_id | text / uuid | yes | entity changed |
| status | text | no | check in (`applied`,`skipped`,`error`,`simulated`) |
| before | jsonb | yes | `{field: value}` capped 8 KB (truncated flag) |
| after | jsonb | yes | same |
| result | jsonb | yes | e.g. created issue id, webhook delivery id |
| error_code / error_message | text | yes | |
| duration_ms | int | yes | |
FK `(workspace_id, run_id, created_at) -> rule_runs(workspace_id, id, created_at) ON DELETE CASCADE`. Unique `(run_id, seq, created_at)`. Index `(workspace_id, run_id, seq)` (run detail), `(workspace_id, target_type, target_id, created_at desc)` (issue "automations that touched this"). RLS-STD. Retention same partitions as runs.

### 3.7 `rule_delays`
Purpose: pending delay steps; scheduler resumes them. Lives longer than run history (up to 365 days) so there is no FK to `rule_runs`.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| rule_id | uuid | no | | composite FK -> rules |
| rule_version_no | int | no | | resume uses the version that created it (`config_versions`), unless rule disabled |
| run_id / run_created_at | uuid / timestamptz | no | | logical ref to originating run |
| step_id | text | no | | the delay node |
| resume_path | text | no | | JSON pointer of the first node after the delay |
| subject_type / subject_id | text / uuid | no | | usually issue |
| trigger_event_id | uuid | yes | | |
| context | jsonb | no | | snapshot for smart values: `{v:1, trigger:{...}, actor:{...}}`, cap 16 KB |
| chain_id | uuid | no | | |
| chain_depth | smallint | no | | |
| recheck | boolean | no | true | |
| resume_at | timestamptz | no | | check `resume_at <= created_at + 365 days` and `<=` effective max delay (catalog name `rule_delays.resume_at`) |
| state | text | no | `'pending'` | check in (`pending`,`claimed`,`fired`,`canceled`,`expired`,`error`) |
| claimed_by / claimed_until | text / timestamptz | yes | | lease for the resume worker |
| fired_at | timestamptz | yes | | |
| cancel_reason | text | yes | | check in (`condition_false`,`rule_disabled`,`rule_changed`,`issue_deleted`,`manual`,`expired`) (events.md `rule_delay.canceled`) |
| external_schedule_id | text | yes | | optional EventBridge one-shot id; default is the 1-minute sweep |
Unique `(run_id, step_id)`. Indexes: `(resume_at) WHERE state='pending'` (`tick-rule-delays`, SYS); `(workspace_id, rule_id, state)`; `(workspace_id, subject_type, subject_id) WHERE state='pending'` (cancel when subject deleted / done). RLS-STD (sweep via `draqen_system`). Retention: resolved rows purged 30 d after `fired_at`/cancel. Events: `rule_delay.scheduled`, `rule_delay.fired` (payload `condition_still_true`), `rule_delay.canceled`; `rule_delay.canceled reason=rule_changed` is written when `rule.published` changes the delay step.

### 3.8 `rule_chain_visits` (UNLOGGED, loop guard)
Purpose: block same-rule re-entry within one causal chain and record depth. `chain_id` and `chain_depth` travel on every event/outbox row/job (requests to 02).
| Column | Type | Null | Notes |
|---|---|---|---|
| chain_id | uuid | no | |
| rule_id | uuid | no | |
| workspace_id | uuid | no | |
| depth | smallint | no | |
| created_at | timestamptz | no | default now() |
PK `(chain_id, rule_id)`; `INSERT ... ON CONFLICT DO NOTHING RETURNING` -> no row = `blocked_loop`. Index `(created_at)` for purge (job deletes rows older than 1 h; crash loses nothing important because depth also rides in payloads). RLS-STD. Rule: new run requires `depth < coalesce(rules.max_chain_depth, workspace default 5)`.

### 3.9 `rule_stats_daily`
Purpose: cheap list/usage counters without scanning `rule_runs`.
| Column | Type | Null | Default |
|---|---|---|---|
| workspace_id, rule_id | uuid | no | |
| day | date | no | |
| runs, errors, blocked, actions | int | no | 0 |
| total_ms | bigint | no | 0 |
PK `(rule_id, day)`; upsert-flushed in batches (same flush as `usage_counters`). Index `(workspace_id, day)`. Retention 400 days. RLS-STD.

### 3.10 `rule_templates` (INST-RO)
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text PK | no | e.g. `pr_opened_in_review`, `parent_done_when_children_done` |
| name_i18n | jsonb | no | `{ "en": "...", "es": "..." }` |
| description_i18n | jsonb | no | |
| category | text | no | `support`,`dev`,`hygiene`,`sla` |
| definition | jsonb | no | same schema as 3.1.1 with `{{param.*}}` placeholders |
| params_schema | jsonb | yes | JSON Schema of fill-in parameters (status pickers etc.) |
| min_plan | text | no | plan key |
| position | int | no | |
Seed: the 8 templates in ui/admin-automation 2; keys (used by 03 blueprint `rules: [{preset: <key>}]`): `auto_assign_by_component`, `escalate_on_sla_breach`, `reopen_on_customer_reply`, `close_stale_waiting_on_customer`, `notify_on_high_priority`, `pr_opened_in_review`, `pr_merged_code_merged`, `parent_done_when_children_done`.

### 3.11 `gate_types` (INST-RO)
Gate *definitions* live in **03 `workflow_gates`** (`workflow_id`, `transition_id`, `gate_type`, `config`, `config_schema_version`, `when_filter`, `message_i18n`, `position`, `is_enabled`; verified against 03 section 3.5). R15: this domain owns only the read-only registry of gate *types*; 03 validates `workflow_gates.gate_type` against `gate_types.key` and `config` against `params_schema` at publish (validation codes `workflow.gate_unknown_type`, `workflow.gate_config_invalid`, `workflow.gate_entitlement_missing`). Gates run **in the issue transaction** (R11, events 1.1); a failure rolls back and returns `422 gate_failed`.
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text PK | no | `required_fields`, `role_in`, `pr_merged`, `comment_required` (seeded; later types need no schema change) |
| params_schema | jsonb | no | JSON Schema of `workflow_gates.config` (the four schemas in 03 section 3.5), versioned by `schema_version` |
| schema_version | int | no | current version; 03 stores `config_schema_version` |
| message_key | text | no | i18n key of default failure message (overridden by `workflow_gates.message_i18n`) |
| requires_entitlement | text | yes | canonical entitlement key checked at publish: `integrations_git` for `pr_merged`, null otherwise (03 `Gate.RequiresEntitlement`) |
| applicable_on | text[] | no | `{transition}` or `{transition,create}` (03 `Gate.ApplicableOn`) |
| is_builtin | boolean | no | |
Seed: `required_fields` (transition,create), `role_in` (transition), `pr_merged` (transition; evaluates `git_links`, index in 6.3), `comment_required` (transition). Events (catalog 3.6): `gate.failed` (emitter 06 evaluation service: outbox only, **not** persisted in `rule_runs`; feeds `system_notice` for non-interactive actors), `gate.bypassed` (importer private path, with `import.bypass_gates`). `gate.created/.updated/.deleted` are emitted by 03. `rule_references` is not used for gates (03 `config_references` tracks them).

## 4. Webhooks

### 4.1 `webhooks` (outbound)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | |
| description | text | yes | | |
| url | text | no | | check `url ~ '^https://'` unless instance config `webhooks.allow_http` (dev) ; max 2048; SSRF-validated at create and at send (no private ranges unless on-prem config allows) |
| resource_types | text[] | no | | check not empty and `<@` the catalog (events.md 4.1: `Issue,Comment,Reaction,IssueLabel,Attachment,Project,ProjectUpdate,Document,Cycle,Customer,CustomerRequest,User,IssueSLA,OAuthApp,Release,Component,RuleRun,Member,Worklog,IssueRelation,Milestone,KbArticle`; the last four are D-evt-8 proposals) |
| all_public_teams | boolean | no | true | false = only `webhook_teams` |
| include_internal | boolean | no | false | opt-in internal comments/hidden fields |
| include_internal_enabled_by_id | uuid | yes | | check: non-null when `include_internal` |
| include_internal_enabled_at | timestamptz | yes | | |
| internal_enabler_lost_access | boolean | no | false | R2-S7: set when `include_internal_enabled_by_id` no longer holds `webhook.internal.enable` or the policy `allow_internal_optin` no longer allows it (re-checked at fan-out, at every send and at redeliver); mirrors the restricted flag; shown as a warning, never auto-disables |
| include_restricted | boolean | no | false | opt-in (S1): deliver events of issues that carry a `security_level_id` (02). Default false: such events are suppressed for this webhook |
| include_restricted_enabled_by_id | uuid | yes | | check: non-null when `include_restricted`; the enabling user must hold `webhook.manage` and be able to see every level they cover (level member or `security.level.override`) |
| include_restricted_enabled_at | timestamptz | yes | | |
| suppressed_restricted_count | bigint | no | 0 | events dropped because of a security level (hourly aggregate written to the audit log) |
| last_suppressed_restricted_at | timestamptz | yes | | |
| is_enabled | boolean | no | true | |
| status | text | no | `'active'` | check in (`active`,`disabled_manual`,`disabled_failures`) |
| disabled_reason | text | yes | | `failures`, `manual`, `owner_removed` (R2-S7: set when the creator or an enabler is removed or suspended and an opt-in was set) |
| disabled_at | timestamptz | yes | | |
| secret_enc | bytea | no | | envelope-encrypted HMAC secret (4.1.1) |
| secret_dek_wrapped | bytea | no | | KMS-wrapped data key |
| secret_kek_id | text | no | | KMS key id / `local:<id>` on-prem |
| secret_last4 | text | no | | shown in UI after the one-time reveal |
| secret_rotated_at | timestamptz | no | now() | |
| previous_secret_enc / previous_secret_dek_wrapped | bytea | yes | | second signature header valid for 24 h after rotation |
| previous_secret_expires_at | timestamptz | yes | | |
| custom_headers_enc | bytea | yes | | optional auth headers (envelope), count <= 5 |
| timeout_ms | int | no | 5000 | check 1000..5000 |
| consecutive_failures | int | no | 0 | counts *exhausted* deliveries |
| auto_disable_after | int | no | 5 | D-auto-11, D-F19-7 (default 5; configurable `CHECK (auto_disable_after BETWEEN 3 AND 20)`; instance cap setting `webhooks.auto_disable_max` 20) |
| owner_id | uuid | no | | notified on auto-disable |
| oauth_app_id | uuid | yes | | -> `oauth_apps` (01) for app-owned hooks |
| last_delivery_at, last_success_at, last_failure_at | timestamptz | yes | | |
| version | int | no | 1 | |
| ACTOR created_by_id | | | | |
| deleted_at | timestamptz | yes | | |
Constraints: `unique (workspace_id, id)`; `check (include_internal = (include_internal_enabled_by_id IS NOT NULL))`; `check (include_restricted = (include_restricted_enabled_by_id IS NOT NULL))`; `check (status = 'active' OR is_enabled = false)`; FK `owner_id -> users`, `(workspace_id, oauth_app_id) -> oauth_apps`.
Indexes: `(workspace_id) WHERE is_enabled AND deleted_at IS NULL` (fan-out lookup per event); `gin (resource_types) WHERE is_enabled`; `(workspace_id, status)`; `(workspace_id, oauth_app_id) WHERE oauth_app_id IS NOT NULL` (F19-R2: app-owned hooks on `oauth_app.revoked`).
RLS-STD. Retention: soft delete, purge 30 d. Events (catalog 3.18): `webhook.created`, `webhook.updated`, `webhook.deleted`, `webhook.enabled` / `webhook.disabled` (payload `by` user|system), `webhook.auto_disabled` (consecutive exhausted deliveries), `webhook.secret_rotated`, `webhook.internal_access_changed` (both directions; **audit level `security`**, writes an `audit_log` row in the same tx, SIEM), `webhook.restricted_access_changed` (same for `include_restricted`; addendum), `webhook.restricted_suppressed` (hourly aggregate when at least one restricted event was suppressed; AU `log`; addendum), `webhook.test_sent`.
Atoms (catalog 2.13): `webhook.read`, `webhook.manage`, `webhook.secret.rotate`, `webhook.internal.enable`, `webhook.redeliver`. Entitlement `webhooks` (+ limit `webhooks.max_count`).
**Restricted issues (S1, P06.6).** Fan-out evaluates, per event, the issue's `security_level_id` carried in the outbox envelope (02): if null, normal rules apply; if set and `include_restricted = false`, the event is **suppressed** (no delivery row, no payload copy, counter `suppressed_restricted_count`); if `include_restricted = true`, the event is delivered only while `include_restricted_enabled_by_id` can still see that level (membership re-checked against 01's cached level membership at fan-out; if the enabler lost access the event is suppressed and the webhook shows a warning, it is not auto-disabled). Comments, attachments, worklogs and relations of a restricted issue inherit the level. Enabling `include_restricted` is independent of `include_internal` (both can be on), requires the same confirmation dialog, and is audited with the covered level ids. A change of an issue's level re-evaluates only future events.
Rules: enabling `include_internal` requires `webhook.internal.enable`; any edit of `url` on an `include_internal` hook resets nothing but is audited with before/after.

#### 4.1.1 Secret handling
Secret generated server-side (32 random bytes, hex), shown once at create/rotate. Stored with envelope encryption (D-auto-9): `secret_enc = AES-256-GCM(dek, plaintext, aad = workspace_id || webhook_id)`, `secret_dek_wrapped = KMS.Encrypt(kek_id, dek)`. Decrypted per send, DEK cached per instance 5 min. Signature: `hex(HMAC-SHA256(secret, raw_body))` in `Draqen-Signature`.

### 4.2 `webhook_teams`
| Column | Type | Null |
|---|---|---|
| workspace_id, webhook_id, team_id | uuid | no |
PK `(webhook_id, team_id)`; FKs composite to webhooks and teams (03/01). Index `(workspace_id, team_id)`. RLS-STD.

### 4.3 `webhook_deliveries` (PART-M, queue + log)
Purpose: one row per (webhook, event). The row is both the retry queue and the delivery log shown in the UI (ADR-004). The projected body is **not** copied per row: one encrypted object per (event, audience, restricted flag) lives in `webhook_event_payloads` (4.3a, R2-O7). `created_at` = **event time** and `id` = UUIDv5(`webhook_id`, `event_id`) so a replayed outbox message does `INSERT ... ON CONFLICT DO NOTHING` (idempotent fan-out).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK 1; also sent as `Draqen-Delivery` |
| created_at | timestamptz | no | | PK 2, partition key |
| workspace_id | uuid | no | | |
| webhook_id | uuid | no | | logical ref |
| event_id | uuid | no | | source event (`issue_events.id`/outbox) |
| event_type | text | no | | e.g. `issue.updated` |
| resource_type | text | no | | `Issue`, ... |
| action | text | no | | check in (`create`,`update`,`remove`,`set`,`high_risk`,`breached`,`revoked`) |
| state | text | no | `'pending'` | check in (`pending`,`delivering`,`succeeded`,`retry_scheduled`,`dead`,`canceled`); `dead` = all attempts exhausted (UI label "failed") |
| attempt | smallint | no | 0 | number of attempts made; max 4 (initial + 1m, 1h, 6h) |
| max_attempts | smallint | no | 4 | |
| next_attempt_at | timestamptz | yes | | null when terminal |
| payload | jsonb | yes | | **D-03 (batch 15):** no longer stored in clear. Null for every new row; the shared `webhook_event_payloads.payload_enc` holds the body. Kept nullable only for blanked rows (retention) and rows written before the change |
| payload_ref | uuid | no | | R2-O7: logical ref to the shared projected body in `webhook_event_payloads` (4.3a); with `created_at` (the event time, equal on both rows) it identifies the shared row. The body, `payload_kek_id` and `payload_s3_key` now live there |
| webhook_timestamp | timestamptz | no | | R2-O7: projection time, merged into the JSON at send time in a fixed field order so the body stays byte-identical across retries; a redelivery gets a fresh value |
| includes_internal | boolean | no | false | **D-03:** the body contains data projected under `include_internal`; readers without `webhook.internal.enable` get the payload redacted |
| includes_restricted | boolean | no | false | **D-03:** the body contains security-level data (`include_restricted`); readers without access to the level get it redacted |
| payload_sha256 | bytea | no | | sha256 of the exact bytes sent |
| is_test | boolean | no | false | test event button |
| redelivery_of | uuid | yes | | original delivery id |
| redelivery_seq | smallint | no | 0 | F19-R1: 0 for the first delivery (`id = uuidv5(webhook_id, event_id)`); each manual redelivery increments it on the new row and uses `id = uuidv5(webhook_id, event_id \|\| ':r' \|\| redelivery_seq)`; `webhook_delivery.redelivered` carries `new_delivery_id` |
| response_status | int | yes | | last attempt |
| response_ms | int | yes | | |
| response_excerpt | text | yes | | first 1 KB; redacted on read unless the reader holds the same opt-in atoms as for the payload (D-03) |
| error | text | yes | | `timeout`, `dns`, `tls`, `non_2xx`, `ssrf_blocked`, ... |
| attempt_log | jsonb | no | `'[]'` | bounded array (<=4): `[{n,at,status,ms,error}]` |
| delivered_at | timestamptz | yes | | |
| claimed_by / claimed_until | text / timestamptz | yes | | lease |
PK `(id, created_at)`. Indexes (local):
| Index | Serves |
|---|---|
| `(next_attempt_at) WHERE state IN ('pending','retry_scheduled')` | worker claim and 5 minute reconciliation sweep (SYS, `ClaimDue()` returns `id, created_at, workspace_id` only; R2-O7) |
| `(workspace_id, webhook_id, created_at desc, id desc)` | delivery log page (keyset) |
| `(workspace_id, webhook_id, created_at desc) WHERE state = 'dead'` | "failed only" filter, auto-disable evaluation |
| `(workspace_id, event_id)` | "deliveries for this event" |
Retry schedule: after attempt 1 failure +1 min, after 2 +1 h, after 3 +6 h, then `dead`. Success = HTTP 200 (2xx accepted) within 5 s. In AWS mode the 5-minute reconciliation sweep (`scheduler`) re-enqueues rows whose queue message was lost; dispatch is queue-only (R2-O7) (SQS delay max is 15 min, so 1 h / 6 h cannot rely on it). Auto-disable: when a delivery becomes `dead`, `webhooks.consecutive_failures += 1`; a success resets to 0; at `auto_disable_after` the hook is set `disabled_failures`, owner notified (`system_notice`) and `webhook.auto_disabled` emitted.
RLS-STD. Retention: partition drop after 30 days (policy `webhook_deliveries`, range 7..90); payloads of succeeded deliveries blanked after 7 days (`payload = '{}'`, hash kept) when policy `webhook_payload_days` set. Events: `webhook_delivery.succeeded` and `webhook_delivery.failed` (per attempt) are written straight to this table and are **not** outbox events (events.md 3.18 note); `webhook_delivery.dead` and `webhook_delivery.redelivered` go through the outbox. Atoms: `webhook.read` (log), `webhook.redeliver`. Delivery `id` = uuidv5(`webhook_id`, `event_id`) = IK `delivery:{id}:{attempt}` base.

### 4.3a `webhook_event_payloads` (PART-M, shared encrypted payload per event and audience)
Purpose (R2-O7): one stored projected body per (event, resource type, audience, restricted flag), referenced by every delivery row of that audience (20 hooks no longer mean 20 encrypted copies). `created_at` = event time (partition key, equal to the referencing deliveries). Erasure (F22, F19 RULE-13) crypto-shreds one object.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK 1; `uuidv5(workspace_id, event_id \|\| ':' \|\| resource_type \|\| ':' \|\| audience \|\| ':' \|\| restricted)` so a replayed outbox message does `INSERT ... ON CONFLICT DO NOTHING` |
| created_at | timestamptz | no | | PK 2, partition key (event time) |
| workspace_id | uuid | no | | |
| event_id | uuid | no | | source event |
| resource_type | text | no | | `Issue`, ... |
| audience | text | no | | check in (`customer_safe`,`internal_full`) |
| includes_internal | boolean | no | false | the body contains data projected under `include_internal` |
| includes_restricted | boolean | no | false | the body contains security-level data (restricted flag) |
| payload_enc | bytea | yes | | AES-256-GCM envelope (KMS-wrapped DEK, `crypto.Envelope`, AAD = workspace id + this payload id) of the projected body without `webhook_timestamp` and `webhook_id`; cap 256 KB else `payload_s3_key` (object also encrypted); null after erasure |
| payload_kek_id | text | yes | | key id used (rotation) |
| payload_s3_key | text | yes | | for oversized payloads |
| payload_blanked | boolean | no | false | true after erasure or retention blanking |
PK `(id, created_at)`; index `(workspace_id, event_id)` (erasure and "deliveries for this event"). RLS-STD (written by the fan-out inside `WorkspaceTx`; `ClaimDue()` never reads it). Retention: partition drop with `webhook_deliveries` (policy `webhook_deliveries`). No events, no atoms.

### 4.4 `incoming_webhook_endpoints`
Purpose: `POST /v1/webhooks/in/{rule_id}` target configuration, one per rule with an `incoming_webhook` trigger.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| rule_id | uuid | no | | unique; composite FK |
| secret_prefix | text | no | | first 8 chars for UI |
| secret_hash | bytea | no | | sha256 of Bearer secret (constant-time compare) |
| previous_secret_hash | bytea | yes | | grace window after rotate |
| previous_secret_expires_at | timestamptz | yes | | |
| ip_allowlist | cidr[] | no | `'{}'` | empty = any |
| payload_mapping | jsonb | no | | schema below |
| is_enabled | boolean | no | true | |
| rate_limit_per_min | int | no | 60 | |
| max_body_bytes | int | no | 262144 | check <= 1048576 |
| last_received_at | timestamptz | yes | | |
RLS-STD; unique `(rule_id)`. Events: `rule_endpoint.created`, `rule_endpoint.secret_rotated`, `rule_endpoint.deleted` (disable = update of `is_enabled`, covered by `rule.updated`). Atom: `rule.webhook_in.manage` (no read-back: secret is reveal-once only).
JSONB `payload_mapping` (`v:1`):
```json
{ "v": 1,
  "idempotency_header": "Webhook-Id",
  "vars": { "ticket_ref": "$.data.ticket.id", "severity": "$.data.severity", "summary": "$.data.title" },
  "subject": { "type": "issue", "lookup": { "by": "external_ref", "source": "pagerduty", "value": "{{vars.ticket_ref}}" }, "on_missing": "ignore" } }
```
Smart values `{{trigger.webhook.body.*}}` and `{{vars.*}}` become available in the rule.

### 4.5 `incoming_webhook_receipts` (PART-M)
Delivery log for incoming calls (catalog store name `webhook_in_log`; one `webhook_in.received` event per call, IK `webhook_in:{rule_id}:{webhook_id}`). Idempotency of `Webhook-Id` uses `idempotency_keys` scope `inwh:<endpoint_id>` (24 h), so no cross-partition unique is needed.
| Column | Type | Null | Notes |
|---|---|---|---|
| id, created_at | uuid, timestamptz | no | PK `(id, created_at)` |
| workspace_id, endpoint_id | uuid | no | logical ref |
| webhook_id | text | yes | value of `Webhook-Id` |
| status | text | no | check in (`accepted`,`duplicate`,`rejected_signature`,`rejected_ip`,`rate_limited`,`invalid_payload`,`error`) (first six = catalog `webhook_in.received.status`; `invalid_payload` covers size and mapping failures; `error` is internal and not emitted) |
| http_status | smallint | no | 202 on accepted |
| source_ip | inet | yes | |
| payload | jsonb | yes | <=256 KB, null when rejected before parse |
| payload_sha256 | bytea | yes | |
| run_id | uuid | yes | logical ref to resulting `rule_runs` |
| error | text | yes | |
Index `(workspace_id, endpoint_id, created_at desc, id desc)`. RLS-STD (unauthenticated rejects logged by `draqen_system` with the endpoint's workspace). Retention 30 days partition drop.

## 5. Integrations

### 5.1 `integrations`
Purpose: one configured connection to an external system; holds encrypted credentials. Also used for sync connector credentials (`linear`, `jira_cloud`, `jira_server`).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| type | text | no | | check in (`github`,`gitlab`,`bitbucket`,`slack`,`teams`,`email_sender`,`email_inbound`,`linear`,`jira_cloud`,`jira_server`) |
| name | text | no | | |
| scope_type | text | no | `'workspace'` | check in (`workspace`,`team`) |
| team_id | uuid | yes | | composite FK; required iff `scope_type='team'` |
| variant | text | no | `'cloud'` | check in (`cloud`,`self_hosted`) |
| base_url | text | yes | | self-hosted GitLab/GHE/Bitbucket Server/Jira Server; https only |
| custom_ca_pem | text | yes | | public CA bundle for self-hosted TLS (not secret) |
| auth_method | text | no | | check in (`oauth`,`token`,`pat`,`app_install`,`smtp`,`ses_iam`,`sendgrid_key`,`mailgun_key`,`imap`,`api_key`) (`pat` = Jira Server/DC personal access token, Nov 17) |
| config | jsonb | no | `'{}'` | non-secret settings, schema per type (5.1.1) |
| config_enc | bytea | yes | | envelope-encrypted secret JSON (5.1.2) |
| config_dek_wrapped | bytea | yes | | |
| config_kek_id | text | yes | | |
| config_enc_version | smallint | no | 1 | |
| secret_expires_at | timestamptz | yes | | F20-Q1: copy of `config_enc.expires_at` made on every write so the expiry-warning job (`integrations.expiry_warn`) does not decrypt rows; index below |
| status | text | no | `'not_setup'` | check in (`not_setup`,`connected`,`degraded`,`error`,`needs_reauth`,`disabled`); `integration.status_changed` maps `degraded`->`degraded`, `error`/`needs_reauth`->`error` (+ `error_code`), others->`connected` |
| status_detail | text | yes | | non-secret message |
| external_account_id | text | yes | | Slack team id / GitHub installation id / Jira cloud id |
| external_account_name | text | yes | | |
| last_checked_at, last_event_at, last_error_at | timestamptz | yes | | overview card "last event" |
| next_check_at | timestamptz | yes | | `tick-integrations` (IMAP poll 1 min, health/DNS 5 min); partial index `(next_check_at) WHERE next_check_at IS NOT NULL AND deleted_at IS NULL` (SYS) |
| error_count_24h | int | no | 0 | |
| connected_by_id | uuid | yes | | |
| version | int | no | 1 | |
| deleted_at | timestamptz | yes | | |
Constraints: `unique (workspace_id, id)`; `check ((scope_type='team') = (team_id IS NOT NULL))`; `check (variant = 'cloud' OR base_url IS NOT NULL)`; unique `(workspace_id, type, external_account_id) WHERE external_account_id IS NOT NULL AND deleted_at IS NULL`.
Indexes: `(workspace_id, type) WHERE deleted_at IS NULL` (overview cards); `(workspace_id, status)`; `(workspace_id, team_id) WHERE team_id IS NOT NULL`. `(secret_expires_at) WHERE secret_expires_at IS NOT NULL AND deleted_at IS NULL` (F20-Q1, SYS).
Entitlements: connecting a git/chat/email/sync integration needs `integrations_git` / `chat_integrations` / `email_channel` / `sync_connectors` respectively; the count of connected `git`/`slack`/`teams` integrations is capped by limit `integrations.max_count` (Free 1, Pro 3, Plus/Ent unlimited); `email_*` and sync credentials are not counted. Provider naming: the `type` column keeps `email_sender` / `email_inbound` and `jira_cloud` / `jira_server`; the concrete provider is `config.provider` (`ses`,`smtp`,`sendgrid`,`mailgun`,`imap`) and events use the catalog provider enum (`ses,imap,smtp,sendgrid,mailgun,jira`). 05's request for per-provider types (`email_inbound_imap`, `email_outbound_*`) is modified accordingly: `email_addresses.inbound_integration_id` / `outbound_integration_id` / `email_domains.integration_id` reference `integrations(workspace_id,id)` of type `email_inbound` / `email_sender`.
RLS-STD. Retention: disconnect = soft delete + secrets nulled immediately; purge row after 30 d. Events (catalog 3.19): `integration.connected`, `integration.updated`, `integration.credentials_rotated` (audit `security`), `integration.status_changed` (health, auth error, recovery; replaces `.error`/`.reauth_required`), `integration.disconnected`. Atoms: `integration.read`, `integration.git.manage`, `integration.slack.manage`, `integration.teams.manage`, `integration.email.manage`, `integration.credentials.rotate`.

#### 5.1.1 `config` (non-secret) schemas (`v:1`)
```json
// git (github|gitlab|bitbucket)
{ "v": 1, "webhook_mode": "auto|manual", "events": ["push","pull_request","review","check"],
  "api_version": "v4", "org": "acme", "key_match": { "case_insensitive": true, "shorthand": false } }
// slack | teams
{ "v": 1, "bot_user_id": "U0123", "default_internal_channel": "C0INT", "scopes": ["chat:write","commands"],
  "unfurl_domains": ["draqen.example.com"], "thread_sync": { "enabled": true, "post_internal_comments": false } }
// email_sender
{ "v": 1, "provider": "ses|smtp|sendgrid|mailgun", "from_default": "support@acme.com",
  "region": "eu-west-1", "smtp": { "host": "smtp.acme.com", "port": 587, "tls": "starttls" },
  "domain": { "name": "acme.com", "spf": "verified", "dkim": "verified", "dmarc": "pending", "checked_at": "..." } }
// email_inbound
{ "v": 1, "provider": "ses|imap", "imap": { "host": "...", "port": 993, "folder": "INBOX", "poll_s": 60 },
  "ses": { "rule_set": "draqen-inbound", "bucket": "draqen-mail" } }
```
#### 5.1.2 `config_enc` plaintext (secret) schema
```json
{ "v": 1, "access_token": "...", "refresh_token": "...", "client_id": "...", "client_secret": "...",
  "webhook_secret": "...", "smtp_password": "...", "api_key": "...", "signing_secret": "...",
  "expires_at": "2026-12-01T00:00:00Z" }
```
Encryption: AES-256-GCM, fresh nonce per write, `aad = workspace_id || integration_id || type`; DEK per row wrapped by KMS key (one KEK per stack; on-prem `local:` KEK from instance secret). Never serialised by any API; `GET /v1/integrations` returns `config` and status only.

### 5.2 `user_integration_accounts`
Per-user links ("create as me", DMs, Git author mapping, connected accounts in preferences).
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| user_id | uuid | no | -> users(id) |
| integration_id | uuid | no | composite FK |
| external_user_id | text | no | |
| external_handle | text | yes | `@maria`, git username |
| token_enc, token_dek_wrapped, token_kek_id | bytea/bytea/text | yes | per-user OAuth token (envelope) |
| scopes | text[] | no | |
| status | text | no | `active`/`revoked`/`needs_reauth` |
| linked_at | timestamptz | no | |
Unique `(integration_id, user_id)`; unique `(integration_id, external_user_id)`; index `(workspace_id, user_id)` (preferences page). RLS-STD. Events: `external_account.linked`, `external_account.unlinked`. Atom: `integration.account.link`.

### 5.3 `integration_event_receipts` (PART-M)
Inbound provider event log + dedupe for `POST /v1/integrations/{git|slack|teams}/events` (catalog store `integration_event_log`; one `integration_event.received` event per verified delivery, IK `integration_event:{provider}:{provider_delivery_id}`).
| Column | Type | Null | Notes |
|---|---|---|---|
| id, created_at | | no | PK `(id, created_at)` |
| workspace_id, integration_id | uuid | no | |
| provider_delivery_id | text | no | `X-GitHub-Delivery`, `X-Gitlab-Event-UUID`, Slack `event_id` |
| event_type | text | no | |
| status | text | no | `processed`,`duplicate`,`rejected_signature`,`ignored`,`error` |
| payload_sha256 | bytea | no | |
| error | text | yes | |
Dedupe: `idempotency_keys` scope `intg:<integration_id>` key `provider_delivery_id` (24 h). Index `(workspace_id, integration_id, created_at desc)`. Retention 14 days partition drop. RLS-STD.

### 5.4 `managed_secrets` and `managed_secret_versions` (certificates and keys with rotation)
Purpose (P06.8): one place for long-lived key material that other domains need: SAML SP signing and encryption certificates and private keys for 01 `auth_realms` (provider `saml`), cached IdP signing certificates, SIEM and webhook secrets are NOT moved here (they keep their `*_enc` columns); OIDC broker realms need no rows.
`managed_secrets`: STD; `owner_domain text` (`identity`,`integrations`,...), `owner_ref text` (e.g. `auth_realm:{uuid}`), `purpose text` (check in (`saml_sp_signing`,`saml_sp_encryption`,`saml_idp_signing`,`oidc_client_secret`,`generic`)), `status` (`active`,`rotating`,`retired`), `rotation_days int null` (default 365 for SP certs), `expiry_warn_days int[]` default `{60,30,7}`, `current_version_id uuid`, `next_version_id uuid null`, `version int`. Unique `(workspace_id, owner_domain, owner_ref, purpose)`.
`managed_secret_versions`: STD; `secret_id` composite FK; `version_no int`; `status` (`active`,`next`,`retired`); `public_cert_pem text null` (certificates are public), `fingerprint_sha256 text`, `not_before`, `not_after timestamptz`; private material only as `private_enc bytea`, `private_dek_wrapped bytea`, `private_kek_id text` (KMS envelope, D-auto-9; local KEK on-prem); `created_by_type/created_by_id`, `activated_at`, `retired_at`. Unique `(secret_id, version_no)`; partial unique `(secret_id) WHERE status='active'`; index `(not_after) WHERE status IN ('active','next')` (expiry sweep).
**Rotation:** generate a `next` version (ACS metadata exposes both certificates: the IdP admin imports the new one), operator or job `secrets.rotate_due` promotes `next` to `active` at `activated_at` and keeps the old as `retired` for an overlap of 30 days (then purged by `secrets.purge_retired`, private key destroyed first). Private keys are never returned by any API or logged. IdP certificate refresh from metadata URL by `secrets.refresh_idp_metadata` (daily; change => `saml` realm `auth_realm.updated` by 01 and `secret.rotated`).
RLS-STD (tenant select of metadata columns only, never `private_*`: column grants). Events: `secret.rotated` (AU `security`, addendum), `secret.expiring` (60/30/7 days, NT `system_notice` to owners and admins, addendum). Atoms: `auth.realm.manage` (01) governs SAML certificate actions; no new atom. Jobs: `secrets.rotate_due`, `secrets.expiry_warn` (daily via `tick-daily`), `secrets.refresh_idp_metadata`, `secrets.purge_retired`.


`managed_secrets` [no-std]:

**Columns of `managed_secrets`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| owner_domain | text | no |  | `identity`, `integrations`, ... |
| owner_ref | text | no |  | e.g. `auth_realm:{uuid}` |
| purpose | text | no |  | CHECK in (`saml_sp_signing`,`saml_sp_encryption`,`saml_idp_signing`,`oidc_client_secret`,`generic`) |
| status | text | no | 'active' | CHECK in (`active`,`rotating`,`retired`) |
| rotation_days | int | yes |  | default 365 for SP certificates (applied by the service) |
| expiry_warn_days | int[] | no | '{60,30,7}' |  |
| current_version_id | uuid | no |  | composite FK managed_secret_versions, DEFERRABLE INITIALLY DEFERRED (created in the same transaction as the first version) |
| next_version_id | uuid | yes |  | composite FK managed_secret_versions, DEFERRABLE INITIALLY DEFERRED |
| version | int | no | 1 |  |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(workspace_id, owner_domain, owner_ref, purpose)`.
FK:
- `(workspace_id, next_version_id) -> versions(workspace_id, id)`
- `(workspace_id, current_version_id) -> managed_secret_versions(workspace_id, id)`
- `(workspace_id, next_version_id) -> managed_secret_versions(workspace_id, id)`
Check: `purpose IN ('saml_sp_signing','saml_sp_encryption','saml_idp_signing','oidc_client_secret','generic')`; `status IN ('active','rotating','retired')`.

`managed_secret_versions` [no-std]:

**Columns of `managed_secret_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| secret_id | uuid | no |  | composite FK managed_secrets, ON DELETE CASCADE |
| version_no | int | no |  |  |
| status | text | no |  | CHECK in (`active`,`next`,`retired`) |
| public_cert_pem | text | yes |  | certificates are public |
| fingerprint_sha256 | text | yes |  | (assumed: null for non-certificate secrets) |
| not_before | timestamptz | yes |  | (assumed: null for non-certificate secrets) |
| not_after | timestamptz | yes |  | (assumed: null for non-certificate secrets) |
| private_enc | bytea | yes |  | KMS envelope (D-auto-9); NULL after the private key is destroyed (retired versions) |
| private_dek_wrapped | bytea | yes |  |  |
| private_kek_id | text | yes |  | local KEK on-prem |
| created_by_type | text | no | 'user' | actor type |
| created_by_id | uuid | yes |  | actor id |
| activated_at | timestamptz | yes |  |  |
| retired_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(secret_id, version_no)`.
Partial unique `(secret_id) WHERE status = 'active'`.
FK:
- `(workspace_id, secret_id) -> managed_secrets(workspace_id, id)` ON DELETE CASCADE
Check: `status IN ('active','next','retired')`.
Indexes:
- `(not_after) WHERE status IN ('active','next')` : expiry sweep

### 5.5 `mcp_settings` (F28-R1; one row per workspace)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | PK, FK `workspaces` |
| enabled | boolean | no | false | master switch; entitlement `mcp` also required; absent row = disabled (rows are created lazily) |
| tool_allowlist | jsonb | no | read tools only; **no write tool** (D-05, batch 15) | `{v:1, read:[...], write:[], admin:[]}` (default = every read tool, `write: []`, `admin: []`; each write tool is added one by one; new tools enter off); names validated against the compiled tool registry (unknown name -> `422 validation_failed` `mcp.unknown_tool`); `check (jsonb_typeof(tool_allowlist)='object')` |
| include_restricted | boolean | no | false | R2-S4: when false, security-level issues never reach any MCP tool (one facade `internal/mcp/facade`); turning it on needs `mcp.manage` plus an acknowledgement and is audited |
| include_internal | boolean | no | false | R2-S4: when false, internal comments and internal-only fields never reach any MCP tool; same acknowledgement and audit |
| calls_per_hour | int | yes | | optional workspace cap below the plan cap, `>= 1` |
| version | int | no | 1 | optimistic lock (`expected_version`) |
| updated_by_id | uuid | yes | | records who changed the settings, including the two ceiling switches |
| created_at / updated_at | timestamptz | no | now() | |
RLS-STD. Events: `mcp.settings_changed` (catalogue, AU). Atom `mcp.manage`. Allow-list change effective within 30 s (settings cache). Migration tag `0300_mcp_settings` (F28), folded into `0022` below.

### 5.6 `mcp_usage_log` (F28-R2; PART-M monthly on `created_at`)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | UUIDv7; PK `(id, created_at)` |
| created_at | timestamptz | no | partition key |
| workspace_id | uuid | no | |
| user_id | uuid | no | acting user (the app user for workspace keys) |
| credential_kind | text | no | `api_key` (audience `mcp`), `oauth` (audience `mcp`) |
| credential_id | uuid | yes | key or grant id |
| client_name | text | yes | MCP `clientInfo.name`, truncated to 80 |
| tool | text | no | |
| outcome | text | no | `ok`,`denied_scope`,`denied_allowlist`,`denied_permission`,`not_found`,`validation_failed`,`gate_failed`,`ratelimited`,`error` |
| duration_ms | int | no | |
| cost | int | no | complexity units charged |
| target_count | smallint | yes | number of resolved targets (D-05/A17, R2-S6: identifiers and argument hashes are not logged, so the log cannot reveal objects the reader may not see; debugging uses `request_id`) |
| request_id | text | yes | `X-Request-Id` |
Indexes: `(workspace_id, created_at desc, id desc)` (log page keyset); `(workspace_id, user_id, created_at desc)`; `(workspace_id, tool, created_at desc)`. RLS-STD; SELECT needs `mcp.manage`. No events (high volume, like `webhook_deliveries`). Retention: 90 days by partition drop (key `mcp_usage_log`, S, registered in `partition_registry`). Not mixed with `api_usage_hourly` (13.10), which keeps the hourly per-credential counters (`deprecated_calls` added there).

## 6. Git

### 6.1 `git_repo_links`
Purpose: repository linked to a team (branch naming, default target branch, provider hook state).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| integration_id | uuid | no | | composite FK |
| team_id | uuid | no | | composite FK -> teams |
| provider_repo_id | text | no | | provider's immutable id |
| full_name | text | no | | `acme/api` |
| web_url | text | no | | |
| default_branch | text | no | `'main'` | |
| target_branch | text | no | `'main'` | PR target default (create-PR deferred; used for branch creation base) |
| branch_format | text | no | `'{key}-{slug}'` | tokens: `{key}`,`{number}`,`{slug}`,`{type}`,`{assignee}`; check `branch_format ~ '\{key\}\|\{number\}'` (must carry the key) |
| shorthand_enabled | boolean | no | false | `lin123`-style matching |
| external_hook_id | text | yes | | provider webhook id when auto-registered |
| hook_status | text | no | `'unknown'` | `ok`,`missing`,`invalid_signature`,`unknown` |
| is_active | boolean | no | true | |
| last_event_at | timestamptz | yes | | |
| last_pr_poll_at | timestamptz | yes | | F20-Q5: Bitbucket Server checks poll-fallback cursor |
Unique `(integration_id, provider_repo_id, team_id)`. Indexes `(workspace_id, team_id) WHERE is_active`; `(integration_id, provider_repo_id)` (inbound event routing). RLS-STD. Events: `git_repo.linked`, `git_repo.unlinked` (branch-format/target edits are `integration.updated`); `git_branch.created` when the "Create branch" button calls the provider. Atoms: `integration.git.manage`, `team.settings.git.edit` (team-scoped repo link, branch format, status mapping), `git.branch.create` (issue-level).

### 6.2 `git_status_mappings`
Purpose: admin-facing mapping event -> status per team; each row generates/owns a `rules` row (`kind='git_mapping'`, so history, limits and loop guard apply uniformly).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| team_id | uuid | no | | |
| repo_link_id | uuid | yes | | null = all repos of the team |
| event | text | no | | check in (`branch_created`,`pr_opened`,`pr_draft_opened`,`pr_ready_for_review`,`pr_review_approved`,`pr_changes_requested`,`pr_merged`,`pr_closed_unmerged`,`checks_failed`,`checks_passed`) |
| to_status_id | uuid | no | | composite FK -> statuses (03) |
| from_categories | text[] | yes | | null = any; e.g. `{started,unstarted}` |
| never_backwards | boolean | no | true | do not move to an earlier status category |
| require_all_merged | boolean | no | true | F20-Q2: the `pr_merged` mapping fires only when the issue has no other open or draft PR in `git_links` |
| respect_gates | boolean | no | true | false only with audit and permission |
| is_enabled | boolean | no | true | |
| rule_id | uuid | yes | | generated rule |
Unique `(team_id, coalesce(repo_link_id, '00000000-0000-0000-0000-000000000000'), event)`. Index `(workspace_id, team_id)`. RLS-STD. Seeded by the Software blueprint (PR opened -> "Code Review", merged -> "Code Merged"). Events: none of its own: each mapping owns a `rules` row (`kind='git_mapping'`), so changes emit `rule.created` / `rule.updated` / `rule.enabled|disabled` / `rule.deleted`. Atoms: `team.settings.git.edit`, `integration.git.manage`.

### 6.3 `git_links`
Purpose: branch / PR / commit linked to an issue (issue Links tab, gate `pr_merged`, list "has PR" filter).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| issue_id | uuid | no | | composite FK -> issues(workspace_id,id) ON DELETE CASCADE |
| integration_id | uuid | no | | |
| repo_link_id | uuid | yes | | null if repo not linked to a team (key-matched only) |
| provider | text | no | | `github`,`gitlab`,`bitbucket` |
| repo_full_name | text | no | | |
| kind | text | no | | check in (`branch`,`pr`,`commit`) |
| external_id | text | no | | PR number / commit sha / branch name |
| title | text | yes | | PR title or commit subject |
| url | text | no | | |
| state | text | no | | pr: `open`,`draft`,`merged`,`closed`; branch: `active`,`deleted`; commit: `n/a` |
| head_branch, base_branch | text | yes | | |
| author_external | text | yes | | provider login |
| author_user_id | uuid | yes | | mapped via `user_integration_accounts` |
| review_state | text | no | `'none'` | `none`,`approved`,`changes_requested`,`review_requested` |
| checks_state | text | no | `'none'` | `none`,`pending`,`success`,`failure`,`neutral` |
| checks_summary | jsonb | yes | | `{v:1, total, passed, failed, items:[{name,state,url}]}` <= 2 KB |
| link_source | text | no | | `key_in_branch`,`key_in_title`,`key_in_description`,`key_in_commit`,`manual`,`created_by_draqen` |
| opened_at, merged_at, closed_at | timestamptz | yes | | |
| last_event_at | timestamptz | no | now() | |
Unique `(issue_id, integration_id, repo_full_name, kind, external_id)`. Indexes: `(workspace_id, issue_id, kind, state)` (Links tab); `(integration_id, repo_full_name, kind, external_id)` (webhook upsert/lookup); `(workspace_id, issue_id) WHERE kind='pr' AND state='merged'` (`pr_merged` gate); `(workspace_id, issue_id) WHERE kind='pr' AND state IN ('open','draft')`. RLS-STD. Retention: cascades with issue; branch rows in `deleted` state purged after 90 d. Events (catalog 3.19): `git_link.created`, `git_link.updated`, `git_link.removed` (webhook `Attachment` kind git); PR state changes also emit `git_pr.opened`, `git_pr.ready_for_review`, `git_pr.review_submitted`, `git_pr.checks_changed`, `git_pr.merged`, `git_pr.closed`, `git_pr.reopened` (all feed the single rule trigger `git_pr_event`, filter `pr_event`); pushes emit `git_commit.pushed`. Atoms: `issue.git_link.read` (visibility inherited from the issue), `issue.git_link.manage` (manual link/unlink).

### 6.4 `chat_thread_links`
Slack/Teams thread <-> issue comments sync (decided: external comments only by default; internal opt-in per mapping).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| issue_id | uuid | no | | composite FK |
| integration_id | uuid | no | | |
| channel_id | text | no | | |
| thread_id | text | no | | Slack `thread_ts` / Teams message id |
| sync_direction | text | no | `'two_way'` | `in`,`out`,`two_way` |
| sync_internal_comments | boolean | no | false | |
| source | text | no | | `route_post`,`message_action`,`intake`,`manual` |
| last_synced_at | timestamptz | yes | | |
Unique `(integration_id, channel_id, thread_id)`; index `(workspace_id, issue_id)`; `(workspace_id, integration_id, channel_id)` (F20: channel-deleted cleanup). RLS-STD. Events: `chat_thread.linked`, `chat_thread.unlinked`; inbound slash commands and message actions are `chat_command.received` / `chat_message_action.received` (store `integration_event_log`). Atom: `integration.chat.use` (not in catalog; registered in `catalogs/addenda/06-permissions.md`).
Privacy rule enforced in service: a target with `audience = 'external'` never receives internal comments regardless of `sync_internal_comments`.

### 6.5 `chat_thread_messages` (F20-Q3)
Message id <-> comment id map for edit, delete and echo suppression of synced chat threads.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| thread_link_id | uuid | no | | composite FK `(workspace_id, thread_link_id) -> chat_thread_links` ON DELETE CASCADE |
| message_id | text | no | | Slack `ts` / Teams message id |
| comment_id | uuid | yes | | composite FK `comments(workspace_id,id)` (02) ON DELETE SET NULL |
| direction | text | no | | check in (`out`,`in`) |
Unique `(workspace_id, id)`, `(thread_link_id, message_id)`. Index `(workspace_id, comment_id) WHERE comment_id IS NOT NULL`. RLS-STD. Retention: with the thread link (cascade).

### 6.6 `chat_conversation_refs` (F20-Q4; Teams proactive messaging)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| integration_id | uuid | no | | composite FK `integrations` |
| kind | text | no | | check in (`channel`,`personal`) |
| channel_id | text | yes | | |
| external_user_id | text | yes | | |
| conversation_id | text | no | | |
| service_url | text | no | | check `service_url ~ '^https://'` |
| tenant_id | text | no | | Teams tenant |
Unique `(workspace_id, id)`, `(integration_id, conversation_id)`. Indexes `(integration_id, channel_id) WHERE channel_id IS NOT NULL`; `(integration_id, external_user_id) WHERE external_user_id IS NOT NULL`. RLS-STD.

## 7. Channel routing

### 7.1 `channel_routes`
Purpose: simple "post to channel(s) when text matches" page; compiles to a normal `rules` row (`kind='channel_route'`, trigger `issue.created`/`issue.updated`, one `notify` action).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | |
| description | text | yes | | |
| owner_id | uuid | no | | |
| is_enabled | boolean | no | true | |
| scope | jsonb | no | `'{"v":1}'` | `{v:1, team_ids:[], project_ids:[], issue_type_ids:[]}` (empty arrays = all); mirrored into the generated rule's `rule_scope_items` |
| trigger_events | text[] | no | `{issue.created}` | subset of (`issue.created`,`issue.updated`) |
| text_combine | text | no | `'all'` | `all` (AND) or `any` (OR) across `text_conditions` |
| text_conditions | jsonb | no | `'{"v":1,"items":[]}'` | schema 7.1.1 |
| filter | jsonb | yes | | filter AST (priority, labels, customer, ...), ANDed with the text match |
| message_template | jsonb | no | | schema 7.1.2 |
| thread_per_issue | boolean | no | false | later matches reply in the first post's thread |
| dedupe_mode | text | no | `'once_per_issue'` | `once_per_issue`,`once_per_issue_per_target`,`every_match` |
| rate_limit_per_hour | int | no | 120 | per route, drops are counted in run history as `blocked_limit` |
| rule_id | uuid | yes | | generated rule (unique) |
| version | int | no | 1 | |
| ACTOR created_by_id | | | | |
| deleted_at | timestamptz | yes | | |
Constraints: unique `(workspace_id, lower(name)) WHERE deleted_at IS NULL`; `check (text_combine IN ('all','any'))`; `check (jsonb_array_length(text_conditions->'items') > 0 OR filter IS NOT NULL)` (a route must match something); `check (jsonb_array_length(text_conditions->'items') <= 8)`.
Indexes: `(workspace_id) WHERE is_enabled AND deleted_at IS NULL`; unique `(rule_id)`. RLS-STD. Events: `channel_route.created`, `channel_route.updated` (also enable/disable), `channel_route.deleted` (the generated `rules` row emits its own `rule.*` events). Atoms: `channel_route.manage` (list and edit), `integration.chat.use`. Entitlement `chat_integrations`.
Runtime note: text matching runs in the rule engine as a pre-filter on `title_text` / `description_text` (plain text derived columns, ADR-007); no index needed because it only evaluates the single event's issue.

#### 7.1.1 `text_conditions`
```json
{ "v": 1,
  "items": [
    { "field": "title",       "op": "contains",     "values": ["refund", "chargeback"], "values_combine": "any", "case_sensitive": false, "whole_word": false },
    { "field": "description", "op": "contains",     "values": ["chargeback"],           "values_combine": "all" },
    { "field": "title",       "op": "not_contains", "values": ["test"],                 "values_combine": "any" }
  ] }
```
The column stores exactly this object (`v` is the schema key). Operators: `contains`, `not_contains`, `starts_with`. Fields: `title`, `description` (also accepted later: `acceptance_criteria`). Each item: values joined by `values_combine` (`any`/`all`); items joined by the route's `text_combine`. Max 8 items, 20 values each, 100 chars per value.

Full example (the "refund AND chargeback" case from the UI doc):
```json
{
  "name": "Billing disputes to #support-billing",
  "scope": { "v": 1, "team_ids": ["0194c0de-0000-7000-8000-00000000a001"], "project_ids": [], "issue_type_ids": [] },
  "trigger_events": ["issue.created", "issue.updated"],
  "text_combine": "all",
  "text_conditions": { "v": 1, "items": [
    { "field": "title", "op": "contains", "values": ["refund"], "values_combine": "any", "case_sensitive": false },
    { "field": "description", "op": "contains", "values": ["chargeback"], "values_combine": "any", "case_sensitive": false } ] },
  "filter": { "priority": { "lte": 2, "neq": 0 }, "labels": { "name": { "in": ["billing"] } } },
  "message_template": { "v": 1, "text": "New billing dispute {{issue.key}}: {{issue.title}} ({{issue.priority}}) by {{issue.reporter.name}}",
                        "link": true, "include_fields": ["status", "assignee", "customer"], "mention_assignee": true },
  "thread_per_issue": true,
  "dedupe_mode": "once_per_issue",
  "rate_limit_per_hour": 60
}
```
#### 7.1.2 `message_template` (`v:1`)
`{ v, text (smart values), link bool, include_fields[], mention_assignee bool, locale: "workspace|recipient" }`; rendered to Slack Block Kit / Teams Adaptive Card by the adapter.

### 7.2 `channel_route_targets`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| route_id | uuid | no | | composite FK ON DELETE CASCADE |
| integration_id | uuid | no | | composite FK (type slack/teams) |
| channel_id | text | no | | |
| channel_name | text | no | | snapshot for display |
| provider_team_id | text | yes | | Teams team id |
| audience | text | no | `'internal'` | `internal`,`external` (Slack Connect / shared channels flagged external) |
| position | smallint | no | 0 | |
| bound_security_level_ids | uuid[] | no | `'{}'` | S1: levels this channel is bound to (set by `security.level.manage`). Posts for restricted issues are suppressed unless the issue's level is in this list (and the channel `audience` is `internal`) |
Unique `(route_id, integration_id, channel_id)`; index `(workspace_id, integration_id, channel_id)` (channel deleted -> mark routes broken). RLS-STD. Rule: a route whose text/filter could expose internal data (any template field not customer-visible) cannot target `audience='external'`; enforced at save.

### 7.3 `channel_route_posts`
Dedupe ledger and thread anchors.
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id, route_id, issue_id, target_id | uuid | no | PK `(route_id, issue_id, target_id)` |
| message_id | text | yes | Slack `ts` / Teams message id (thread anchor) |
| posted_at | timestamptz | no | |
| match_hash | bytea | yes | hash of matched text, used when `dedupe_mode = every_match` to skip identical re-posts |
Insert is `ON CONFLICT DO NOTHING RETURNING` in the same tx as the decision -> exactly-once per policy even with worker retries. Index `(posted_at)` for purge (180 days, policy `channel_route_posts`). RLS-STD. Events: `chat_message.posted` (IK `chat:{rule_id}:{issue_id}`; written in the same tx as the ledger insert), `chat_message.failed` (notifies the rule owner via `rule_notice`).

## 8. Notifications

### 8.1 `notification_types` (INST-RO)
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text PK | no | exactly the catalog types (events.md 4.2): `mention`,`reply`,`assignment`,`status_change`,`customer_reply`,`sla_warning`,`sla_breach`,`rule_notice`,`system_notice`,`access_request`,`project_update`,`view_match`,`reminder`, customer: `ticket_reply`,`ticket_status`,`ticket_survey`,`release_notes` (D-evt-10 default (a)) |
| category | text | no | `activity`,`sla`,`automation`,`system`,`customer` |
| default_channels | jsonb | no | `{"inbox":true,"email":true,"slack":false,"teams":false,"push":true}` (all on by default per inbox.md except chat) |
| lockable | boolean | no | admin may mark mandatory (e.g. `sla_breached`) |
| customer_visible | boolean | no | true only for `ticket_reply`,`ticket_status`,`ticket_survey`,`release_notes` (customer notification centre, events.md section 7 R10) |
| min_plan_channels | jsonb | no | channel -> entitlement key (F17-R6). Seed `{"slack":"chat_integrations","teams":"chat_integrations","email":null,"push":null,"inbox":null}`; a channel cell is shown locked when the key is false for the plan |

Seed (consolidated, section 24.3; S12 seeds `project_update`, `view_match`, `release_notes`): `lockable` is true for `sla_breach`, `sla_warning`, `system_notice`, `access_request`; every other type false. Other domains' proposed types are mapped, not added: 04 `project.update` -> `project_update`, `view.new_match` -> `view_match`, `doc.mention`/`doc.comment` -> `mention`/`reply` (target document), `release.published` -> `release_notes` (customers) or `system_notice` (staff), `dashboard.report` -> `system_notice`; 05 `sla.warned` -> `sla_warning`, `sla.breached` -> `sla_breach`, `csat.response_received` and `email.bounced` -> `system_notice`.

### 8.2 `notifications` (PART-M)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK 1 |
| created_at | timestamptz | no | | PK 2; = source event time for idempotent insert |
| workspace_id | uuid | no | | |
| user_id | uuid | no | | recipient (logical ref -> users) |
| type | text | no | | FK -> `notification_types(key)` (instance table) |
| issue_id | uuid | yes | | denormalised for group-by-issue |
| subject_type / subject_id | text / uuid | yes | | comment, project, sla, rule_run, import_job, export_job |
| group_key | text | no | | catalog 4.2: `issue:{id}`, `project:{id}`, `rule:{id}`, `access:{request_id}`, `view:{id}`, `release:{id}` or literal `system`; group-by-issue is a read-time feature |
| actor_type / actor_id | text / uuid | yes | | |
| visibility | text | no | `'internal'` | `internal` or `customer` (customer notification centre only shows `customer`) |
| payload | jsonb | no | | `{v:1, summary_key, params:{...}, issue:{key,title}, actor:{name}}` render snapshot, <= 2 KB |
| source_event_id | uuid | yes | | |
| dedupe_key | text | no | | catalog IK `notif:{user_id}:{source_event_id}:{type}`; unique `(workspace_id, user_id, dedupe_key, created_at)` (created_at = source event time) |
| is_mandatory | boolean | no | false | pref lock applied; cannot be disabled |
| read_at | timestamptz | yes | | |
| snoozed_until | timestamptz | yes | | user snooze (`H`); `tick-snooze` emits `notification.unsnoozed`. Reminders are separate rows in `reminders` (8.9) and create a `reminder` notification when due |
| snooze_woken_at | timestamptz | yes | | set by wake sweep, triggers realtime |
| surfaced_at | timestamptz | no | now() | F17-R1: ordering key of the inbox; `= created_at` on insert, set to `now()` by the snooze wake sweep so a woken item reappears at the top without rewriting the partition key |
| archived_at | timestamptz | yes | | archive/delete from inbox |
| importance | text | no | `'normal'` | check in (`normal`,`not_important`,`keep`); `not_important` = candidate for the "delete not important" purge (14.4); `keep` = exempt from age purge and from the not-important purge |
| marked_by_id / marked_at | uuid / timestamptz | yes | | who set `importance` to a non-normal value (user for own rows; admins use bulk marking by type/age through `retention.cleanup`, audited) |
PK `(id, created_at)`. Indexes:
| Index | Serves |
|---|---|
| `(workspace_id, user_id, surfaced_at desc, id desc) WHERE archived_at IS NULL` | inbox list All/Unread (read filter applied, snooze filter `snoozed_until IS NULL OR <= now()` applied as post-filter; snoozed rows are few) |
| `(workspace_id, user_id, surfaced_at desc, id desc) WHERE archived_at IS NULL AND read_at IS NULL` | Unread tab |
| `(workspace_id, user_id, snoozed_until) WHERE snoozed_until IS NOT NULL AND archived_at IS NULL` | Snoozed tab and wake sweep |
| `(workspace_id, user_id, issue_id, created_at desc) WHERE archived_at IS NULL` | group-by-issue expansion; "mark issue read"; unsubscribe cleanup |
| `(workspace_id, created_at) WHERE importance = 'not_important'` | not-important purge preview and execution (14.4) |
| unique `(workspace_id, user_id, dedupe_key, created_at)` | idempotent fan-out |
Mark-all-read touches only the unread partial index range. Badge count comes from `inbox_counters` (8.7), not `count(*)`.
RLS-STD plus per-user predicate at service layer (`user_id = actor`; admins never read others' notification rows; admin pref overrides are on prefs only). Retention: DELETE batches of read rows older than **60 d** (setting `retention.notification_days`, default 60, D-auto-7 answer), archived older than 30 d, unread older than 365 d; rows with `importance='keep'` are exempt from all age purges; partitions dropped after 13 months. Importance changes emit `retention.importance_changed` (addendum; audit only for admin bulk marking). S1: notification payloads for restricted issues are produced only for recipients who can see the level (the fan-out consumer applies 02's predicate on the recipient, recipients who lose access are retracted with `notification.deleted reason=retracted`); `payload.summary` never contains restricted titles for non-members. Events (catalog 3.16, all user-private, IK `notif:...`): `notification.created`, `notification.read`, `notification.unread`, `notification.all_read`, `notification.snoozed`, `notification.unsnoozed`, `notification.archived`, `notification.deleted` (reason `user`/`retracted`/`retention`; `comment.deleted` and `issue.deleted` retract unread `reply`/`mention` rows by `source_event_id`). Atom: `me.notifications.manage` (baseline, own rows only).

### 8.3 `notification_deliveries` (PART-M, same `created_at` as parent notification)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id, created_at | | no | | PK `(id, created_at)`; created_at = parent's |
| workspace_id | uuid | no | | |
| notification_id | uuid | no | | FK `(workspace_id, notification_id, created_at) -> notifications(workspace_id,id,created_at) ON DELETE CASCADE` (notifications also has `unique(workspace_id,id,created_at)`) |
| user_id | uuid | no | | |
| channel | text | no | | `email`,`slack`,`teams`,`push` (inbox is the notification row itself; a digest is an `email` delivery with `digest_id`) |
| status | text | no | `'queued'` | `queued`,`sent`,`failed`,`suppressed_by_pref`,`suppressed_quiet_hours`,`digested`,`skipped_read` (read before send),`rate_limited`,`skipped_not_linked` (no linked chat account),`skipped_expired` (F17-R3; same extension for `notification.dispatched.status`) (mirrors `notification.dispatched` status; an address on 05 `email_suppressions` is `failed` with `error='email_suppressed'`) |
| scheduled_for | timestamptz | no | now() | quiet hours push this forward |
| attempts | smallint | no | 0 | |
| provider_message_id | text | yes | | |
| digest_id | uuid | yes | | -> notification_digests |
| error | text | yes | | |
| sent_at | timestamptz | yes | | |
Indexes: `(scheduled_for) WHERE status='queued'` (sweep); `(workspace_id, notification_id)`; `(workspace_id, user_id, created_at desc) WHERE status='digested' AND digest_id IS NULL` (digest builder). RLS-STD. Retention with notifications. Events: `notification.dispatched` (IK `{notification_id}:{channel}`; unique `(notification_id, channel, created_at)` claims the send before calling the provider).

### 8.4 `notification_prefs`
Purpose: matrix type x channel at three scopes. Effective value for user U (team T): locked admin row (user scope) > locked team row > locked workspace row > user row > team row > workspace row > `notification_types.default_channels`.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| scope_type | text | no | | `workspace`,`team`,`user` |
| scope_id | uuid | no | | workspace id / team id / user id |
| type | text | no | | notification type key |
| channel | text | no | | `inbox`,`email`,`slack`,`teams`,`push` |
| enabled | boolean | no | | |
| locked_by_admin | boolean | no | false | mandatory: lower scopes cannot change |
| set_by_type | text | no | `'user'` | `user`,`admin`,`default` |
| set_by_id | uuid | yes | | admin who overrode (audited) |
Unique `(workspace_id, scope_type, scope_id, type, channel)`. Checks: `locked_by_admin => set_by_type = 'admin'`; `scope_type='user' OR set_by_type IN ('admin','default')`; `type`/`channel` combination must be allowed by `notification_types.lockable` when locked. Indexes: `(workspace_id, scope_type, scope_id)` (matrix load); `(workspace_id, type, channel) WHERE locked_by_admin` (fan-out locked lookup). RLS-STD; service: users read/write only own `user` scope; admin routes write `user` scope with `set_by_type='admin'`. Events: `notification_prefs.updated` (`scope_type='user'`; audit `log` + AU when `set_by_type='admin'`), `notification_default.updated` (`scope_type` workspace/team, incl. locks; AU). Atoms: `me.notifications.manage` (own prefs), `notification.defaults.manage`, `notification.override.user`, `notification.lock.manage`.

### 8.5 `notification_user_settings`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id, user_id | uuid | no | | PK `(workspace_id, user_id)` |
| digest_mode | text | no | `'off'` | `off`,`daily`,`weekly` |
| digest_time | time | no | `'08:00'` | local |
| digest_weekday | smallint | yes | | 1..7 for weekly |
| quiet_hours | jsonb | no | `'{"v":1,"enabled":false}'` | `{v:1, enabled:true, start:"22:00", end:"07:00", days:[1,2,3,4,5,6,7], channels:["push","email","slack","teams"]}` |
| snooze_defaults | jsonb | no | presets | `{v:1, presets:[{"key":"1h","rel":"PT1H"},{"key":"tomorrow","at":"09:00","next_day":true}], default:"tomorrow"}` |
| group_by_issue | boolean | no | true | |
| muted_until | timestamptz | yes | | do-not-disturb |
| notify_own_changes | boolean | no | false | F17-R2: events 4.2 step 2, "notify me of my own changes" |
Timezone from `user_prefs` (03). RLS-STD (user-only at service layer). Events: `notification_prefs.updated` (quiet hours, digest, snooze presets). Atom: `me.notifications.manage`.

### 8.6 `notification_digests`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| user_id | uuid | no | |
| window_start, window_end | timestamptz | no | |
| status | text | no | `pending`,`sent`,`empty`,`failed` |
| next_send_at | timestamptz | no | pending rows only: due time in the user's timezone (`tick-digest`, 15 min) |
| notification_count | int | no | |
| job_id | uuid | yes | |
| sent_at | timestamptz | yes | |
Unique `(user_id, window_start, window_end)`; index `(workspace_id, status, window_end)`; `(next_send_at) WHERE status='pending'` (SYS sweep). Retention 90 d (DELETE). RLS-STD. Events: `notification.digest_sent`.

### 8.7 `inbox_counters`
| Column | Type | Null | Default |
|---|---|---|---|
| workspace_id, user_id | uuid | no | PK |
| unread_count | int | no | 0 |
| snoozed_count | int | no | 0 |
| updated_at | timestamptz | no | now() |
Maintained in the same tx as notification insert/read/archive (single-row upsert; reconciled nightly by `count(*)` job). Serves the bell/sidebar badge in O(1). RLS-STD.

### 8.8 `push_subscriptions`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| user_id | uuid | no | | |
| endpoint | text | no | | Web Push endpoint URL |
| p256dh | text | no | | public key |
| auth_enc, auth_dek_wrapped, auth_kek_id | bytea/bytea/text | no | | auth secret, envelope |
| user_agent / device_label | text | yes | | sessions/devices list |
| expires_at | timestamptz | yes | | |
| failure_count | int | no | 0 | removed after 3 consecutive 404/410 |
| last_success_at | timestamptz | yes | | |
| revoked_at | timestamptz | yes | | |
Unique `(workspace_id, endpoint)`; index `(workspace_id, user_id) WHERE revoked_at IS NULL`. VAPID keys in `instance_config` (secret). RLS-STD. Events: `push_subscription.registered`, `push_subscription.revoked` (reason `user`/`gone`).

### 8.9 `reminders`
Purpose: "remind me about this issue" (`H` on an issue; store named `reminders` in events.md 3.16). When due, a `reminder` notification is created.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| user_id | uuid | no | | -> `users(id)` (01); owner |
| issue_id | uuid | no | | composite FK -> `issues(workspace_id,id)` (02) ON DELETE CASCADE |
| remind_at | timestamptz | no | | |
| state | text | no | `'pending'` | `pending`,`fired`,`canceled` |
| note | text | yes | | <= 500 chars |
| fired_at | timestamptz | yes | | |
Indexes: `(remind_at) WHERE state='pending'` (`tick-snooze`, SYS sweep every minute); `(workspace_id, user_id, state, remind_at)` (my reminders list). Unique `(user_id, issue_id) WHERE state='pending'` (one open reminder per issue and user). RLS-STD + own-rows predicate. Retention: fired/canceled rows purged after 90 days. Events: `reminder.set`, `reminder.due` (IK `T`, creates the `reminder` notification), `reminder.canceled`. Atom: `me.favorites.manage` (baseline).

## 9. Queue, outbox, sync id, idempotency

Shapes below are the ones requested from this domain by `catalogs/events.md` ("Requests to other domains"). One mutation = one transaction: `SET LOCAL app.workspace_id`, authorisation, gates (in-transaction, R11), business change, **`next_sync_id()`**, history row (`issue_events` / `audit_log` / own log table), one `outbox` row per event, one `change_log` row per changed entity; `COMMIT`. Nothing outside the database is touched inside the transaction.

### 9.1 `jobs`
Purpose: Postgres queue adapter (ADR-004, events.md 5.2) for container/on-prem mode (`cmd/worker`) and the durable record of long jobs in every mode (in AWS mode work arrives through SQS, but `jobs` still tracks import/export/report/purge state and backs the `job.*` events). Enqueue happens in the business transaction. In Postgres mode the relay also inserts one `jobs` row per `(event, topic)` with `kind='event.dispatch'` and `payload = {outbox_id}`.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid PK | no | | UUIDv7 (no sequence) |
| workspace_id | uuid | yes | | null = system job (partition mgmt, anchor, retention sweep); RLS policy allows `workspace_id IS NULL` only to `draqen_system` |
| queue | text | no | | check in the catalog queue names: `events-webhooks`,`events-notifications`,`notify-email`,`notify-slack`,`notify-teams`,`notify-push`,`events-rules`,`events-sla`,`events-analytics`,`events-sync`,`events-index`,`events-rollups`,`events-views`,`events-publish`,`events-config`,`events-audit-siem`,`jobs-import`,`jobs-export`,`jobs-reports`,`jobs-bulk`,`jobs-translate`,`jobs-index`,`jobs-maintenance` |
| kind | text | no | | FK -> `job_kinds(key)` (9.8), e.g. `import.run_chunk`, `export.build`, `embeddings.upsert` |
| payload | jsonb | no | `'{}'` | `{v:1, ...}` handler input <= 64 KB; bigger inputs go to S3 with a pointer |
| group_key | text | yes | | ordering key in Postgres mode (`issue:<id>`, `webhook:<id>`, channel id); jobs with equal `group_key` in one queue run serially (advisory lock `hash(group_key)` at claim) |
| priority | smallint | no | 5 | 1 high .. 9 low |
| state | text | no | `'queued'` | `queued`,`running`,`succeeded`,`failed`,`dead`,`canceled` |
| run_at | timestamptz | no | now() | |
| attempts | smallint | no | 0 | |
| max_attempts | smallint | no | 5 | default from `job_kinds`; 28.13.5 (G13): equals the SQS `maxReceiveCount` of the queue (5; a kind may lower it, never raise it) |
| backoff_s | int | no | 30 | exponential, capped 1 h |
| locked_by | text | yes | | worker id |
| locked_until | timestamptz | yes | | visibility timeout; reaper requeues expired |
| heartbeat_at | timestamptz | yes | | long jobs extend `locked_until` |
| idempotency_key | text | yes | | producer key |
| chain_id / chain_depth | uuid / smallint | yes | | loop guard propagation |
| request_id | text | yes | | log correlation |
| requested_by_id | uuid | yes | | user for `job.completed/failed` notices |
| result | jsonb | yes | | small result summary |
| last_error | text | yes | | |
| created_at | timestamptz | no | now() | |
| started_at / finished_at | timestamptz | yes | | |
| dispatched_at | timestamptz | yes | | F00: SQS mode only; set when the row has been published to its queue. The `tick-jobs` sweep (job `system.republish_jobs`, 28.13.1) republishes `state='queued' AND dispatched_at IS NULL AND created_at < now() - 30 s` |
Constraints: `unique (id)`; unique `(queue, coalesce(workspace_id, nil), idempotency_key) WHERE idempotency_key IS NOT NULL AND state IN ('queued','running')`. Indexes:
| Index | Serves |
|---|---|
| `(queue, priority, run_at, id) WHERE state = 'queued'` | claim: `SELECT id ... WHERE queue=$1 AND state='queued' AND run_at <= now() ORDER BY priority, run_at, id FOR UPDATE SKIP LOCKED LIMIT $n` then `UPDATE ... SET state='running', locked_by, locked_until=now()+vt` in one CTE |
| `(locked_until) WHERE state = 'running'` | reaper |
| `(workspace_id, kind, created_at desc)` | job history pages (import/export) |
| `(created_at) WHERE state = 'queued' AND dispatched_at IS NULL` | SQS-mode republish sweep (F00; SYS) |
RLS: `USING (workspace_id = current_setting('app.workspace_id')::uuid)`; claim runs as `draqen_system`. F00: `draqen_app` holds INSERT (and tenant-scoped SELECT for history pages) only; handlers enqueue inside the tenant transaction; claim, heartbeat, finish and the reaper run as `draqen_system`. Priority 2 on `jobs-bulk` serves the F06 "interactive" kinds (`fields.recompute`, `config.publish_continue`): no extra queue. Retention: succeeded rows deleted after 1 day, failed/dead after 14 days (policy `jobs`), batch DELETE hourly by job `system.purge_jobs` (28.13.1; events.md D-evt-9 keeps the `job.*` event history 1 year via `job.completed/failed`). Events (catalog 3.23): `job.started`, `job.progress` (ephemeral), `job.completed`, `job.failed`; a message reaching the DLQ / a `dead` row emits `system.dlq_message_received`. Atoms: `instance.health.read` (queue view); workspace admins see only import/export jobs through those APIs.

### 9.2 `outbox` (PART-D)
Purpose: transactional outbox and the durable event record for 7 days (D-evt-1, D-evt-9). Written in the business transaction; the relay publishes to queues (SQS, Cloud Tasks, or `jobs` rows) and sets `relayed_at`. Shape per events.md "Requests to other domains".
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | event id (UUIDv7); PK part 1 |
| created_at | timestamptz | no | now() | PK part 2, daily partition key. For timer events (IK `T`) it is the due timestamp so a tick that fires twice lands in the same partition |
| workspace_id | uuid | yes | | null only for `instance_*` events |
| sync_id | bigint | yes | | value returned by `next_sync_id()` in this transaction (9.5); null only for instance events. **No sequence, no identity column in this table** |
| seq | int | no | | 0,1,2... order of events inside the transaction |
| type | text | no | | `<entity>.<verb>` exactly as in the catalogue |
| entity_type / entity_id | text / uuid | no | | |
| ordering_key | text | no | | `issue:<id>`, `team:<id>`, `user:<id>`, `job:<id>`, `workspace:<id>` per the catalogue `OS` code; SQS FIFO group id (audit/SIEM) or `jobs.group_key` |
| topics | text[] | no | | queue names from the generated route table (events.md 5.1); may be empty (event only stored) |
| envelope | jsonb | no | | full envelope (events.md section 2) <= 200 KB |
| payload_ref | text | yes | | S3 key when the payload spilled |
| idempotency_key | text | no | | max 200 chars |
| relayed_at | timestamptz | yes | | |
| attempts | smallint | no | 0 | relay attempts |
| next_attempt_at | timestamptz | yes | | relay back-off |
PK `(id, created_at)`. `unique (workspace_id, idempotency_key, created_at)` is the strongest the partitioning allows (a unique constraint cannot span partitions); cross-day duplicates are prevented by the producers: IK `V`/`A`/`N` embed `version`/`sync_id`, IK `X` is also claimed in `idempotency_keys` (scope `ext:<source>`, 24 h) before the transaction, IK `T` uses the due time as `created_at` (D-auto-16). Indexes: `(workspace_id, sync_id, seq, created_at) WHERE relayed_at IS NULL` (relay: `... ORDER BY workspace_id, sync_id, seq FOR UPDATE SKIP LOCKED LIMIT 100`; also the `tick-outbox` sweeper `created_at < now() - 5 s`); `(workspace_id, entity_type, entity_id, sync_id)` (replay/debug, local per partition). Ordering guarantee: per `ordering_key` via `(sync_id, seq)` plus FIFO group where the consumer needs it (events.md D-evt-6); everything else is at-least-once, unordered. Retention: **daily partitions dropped 7 days after the last row was relayed** (D-evt-9; D-auto-10); a partition that still holds unrelayed rows is never dropped and raises `system.outbox_lag_alert` (an unrelayed row older than 10 min). RLS-STD on SELECT for tenants (debug view); relay runs as `draqen_system`. Sizing: ~10 events per issue; 7 days bounded.

### 9.3 `outbox_relay_state` (SYS-ONLY)
| Column | Type | Null | Notes |
|---|---|---|---|
| relay_name | text PK | no | e.g. `sqs-events`, `inproc-events`, `analytics` |
| topics | text[] | no | |
| leader_id | text | yes | |
| lease_until | timestamptz | yes | single active relay per name (advisory-lock alternative in Postgres mode) |
| last_relayed_at | timestamptz | yes | |
| last_relayed_ref | jsonb | yes | `{workspace_id, sync_id, seq}` of the last relayed row (monitoring only; correctness comes from `relayed_at`) |
| lag_seconds | int | no | exported as metric; `system.outbox_lag_alert` above threshold |
| paused | boolean | no | ops switch |

### 9.4 `idempotency_keys`
Purpose: `Idempotency-Key` on POST/PATCH (24 h) and internal dedupe scopes (`inwh:<endpoint>`, `intg:<integration>`, `import:<job>`, `ext:<source>` for email Message-ID / git delivery ids claimed before a producer transaction).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| credential_ref | text | no | | **D-01 (batch 15):** who sent the request: `apikey:<id>`, `oauth:<grant_id>`, `session:<id>` (first-party session), or `system` for internal scopes (`inwh:`, `intg:`, `import:`, `ext:`). Part of the key scope: the same `Idempotency-Key` from two credentials never collides and one credential never reads another's stored response |
| scope | text | no | | `http:<METHOD> <route template>`, `inwh:<id>`, ... (OAuth request state no longer lives here: table `oauth_auth_requests`) |
| key | text | no | | client key, 1..255 chars |
| request_hash | bytea | no | | R2-X3: sha256 over method, route template, path parameters and the RFC 8785 JCS form of the JSON body; headers excluded; absent and `null` differ (fallback if JCS does not fit rich text: raw bytes after the size cap; UNVERIFIED); same key + different hash -> `409 idempotency_key_reuse` |
| actor_id | uuid | yes | | |
| state | text | no | `'in_progress'` | `in_progress`,`completed` |
| response_status | smallint | yes | | |
| resource_ref | uuid | yes | | R2-X3: id of the resource the request created or changed; an issue-family replay stores this instead of a body and **re-reads** the resource under the caller's predicate |
| last_sync_id | bigint | yes | | R2-X3: replayed in the `Draqen-Sync-Id` header and the wrapper |
| change_group_id | uuid | yes | | R2-X3 |
| etag | text | yes | | R2-X3 |
| chunk_results | jsonb | yes | | R2-X3: batch only, the slim result of each committed chunk of 50 (`[{chunk, status, results}]`), so a retry replays committed chunks and runs the rest |
| response_body | jsonb | yes | | R2-X3: only for non-issue resources; <= 64 KB else stored as hash only and replay returns 409 `replay_unavailable` |
| response_headers | jsonb | yes | | |
| response_withheld | boolean | no | false | **D-01:** true when the operation is `x-reveal-once` (webhook secret, API key, client secret, rotate): the response body is **never stored** (`response_body` stays null); a replay answers `409 replay_unavailable` |
| created_at | timestamptz | no | now() | |
| expires_at | timestamptz | no | `now() + interval '24 hours'` | |
PK `(workspace_id, credential_ref, scope, key)`; index `(expires_at)` (purge every 10 min). Claim: `INSERT ... ON CONFLICT DO NOTHING`; concurrent duplicate sees `in_progress` -> `409 request_in_progress` + `Retry-After`. RLS-STD. No events.

### 9.5 `workspace_sync` (R7)
Purpose: the only source of `sync_id` (events.md 1.4, D-evt-2 default (a)). Owner 06; 02 (`issue_events.sync_id`), the outbox and `change_log` consume it. **There is no global sequence anywhere** (`sync_id_seq` requested in earlier 02 text is rejected, see Resolved requests).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid PK | no | | FK `workspaces(id)` (01) |
| last_sync_id | bigint | no | 0 | highest `sync_id` committed; returned to clients as `last_sync_id` |
| updated_at | timestamptz | no | now() | |
Allocation, inside the business transaction, once per transaction:
```sql
-- function next_sync_id(ws uuid, n int default 1) returns bigint (the LAST id of the reserved range)
INSERT INTO workspace_sync (workspace_id, last_sync_id) VALUES ($1, $2)
ON CONFLICT (workspace_id) DO UPDATE SET last_sync_id = workspace_sync.last_sync_id + $2, updated_at = now()
RETURNING last_sync_id;
```
The row lock is held until commit, so `sync_id` order equals commit order, a reader that has seen `N` has seen every change `<= N`, and a rolled-back transaction leaves no gap (the increment rolls back with it). All events of one transaction share the `sync_id` and are ordered by `seq`. Bulk paths (importer private path, batch update of 250) call `next_sync_id(ws, 1)` once **per chunk**; the chunk's `change_log` rows share it. Row created lazily on first use (also created by the 01 workspace bootstrap). **Decision (Nov 19, spike S8 R2/H11, events.md 1.4):** the counter row stays (a sequence is not commit-ordered and a delta read could miss a change); measured at 200 tx/s on one workspace: counter row tx p50/p95/p99 = 2.6/18/263 ms, sequence 2.3/5.6/14 ms. Rules: allocate as the last statement before the history, `outbox` and `change_log` inserts; one id per bulk chunk; **no advisory lock** and no network call between allocation and commit; `fillfactor 50` on `workspace_sync` (one tiny hot row per workspace, HOT updates, `autovacuum_vacuum_scale_factor 0` with `autovacuum_vacuum_threshold 200`); metric `SyncAllocMs` and alarm (p99 > 100 ms for 15 min, or more than 100 allocations/s on one workspace). **Hotspot escape hatch:** above that threshold switch the workspace to D-evt-2 option (b), a sequence plus a visibility horizon (`pg_snapshot_xmin(pg_current_snapshot())` taken with each delta read; ids at or above the oldest in-flight transaction are not served), behind the same `last_sync_id` contract; the switch is a per-workspace instance setting `sync.alloc_mode` (`counter` default, `sequence_horizon`), not built before it is needed. RLS-STD; written only through `next_sync_id()` (SECURITY DEFINER, `draqen_app` has no direct UPDATE). Instance-level events have `sync_id = null`. No events.

### 9.6 `change_log` (PART-M)
Purpose: compact invalidation record: one row per (changed entity, transaction); read by realtime/SSE, `GET /v1/events/poll?since=`, `GET /v1/sync?since=` (events.md 1.4, 4.4). No entity data.
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| sync_id | bigint | no | from `next_sync_id()` |
| seq | int | no | position of the row inside the transaction |
| entity_type | text | no | public `type` of the SSE message (`Issue`, `Comment`, `Notification`, `Config`, `Authz`, ...) per events.md 4.4, plus `view_user_state` (F08, audience self) |
| entity_id | uuid | no | |
| action | text | no | check in (`create`,`update`,`remove`,`revoke`) |
| scope | jsonb | no | `{team_id?, project_id?, issue_id?, customer_id?, user_id?, prev_team_id?, prev_security_level_id?, prev_customer_ids?}` (the `prev_*` keys are set by the emitting module on visibility-changing updates and feed `revoke` tombstones for users who lost access, F17-R4) envelope `scope` |
| audience | jsonb | no | envelope `audience` (`internal`, `customer_ids`, `contact_ids`, `shared_user_ids`, `public`) |
| security_level_id | uuid | yes | F17-R5: copy of the subject issue's `security_level_id` (null if none); lets `Coarse` skip restricted rows for non-members cheaply; the exact check stays in hydration; no extra index |
| channels | text[] | no | SSE channels (`ws`,`issue:<id>`,`queue:<team>`,`inbox`,`user`,`job:<id>`,`sys`) |
| created_at | timestamptz | no | now(); partition key |
PK `(workspace_id, sync_id, seq, created_at)`. Index `(workspace_id, sync_id, seq)` (poll/tail: `WHERE sync_id > $1 ORDER BY sync_id, seq`, keyset); `(workspace_id, entity_type, entity_id, sync_id desc)` (coalescing, debug). Retention: 30 days (D-evt-9): daily batch DELETE `created_at < now() - 30 d` and monthly partitions dropped once older than 60 days; a client whose `since` predates the window gets `410 sync_expired`. Logical refs only. RLS-STD plus audience filtering in the stream function (customers see only rows whose audience matches). No events.

### 9.7 `consumer_inbox` (PART-D)
Purpose: generic idempotency for consumers that have no natural unique key (`analytics`, `index`, `siem`, `cache-invalidator`); consumers with natural keys (events.md 1.5: `webhook_deliveries`, `notifications`, `rule_runs`, ...) do not use it.
| Column | Type | Null | Notes |
|---|---|---|---|
| consumer | text | no | consumer name |
| event_id | uuid | no | `outbox.id` |
| workspace_id | uuid | yes | |
| processed_at | timestamptz | no | now(); partition key |
PK `(consumer, event_id, processed_at)`; claim `INSERT ... ON CONFLICT DO NOTHING RETURNING` against the current and previous day's partition (redelivery beyond 2 days is treated as new; consumers are idempotent anyway, this is an optimisation). Retention: partitions dropped after 3 days. RLS: SYS-ONLY (consumers run as `draqen_system`, then re-enter tenant context). No events.

### 9.8 `job_kinds` (INST-RO)
Registry of job handler kinds (R18). Seed = section 24.2 plus 28.13 (jobs-and-schedulers gap resolution, Nov 18).
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text PK | no | `<module>.<action>`, e.g. `issues.purge_trash` |
| queue | text | no | default queue (one of the catalog queue names) |
| owner_domain | text | no | `01`..`06` (platform kinds are `06`) |
| cadence | text | yes | null = on demand/event-driven; else `1m`,`5m`,`10m`,`15m`,`hourly`,`daily`,`nightly`,`weekly`,`monthly` (28.13.3 widens the earlier enum by `10m`; 2 min, 60 s and 30 s values are normalised to `5m`, `1m`, `1m`) |
| schedule_slot | text | yes | 28.13.3: for `hourly` the minute offset (`:23`), for `daily`/`nightly`/`weekly` the UTC time `HH:MM` (class I) or `local+hash` (class W); null for event-driven |
| schedule_class | text | yes | `T` named tick (claims due rows itself), `I` instance-wide row in `job_schedules`, `W` per-workspace rows in `job_schedules` (local hour), null = not scheduled |
| run_mode | text | no | `queued` (default; goes through the queue) or `inline` (runs inside the `scheduler` Lambda, <= 5 s, class I/T cadence `1m`/`10m` only) |
| max_attempts | smallint | no | default 5 (G13); never above the queue `maxReceiveCount` |
| timeout_s | int | no | visibility timeout |
| supports_dry_run | boolean | no | default false; true for every purge kind (the Jobs page forces a dry run first, 28.13.6) |
| retention_key | text | yes | for purge kinds: the `retention_targets` key it enforces (28.13.2) |
| enabled | boolean | no | default true; mirrored by `instance_config` `jobs.kind.<key>.enabled` (cached 30 s) |
| event_kind | text | yes | value of `job.started.job.kind` in events.md 3.23 when the job is user-visible (`status_replace`, `field_convert`, `field_backfill`, `sla_recalc`, `visibility_recompute`, `search_reindex`, `embedding_backfill`, `cycle_rollover`, `bulk_batch`, `translation_batch`, `blueprint_apply`, `release_move`, `customer_merge`, `team_archive`, `label_delete`, `report_render`, plus the later additions listed in the addenda); null = silent maintenance (no `job.*` events) |
| description | text | no | |

### 9.8a `job_schedules` (SYS-ONLY, 28.13.4)
Due table of the cadence dispatcher: one row per scheduled kind (class I) and per (kind, workspace) for class W. It replaces one EventBridge schedule per kind.
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text | no | job kind or tick name (`tick-sla` rows exist so the Jobs page shows heartbeat and lag) |
| workspace_id | uuid | yes | null = instance-wide; PK `(key, coalesce(workspace_id, nil))` |
| next_run_at | timestamptz | no | due time; computed in UTC for class I and in the workspace timezone for class W (`daily_hour` setting, default 02, plus `hash(workspace_id, key) mod 50` minutes) |
| last_run_at, last_success_at | timestamptz | yes | |
| last_status | text | yes | `ok`,`failed`,`skipped`,`coalesced` |
| last_duration_ms | int | yes | |
| last_error | text | yes | <= 500 chars |
| consecutive_failures | smallint | no | 0; reset on success; read by `system.health` (28.13.7) |
| last_job_id | uuid | yes | the `jobs` row of the last queued run |
| enabled | boolean | no | true; mirror of `instance_config` `jobs.tick.<key>.enabled` / `jobs.kind.<key>.enabled` |
Index `(next_run_at) WHERE enabled`. RLS: SYS-ONLY (`draqen_system`). Size: about 85 rows at 1 workspace, about 1 300 at 50 workspaces. Retention: rows of a purged workspace are deleted by `identity.purge_workspace`; no history is kept (run history is the `jobs` table and `purge_runs`).

### 9.9 `daily_job_runs`
Idempotency marker for `tick-daily` (events.md 6): `(job text, day date, workspace_id uuid null)` key `(job, day, workspace)` where an instance sweep stores the nil uuid in `workspace_id` (see the Columns block), `ran_at timestamptz`. Written in the same transaction as the job's effect; hourly tick acts only for workspaces whose local hour matches. Retention 60 days, purged by job `system.purge_job_markers` (28.13.2, new retention key `daily_job_runs`). RLS-STD (nil workspace = instance sweep, `draqen_system` only). 28.13.4: `system.dispatch_due` replaces the hourly local-hour driver (`system.daily` stays as its hourly catch-up sweep); `daily_job_runs` remains the idempotency marker.


**Columns of `daily_job_runs`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | '00000000-0000-0000-0000-000000000000' | PK (part 3); NIL = instance sweep (`draqen_system` only). Defect fix: the prose PK `(job, day, coalesce(workspace_id, nil))` is not expressible, so the nil uuid is stored instead of NULL |
| job | text | no |  | PK (part 1) |
| day | date | no |  | PK (part 2) |
| ran_at | timestamptz | no | now() | written in the same transaction as the job effect |

PK `(job, day, workspace_id)`.
No FK (by design): idempotency marker (60 d retention, key `daily_job_runs`); NIL workspace is the instance sweep.
RLS: tenant policy `workspace_id = app.workspace_id`; NIL-workspace rows are visible to `draqen_system` only.

## 10. Import

### 10.1 `import_jobs`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | |
| source | text | no | | check in (`linear`,`jira_cloud`,`jira_file`,`jira_server_rest`,`github_issues`,`csv`) (`jira_server_rest` = Jira Server/Data Center through the direct REST adapter, D-F21-3 Nov 17; `jira_file` = the export file path) |
| status | text | no | `'draft'` | `draft`,`connecting`,`scoping`,`mapping`,`dry_run_running`,`dry_run_done`,`queued`,`running`,`paused`,`completed`,`completed_with_errors`,`failed`,`canceled`,`rolling_back`,`rolled_back` |
| is_dry_run | boolean | no | false | dry run is a separate job linked via `dry_run_of_id`; default off |
| dry_run_of_id | uuid | yes | | |
| is_incremental | boolean | no | false | only entities changed since `previous_job_id` (via `external_refs`) |
| previous_job_id | uuid | yes | | |
| path | text | no | `'private_fast'` | `private_fast` (bulk path, one `sync_id` per 250-item chunk) or `public_api` (events.md `import_job.created.path`) |
| bypass_gates | boolean | no | false | true only on `private_fast`; audited; requires `import.bypass_gates`; emits `gate.bypassed` |
| include_attachments | boolean | no | true | |
| apply_migrated_label | boolean | no | true | |
| integration_id | uuid | yes | | credentials (`linear`/`jira_*`/`github`) |
| source_file_id | uuid | yes | | -> `files` for Jira export/CSV |
| preset_id | uuid | yes | | -> `import_mapping_presets` |
| scope | jsonb | no | | schema 10.1.1 |
| mapping | jsonb | no | | schema 10.1.1 |
| options | jsonb | no | `'{}'` | `{v:1, open_only, include_archived, since, rate_limit_rps, suppress:[...], import_status_history (bool, true), on_existing (`skip`\|`update_unedited`\|`overwrite`, default `update_unedited`), gate_policy (`allow_with_warning`\|`downgrade_status`\|`skip`, default `allow_with_warning`), alias_source_keys (bool, true), include_comments (true), include_worklogs (true), preserve_numbers (false), accept_name_matches (false), customer_domains[], truncate_description_at (int, 200000), max_file_bytes (int, plan cap), reconcile_deleted (false)}` (F21-R4 keys, validated in service); `suppress` is the envelope `suppress` list stamped on every event of the job; default on `private_fast` = `["notifications","rules","sla","webhooks"]` (D-evt-5), empty on `public_api` |
| progress | jsonb | no | `'{}'` | `{v:1, by_entity:{issues:{total,done,failed,skipped}, ...}, throughput_per_s}` |
| stats | jsonb | no | `'{}'` | final counters, warnings count |
| checkpoint | jsonb | yes | | resume cursors per entity |
| report_file_id | uuid | yes | | dry-run / final report file |
| job_id | uuid | yes | | current `jobs` row |
| started_by_id | uuid | no | | |
| started_at / finished_at / paused_at | timestamptz | yes | | |
| rollback_requested_by_id | uuid | yes | | |
| rolled_back_at | timestamptz | yes | | |
| source_info | jsonb | no | `'{}'` | F21-R3: `{v:1, instance_url, cloud_id, account, edition, scopes[]}` (reporting without parsing `stats`) |
| high_watermark | timestamptz | yes | | F21-R3: max source `updated_at` seen; start point of the next incremental job |
| cli_origin | boolean | no | false | F21-R3: created by `dq import` (public-API path only) |
| submitted_via | text | no | `'api'` | **D-10 (batch 15):** `api` (HTTP, any client including `dq import`) or `ops` (the separate `draqen-ops` binary, which runs the private path against the database under an import grant); CHECK in (`api`,`ops`); `ops` rows are audited with the operator id |
| error | text | yes | | |
| version | int | no | 1 | |
Checks: `check (bypass_gates = false OR path = 'private_fast')`; `check (is_dry_run = false OR status NOT IN ('rolling_back','rolled_back'))`. Indexes: `(workspace_id, created_at desc, id desc)` (job history); `(workspace_id, status) WHERE status IN ('queued','running','paused','rolling_back')`; `(workspace_id, source, finished_at desc)` (re-run lookup for incremental). RLS-STD. Retention: logs/errors 180 d after finish; rollback records kept until job deleted or 365 d. Events (catalog 3.20): `import_job.created` (AU; payload `path`, `dry_run`; the audit row carries `bypass_gates` and `gate.bypassed` is emitted when set), `import_job.started`, `import_job.progress` (ephemeral, SSE `job` channel), `import_job.paused`, `import_job.resumed`, `import_job.dry_run_completed`, `import_job.completed`, `import_job.failed`, `import_job.canceled`, `import_job.rollback_started`, `import_job.rollback_completed`. Items written by the job are ordinary entity events with `origin.type='import'`, `origin.ref_id = import_jobs.id`. Atoms: `import.create`, `import.read`, `import.rollback`, `import.bypass_gates`. Entitlement `import` (all plans). Catalog `source` enum maps `jira_cloud`/`jira_file` -> `jira`.

#### 10.1.1 `scope` and `mapping` (`v:1`)
```json
{ "scope": { "v": 1, "teams": [{ "source_key": "ENG", "draqen_team_id": "0194c0de-...a001" }],
             "date_range": { "from": "2024-01-01", "to": null }, "open_only": false, "include_archived": false },
  "mapping": { "v": 1,
    "users": { "match": "email", "unmapped": "placeholder", "overrides": { "jira:5b10": "0194c0de-...u123" } },
    "statuses": { "Backlog": { "status_id": "0194c0de-...s01" }, "Done": { "category_fallback": "completed" } },
    "priorities": { "Highest": 1, "High": 2, "Medium": 3, "Low": 4, "Lowest": 4 },
    "issue_types": { "Bug": { "issue_type_id": "..." }, "Story": { "create": true, "name": "Story", "level": 1 } },
    "labels": { "mode": "merge_by_name" },
    "custom_fields": { "customfield_10020": { "to": "custom:environment", "create": { "type": "select" } } },
    "components": { "mode": "create_missing" },
    "versions": { "mode": "create_missing" },
    "comments": { "default_visibility": "internal", "external_when": { "author_is_customer": true } } } }
```

### 10.2 `import_errors`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| import_job_id | uuid | no | composite FK ON DELETE CASCADE |
| phase | text | no | `dry_run`,`run`,`rollback` |
| severity | text | no | `warning`,`error` |
| entity_type | text | no | |
| source_ref | text | yes | external id/key/row number |
| code | text | no | `unmapped_user`,`unmapped_status`,`file_too_large`,`gate_conflict`,`rate_limited`,`validation_failed`,... |
| message | text | no | |
| details | jsonb | yes | <= 4 KB |
| status | text | no | default `open`; `retried`,`skipped`,`resolved` |
| retry_count | smallint | no | 0 |
Indexes: `(import_job_id, status, created_at, id)` (error list + retry batch); `(import_job_id, code)` (grouped summary). RLS-STD. Retention with job. Events: none per row (aggregate in `import_job.*`).

### 10.3 `import_mapping_presets`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| name | text | no | unique per `(workspace_id, source, lower(name))` |
| source | text | no | same list as jobs |
| mapping | jsonb | no | same schema as 10.1.1 `mapping` |
| created_by_id | uuid | no | |
| last_used_at | timestamptz | yes | |
RLS-STD. Events: `import_mapping_preset.saved` (create/update), `import_mapping_preset.deleted` (addendum). Atoms: `import.create`.

### 10.4 `import_created_entities` (rollback records)
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id, import_job_id | uuid | no | |
| entity_type | text | no | `issue`,`comment`,`attachment`,`label`,`project`,`cycle`,`component`,`version`,`custom_field`,`customer`,`user_placeholder` |
| entity_id | uuid | no | |
| op | text | no | `created`,`updated`,`linked` (existing entity linked, never deleted by rollback) |
| source_ref | text | no | |
| version_at_import | int | yes | entity `version` after import; rollback blocked when current version differs (user edited) unless forced |
| before | jsonb | yes | previous values for `updated` (incremental runs), <= 8 KB |
| created_at | timestamptz | no | |
PK `(import_job_id, entity_type, entity_id)`; index `(workspace_id, entity_type, entity_id)` (is this entity imported?); `(import_job_id, entity_type, op)` (F21-R5: rollback batching in dependency order). Size: ~3 rows per issue; 1M-issue import = 3M narrow rows, deleted 365 d after job. Rollback deletes in reverse dependency order in `jobs` chunks, writes `audit_log`. RLS-STD.

### 10.5 `import_placeholder_users`
Purpose: people who exist in the source but not in Draqen. A real `users` row (status `placeholder`, no login, no seat) is created in domain 01; this table keeps the source identity and claim state.
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| import_job_id | uuid | no | first job that created it |
| source | text | no | |
| source_user_id | text | no | |
| email | citext | yes | claim by verified email match on first login |
| display_name | text | no | |
| user_id | uuid | no | -> `users(id)` placeholder user |
| claimed_by_id | uuid | yes | real user it merged into |
| claimed_at | timestamptz | yes | |
| merge_job_id | uuid | yes | `jobs` row of the reassign-all batch |
Unique `(workspace_id, source, source_user_id)`; index `(workspace_id, lower(email)) WHERE claimed_at IS NULL` (claim on login). Claim = reassign assignee/reporter/comment authorship to the real user in one audited job; placeholders are excluded from seat counts until claimed and active (decided). RLS-STD. Events: `member.placeholder_created`, `member.placeholder_claimed` (catalog 3.21, emitted by 01 membership service on this table's behalf; not seats, R9). Atoms: `import.create`; merging an emailless placeholder into a real user is `member.merge` (01 addendum, `POST /v1/members/{id}/merge`, runs the `import_placeholder_users` hook of section 26).

### 10.6 `import_bypass_grants`
Purpose (D-F21-15, Nov 20; F21 section 17): the audited, time-limited permission that lets one user run an import job with `bypass_gates=true`. There is no standing grant: `expires_at` is required. A grant is a row; teams it covers are in 10.7. Issued by a superadmin (instance support access, recorded as `granted_by_type='system'`) or a workspace admin holding `import.bypass_grant.manage`.
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | `workspace_id` is the company scope (RLS-STD) |
| granted_to | uuid | no | the grantee (user who may bypass); FK -> `users(id)`; must hold atom `import.bypass_gates` at use time |
| granted_by_id | uuid | yes | issuer user; null only when issued by instance superadmin (`granted_by_type='system'`) |
| granted_by_type | text | no | `user`,`system`; check in (`user`,`system`) |
| scope_kind | text | no | `team` (default; teams listed in 10.7) or `import_job` (single job, `import_job_id` set); check in (`team`,`import_job`) |
| import_job_id | uuid | yes | composite FK `(workspace_id, import_job_id) -> import_jobs(workspace_id, id)`; required when `scope_kind='import_job'`, null otherwise |
| source | text | yes | optional narrowing to one import source (same list as `import_jobs.source`) |
| max_issues | int | yes | optional cap on issues written under the grant (1..10,000,000); null = no cap |
| reason | text | no | 1..500 chars, required |
| expires_at | timestamptz | no | NOT NULL, explicit; check `expires_at > created_at` and `expires_at <= created_at + interval '168 hours'` (hard ceiling); the service also enforces `import.bypass_grant.max_hours` (default 72) |
| revoked_at | timestamptz | yes | set by `DELETE /v1/import-bypass-grants/{id}`; revoked grants are never reactivated |
| revoked_by_id | uuid | yes | user who revoked |
| first_used_at | timestamptz | yes | first gate bypassed under the grant |
| last_used_at | timestamptz | yes | latest gate bypassed |
| gates_bypassed_count | bigint | no | default 0; running total of per-gate, per-team, per-chunk bypass records (`gate.bypass_recorded`); updated by the importer once per chunk |
| issues_bypassed_count | bigint | no | default 0; issues written while the grant was in effect (compared with `max_issues`) |
| expired_notified_at | timestamptz | yes | set when `import_bypass_grant.expired` was emitted (once) |
| expiry_warned_at | timestamptz | yes | set when the 24 h warning notice was sent (once) |
| created_by_type / created_by_id | ACTOR | no / yes | creator actor (S9 vocabulary) |
| version | int | no | default 1 |
Constraints: `check (scope_kind = 'import_job') = (import_job_id IS NOT NULL)`; `check (reason <> '' and char_length(reason) <= 500)`; `check (granted_by_type = 'system' OR granted_by_id IS NOT NULL)`; `check (gates_bypassed_count >= 0 and issues_bypassed_count >= 0)`; `check (revoked_at IS NULL OR revoked_at >= created_at)`; FKs `granted_to`, `granted_by_id`, `revoked_by_id` -> `users(id)` (cross-domain, 01); composite FK `(workspace_id, import_job_id) -> import_jobs(workspace_id, id)`. Indexes: `(workspace_id, granted_to, expires_at) WHERE revoked_at IS NULL` (active-grant check at job start and before each chunk); `(workspace_id, created_at desc, id desc)` (grant list, keyset); `(expires_at) WHERE revoked_at IS NULL AND expired_notified_at IS NULL` (expiry sweep and 24 h warning, run as `draqen_system` by the F21 expiry tick; a new `job_kinds` row is not needed because the tick only scans this index); `(workspace_id, import_job_id) WHERE import_job_id IS NOT NULL`. RLS-STD. Retention: kept 365 d after `expires_at`/`revoked_at` for audit (the `audit_log` row is the long-term record). Audit level `security`. Events: `import_bypass_grant.issued`, `import_bypass_grant.revoked`, `import_bypass_grant.expired`, and per gate `gate.bypass_recorded` (catalog addendum F21-events). Atoms: `import.bypass_grant.manage` (issue, revoke), `import.read` (list), `import.bypass_gates` (grantee). Setting: `import.bypass_grant.max_hours` (03, 3.29).

### 10.7 `import_bypass_grant_teams`
Purpose: the teams a `scope_kind='team'` grant covers; a job needs a grant covering every target team (F21 section 17).
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| grant_id | uuid | no | composite FK `(workspace_id, grant_id) -> import_bypass_grants(workspace_id, id)` ON DELETE CASCADE |
| team_id | uuid | no | composite FK `(workspace_id, team_id) -> teams(workspace_id, id)` ON DELETE CASCADE |
| created_at | timestamptz | no | now() |
PK `(grant_id, team_id)`; index `(workspace_id, team_id)` (which grants cover this team). Check by service: at least one row for `scope_kind='team'`, none for `import_job`. RLS-STD. No events (carried in `import_bypass_grant.issued.team_ids`).

## 11. Sync connectors and export

### 11.1 `sync_connectors`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | |
| system | text | no | | `linear`,`jira_cloud`,`jira_server`; extensible catalogue (no DB CHECK, validated against the adapter registry): `salesforce` and `hubspot` ship at launch (D-F14-5, Nov 17: native CRM connectors behind the `Upserter` interface); `generic_crm` stays reserved (F14-R5) |
| entity_scope | text | no | `'issues'` | check in (`issues`,`customers`) (F14-R5); `customers` connectors map to 05 customers through `external_refs` kinds `customer`/`customer_contact` (02 R20) |
| integration_id | uuid | no | | credentials (`integrations`) |
| direction | text | no | | `in`,`out`,`two_way` (connector default; per field set may be narrower) |
| status | text | no | `'draft'` | `draft`,`active`,`paused`,`error`,`disabled`,`unlinking` |
| conflict_policy | text | no | `'last_writer_wins'` | `last_writer_wins`,`source_wins`,`draqen_wins`,`manual` |
| origin_tag | text | no | | stamped on every write for loop prevention; unique per connector (`sync:<system>:<short id>`) |
| config | jsonb | no | | schema 11.1.1 |
| cursor | jsonb | no | `'{}'` | `{v:1, updated_after, page_cursor, last_webhook_id}` |
| poll_interval_s | int | no | 300 | check >= 60 |
| next_poll_at | timestamptz | yes | | |
| last_event_at / last_success_at / last_error_at | timestamptz | yes | | |
| lag_s | int | yes | | health: now - newest unsynced external change |
| error_count_24h | int | no | 0 | |
| mapping_drift | jsonb | no | `'[]'` | `[{kind:"status_deleted", side:"external", ref:"..."}]` warnings |
| initial_import_job_id | uuid | yes | | first one-way import |
| paused_at / paused_by_id | timestamptz / uuid | yes | | |
| version | int | no | 1 | |
| ACTOR created_by_id | | | | |
Constraints: unique `(workspace_id, lower(name))`; unique `(workspace_id, origin_tag)`. Indexes: `(workspace_id, status)`; `(next_poll_at) WHERE status='active'` (poll sweep, SYS). RLS-STD. Events (catalog 3.20): `sync_connector.created`, `sync_connector.updated` (also activation), `sync_connector.paused`, `sync_connector.resumed`, `sync_connector.disabled` (payload `unlinked_count`; per-item `sync_item.unlinked`), `sync_connector.deleted`, `sync_connector.lag_alert`, `sync_connector.drift_detected` (timers on `lag_s`, `mapping_drift`). Atoms: `sync.connector.read`, `sync.connector.manage`, `sync.unlink`. Entitlement `sync_connectors`. Catalog `system` enum maps `jira_cloud`/`jira_server` -> `jira`; catalog conflict policies `last_writer`,`source`,`draqen`,`manual` map to `last_writer_wins`,`source_wins`,`draqen_wins`,`manual`; catalog field-set owner `source` = `external`.

#### 11.1.1 `config` (`v:1`), full example (Jira two-way for support team)
```json
{ "v": 1,
  "scope": { "teams": [ { "draqen_team_id": "0194c0de-0000-7000-8000-00000000a002", "external": { "project_key": "SUP", "board_id": 12 } } ],
             "issue_types": ["Bug", "Task", "Support Request"], "jql_extra": "labels != internal" },
  "inbound": { "webhooks": true, "polling_fallback": true, "attachments": true, "comments_visibility_default": "external" },
  "outbound": { "create": true, "update": true, "comment": true, "only_when_label": null },
  "mappings": {
    "status": { "To Do": "backlog_status_id", "In Progress": "started_status_id", "Done": "completed_status_id" },
    "priority": { "Highest": 1, "High": 2, "Medium": 3, "Low": 4 },
    "users": { "match": "email", "unmapped": "placeholder" },
    "issue_type": { "Bug": "bug_type_id", "Task": "task_type_id" }
  },
  "link_policy": { "apply_migrated_label": true, "unlink_removes_label": false },
  "limits": { "max_rps": 4, "batch_size": 50 }
}
```
(Status values are real ids in stored JSON.)
F21-R6 additive keys in `config` (still `v:1`): `hold` (reserved, null at launch, D-F21-6) and `loop: {v:1, echo_window_s:120}` (loop prevention, F21 RULE-35).

### 11.2 `sync_field_sets`
Per field-set direction, owner side and conflict override.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| connector_id | uuid | no | | composite FK ON DELETE CASCADE |
| key | text | no | | `status`,`assignee`,`priority`,`title_description`,`comments`,`labels`,`custom:<field_key>` |
| fields | text[] | no | | Draqen field keys in the set |
| direction | text | no | | `in`,`out`,`two_way`,`off` |
| owner_side | text | no | `'none'` | `draqen`,`external`,`none` (none = use conflict policy) |
| conflict_policy | text | yes | | null = connector default |
| value_map | jsonb | yes | | per-set value translation (status/priority) `{v:1, ...}` |
| is_enabled | boolean | no | true | |
Unique `(connector_id, key)`. RLS-STD. Rule: a field belongs to at most one enabled set per connector (partial unique via exclusion on `fields` overlap, enforced in service + test).

### 11.3 `sync_errors`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| connector_id | uuid | no | |
| direction | text | no | `in`,`out` |
| entity_type | text | no | |
| entity_id | uuid | yes | Draqen entity |
| external_id | text | yes | |
| event_ref | text | yes | provider event id |
| code | text | no | `validation`,`auth`,`rate_limited`,`not_found`,`mapping_missing`,`conflict`,`gate_failed` |
| message | text | no | |
| payload | jsonb | yes | <= 16 KB |
| attempts | smallint | no | 0 |
| next_retry_at | timestamptz | yes | |
| status | text | no | `open`,`retrying`,`resolved`,`skipped`,`dead` |
Indexes `(connector_id, status, created_at desc)` (error queue); `(next_retry_at) WHERE status='retrying'`. Retention 90 d after resolution. RLS-STD. Events: `sync_error.queued` (write failed), `sync_error.retried`, `sync_error.skipped`. Atoms: `sync.connector.manage`.

### 11.4 `sync_conflicts`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| connector_id | uuid | no | |
| entity_type / entity_id | text / uuid | no | |
| external_id | text | no | |
| field_key | text | no | |
| draqen_value / external_value | jsonb | yes | |
| draqen_updated_at / external_updated_at | timestamptz | no | |
| policy_applied | text | no | |
| status | text | no | `pending_review`,`resolved_draqen`,`resolved_external`,`auto_resolved`,`dismissed` |
| resolved_by_id / resolved_at | uuid / timestamptz | yes | |
Index `(connector_id, status, created_at desc)`; `(workspace_id, entity_type, entity_id) WHERE status='pending_review'` (issue shows pending conflict). RLS-STD. Events: `sync_conflict.detected` (replaces `.created`), `sync_conflict.resolved`. Atom: `sync.conflict.resolve`.
### 11.4a `sync_log` (PART-M)
Catalog store `sync_log` (30 d) for `sync_event.received`, `sync_item.synced`, `sync_item.unlinked`, `sync_conflict.*`, `sync_error.queued` history; high volume, so it is not an outbox-only record.
| Column | Type | Null | Notes |
|---|---|---|---|
| id, created_at | uuid, timestamptz | no | PK `(id, created_at)` |
| workspace_id, connector_id | uuid | no | logical refs |
| kind | text | no | `event_received`,`item_synced`,`item_unlinked`,`conflict`,`error` |
| direction | text | yes | `in`,`out` |
| entity_type / entity_id | text / uuid | yes | |
| external_id | text | yes | |
| result | text | yes | `created`,`updated`,`noop`,`failed` |
| fields | text[] | yes | |
| delivery_id | text | yes | provider delivery/event id (IK `X` `sync:{connector_id}:{delivery_id}` claimed in `idempotency_keys` scope `ext:<system>`) |
| details | jsonb | yes | <= 2 KB |
Index `(workspace_id, connector_id, created_at desc)`; `(workspace_id, entity_type, entity_id, created_at desc)`. Retention 30 days (partition drop; retention key `sync_log`). RLS-STD.

Loop prevention: every write by the connector carries `origin_tag`; `issue_events.origin`/`external_refs.sync_origin_tag` (requests to 02) let the dispatcher skip echoes; conflict timestamps come from `external_refs.last_synced_at`.

### 11.5 `export_jobs`
_S1: every export (`export.build`) applies the exporter's visibility predicate including security levels (02); restricted rows the exporter cannot see are excluded and the file header notes `restricted_rows_excluded=N` only when `security.show_hidden_counts` is true._
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| kind | text | no | | `workspace`,`view`,`scheduled`,`linear_csv`,`jira_csv`,`documents` (F12-R8: documents subtree/workspace export, `catalogs/addenda/F12-events.md`) (events.md `export_job.requested.kind`) |
| format | text | no | | `json`,`csv`,`xlsx`,`zip` (compat formats are selected by `kind` `linear_csv`/`jira_csv`, format `csv`) |
| requested_by_id | uuid | no | | |
| team_id | uuid | yes | | scope for per-team permission (`export.view`) |
| source_view_id | uuid | yes | | -> saved_views (04) |
| filter | jsonb | yes | | filter AST, used when no view |
| options | jsonb | no | `'{}'` | `{v:1, columns:[...], include_attachments, redact_customer_data, include_internal_comments}`; `include_internal_comments` requires `issue.comment.internal.read` for the requester and is audited |
| schedule_id | uuid | yes | | |
| status | text | no | `'queued'` | `queued`,`running`,`succeeded`,`failed`,`expired`,`canceled` |
| s3_bucket / s3_key | text | yes | | file location (expiring presigned link generated per request, never stored) |
| size_bytes | bigint | yes | | check <= plan cap |
| sha256 | bytea | yes | | |
| row_count | bigint | yes | | |
| columns_hash | bytea | yes | | F21-R7: sha256 of the resolved column list (CSV reproducibility) |
| restricted_rows_excluded | int | yes | | F21-R7: count of rows left out by security levels (S1 header note) |
| compat | text | yes | | F21-R7: `linear`,`jira` for compatibility formats |
| progress | jsonb | no | `'{}'` | |
| job_id | uuid | yes | | |
| expires_at | timestamptz | yes | | default created + 7 d (policy `export_files`) |
| download_count | int | no | 0 | |
| error | text | yes | | |
| started_at / finished_at | timestamptz | yes | | |
Indexes: `(workspace_id, requested_by_id, created_at desc)` ("my exports"); `(workspace_id, kind, created_at desc)`; `(expires_at) WHERE status='succeeded'` (purge deletes S3 object then marks `expired`). RLS-STD + service: non-admins see only own. Events (catalog 3.20): `export_job.requested` (AU for `workspace`), `export_job.started`, `export_job.completed` (system_notice to requester), `export_job.failed`, `export_job.downloaded` (AU, IP hash only), `export_job.expired` (`tick-expiry`). Atoms: `export.view` (team-scoped), `export.workspace` (entitlement `export_full`), `export.compat`, `export.customer_data` (unredacted customer data; `redact_customer_data=false` requires it), `export.download` (own_only). Entitlement `export`.

### 11.6 `export_schedules`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | |
| owner_id | uuid | no | | |
| kind | text | no | `'view'` | `view` only: scheduled **dashboard reports** are owned by 04 (`dashboard_schedules`, `dashboard_schedule_runs`); `tick-reports` scans both tables (events.md 6) |
| source_view_id | uuid | yes | | -> `saved_views(workspace_id,id)` (04) |
| filter | jsonb | yes | | |
| format | text | no | | |
| options | jsonb | no | `'{}'` | as `export_jobs.options` |
| frequency | text | no | | `daily`,`weekly`,`monthly`,`cron` |
| cron | text | yes | | |
| timezone | text | no | `'UTC'` | |
| delivery | text | no | | `s3`,`email` |
| destination | jsonb | no | | `{v:1, s3:{bucket,prefix}} or {v:1, emails:[...]}`; every recipient must match `export_allowed_recipients` |
| is_enabled | boolean | no | true | |
| next_run_at | timestamptz | yes | | |
| last_run_at | timestamptz | yes | | |
| last_status | text | yes | | |
| consecutive_failures | int | no | 0 | disabled at 5 |
Index `(next_run_at) WHERE is_enabled` (SYS sweep); `(workspace_id, owner_id)`. RLS-STD. Events: `export_schedule.created`, `export_schedule.updated` (also enable/disable), `export_schedule.deleted`. Atom: `export.scheduled.manage` (entitlement `scheduled_reports`). Rule: the schedule runs with the **owner's** permissions at run time; if the owner loses `export.view` the schedule pauses.

### 11.7 `export_allowed_recipients`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| kind | text | no | `email`,`domain`,`s3_bucket` |
| value | text | no | stored lower-case |
| created_by_id | uuid | no | |
Unique `(workspace_id, kind, value)`. RLS-STD. Atom: `export.scheduled.manage` (no separate recipients atom in the catalogue). Events: `export_recipient.added`, `export_recipient.removed` (addendum; AU).

## 12. Audit

### 12.1 `audit_chain_heads`
Serialisation point of the per-workspace hash chain (D-auto-4).
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid PK | no | nil UUID `00000000-0000-0000-0000-000000000000` = instance-level events |
| last_seq | bigint | no | |
| last_hash | bytea | no | 32 bytes; genesis = sha256('draqen-audit-genesis' || workspace_id) |
| updated_at | timestamptz | no | |
Writer: in the audited transaction, `UPDATE audit_chain_heads SET last_seq = last_seq+1, last_hash = $row_hash ... RETURNING last_seq, <old last_hash>` (row lock serialises writers per workspace; audit writes are low-rate), then `INSERT audit_log`. RLS-STD (nil row only for `draqen_system`).

### 12.2 `audit_log` (PART-M)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK 1 |
| created_at | timestamptz | no | now() | PK 2 |
| workspace_id | uuid | no | | nil UUID for instance events |
| workspace_seq | bigint | no | | position in the chain |
| prev_hash | bytea | no | | previous row's `row_hash` |
| row_hash | bytea | no | | `sha256(prev_hash || canonical_json(id, created_at, workspace_id, workspace_seq, actor_*, action, target_*, outcome, ip, before, after, metadata))`, RFC 8785 canonical JSON |
| actor_type | text | no | | actor vocabulary + `anonymous` |
| actor_id | uuid | yes | | |
| actor_label | text | yes | | name/email snapshot (survives user deletion) |
| on_behalf_of_user_id | uuid | yes | | app user acting for a user; elevation/impersonation target |
| session_id | uuid | yes | | |
| elevation_id | uuid | yes | | logical ref to `elevations(id)` (01) when acting under elevation; no FK by design (partitioned append-only log) |
| action | text | no | | the catalogue **event type** that caused the row (every event marked `AU` writes one in its transaction), e.g. `role.published`, `webhook.internal_access_changed`, `export_job.downloaded`, `auth.sign_in_failed` |
| level | text | no | `'log'` | `log`,`security` = permissions catalogue audit levels (1.8); `security`: security events, exports, internal webhook, elevation, impersonation, view-as, denied attempts (`outcome='denied'`) |
| category | text | no | | `config`,`security`,`access`,`data`,`integration`,`billing` |
| target_type | text | yes | | |
| target_id | uuid | yes | | |
| target_label | text | yes | | |
| outcome | text | no | `'success'` | `success`,`denied`,`failure` |
| ip | inet | yes | | |
| user_agent | text | yes | | truncated 256 |
| request_id | text | yes | | |
| before | jsonb | yes | | redacted (secrets removed by a redaction allow-list), <= 16 KB |
| after | jsonb | yes | | |
| metadata | jsonb | no | `'{}'` | `{v:1, via, reason, import_job_id, ...}` |
PK `(id, created_at)`. Indexes (local):
| Index | Serves |
|---|---|
| `(workspace_id, created_at desc, id desc)` | audit list default order |
| `(workspace_id, actor_id, created_at desc)` | filter by actor |
| `(workspace_id, action, created_at desc)` | filter by action |
| `(workspace_id, target_type, target_id, created_at desc)` | "audit trail" link on any entity |
| `(workspace_id, level, created_at desc) WHERE level='security'` | security view, access-review report |
| `(workspace_id, workspace_seq)` | verify scan + SIEM cursor |
| `gin (to_tsvector('simple', action || ' ' || coalesce(actor_label,'') || ' ' || coalesce(target_label,'')))` | audit search box |
| `(workspace_id, ip, created_at desc)` | filter by IP |
| `(workspace_id, ((metadata->>'level_id')::uuid), created_at desc) WHERE metadata ? 'level_id'` | F22-R1: restricted-row filtering (no `security_level_id` column on `audit_log`; the writer sets `metadata.restricted=true` and `metadata.level_id` when the target is a leveled issue) |
Immutability: `REVOKE UPDATE, DELETE, TRUNCATE` from every role; `BEFORE UPDATE OR DELETE` trigger raises; the only exception is role `draqen_retention`, which may delete a workspace's oldest prefix (`workspace_seq <=` an `audit_anchors.seq_to` with `status='written'`) and drop emptied partitions (14.3). Verification of a purged chain starts from the anchor root of `seq_from - 1`. RLS: tenants `SELECT` own `workspace_id` only (needs `audit.read`); `INSERT` allowed to `draqen_app` through the `audit.write()` function (SECURITY DEFINER) which owns the chain update. Retention: per plan (Plus 1 year, Enterprise configurable up to 7 years; Free/Pro none = nothing offered) via partition drop; policy `audit_log`. Events: none for the row itself (the log is the record); `audit.exported` (CSV export) and `audit.verified` are emitted. Atoms: `audit.read`, `audit.entity.read`, `audit.export`, `audit.verify`, `audit.siem.manage`, `instance.audit.read` (cross-workspace). Entitlement `audit_log` (`audit_siem` for sinks).
Example row:
```json
{
  "id": "0194c1a2-7f00-7a11-9c3e-5d2b8e4f1a01",
  "created_at": "2026-11-16T09:14:22.381Z",
  "workspace_id": "0194c0de-0000-7000-8000-000000000001",
  "workspace_seq": 48213,
  "prev_hash": "9f2c...e1",
  "row_hash": "41ab...7d",
  "actor_type": "user", "actor_id": "0194c0de-0000-7000-8000-0000000000a1", "actor_label": "Maria Lopez <maria@acme.com>",
  "on_behalf_of_user_id": null, "session_id": "0194c1a2-0000-7000-8000-0000000000b9", "elevation_id": null,
  "action": "webhook.internal_access_changed", "level": "security", "category": "integration",
  "target_type": "webhook", "target_id": "0194c1a1-0000-7000-8000-0000000000c4", "target_label": "Zapier export",
  "outcome": "success", "ip": "203.0.113.42", "user_agent": "Mozilla/5.0 ...", "request_id": "req_01HFZ...",
  "before": { "include_internal": false },
  "after":  { "include_internal": true, "enabled_by_id": "0194c0de-0000-7000-8000-0000000000a1" },
  "metadata": { "v": 1, "via": "ui", "reason": "Needs internal comments for CRM sync", "permission": "webhook.internal.enable" }
}
```

### 12.3 `audit_anchors`
Hourly anchor of each workspace chain (only when new rows exist), written to an S3 Object Lock bucket (compliance mode, default retention 1 year; on-prem: configurable sink, e.g. WORM share).
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid PK | no | |
| workspace_id | uuid | no | nil UUID allowed |
| anchored_at | timestamptz | no | |
| seq_from / seq_to | bigint | no | |
| root_hash | bytea | no | `row_hash` of `seq_to` (the chain head makes a Merkle tree unnecessary) |
| row_count | bigint | no | |
| s3_bucket / s3_key | text | no | `anchors/<workspace_id>/<yyyy>/<mm>/<dd>/<hh>.json` |
| s3_version_id | text | yes | |
| object_lock_until | timestamptz | yes | |
| status | text | no | `pending`,`written`,`failed` |
Unique `(workspace_id, seq_to)`; index `(workspace_id, anchored_at desc)`. Anchor object body: `{v:1, workspace_id, seq_from, seq_to, root_hash, anchored_at, prev_anchor_hash}` (anchors chain to each other too). Anchors are never purged while chain rows they cover exist, and are kept for the Object Lock term. RLS-STD (read via `audit.verify`). Events: `audit_anchor.written`, `audit_anchor.failed` (addendum, ops alarm).

### 12.4 `audit_verifications`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| requested_by_id | uuid | no | |
| seq_from / seq_to | bigint | yes | null = whole retained chain |
| status | text | no | `running`,`ok`,`broken`,`failed` |
| rows_checked | bigint | no | |
| first_bad_seq | bigint | yes | |
| anchor_mismatch | boolean | no | local root differs from S3 anchor |
| finished_at | timestamptz | yes | |
| report | jsonb | no | `{v:1, anchors_checked, gaps:[...], notes}` |
Retention 2 years. RLS-STD. Events: `audit.verified` (outcome logged to `audit_log` itself). Atoms: `audit.verify`.

### 12.5 `audit_sinks` (Enterprise SIEM stream)
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| kind | text | no | | `s3`,`webhook`,`splunk_hec`,`syslog` |
| name | text | no | | |
| config | jsonb | no | | non-secret: `{v:1, bucket, prefix}` / `{v:1, url}` / `{v:1, host, port, tls, facility}` |
| config_enc, config_dek_wrapped, config_kek_id | | yes | | tokens (HEC token, webhook secret) envelope |
| min_level | text | no | `'log'` | `log` or `security` |
| categories | text[] | yes | | null = all |
| is_enabled | boolean | no | true | |
| cursor_seq | bigint | no | 0 | last delivered `workspace_seq` (at-least-once, ordered) |
| last_delivery_at / last_error_at | timestamptz | yes | | |
| consecutive_failures | int | no | 0 | |
| filter_restricted | text | no | `'drop'` | F22-R2: `drop`,`redact` (keep action and target id, null label/before/after),`include` (needs `audit.siem.manage`, shown with a warning); applies to rows with `metadata.restricted` |
S1: the stream carries `security.override_used`, `issue.security_level_changed`, `security_level.*`, `voucher.*`, `workspace_discount.changed`, `retention.cleanup_executed`, `retention.importance_changed` (bulk), `secret.rotated` and `webhook.restricted_access_changed` at level `security` (min_level `security` includes them). Index `(workspace_id, is_enabled)`. RLS-STD. Events: `audit_sink.created`, `audit_sink.updated`, `audit_sink.deleted`, `audit_sink.delivery_failed`. Atom: `audit.siem.manage`. Entitlement `audit_siem`. Rows are streamed to sinks via queue `events-audit-siem` (FIFO, group = workspace id) from the in-transaction audit rows.

## 13. Plans, entitlements, usage, rate limits

### 13.1 `plans` (INST-RO)
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text PK | no | `free`,`pro`,`plus`,`enterprise`,`internal` |
| name | text | no | |
| rank | smallint | no | ordering, upgrade prompts |
| is_public | boolean | no | `internal` false |
| description_i18n | jsonb | no | |

### 13.2 `feature_registry` (INST-RO)
| Column | Type | Null | Notes |
|---|---|---|---|
| key | text PK | no | canonical entitlement key: boolean features use the exact names of `catalogs/permissions.md` 1.7 (`rules`, `custom_roles`, `audit_log`, ...); limits and quotas are `<area>.<limit>` (`rules.runs_per_month`, `members.max`); aliases used by other domain files are in section 24.1 |
| kind | text | no | `boolean`,`limit` (number, null = unlimited),`enum`,`quota` (metered per month, backed by `usage_counters`) |
| unit | text | yes | `count`,`bytes`,`chars`,`tokens`,`days`,`rps` |
| category | text | no | |
| default_value | jsonb | no | used when a plan has no row (fail closed: `false`/`0`) |
| enforced_in | text[] | no | `api`,`ui`,`job` |
| licensable | boolean | no | appears in license files |
| aliases | text[] | no | other spellings accepted by `entitlements.Has()` (section 24.1) |
| owner_domain | text | no | domain that enforces the key (`01`..`06`) |
| lock_mode | text | no | F25-R: behaviour when a plan falls below the key (RULE-31): `write_block` (default; reads stay), `pause` (rules, schedules, sync), `degrade`, `hide`; seeds: `rules`/`sync_connectors`/`scheduled_reports` = `pause`, `kb_public`/`public_snapshot` = `hide`, all other keys `write_block` |
| description | text | no | |

### 13.3 `plan_entitlements` (INST-RO)
`(plan_key text, feature_key text, value jsonb)` PK `(plan_key, feature_key)`; FKs to `plans` / `feature_registry`. `value` is a JSON scalar: boolean, number (`null` = unlimited), string or string array (enum). The complete seed (one row per plan x key) is the **plan x entitlement matrix in section 25**, which also lists the values that differ from or are missing in `16-editions-and-plans.md` (values flagged `*` are proposals, D-auto-13). `feature_registry` additionally carries `aliases text[]` and `owner_domain text` (section 24.1); `feature_registry.kind` stays `boolean`,`limit`,`enum`,`quota`.


**Columns of `plan_entitlements`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| plan_key | text | no |  | PK (part 1); FK `plans(key)` |
| feature_key | text | no |  | PK (part 2); FK `feature_registry(key)` |
| value | jsonb | no |  | JSON scalar: boolean, number (`null` = unlimited), string or string array (enum) |

PK `(plan_key, feature_key)`.
FK:
- `(plan_key) -> plans(key)` ON DELETE CASCADE
- `(feature_key) -> feature_registry(key)` ON DELETE CASCADE
Indexes:
- `(feature_key)` : reverse lookup "which plans have this feature"
RLS: none (instance-level seed table, read-only to tenants). Seed = the plan x entitlement matrix in section 25.

### 13.4 `workspace_plans`
One current plan row per workspace (history via `plan.changed` events and audit).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid PK | no | | |
| plan_key | text | no | `'free'` | FK plans |
| source | text | no | `'manual'` | `manual`,`billing`,`license`,`trial`,`internal` |
| status | text | no | `'active'` | `active`,`trialing`,`past_due`,`grace`,`expired`,`canceled`; `grace`/`past_due` keep entitlements for `grace_days` (column below; default 14 hosted, 30 licensed) then fall back to `free` limits (data never deleted; over-limit rules pause with `plan_limit`) |
| seats | int | yes | | purchased seats; placeholder, stub and app users excluded |
| seat_policy | text | no | `'all_active_humans'` | check in (`all_active_humans`,`internal_only`,`weighted`); default from `instance_config` key `billing.seat_policy`; mirrored in 01's `seat_policy` setting (same value, 06 owns it) |
| seat_weights | jsonb | yes | | `{v:1, internal:1, customer:0.25, guest:0.25}` used only when `weighted` |
| billing_cycle | text | yes | | `month` or `year` (mirror of `subscriptions.interval`) |
| over_limit_since | timestamptz | yes | | set by plan fall-back to Free (Linear-style: nothing is deleted; creation of issues above `issues.max` is blocked; members stay, and become admins on Free) |
| valid_from / valid_until | timestamptz | no / yes | now() | |
| trial_ends_at | timestamptz | yes | | |
| cancel_effective_at | timestamptz | yes | | F25: mirror of `subscriptions.period_end` while `cancel_at_period_end` (no join on every page) |
| grace_days | int | yes | | F25: per-licence grace; null = instance default (`licence.grace_days` 30 licensed, 14 hosted) |
| license_id | uuid | yes | | -> licenses |
| billing_ref | text | yes | | external customer/subscription id |
| updated_by_id | uuid | yes | | |
| updated_at | timestamptz | no | now() | |
R8: this table is the **only** place a workspace's plan lives; `workspaces.plan` is removed by 01 (no denormalised copy; the 30-60 s entitlement cache is the read path). Created with the workspace by the bootstrap (`plan_key` from the host/billing or `free`; on-prem from the license). RLS: tenants `SELECT` own; writes only by `draqen_system`/instance admin. Events: `plan.changed` (AU; covers upgrade, downgrade, trial end, grace fall-back, license), `plan.expiring` (T-14d, addendum), `license.updated`, `entitlement.changed`. Atoms: `billing.read`, `billing.manage`, `plan.usage.read`, `instance.plan.assign`.

### 13.5 `workspace_entitlement_overrides`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| feature_key | text | no | FK registry |
| value | jsonb | no | same typing as plan value |
| reason | text | no | |
| audit_ack | boolean | no | admin acknowledged cost warning (raising limits above defaults) |
| expires_at | timestamptz | yes | |
| created_by_id | uuid | no | |
Unique `(workspace_id, feature_key)`. RLS-STD (select); writes via `rule.limit.raise` (for `rules.*` keys, shows cost notice) or `instance.plan.assign` (instance admin). Events: `plan_limit.override_set` (limit above default, `cost_notice_ack`), `entitlement.changed` (any set/remove); both AU, level `security`.
Resolution order (cached 30-60 s per instance, invalidated by `plan.changed`/override events): override (unexpired) > license payload override > `plan_entitlements` > `feature_registry.default_value`. Server checks via `entitlements.Has(ws, key)` / `Limit(ws, key)`; denial returns `402/403 entitlement_required` with `feature`.

### 13.5a `workspace_addons` (Nov 19, add-ons enabled per workspace by the instance superadmin)
Purpose: paid or granted add-ons that raise a plan-resolved boolean entitlement to true for ONE workspace (registry entries: `docs_collab` -> entitlement `docs.collab`, F12/F25 7.12; `strict_data_rules` -> entitlement `strict_data_rules`, section 32, added Nov 20). Independent of `workspace_plans` (rows survive plan changes). Owner: this domain; migration `db/migrations/billing/0005_workspace_addons.sql` (F25-U38).

```sql
CREATE TABLE workspace_addons (
  workspace_id  uuid        NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  addon_key     text        NOT NULL CHECK (addon_key IN ('docs_collab','strict_data_rules')),   -- registry grows by migration, not free text; `strict_data_rules` added Nov 20 (32.2)
  status        text        NOT NULL DEFAULT 'enabled' CHECK (status IN ('enabled','disabled','expired')),
  enabled_by_id    uuid        NOT NULL REFERENCES users(id),                   -- instance admin with instance.plan.assign
  enabled_at    timestamptz NOT NULL DEFAULT now(),
  billing_ref   text        NULL,                                            -- provider subscription item id (hosted) or invoice/PO ref (on-prem)
  expires_at    timestamptz NULL,                                            -- null = no end date
  disabled_by_id   uuid        NULL REFERENCES users(id),
  disabled_at   timestamptz NULL,
  reason        text        NOT NULL CHECK (char_length(reason) >= 10),
  version       int         NOT NULL DEFAULT 1,
  PRIMARY KEY (workspace_id, addon_key),
  CHECK ((status = 'disabled') = (disabled_at IS NOT NULL)),
  CHECK (expires_at IS NULL OR expires_at > enabled_at)
);
CREATE INDEX workspace_addons_expiry_idx ON workspace_addons (expires_at) WHERE status = 'enabled' AND expires_at IS NOT NULL;  -- hourly addons.expire sweep
CREATE INDEX workspace_addons_active_idx ON workspace_addons (addon_key) WHERE status = 'enabled';                             -- console "workspaces with add-on"
ALTER TABLE workspace_addons ENABLE ROW LEVEL SECURITY; ALTER TABLE workspace_addons FORCE ROW LEVEL SECURITY;
-- RLS exception (not RLS-STD): tenants read their own rows only; no tenant write policy at all.
CREATE POLICY addon_tenant_read ON workspace_addons FOR SELECT USING (workspace_id = current_setting('app.workspace_id')::uuid);
-- Writes come only from the instance plane: SECURITY DEFINER functions instance.set_addon(...) / instance.expire_addons() owned by draqen_system,
-- callable by role draqen_instance_admin; they set app.workspace_id per row and write the audit rows in the same transaction.
CREATE POLICY addon_instance_write ON workspace_addons FOR ALL TO draqen_system USING (true) WITH CHECK (true);
```
Rules: a row is **active** iff `status='enabled'` and (`expires_at IS NULL` or `expires_at > now()`); an active row is an upgrade-only layer in the resolver (13.5 order becomes override > license override > add-on > `plan_entitlements` > default); disabling or expiry never deletes the row (history; re-enable bumps `version` and resets `status`). `409 already_included` when the plan already grants the entitlement (Enterprise). Retention: rows kept for the life of the workspace (hard-deleted with it); lifecycle history lives in `instance_audit_log` and the workspace audit log (365 d minimum by the `audit` target).
Events (all `security` level, AU, instance-admin or system actor, catalogue addendum `catalogs/addenda/Z4-events.md`): `workspace.addon_enabled`, `workspace.addon_disabled`, `workspace.addon_expiring` (T-7 d, once), `workspace.addon_expired` (job `addons.expire`), `workspace.addon_requested` (workspace admin asks; no state change). Spelling note: the owner shorthand `workspace_addon.enabled|disabled|expired` means exactly these catalogue names (catalogue uses `<resource>.<past_tense>` with underscores in F25/F12; no alias events are created). Atoms: **no new atom**: `instance.plan.assign` writes (granted only to the instance superadmin role `instance_admin`, never role-grantable) and `instance.console.access` reads; workspace reads use `plan.usage.read`; requests use `workspace.settings.edit` or `billing.manage` (F25 RULE-53 uses a non-catalogue spelling for the first; the catalogue name wins).
Usage meter: `docs_editor_seconds` in `usage_counters` (13.7), see 24.5; informational for billing of the add-on (hosted bills a flat subscription item; the meter shows editor-hours per workspace and month and is never a quota).

### 13.6 `licenses` (INST, on-prem)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid PK | no | |
| license_id | text | no | unique, vendor id |
| customer | text | no | |
| instance_id | text | yes | bound instance fingerprint (optional) |
| payload | jsonb | no | `{v:1, plan:"enterprise", seats:500, features:{"rules.runs_per_month":null}, valid_from, valid_until, issued_at, instance_id}` |
| signature | bytea | no | Ed25519 over canonical payload |
| public_key_id | text | no | key id in the bundled keyring (rotation) |
| raw | text | no | uploaded file |
| status | text | no | `active`,`expired`,`invalid`,`superseded` |
| installed_by_id | uuid | yes | |
| installed_at | timestamptz | no | |
| verified_at | timestamptz | no | |
Only one `active` (partial unique on `status='active'`). Verified offline at install and on each boot/daily; expiry follows `grace` as 13.4. Events: `license.updated` (install/renew/supersede), `license.expiring` (30/7 days; expiry itself is `plan.changed source=license`). Atom: `instance.license.manage`. Tenants cannot read it (SYS-ONLY).

### 13.7 `usage_counters`
Purpose: metering and enforcement (rule evaluations, translation chars, AI tokens, storage, API cost, emails).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| metric | text | no | | check in (`rule_evaluations`,`translation_chars`,`ai_tokens_in`,`ai_tokens_out`,`storage_bytes`,`api_requests`,`api_cost`,`webhook_deliveries`,`emails_sent`,`export_bytes`,`seats_active`,`issues_created`,`seats_billed`,`issues_active`,`teams_active`) (registry: section 24.5; `rule_evaluations` = every rule evaluation, exact path of 3.5.1) |
| period_start | date | no | | first day of month (UTC) |
| dimension | text | no | `''` | e.g. provider, feature (`triage`), rule id for per-rule |
| kind | text | no | `'counter'` | `counter` or `gauge` (`storage_bytes`, `seats_active`, `issues_active`, `teams_active` = latest value; `issues_active`/`teams_active` feed `issues.max`/`teams.max`, F25; **`issues_active` counts archived issues** and excludes only trashed/deleted, D-F25-9) |
| value | bigint | no | 0 | |
| limit_snapshot | bigint | yes | | entitlement at last flush (null = unlimited) |
| warned_80_at | timestamptz | yes | | |
| limit_reached_at | timestamptz | yes | | |
| last_flushed_at | timestamptz | no | now() | |
PK `(workspace_id, metric, period_start, dimension)`; index `(workspace_id, period_start)` (usage page). Writes: in-process buffer flushed every 5 s or 200 increments by one multi-row `INSERT ... ON CONFLICT DO UPDATE SET value = usage_counters.value + EXCLUDED.value`. Enforcement reads a per-instance cached copy (TTL 30 s) plus the local unflushed buffer; documented soft overshoot <= flush window x concurrent instances. At `limit_reached_at`: rules get `pause_reason='plan_limit'`, admins notified (`usage.limit_reached`), nothing dropped silently; first job of the next month clears `plan_limit` pauses. Storage gauge: incremental on file add/remove + nightly recompute (D-auto-14). RLS-STD. Retention 25 months. Events (catalog 3.23, IK `usage:{resource}:{period}:{pct}`): `usage.limit_warning` (80 % and 95 %; for `rule_runs` 80 % and 100 % is the contract of 3.5.1, 95 % is additionally emitted), `usage.limit_reached`, `usage.limit_cleared` (period roll-over or upgrade, `tick-daily`). Catalog `resource` <- metric: `rule_runs`<-`rule_evaluations`, `seats`<-`seats_active`, `storage_bytes`<-`storage_bytes`, `translation_chars`<-`translation_chars`, `api_requests`<-`api_requests`, `ai_tokens`<-`ai_tokens_in`+`ai_tokens_out`, `exports`<-`export_bytes`, `webhooks`<-`webhook_deliveries`; `api_cost` and `emails_sent` are metered without limit events. Atoms: `plan.usage.read`, `billing.read`.

### 13.8 `rate_limit_buckets` (UNLOGGED, SYS-ONLY)
Leaky buckets (Linear numbers, 12 sec 8).
| Column | Type | Null | Notes |
|---|---|---|---|
| subject_kind | text | no | `user` (all keys of a user share), `app_user`, `oauth_app`, `workspace_aggregate` (R2-X6: one bucket for all credentials of a workspace together, so app users and many users do not multiply the quota), `ip` (unauthenticated), `ui` (first-party UI tokens, generous separate bucket), `identifier` (F01-Q8: sha256 of a normalised email or username, brute-force limits per account) |
| subject_id | text | no | uuid or IP |
| dimension | text | no | `requests`, `complexity`, `endpoint:<name>` (also `endpoint:auth.*` for sign-in routes, F01-Q8), `class:invite` (F02: bulk invitation cap per day, `workspace` subject) |
| workspace_id | uuid | yes | null for `ip` |
| level | double precision | no | current fill |
| capacity | double precision | no | per-hour limit x multiplier |
| leak_per_s | double precision | no | `capacity / 3600` |
| updated_at | timestamptz | no | |
PK `(subject_kind, subject_id, dimension)`; index `(updated_at)` (idle buckets > 2 h purged). Algorithm: `level' = max(0, level - leak_per_s * (now - updated_at)) + cost`; reject when `level' > capacity` (429 `ratelimited`/`cost_exceeded`), `Remaining = capacity - level'`, `Reset = now + level'/leak_per_s`. Batched writes: each Lambda/server instance keeps a local copy and flushes deltas every 1 s or every 25 requests with `INSERT ... ON CONFLICT DO UPDATE SET level = GREATEST(0, bucket.level - leak_per_s*extract(epoch from now() - bucket.updated_at)) + EXCLUDED.level` and returns the merged level used to refresh the local view; accuracy bound = (instances x 1 s of traffic) (D-auto-5). UNLOGGED: after crash all buckets reset (acceptable, fail-open for one hour at most). No RLS (never exposed to `draqen_app`).

### 13.9 `rate_limit_overrides`
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| subject_kind | text | no | `workspace`,`user`,`oauth_app`,`api_key`,`oauth_grant` (F19-R5: accepted by the CHECK, no enforcement path at launch) |
| subject_id | uuid | yes | null for kind `workspace` = whole workspace multiplier |
| multiplier | numeric(5,2) | yes | |
| requests_per_hour / complexity_per_hour | int | yes | |
| endpoint_limits | jsonb | no | `{v:1, "GET /v1/issues": {"requests_per_hour": 600}}` |
| reason | text | no | |
| expires_at | timestamptz | yes | |
Unique `(workspace_id, subject_kind, coalesce(subject_id, nil))`. Defaults (2,500 / 5,000 / 600 requests; 3M / 2M / 100k cost; 10,000 max request cost) live in `instance_config` key `api.rate_limits`. RLS-STD (write: `instance.plan.assign`; no workspace-level write atom exists in the catalogue). Events: `rate_limit_override.set`, `rate_limit_override.removed` (addendum; AU).

### 13.9a `usage_events`
Catalog store `usage_events` (events.md 3.23) for `usage.limit_warning|reached|cleared`: `STD`, `metric text`, `period_start date`, `kind text` (`warning_80`,`warning_95`,`limit_reached`,`limit_cleared`), `used bigint`, `limit_value bigint null`, `behavior text` (`paused`,`blocked`,`throttled`). Unique `(workspace_id, metric, period_start, kind)` makes the threshold events idempotent. Retention 25 months. RLS-STD.


**Columns of `usage_events`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| metric | text | no |  |  |
| period_start | date | no |  |  |
| kind | text | no |  | CHECK in (`warning_80`,`warning_95`,`limit_reached`,`limit_cleared`) |
| used | bigint | no |  |  |
| limit_value | bigint | yes |  |  |
| behavior | text | no |  | CHECK in (`paused`,`blocked`,`throttled`) |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(workspace_id, metric, period_start, kind)`.
No FK (by design): `metric` is a registry key, not a table.

### 13.10 `api_usage_hourly`
Request cost accounting for the usage panel and abuse analysis (first-party `ui` traffic is not itemised).
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| hour | timestamptz | no | truncated to hour |
| credential_kind | text | no | `api_key`,`oauth`,`app_user`,`anonymous` |
| credential_id | uuid | no | key id / app id / nil |
| user_id | uuid | yes | quota owner |
| endpoint | text | no | route template, e.g. `GET /v1/issues` |
| requests | int | no | |
| cost | bigint | no | sum of `X-Complexity` |
| max_cost | int | no | largest single request |
| throttled | int | no | 429 count |
| errors | int | no | 5xx |
| deprecated_calls | int | no | calls to endpoints or fields flagged `Deprecation`/`Sunset` (F28-R3; default 0) |
PK `(workspace_id, hour, credential_kind, credential_id, endpoint)`; index `(workspace_id, user_id, hour desc)`. Flushed with the bucket batches. Retention 35 days (hourly DELETE by `hour`). RLS-STD. Atom: `api.usage.read` (panel), `plan.usage.read`.

### 13.11 `vouchers` (INST, writable only by instance admins)
Purpose (P06.1): discount codes created by the instance super admin for workspaces on **our hosted deployment**. Deployments running on a licence file (`instance_config.deployment.mode = 'licensed'`) ignore vouchers: the redeem endpoint answers `404 voucher_unsupported`, `billing_events`/`subscriptions` are not used.
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid PK | no | | |
| code | citext | no | | unique, 6-32 chars `[A-Z0-9-]`, case-insensitive |
| kind | text | no | | check in (`percent`,`amount`,`free_months`) |
| value | numeric(12,2) | no | | percent 1..100; amount in `currency` minor-unit-free decimal; free_months integer >= 1 |
| currency | text | yes | | ISO 4217, required for `amount` |
| scope | text | no | | check in (`plan`,`seats`,`workspace`): `plan` = plan price, `seats` = per-seat price (seat charges only), `workspace` = whole invoice |
| plan_keys | text[] | no | `'{}'` | empty = any paid plan; elements reference `plans(key)` (check against registry by trigger) |
| duration_months | int | yes | | how long a redemption's discount lasts (null = until `valid_to` of the redemption: 12 months default) |
| max_redemptions | int | yes | | null = unlimited |
| redeemed_count | int | no | 0 | incremented under `UPDATE ... WHERE redeemed_count < max_redemptions` (race-safe) |
| valid_from / valid_to | timestamptz | no / yes | now() | redemption window |
| program | text | no | `'custom'` | check in (`education`,`nonprofit`,`startup`,`custom`) (Linear examples: education free for students 1 year / 75 % staff; non-profit 75 %; startup 6 months free of the Plus equivalent, defined as ordinary voucher rows) |
| active | boolean | no | true | |
| notes | text | yes | | internal |
| created_by_id | uuid | no | | instance admin (`instance_admins.user_id`) |
| created_at / updated_at | timestamptz | no | now() | |
| version | int | no | 1 | |
Constraints: `check (kind <> 'amount' OR currency IS NOT NULL)`, `check (kind <> 'percent' OR value BETWEEN 1 AND 100)`, `check (valid_to IS NULL OR valid_to > valid_from)`, `check (max_redemptions IS NULL OR redeemed_count <= max_redemptions)`. Indexes: unique `(code)`; `(active, valid_to)` (expiry job). INST-RO to tenants **except** the redeem function: tenants never `SELECT` the table (only a SECURITY DEFINER `billing.redeem_voucher(code)` and `billing.preview_voucher(code)`), so codes cannot be enumerated; the redeem endpoint is rate limited (10 attempts/h/workspace). Events: `voucher.created`, `voucher.updated` (incl. deactivation), `voucher.expired` (job `voucher.expire`), `voucher.redeemed` (in 13.12), all AU `security` into the instance audit log (17.3). Atom: `instance.voucher.manage` (addendum). Entitlement: none (instance feature).

### 13.12 `voucher_redemptions`
STD without per-tenant create from the client (written by `billing.redeem_voucher`). Columns: `voucher_id uuid` FK, `redeemed_by_id uuid` (user, workspace Owner only: atom `billing.manage`), `redeemed_at timestamptz`, `expires_at timestamptz null` (= redeemed_at + `duration_months`, or voucher `valid_to`), `status` (`active`,`expired`,`revoked`), `discount_id uuid` composite FK to `workspace_discounts`. Unique `(voucher_id, workspace_id)` (a code is redeemed once per workspace). Rules in the redeem transaction: voucher active and inside `valid_from/valid_to`; `redeemed_count` increment succeeded; plan matches `plan_keys` when non-empty (at redeem time, the discount is also suspended while the plan does not match); workspace on a hosted deployment; D-auto-20 stacking rule. Index `(workspace_id, status)`, `(expires_at) WHERE status='active'`. RLS-STD (select own). Event `voucher.redeemed` (AU `security`, instance log + workspace audit row) and `workspace_discount.changed`.


**Columns of `voucher_redemptions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| voucher_id | uuid | no |  | FK vouchers |
| redeemed_by_id | uuid | no |  | user (workspace Owner only: atom `billing.manage`) |
| redeemed_at | timestamptz | no | now() |  |
| expires_at | timestamptz | yes |  | = redeemed_at + `duration_months`, or voucher `valid_to` |
| status | text | no | 'active' | CHECK in (`active`,`expired`,`revoked`) (default assumed) |
| discount_id | uuid | yes |  | composite FK workspace_discounts (nullable because the discount row refers back to the redemption; (assumed)) |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(voucher_id, workspace_id)` (a code is redeemed once per workspace).
FK:
- `(voucher_id) -> vouchers(id)`
- `(redeemed_by_id) -> users(id)`
- `(workspace_id, discount_id) -> workspace_discounts(workspace_id, id)`
Check: `status IN ('active','expired','revoked')`.
Indexes:
- `(workspace_id, status)`
- `(expires_at) WHERE status = 'active'`

### 13.13 `workspace_discounts`
Purpose: the discounts currently applied to a workspace, from a voucher or granted manually by an instance admin (`manual`, e.g. negotiated).
Columns: STD; `source` (`voucher`,`manual`), `voucher_redemption_id uuid null` (required for `voucher`), `kind` (`percent`,`amount`,`free_months`), `value numeric(12,2)`, `currency text null`, `scope` (`plan`,`seats`,`workspace`), `plan_keys text[]`, `starts_at timestamptz`, `ends_at timestamptz null`, `reason text`, `created_by_type/created_by_id`, `ended_at timestamptz null` (early end). Check `source = 'voucher' OR voucher_redemption_id IS NULL`. Index `(workspace_id, starts_at, ends_at)`; partial `(ends_at) WHERE ended_at IS NULL` (expiry job). Applied discounts are pushed to the payment provider by the adapter (`subscriptions.discount_ref`); the amounts on invoices are the provider's, the mirror only displays them. RLS-STD (select own; writes `draqen_system` / instance admin). Events `workspace_discount.changed` (applied, ended, expired; AU `security`).


**Columns of `workspace_discounts`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| source | text | no |  | CHECK in (`voucher`,`manual`) |
| voucher_redemption_id | uuid | yes |  | required for `voucher`; composite FK voucher_redemptions |
| kind | text | no |  | CHECK in (`percent`,`amount`,`free_months`) |
| value | numeric(12,2) | no |  |  |
| currency | text | yes |  |  |
| scope | text | no |  | CHECK in (`plan`,`seats`,`workspace`) |
| plan_keys | text[] | no | '{}' | (default assumed) |
| starts_at | timestamptz | no |  |  |
| ends_at | timestamptz | yes |  |  |
| reason | text | yes |  | (nullability assumed) |
| created_by_type | text | no | 'user' | actor type (assumed default) |
| created_by_id | uuid | yes |  |  |
| ended_at | timestamptz | yes |  | early end |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, voucher_redemption_id) -> voucher_redemptions(workspace_id, id)`
Check: `source = 'voucher' OR voucher_redemption_id IS NULL`; `source IN ('voucher','manual')`; `kind IN ('percent','amount','free_months')`; `scope IN ('plan','seats','workspace')`.
Indexes:
- `(workspace_id, starts_at, ends_at)`
- `(ends_at) WHERE ended_at IS NULL` : expiry job

### 13.14 `seat_snapshots`
Purpose: daily record of billable seats (Linear model: **unsuspended** users) for billing true-up, usage page and audit of invoices.
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| day | date | no | UTC day |
| internal_count / customer_count / guest_count | int | no | active humans by `workspace_members.member_type` (`counts_as_seat`) |
| suspended_count | int | no | informational, not billed |
| excluded_count | int | no | placeholders, stubs, app users (never billed) |
| billable_seats | numeric(10,2) | no | by `seat_policy`: `all_active_humans` = sum of the three counts; `internal_only` = internal_count; `weighted` = sum(count x weight) (rounded up on the invoice) |
| seat_policy / seat_weights | text / jsonb | no / yes | policy in force that day |
| peak_billable_seats | numeric(10,2) | no | highest intra-day value from `seat.changed` events (used for peak-based true-up if the provider plan bills on peak) |
| created_at | timestamptz | no | |
PK `(workspace_id, day)`; retention 25 months. RLS-STD (select; `billing.read`). Job `billing.seat_snapshot` (daily via `tick-daily`, idempotent on `daily_job_runs`), writes the gauge `usage_counters seats_active` and `seats_billed`. **Seat query** (owned by 01 `identity.count_seats(ws)` returning counts by member type): `SELECT member_type, count(*) FROM workspace_members m JOIN users u ON u.id = m.user_id WHERE m.workspace_id = $1 AND m.counts_as_seat AND u.kind = 'human' AND u.status = 'active' GROUP BY member_type`; placeholders/stubs/app users never counted; suspended users are not counted (`counts_as_seat` false). The event `seat.changed` (addendum, owner `billing`, emitted by 06 consuming 01's `member.joined/suspended/reactivated/removed/type_changed` events) has 01's payload contract (`user_id, member_type, delta_units, seats_before, seats_after, cause`; key `seat:<workspace_id>:<member_id>:<member.version>`) and drives `billing_events`.

### 13.15 `billing_events` (append-only)
Purpose: ledger of seat/plan changes for proration true-ups and invoice reconciliation. Not the payment ledger (the provider owns money).
| Column | Type | Null | Notes |
|---|---|---|---|
| STD | | | |
| kind | text | no | check in (`seat_added`,`seat_removed`,`seat_suspended`,`seat_reactivated`,`policy_changed`,`plan_changed`,`trueup_computed`,`trueup_applied`,`discount_applied`,`discount_ended`,`payment_succeeded`,`payment_failed`) |
| occurred_at | timestamptz | no | event time |
| user_id | uuid | yes | the seat holder (logical ref) |
| member_type | text | yes | |
| delta_seats | numeric(10,2) | no | 0 for non-seat kinds |
| seats_after | numeric(10,2) | no | billable seats after the change |
| plan_key | text | no | |
| unit_price_cents | int | yes | provider price at the time (mirror) |
| currency | text | yes | |
| proration_fraction | numeric(7,6) | yes | remaining days of the period / period days |
| amount_cents | bigint | yes | computed true-up amount (+ charge, - credit) |
| period_start / period_end | date | yes | |
| status | text | no | `pending`,`applied`,`skipped`,`failed` |
| external_ref | text | yes | provider invoice item id |
| source_event_id | uuid | yes | `outbox` event id |
| idempotency_key | text | no | `seat:{user_id}:{source_event_id}`; unique `(workspace_id, idempotency_key)` |
Indexes `(workspace_id, occurred_at desc)`, `(workspace_id, status) WHERE status='pending'`. RLS-STD (select; `billing.read`). **Proration true-up (monthly):** job `billing.proration_trueup` (first day of the billing period, per workspace) sums `pending` seat events of the previous period, nets added/removed seats per day (a member added and suspended within the same day nets zero), computes `amount_cents` with `proration_fraction`, writes one `trueup_computed` row and, after the adapter creates the provider invoice item, `trueup_applied` (`external_ref`). Failures keep `pending` and retry (`jobs` backoff); never double charge (idempotency key per period `trueup:{workspace_id}:{period_start}`). Discounts (13.13) are applied by the provider, the ledger records `discount_applied`.

### 13.16 `subscriptions` (provider mirror)
Provider-agnostic mirror of the external subscription (hosted deployments only). Columns: STD; `billing_provider text` (`stripe`,`paddle`,`manual`; extensible check, D-auto-21), `external_customer_id text`, `external_subscription_id text`, `status` (`incomplete`,`trialing`,`active`,`past_due`,`paused`,`canceled`), `plan_key text`, `interval` (`month`,`year`), `seats int`, `unit_price_cents int`, `currency text`, `period_start / period_end timestamptz`, `cancel_at_period_end boolean`, `trial_end timestamptz null`, `discount_ref text null`, `last_synced_at timestamptz`, `provider_payload jsonb` (`{v:1, ...}` trimmed copy, no card data). Unique `(billing_provider, external_subscription_id)` and `(workspace_id)` where `status <> 'canceled'`. Written only by the provider webhook handler (`billing.sync_subscription`, signature-verified, idempotent on the provider event id through `idempotency_keys`) and by a daily reconcile job; it updates `workspace_plans` (`source='billing'`, `status`, `seats`, `valid_until` = `period_end`, `billing_ref`) and emits `plan.changed`. Seat quantity sent to the provider = `billable_seats` rounded up at each `seat.changed` (monthly true-up covers the proration difference). RLS-STD (select; `billing.read`); no card or bank data is stored anywhere in this schema.


**Columns of `subscriptions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| billing_provider | text | no |  | `stripe`, `paddle`, `manual` (extensible check, D-auto-21) |
| external_customer_id | text | no |  |  |
| external_subscription_id | text | no |  |  |
| status | text | no |  | CHECK in (`incomplete`,`trialing`,`active`,`past_due`,`paused`,`canceled`) |
| plan_key | text | no |  | FK `plans(key)` |
| interval | text | no |  | CHECK in (`month`,`year`) |
| seats | int | no |  |  |
| unit_price_cents | int | no |  |  |
| currency | text | no |  |  |
| period_start | timestamptz | no |  |  |
| period_end | timestamptz | no |  |  |
| cancel_at_period_end | boolean | no | false | (default assumed) |
| trial_end | timestamptz | yes |  |  |
| discount_ref | text | yes |  |  |
| last_synced_at | timestamptz | no |  |  |
| provider_payload | jsonb | no | '{}' | `{v:1, ...}` trimmed copy, no card data |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(billing_provider, external_subscription_id)`.
Partial unique `(workspace_id) WHERE status <> 'canceled'`.
FK:
- `(plan_key) -> plans(key)`
Check: `status IN ('incomplete','trialing','active','past_due','paused','canceled')`; `interval IN ('month','year')`.

### 13.17 `invoices` (read-only mirror)
Columns: STD; `subscription_id uuid` composite FK, `external_invoice_id text` (unique per provider), `number text`, `status` (`draft`,`open`,`paid`,`void`,`uncollectible`), `currency`, `subtotal_cents`, `discount_cents`, `tax_cents`, `total_cents`, `amount_paid_cents bigint`, `period_start/period_end date`, `issued_at`, `due_at`, `paid_at`, `hosted_invoice_url text`, `pdf_url text`, `lines jsonb` (`{v:1, items:[{description, quantity, unit_cents, amount_cents, kind: seat|plan|trueup|discount}]}`), `mirrored_at`. No tenant writes at all; the page offers the provider's hosted URL. Index `(workspace_id, issued_at desc)`. RLS-STD select (`billing.read`). Job `billing.invoice_sync` (provider webhook + daily). Event `billing.invoice_synced` (no audit, notification type `system_notice` to Owners when `status='open'`/`payment_failed`).


**Columns of `invoices`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| subscription_id | uuid | no |  | composite FK subscriptions |
| external_invoice_id | text | no |  | unique (per provider via the subscription) |
| number | text | yes |  |  |
| status | text | no |  | CHECK in (`draft`,`open`,`paid`,`void`,`uncollectible`) |
| currency | text | no |  |  |
| subtotal_cents | bigint | no |  | (type assumed bigint, as `amount_paid_cents`) |
| discount_cents | bigint | no | 0 | (type and default assumed) |
| tax_cents | bigint | no | 0 | (type and default assumed) |
| total_cents | bigint | no |  | (type assumed) |
| amount_paid_cents | bigint | no | 0 |  |
| period_start | date | yes |  |  |
| period_end | date | yes |  |  |
| issued_at | timestamptz | yes |  |  |
| due_at | timestamptz | yes |  |  |
| paid_at | timestamptz | yes |  |  |
| hosted_invoice_url | text | yes |  |  |
| pdf_url | text | yes |  |  |
| lines | jsonb | no | '{}' | `{v:1, items:[{description, quantity, unit_cents, amount_cents, kind: seat |
| mirrored_at | timestamptz | no | now() |  |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(subscription_id, external_invoice_id)`.
FK:
- `(workspace_id, subscription_id) -> subscriptions(workspace_id, id)`
Check: `status IN ('draft','open','paid','void','uncollectible')`.
Indexes:
- `(workspace_id, issued_at desc)`

### 13.18 Billing events and jobs (summary)
Events (addendum, emitter `billing`): `voucher.created|updated|redeemed|expired`, `workspace_discount.changed`, `seat.changed`, `billing.subscription_updated`, `billing.invoice_synced`, `billing.payment_failed`, `billing.trueup_applied`. Jobs (24.2): `billing.seat_snapshot` (daily), `billing.proration_trueup` (monthly), `billing.sync_subscription`, `billing.invoice_sync`, `billing.reconcile` (daily), `voucher.expire` (hourly). Atoms: `billing.read`, `billing.manage` (catalogue), `instance.voucher.manage` (addendum), `plan.usage.read`. All billing writes are idempotent and none blocks product use: a failing provider only delays true-ups.

## 14. Retention, purge, partitions

### 14.0 `retention_targets` (INST-RO)
Registry of retainable data classes (R18): `key text PK`, `owner_domain text`, `default_days int null` (null = keep forever / off), `min_days int`, `max_days int`, `is_workspace_configurable boolean` (false = fixed system retention applied by a job, shown read-only), `mechanism text` (`partition_drop`,`batch_delete`,`archive`), `plan_limit_key text null` (e.g. `audit.retention_days`), `supports_importance boolean` and `purge_fn text null` (14.4), `description`. Seed = the table in 14.1 plus section 24.4. Non-configurable targets have no `retention_policies` rows. F22-R4: the importance-capable targets `audit_log`, `notifications`, `files`, `email_messages` carry `supports_importance` and `purge_fn` (14.4); the other keys contributed by the F-docs are in section 24.4.


**Columns of `retention_targets`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| key | text | no |  | PK |
| owner_domain | text | no |  |  |
| default_days | int | yes |  | NULL = keep forever / off |
| min_days | int | no |  | (assumed: not null) |
| max_days | int | no |  | (assumed: not null) |
| is_workspace_configurable | boolean | no |  | false = fixed system retention applied by a job, shown read-only |
| mechanism | text | no |  | CHECK in (`partition_drop`,`batch_delete`,`archive`) |
| plan_limit_key | text | yes |  | e.g. `audit.retention_days`; FK feature_registry(key) |
| supports_importance | boolean | no | false | (default assumed) |
| purge_fn | text | yes |  | (14.4) |
| description | text | yes |  |  |

PK `(key)`.
FK:
- `(plan_limit_key) -> feature_registry(key)`
Check: `mechanism IN ('partition_drop','batch_delete','archive')`.
RLS: none (instance-level registry seeded by migration, read-only to tenants). Non-configurable targets have no `retention_policies` rows.

### 14.1 `retention_policies`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| target | text | no | | FK `retention_targets(key)` (14.0); core keys below, plus the keys contributed by 01-05 (section 24.4) |
| team_id | uuid | yes | | only for `closed_issue_archive` (S13: per-team trash retention is a team-scope value of the setting `issues.trash_retention_days`, not a row here) |
| retention_days | int | yes | | null = keep forever (or off for `closed_issue_archive`); bounds in table below |
| action | text | no | `'purge'` | `purge`, `archive` (closed issues -> archived) |
| is_enabled | boolean | no | true | |
| last_estimate | jsonb | yes | | `{v:1, rows, bytes, computed_at}` shown before saving |
| version | int | no | 1 | |
| updated_by_id | uuid | yes | | |
Unique `(workspace_id, target, coalesce(team_id, nil))`. Check `retention_days >= min` and `<= max` from the table below / audit plan limit. Missing row = default.

**Single source for trash and undo (S13) and for notification/email retention (P03.3).** The same pattern applies to `notifications_read` (setting `retention.notification_days`, default 60) and `email_raw` (setting `retention.email_raw_days`, default 180, owned by 05): they have no `retention_policies` row either; the retention page edits the settings through 03's API. `deleted_items` has **no stored row** in `retention_policies`: the workspace-facing value is the 03 registry setting `issues.trash_retention_days` (scopes workspace and team, default 30, bounds 1 to 365 as above); the retention page edits that setting through 03's settings API and displays it with its source. The purge job and the estimate read the effective setting per team (`retention_policies` is only a read-through projection for the page). `issues.undo_window_hours` likewise is the single value behind the system retention key `issues.undo_entries`. Check constraint on `retention_policies.target`: `target NOT IN ('deleted_items','notifications_read','email_raw')`; `target <> 'deleted_items'` (and the 02/04/05 aliases `issues.trash`, `planning.trash`, `*_deleted`).
| target | default days | min | max |
|---|---|---|---|
| deleted_items | 30 (read from setting `issues.trash_retention_days`, S13) | 1 | 365 |
| closed_issue_archive | off | 30 | 3650 |
| rule_runs | 90 | 7 | 365 |
| webhook_deliveries | 30 | 3 | 90 |
| incoming_webhook_receipts | 30 | 3 | 90 |
| notifications_read | 60 (read from setting `retention.notification_days`, S13 pattern) | 7 | 730 |
| notifications_unread | 365 | 30 | 1095 |
| export_files | 7 | 1 | 30 |
| audit_log | plan (`audit.retention_days`) | 30 | plan limit |
| import_logs | 180 | 30 | 730 |
| sync_errors | 90 | 14 | 365 |
| translation_cache | 90 (idle) | 7 | 365 |
| channel_route_posts | 180 | 30 | 730 |
| import_source_files | 30 (after job finish; `files.purpose='import'`) | 7 | 365 |
RLS-STD. Events: `retention_policy.updated` (AU, before/after, `storage_estimate_bytes`). Atoms: `retention.manage`, `retention.read`. Entitlement `retention`.

### 14.2 `purge_runs`
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid PK | no | |
| workspace_id | uuid | yes | null = instance sweep (partition management) |
| policy_id | uuid | yes | |
| target | text | no | |
| mode | text | no | `estimate`,`execute` |
| kind | text | no | `age` (default, retention by age) or `not_important` (14.4); for `not_important` the `target` is `notifications`, `files` or `email_messages` |
| status | text | no | `queued`,`running`,`succeeded`,`failed`,`canceled` |
| cutoff_at | timestamptz | no | |
| estimated_rows / rows_purged | bigint | yes | |
| estimated_bytes / bytes_freed | bigint | yes | |
| cursor | jsonb | yes | `{v:1, last_created_at, last_id}` resume point for batched DELETE (5k rows/batch, 200 ms pauses) |
| job_id | uuid | yes | |
| requested_by_id | uuid | yes | null = scheduled |
| estimate_ack_at | timestamptz | yes | F22-R3: when the admin acknowledged the estimate (execute requires it) |
| filter | jsonb | yes | F22-R3: `{v:1, types[], older_than_days, size_min}` used by the estimate and by the execute run |
| estimate_of | uuid | yes | F22-R3: id of the estimate run an execute run refers to |
| error | text | yes | |
| created_at, started_at, finished_at | timestamptz | | |
Index `(workspace_id, target, created_at desc)`. RLS: tenant select own; instance rows (`workspace_id IS NULL`) invisible. Events: `retention.purge_completed` (daily `tick-retention`; AU with counts per table; failures emit `job.failed`); a purge of `deleted_items` also emits `issue.purged`/entity purge events from the owning domains. Atoms: `retention.manage`. Legal hold (F22 D-F22-3, RULE-43): when `workspaces.legal_hold` is true (column requested from 01, set only through the instance console) every purge job skips the workspace and the run ends `failed` with `error='legal_hold'`. F22-R8: role `draqen_retention` receives EXECUTE on `audit.delete_prefix(ws, up_to_seq)` (SECURITY DEFINER; refuses unless an `audit_anchors` row with `status='written'` covers `up_to_seq`).

### 14.4 Importance marking and "delete not important" (P06.5, D-sd-11 / D-auto-7 answers)
Purpose: admins free space without waiting for age retention, without touching anything someone wants to keep.
- **Importance values:** `normal` (default), `not_important`, `keep`. Columns (`importance`, `marked_by_id`, `marked_at`) live on `notifications` (8.2), 02 `files`/`attachments` (confirmed scope: files only; **comments and issues are never markable**) and 05 `email_messages`. 06 registers the targets in `retention_targets` with new columns `supports_importance boolean` and `purge_fn text` (SECURITY DEFINER function owned by the target's domain, signature `(workspace_id, mode, batch_limit) -> (rows, bytes)`); seeded: `notifications` (06), `files` (02), `email_messages` (05).
- **Marking:** users mark their own notifications; members with `retention.cleanup` mark any item of the markable targets individually or in bulk (filter by type, age, size, sender); `keep` can be set by the item's owner or by `retention.cleanup`; every admin marking is audited (`retention.importance_changed`, count only for bulk).
- **Age purge:** `keep` rows are exempt from the age jobs; `not_important` rows follow the normal age rules (they are not purged earlier by age).
- **"Delete not important" action:** step 1 `mode='estimate'` (`purge_runs.kind='not_important'`) returns rows and `bytes_freed` per target (files: object size incl. derived text, versions); step 2 `execute` deletes only `importance='not_important'` rows older than a grace of 24 h since marking, in batches (5k rows, 200 ms pauses, resumable via `cursor`), skipping rows that became `keep` or are referenced by a legal hold, restricted-issue files are purged like any file (the actor needs `retention.cleanup`, and the preview never lists titles of restricted issues the admin cannot see). Execute requires a fresh estimate (< 1 h old, same filter) acknowledged by the actor.
- **Job:** `retention.purge_not_important` (queue `jobs-maintenance`, manual only; `job.started kind=retention_cleanup`), idempotent per `purge_runs.id`. Event `retention.cleanup_executed` (AU `security`) with counts and bytes; failures emit `job.failed`.
- **Atom:** `retention.cleanup` (addendum; Owner and Admin). Entitlement `retention` for the page; marking own notifications needs no entitlement (baseline `me.notifications.manage`).
- **Defaults:** notifications read 60 d (setting `retention.notification_days`), raw email 180 d (`retention.email_raw_days`), both admin-configurable; unread notifications 365 d.

### 14.3 `partition_registry` (SYS-ONLY)
| Column | Type | Null | Notes |
|---|---|---|---|
| partition_name | text PK | no | e.g. `rule_runs_2026_11` |
| parent_table | text | no | |
| range_from / range_to | timestamptz | no | |
| state | text | no | `attached`,`detached`,`archived`,`dropped` |
| row_estimate / size_bytes | bigint | yes | |
| archive_s3_key | text | yes | optional parquet/CSV archive before drop (audit, issue_events) |
| created_at / detached_at / dropped_at | timestamptz | | |
Managed tables (monthly unless stated): `rule_runs`, `rule_run_actions`, `webhook_deliveries`, `incoming_webhook_receipts`, `integration_event_receipts`, `notifications`, `notification_deliveries`, `change_log`, `sync_log`, `audit_log`, **daily**: `outbox`, `consumer_inbox` (+ owners' `issue_events` (02), `doc_updates`, `dashboard_schedule_runs`, `kb_search_log`, `daily_issue_stats*` (04), registered by their owners through `partition_registry`). Job `system.partitions` (daily, emits `system.partition_maintained`): create partitions 3 months ahead; drop/detach a partition only when `range_to <= now() - max(effective retention across all workspaces)` -- per-workspace *shorter* retention is applied by batched `DELETE ... WHERE workspace_id=$1 AND created_at < $cutoff` (D-auto-8). `audit_log` is handled by section 12.2 rules (prefix deletion only after anchoring).

## 15. Translation and glossary

### 15.1 `glossaries`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| name | text | no | | |
| scope | text | no | `'workspace'` | `workspace`,`team`,`customer` |
| team_id | uuid | yes | | composite FK (scope=team) |
| customer_id | uuid | yes | | composite FK -> customers (05) (scope=customer) |
| version | int | no | 1 | bumped on any entry change; invalidates cache |
| is_enabled | boolean | no | true | |
| ACTOR created_by_id | | | | |
Checks: `(scope='team') = (team_id IS NOT NULL)`; `(scope='customer') = (customer_id IS NOT NULL)`. Unique: one glossary per `(workspace_id, scope, coalesce(team_id, customer_id, nil))`. Precedence customer > team > workspace at lookup. RLS-STD. Events: `glossary.created`, `glossary.updated`, `glossary.deleted`. Atoms: `translation.glossary.read`, `translation.glossary.manage`. Entitlement `translation`.

### 15.2 `glossary_entries`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| glossary_id | uuid | no | | composite FK ON DELETE CASCADE |
| source_lang | text | no | | BCP-47 (`en`, `pt-BR`) |
| term | text | no | | word, phrase or whole sentence, <= 500 chars |
| term_normalized | text | no | | lower-cased, NFKC, collapsed spaces |
| match_mode | text | no | `'word'` | `exact`,`case_insensitive`,`word`,`regex` (events.md `glossary_entry.created.match_mode`; `regex` = RE2, <= 200 chars, compiled and tested at save, anchored to a segment, no backtracking) |
| action | text | no | `'keep'` | `keep` (never translate) or `replace` (catalog `action`) |
| replacements | jsonb | no | `'{}'` | `{"es":"Entrega continua","fr":"Livraison continue"}` (catalog `replacements`); missing language falls back to `keep` |
| notes | text | yes | | |
| is_phrase | boolean | no | false | generated: term contains whitespace |
| priority | smallint | no | 100 | F24-R4: tie-break inside one scope, lower wins; `case_sensitive` is derived from `match_mode` (no column) |
Checks: `action='keep' OR replacements <> '{}'`. Unique `(glossary_id, source_lang, term_normalized, match_mode)`. Indexes `(glossary_id, source_lang)` (load for Aho-Corasick build, cached per glossary version); `gin (term_normalized gin_trgm_ops)` (admin search/conflicts view). Conflicts view = same normalized term in two scopes / duplicate `replace` with different targets. RLS-STD. Events: `glossary_entry.created`, `glossary_entry.updated`, `glossary_entry.deleted`, `glossary_entry.imported` (CSV; each change bumps `glossaries.version` in the same tx). Atoms: `translation.glossary.read`, `translation.glossary.manage`.

### 15.3 `translation_providers`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| provider | text | no | | `libretranslate`,`google`,`aws_translate`,`deepl`,`bedrock` |
| name | text | no | | |
| priority | smallint | no | 100 | lower = tried first (fallback chain) |
| config | jsonb | no | `'{}'` | `{v:1, region, endpoint, model_id, formality, native_glossary:{enabled}, local_only, max_concurrency}` (F24-R1: `local_only` true = counts as a private provider when `external_providers_allowed=false` (self-hosted `libretranslate`, in-region `bedrock`); `max_concurrency` default 4; validated in service, no DDL) |
| config_enc, config_dek_wrapped, config_kek_id | | yes | | API key (envelope) |
| native_glossaries | jsonb | no | `'{}'` | `{v:1, "<glossary_id>": {"provider_glossary_id":"...", "version":7}}` |
| monthly_char_cap | bigint | yes | | null = no provider cap (plan quota still applies) |
| hard_cap | boolean | no | true | stop vs warn at cap |
| is_enabled | boolean | no | true | |
| status | text | no | `'untested'` | `untested`,`ok`,`error` |
| last_tested_at | timestamptz | yes | | |
Unique `(workspace_id, provider, lower(name))`. RLS-STD. Events: `translation_provider.configured` (create/update/delete/budget; no keys in payload), `translation_provider.tested`. Atom: `translation.provider.manage`.

### 15.4 `translation_settings`
`workspace_id PK`, `external_providers_allowed boolean not null default true` (privacy switch: false = only `libretranslate` self-hosted/`bedrock` in-region allowed per `config.local_only`), `auto_mode_allowed boolean default true`, `max_auto_requests_per_hour int not null default 600` (F24-R5: per-user auto-mode throttle), `cache_idle_days int default 90`, `detect_language boolean default true`, `updated_at`. RLS-STD. Event `translation_provider.configured` (AU; payload names the changed key). Atom `translation.provider.manage`.


**Columns of `translation_settings`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK; FK workspaces(id), one row per workspace |
| external_providers_allowed | boolean | no | true | privacy switch: false = only self-hosted `libretranslate` / in-region `bedrock` (per `config.local_only`) |
| auto_mode_allowed | boolean | no | true | (nullability assumed) |
| max_auto_requests_per_hour | int | no | 600 | F24-R5: per-user auto-mode throttle |
| cache_idle_days | int | no | 90 | (nullability assumed) |
| detect_language | boolean | no | true | (nullability assumed) |
| created_at | timestamptz | no | now() | (assumed) |
| updated_at | timestamptz | no | now() |  |

PK `(workspace_id)`.
No FK (by design): `workspace_id -> workspaces(id)` (tenant root, ON DELETE CASCADE).

### 15.5 `translation_cache`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| key | bytea | no | | sha256(text_hash, source_lang, target_lang, provider, glossary_versions, markup_mode) |
| source_lang / target_lang | text | no | | |
| provider | text | no | | |
| translated_text | text | no | | translated plain segment (or JSON-node batch) |
| applied_terms | jsonb | no | `'[]'` | `[{"entry_id":"...","action":"replace"}]` ("applied terms" display) |
| glossary_versions | jsonb | no | `'{}'` | `{"<glossary_id>": 7}` |
| glossary_applied | boolean | no | true | false = placeholder validation failed once ("glossary not applied") |
| segment_kind | text | no | `'block'` | F24-R2: `block`,`run`; statistics only (not part of the key) |
| chars | int | no | | |
| hits | int | no | 0 | |
| last_hit_at | timestamptz | no | now() | |
| created_at | timestamptz | no | now() | |
PK `(workspace_id, key)`; index `(workspace_id, last_hit_at)` (idle purge); `(workspace_id, glossary_applied) WHERE glossary_applied = false` (F24-R2: "glossary not applied" report). Source text is never stored (hash only); translated text may be sensitive, hence workspace RLS, idle retention (`translation_settings.cache_idle_days`, default 90; D-auto-15) and purge on glossary version bump is lazy (key includes versions). RLS-STD. No events.

### 15.6 `translation_usage`
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| month | date | no | |
| provider | text | no | |
| chars_translated | bigint | no | billed characters |
| requests | int | no | |
| cache_hits | int | no | |
| cache_hit_chars | bigint | no | chars avoided |
| failures | int | no | |
| cost_micros | bigint | yes | estimate in micro-USD when provider price known |
PK `(workspace_id, month, provider)`. Written in the same batched flush as `usage_counters(metric='translation_chars')` (the counter is the enforcement source; this table is the breakdown for the Usage page and cache-hit rate). Retention 25 months. RLS-STD. Events: `translation.completed` / `translation.failed` (IK `tr:{target_id}:{target_lang}:{content_hash}`; analytics sink feeds this table), cap: `usage.limit_warning` / `usage.limit_reached` with resource `translation_chars`. Atoms: `translation.usage.read`, `translation.use`, `translation.reply_preview`. Entitlement `translation` (+ limit `translation.chars_per_month`).

## 16. AI providers and embeddings

### 16.1 `ai_providers`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| STD | | | | |
| kind | text | no | | `bedrock` (IAM), `api_key`, `local` (later) |
| vendor | text | yes | | `anthropic`,`openai`,`mistral`,`custom` for `api_key` |
| name | text | no | | |
| region | text | yes | | Bedrock region |
| role_arn | text | yes | | optional cross-account assume-role |
| external_id | text | yes | | STS external id generated by us (not secret) |
| endpoint_url | text | yes | | `api_key`/`local` custom endpoint |
| model_map | jsonb | no | | `{v:1, tasks:{triage:"anthropic.claude-sonnet", reply_draft:"...", nl_search:"...", embed:"amazon.titan-embed-text-v2:0"}}` |
| config_enc, config_dek_wrapped, config_kek_id | | yes | | API key envelope; null for `bedrock` |
| monthly_token_budget | bigint | yes | | null = plan quota only |
| hard_cap | boolean | no | true | |
| budget_alert_pct | smallint | no | 80 | |
| is_default | boolean | no | false | one default per workspace (partial unique) |
| is_enabled | boolean | no | true | |
| status | text | no | `'untested'` | `untested`,`ok`,`error` |
| last_tested_at | timestamptz | yes | | |
Checks: `kind='bedrock' OR config_enc IS NOT NULL OR kind='local'`; `kind <> 'api_key' OR vendor IS NOT NULL`. Indexes: unique `(workspace_id) WHERE is_default`; `(workspace_id, is_enabled)`. Token usage is metered in `usage_counters` (`ai_tokens_in/out`, dimension = task key). BYO key requires `ai.byo_key`. RLS-STD. Events: `ai_provider.configured`, `ai_provider.tested` (addendum; no keys in payload), budget alerts as `usage.limit_warning` / `usage.limit_reached` with resource `ai_tokens`. Atoms: `ai.provider.manage`, `ai.use`, `ai.usage.read`. Entitlements `ai` (+ limit `ai.tokens_per_month`), `ai_byo_key`.

### 16.2 `embeddings`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid PK | no | | |
| workspace_id | uuid | no | | |
| entity_type | text | no | | `issue`,`document`,`kb_article`,`customer_request`,`comment` (comments off by default) |
| entity_id | uuid | no | | polymorphic, no FK (cleanup by `embeddings.delete` job on entity events) |
| chunk_no | smallint | no | 0 | |
| model | text | no | | model id used |
| dims | smallint | no | 1024 | check = 1024 (D-auto-6) |
| embedding | halfvec(1024) | no | | |
| text_hash | bytea | no | | sha256 of embedded text; skip re-embed when unchanged |
| team_id | uuid | yes | | prefilter |
| audience | text | no | `'internal'` | `internal` or `customer` (prefilter; final visibility predicate still applied via entity join, ADR-008) |
| security_level_id | uuid | yes | | S1 (P04.4): copy of the issue's level (and of comments of that issue); retrieval for duplicate hints, NL search, related issues and AI filters on the caller's visible levels (prefilter) and still applies the entity join; changing the issue's level updates the rows (job `embeddings.upsert`); partial index `(workspace_id, security_level_id) WHERE security_level_id IS NOT NULL` |
| created_at / updated_at | timestamptz | no | now() | |
Unique `(workspace_id, entity_type, entity_id, chunk_no, model)`. Indexes: `hnsw (embedding halfvec_cosine_ops) WITH (m = 16, ef_construction = 64)` (duplicate hints, NL search, related issues; query sets `hnsw.ef_search=100`, `hnsw.iterative_scan='relaxed_order'` so workspace/team filters do not starve results); `(workspace_id, entity_type, entity_id)` (upsert/delete); `(workspace_id, team_id)`. Sizing: 1M issues x ~1.5 chunks x ~2.1 KB halfvec ~ 3 GB heap + similar HNSW; comments excluded by default (10M rows would triple it). Model switch: new rows coexist under a new `model`; a partial HNSW index per model is created by migration job; old model rows deleted after backfill. Embedding work enqueued by `issue.updated` consumers with `dedupe_key = embed:<entity>` and 60 s debounce. Multi-tenant on-prem is single workspace, so global index is fine; for large multi-workspace instances switch to hash partitioning by `workspace_id` (documented, not default). RLS-STD. Retention: removed with entity. No events (consumer of `events-index`; backfills are jobs `embeddings.backfill` / `search.reindex`, user-visible kind `embedding_backfill`). Atoms: `search.semantic`, `ai.duplicate.detect`, `ai.use`, `search.reindex`.

## 17. Feature flags and instance config

### 17.1 `feature_flags`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid PK | no | | |
| key | text | no | | |
| workspace_id | uuid | yes | | null = instance-wide default |
| is_enabled | boolean | no | false | |
| rollout_percent | smallint | no | 100 | check 0..100; stable hash of (key, workspace_id or user_id) |
| payload | jsonb | no | `'{}'` | `{v:1, ...}` variant config |
| description | text | yes | | |
| expires_at | timestamptz | yes | | flags must be removed in code after expiry; lint reports |
| updated_by_id | uuid | yes | | |
| created_at / updated_at | timestamptz | no | now() | |
Unique `(key, coalesce(workspace_id, nil))`. RLS: `workspace_id IS NULL OR workspace_id = current_setting('app.workspace_id')::uuid` for SELECT; writes only `draqen_system`/instance admin. Flags are not entitlements (plan features use `feature_registry`). Events: `instance_setting.updated` (key `feature_flag.<key>`, workspace_id null for instance defaults; AU). Atom: `instance.settings.manage`.

### 17.2 `instance_config`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| key | text PK | no | | dotted key |
| value | jsonb | yes | | non-secret value |
| value_enc, value_dek_wrapped, value_kek_id | | yes | | secret values (envelope) |
| is_secret | boolean | no | false | secrets never returned by any API |
| is_public | boolean | no | false | readable by `draqen_app` (e.g. `limits.max_upload_bytes`) |
| value_schema | jsonb | no | | JSON Schema for validation |
| source | text | no | `'default'` | `default`,`db`,`env` (env wins, shown read-only in UI) |
| description | text | no | | |
| version | int | no | 1 | |
| updated_by_id | uuid | yes | | |
| updated_at | timestamptz | no | now() | |
Seed keys: `cross_company_workspaces` (false; requested by 01, replaces the earlier `multi_company_mode`), `instance_admins` (user ids; instance atoms are granted from this list, ADR-005), `blueprints.require_signature` (false; 03 D-wfc-3), `limits.max_upload_bytes` (104857600), `limits.workspace_max_upload_bytes_cap` (26214400), `limits.max_chain_depth_cap` (10), `limits.max_delay_days_cap` (365), `rules.min_schedule_interval_s` (300), `webhooks.allow_http` (false), `webhooks.allow_private_targets` (false), `api.rate_limits` (Linear numbers), `observability.level` (`minimal`), `audit.anchor` (`{bucket, retention_days:365, mode:"compliance"}`), `push.vapid_public`/`push.vapid_private` (secret), `kms.default_kek_id`, `translation.default_provider`, `search.embedding_model`. F-doc additions (Nov 17): `api.entitlement_status` (`403` default or `402`, F00; HTTP status of `entitlement_required`), `platform.hot_reload_keys` (json array of keys reread without restart, F00), `api.endpoint_limits` (per-endpoint cost and limit table, F04/F19), `auth.trusted_issuers` (string[], issuers whose verified email may link an existing user, F01-Q9), `auth.break_glass_enabled` (bool, default true on the on-prem profile, false on cloud), `auth.allow_private_idp_hosts` (bool, false), `auth.default_firebase_project`, `auth.instance_allowlist` (cidr[]), `billing.provider` (`"stripe"`), `billing.prices` (json), `billing.currency` (`"usd"`), `billing.trueup_basis` (`"eod"`), `billing.credit_removed_seats` (false), `licence.grace_days` (30), `instance.id` (uuid generated at first boot), `deployment.mode` (`hosted`\|`licensed`) (F25), boolean instance flags mcp.enabled and oauth.dcr (F28, stored as `feature_flags` rows, not events), `limits.*` keys are the F27 "instance settings" (F27 calls this table `instance_settings`; the table is `instance_config`). Events: `instance_setting.updated` (AU, level `security`; secret changes record only a hash). Atom: `instance.settings.manage` (read of non-secret keys by the same atom; instance health via `instance.health.read`). RLS: not applicable (no tenant column); `GRANT SELECT (key, value, version) ON ... TO draqen_app` through view `instance_config_public WHERE is_public`.

### 17.3 Instance super admin (P01.6, P06)
- **Not a workspace role.** The Go-side concept `instance_admin` (catalogue role code `instance_admin`, atoms `instance.*`) is granted only through the table `instance_admins`: `user_id uuid PK`, `granted_by_id uuid null` (null for the bootstrap admin), `granted_at`, `revoked_at null`, `mfa_enforced boolean default true`, `last_login_at`. The earlier `instance_config` key `instance_admins` is replaced by this table (key kept as a read-only mirror for the bootstrap value). Table is INST (no `workspace_id`), RLS none, `GRANT` only to `draqen_instance`/`draqen_system`.
- **Authentication:** separate auth realm `instance` (01 `auth_realms` row with `workspace_id` null, provider `oidc` or `local`+TOTP; password realms are refused), served on the instance host (`admin.<domain>`), mandatory MFA, 8 h absolute session, no API keys, no OAuth apps. An instance admin who also belongs to a workspace uses a separate user session in that workspace; the instance session carries the GUC `app.instance_admin = true` and **no** `app.workspace_id`.
- **Barred from tenant data:** the console connects as DB role `draqen_instance` (no BYPASSRLS, no policy matches without `app.workspace_id`; `REVOKE ALL` on every tenant business table). It can read only instance tables (`plans`, `feature_registry`, `plan_entitlements`, `feature_flags`, `instance_config`, `licenses` metadata, `vouchers`, `usage` aggregates) and the view `instance.workspace_summary` (workspace id, name, slug, status, plan, billable seats, storage bytes, created_at, last_active_at, owner email). It cannot read issues, comments, files, users' profile beyond the owner email, or audit rows of workspaces. Workspace actions (suspend, unsuspend, delete, plan assign, override) go through audited SECURITY DEFINER functions in `draqen_system`. Any support access to tenant data is not offered in v1 (D-auto-22); a workspace Owner may grant it through 01 `elevations`.
- **Audit:** table `instance_audit_log` (PART-M, `id`, `created_at`, `actor_user_id`, `action` = event type, `target_kind`, `target_id`, `workspace_id` null, `before/after jsonb`, `ip`, `request_id`, hash chain like 12.1 with a single chain `instance`), retention 7 years, written by every `instance.*` and voucher action; actions that target a workspace additionally write a row into that workspace's `audit_log` with `actor_type='system'`, `caused_by` the instance admin (visible to workspace admins as "Draqen operator"). Read atom `instance.audit.read`.
- **Atoms:** `instance.console.access`, `instance.workspace.manage`, `instance.settings.manage`, `instance.plan.assign`, `instance.license.manage`, `instance.health.read`, `instance.user.manage`, `instance.audit.read` (catalogue) and `instance.voucher.manage` (addendum). Atoms are never stored in `role_permissions`, blueprints or imports.

## 18. Invariants and business rules
| # | Rule | Enforced |
|---|---|---|
| I1 | Every tenant table has RLS-STD; composite FKs keep children in tenant; log tables use logical refs (section 0) | DB + migration lint (fails on tenant table without policy) |
| I2 | A rule cannot be enabled while `pause_reason` is set; `plan_limit` pauses clear automatically at period roll-over or when the plan raises the limit (never silent: admins notified at 80 % and 100 %) | service + monthly job |
| I3 | Loop guard: run allowed only if `chain_depth < max_chain_depth` and `(chain_id, rule_id)` unseen; events produced by a `rule` actor are ignored unless `allow_rule_origin_events` | service (atomic insert in `rule_chain_visits`) |
| I4 | Published rule definition must validate against registry schemas, `actions <= rules.actions_per_rule`, `delay <= max`, every reference exists, run-as permissions subset of owner permissions at publish | service at publish |
| I5 | Rule quota counts every evaluation (matched or not) exactly, in the same transaction as the consumer inbox rows; dry-run/test, gate checks, loop-blocked attempts and delay re-checks are free; no sampling (3.5.1) | service + `usage_counters` metric `rule_evaluations` |
| I6 | Delay resume re-checks conditions when `recheck=true`; subject deleted/archived or rule disabled cancels the delay | resume worker |
| I7 | `include_internal` requires `webhook.internal.enable` and writes an audit row in the same transaction | service + trigger on `webhooks` (raises if the audit row is missing) |
| I8b | A webhook without `include_restricted` never receives an event whose subject (or parent issue) has a `security_level_id`; with it, only while the enabler can see the level; `include_restricted` writes an audit row in the same transaction | service (fan-out) + trigger like I7 |
| I8 | Webhook payload for `include_internal=false` is built from the customer-visible projection; internal comments and customer-hidden fields never enter `webhook_deliveries.payload` | service (single projection function used by fan-out) |
| I9 | Secrets are never persisted outside `*_enc` envelope columns; API serialisers have no field for them (compile-time test) | code + schema test |
| I10 | `audit_log` rows are append-only; chain updated only via `audit.write()`; deletion only by prefix purge after anchoring | DB triggers + grants |
| I11 | Outbox row is written in the same transaction as the change; relay is at-least-once, consumers dedupe by event `id` | DB tx + consumers (`ON CONFLICT DO NOTHING` on deterministic ids) |
| I12 | Notifications for customers are limited to `visibility='customer'` rows and `notification_types.customer_visible` | service + query predicate |
| I13 | Locked notification prefs cannot be changed by lower scopes | service + check constraint on `set_by_type` |
| I14 | Import with `bypass_gates` requires `import.bypass_gates`, `path='private_fast'`, and emits `gate.bypassed` plus the AU row of `import_job.created` | check constraint + service |
| I15 | Import rollback refuses entities whose `version` moved on since `version_at_import` unless forced (audited) | service |
| I16 | A field belongs to one enabled sync field set per connector | service + test |
| I17 | Entitlement check precedes every gated create/enable path; counts (integrations, webhooks, rules) read effective limits | service |
| I18 | Export schedules deliver only to `export_allowed_recipients` | service at save and at run |
| I19 | Queries not safe at 1M issues / 10M events: audit `ILIKE` over `before/after` (not offered; search covers action/actor/target only); `count(*)` on notifications (badge uses `inbox_counters`); unbounded `rule_runs` global history beyond 90 days (partition pruning by date filter required, API forces a date window) | design |
| I20 | `sync_id` comes only from `next_sync_id()` inside the business transaction; no global sequence, no identity column on `outbox`/`change_log`/`jobs` (R7) | function + migration lint (fails on `GENERATED ... AS IDENTITY` / `nextval` in platform tables) |
| I21 | Gates and validators run in the issue transaction and roll it back (`422 gate_failed`); rules run only from the outbox after commit (R11); the `events-rules` consumer re-reads current state under the per-issue lock | 02/03 service + consumer |
| I22 | An event type written to `outbox` or `audit_log` must exist in `catalogs/events.md` or an addendum; a CI test compares emitted names to the generated registry | CI test |
| I23 | Entitlement keys used in code must exist in `feature_registry` (canonical or alias); unknown keys fail closed | `entitlements.Has` + CI test |
| I24 | Exactly one `workspace_plans` row per workspace; `workspaces.plan` does not exist (R8) | PK + 01 migration |

## 19. Example rows / seed data

### 19.1 Blueprint seeds (applied by the `AutomationSeeder` hook called from blueprint apply, domain 03)
| Blueprint | Seeded here |
|---|---|
| **Software team** | rules (kind `system`, enabled): `parent_done_when_children_done`, `pr_opened_in_review`, `pr_merged_code_merged`; `git_status_mappings`: `pr_opened -> Code Review`, `pr_merged -> Code Merged` (never_backwards, respect_gates) created disabled until a git integration exists; `retention_policies`: defaults only; no channel routes |
| **Support** | rules: `reopen_on_customer_reply`, `escalate_on_sla_breach` (notify team lead), `close_stale_waiting_on_customer` (schedule daily, `P7D`, delay-free), `notify_on_high_priority`; workspace `notification_prefs` rows (written from the blueprint `notifications` part, event `notification_default.updated`) locking `sla_breach` inbox+email (`locked_by_admin=true`); `export_allowed_recipients` empty |
| **Blank** | nothing; engine defaults only (`notification_types` defaults apply, no rules) |
All seeded rules are ordinary rows (editable, copy semantics, workspace owns them after apply).

Seed rule JSON (`pr_merged_code_merged`, generated from the mapping row):
```json
{ "v": 1,
  "trigger": { "type": "git_pr_event", "filters": { "pr_event": { "eq": "merged" } } },
  "steps": [
    { "id": "c1", "kind": "condition", "on_false": "stop",
      "filter": { "status": { "category": { "in": ["unstarted", "started"] } } } },
    { "id": "a1", "kind": "action", "type": "issue.set_fields", "on_error": "stop",
      "params": { "status": { "id": "<code_merged_status_id>" }, "respect_gates": true, "never_backwards": true } }
  ],
  "layout": null }
```
Seed rule JSON (`parent_done_when_children_done`):
```json
{ "v": 1,
  "trigger": { "type": "issue_status_changed", "filters": { "to": { "category": { "eq": "completed" } } } },
  "steps": [
    { "id": "c1", "kind": "condition", "on_false": "stop", "filter": { "parent": { "null": false } } },
    { "id": "c2", "kind": "condition", "on_false": "stop",
      "filter": { "parent": { "children": { "every": { "status": { "category": { "in": ["completed", "canceled"] } } } } } } },
    { "id": "a1", "kind": "action", "type": "issue.cascade", "on_error": "stop",
      "params": { "target": "parent", "set": { "status": { "category": "completed" } } } }
  ],
  "layout": null }
```

### 19.2 Example `sync_connectors` row (Linear one-way in during cutover)
```json
{ "name": "Linear DQ cutover", "system": "linear", "direction": "in", "status": "active",
  "conflict_policy": "source_wins", "origin_tag": "sync:linear:k3f9",
  "config": { "v": 1, "scope": { "teams": [ { "draqen_team_id": "0194c0de-0000-7000-8000-00000000a001", "external": { "team_key": "DQ" } } ] },
              "inbound": { "webhooks": true, "polling_fallback": true, "attachments": true },
              "outbound": { "create": false, "update": false, "comment": false },
              "mappings": { "users": { "match": "email", "unmapped": "placeholder" } },
              "link_policy": { "apply_migrated_label": true } },
  "cursor": { "v": 1, "updated_after": "2026-11-16T08:00:00Z" }, "poll_interval_s": 300 }
```

## 20. Requests to other domains
Only what is still open after reconciliation; accepted/rejected requests *received* are in `## Resolved requests` (section 23). Verified against the owners' files on Nov 16.
| To | Table / item | Change | Reason |
|---|---|---|---|
| 01 | workspace bootstrap | call `platform.InitWorkspace(ws, plan_key, source)` which inserts `workspace_plans` and `workspace_sync`, seeds `notification_prefs` defaults and `retention_policies` defaults rows are NOT created (missing row = default) | R8, R7 |
| 01 | seats | expose `identity.count_seats(ws)` (`workspace_members.counts_as_seat` joined to `users.kind='human'`, D-identity-2); 06 writes the `seats_active` gauge from it and enforces `members.max` through it | one seat definition |
| 01 | `member.placeholder_created` / `member.placeholder_claimed` | emitted by 01's membership service in the same transaction as the `import_placeholder_users` insert/claim; 06 supplies the row ids (`reassign_user` hook for `import_placeholder_users` listed in section 26) | catalogue 3.21 owner is `identity` |
| 02 | event emission | use the platform helper `events.Emit(tx, ...)`: it calls `next_sync_id()` once per transaction, writes `outbox` + `change_log`, and 02 copies `sync_id`/`seq` into `issue_events` | R7, events 1.1 |
| 02 | files | on file add/remove call `usage.Add(ws, 'storage_bytes', +/-n)` in the same transaction (gauge, nightly recompute) | storage limit |
| 03 | `settings` | none open (keys accepted in 03 3.29.1) | |
| 04 | none open | | |
| 05 | event names | `sla.*` events listed in 05 section 10 vs catalogue `issue_sla.*`: 06 consumes only the catalogue names (`issue_sla.at_risk` -> trigger `sla_warning`, `issue_sla.breached` -> `sla_breached`, `issue_sla.set` -> `IssueSLA/set`); 05 resolved this in its own Resolved requests | single vocabulary |
| 01 | seat events | emit `member.joined`, `member.suspended`, `member.reactivated`, `member.removed`, `member.type_changed` with `member_type` and `counts_as_seat` in the same transaction; keep `identity.count_seats(ws)` by member type | `seat.changed`, `billing_events`, snapshots |
| 01 | SAML | store SP/IdP certificate material through `managed_secrets` (`owner_ref = auth_realm:{id}`), not in `auth_realms` columns; call `secrets.rotate` API | 5.4 |
| 01 | instance realm | `auth_realms` row for `instance` (workspace_id null, MFA mandatory) used by `instance_admins` | 17.3 |
| 02 | event envelope | include `security_level_id` of the subject issue in the outbox envelope (comments/attachments/worklogs inherit) so webhook, notification and Slack fan-out filter without a join | S1, 4.1, 7.2 |
| 02 | files | `files`/`attachments` `importance`, `marked_by_id`, `marked_at` and `purge_fn` for `retention.purge_not_important`; storage counter decrement on purge | 14.4 |
| 03 | settings | register `retention.notification_days` (60), `retention.email_raw_days` (180), `rules.leads_can_manage`, `seat_policy` mirror | 24.6 |
| 05 | `email_messages` | `importance`, `marked_by_id`, `marked_at`, `purge_fn` as above | 14.4 |
| 05 | notification type spelling | 05 Registry contributions says `sla_breached`; the catalogue type is `sla_breach` (06 uses the catalogue) | alias only |
| 01 | `workspaces.legal_hold boolean not null default false` | F22 D-F22-3: purge jobs read it and skip held workspaces; set only through the instance console (`instance.workspace.manage`) | 14.2 |
| 05 | `customer_events` | F14 Activity tab reads this catalogue store; 05 owns it (same pattern as 04 `planning_events`), fed by an outbox consumer; 06 has no generic event store | 27.3 |
| 03 | settings keys read by 06 | `notify.email_grace_seconds` (120), `notify.push_grace_seconds` (15), `notify.group_mention_cap` (200), `notify.storm_threshold` (30 per user per 5 min), `rt.sse_enabled`, `rt.poll_interval_ms`, `sync.bootstrap_days` (F17-R8) | 24.6 |

## 21. DECISIONS-NEEDED
Each choice below is already implemented in the schema with the recommended default.

| ID | Question | Options | Recommended default (used) | Impact if wrong |
|---|---|---|---|---|
| D-auto-1 | **RESOLVED (Nov 16/17 interview): (a) every evaluation counts**, including non-matching; dry-run/test runs and gate checks stay free; old limits kept (D-auto-1b) with a usage meter and warnings at 80 % and 100 % (risk noted: Free and Pro may exhaust quickly; revisit before launch) | was: (a) every evaluation; (b) matched executions; (c) actions executed | (a), see 3.5.1 | limits are data, no migration to change |
| D-auto-2 | Where does the live rule definition live: copy in `rules.definition` or only in `config_versions`? | (a) copy in `rules` + history in `config_versions`; (b) only `config_versions` | (a): dispatch needs no extra join and stays fast | (b) saves duplicate storage but adds a join on the hottest path |
| D-auto-3 | Which evaluations are persisted in `rule_runs`? | (a) all; (b) only executions + failures; (c) b plus no-match when `debug_until` | (c); "why did it not run" explainer re-evaluates on demand against the retained event; gate passes and failures are never in `rule_runs` (failures are `gate.failed` outbox events); `rule_run.completed` is emitted only for persisted runs | (a) would multiply write volume by rules x events; (b) loses explainer history during debugging |
| D-auto-4 | Audit hash chain granularity and purge | (a) one chain per workspace, row-lock serialised, prefix purge after anchor; (b) one global chain; (c) per-batch Merkle roots | (a) | (b) serialises all tenants; (c) more complex verification. Revisit if audit write rate > ~50/s per workspace |
| D-auto-5 | Rate-limit bucket store | (a) Postgres UNLOGGED + in-instance batching; (b) Redis/ElastiCache; (c) DynamoDB | (a): no extra infra (ADR-011 sec 7) | accuracy bound ~ instances x 1 s of traffic; move behind the `RateLimiter` interface to (b) if multi-instance burst accuracy matters |
| D-auto-6 | Embedding dimension and scope | (a) halfvec(1024), issues/docs/KB/customer requests only; (b) vector(1536/3072), comments too | (a) | changing dims later needs re-embed + new column/index; comments add ~10M vectors per big workspace |
| D-auto-7 | **RESOLVED (Nov 17): read notifications 60 days (setting `retention.notification_days`), unread 365 d, admin-configurable; admins/users may mark items "not important" and run "delete not important" (job `retention.purge_not_important`, preview of bytes freed, `keep` exempt, audited, atom `retention.cleanup`)** | was: (a) 90/365; (b) keep all; (c) 30 d | 60 d read (answer) | see 14.4 |
| D-auto-8 | Retention vs partitions | (a) drop partitions at instance-max retention and apply shorter per-workspace retention by batched DELETE; (b) partition per workspace; (c) lowest common retention | (a) | (a) leaves dead tuples until vacuum; (b) explodes partition count |
| D-auto-9 | Secret storage | (a) KMS envelope encryption in DB columns (`*_enc`); (b) AWS Secrets Manager per secret | (a): cheap, works on-prem with local KEK, one code path | (b) costs per secret per month and breaks on-prem parity; rotate by re-wrapping DEKs |
| D-auto-10 | Outbox retention and ordering | (a) drop daily partitions 7 d after relay (events.md D-evt-9), per-`ordering_key` order by `(sync_id, seq)`; (b) delete relayed rows after 24 h | (a) (changed from the earlier draft to match the catalogue) | (b) smaller table but no replay window for non-issue events |
| D-auto-11 | **RESOLVED (Nov 16): auto-disable after retries plus consecutive failures (5 exhausted deliveries), owner notified, one-click re-enable** | was: (a) 5; (b) 10; (c) 72 h | (a) as answered | `webhooks.auto_disable_after` is data |
| D-auto-12 | Placeholder users: real `users` rows (status `placeholder`) or separate table | (a) real rows + `import_placeholder_users`; (b) separate table, nullable FKs | (a): all FKs (assignee, author) work unchanged; merge = reassign job | (b) forces nullable user columns everywhere |
| D-auto-13 | **RESOLVED (Nov 17): unspecified plan numbers follow Linear's structure** (`16-editions-and-plans.md` "Linear-aligned plan limits"); billing counts unsuspended users; proration true-ups monthly. Where no Linear number exists, paid plans are unlimited bar the technical caps, Free keeps the earlier `*` numbers | was: proposals marked `*` | section 25 rebuilt from 16 | purely commercial; data update in `plan_entitlements` |
| D-auto-14 | Storage metering method | (a) incremental on file add/remove + nightly recompute; (b) recompute only; (c) S3 inventory | (a) | (b) lag up to a day for limit enforcement; (c) complexity |
| D-auto-15 | Translation cache privacy | (a) store translated text keyed by hash only, 90-day idle expiry, per-workspace; (b) no cache | (a); toggle `translation_settings.cache_idle_days` (0 = off) | (b) multiplies provider cost; stored translations are customer content, so retention matters for regulated tenants |
| D-auto-16 | Outbox `idempotency_key` uniqueness across daily partitions | (a) unique per partition + producer-side dedupe (version-bearing keys, `idempotency_keys` claim for external ids, timer events use the due time as `created_at`); (b) one global unique index (impossible with partitioning); (c) unpartitioned outbox with DELETE | (a) | (c) bloat at 10 events/issue; (a) leaves a theoretical cross-midnight duplicate which consumers dedupe by event id anyway |
| D-auto-17 | Catalogue says `rule_run.completed` is emitted "matched or not" | (a) emit only for persisted runs (matched, or debug/dry run); (b) emit for every evaluation | (a) (keeps D-auto-3) | (b) multiplies outbox and analytics rows by rules x events; the explainer then has no "no_match" history without `debug_until` |
| D-auto-18 | Entitlement namespace and plan-matrix deltas versus `16-editions-and-plans.md` | (a) one canonical namespace = catalogue 1.7 names + `<area>.<limit>` limits, aliases for other spellings, matrix in section 25 with flagged deltas; (b) each domain keeps its own keys | (a) | (b) breaks the single `entitlements.Has` check and the license file keys; deltas to 16 (scheduled exports on Plus, custom field technical cap 200, `access_tools` on Plus) need your confirmation |
| D-auto-19 | `deleted_items` retention policy versus settings key `issues.trash_retention_days` (02/03) | (a) setting is the single source, retention page reads and writes it; (b) `retention_policies` row, setting only a default | **(a) (S13)**: the setting is the workspace-facing value, `retention_policies` reads it, per-team override = team-scope setting | (b) two places to edit the value |
| D-auto-20 | Voucher stacking and interaction with seat policy | (a) one active voucher per workspace plus any `manual` discount; (b) stack unlimited; (c) best-of | (a): redeeming a second voucher replaces the first when the new one is better, otherwise rejected; manual discounts are separate rows applied after | (b) negative invoices; commercial rule only |
| D-auto-21 | Billing provider for hosted deployments | (a) provider-agnostic mirror (`billing_provider` text), adapter per provider, first adapter chosen later; (b) hard-wire one | (a) | (b) lock-in; only the adapter changes |
| D-auto-22 | Instance admin access to tenant data (support) | (a) none in v1: metadata only; any support access is workspace-owner-granted time-boxed elevation through 01 `elevations`; (b) break-glass read | (a) | (b) weakens the "barred from tenant data" guarantee |
| D-auto-23 | **RESOLVED (owner, Nov 17, D-F25-3/4): lifecycle** trial 30 days (Enterprise), grace 30 days, then **ban**, no read-only by default; superadmin grants read-only exceptions per workspace/team/project or re-enables the account; self-hosted without a licence starts the same 30-day Enterprise trial. Ban is enforced technically only on deployments we host (`deployment_licences.ban_enforced`); customer-hosted installs fall back to Free limits (legal caveat in `DECISIONS-ANSWERED.md`) | | | |
| D-auto-24 | **RESOLVED (owner, Nov 17, D-F21-3): Jira Server/DC through both the export file and a direct REST adapter** (PAT auth); `import_jobs.source` gains `jira_server_rest`, `integrations.auth_method` gains `pat` | | | |
| D-auto-25 | **RESOLVED (owner, Nov 17, D-F21-11): two-way sync is built now and enabled for our workspace first** via `feature_flags` row `f21.sync_two_way` (workspace targeted; others one-way until soaked); `sync_connectors.direction='two_way'` refused when the flag is off for the workspace | | | |
| D-auto-26 | **RESOLVED (owner, Nov 17, D-F27-13): PNG/PDF renderer built but default off** (`instance_config` `reports.renderer_available=false`; entitlement `reports.snapshots`; meter `report_renders`) | | | |

## 22. Migration plan (module folder `db/migrations/platform/`, expand/contract; ordering across domains: after 01 and 03 core tables)
1. `0001_platform_roles_and_helpers`: roles `draqen_system`, `draqen_retention`, `draqen_reporting` (01 R-2: this domain defines `draqen_system`), `set_updated_at()`, `audit.write()` skeleton, `uuidv7()` fallback, RLS helper macro, lint that rejects sequences/identity columns in platform tables (I20).
2. `0002_instance_config_flags_registry`: `instance_config`, `feature_flags`, `plans`, `feature_registry`, `plan_entitlements` + seeds (section 25), `job_kinds` + `retention_targets` + `notification_types` seeds (section 24).
3. `0003_plans_usage`: `workspace_plans`, `workspace_entitlement_overrides`, `licenses`, `usage_counters`, `usage_events`.
4. `0004_rate_limits`: `rate_limit_buckets` (UNLOGGED), `rate_limit_overrides`, `api_usage_hourly`.
5. `0005_sync_outbox_queue`: `workspace_sync` + `next_sync_id()`, `outbox` (daily partitions), `change_log` (monthly), `consumer_inbox` (daily), `outbox_relay_state`, `jobs`, `idempotency_keys`, `daily_job_runs` + claim/relay indexes.
6. `0006_partition_machinery`: `partition_registry`, partition-creation function (monthly + daily), first partitions of each PART-M/PART-D table created with their parents in later migrations.
7. `0007_audit`: `audit_chain_heads`, `audit_log` (partitioned), triggers/grants, `audit_anchors`, `audit_verifications`, `audit_sinks`.
8. `0008_integrations_core`: `integrations`, `user_integration_accounts`, `integration_event_receipts`.
9. `0009_rules_core`: `rules`, `rule_scope_items`, `rule_references`, `rule_schedules`, `rule_chain_visits`, `rule_stats_daily`, `rule_templates` (+ seeds), `gate_types` (+ seeds; 03's `workflow_gates` FK-by-value `gate_type -> gate_types(key)` is added by 03's migration after this one).
10. `0010_rule_runs`: `rule_runs`, `rule_run_actions`, `rule_delays`.
11. `0011_webhooks`: `webhooks`, `webhook_teams`, `webhook_deliveries`, `incoming_webhook_endpoints`, `incoming_webhook_receipts`.
12. `0012_notifications`: `notification_types` (+ seed), `notifications`, `notification_deliveries`, `notification_prefs`, `notification_user_settings`, `notification_digests`, `inbox_counters`, `push_subscriptions`, `reminders`.
13. `0013_git_chat`: `git_repo_links`, `git_status_mappings`, `git_links`, `chat_thread_links`, `channel_routes`, `channel_route_targets`, `channel_route_posts` (needs 02 `issues`, 03 `statuses`).
14. `0014_retention`: `retention_policies`, `purge_runs`.
15. `0015_import_sync_export`: `import_jobs`, `import_errors`, `import_mapping_presets`, `import_created_entities`, `import_placeholder_users`, `sync_connectors`, `sync_field_sets`, `sync_errors`, `sync_conflicts`, `sync_log`, `export_jobs`, `export_schedules`, `export_allowed_recipients`.
16. `0016_translation`: `glossaries`, `glossary_entries`, `translation_providers`, `translation_settings`, `translation_cache`, `translation_usage`.
17. `0017_ai_embeddings`: `CREATE EXTENSION vector`, `ai_providers`, `embeddings` + HNSW index (built concurrently in a separate non-transactional migration).
18. `0018_contract_cleanup`: drop draft-era columns/tables from `11-data-model.md` (`rule_versions`, `webhooks.events[]`, `webhooks.team_ids[]`, `workspaces.plan` is dropped by 01's migration) after data copy; add FKs from other domains to `rules` where requested.
19. `0019_billing_vouchers`: `vouchers`, `voucher_redemptions`, `workspace_discounts`, `seat_snapshots`, `billing_events`, `subscriptions`, `invoices`; `workspace_plans` columns `seat_policy`, `seat_weights`, `billing_cycle`, `over_limit_since`; `instance_config` seed `billing.seat_policy`, `deployment.mode`; SECURITY DEFINER `billing.redeem_voucher`, `billing.preview_voucher`.
20. `0020_instance_admin_secrets`: `instance_admins`, `instance_audit_log` (monthly partitions), DB role `draqen_instance`, view `instance.workspace_summary`, `managed_secrets`, `managed_secret_versions`.
21. `0021_retention_importance_webhooks_s1`: `notifications.importance/marked_by_id/marked_at` + partial index, `retention_targets.supports_importance/purge_fn`, `purge_runs.kind`, `webhooks.include_restricted*`, `channel_route_targets.bound_security_level_ids`, `embeddings.security_level_id` (+ partial index), `usage_counters` metric rename `rule_runs` -> `rule_evaluations` (data copy, then contract), seeds of the Nov 17 matrix (section 25) and registry additions (24.1-24.5). `rule_runs.counted_toward_quota` kept (informational) for one release.
22. `0022_fdoc_requests` (expand-only, Nov 17): `jobs.dispatched_at` + index and `draqen_app` INSERT-only policy; `rule_runs` `running` status and two indexes; `webhook_deliveries.redelivery_seq`; `webhooks (workspace_id, oauth_app_id)` index; `integrations.secret_expires_at` + index; `git_repo_links.last_pr_poll_at`; `git_status_mappings.require_all_merged`; `chat_thread_messages`; `chat_conversation_refs`; `chat_thread_links` channel index; `notifications.surfaced_at` (backfill `= created_at` in 50k batches, then swap the two inbox indexes with CREATE INDEX CONCURRENTLY); `notification_user_settings.notify_own_changes`; `notification_deliveries.status` check; `change_log` `revoke` action and `security_level_id`; `import_jobs` columns; `import_created_entities` index; `sync_connectors.entity_scope`; `export_jobs` columns and kind `documents`; `audit_log` metadata index; `audit_sinks.filter_restricted`; `purge_runs` columns; `feature_registry.lock_mode`; `workspace_plans.cancel_effective_at`, `grace_days`; `usage_counters` metric check; `rate_limit_*` enum values; `api_usage_hourly.deprecated_calls`; `glossary_entries.priority`; `translation_settings.max_auto_requests_per_hour`; `translation_cache.segment_kind` + index; `mcp_settings` (tag `0300`) and `mcp_usage_log` (tag `0301`, first partitions + `partition_registry` row); registry seeds of section 24 (job kinds, retention targets, `members_all_admin`, aliases); role `draqen_bi_admin` (F23, NOLOGIN, CREATEROLE, no superuser) next to `draqen_reporting`.
46. `0046_api_review_hardening` (expand then contract, batch 15, D-01..D-10): `idempotency_keys.credential_ref` + `response_withheld` and the new primary key (backfill `credential_ref='system'` for non-http scopes and `'legacy'` for existing http rows, then swap the PK online); `oauth_auth_requests` (01 3.22a); `oauth_grants.audience` and `oauth_auth_codes.audience` (backfill `'api'`, `'mcp'` where the client is `dqc_mcp`) with the new partial unique index; `api_keys.kind='explorer'` + `session_id`; `webhook_deliveries.payload_enc|payload_kek_id|includes_internal|includes_restricted` (`payload` made nullable; backfill job encrypts old rows, then nulls `payload`); `team_key_aliases.team_id` nullable + `reserved_only|purged_at`; `issues.client_id` + `ux_issues_client_id` (CONCURRENTLY); `import_jobs.submitted_via`; `mcp_settings.dcr_enabled` dropped and `tool_allowlist` default changed; `mcp_usage_log.targets` replaced by `target_count`.

## 23. Resolved requests
Requests addressed to domain 06 (from the `Requests to other domains` sections of 01-05, from `catalogs/events.md`) and the rulings of `99-reconciliation.md` that touch this file. Verified against the owners' current files.
| From | Request | Decision | Where implemented |
|---|---|---|---|
| R7 | `workspace_sync(workspace_id, last_sync_id)` allocated in the transaction; no global sequence | **Applied** | 9.5, 9.2, 9.6, I20 |
| R8 | `workspace_plans` authoritative, `workspaces.plan` removed | **Applied** (01 accepted) | 13.4, I24 |
| R11 | Gates/validators in-transaction, rules after commit | **Applied** | 3.11, I21, decision 27 |
| R15 | Keep 03 `workflow_gates`; 06 keeps only `gate_types` | **Applied** (03 accepted, `gate_type` FK-by-value to `gate_types(key)`) | 3.11 |
| R16 | `email_suppressions` owned by 05 | **Applied**: 06 only reads it before sending (`notification_deliveries.error='email_suppressed'`) | 8.3 |
| R17 | `oauth_apps` owned by 01; `webhooks.oauth_app_id` references it | **Applied** (composite FK to `oauth_apps(workspace_id,id)`, verified in 01 3.22) | 4.1 |
| R18 | Consolidate registries | **Applied** | section 24, 25 |
| R21 | `User reference columns` section | **Applied** | section 26 |
| 01 | `users.status='placeholder'` for import placeholders | Accepted (R9) | 10.5 |
| 01 | `oauth_apps` for `webhooks.oauth_app_id` | Accepted | 4.1 |
| 01 | `permission_atoms` catalogue generator must write the 01 table (incl. `api_scope`, `is_protected`, `carrier_for`; carrier atoms `field.read`, `field.edit`, `workflow.transition.use`) | Accepted as a tooling task (`dq gen permissions`); no 06 table involved | n/a |
| 01 | `entitlements` keys `roles.custom`, `auth.realms`, `access.tools`, `members.max`, `service_desk`, `workspace.cross_company`, `api` | Accepted; canonical names `custom_roles`, `auth_realms`, `access_tools`, `members.max`, `service_desk`, `cross_company`, `api` (aliases kept) | 24.1 |
| 01 | `audit_log` for every event with level `log`/`security` | Accepted | 12.2 (action = event type) |
| 01 | `jobs` names (4.8 and registry contributions) and `identity.*` retention keys | Accepted | 24.2, 24.4 |
| 01 | instance config `cross_company_workspaces` | Accepted | 17.2 |
| 01 | `api_keys`/`oauth_*` `last_used_at` flushed by the batched writer | Accepted (01 added the columns) | 13.10 |
| 01 | auth middleware calls `entitlements` and `rate_limit` packages | Accepted | 13.5, 13.8 |
| 05 (R-2) via 01 | `draqen_system` role and SECURITY DEFINER lookups | Accepted: role defined in migration `0001`; 05/01 own the functions | 22 |
| 02 | `unique(workspace_id,id)` on `import_jobs`, `sync_connectors` | Accepted (STD token) | 0, 10.1, 11.1 |
| 02 | `sync_id_seq` global sequence, 5 s overlap window for readers | **Rejected** (R7): `workspace_sync` gives commit-ordered ids, no overlap needed | 9.5 |
| 02 | Partition management for `issue_events`; background jobs of section 9 | Accepted | 14.3, 24.2 |
| 02 | Notifications consume `issue_events` via outbox; mention fan-out reads `payload.refs.user_ids` | **Modified**: consume the catalogue envelope; mention recipients come from `CommentSnap.mention_user_ids` / `mentions` rows | 8.2 |
| 03 | Gate registry (`required_fields`, `role_in`, `pr_merged`, `comment_required`) | Accepted | 3.11 |
| 03 | Rule preset registry for blueprint `rules` | Accepted: `rule_templates.key` | 3.10, 19.1 |
| 03 | `jobs` for status deletion, field change, recompute, domain verification, draft validation | Accepted | 24.2 |
| 03 | `notification_prefs` default seeding from blueprint `notifications` | Accepted: workspace/team scope rows, event `notification_default.updated` | 19.1 |
| 03 | entitlement keys of section 9 | Accepted (03 now uses catalogue names) | 24.1 |
| 03 | audit log for config changes | Accepted (`config_version.published` etc. are AU) | 12.2 |
| 03 | outbox topic `workspace.config_changed` | **Modified**: no custom topic; `config_version.published`, `setting.updated` route to queue `events-config` (cache invalidation) | 9.2 |
| 03 | `webhooks.resource_types` must exclude config events unless `webhook.internal.enable` | Accepted trivially: config entities are not webhook resource types (events.md 7 R17) | 4.1 |
| 04 | jobs, outbox topic `analytics`, partition manager entries (`doc_updates`, `kb_search_log`, `dashboard_schedule_runs`, `daily_issue_stats`, `sla_stats_daily`, `daily_time_stats`) | Accepted: jobs in 24.2; topic = queue `events-analytics`; owners register partitions in `partition_registry` | 14.3, 24.2 |
| 04 | `embeddings` entity types `kb_article`, `document` | Accepted (already in the list) | 16.2 |
| 04 | notification types `project.update`, `view.new_match`, `doc.mention`, `doc.comment`, `release.published`, `dashboard.report` | **Modified**: mapped to catalogue types `project_update`, `view_match`, `mention`/`reply`, `release_notes`/`system_notice` (04 already uses these) | 8.1 |
| 04 | entitlement keys `docs.collab` (**Nov 19: own key again, see 13.5a and 24.1; no longer an alias of `documents`**), `kb.public_site`, `kb.translations`, `share.public_snapshot`, `reports.scheduled`, `dashboards.widget.*`, `bi.read` | **Modified**: canonical `documents`, `kb_public`, `translation`, `public_snapshot`, `scheduled_reports`, `dashboards_adv`, `bi_access` (04 already renamed) | 24.1 |
| 04 | audit share link / schedule / doc lock / KB publish | Accepted | 12.2 |
| 04 | retention entries of 04 | Accepted | 24.4 |
| 04 | `saved_views` unique + `dashboards` id for `export_schedules.source_dashboard_id` | **Modified**: `export_schedules` keep only `kind='view'`; dashboard report schedules stay in 04 `dashboard_schedules` (no duplicate scheduler) | 11.6 |
| 05 (R-8) | `integrations` types `email_inbound_imap`, `email_inbound_ses`, `email_outbound_*` | **Modified**: types stay `email_sender`/`email_inbound`; provider in `config.provider`; 05 FKs already target `integrations(workspace_id,id)` | 5.1 |
| 05 (R-8) | retention `email_raw`, `csat`, `sla_stats_daily` (single policy key `analytics.rollups`, 800 days, per 04); jobs `sla.*`, `email.*`, `csat.*`, `presence.sweep`, `customer.*`; entitlement keys | Accepted | 24 |
| 05 (R-8) | rule triggers from `sla.*` events and action `run_macro` | **Modified**: triggers `sla_warning`/`sla_breached` fed by `issue_sla.at_risk`/`issue_sla.breached`; action `run_macro` accepted | 3.1.1 |
| 05 (R-8) | `outbox` partition key support (issue id) | Accepted: `outbox.ordering_key` | 9.2 |
| 05 (R-9) | `external_refs` entity types `customer`, `customer_contact`, `customer_request` for CRM sync | **Modified**: `external_refs` belongs to 02 (R20 added the kinds); no CRM connector adapter in v1, `sync_connectors.system` is an extensible check list | 11.1 |
| 05 | `intake_sources`/`email_addresses` optional `integration_id` | Accepted (05 implemented) | 5.1 |
| events.md | `outbox(...)` daily partitions, unique idempotency key, partial index on `relayed_at IS NULL` | Accepted with one modification: uniqueness is per partition plus producer-side dedupe (D-auto-16) | 9.2 |
| events.md | `workspace_sync`, `change_log` | Accepted | 9.5, 9.6 |
| events.md | `consumer_inbox` or per-consumer unique constraints | Accepted: both (natural keys first, inbox for the rest) | 9.7 |
| events.md | `jobs(queue, workspace_id, kind, payload, run_at, group_key, attempts, state, locked_by, locked_until, idempotency_key)` | Accepted | 9.1 |
| events.md | `rule_delays.resume_at` indexed; `notifications.snoozed_until` indexed | Accepted | 3.7, 8.2 |
| events.md | `rules.next_fire_at` indexed | **Modified**: `rule_schedules.next_fire_at` (1:1 table, same semantics) | 3.4 |
| events.md D-evt-4 / 3.17 | `rule_run.completed` "matched or not" | **Modified** (D-auto-17, S11): emitted only for persisted runs (matched, `debug_until`, dry run, error); a non-persisted `skipped_no_match` evaluation emits nothing | 3.5 |
| events.md | store names `webhook_in_log`, `integration_event_log`, `sync_log`, `usage_events`, `reminders`, `integrations_health`, `daily_job_runs` | Mapped: `incoming_webhook_receipts`, `integration_event_receipts`, `sync_log` (new), `usage_events` (new), `reminders` (new), columns on `integrations` (no separate health table), `daily_job_runs` (new) | 4.5, 5.3, 11.4a, 13.9a, 8.9, 5.1, 9.9 |

### 23.0 Interview patch P06 and answers (Nov 16-17, `96-interview-patches.md`)
| From | Request / answer | Decision | Where implemented |
|---|---|---|---|
| P06.1, D-identity-2 | Vouchers, redemptions, workspace discounts; `instance.voucher.manage`; hosted only; expiry; audit | **Applied** | 13.11-13.13, 13.18, 17.3, 24.2 (`voucher.expire`), addendum |
| P06.2 | `seat_snapshots`, `billing_events`, `subscriptions` mirror (provider-agnostic), invoices read-only mirror; unsuspended users billed; proration true-ups monthly | **Applied** | 13.4, 13.14-13.17, 24.2 |
| P01.1 (01) | `counts_as_seat` for any active human; `seat_policy` | **Applied**: 06 owns the plan-level policy and snapshots, 01 supplies `identity.count_seats` and the seat query contract | 13.4, 13.14, 20 |
| P06.3, D-auto-13 | Section 25 rebuilt from 16 (Linear-aligned) for every key and plan incl. internal | **Applied** | 25, 24.1 |
| P06.4, D-auto-1/1b | Every evaluation counts, exact, free dry-run/gate checks, warnings 80 %/100 %, no silent pause, no sampling | **Applied** | 3.5.1, 13.7, 24.5, I2, I5 |
| P06.5, D-sd-11 / D-auto-7 | Importance `normal/not_important/keep`, job `retention.purge_not_important`, atom `retention.cleanup`, defaults 60 d notifications / 180 d raw email | **Applied** (files scope confirmed files only; comments/issues not markable) | 8.2, 14.1, 14.4, 24.2, 24.4 |
| P06.6 | Webhooks suppress restricted events unless `include_restricted` | **Applied** | 4.1, I8b |
| P06.7, D-perm-10 | Rule delegation `rules.leads_can_manage`, atom `rule.manage.team` | **Applied** (atom missing from the catalogue, added in addendum) | 3.1.3, addendum |
| P06.8, D-identity-5 | Secrets and certificate rotation for 01 SAML; OIDC broker needs nothing | **Applied** | 5.4, 24.2 |
| P06.9, D-auto-11 | Webhook auto-disable after consecutive failures, owner notified | **Confirmed** (no change) | 4.1 |
| P06.10 | Audit events in SIEM stream | **Applied** | 12.5 |
| P06.11 | Retention defaults 60/180 | **Applied** | 14.1 |
| P01.6 | Instance admin outside workspace roles, separate realm, barred from tenant data | **Applied** | 17.3 |
| S1 (P02/P04) | Restricted issues in notifications, channel routes, embeddings, exports, audit | **Applied** (`channel_route_targets.bound_security_level_ids`, `embeddings.security_level_id`, notification recipient predicate; exports filtered by the exporter's predicate inside `export.build`) | 7.2, 8.2, 16.2, 11.5 |
| P05.2 (05) | `email_messages.importance` markable and purged by 06 | **Accepted**: 06 registers the target and the job; 05 owns the column and `purge_fn` | 14.4 |
| P02.3 (02) | `files`/`attachments.importance` | **Accepted** (same) | 14.4 |
| D-perm-1/-6/-11/-13 | no change in 06 | n/a | |

### 23.1 Foreign-key targets verified against the owners' files (Nov 16)
| Column(s) here | Target | Owner file / section | Status |
|---|---|---|---|
| `rules.owner_id`, `webhooks.owner_id`, `*.user_id`, `*_by` user columns | `users(id)` | 01 3.2 (global table, no `workspace_id`) | ok, plain FK |
| `rules.run_as_role_id` | `roles(workspace_id,id)` | 01 3.16 (`unique(workspace_id,id)`) | ok |
| `rules.config_version_id` | `config_versions(id)` | 03 3.33 (PK `id`; no `unique(workspace_id,id)` there, so a plain FK, tenant safety by RLS and the publish path) | ok, modified (earlier request for the composite unique is dropped) |
| `webhooks.oauth_app_id` | `oauth_apps(workspace_id,id)` | 01 3.22 | ok |
| `webhook_teams.team_id`, `integrations.team_id`, `git_repo_links.team_id`, `glossaries.team_id`, `rule_scope_items` (team) | `teams(workspace_id,id)` | 01 3.12 | ok |
| `git_status_mappings.to_status_id` | `statuses(workspace_id,id)` | 03 3.2 | ok |
| `git_links.issue_id`, `chat_thread_links.issue_id`, `reminders.issue_id` | `issues(workspace_id,id)` | 02 3.6 | ok |
| `import_jobs.source_file_id`, `import_jobs.report_file_id` | `files(workspace_id,id)` | 02 3.18 (unique requested by 05 Q-6, accepted) | ok |
| `export_jobs.source_view_id`, `export_schedules.source_view_id` | `saved_views(workspace_id,id)` | 04 9.1 | ok |
| `glossaries.customer_id` | `customers(workspace_id,id)` | 05 3.2 (R14) | ok |
| `audit_log.elevation_id` | `elevations(id)` (logical, partitioned log) | 01 3.24 | ok, no FK by design |
| `external_refs.connector_id`, `external_refs.import_job_id` (02 -> 06) | `sync_connectors(workspace_id,id)`, `import_jobs(workspace_id,id)` | this file (STD token gives the unique) | ok |
| `email_addresses.inbound_integration_id` / `outbound_integration_id`, `email_domains.integration_id`, `intake_sources` (05 -> 06) | `integrations(workspace_id,id)` | this file 5.1 | ok |
| `workflow_gates.gate_type` (03 -> 06) | `gate_types(key)` FK-by-value | this file 3.11 | ok |
| `workspace_sync.workspace_id`, `workspace_plans.workspace_id` | `workspaces(id)` | 01 3.1 | ok |

## F-doc requests resolved
Requests addressed to domain 06 in section 3 ("Data" and "Requests") and the registry/rollout sections of `features/F00` to `F28`, resolved on Nov 17 against `99-reconciliation.md` and `98-decisions-register.md` (R7, R8, R18, S2, S12-S14, D-auto-13/18 apply unchanged). Summary: 94 requests, 74 accepted, 15 modified, 5 rejected. Section numbers refer to this file. Items for other owners are filed in section 20; settings keys owned by 03 are not redefined here.
| F-id | Request | Decision | Where | Reason |
|---|---|---|---|---|
| F00 | `jobs.dispatched_at` + partial index | Accepted | 9.1 | SQS-mode republish sweep (`tick-jobs`) |
| F00 | `jobs` RLS policy, `draqen_app` INSERT-only | Accepted | 9.1 | handlers enqueue in the tenant tx; claim stays `draqen_system` |
| F00 | `instance_config` mirror of `db.mode` | Rejected | - | env-only (`DB_MODE`), as F00 itself concludes |
| F00 | `instance_config` keys `api.entitlement_status`, `platform.hot_reload_keys` | Accepted | 17.2 | `EntitlementRequired` status code, hot reload list |
| F01 | Q8 `rate_limit_buckets` `subject_kind=identifier`, dimension `endpoint:auth.*` | Accepted | 13.8 | per-account brute-force limits |
| F01 | Q9 instance keys `auth.trusted_issuers`, `auth.break_glass_enabled`, `auth.allow_private_idp_hosts` (+ `auth.default_firebase_project`, `auth.instance_allowlist`) | Accepted | 17.2 | seeds only |
| F01 | Q10 job kinds `auth.gc_sessions`, `auth.rotate_signing_keys`, `auth.purge_tokens`, `auth.revoke_sessions_for_member`; retention keys | Accepted | 24.2, 24.4 | owner 01; retention `auth.refresh_tokens`, `auth.challenges` |
| F02 | `groups.max` limit and per-day rate class `invite` | Accepted | 13.8, 24.1 | `groups.max` already registered; class `invite` is a `rate_limit_buckets` dimension (`class:invite`) |
| F03 | job kinds `config.domain_verify_poll`, `config.blueprint_update_check`, `config.versions_prune`, `config.drafts_purge` | Modified | 24.2 | same jobs under the registered names `domain.verify_poll`, `blueprint.check_updates`, `config.prune_versions`, `config.purge_drafts` (aliases kept) |
| F03 | job kind `config.team_archive_move` | Accepted | 24.2 | new, owner 03, `jobs-bulk` |
| F03 | entitlement keys `private_teams`, `teams.max`, `sub_teams.max_depth`, `email_branding`, `blueprint_custom`, `blueprint_share`, `custom_domain`, `custom_branding`, `terminology`, `draft_publish` | Accepted | 24.1, 25 | all already registered; no new key |
| F04 | numeric limit `issues_max` (Free 250) and `issue_types_custom` | Modified | 24.1, 25 | canonical key is `issues.max` (alias `issues_max`); `issue_types_custom` exists |
| F04 | endpoint cost entries (`x-rate-limit-cost`) | Accepted | 17.2 | `instance_config.api.endpoint_limits` |
| F04 | job kind `issues.delete_cascade` | Accepted | 24.2 | owner 02, `jobs-bulk`, silent |
| F05 | entitlement limit `storage_gb` | Modified | 24.1 | alias of `storage.bytes` (bytes, not GB) |
| F05 | job kinds `files.scan`, `files.purge_orphans`, `files.purge_deleted`, `files.backfill_refs`, `issues.purge_comment_bodies`, `issuecontent.strip_stale_anchors` | Accepted | 24.2 | `files.purge_orphans` is an alias of `files.reap_orphans`; the rest are new, owner 02 |
| F05 | retention keys `comment_tombstone_days`, `file_deleted_grace_days`, `files_pending_hours` | Modified | 24.4 | aliases of `issues.comment_bodies`, `files.deleted_objects`, `files.pending_orphans` |
| F06 | job kinds of 8.9 (`status_deletion.run`, `workflow.rebind_run`, `fields.*`, `config.publish_continue`, `config.sweep_effective_cache`) on queue `jobs-interactive` | Modified | 24.2, 9.1 | kinds accepted; no `jobs-interactive` queue exists in the catalogue, the two interactive kinds run on `jobs-bulk` with priority 2 |
| F07 | Q10 `view_match` payload carries `entity_ids` (max 20) and `total` | Accepted | 24.3 | payload contract of the notification type |
| F07 | job kinds `views.match_tick`, `views.digest`, `search.prune_recents` | Modified | 24.2 | first two new (owner 04); `search.prune_recents` folds into `recents.prune` |
| F08 | R-F08-5 job `issues.rebalance_sort_keys`, `change_log.entity_type=view_user_state` | Accepted | 24.2, 9.6 | owner 02; queue `jobs-bulk` (F08 spells `dq-jobs-bulk`); `issues.validate_sort_keys` one-off added |
| F09 | job kind `me.prune_recents` | Rejected | 24.2 | duplicate of 04 `recents.prune` (same retention key `planning.recent_items`) |
| F09 | rule trigger `issue_triage_entered`, action `triage.accept`, entitlement `triage_rules` | Accepted | 3.1, 25 | trigger list now eleven ids |
| F09 | retention key `me.recent_items` (90 d / 100 rows) | Modified | 24.4 | alias of `planning.recent_items` |
| F10 | jobs of 8.7 (`planning.project_snapshots`, `planning.counter_reconcile`, `planning.auto_health`, `planning.purge_projects`, `planning.share_cleanup`) | Modified | 24.2 | mapped to `planning.snapshot_nightly`, `planning.reconcile`, `planning.purge_trash`; `planning.auto_health` and `planning.share_cleanup` new (owner 04) |
| F11 | R-F11-10 job kinds `planning.cycle_rollover`, `planning.release_move`, `planning.release_announce`, `planning.completion_items_purge` | Accepted | 24.2 | two already registered, two new |
| F11 | R-F11-11 `job.started.kind` gets `release_announce` | Accepted | 24.2, addendum 06-events | no addendum had it |
| F12 | R-F12-8 `export_jobs.kind=documents` | Accepted | 11.5 | addendum F12-events carries the enum |
| F12 | job kinds `doc.export`, `doc.purge_updates` | Accepted | 24.2 | owner 04 |
| F13 | job kinds `kb.stats_flush`, `kb.deflection_sweep`, `kb.counts_refresh` (+ spellings `kb.publish_due`, `kb.review_due_scan`, `kb.search_log_aggregate`, `kb.site_full_render`) | Modified | 24.2 | three new; the four spellings are aliases of `kb.publish_scheduled`, `kb.review_due`, `kb.aggregate_stats`, `kb.prerender` |
| F13 | plan placement `kb` Pro (catalogue 1.7) vs Plus (D-F13-1) | Accepted | 25 | Plus, as the matrix already says |
| F14 | R-F14-5 `sync_connectors.system` in (`salesforce`,`hubspot`,`generic_crm`), `entity_scope` | Modified | 11.1 | system stays an extensible catalogue (no CHECK), `entity_scope` added; no adapter at launch |
| F14 | event store `customer_events` | Modified | 20, 27.3 | not a 06 table: 05 owns it (like 04 `planning_events`); request filed in section 20 |
| F14 | job kinds `customer.arr_rebase`, `customer.counters_refresh`, `customer.domain_verify`, `customer.import_apply` | Accepted | 24.2 | new, owner 05; others already registered |
| F14 | plan placement `customers` "Pro+" | Rejected | 25 | matrix places `customers` at Plus (note 3) |
| F15 | job kinds `sla.rebase_calendar`, `sla.reconcile` | Accepted | 24.2 | new, owner 05 |
| F15 | Q-F15-8 register profile `P-SLA` | Accepted | - | no 06 table impact; profile lives in `catalogs/addenda/F15-events.md` C, webhook projection reads it |
| F15 | `sla` "Pro basic" with `sla.policies.max` Pro 3 / Plus 20, `sla.calendars.max` Pro 1 | Rejected | 25 | matrix: SLA from Plus (Linear), limits unlimited from Plus |
| F16 | F16-R4 job kinds of 8.2 and queues `email-in`, `notify-email` | Accepted | 24.2 | new: `queue.round_robin`, `desk.template_usage_fold`, `email.purge_quarantine`; `email-in` is the SES ingress queue (catalogue 5), not a `jobs.queue` value |
| F16 | plan placement `canned` Pro, `email_channel` Pro basic, `csat` | Rejected | 25 | matrix: all Plus |
| F17 | R1 `notifications.surfaced_at` and inbox indexes | Accepted | 8.2 |  |
| F17 | R2 `notification_user_settings.notify_own_changes` | Accepted | 8.5 |  |
| F17 | R3 delivery statuses `skipped_read`, `rate_limited`, `skipped_not_linked`, `skipped_expired` | Accepted | 8.3 | event enum in addendum F17-events |
| F17 | R4 `change_log.action=revoke`, `scope.prev_*` | Accepted | 9.6 |  |
| F17 | R5 `change_log.security_level_id` | Accepted | 9.6 | no index |
| F17 | R6 `notification_types.min_plan_channels` seed | Accepted | 8.1 |  |
| F17 | R8 settings `notify.*`, `rt.*`, `sync.bootstrap_days`, `retention.notification_days` | Accepted | 24.6 | owner 03, 06 reads them |
| F18 | `rule_runs.status` gets `running` | Accepted | 3.5 | sweeper job `rules.reap_stuck_runs` |
| F18 | two `rule_runs` indexes | Accepted | 3.5 |  |
| F18 | `definition` v1 additive keys (`$text` leaf, `ConditionNode.label`) | Accepted | 3.1 |  |
| F18 | dry-run rows deleted after 30 d (`rules.purge_dry_runs`) | Accepted | 3.5, 24.2, 24.4 | partition horizon stays 90 d |
| F18 | job kinds `rules.pause_for_limit`, `rules.clear_limit_pause`, `rules.reap_stuck_runs`, `rules.purge_chain_visits`, `rules.expire_delays` | Accepted | 24.2 | `tick-rule-delays`/`tick-rule-schedules` = `rules.resume_delay`/`rules.schedule_tick` |
| F19 | R-F19-1 `webhook_deliveries.redelivery_seq` | Accepted | 4.3 |  |
| F19 | R-F19-2 index `webhooks (workspace_id, oauth_app_id)` | Accepted | 4.1 |  |
| F19 | R-F19-5 `rate_limit_overrides.subject_kind=oauth_grant` | Accepted | 13.9 | CHECK only, no enforcement path at launch |
| F19 | job kinds `webhooks.suppressed_aggregate`, `webhooks.cancel_stale`, `oauth.purge`, `ratelimit.purge_idle`; seeds `api.rate_limits`, `api.endpoint_limits` | Accepted | 24.2, 17.2 | in-process flushers are not job kinds |
| F20 | Q1 `integrations.secret_expires_at` + index | Accepted | 5.1 |  |
| F20 | Q2 `git_status_mappings.require_all_merged` | Accepted | 6.2 |  |
| F20 | Q3 `chat_thread_messages` | Accepted | 6.5 |  |
| F20 | Q4 `chat_conversation_refs` | Accepted | 6.6 |  |
| F20 | Q5 `git_repo_links.last_pr_poll_at` | Accepted | 6.1 |  |
| F20 | index `chat_thread_links (workspace_id, integration_id, channel_id)` | Accepted | 6.4 |  |
| F20 | job kinds `integrations.*`, `git.*`, `chat.*` | Accepted | 24.2 | `integrations.health` = `integrations.health_check` |
| F21 | R-F21-3 `import_jobs.source_info`, `high_watermark`, `cli_origin` | Accepted | 10.1 |  |
| F21 | R-F21-4 `import_jobs.options` keys | Accepted | 10.1 | documented, validated in service |
| F21 | R-F21-5 index `import_created_entities (import_job_id, entity_type, op)` | Accepted | 10.4 |  |
| F21 | R-F21-6 `sync_connectors.config` `hold`, `loop` | Accepted | 11.1 |  |
| F21 | R-F21-7 `export_jobs.columns_hash`, `restricted_rows_excluded`, `compat` | Accepted | 11.5 |  |
| F21 | R-F21-9 job kinds `import.attachments`, `export.workspace_part`, `sync.reconcile`, `sync.webhook_register` (+ `sync.unlink_all`, `sync.health`) | Accepted | 24.2 |  |
| F21 | R-F21-10 retention target `import_source_files` | Accepted | 14.1, 24.4 | configurable, 30 d |
| F22 | R-1 audit index on `metadata.level_id` (no column) | Accepted | 12.2 |  |
| F22 | R-2 `audit_sinks.filter_restricted` | Accepted | 12.5 |  |
| F22 | R-3 `purge_runs.estimate_ack_at`, `filter`, `estimate_of` | Accepted | 14.2 |  |
| F22 | R-4 retention seeds with `supports_importance`/`purge_fn`; `legal_hold` from `workspaces.legal_hold` | Modified | 14.0, 14.2, 20 | seeds accepted; the column belongs to 01 (request filed) |
| F22 | R-8 `draqen_retention` EXECUTE on `audit.delete_prefix` | Accepted | 14.2, 12.2 |  |
| F22 | job kinds `audit.export`, `issues.apply_security_level`, `security.reconcile_levels` (`audit.verify`) | Accepted | 24.2 | `audit.verify` = `system.audit_verify`; two owned by 02 |
| F23 | R-F23-7 job kind `analytics_rebuild`, role `draqen_bi_admin` | Modified | 24.2, 22 | event kind `analytics_rebuild` maps to job `analytics.rebuild`; `draqen_bi_admin` is the provisioning role (CREATEROLE, owns schema `reporting`), the reading role stays `draqen_reporting` (S2) |
| F23 | R-F23-10 retention key `planning.bi_credentials` | Accepted | 24.4 | revoked rows 180 d |
| F24 | R1 `translation_providers.config.local_only` and keys | Accepted | 15.3 |  |
| F24 | R2 `translation_cache.segment_kind`, index on `glossary_applied` | Accepted | 15.5 |  |
| F24 | R4 `glossary_entries.priority` | Accepted | 15.2 |  |
| F24 | R5 `translation_settings.max_auto_requests_per_hour` | Accepted | 15.4 |  |
| F24 | R6 job `translation_batch` payload schema | Accepted | 24.2 | job kind `translate.batch`, event kind `translation_batch` |
| F25 | `feature_registry.lock_mode` | Accepted | 13.2 |  |
| F25 | boolean key `members_all_admin` | Accepted | 24.1, 25 | Free T, others F |
| F25 | metrics `issues_active`, `teams_active`; `usage.limit_*` resource `issues`, `teams` | Accepted | 13.7, 24.5 | event enum in addendum F25-events |
| F25 | `workspace_plans.cancel_effective_at`, `grace_days` | Accepted | 13.4 |  |
| F25 | `instance_config` seeds `billing.*`, `licence.grace_days`, `instance.id`, `deployment.mode` | Accepted | 17.2 |  |
| F25 | job kinds `billing.apply_discount`, `billing.sync_seat_quantity`, `billing.apply_downgrade`, `usage.gauges_recompute`, `plan.expiring_timer` | Accepted | 24.2 |  |
| F26 | none addressed to 06 (R-F26-1 settings are 03) | Accepted | - | nothing to do |
| F27 | `instance_settings` keys `observability.level`, `audit.anchor`, `kms.default_kek_id`, `limits.*` | Modified | 17.2 | table is `instance_config`; keys already seeded |
| F28 | R-F28-1 `mcp_settings` | Accepted | 5.5 |  |
| F28 | R-F28-2 `mcp_usage_log` | Accepted | 5.6 | 90 d partition drop |
| F28 | R-F28-3 `api_usage_hourly` shape | Modified | 13.10 | keeps the per-credential/endpoint shape; adds `deprecated_calls` |


## 24. Registry contributions (consolidated, R18)
Sources: the `Registry contributions` sections of 01 (section 12), 02 (8b), 03 (14), 04 (17b), 05 (end), plus this file, read in full (Nov 16). No item is pending (S14): kinds that the catalogue's `job.kind` enum requires but the owner did not name are registered here with the owner domain that implements them, and the owner's contribution list has been updated to match (01, 03) or accepts the registered name (02, 04). The seeds below are loaded by migration `0002` (data, no schema change to add one).

### 24.1 Entitlement keys (`feature_registry`)
Canonical grammar: boolean features = `catalogs/permissions.md` 1.7 name; limits/quotas = `<area>.<limit>` (owner's spelling kept). New keys not in 1.7 are registered in `catalogs/addenda/06-permissions.md`.
| Canonical key | Kind | Contributed by | Aliases accepted by `entitlements.Has()` |
|---|---|---|---|
| `core`, `custom_fields`, `custom_roles`, `groups`, `guest_access`, `rules`, `gates`, `customers`, `service_desk`, `sla`, `email_channel`, `canned`, `csat`, `kb`, `kb_public`, `translation`, `time_tracking`, `versions`, `roadmap`, `projects_adv`, `documents`, `dashboards`, `scheduled_reports`, `bi_access`, `share_links`, `public_snapshot`, `integrations_git`, `chat_integrations`, `api`, `webhooks`, `oauth_apps`, `mcp`, `ai`, `ai_agents`, `loops`, `audit_log`, `audit_siem`, `retention`, `export`, `export_full`, `import`, `sync_connectors`, `auth_realms`, `scim`, `draft_publish`, `config_as_code`, `blueprint_custom`, `blueprint_share`, `access_tools`, `access_reviews`, `issue_types_custom`, `workflow_custom`, `terminology`, `custom_branding`, `custom_domain`, `search_attachments`, `billing` | boolean | 1.7 names used by 01-05 | see below |
| `dashboards_adv` (04, widgets `flow`,`sla`,`customer`,`time`), `ai_byo_key` (16 "BYO key"), `email_branding` (03), `cross_company` (01), `ip_allowlist` (01 security policy; 16 SSO row), `strict_data_rules` (F17, section 32, Nov 20) | boolean (new) | 04, 06, 03, 01, 01, 06 | `dashboards.widget.flow|sla|customer` -> `dashboards_adv`; `workspace.cross_company` -> `cross_company`; `feature.email_branding` -> `email_branding`; `ai.byo_key` -> `ai_byo_key` |
| `members.max` (seats), `custom_fields.max` (200 technical cap, 03), `workflows.max`, `statuses.per_workflow.max` (30), `groups.max`, `api_keys.max_per_user`, `oauth_apps.max`, `integrations.max_count`, `webhooks.max_count`, `api.rate_multiplier`, `storage.bytes`, `export.max_bytes` | limit | 01, 03, 06 | |
| `rules.runs_per_month` (quota, metered per evaluation), `rules.actions_per_rule`, `rules.per_workspace`, `rules.max_delay_days`, `rules.limits_raisable` (boolean) | quota / limit | 06 (16 rule limits) | |
| `sla.policies.max`, `sla.calendars.max`, `email.addresses.max`, `email.custom_domains.max`, `customers.max` | limit | 05 | `feature.sla.business_hours` -> `sla.calendars.max > 1`; `feature.email_channel.custom_domain` -> `email.custom_domains.max > 0`; `feature.macros` -> `canned` (macros ship with canned, D-auto-18) |
| `translation.chars_per_month`, `ai.tokens_per_month` | quota | 06 | |
| `audit.retention_days` | limit | 06 | `audit.enabled` -> `audit_log`; `audit.siem` -> `audit_siem` |
| `teams.max`, `issues.max`, `upload.max_bytes`, `sub_teams.max_depth`, `releases.max_pipelines`, `slack.workspaces.max`, `chat.teams_tenants.max` | limit (new, Linear-aligned) | 06 (16) | |
| `admin_roles`, `private_teams`, `team_owners`, `security_levels`, `releases`, `insights`, `web_forms`, `slack_intake`, `slack.private_channels`, `chat_channel_config`, `support_integrations`, `triage`, `triage_rules`, `third_party_apps`, `domain_claiming`, `hipaa`, `custom_terms`, `uptime_sla` | boolean (new, Linear-aligned) | 06 (16), 02 (`security_levels`) | `feature.private_teams` -> `private_teams`; `security.levels` -> `security_levels` |
| `support.level`, `seat_policy` | enum (new) | 06 (16) | |
| `members_all_admin` | boolean (new) | 06 (F25) | Free T, Pro F, Plus F, Enterprise F, Internal F: Linear Free behaviour "every internal member acts as Admin"; read by the authz hook `authz.EffectiveRoleHook` (F25 RULE-30), not a role grant |
Alias table for every spelling found in 01-06 requests: `roles.custom` -> `custom_roles`; `auth.realms` -> `auth_realms`; `access.tools` -> `access_tools`; `service_desk` -> same; `feature.customers` -> `customers`; `feature.sla` -> `sla`; `feature.email_channel` -> `email_channel`; `feature.csat` -> `csat`; `integration.git` -> `integrations_git`; `feature.config_drafts` -> `draft_publish`; `feature.blueprints_share` -> `blueprint_share`; `feature.terminology` -> `terminology`; `feature.custom_domain` -> `custom_domain`; `docs.collab` -> `documents`; `kb.public_site` -> `kb_public`; `kb.translations` -> `translation`; `share.public_snapshot` -> `public_snapshot`; `reports.scheduled` -> `scheduled_reports`; `bi.read` -> `bi_access`; `export.workspace` -> `export_full`; `export.scheduled` -> `scheduled_reports`; `sso.oidc|sso.saml` -> `auth_realms` (value `oidc`/`all`); `config.draft_publish` -> `draft_publish`; `dashboards.advanced` -> `dashboards_adv`. Limits kept in settings by 04 (`dashboards.max_widgets` 30, `dashboards.max_per_user` 50, `docs.collab.max_editors` 25, `share.max_expiry_days` 365) are not entitlements; plan caps for them are `instance_config` defaults. F-doc aliases (Nov 17): `issues_max` -> `issues.max`; `storage_gb` -> `storage.bytes` (bytes); `integrations_git` stays canonical for F09/F20; `chat_integrations` for Slack/Teams cells (F17); `sla` Pro "basic" (F15) and `canned`/`email_channel` Pro (F16) and `customers` Pro (F14) are NOT aliases: the matrix (section 25) places them at Plus. `lock_mode` per key lives in `feature_registry` (13.2).

Nov 19 amendment to 24.1: **`docs.collab`** is a registered boolean key (kind boolean, contributed by 06/F12/F25); the alias `docs.collab` -> `documents` is removed; `entitlements.Has(ws,'docs.collab')` resolves override > license override > active add-on (`workspace_addons`) > `plan_entitlements` (Enterprise T, others F) > default false.

### 24.2 Job kinds (`job_kinds`)
`event_kind` = value of `job.started.job.kind` (events.md 3.23); `-` = silent maintenance. Queue names are the catalogue's. Every row names its owner domain (column `job_kinds.owner_domain`).
| Owner | Kinds | Queue | Cadence / trigger | event_kind |
|---|---|---|---|---|
| 06 platform | `event.dispatch` (Postgres-mode wrapper of one outbox row), `system.outbox_sweep` | `events-*` / `jobs-maintenance` | on relay; 1 min | - |
| 06 | `system.partitions` (monthly + daily tables incl. owners' registrations), `system.retention` (02:00 UTC), `system.change_log_purge`, `system.idempotency_purge` (10 min), `system.jobs_reaper` (1 min), `system.health` (1 min), `system.daily` (hourly driver of `tick-daily`), `system.audit_anchor` (hourly), `system.audit_verify` (on demand), `license.verify` (daily), `usage.rollover` (daily; clears `plan_limit` pauses, emits `usage.limit_cleared`), `usage.storage_recompute` (nightly), `notifications.reconcile_counters` (nightly) | `jobs-maintenance` | as listed | - (`system.audit_verify`: `audit.verified`) |
| 06 | `rules.evaluate`, `rules.resume_delay` (1 min), `rules.schedule_tick` (1 min) | `events-rules` | event / tick | - |
| 06 | `webhooks.dispatch`, `webhooks.retry_sweep` (1 min) | `events-webhooks` | event / tick | - |
| 06 | `notifications.fanout`, `notifications.snooze_wake` (1 min), `notifications.digest` (15 min), `notifications.purge` (daily; honours `importance='keep'`) | `events-notifications` / `jobs-maintenance` | | - |
| 06 | `retention.purge_not_important` (manual: estimate then execute, 14.4) | `jobs-maintenance` | admin action | `retention_cleanup` |
| 06 | `billing.seat_snapshot` (daily), `billing.proration_trueup` (monthly), `billing.sync_subscription` (provider webhook), `billing.invoice_sync` (webhook + daily), `billing.reconcile` (daily), `voucher.expire` (hourly) | `jobs-maintenance` | `tick-daily` / provider events | - |
| 06 | `secrets.rotate_due`, `secrets.expiry_warn` (daily), `secrets.refresh_idp_metadata` (daily), `secrets.purge_retired` (daily) | `jobs-maintenance` | `tick-daily` | - |
| 06 | `notifications.send_email`, `notifications.send_slack`, `notifications.send_teams`, `notifications.send_push` | `notify-email`, `notify-slack`, `notify-teams`, `notify-push` | on `notification.created` | - |
| 06 | `integrations.health_check` (5 min), `index.upsert`, `embeddings.upsert`, `embeddings.delete` | `jobs-maintenance`, `events-index` | | - |
| 06 | `embeddings.backfill`, `search.reindex` | `jobs-index` | admin action | `embedding_backfill`, `search_reindex` |
| 06 | `import.dry_run`, `import.run_chunk`, `import.rollback`, `import.placeholder_claim`, `import.purge_logs` | `jobs-import` | wizard / CLI | - (own `import_job.*` events) |
| 06 | `sync.poll` (5 min), `sync.push`, `sync.initial_import` | `events-sync`, `jobs-import` | | - |
| 06 | `export.build`, `export.schedule_tick` (5 min), `export.expire_files` | `jobs-export` | | - (own `export_job.*`) |
| 06 | `translate.batch`, `translate.cache_purge` (daily) | `jobs-translate` | | `translation_batch` |
| 01 | `identity.expire_members` (hourly), `identity.expire_assignments`, `identity.expire_elevations` (1 min), `identity.expire_invitations` (hourly), `identity.expire_access_requests`, `identity.expire_shares`, `identity.gc_challenges`, `identity.gc_users`, `identity.sweep_scopes`, `identity.access_review_run`, `identity.api_key_expiry_warning` (daily), `identity.sync_groups`, `identity.merge_members` (reassign_user, resumable), `identity.purge_workspace` (30 d after deletion request) | `jobs-maintenance` | `tick-expiry` and daily | - |
| 01 | `identity.team_archive` (catalogue enum `team_archive`; added to 01's contributions) | `jobs-bulk` | admin action | `team_archive` |
| 02 | `issues.purge_trash` (daily), `issues.expire_undo` (hourly), `issues.expire_drafts` (daily), `issues.unsnooze_triage` (1 min), `issues.thin_text_versions` (weekly), `issues.reconcile_rollups` (nightly), `issues.build_custom_indexes`, `issue_events.manage_partitions` (daily; delegates to `system.partitions`), `files.reap_orphans` (hourly), `files.scan`, `files.extract_text` | `jobs-maintenance` / `jobs-bulk` / `jobs-index` | | - |
| 02 | `issues.recompute_status_category` | `jobs-bulk` | on category change | - |
| 02 | `issues.bulk_apply`, `issues.label_delete` (names registered here for catalogue kinds `bulk_batch`, `label_delete`; 02 implements) | `jobs-bulk` | admin action | `bulk_batch`, `label_delete` |
| 03 | `status_deletion.run` | `jobs-bulk` | admin action | `status_replace` |
| 03 | `fields.convert`, `fields.backfill` | `jobs-bulk` | admin action | `field_convert`, `field_backfill` |
| 03 | `fields.recompute`, `fields.index_build`, `fields.suggest_index`, `fields.rollback_expire`, `config.validate_draft`, `config.purge_drafts`, `config.prune_versions`, `domain.verify_poll`, `blueprint.check_updates`, `settings.sync_registry`, `config.sweep_effective_cache` | `jobs-bulk` / `jobs-maintenance` / `events-config` | | - |
| 03 | `blueprint.apply` (catalogue enum `blueprint_apply`; added to 03's contributions) | `jobs-bulk` | blueprint apply | `blueprint_apply` |
| 04 | `analytics.rollup`, `analytics.rebuild`, `analytics.purge_cache`, `planning.reconcile` (hourly), `planning.cycles_tick`, `planning.snapshot_nightly`, `planning.manage_partitions`, `planning.purge_trash` (30 d), `doc.compact`, `doc.sweep_rooms`, `doc.thin_versions`, `kb.prerender`, `kb.publish_scheduled`, `kb.aggregate_stats`, `kb.review_due`, `share.snapshot`, `share.expire`, `views.poll_subscriptions`, `views.thin_versions`, `recents.prune` | `events-analytics`, `events-rollups`, `events-views`, `events-publish`, `jobs-maintenance` | | - |
| 04 | `dashboard.report` | `jobs-reports` | `tick-reports` | `report_render` |
| 04 | `planning.cycle_rollover`, `planning.release_move` (names registered here for catalogue kinds `cycle_rollover`, `release_move`; 04 implements) | `jobs-bulk` | cycle completion / admin | `cycle_rollover`, `release_move` |
| 05 | `sla.tick` (1 min), `sla.reevaluate_pause`, `sla.rebase_customer`, `email.send`, `email.imap_poll` (1 min), `email.domain_verify`, `email.sweep_retries`, `email.loop_state_cleanup`, `email.suppression_expire`, `csat.send`, `csat.expire`, `presence.sweep`, `customer.merge_finalize`, `customer.health_recompute`, `customer.demand_reconcile`, `customer.counters_reconcile`, `customer.purge` | `events-sla`, `notify-email`, `jobs-maintenance` | ticks per events.md 6 | - |
| 04 | `sla.rollup` (folds `issue_sla.*` events into 04's `sla_stats_daily`, S1; moved from 05) | `events-rollups` | event / tick | - |
| 02 | `issues.reconcile_team_counts` (S8 spike, Nov 19; 28.13.9): recomputes `team_issue_counts` and corrects drift | `jobs-bulk` | daily, class W (local `daily_hour` + hash offset), supports dry run | - |
| 05 | `sla.rebase_policy` | `jobs-bulk` | admin action | `sla_recalc` |
| 05 | `customer.merge` | `jobs-bulk` | admin action | `customer_merge` |
| 05 | `customer.visibility_recompute` | `jobs-bulk` | `customer.visibility_changed` | `visibility_recompute` |
F-doc contributions (Nov 17, resolved in the table of "F-doc requests resolved"; all `-` event_kind unless stated):
| Owner | Kinds | Queue | Cadence / trigger | event_kind |
|---|---|---|---|---|
| 01 | `auth.gc_sessions` (hourly), `auth.revoke_sessions_for_member` (event), `auth.rotate_signing_keys` (daily check), `auth.purge_tokens` (daily) | `jobs-maintenance` | | - |
| 02 | `issues.delete_cascade` (descendants above 500 rows, resumable), `issues.rebalance_sort_keys`, `issues.validate_sort_keys` (one-off, read-only), `issues.apply_security_level`, `security.reconcile_levels` (nightly), `files.purge_deleted` (daily), `files.backfill_refs` (one-off), `issues.purge_comment_bodies` (daily), `issuecontent.strip_stale_anchors` (daily) | `jobs-bulk` / `jobs-maintenance` | admin action / daily | - (`files.purge_orphans` = `files.reap_orphans`) |
| 03 | `config.team_archive_move`, `config.backfill_f03` (one-off); F06: `workflow.rebind_run`, `config.publish_continue`, `fields.recompute` (priority 2 on `jobs-bulk`) | `jobs-bulk` | admin action / publish | `workflow_rebind`, `field_recompute`, `field_index_build` for the F06 kinds that carry them |
| 04 | `views.match_tick` (event / 1 min), `views.digest` (daily and weekly), `planning.auto_health` (daily 02:00 workspace tz), `planning.share_cleanup` (daily), `planning.release_announce`, `planning.completion_items_purge` (daily), `doc.export`, `doc.purge_updates` (daily), `kb.stats_flush` (1 min), `kb.deflection_sweep` (daily), `kb.counts_refresh` (debounced 30 s), `analytics.rebuild` | `events-views`, `jobs-maintenance`, `jobs-bulk`, `jobs-export`, `events-rollups` | | `release_announce` for `planning.release_announce`; `analytics_rebuild` for `analytics.rebuild` |
| 05 | `customer.arr_rebase`, `customer.counters_refresh`, `customer.domain_verify`, `customer.import_apply`, `sla.rebase_calendar` (event kind `sla_recalc`), `sla.reconcile` (nightly 02:30 workspace tz and on re-enable), `queue.round_robin` (event), `desk.template_usage_fold` (1 min), `email.purge_quarantine` (daily, 30 d) | `jobs-bulk`, `events-sla`, `jobs-maintenance` | | `sla_recalc` for `sla.rebase_calendar` |
| 06 | `rules.pause_for_limit`, `rules.clear_limit_pause`, `rules.reap_stuck_runs` (5 min), `rules.purge_dry_runs` (daily), `rules.purge_chain_visits` (10 min), `rules.expire_delays` (hourly) | `events-rules`, `jobs-maintenance` | | - |
| 06 | `webhooks.suppressed_aggregate` (hourly), `webhooks.cancel_stale` (daily), `oauth.purge` (daily), `ratelimit.purge_idle` (hourly) | `events-webhooks`, `jobs-maintenance` | | - |
| 06 | `integrations.process_event`, `integrations.refresh_token`, `integrations.expire_prev_secret`, `integrations.rewrap`, `integrations.expiry_warn` (daily), `git.register_hooks`, `git.verify_hooks` (daily), `git.poll_checks` (2 min), `git.resync_issue`, `chat.post`, `chat.outbound_comment`, `chat.inbound_event`, `chat.send_dm`, `chat.unfurl`, `chat.audience_sweep` (15 min) | `jobs-maintenance`, `notify-slack`, `notify-teams`, `events-sync` | edge / tick | - |
| 06 | `import.attachments`, `sync.reconcile`, `sync.webhook_register`, `sync.unlink_all`, `sync.health` (via `tick-sync`), `export.workspace_part`, `audit.export` | `jobs-import`, `events-sync`, `jobs-maintenance`, `jobs-export` | | - |
| 06 | `billing.apply_discount`, `billing.sync_seat_quantity`, `billing.apply_downgrade`, `usage.gauges_recompute` (nightly), `plan.expiring_timer` (daily, emits `plan.expiring`) | `jobs-maintenance` | `tick-daily` | - |
F-doc spellings accepted as aliases: `config.domain_verify_poll` = `domain.verify_poll`; `config.blueprint_update_check` = `blueprint.check_updates`; `config.versions_prune` = `config.prune_versions`; `config.drafts_purge` = `config.purge_drafts`; `me.prune_recents`, `search.prune_recents` = `recents.prune`; `planning.project_snapshots` = `planning.snapshot_nightly`; `planning.counter_reconcile` = `planning.reconcile`; `planning.purge_projects` = `planning.purge_trash`; `kb.publish_due` = `kb.publish_scheduled`; `kb.review_due_scan` = `kb.review_due`; `kb.search_log_aggregate` = `kb.aggregate_stats`; `kb.site_full_render` = `kb.prerender`; `integrations.health` = `integrations.health_check`; `audit.verify` = `system.audit_verify`; `translation.cache_purge` = `translate.cache_purge`; `translation_batch` (job payload `{v:1, kind:"kb_article"\|"glossary_warm", article_id?, target_lang, glossary_ids?}`) = `translate.batch`; queue spellings `dq-jobs-bulk`, `dq-jobs-default` = `jobs-bulk`, `jobs-maintenance`. In-process flushers (`rules.flush_stats`, `apikeys.flush_usage`, `ratelimit.flush_usage`) are not job kinds.

05's `email.domain.verify` and `email.send` spellings in its request are normalised to `email.domain_verify`, `email.send`.

### 24.3 Notification types (`notification_types`)
Exactly the catalogue's 17 (events.md 4.2); seeded as listed (S12). Every notification type referenced by 02-05 and by the 01-06 addenda is among them (checked: addenda use only `access_request`, `system_notice`, `project_update`, `release_notes`, `none`); 05's spelling `sla_breached` is read as `sla_breach`, and no domain adds a type (D-evt-10 (a) adopted).
| Key | Category | Lockable | Customer visible | Contributing domains |
|---|---|---|---|---|
| `mention` | activity | no | no | 02, 04 (project updates, documents, doc comments), 05 (`customer.note_added`) |
| `reply` | activity | no | no | 02, 04 (doc comment threads) |
| `assignment` | activity | no | no | 02, 04 (project lead/member), 05 |
| `status_change` | activity | no | no | 02 |
| `customer_reply` | activity | no | no | 02, 05 |
| `sla_warning` | sla | yes | no | 05 |
| `sla_breach` | sla | yes (seeded locked by the Support blueprint) | no | 05 (spelled `sla_breached` in 05) |
| `rule_notice` | automation | no | no | 06 |
| `system_notice` | system | yes | no | all (jobs, imports, exports, config, webhooks, SLA overrides, bounces, CSAT low score) |
| `access_request` | system | yes | no | 01 |
| `project_update` | activity | no | no | 04 (`project_update.created`, project status/health/dates/dependency events, addendum `milestone.reached` via counters only) |
| `view_match` | activity | no | no | 04 (`view.new_match`); payload carries `entity_ids` (at most 20) and `total` (F07-Q10) |
| `reminder` | activity | no | no | 06 |
| `ticket_reply`, `ticket_status`, `ticket_survey` | customer | no | yes | 02, 05 |
| `release_notes` | customer | no | yes | 04 (`release.notes_published`; addendum `release.notes_announced` for the Slack/Teams/email announcement) |
F-doc check (Nov 17): F00-F28 add no notification type (F05, F08, F09, F14, F15 state it; F07 uses `view_match`, F13/F14 use `system_notice`); the F17 channel gating is `notification_types.min_plan_channels` (8.1).

### 24.4 Retention keys (`retention_targets`)
`C` = configurable per workspace through `retention_policies` (admin-data retention page); `S` = fixed system rule (job), shown read-only; `T` = backed by a settings key in 03. Defaults as contributed.
| Owner | Keys (default) | Mode |
|---|---|---|
| 06 | `deleted_items` (30 d; effective value for `issues.trash`, `planning.trash`, 05 `*_deleted`; see D-auto-19), `closed_issue_archive` (off), `rule_runs` (90 d), `webhook_deliveries` (30 d), `incoming_webhook_receipts` (30 d), `notifications_read` (60 d, T `retention.notification_days`), `notifications_unread` (365 d), `export_files` (7 d), `audit_log` (plan), `import_logs` (180 d), `sync_errors` (90 d), `translation_cache` (90 d idle), `channel_route_posts` (180 d), `jobs` (1 d / 14 d) | C |
| 06 | `outbox` (7 d after relay), `change_log` (30 d), `sync_log` (30 d), `integration_event_receipts` (14 d), `consumer_inbox` (3 d), `idempotency_keys` (24 h), `usage_counters` (25 months), `api_usage_hourly` (35 d), `rule_delays_resolved` (30 d), `audit_verifications` (2 y), `reminders` (90 d after fired), `notification_digests` (90 d) | S |
| 01 | `identity.invitations` (180 d), `identity.access_requests` (2 y), `identity.elevations` (2 y), `identity.role_assignments` (2 y), `identity.view_as` (1 y), `identity.api_keys` (1 y), `identity.sessions` (90 d), `identity.shares` (1 y), `identity.access_reviews` (2 y, up to 7 y), `identity.users_gc` (180 d) | S, `identity.access_reviews` C |
| 02 | `issues.trash` (alias of `deleted_items`), `issues.undo_entries` (24 h), `issues.drafts` (30 d), `issues.text_versions` (thinning), `issue_events.detach` (off; C), `issues.comment_bodies` (30 d after delete), `files.deleted_objects` (7 d), `files.pending_orphans` (24 h), `external_refs.old_key` (1 y after purge) | S (T for trash), `issue_events.detach` C |
| 03 | `config.drafts` (30 d), `config.versions` (last 50 + 12 months), `config.status_deletion_plans` (2 y), `config.field_change_jobs` (1 y), `config.field_change_backups` (until rollback window ends) | S |
| 06 / F12 | `workspace_addons` (life of workspace; history in audit logs), `docs_editor_seconds` counter rows (`usage_counters` 25 months) | S |
| 04 | `planning.events` (keep), `planning.trash` (30 d, alias `deleted_items`), `planning.project_snapshots` (active + 2 y), `planning.cycle_completion_items` (30 d), `planning.share_links` (90 d after expiry), `planning.view_versions` (50 or 30 d), `planning.view_subscription_seen` (90 d), `planning.recent_items` (100 per user, 90 d), `planning.recent_searches` (20 per user), `planning.dashboard_schedule_runs` (90 d), `planning.report_files` (30 d), `analytics.rollups` (800 d; covers `sla_stats_daily`), `docs.updates` (24 h after snapshot), `docs.snapshots` (newest 2), `docs.versions` (7 d all, 90 d daily, then monthly), `kb.articles_trash` (90 d), `kb.search_log` (180 d), `kb.feedback` (2 y), `kb.deflections` (365 d) | S |
| 05 | `email_raw` (**180 d**, T `retention.email_raw_days`; alias `email.raw_retention_days`; markable `importance`), `email_quarantine` (30 d), `csat_survey` / `csat_response` (2 y), `customer_merges` (1 y), `sla_overrides` (2 y), `template_usage_daily` (400 d), `customers_deleted` / `customer_requests_deleted` / `customer_notes_deleted` (30 d, alias `deleted_items`), `email_suppressions_released` (1 y), `holidays_past` (5 y), `email_loop_state` (24 h) | S (`email_raw` T) |
| F-docs | F01 `auth.refresh_tokens` (30 d after expiry), `auth.challenges` (1 d after expiry); F05 aliases `comment_tombstone_days` = `issues.comment_bodies`, `file_deleted_grace_days` = `files.deleted_objects`, `files_pending_hours` = `files.pending_orphans`; F07/F09 aliases `me.recent_items` = `planning.recent_items`, `recent_searches` = `planning.recent_searches`, `saved_view_subscription_seen` = `planning.view_subscription_seen`, `views.versions` = `planning.view_versions`; F18 `rules.dry_runs` (30 d, rows with `is_dry_run`, job `rules.purge_dry_runs`); F21 `import_source_files` (30 d after job finish, `files.purpose='import'`, **C**); F23 `planning.bi_credentials` (revoked rows 180 d); F28 `mcp_usage_log` (90 d, partition drop) | S (`import_source_files` C) |

### 24.5 Usage counters (`usage_counters.metric`)
| Metric | Kind | Written by | Limit key | Event resource |
|---|---|---|---|---|
| `rule_evaluations` | counter | 06 rule engine (every evaluation, exact path 3.5.1; dimension `rule:{id}` per rule) | `rules.runs_per_month` | `rule_runs` |
| `seats_billed` | gauge | 06 `billing.seat_snapshot` (policy-weighted billable seats) | `members.max` (when not unlimited) | `seats` |
| `translation_chars` | counter | 06 translation | `translation.chars_per_month` | `translation_chars` |
| `ai_tokens_in`, `ai_tokens_out` | counter | 06 AI | `ai.tokens_per_month` (sum) | `ai_tokens` |
| `docs_editor_seconds` | counter (Nov 19) | F12 collab server/Lambda: seconds each editor connection spends in a room with write rights, flushed with the usual buffer (dimension `room:{document_id}` rolled up per month by `usage.rollup`); shown as editor-hours | none (informational for the `docs_collab` add-on; never blocks) | `docs_editor_hours` (no limit events) |
| `storage_bytes` | gauge | 02 files (requested) | `storage.bytes` | `storage_bytes` |
| `seats_active` | gauge | 01 (`identity.count_seats`) | `members.max` | `seats` |
| `api_requests`, `api_cost` | counter | 06 rate limiter | `api.rate_multiplier` (rate, not monthly) | `api_requests` (no event for cost) |
| `webhook_deliveries` | counter | 06 | `webhooks.max_count` is a count, not this metric; informational | `webhooks` |
| `emails_sent` | counter | 05 (`email_message.sent`) | none (rate limits are 05 settings) | none |
| `export_bytes` | counter | 06 | `export.max_bytes` per file | `exports` |
| `issues_created` | counter | 02 (requested) | none (analytics/billing insight) | none |
| `issues_active` | gauge | counts non-deleted issues **including archived** (D-F25-9); 02 (incremental on create/delete/restore, not on archive/unarchive) plus 06 `usage.gauges_recompute` (nightly) (F25) | `issues.max` | `issues` |
| `teams_active` | gauge | 03/01 (incremental) plus `usage.gauges_recompute` (F25) | `teams.max` | `teams` |
Pending: none. F-docs (Nov 17) add only `issues_active` and `teams_active`; MCP calls are itemised in `mcp_usage_log` (5.6), not in counters; 04's `docs.collab.max_editors` (now `docs.collab.max_editors_per_room`) is a settings cap, not a counter.

### 24.6 Settings keys read by this domain (registered in 03 `setting_defs`)
Nov 20 (section 32): `security.strict_data_rules`, `security.strict_local_storage`, `security.strict_key_rotate_days`, `sync.at_rest_encryption` (policy owner 06/F17, client owner F26).
`retention.notification_days` (60), `retention.email_raw_days` (180, owner 05), `security.admins_see_all` (read by 06 only for audit wording), `rules.leads_can_manage` (team, false; gates atom `rule.manage.team`, 3.1.3), `rules.default_max_chain_depth` (5), `rules.max_delay_days` (30; plan cap `rules.max_delay_days`), `notifications.default_group_by_issue` (true) (all accepted by 03 3.29.1). Instance config keys (this domain): section 17.2 seed list. F17-R8 (owner 03, read by 06): `notify.email_grace_seconds` (120), `notify.push_grace_seconds` (15), `notify.group_mention_cap` (200), `notify.storm_threshold` (30 per user per 5 min), `rt.sse_enabled` (true), `rt.poll_interval_ms` (750), `sync.bootstrap_days` (90).

## 25. Plan x entitlement matrix (seed of `plan_entitlements`), rebuilt from `16-editions-and-plans.md` (Nov 17, P06.3)
Source of truth: `16-editions-and-plans.md` (first plan table, "Rule limits", "Seats and discounts", "Linear-aligned plan limits", read Nov 17). Plan mapping: Free = Linear Free, Pro = Linear Basic, Plus = Linear Business, Enterprise = Enterprise, `internal` = our own company (all features, no limits except `billing`). One row per entitlement key of `feature_registry` for **every** plan, so no key relies on `default_value`. `T` = true, `F` = false, `null` = unlimited, numbers are limits (bytes, counts, days), quoted values are enums. `*` = earlier Draqen proposal or decision kept where Linear is silent or differs (the earlier decision stays, per 16), `Δ` = differs from the earlier draft of this matrix or from 16's first table (listed under the table). Missing row = `feature_registry.default_value` (false/0, fail closed).

| Key | Free | Pro | Plus | Enterprise | Internal | Source / vs 16 |
|---|---|---|---|---|---|---|
| **Core and structure** | | | | | | |
| `core` | T | T | T | T | T | all plans |
| `admin_roles` | T | T | T | T | T | Linear: admin roles included (built-in roles; 16 row 1) |
| `members_all_admin` | T | F | F | F | F | F25 (RULE-30): Linear Free, every internal member acts as Admin; authz hook, not a role grant; lost on upgrade |
| `members.max` | null | null | null | null | null | Δ Linear: members unlimited, billing counts unsuspended users (earlier draft said 10 on Free); purchased seats in `workspace_plans.seats` |
| `teams.max` | 2 | 5 | null | null | null | Linear |
| `issues.max` | 250 | null | null | null | null | Linear; **count basis includes archived issues** (D-F25-9, differs from Linear: `deleted_at IS NULL`, archived counted); Free after cancellation: nothing deleted, creation blocked above 250 (`workspace_plans.over_limit_since`) |
| `upload.max_bytes` | 10485760 | 26214400 | 26214400 | 26214400 | 104857600 | Linear: Free 10 MB; paid up to the workspace cap (25 MB default, instance cap 100 MB, `limits.max_upload_bytes`)* |
| `private_teams` | F | F | T | T | T | Linear (Plus) |
| `team_owners` | F | F | T | T | T | Linear (Plus) |
| `sub_teams.max_depth` | 0 | 0 | 1 | 5 | 5 | D-F03-2 (Nov 17): Plus 1 level, Enterprise 5; hard cap 5 in 01 trigger/closure |
| `custom_fields` | T | T | T | T | T | 16 row 3 |
| `custom_fields.max` | 200 | 200 | 200 | 200 | 200 | technical cap 200 (03) on every plan; D-F03-5/D-F06-6 (Nov 17): no Free/Pro-only cap beyond Linear's limits |
| `custom_roles` | F | F | T | T | T | 16 row 4 (Draqen-specific, from Plus) |
| `groups` | F | F | T | T | T | with custom roles |
| `groups.max` | 0 | 0 | 100* | null | null | 01 limit |
| `guest_access` | F | F | T | T | T | Δ Linear: guest accounts Plus+ (earlier draft: Pro) |
| `issue_types_custom` | T | T | T | T | T | D-F03-5/D-F06-6: no extra Free limit |
| `workflow_custom` | T | T | T | T | T | D-F03-5/D-F06-6: no extra Free limit |
| `workflows.max` | null | null | null | null | null | 03 technical cap only; D-F03-5/D-F06-6 |
| `statuses.per_workflow.max` | 30 | 30 | 30 | 30 | 30 | 03 technical cap |
| `terminology` | T | T | T | T | T | D-F03-5/D-F06-6: no extra Free limit |
| `security_levels` | F | F | T | T | T | S1 (not in 16; proposal: Plus, same group as private teams)* |
| **Rules, gates, loops** | | | | | | |
| `rules` | T | T | T | T | T | 16 row 11 |
| `gates` | T | T | T | T | T | 16 row 11 |
| `rules.runs_per_month` | 100 | 5000 | 50000 | 500000 | null | rule limits table; metered per **evaluation** (3.5.1) |
| `rules.actions_per_rule` | 20 | 20 | 20 | 20 | 20 | rule limits table |
| `rules.per_workspace` | 500 | 500 | 500 | 500 | 500 | rule limits table |
| `rules.max_delay_days` | 30 | 30 | 30 | 365 | 365 | rule limits table |
| `rules.limits_raisable` | F | F | F | T | T | Enterprise and Internal raisable (audited cost warning) |
| `loops` | F | F | F | T | T | Phase 4* |
| **Service desk and customers (Draqen-specific: from Plus)** | | | | | | |
| `customers` | F | F | T | T | T | 16 'defined in the earlier plan table', default placement Plus (Δ earlier: Pro basic) |
| `service_desk` | F | F | T | T | T | same |
| `sla` | F | F | T | T | T | Linear: SLAs Plus |
| `email_channel` | F | F | T | T | T | Linear: email intake Plus |
| `canned` | F | F | T | T | T | ships with service desk (macros) |
| `csat` | F | F | T | T | T | 05 |
| `sla.policies.max` | 0 | 0 | null | null | null | 05 limit; unlimited where Linear sets no cap |
| `sla.calendars.max` | 0 | 0 | null | null | null | 05 limit |
| `email.addresses.max` | 0 | 0 | null | null | null | 05 limit |
| `email.custom_domains.max` | 0 | 0 | 5* | null | null | 05 limit |
| `customers.max` | 0 | 0 | null | null | null | 05 limit |
| `kb` | F | F | T | T | T | Draqen-specific: KB from Plus |
| `kb_public` | F | F | T | T | T | knowledge-docs.md |
| `translation` | F | F | T | T | T | 16 row 14 (Draqen-specific, from Plus) |
| `translation.chars_per_month` | 0 | 0 | 1000000* | 10000000* | null | quota |
| **Planning, dashboards, releases** | | | | | | |
| `time_tracking` | F | T | T | T | T | 16 row 15 |
| `versions` | F | T | T | T | T | 16 row 15 |
| `roadmap` | F | T | T | T | T | 16 row 15 |
| `projects_adv` | F | T | T | T | T | 16 row 15 |
| `documents` | F | T | T | T | T | 16 row 15 (internal only in v1) |
| `docs.collab` | F | F | F | T | T | Nov 19 (F12 R-F12-17, F25 7.12): live co-editing; **Enterprise includes it, Free/Pro/Plus only through add-on `docs_collab`** (`workspace_addons`, 13.5a, resolver layer `source='addon'`); replaces the earlier alias `docs.collab` -> `documents`; still also needs deployment flag `features.collab` and setting `docs.collab.enabled` |
| `releases` | F | F | T | T | T | Linear: Plus |
| `releases.max_pipelines` | 0 | 0 | 15 | null | null | Linear: up to 15 Plus, unlimited Enterprise |
| `dashboards` | T | T | T | T | T | 16 row 16 basic (Δ Linear: dashboards Enterprise only; earlier decision kept for basic)* |
| `dashboards_adv` | F | F | T | T | T | 16 row 16 advanced (Linear's full dashboards = Enterprise; earlier decision kept)* |
| `insights` | F | F | T | T | T | Linear: insights Plus |
| `scheduled_reports` | F | F | T | T | T | dashboards.md |
| `bi_access` | F | F | T | T | T | dashboards.md |
| `web_forms` | F | F | F | T | T | Linear: Enterprise |
| `share_links` | F | T | T | T | T | not in 16 or Linear* |
| `public_snapshot` | F | F | F | T | T | views-search-home.md |
| `search_attachments` | F | T | T | T | T | not in 16 or Linear* |
| **Integrations, API, apps** | | | | | | |
| `integrations_git` | T | T | T | T | T | Linear: integrations included |
| `reviews` | F | T | T | T | T | F29 (Nov 18): Reviews list and in-app diff review (modes `list`, `full`); Linear does not state a plan for Diffs, Pro and above is our proposal (D-F29-2) |
| `reviews_ai` | F | F | T | T | T | F29: AI guided review and Draqen risk score (mode `full_ai`); Linear Guides are Basic and up, we start at Plus because it consumes `ai.tokens_per_month` (D-F29-2) |
| `chat_integrations` | T | T | T | T | T | Linear: Slack and Teams included |
| `integrations.max_count` | 1* | 3* | null | null | null | 16 row 17 '1 / few / all' (earlier decision kept) |
| `chat.teams_tenants.max` | 1 | 1 | 1 | null | null | Linear: Teams multiple tenants Enterprise |
| `slack.workspaces.max` | 1 | 1 | 1 | null | null | Linear: multiple Slack workspaces Enterprise |
| `slack.private_channels` | F | F | F | T | T | Linear: Enterprise |
| `chat_channel_config` | F | F | F | T | T | Linear: per-channel configuration Enterprise |
| `slack_intake` | F | F | T | T | T | Linear: Slack intake Plus |
| `support_integrations` | F | F | T | T | T | Linear: Plus |
| `triage` | T | T | T | T | T | Linear: triage included |
| `triage_rules` | F | F | T | T | T | Linear: triage rules/responsibility Plus |
| `api` | T | T | T | T | T | 16 row 18; Linear included |
| `webhooks` | T | T | T | T | T | 16 row 18 |
| `api.rate_multiplier` | 1 | 1 | 2 | 5 | 10 | Linear: 1x / 1x / 2x / 5x |
| `webhooks.max_count` | 20* | null | null | null | null | technical cap 500 per workspace |
| `oauth_apps` | T | T | T | T | T | API included on all plans |
| `oauth_apps.max` | 3* | 10* | null | null | null | 01 limit |
| `api_keys.max_per_user` | 5* | 10* | 20* | 20* | null | 01 limit |
| `mcp` | T | T | T | T | T | API included |
| `third_party_apps` | F | T | T | T | T | Linear: third-party app management Pro+ |
| `sync_connectors` | F | F | T | T | T | not in 16 or Linear* |
| `import` | T | T | T | T | T | Linear included; J5 P0 |
| `export` | T | T | T | T | T | Δ Linear: import/export included on all plans (basic view/CSV export; 16 said Plus basic) |
| `export_full` | F | F | F | T | T | 16 row 20 'full' (Enterprise) |
| `export.max_bytes` | 1073741824* | 5368709120* | 5368709120* | 53687091200* | null | per export file |
| **AI** | | | | | | |
| `ai` | F | T | T | T | T | 16 row 19 |
| `ai.tokens_per_month` | 0 | 500000* | 5000000* | 50000000* | null | quota |
| `ai_byo_key` | F | F | T | T | T | 16 'large / BYO key' (Plus proposed)* |
| `ai_agents` | F | F | T | T | T | * |
| **Security, audit, identity** | | | | | | |
| `audit_log` | F | F | T | T | T | 16 row 20 (Δ Linear: audit log Enterprise; earlier decision kept)* |
| `audit.retention_days` | 0 | 0 | 365 | 2555 | 2555 | 16 'basic / full, long' |
| `audit_siem` | F | F | F | T | T | admin-data.md |
| `retention` | F | F | T | T | T | 16 row 20 |
| `auth_realms` | "google" | "google" | "oidc" | "all" | "all" | Linear: SSO Google on all, Google + SAML Enterprise; earlier 16 decision keeps OIDC on Plus*; `all` = oidc, saml (native + broker), customer realms |
| `scim` | F | F | F | T | T | 16 row 21; Linear Enterprise |
| `ip_allowlist` | F | F | F | T | T | Linear: IP restrictions Enterprise |
| `strict_data_rules` | F | F | F | T | T | owner decision Nov 20 (D-BDB-8): Enterprise, or add-on `strict_data_rules` (13.5a) for lower plans; `lock_mode` `write_block` except that switching the policy off is always allowed |
| `domain_claiming` | F | F | F | T | T | Linear: Enterprise |
| `access_tools` | F | F | T | T | T | D-identity-4 (Plus) |
| `access_reviews` | F | F | F | T | T | * |
| `cross_company` | F | F | F | T | T | 16 row 23 (organisations inside one workspace) |
| `hipaa` | F | F | F | T | T | Linear: Enterprise (contractual flag, enables BAA terms page) |
| `custom_terms` | F | F | F | T | T | Linear: Enterprise |
| `uptime_sla` | F | F | F | T | T | Linear: Enterprise (contractual) |
| `support.level` | "community" | "email" | "priority" | "sla" | "sla" | 16 row 24 |
| **Configuration, branding, storage, billing** | | | | | | |
| `draft_publish` | F | F | T | T | T | 16 row 22 |
| `config_as_code` | F | F | F | T | T | Δ 16 row 22 'Plus': Linear-aligned section places config-as-code from Enterprise |
| `blueprint_custom` | F | T | T | T | T | * |
| `blueprint_share` | F | F | T | T | T | admin-workspace.md |
| `custom_branding` | F | T | T | T | T | * |
| `custom_domain` | F | F | T | T | T | * |
| `email_branding` | F | F | T | T | T | 03* |
| `storage.bytes` | 5368709120* | 53687091200* | 536870912000* | null | null | not in 16 or Linear* |
| `seat_policy` | "all_active_humans" | "all_active_humans" | "all_active_humans" | "all_active_humans" | "all_active_humans" | enum (`all_active_humans`,`internal_only`,`weighted`); default per 16 'Seats and discounts', the instance admin changes the row per plan; seeded into `workspace_plans.seat_policy` |
| `billing` | T | T | T | T | F | SaaS only; on-prem derived from the licence; vouchers apply to hosted deployments only |

Notes and deltas:
1. **Linear-aligned (D-auto-13):** teams 2/5/unlimited, issues 250 on Free, upload 10 MB on Free, API multipliers 1x/1x/2x/5x, members unlimited with billing on unsuspended users, and the feature placement table of 16 (private teams, guests, team owners, sub-teams, SLA, triage rules, intake, support integrations, insights, releases from Plus; dashboards-style Enterprise features, web forms, multiple Slack workspaces, private Slack channels, per-channel configuration, SAML/OIDC broker, SCIM, IP restrictions, domain claiming, HIPAA, custom terms, uptime SLA on Enterprise).
2. **Earlier decisions kept (`*`):** first plan table of 16 for custom fields caps, Draqen-specific features (service desk and KB from Plus, translation and custom roles from Plus, config-as-code and cross-company from Enterprise), integrations count 1/few/all, `auth_realms` OIDC on Plus, basic dashboards on all plans with advanced on Plus, audit log from Plus; rule limits table; sizes in this file marked `*` are proposals changeable as data.
3. **Δ from the Nov 16 draft of this matrix:** `members.max` Free 10 -> unlimited; `guest_access` Pro -> Plus; `customers/service_desk/sla/email_channel/canned` Pro -> Plus; `kb` Pro -> Plus; `config_as_code` Plus -> Enterprise; `export` Free/Pro F -> T (basic); `oauth_apps`, `mcp` Free/Pro -> T; new keys `teams.max`, `issues.max`, `upload.max_bytes`, `private_teams`, `team_owners`, `sub_teams.max_depth`, `releases`, `releases.max_pipelines`, `insights`, `web_forms`, `slack_intake`, `support_integrations`, `slack.workspaces.max`, `slack.private_channels`, `chat_channel_config`, `chat.teams_tenants.max`, `triage`, `triage_rules`, `third_party_apps`, `domain_claiming`, `hipaa`, `custom_terms`, `uptime_sla`, `support.level`, `admin_roles`, `security_levels`, `seat_policy`; `api.rate_multiplier` Internal 10.
4. **Free plan after cancellation (Linear):** nothing is deleted; creating issues is blocked above `issues.max`; members stay, and on Free all members become admins; features above Free stop working (rules pause with `plan_limit`, read access to the data stays).
5. **Rule limits** (Free 100, Pro 5,000, Plus 50,000, Enterprise 500,000, Internal unlimited) are monthly **evaluations** (3.5.1, D-auto-1b risk).
6. **Vouchers** (13.11) discount a workspace's invoice; they never change entitlement values. Licensed (on-prem) deployments read the licence `features` map key by key over these rows (13.6).
7. Deltas to propose back to 16 (D-auto-18): list the keys above as the entitlement list; Draqen-specific placement as in note 2; basic export on all plans.
8. **F-doc review (Nov 17):** requests that proposed other placements are rejected in favour of this matrix: `customers` Pro+ (F14), `sla` Pro basic with Pro limits 3 / 1 (F15), `canned` and `email_channel` Pro basic (F16), `kb` Pro (catalogue 1.7, F13 D-F13-1). F24 limits (`translation.chars_per_month` Plus 1,000,000, Enterprise 10,000,000) and F11 (`releases.max_pipelines` Plus 15) already match. New key `members_all_admin`; aliases `issues_max`, `storage_gb`.

## 26. User reference columns (R21)
Format as 01 section 11.3: `table.column | kind | discriminator | conflict / note`. Kinds: `subject`, `ownership`, `authorship`, `credential`, `attribution` (never rewritten), `pii`. Tables not listed hold no user id (policies, registries, partition/relay bookkeeping). `jsonb` values containing user ids are listed explicitly.
| Column | Kind | Discriminator | Conflict / note |
|---|---|---|---|
| `browser_store_keys.user_id` | credential | | revoke the source user's keys on merge (never repointed: a key belongs to a device of that user) |
| `browser_store_keys.revoked_by_id` | attribution | `revoked_by_type='user'` | never rewritten |
| `vouchers.created_by_id`, `instance_admins.user_id/granted_by_id`, `instance_audit_log.actor_user_id` | attribution | | instance-level, never rewritten (instance admins are not tenant users) |
| `voucher_redemptions.redeemed_by_id` | attribution | | never rewritten |
| `workspace_discounts.created_by_id` | attribution | `created_by_type` | never rewritten |
| `billing_events.user_id` | subject | | seat holder; anonymised on GDPR erase (set null, row kept for invoicing) |
| `managed_secret_versions.created_by_id` | attribution | `created_by_type` | never rewritten |
| `notifications.marked_by_id`, `webhooks.include_restricted_enabled_by_id` | attribution | | repoint to the successor like `include_internal_enabled_by_id`; enabler change re-checks level visibility |
| `purge_runs.requested_by_id` (`kind='not_important'`) | attribution | | never rewritten |
| `rules.owner_id` | ownership | | repoint (offboard moves to the successor named in the flow; rule keeps `owner_lost_at` until then) |
| `rules.created_by_id` | attribution | `created_by_type='user'` | never rewritten |
| `rules.run_as_role_id` | n/a | | role, not a user |
| `rule_scope_items.scope_id` | n/a | | team/type/project/group ids only (the `actor_group` scope is a group) |
| `rule_references.ref_id` | subject | `ref_type='user'` | repoint (rebuilt at next publish) |
| `rule_runs.actor_id`, `caused_by_actor_id` | attribution | `actor_type='user'` | immutable log, partition-dropped |
| `rule_delays.context` (jsonb `actor.id`, `trigger.*`) | attribution | | immutable snapshot, expires with the delay |
| `webhooks.owner_id` | ownership | | repoint |
| `webhooks.created_by_id`, `include_internal_enabled_by_id` | attribution | `created_by_type='user'` | never rewritten (audit evidence) |
| `webhook_teams`, `webhook_deliveries` | n/a | | no user id (payload actor snapshot is attribution inside jsonb, immutable) |
| `incoming_webhook_endpoints` | n/a | | no user id |
| `integrations.connected_by_id` | authorship | | repoint |
| `user_integration_accounts.user_id` | subject | | `dedupe_keep_target` (unique `(integration_id, user_id)`); if both linked the same external account the source link is dropped |
| `git_links.author_user_id` | attribution | | not rewritten (derived from provider login mapping) |
| `channel_routes.owner_id`, `created_by_id` | ownership / attribution | `created_by_type='user'` | repoint owner |
| `notifications.user_id` | subject | | repoint on merge (unique `(workspace_id, user_id, dedupe_key, created_at)`: `dedupe_keep_target`); deleted on offboard |
| `notifications.actor_id` | attribution | `actor_type='user'` | not rewritten |
| `notification_deliveries.user_id` | subject | | follows its notification |
| `notification_prefs.scope_id` | subject | `scope_type='user'` | `prefs_keep_target` |
| `notification_prefs.set_by_id` | attribution | | never rewritten |
| `notification_user_settings.user_id` | subject | | `prefs_keep_target` |
| `notification_digests.user_id` | subject | | pending digests of the source are dropped |
| `inbox_counters.user_id` | subject | | recomputed for the target |
| `push_subscriptions.user_id` | credential | | revoked on offboard, repointed on merge |
| `reminders.user_id` | subject | | repoint; unique open reminder per issue: `dedupe_keep_target` |
| `import_jobs.started_by_id`, `rollback_requested_by_id` | attribution | | never rewritten |
| `import_mapping_presets.created_by_id` | authorship | | repoint |
| `import_placeholder_users.user_id`, `claimed_by_id` | subject | | **hook** `platform.reassign_user_import_placeholder_users(ws, from, to)`: set `claimed_by_id`, `claimed_at`, enqueue `import.placeholder_claim` (this is the placeholder-merge path of 01) |
| `import_errors`, `import_created_entities` | n/a | | no user id (`import_created_entities.before` may contain user ids of the entity; immutable) |
| `sync_connectors.created_by_id`, `paused_by_id` | attribution | `created_by_type='user'` | never rewritten; connector owner notifications go to the current admins |
| `sync_conflicts.resolved_by_id` | attribution | | never rewritten |
| `export_jobs.requested_by_id` | ownership | | repoint (own exports); files expire in 7 d |
| `export_schedules.owner_id` | ownership | | repoint; schedule pauses if the new owner lacks `export.view` |
| `export_allowed_recipients.created_by_id` | attribution | | |
| `audit_log.actor_id`, `on_behalf_of_user_id` | attribution | `actor_type='user'` | **never rewritten** (immutable hash chain); `actor_label` is a name/email snapshot, erasure happens by retention expiry, not by rewrite |
| `audit_verifications.requested_by_id` | attribution | | |
| `workspace_entitlement_overrides.created_by_id` | attribution | | |
| `workspace_plans.updated_by_id`, `retention_policies.updated_by_id`, `purge_runs.requested_by_id`, `licenses.installed_by_id` | attribution | | |
| `glossaries.created_by_id` | attribution | `created_by_type='user'` | |
| `feature_flags.updated_by_id`, `instance_config.updated_by_id` | attribution | | instance level |
| `usage_counters.dimension`, `api_usage_hourly.user_id`, `rate_limit_buckets.subject_id`, `rate_limit_overrides.subject_id` | subject | `subject_kind='user'` (buckets/overrides) | buckets deleted on merge (UNLOGGED, regenerate); `api_usage_hourly` is history (35 d), not rewritten |
| `jobs.requested_by_id` | attribution | | |
| `jobs.payload`, `outbox.envelope`, `change_log.scope` (jsonb user ids) | attribution | | not rewritten; short-lived (jobs 14 d, outbox 7 d, change_log 30 d) |
| `idempotency_keys.actor_id` | attribution | | 24 h |
| `embeddings`, `translation_cache` | n/a | | no user id |
| `mcp_usage_log.user_id`, `mcp_settings.updated_by_id` | attribution | | never rewritten (audit-like log); anonymised on GDPR erase by setting `user_id` to the placeholder |
| `import_jobs.started_by_id`, `chat_thread_messages` | attribution / n/a | | `chat_thread_messages` holds no user id (comment id only) |

## 27. Name reconciliation maps (old draft name -> catalogue name)
Informational, for the integrator and for migrations of `11-data-model.md` consumers. Only names that changed are listed.

### 27.1 Events
| Earlier draft of this file | Now | Notes |
|---|---|---|
| `rule.paused`, `rule.resumed` | `rule.disabled` / `rule.enabled` (`by=system`), `rule.auto_disabled`, `rule.invalidated` | |
| `rule.archived`, `rule.owner_changed`, `rule.limits_raised` | removed / `rule.updated` / `plan_limit.override_set` | |
| `rule.schedule_fired` | `rule_schedule.fired` | |
| `rule_run.blocked` | `rule_run.skipped` | `skip_reason` |
| `rule_delay.resumed`, `rule_delay.cancelled` | `rule_delay.fired`, `rule_delay.canceled` | |
| `incoming_webhook.created/.secret_rotated/.disabled` | `rule_endpoint.created/.secret_rotated/.deleted`, `webhook_in.received` | |
| `webhook.disabled` (failures) | `webhook.auto_disabled` | |
| `webhook.internal_enabled/.internal_disabled` | `webhook.internal_access_changed` | |
| `integration.error`, `integration.reauth_required` | `integration.status_changed` | |
| `integration_account.linked/.unlinked` | `external_account.linked/.unlinked` | |
| `git_repo.updated`, `git_status_mapping.updated` | `integration.updated`, `rule.*` | |
| `git_link.pr_opened/.pr_merged/.pr_closed/.checks_changed` | `git_pr.opened/.merged/.closed/.checks_changed` | |
| `channel_route.enabled/.disabled` | `channel_route.updated` | |
| `notification_delivery.sent/.failed` | `notification.dispatched` | |
| `notification_digest.sent` | `notification.digest_sent` | |
| `notification_pref.updated`, `notification_pref.admin_override_set`, `notification_settings.updated` | `notification_prefs.updated` (+ `notification_default.updated` for workspace/team scope) | |
| `push_subscription.created` | `push_subscription.registered` | |
| `import_job.gates_bypassed` | `gate.bypassed` | |
| `import_job.rolled_back` | `import_job.rollback_started/.rollback_completed` | |
| `import_preset.created/.updated/.deleted` | `import_mapping_preset.saved` / `.deleted` (addendum) | |
| `placeholder_user.created/.claimed` | `member.placeholder_created/.placeholder_claimed` | |
| `sync_connector.activated/.errored/.unlinked` | `sync_connector.updated`, `sync_connector.lag_alert`, `sync_item.unlinked` | |
| `sync_error.created`, `sync_conflict.created` | `sync_error.queued`, `sync_conflict.detected` | |
| `export_job.created` | `export_job.requested` | |
| `audit.sink_failed` | `audit_sink.delivery_failed` | |
| `job.dead` | `system.dlq_message_received` | |
| `purge_run.completed/.failed` | `retention.purge_completed`, `job.failed` | |
| `entitlement.override_set/.override_removed` | `entitlement.changed`, `plan_limit.override_set` | |
| `licence.installed/.expired` | `license.updated`, `license.expiring` | |
| `usage.threshold_reached` | `usage.limit_warning` | |
| `translation.cap_reached`, `ai_budget.threshold_reached` | `usage.limit_reached` / `usage.limit_warning` | |
| `feature_flag.changed`, `instance_config.changed` | `instance_setting.updated` | |
| `embedding.upserted` | none | |

### 27.2 Permission atoms
| Earlier draft | Now |
|---|---|
| `rule.manage`, `rule.run_once`, `rule.run_as.restricted`, `rule.limits.raise`, `rule.run.read.all`, `rule.incoming_webhook.secret.read` | `rule.create/.edit/.delete/.enable/.order.manage`, `rule.test.live`, `rule.runas.restricted` (+ `rule.runas.system`), `rule.limit.raise`, `rule.run.read`, `rule.webhook_in.manage` |
| `channel_route.read` | `channel_route.manage` |
| `integration.manage`, `integration.chat.manage`, `integration.account.link.self`, `issue.link.git.add` | `integration.git.manage`/`integration.slack.manage`/`integration.teams.manage`/`integration.email.manage`, `integration.account.link`, `issue.git_link.manage` |
| `integration.chat.use` | new, `catalogs/addenda/06-permissions.md` |
| `notification.read.self`, `notification.prefs.self`, `notification.prefs.admin`, `notification.prefs.lock` | `me.notifications.manage`, `notification.override.user`, `notification.defaults.manage`, `notification.lock.manage` |
| `import.run`, `import.preset.manage`, `user.placeholder.merge` | `import.create`, `import.create`, `member.merge` (01 addendum) |
| `sync.read`, `sync.manage`, `sync.conflicts.resolve` | `sync.connector.read`, `sync.connector.manage`, `sync.conflict.resolve` (+ `sync.unlink`) |
| `export.schedule.manage`, `export.compat_format`, `export.redaction.skip`, `export.recipients.manage` | `export.scheduled.manage`, `export.compat`, `export.customer_data`, `export.scheduled.manage` |
| `audit.sink.manage`, `audit.read.instance` | `audit.siem.manage`, `instance.audit.read` |
| `glossary.read/.manage`, `usage.read` | `translation.glossary.read/.manage`, `plan.usage.read` / `translation.usage.read` / `ai.usage.read` / `api.usage.read` |
| `instance.plans.manage`, `instance.flags.manage`, `instance.config.manage/.read`, `instance.licence.manage`, `api.ratelimit.manage/.read`, `ops.jobs.read` | `instance.plan.assign`, `instance.settings.manage`, `instance.settings.manage`, `instance.license.manage`, `instance.plan.assign` / `api.usage.read`, `instance.health.read` |
| `webhook.secret.rotate` (was missing) | `webhook.secret.rotate` |

### 27.3 Catalogue store names -> tables of this file
`webhook_in_log` = `incoming_webhook_receipts`; `integration_event_log` = `integration_event_receipts`; `sync_log` = `sync_log`; `usage_events` = `usage_events`; `reminders` = `reminders`; `rule_runs`, `rule_delays`, `webhook_deliveries`, `notifications`, `push_subscriptions`, `import_jobs`, `export_jobs`, `jobs`, `outbox`, `change_log` = same names; `integrations_health` = columns of `integrations`; `import_presets` = `import_mapping_presets`; `loop_runs` = Phase 4 (not defined here). F-doc names: `customer_events` is owned by 05 (not a 06 table); `instance_settings` (F27) = `instance_config`; `import_presets` also spelled `import_mapping_presets`; `issues_max` = entitlement `issues.max`; `storage_gb` = `storage.bytes`.

---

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
| Std | | | | |
Constraints: `CHECK (state <> 'banned' OR ban_enforced)`; `CHECK ((state IN ('grace','banned')) = (grace_ends_at IS NOT NULL OR state = 'banned'))`. Transitions only through `licensing.Transition()`, daily job `licence.lifecycle_tick` (and on licence install/payment): `trial` -> `grace` (at `trial_ends_at`), `grace` -> `banned` (at `grace_ends_at`; `ban_enforced` true) or `free` (not enforced), any -> `active` (valid licence installed or payment confirmed), `banned` -> `active` only by superadmin action or the automated payment hook. For multi-workspace hosted deployments the trial belongs to the **workspace** (each hosted workspace gets its own base row in `workspace_account_state`, 28.3); the deployment row then tracks the instance's own licence only. Events: `account.trial_started`, `account.grace_started`, `account.banned`, `account.unbanned` (28.9). Retention: forever.

### 28.3 `workspace_account_state`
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
Constraints: PK(id); unique(workspace_id, id); partial unique `(workspace_id) WHERE state <> 'readonly_exception'` (exactly one base row per workspace; the row is created by `workspaces.Create`, so the table is never empty for a live workspace); `CHECK (state <> 'readonly_exception' OR (granted_by_id IS NOT NULL AND granted_at IS NOT NULL))`; `CHECK (scope_type = 'workspace' OR state = 'readonly_exception')` (base rows are workspace-scoped); `CHECK (state <> 'banned' OR banned_at IS NOT NULL)`; `CHECK (allow_export = false OR state = 'readonly_exception')`.
Indexes: unique base row above (authorizer lookup, hot, cached 5 s); `(workspace_id, scope_type, scope_id) WHERE state = 'readonly_exception' AND revoked_at IS NULL` (exception lookup per request); `(expires_at) WHERE state = 'readonly_exception' AND revoked_at IS NULL` (expiry job); `(state, grace_ends_at)` (lifecycle tick); `(state) WHERE state = 'banned'` (console list).
RLS: SELECT `workspace_id = app.workspace_id`; INSERT/UPDATE/DELETE only `draqen_instance`/`draqen_system` (no tenant write policy). `trg_bump_authz_version` (01) is attached so the authorizer snapshot refreshes within seconds. Events: `account.trial_started` (workspace create, first boot), `account.grace_started`, `account.banned`, `account.unbanned`, `account.readonly_granted`, `account.readonly_revoked`; expiry of an exception emits `account.readonly_revoked` with `reason='expired'` (job `licence.exception_expiry`, hourly). Plan interplay: while the base state is `trial` the workspace's effective plan is `enterprise` (entitlement resolver reads `source='trial'`); after `grace` it keeps entitlements, with a banner; when `banned` every data entitlement is moot (28.8); `unbanned` returns the base row to `active` (paid) or back to `grace` with a fresh `grace_ends_at` (superadmin chooses, default `active`). A hosted workspace is created by the instance superadmin only (D-F03-4; instance config `workspaces.self_service_signup` default false), and the base row starts in `trial` (hosted) or copies the deployment state (single-tenant installs).
Effective state rule (service `accountstate.Effective(ws, scope)`): (1) if base `state <> 'banned'` -> allowed (banner flags per state); (2) if base `banned`: an unrevoked, unexpired exception row whose scope covers the resource (workspace > team > project; a project exception covers only that project's data, a team exception that team's data and projects) -> **read-only allowed**, writes/exports/imports denied unless `allow_export` (exports only); (3) otherwise denied with the banned payload. Result cached with key `(workspace, scope chain)`.

### 28.4 `ban_events` (append-only ledger)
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

### 28.5 Trial-abuse matching: `account_identifiers`, `trial_abuse_signals`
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
| Std | | | | |
Constraints: unique `(new_workspace_id, matched_workspace_id)`; `CHECK (score >= 0)`; only rows with `score >= abuse.match.threshold_flag` (5) are inserted. `confirmed` sets `account_identifiers.standing='abusive'` for the new workspace (strengthens future matches) and may be followed by a manual ban (no automatic ban). Indexes: `(status, score DESC, created_at DESC)` (queue), `(new_workspace_id)`, `(retain_until)`. Triggers: computed on trial creation, on billing detail entry and when a member with a new email domain joins (job `trial_abuse.scan`, event-driven plus nightly re-scan of trials younger than 30 days). Events: `trial_abuse.flagged`, `trial_abuse.reviewed`. Retention keys (14.0): `trial_abuse.signals`, `trial_abuse.identifiers`.

### 28.6 `automation_detections` and `instance_config` additions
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
24. `0024_trial_abuse_automation`: `account_identifiers`, `trial_abuse_signals`, `automation_detections`, `instance_alerts`, retention targets, job kinds.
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

## 29. Code reviews (F29, Nov 18): PR mirror, reviewers, user state, preferences, repo settings, guides, cache index

Source: `features/F29-code-reviews.md` (owner decisions of Nov 18: three levels A list / B full diff review / C AI guided, selectable per team and project by settings key `reviews.mode`; providers GitHub, GitLab, Bitbucket; opt-in code access per repository; diffs read with the user's own provider token; **no file or diff content in this database**). Tag shorthand of section 0 applies (`STD`, `RLS-STD`, `ACTOR`). All tables are tenant tables; composite FKs `(workspace_id, id)`.

### 29.1 Overview and ownership
| Table | Purpose | Retention |
|---|---|---|
| `git_pull_requests` | metadata mirror of provider PRs/MRs of linked repos (no code, no comment bodies) | closed/merged: purged 12 months after `closed_at` (`retention_targets.review_pr_mirror`) |
| `git_pr_reviewers` | requested and submitted reviewers per PR (users and teams), derived team members | with the PR |
| `review_threads_sync` | pointers to provider review threads (ids, path, line, flags); **no bodies** | with the PR |
| `review_user_state` | per user and PR: last seen, snooze, reviewed-file marks | with the PR; deleted on member removal |
| `review_preferences` | personal settings (merge strategy, theme, notifications, list display) | until member removal |
| `repo_review_settings` | per linked repo: category overrides, compiled `.gitattributes` rules, AI consent, trusted extension authors | with the repo link |
| `review_guides` | AI guide prose per PR head sha (no code lines) | 30 days after PR close (`retention_targets.review_guides`) |
| `review_cache_entries` | index of shared-token-cache objects (option 2, normally empty) | row deleted at `expires_at` by `reviews.sweep_cache` |
`git_links` (6.3) stays the per-issue link and gets `pull_request_id` (29.10). Mode is **not** a column of its own settings: it is the registry key `reviews.mode` (29.11); `git_pull_requests.effective_mode` is its cached resolution.

### 29.2 `git_pull_requests`
```sql
CREATE TABLE git_pull_requests (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  integration_id uuid NOT NULL,                       -- composite FK integrations
  repo_link_id uuid NOT NULL,                         -- composite FK git_repo_links ON DELETE CASCADE
  provider text NOT NULL CHECK (provider IN ('github','gitlab','bitbucket','bitbucket_server')),
  provider_repo_id text NOT NULL,
  repo_full_name text NOT NULL,
  number bigint NOT NULL,                             -- PR number / MR iid / PR id
  external_id text NULL,                              -- provider global id (GitHub node id), for GraphQL
  url text NOT NULL CHECK (url ~ '^https://'),
  title text NOT NULL CHECK (char_length(title) <= 300),
  author_external text NULL, author_user_id uuid NULL,  -- user via user_integration_accounts
  author_is_bot boolean NOT NULL DEFAULT false,
  state text NOT NULL CHECK (state IN ('open','merged','closed')),
  draft boolean NOT NULL DEFAULT false,
  head_branch text NULL, base_branch text NULL, head_sha text NULL, base_sha text NULL,
  review_state text NOT NULL DEFAULT 'none' CHECK (review_state IN ('none','review_requested','approved','changes_requested')),
  approvals_count int NOT NULL DEFAULT 0, approvals_required int NULL,
  checks_state text NOT NULL DEFAULT 'none' CHECK (checks_state IN ('none','pending','success','failure','neutral')),
  checks_summary jsonb NULL,                          -- {v:1,total,passed,failed,items[<=10]} <= 2 KB (same shape as git_links)
  merge_state text NOT NULL DEFAULT 'unknown' CHECK (merge_state IN ('unknown','mergeable','blocked','conflicting','behind','queued','merged')),
  merge_queue_position int NULL,
  total_additions int NOT NULL DEFAULT 0, total_deletions int NOT NULL DEFAULT 0, total_files int NOT NULL DEFAULT 0,
  impl_additions int NOT NULL DEFAULT 0, impl_deletions int NOT NULL DEFAULT 0, impl_files int NOT NULL DEFAULT 0,
  counts_status text NOT NULL DEFAULT 'provider_totals' CHECK (counts_status IN ('provider_totals','computed','partial')),
  counts_head_sha text NULL,                          -- head the impl counts were computed for
  size_bucket smallint NOT NULL DEFAULT 0 CHECK (size_bucket BETWEEN 0 AND 4),   -- 0 xs .. 4 xl (F29 RULE-15)
  labels text[] NOT NULL DEFAULT '{}' CHECK (cardinality(labels) <= 50),
  labels_lc text[] NOT NULL DEFAULT '{}',             -- lower(labels), maintained by trigger trg_gpr_labels_lc
  stack_id uuid NULL, stack_parent_pr_id uuid NULL, stack_position smallint NULL,
  stack_kind text NULL CHECK (stack_kind IN ('native','inferred')),
  risk_level smallint NULL CHECK (risk_level BETWEEN 1 AND 4),
  risk jsonb NULL,                                    -- {v:1, sha?, override, explanations[], areas[{name,level,explanation}], reporter, reported_at}; <= 4 KB
  risk_reporter text NULL, risk_updated_at timestamptz NULL,
  preview_links jsonb NOT NULL DEFAULT '[]',          -- [{url,label,source}] <= 10, https only
  agent jsonb NULL,                                   -- {agent, model} from an onBehalfOf plugin on the PR description
  primary_issue_id uuid NULL,                         -- composite FK issues ON DELETE SET NULL
  team_id uuid NOT NULL,                              -- = repo link team
  project_id uuid NULL,                               -- project of the primary issue
  restricted_level_ids uuid[] NOT NULL DEFAULT '{}',  -- security levels of linked issues (S1 predicate)
  effective_mode text NOT NULL DEFAULT 'list' CHECK (effective_mode IN ('off','list','full','full_ai')),
  opened_at timestamptz NULL, merged_at timestamptz NULL, closed_at timestamptz NULL,
  head_pushed_at timestamptz NULL,
  last_event_at timestamptz NOT NULL DEFAULT now(),   -- provider event time of the last applied event (ordering guard)
  last_synced_at timestamptz NULL, sync_error text NULL CHECK (sync_error IN ('gone','forbidden','rate_limited')),
  version int NOT NULL DEFAULT 1,
  deleted_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (integration_id, provider_repo_id, number)
);
-- RLS-STD; trigger set_updated_at; trigger trg_gpr_labels_lc (labels_lc := lower of each label)
CREATE INDEX ix_gpr_author_state ON git_pull_requests (workspace_id, author_user_id, state, last_event_at DESC, id DESC) WHERE deleted_at IS NULL AND author_user_id IS NOT NULL;       -- Created tab
CREATE INDEX ix_gpr_team_state   ON git_pull_requests (workspace_id, team_id, state, last_event_at DESC) WHERE deleted_at IS NULL;                                                 -- team list, 'all' tab
CREATE INDEX ix_gpr_repo_state   ON git_pull_requests (workspace_id, repo_link_id, state, last_event_at DESC) WHERE deleted_at IS NULL;                                            -- repo filter, backfill, purge
CREATE INDEX ix_gpr_issue        ON git_pull_requests (workspace_id, primary_issue_id) WHERE primary_issue_id IS NOT NULL;                                                          -- panel, mode recompute
CREATE INDEX ix_gpr_project      ON git_pull_requests (workspace_id, project_id, state) WHERE project_id IS NOT NULL AND deleted_at IS NULL;
CREATE INDEX ix_gpr_labels       ON git_pull_requests USING gin (labels_lc);
CREATE INDEX ix_gpr_head         ON git_pull_requests (integration_id, provider_repo_id, head_sha);                                                                                 -- checks and status events keyed by sha
CREATE INDEX ix_gpr_stack        ON git_pull_requests (workspace_id, stack_id) WHERE stack_id IS NOT NULL;
CREATE INDEX ix_gpr_poll         ON git_pull_requests (repo_link_id, last_synced_at) WHERE state = 'open' AND deleted_at IS NULL;                                                   -- poll fallback
CREATE INDEX ix_gpr_purge        ON git_pull_requests (closed_at) WHERE state <> 'open';                                                                                            -- retention (SYS)
```
Rules: rows are created only for repos with `git_repo_links.review_enabled`; `title` and `labels` are provider text, truncated (F29 RULE-54); `effective_mode` is maintained by job `reviews.recompute_modes`; `last_event_at` is the provider event time (updates use `WHERE last_event_at <= $t`). **Content boundary:** no description, no comment, no patch column exists; the PR description is fetched live and cached in memory for 60 s. Events (addendum F29): `review_pr.synced`, `review_pr.risk_updated`, `review_pr.stack_changed`, `review_pr.labels_changed`, `review_pr.draft_converted`, `review_pr.merge_requested`. Atoms: `review.read`, `review.manage`.

### 29.3 `git_pr_reviewers`
```sql
CREATE TABLE git_pr_reviewers (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  reviewer_kind text NOT NULL CHECK (reviewer_kind IN ('user','team')),
  reviewer_external text NOT NULL,                    -- provider login or team slug
  reviewer_user_id uuid NULL,                         -- mapped user (kind user)
  is_bot boolean NOT NULL DEFAULT false,
  via_team text NULL,                                 -- team slug when derived from a team request (<= reviews.team_request_max_members members)
  team_member_count int NULL,
  status text NOT NULL CHECK (status IN ('requested','approved','changes_requested','commented','dismissed')),
  requested_at timestamptz NULL, reviewed_at timestamptz NULL, last_review_sha text NULL,
  UNIQUE (workspace_id, id)
);
-- RLS-STD
CREATE UNIQUE INDEX ux_gpr_rev ON git_pr_reviewers (pr_id, reviewer_kind, reviewer_external, COALESCE(via_team, ''));
CREATE INDEX ix_gpr_rev_user ON git_pr_reviewers (workspace_id, reviewer_user_id, status) WHERE reviewer_user_id IS NOT NULL;   -- To review tab, badge, snooze wake
CREATE INDEX ix_gpr_rev_pr   ON git_pr_reviewers (workspace_id, pr_id);
```
Rows are replaced as a set per sync (diff applied: insert, update status, delete missing). Events: `review_pr.review_requested` for new `requested` rows. Atoms: `review.read`.

### 29.4 `review_threads_sync`
```sql
CREATE TABLE review_threads_sync (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  provider_thread_id text NOT NULL, root_comment_id text NULL,
  kind text NOT NULL DEFAULT 'inline' CHECK (kind IN ('inline','file','conversation')),
  path text NULL CHECK (char_length(path) <= 1024), side text NULL CHECK (side IN ('old','new')),
  line int NULL, start_line int NULL,
  outdated boolean NOT NULL DEFAULT false, resolved boolean NOT NULL DEFAULT false,
  comment_count int NOT NULL DEFAULT 0,
  last_comment_at timestamptz NULL, last_comment_author_external text NULL, last_comment_is_bot boolean NOT NULL DEFAULT false,
  UNIQUE (workspace_id, id),
  UNIQUE (pr_id, provider_thread_id)
);
-- RLS-STD
CREATE INDEX ix_rts_pr ON review_threads_sync (workspace_id, pr_id, resolved);
CREATE INDEX ix_rts_last ON review_threads_sync (workspace_id, pr_id, last_comment_at DESC);
```
Holds ids and flags for badges ("3 unresolved"), unread markers and the thread count per file; **never** comment text. Written opportunistically from webhooks and thread reads.

### 29.5 `review_user_state`
```sql
CREATE TABLE review_user_state (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL,                              -- -> users(id)
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  last_seen_at timestamptz NULL, last_seen_head_sha text NULL, last_seen_comment_at timestamptz NULL,
  snooze_mode text NULL CHECK (snooze_mode IN ('time','until_comment','until_rereview')),
  snooze_until timestamptz NULL,                      -- required for mode time; max now()+90 d (service check)
  snoozed_at timestamptz NULL, snooze_baseline_comment_at timestamptz NULL,
  reviewed_paths jsonb NOT NULL DEFAULT '{}',         -- {path: blob_sha_prefix12} <= 3000 entries (service cap)
  version int NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (user_id, pr_id),
  CHECK ((snooze_mode IS NULL) = (snoozed_at IS NULL)),
  CHECK (snooze_mode IS DISTINCT FROM 'time' OR snooze_until IS NOT NULL)
);
-- RLS-STD plus own-row predicate in the service (user_id = actor)
CREATE INDEX ix_rus_user  ON review_user_state (workspace_id, user_id, snooze_until) WHERE snooze_mode IS NOT NULL;
CREATE INDEX ix_rus_wake  ON review_user_state (snooze_until) WHERE snooze_mode = 'time';     -- sweep reviews.snooze_wake (SYS)
CREATE INDEX ix_rus_pr    ON review_user_state (workspace_id, pr_id) WHERE snooze_mode IN ('until_comment','until_rereview');
```
Events: `review_snooze.set`, `review_snooze.cleared`. Atom: `review.read` (own rows only).

### 29.6 `review_preferences`
```sql
CREATE TABLE review_preferences (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL,
  enabled boolean NOT NULL DEFAULT true,
  tab_order text[] NOT NULL DEFAULT '{created,to_review}',
  list_display jsonb NOT NULL DEFAULT '{}' CHECK (pg_column_size(list_display) <= 4096),   -- {v:1, created:{group,sub_group,order,filters,show_draft,show_closed,fields,pinned}, to_review:{...}}
  include_team_requests_in_list boolean NOT NULL DEFAULT true,
  count_team_requests_in_badge boolean NOT NULL DEFAULT true,
  merge_strategy text NOT NULL DEFAULT 'squash' CHECK (merge_strategy IN ('squash','rebase','merge','ask')),
  auto_convert_drafts boolean NOT NULL DEFAULT false,
  diff_layout text NOT NULL DEFAULT 'unified' CHECK (diff_layout IN ('unified','split')),
  structural_highlight boolean NOT NULL DEFAULT false,
  hide_test boolean NOT NULL DEFAULT true, hide_generated boolean NOT NULL DEFAULT true, hide_reviewed boolean NOT NULL DEFAULT false,
  code_theme_light text NOT NULL DEFAULT 'github-light', code_theme_dark text NOT NULL DEFAULT 'github-dark',
  theme_use_background boolean NOT NULL DEFAULT false, show_diagonal_lines boolean NOT NULL DEFAULT false,
  font_size smallint NOT NULL DEFAULT 13 CHECK (font_size BETWEEN 10 AND 20),
  line_height smallint NOT NULL DEFAULT 150 CHECK (line_height BETWEEN 100 AND 200),
  notif_comments text NOT NULL DEFAULT 'all' CHECK (notif_comments IN ('all','exclude_bots','none')),
  notif_review_requests boolean NOT NULL DEFAULT true,
  notif_team_review_requests boolean NOT NULL DEFAULT true,
  notif_checks boolean NOT NULL DEFAULT true,
  open_prs_in text NOT NULL DEFAULT 'draqen' CHECK (open_prs_in IN ('draqen','provider')),
  version int NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, user_id)
);
-- RLS-STD; row created lazily on first read with defaults (workspace default merge method from setting reviews.merge_method_default)
```
Events: `review_prefs.updated`. Atom: `review.preferences`. Sync-store entity `review_preferences`.

### 29.7 `repo_review_settings`
```sql
CREATE TABLE repo_review_settings (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  repo_link_id uuid NOT NULL,                         -- composite FK git_repo_links ON DELETE CASCADE
  ai_allowed boolean NOT NULL DEFAULT false, ai_allowed_by_id uuid NULL, ai_allowed_at timestamptz NULL,
  allow_merge_from_draqen boolean NOT NULL DEFAULT true,
  secret_scan boolean NULL,                           -- NULL inherits setting reviews.secret_scan_warn
  category_overrides jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_array_length(category_overrides) <= 100),   -- [{glob, category}]
  attr_rules jsonb NULL,                              -- compiled .gitattributes rules: {v:1, files:[{dir, rules:[{pattern, attrs:{review-test:true,...}}]}]}; patterns only, never file text
  attr_rules_sha text NULL, attr_rules_fetched_at timestamptz NULL, attr_rules_truncated boolean NOT NULL DEFAULT false,
  trusted_extension_authors text[] NOT NULL DEFAULT '{}' CHECK (cardinality(trusted_extension_authors) <= 50),
  allowed_merge_methods text[] NOT NULL DEFAULT '{}', merge_methods_checked_at timestamptz NULL,
  hook_has_review_events boolean NOT NULL DEFAULT false,
  version int NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (repo_link_id)
);
-- RLS-STD; row created with the repo link (or lazily). code_access_enabled lives on git_repo_links (29.10) as the owner decided.
```
Events: `review_code_access.changed` (flag changes, AI consent), `review_mode.changed` not here. Atoms: `review.manage` (edit), `review.code_access.manage` (opt-in and AI consent).

### 29.8 `review_guides`
```sql
CREATE TABLE review_guides (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  head_sha text NOT NULL, prompt_version smallint NOT NULL, model_id text NOT NULL,
  status text NOT NULL CHECK (status IN ('queued','running','ready','failed','stale')),
  error_code text NULL CHECK (error_code IN ('quota','too_large','provider_error','not_allowed')),
  requested_by_id uuid NULL, trigger text NOT NULL CHECK (trigger IN ('user','auto')),
  sections jsonb NULL CHECK (pg_column_size(sections) <= 65536),   -- [{id,title,kind,summary,why,files:[{path,ranges:[{side,from,to}]}]}]; prose and ranges only, no code lines
  risk_areas jsonb NULL,
  input_tokens int NULL, output_tokens int NULL, generated_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (pr_id, head_sha, prompt_version, model_id)
);
-- RLS-STD
CREATE INDEX ix_rg_pr ON review_guides (workspace_id, pr_id, generated_at DESC);
CREATE INDEX ix_rg_purge ON review_guides (updated_at) WHERE status IN ('ready','stale','failed');    -- retention (SYS)
```
Events: `review_guide.requested|generated|failed`. Usage metered in `usage_counters` (`ai_tokens_in/out`).

### 29.9 `review_cache_entries` (option 2, normally empty)
```sql
CREATE TABLE review_cache_entries (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  repo_link_id uuid NOT NULL, pr_id uuid NULL, head_sha text NOT NULL,
  key_hash bytea NOT NULL,                            -- sha256 of path + variant; the object key is derived, the path is not stored
  storage text NOT NULL CHECK (storage IN ('s3','memory')), s3_key text NULL,
  bytes int NOT NULL, expires_at timestamptz NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, repo_link_id, head_sha, key_hash)
);
-- RLS-STD
CREATE INDEX ix_rce_expiry ON review_cache_entries (expires_at);                              -- sweep reviews.sweep_cache (SYS)
CREATE INDEX ix_rce_repo   ON review_cache_entries (workspace_id, repo_link_id);              -- purge on disable
```
Events: `review_cache.changed`. The table holds no content, only the index needed to delete objects.

### 29.10 Additive columns on existing tables (requests accepted by this section)
```sql
ALTER TABLE git_repo_links
  ADD COLUMN code_access_enabled boolean NOT NULL DEFAULT false,      -- owner decision: admin opt-in per repository
  ADD COLUMN code_access_enabled_by_id uuid NULL,
  ADD COLUMN code_access_enabled_at timestamptz NULL,
  ADD COLUMN review_enabled boolean NOT NULL DEFAULT true,
  ADD COLUMN reviews_synced_at timestamptz NULL;
ALTER TABLE git_links
  ADD COLUMN pull_request_id uuid NULL;                               -- composite FK git_pull_requests(workspace_id, id) ON DELETE SET NULL
CREATE INDEX ix_gl_pr ON git_links (workspace_id, pull_request_id) WHERE pull_request_id IS NOT NULL;
ALTER TABLE user_integration_accounts
  ADD COLUMN token_expires_at timestamptz NULL,
  ADD COLUMN purposes text[] NOT NULL DEFAULT '{identity}',           -- identity | code_read | review_write
  ADD COLUMN last_used_at timestamptz NULL,
  ADD COLUMN last_refresh_error text NULL;
```
`user_integration_accounts.token_enc` for a git integration holds the envelope JSON `{access, refresh, expires_at, scopes}` (aad `workspace_id || integration_id || user_id`, 5.2); `integrations.config` (git, 5.1.1) gains the non-secret block `"reviews": {"enabled": true, "pat_allowed": false, "user_oauth": {"client_id": "...", "scopes": ["..."]}}` (client secret stays in `config_enc.client_secret`). The webhook event list in `config.events` gains `review_comment`, `issue_comment`, `merge_queue` (F20 request R2).

### 29.11 Registry contributions
**Settings keys** (`setting_defs`; writer `workspace_admin` unless stated; scope chain default -> W -> T -> P where listed):
| Key | Type / values | Default | Scopes | Lock | Notes |
|---|---|---|---|---|---|
| `reviews.mode` | e `off`,`list`,`full`,`full_ai` | `list` | workspace, team, project | yes | `is_sensitive` (audited at `security`); `feature_key=reviews`; resolution F29 1.1 |
| `reviews.shared_token_cache` | b | `false` | workspace | no | needs instance config `reviews.shared_cache.allowed`; `is_sensitive`; writes need `review.code_access.manage` |
| `reviews.shared_cache_ttl_s` | i 60..3600 | 900 | workspace | no | `instance_max` 3600 |
| `reviews.require_code_access_optin` | b | `true` | workspace | no | `false` makes new repo links start with `code_access_enabled=true` (admin choice, audited) |
| `reviews.merge_method_default` | e `squash`,`rebase`,`merge`,`ask` | `squash` | workspace | no | initial value of personal preference |
| `reviews.secret_scan_warn` | b | `false` | workspace, team | no | repo override in `repo_review_settings.secret_scan` |
| `reviews.audit_diff_views` | e `off`,`sampled`,`all` | `sampled` | workspace | no | `all` needs Enterprise (`audit_log`) |
| `reviews.team_request_max_members` | i 1..50 | 10 | workspace | no | Linear parity |
| `reviews.accept_linear_extension` | b | `true` | workspace | no | parse `linear:extension` blocks |
| `reviews.guides.auto_generate` | b | `true` | workspace, team | no | `feature_key=reviews_ai` |
| `reviews.guides.max_changed_lines` | i | 20000 | workspace | no | `instance_max` 100000 |
| `reviews.guides.max_input_tokens` | i | 120000 | workspace | no | `instance_max` 400000 |
| `reviews.ai_risk_enabled` | b | `true` | workspace, team | no | `feature_key=reviews_ai` |
| `reviews.diff.max_file_bytes` / `reviews.diff.max_files` | i | 1048576 / 3000 | workspace | no | hard caps in code (5 MB, 3000 files) |
**Instance config** (`instance_config`): `reviews.enabled` (bool, true), `reviews.shared_cache.allowed` (bool, false), `reviews.ai.enabled` (bool, true), `reviews.ai.model_id` (string), `reviews.provider.<kind>.enabled` (bool, true), `egress.ips` (string[], documentation only).
**Feature keys** (`feature_registry`, owner 06): `reviews` (boolean), `reviews_ai` (boolean); `lock_mode=hide` for both; plan matrix rows in section 25 and `16-editions-and-plans.md`.
**Notification types** (`notification_types`): `review_request`, `review_activity`, `review_checks` (category `activity`, `default_channels {"inbox":true,"email":true,"slack":false,"teams":false,"push":true}` except `review_checks` email false, `lockable=false`, `customer_visible=false`, `min_plan_channels` as seed).
**Job kinds** (`job_kinds`, owner `06`/F29): `reviews.sync_pr`, `reviews.recount`, `reviews.backfill_repo`, `reviews.poll_repo`, `reviews.snooze_wake` (cadence `1m`), `reviews.auto_ready`, `reviews.recompute_modes`, `reviews.stack_merge_watch`, `reviews.purge_repo`, `reviews.guide_generate`, `reviews.sweep_cache` (`1m`), `reviews.purge_closed` (`daily`, `retention_key`), `reviews.token_refresh` (`15m`), `reviews.team_membership_sync`; silent (no `job.started` event kinds).
**Retention targets** (`retention_targets`): `review_pr_mirror` (closed PRs, 365 days after `closed_at`), `review_guides` (30 days after PR close), `review_user_state` (with PR). `importance` does not apply.

### 29.12 Requests to other domains
| # | To | Request |
|---|---|---|
| R1 | F20 / 06 s5.3 | `events.Sink` registry and `GitEvent` fields (metadata only) for the F29 sink |
| R2 | 06 s5.1.1 | git `config.events` gains `review_comment`, `issue_comment`, `merge_queue`; hook registration includes them when any repo link has `review_enabled` |
| R3 | F22 / 02 | `security.VisibleLevelIDs(ctx, ws, userID)` batch function (60 s cache) |
| R4 | F18 | `git_pr_event` filter values `review_requested`, `label_added`, `risk_changed` (optional) |
| R5 | 03 | `setting_defs` resolver and the 3.29.1 chain table support scope `project` for keys `reviews.*` (`setting_defs.scopes` already allows `project`) |
| R6 | 06 s24.1 / s25 | feature keys and plan rows (done in this section and in section 25) |
| R7 | design-system | 5.37 Code diff viewer (F29 9.4) |
| R8 | F26 | sync entity registrations `review_pr`, `review_user_state`, `review_preferences`; realtime channel `review:{pr_id}`; service worker bypass list for `/v1/reviews/*/{files,threads,commits,guide,merge}` |

### 29.13 Migrations (tags continue section 22 numbering of this file)
`0030_reviews_core`: tables 29.2-29.9, columns of 29.10, triggers, indexes (`CREATE INDEX CONCURRENTLY` for indexes on `git_links` and `user_integration_accounts`), RLS. `0031_reviews_seed`: settings registry rows and instance config of 29.11, `feature_registry` and `plan_entitlements` rows, `notification_types`, `job_kinds`, `retention_targets`. No data backfill; first sync is job `reviews.backfill_repo`.

### Owner-answer patches (Nov 18): code reviews
- **Modes (decision):** `reviews.mode` = `off | list | full | full_ai`, default `list`, configurable at workspace, team and project scope (registry key, not columns); `git_pull_requests.effective_mode` caches the resolution.
- **Code access (decision):** default opt-in per repository by an admin (`git_repo_links.code_access_enabled`, `false` by default; workspace setting `reviews.require_code_access_optin` can flip the default for new links); diffs are read with the connected user's own provider token (`user_integration_accounts`, encrypted); **no diff or file contents are stored in the database**; at most a very short in-memory cache per user.
- **Shared service token cache (option 2):** designed and implemented but **off**; needs instance config `reviews.shared_cache.allowed` and workspace setting `reviews.shared_token_cache`; index table `review_cache_entries`, TTL objects in S3 or memory.
- **Providers:** GitHub, GitLab, Bitbucket (Cloud and Server) through the `ReviewProvider` interface with capability flags; merge needs the Draqen atom `review.merge` and provider-side rights.
- **Privacy and legal note:** see F29 RULE-59; AI guides send code to the configured AI provider only for repos with `ai_allowed=true`.

## 30. Multi-company deployment: control plane, placements, fences, support access (Nov 20, ADR-013)

Owner of this section: 06 (platform). Design and procedures: `multi-company-deployment.md`; decision record `adr/013-multi-company-tenancy-tiers.md`. Migrations live in a **new module** `tenancy` (`db/migrations/tenancy/0001..0005`, section 30.9), so no number of the `platform` folder is used.

### 30.1 Scope, schemas and DB roles
- **Schema `control`** (control plane): instance-level tables, no `workspace_id` RLS (some carry `workspace_id` as a plain key). Reachable only by DB roles `draqen_control` (read/write, used by the resolver, orchestrators and fleet runner), `draqen_instance` (read-only on `tenant_summary`, `tenant_usage_rollup`, `tenant_limits`, `fleet_*`, `tenant_moves`, and the metadata views of `tenant_placements` and `tenant_databases`; no access to the realm and member indexes), `draqen_auth` (read `tenant_realm_index`, `tenant_member_index`). `draqen_app` has **no** grant on `control` except `EXECUTE` on `control.resolve_placement(uuid)` (read-only, returns the row for `app.workspace_id` only) for tests and the container profile.
- **Table `app.tenant_fence`** exists in **every** data database (pooled, schema host, silo), one row per company hosted there.
- **Tenant table `support_access_grants`** exists in every placement (RLS-STD).
- `control` lives in the primary database by default; with a separate control database (D-MC-3) the same migrations run there. Secrets are never stored: every `*_secret_ref` column holds a reference (Secrets Manager ARN, SSM path or `file:` path) and a CHECK rejects strings that look like DSNs.
- New DB roles: `draqen_control` (NOLOGIN base; login granted to the control Lambda/job role), `draqen_restore` (NOLOGIN, no BYPASSRLS, used by restore tooling), `t_<id>` per schema-tier company (NOLOGIN, owns its schema, no BYPASSRLS; `draqen_app` is granted membership with NOINHERIT and uses `SET LOCAL ROLE`).

### 30.2 `control.tenant_databases`
Purpose: one row per physical database (pooled databases and silos) that can host companies. Written by the provisioning orchestrator (F25 U46) and the fleet runner (`schema_head`).
```sql
CREATE TABLE control.tenant_databases (
  database_ref            text PRIMARY KEY CHECK (database_ref ~ '^[a-z][a-z0-9-]{1,40}$'),
  kind                    text NOT NULL CHECK (kind IN ('pooled','silo')),            -- pooled kind also hosts schema-tier companies
  engine                  text NOT NULL CHECK (engine IN ('rds','aurora','neon','external')),
  access_mode             text NOT NULL DEFAULT 'rds' CHECK (access_mode IN ('rds','rds-proxy','neon')),   -- db.Mode of F00
  region                  text NOT NULL,                                               -- e.g. us-west-2
  cloud_account_ref       text,                                                        -- alias or account label, never credentials
  dsn_secret_ref          text NOT NULL,                                               -- reference only (app role)
  system_dsn_secret_ref   text,                                                        -- draqen_system role reference
  migrate_dsn_secret_ref  text NOT NULL,                                               -- DIRECT endpoint, draqen_migrate
  auth_method             text NOT NULL DEFAULT 'secret' CHECK (auth_method IN ('secret','iam')),
  kms_key_ref             text,                                                        -- storage encryption key ARN/alias (silo CMK)
  pg_version              int,
  max_client_connections  int NOT NULL DEFAULT 100 CHECK (max_client_connections > 0), -- budget used by admission and synth checks
  max_schemas             int CHECK (max_schemas IS NULL OR max_schemas > 0),          -- schema-tier cap, default from instance_config tenancy.max_schemas_per_database
  accepting_new           boolean NOT NULL DEFAULT true,                               -- false: no new companies placed here
  status                  text NOT NULL DEFAULT 'provisioning'
                           CHECK (status IN ('provisioning','active','read_only','draining','failed','retired')),
  schema_head             jsonb NOT NULL DEFAULT '{}'::jsonb,                          -- {"identity":"20261120...","issues":"..."} per module; schema v:1
  schema_checked_at       timestamptz,
  iac_stack_ref           text,                                                        -- CloudFormation/CDK stack name or Neon project ref
  probe_state             jsonb NOT NULL DEFAULT '{}'::jsonb,                          -- last probe: latency_ms, conns_used, replication_lag_s, ts
  tags                    jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at              timestamptz NOT NULL DEFAULT now(),
  updated_at              timestamptz NOT NULL DEFAULT now(),
  version                 int NOT NULL DEFAULT 1,
  CHECK (dsn_secret_ref !~ '://' AND migrate_dsn_secret_ref !~ '://' AND coalesce(system_dsn_secret_ref,'') !~ '://'),
  CHECK (dsn_secret_ref ~ '^(arn:aws[a-z-]*:(secretsmanager|ssm):|ssm:|secretsmanager:|file:|iam:)'),
  CHECK (kind = 'pooled' OR max_schemas IS NULL)
);
CREATE INDEX ix_tenant_databases_status ON control.tenant_databases (status) WHERE status <> 'active';
CREATE INDEX ix_tenant_databases_placeable ON control.tenant_databases (kind, region) WHERE accepting_new AND status = 'active';
```
Seed: row `primary` (`kind='pooled'`, references from the deploy parameters). RLS: none (control schema, role-gated). Events: `tenant_database.registered|status_changed` (emitted as `tenant.placement_changed` extras are not needed; instance audit only). Atoms: `instance.tenant.database.manage`.

### 30.3 `control.tenant_placements`
Purpose: **the** workspace -> database mapping. One row per company, created at reservation time.
```sql
CREATE TABLE control.tenant_placements (
  workspace_id          uuid PRIMARY KEY,                                              -- same id as workspaces.id (no FK across databases)
  slug                  citext NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,38}$'),
  database_ref          text NOT NULL REFERENCES control.tenant_databases(database_ref),
  tier                  text NOT NULL DEFAULT 'pooled' CHECK (tier IN ('pooled','schema','silo')),
  schema_name           text,                                                          -- schema tier only: t_<12 hex>
  db_role_name          text,                                                          -- schema tier only: t_<12 hex>
  region                text NOT NULL,
  epoch                 bigint NOT NULL DEFAULT 1 CHECK (epoch >= 1),                   -- incremented ONLY by control.set_placement(); fenced in every data DB
  status                text NOT NULL DEFAULT 'provisioning'
                         CHECK (status IN ('provisioning','active','read_only','suspended','moving','exporting','pending_deletion','deleted','failed')),
  status_reason         text,
  failed_step           text,
  ring                  text NOT NULL DEFAULT 'standard' CHECK (ring IN ('internal','early','standard','late')),
  lane                  text NOT NULL DEFAULT 'standard' CHECK (lane IN ('standard','priority','isolated')),
  kms_mode              text NOT NULL DEFAULT 'shared_kek' CHECK (kms_mode IN ('shared_kek','company_cmk')),
  kms_key_ref           text,                                                          -- ARN/alias: company CMK, or the shared KEK id; REFERENCE only
  data_key_version      int NOT NULL DEFAULT 1,                                        -- current wrapped data key generation (wrapped keys live in the tenant DB, 30.6)
  s3_bucket             text,                                                          -- null = shared files bucket
  s3_prefix             text NOT NULL,                                                 -- 'files/<workspace_id>/' (shared) or dedicated prefix
  s3_scope              text NOT NULL DEFAULT 'prefix_check' CHECK (s3_scope IN ('prefix_check','session_policy')),
  support_access_policy text NOT NULL DEFAULT 'consent_required' CHECK (support_access_policy IN ('consent_required','operator_emergency')),
  support_access_until  timestamptz,                                                   -- mirror of the latest active grant (console list)
  schema_epoch          bigint NOT NULL DEFAULT 0,                                     -- bumped when the placement's schema_head changes
  migration_state       text NOT NULL DEFAULT 'current' CHECK (migration_state IN ('current','pending','running','failed','skewed')),
  move_id               uuid,                                                          -- active tenant_moves row
  contract_ref          text,                                                          -- optional contract/DPA reference (no PII)
  created_at            timestamptz NOT NULL DEFAULT now(),
  updated_at            timestamptz NOT NULL DEFAULT now(),
  deleted_at            timestamptz,
  version               int NOT NULL DEFAULT 1,
  CHECK ((tier = 'schema') = (schema_name IS NOT NULL AND db_role_name IS NOT NULL)),
  CHECK (kms_mode <> 'company_cmk' OR kms_key_ref IS NOT NULL),
  CHECK (status <> 'failed' OR failed_step IS NOT NULL),
  CHECK (s3_prefix ~ '^[A-Za-z0-9/_-]+/$' AND s3_prefix NOT LIKE '%//%' AND s3_prefix NOT LIKE '%..%')
);
CREATE UNIQUE INDEX ux_tenant_placements_silo_db ON control.tenant_placements (database_ref) WHERE tier = 'silo' AND status <> 'deleted';  -- one company per silo
CREATE UNIQUE INDEX ux_tenant_placements_schema ON control.tenant_placements (database_ref, schema_name) WHERE tier = 'schema' AND status <> 'deleted';
CREATE INDEX ix_tenant_placements_db ON control.tenant_placements (database_ref, status);
CREATE INDEX ix_tenant_placements_ring ON control.tenant_placements (ring, status);
CREATE INDEX ix_tenant_placements_status ON control.tenant_placements (status) WHERE status NOT IN ('active','deleted');
CREATE UNIQUE INDEX ux_tenant_placements_s3_prefix ON control.tenant_placements (coalesce(s3_bucket,''), s3_prefix) WHERE status <> 'deleted';
```
Function `control.set_placement(ws uuid, database_ref text, tier text, schema_name text, db_role_name text, expected_epoch bigint) returns bigint` (`SECURITY DEFINER`, role `draqen_control`): checks `epoch = expected_epoch`, sets the new values and `epoch = epoch + 1` in one statement, `move_id = null`, returns the new epoch; **the only code path that changes `database_ref`, `tier` or `schema_name`**. Trigger `trg_tenant_placements_guard` rejects direct updates of those columns and of `epoch`. Tombstone: `status='deleted'` row stays 30 days (slug quarantine), then the purge job deletes it.
RLS: none (role-gated). Reads by the resolver are by primary key or `slug`. Events: `tenant.provisioned`, `tenant.placement_changed`, `tenant.status_changed`, `tenant.ring_changed`. Atoms: `instance.tenant.provision`, `instance.tenant.placement.manage`, `workspace.placement.read` (tenant side, via `tenant_summary`).

### 30.4 `control.tenant_limits`
```sql
CREATE TABLE control.tenant_limits (
  workspace_id            uuid PRIMARY KEY REFERENCES control.tenant_placements(workspace_id),
  rate_rps                int NOT NULL DEFAULT 50 CHECK (rate_rps > 0),              -- requests per second for the whole company (token bucket rate)
  rate_burst              int NOT NULL DEFAULT 200 CHECK (rate_burst > 0),
  max_concurrency         int NOT NULL DEFAULT 10 CHECK (max_concurrency > 0),       -- in-flight requests across the fleet
  strict_concurrency      boolean NOT NULL DEFAULT false,                              -- true: shared counter gate (silo and capped companies)
  jobs_max_running        int NOT NULL DEFAULT 4 CHECK (jobs_max_running > 0),
  jobs_per_minute         int NOT NULL DEFAULT 300 CHECK (jobs_per_minute > 0),
  queue_weight            int NOT NULL DEFAULT 1 CHECK (queue_weight BETWEEN 1 AND 100),
  max_upload_bytes        bigint,                                                      -- null = instance limits.max_upload_bytes
  max_db_bytes_soft       bigint,
  max_db_bytes_hard       bigint CHECK (max_db_bytes_hard IS NULL OR max_db_bytes_soft IS NULL OR max_db_bytes_hard >= max_db_bytes_soft),
  max_storage_bytes       bigint,
  kill_switches           jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(kill_switches) = 'object'),  -- {"v":1,"api_writes":false,"webhooks_out":false,...}
  note                    text,
  updated_by_id              uuid,                                                        -- instance admin user id (instance-level, never rewritten)
  created_at              timestamptz NOT NULL DEFAULT now(),
  updated_at              timestamptz NOT NULL DEFAULT now(),
  version                 int NOT NULL DEFAULT 1
);
```
Defaults per tier come from `instance_config` `tenancy.limits.<tier>.*`; the plan matrix can override through entitlements (`api.rate_limits` family). Cache 15 s in the resolver. Events: `tenant.limits_changed`, `tenant.kill_switch_set`. Atoms: `instance.tenant.limits.manage`, `instance.tenant.killswitch.manage`.

### 30.5 `control.tenant_moves`, `control.fleet_migration_runs`, `control.fleet_migration_items`
```sql
CREATE TABLE control.tenant_moves (
  id                    uuid PRIMARY KEY,
  workspace_id          uuid NOT NULL REFERENCES control.tenant_placements(workspace_id),
  from_database_ref     text NOT NULL, from_tier text NOT NULL, from_schema_name text, from_epoch bigint NOT NULL,
  to_database_ref       text NOT NULL REFERENCES control.tenant_databases(database_ref), to_tier text NOT NULL CHECK (to_tier IN ('pooled','schema','silo')), to_schema_name text,
  method                text NOT NULL CHECK (method IN ('logical_replication','copy_readonly')),
  state                 text NOT NULL DEFAULT 'planned'
                         CHECK (state IN ('planned','provisioning','copying','verifying','cutover','soak','cleanup','done','failed','aborted','rolled_back')),
  publication_name      text, subscription_name text,                                   -- names only
  started_at            timestamptz, cutover_at timestamptz, done_at timestamptz,
  write_pause_started_at timestamptz, write_pause_ms int,
  rollback_until        timestamptz,                                                    -- end of soak
  verify_report         jsonb NOT NULL DEFAULT '{}'::jsonb,                             -- {"v":1,"tables":[{"name","rows_src","rows_dst","checksum_ok"}],"lag_s":..}
  error                 text, failed_step text,
  requested_by_id          uuid NOT NULL, approved_by_id uuid,                                 -- instance admins; approval needed for silo moves (two-person rule, D-MC)
  created_at            timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (to_database_ref <> from_database_ref OR to_tier <> from_tier OR to_schema_name IS DISTINCT FROM from_schema_name)
);
CREATE UNIQUE INDEX ux_tenant_moves_active ON control.tenant_moves (workspace_id) WHERE state NOT IN ('done','failed','aborted','rolled_back');
CREATE INDEX ix_tenant_moves_state ON control.tenant_moves (state, updated_at);

CREATE TABLE control.fleet_migration_runs (
  id uuid PRIMARY KEY, code_version text NOT NULL, min_schema jsonb NOT NULL,           -- {"identity":"...", ...} oldest tolerated heads of this code version
  target_head jsonb NOT NULL, mode text NOT NULL CHECK (mode IN ('expand','contract')),
  parallelism int NOT NULL DEFAULT 4 CHECK (parallelism BETWEEN 1 AND 32), fail_fast boolean NOT NULL DEFAULT false,
  state text NOT NULL DEFAULT 'planned' CHECK (state IN ('planned','running','halted','done','failed','cancelled')),
  current_ring text, started_at timestamptz, finished_at timestamptz,
  started_by_type text NOT NULL CHECK (started_by_type IN ('pipeline','instance_admin')), started_by_id uuid NULL,  -- polymorphic actor: pipeline, or the instance admin's users.id
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE control.fleet_migration_items (
  id uuid PRIMARY KEY, run_id uuid NOT NULL REFERENCES control.fleet_migration_runs(id) ON DELETE CASCADE,
  database_ref text NOT NULL REFERENCES control.tenant_databases(database_ref), schema_name text,   -- schema-tier item: the schema, else null
  ring text NOT NULL CHECK (ring IN ('internal','early','standard','late')), ord int NOT NULL,
  module text NOT NULL, migration text NOT NULL,
  state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','running','done','failed','skipped')),
  attempts int NOT NULL DEFAULT 0, started_at timestamptz, finished_at timestamptz, duration_ms int,
  error text, sqlstate text
);
CREATE UNIQUE INDEX ux_fleet_items_unique ON control.fleet_migration_items (run_id, database_ref, coalesce(schema_name,''), module, migration);
CREATE INDEX ix_fleet_items_run ON control.fleet_migration_items (run_id, state, ring, ord);
CREATE INDEX ix_fleet_items_failed ON control.fleet_migration_items (database_ref) WHERE state = 'failed';
```
Retention: runs and items 400 days; moves forever (audit anchor) except `verify_report` pruned after 400 days. Events: `tenant.move_*`, `fleet.migration_run_*`, `fleet.migration_item_failed`. Atoms: `instance.tenant.move`, `instance.fleet.read`, `instance.fleet.migrate`.

### 30.6 Tenant-side keys and fence
`control` keeps references only. **Wrapped data keys** live in the company's placement:
```sql
CREATE TABLE tenant_data_keys (                                  -- RLS-STD, FORCE; wrapped keys only, plaintext never stored
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL, generation int NOT NULL,
  wrapped_key bytea NOT NULL,                                    -- KMS Encrypt/GenerateDataKey ciphertext of the 256-bit data key
  kek_ref text NOT NULL,                                         -- which KEK/CMK wrapped it (ARN or alias), reference only
  encryption_context jsonb NOT NULL,                             -- {"workspace_id":"<uuid>","purpose":"workspace-data","v":1}
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','rotating','retired','shredded')),
  created_at timestamptz NOT NULL DEFAULT now(), retired_at timestamptz,
  UNIQUE (workspace_id, generation),
  CHECK (encryption_context->>'workspace_id' = workspace_id::text)
);
CREATE UNIQUE INDEX ux_tenant_data_keys_active ON tenant_data_keys (workspace_id) WHERE status = 'active';
```
Existing envelope-encrypted columns (`value_enc`, `config_enc`, `secret_enc`, `*_dek_wrapped`) use the active generation (`dek_generation` column request to owning domains: each `*_enc` table adds `key_generation int`; until then the generation is stored inside the ciphertext envelope header `v:1`). Crypto-shred sets `status='shredded'` and deletes `wrapped_key` content (`bytea` zeroed), then the shared KEK can no longer unwrap anything for the company. `tenant_data_keys` is written only through `tenantkms` (F00).

Fence (in **every data database**, schema `app`):
```sql
CREATE TABLE app.tenant_fence (
  workspace_id uuid PRIMARY KEY,
  epoch        bigint NOT NULL CHECK (epoch >= 1),
  state        text NOT NULL CHECK (state IN ('target','active','read_only','moved','deleted')),
  updated_at   timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON app.tenant_fence FROM PUBLIC, draqen_app;                   -- app role can only call the function below
CREATE FUNCTION app.assert_fence(ws uuid, expected_epoch bigint, write boolean) RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = app, pg_temp AS $$
DECLARE f app.tenant_fence%ROWTYPE;
BEGIN
  IF expected_epoch IS NULL THEN                                           -- allowed only when instance_config tenancy.mode = 'single_db' (checked in Go; DB check below)
    IF current_setting('app.fence_optional', true) IS DISTINCT FROM 'on' THEN RAISE EXCEPTION 'placement_epoch_required' USING ERRCODE = 'DQ001'; END IF;
    RETURN;
  END IF;
  SELECT * INTO f FROM app.tenant_fence WHERE workspace_id = ws;
  IF NOT FOUND OR f.epoch <> expected_epoch OR f.state NOT IN ('active','read_only')
     OR (write AND f.state <> 'active') THEN
    RAISE EXCEPTION 'placement_stale' USING ERRCODE = 'DQ001', DETAIL = coalesce(f.state,'missing');
  END IF;
END $$;
```
`app.fence_optional` is a database-level setting (`ALTER DATABASE ... SET app.fence_optional = 'on'`) only in single-database dev stacks; production profiles must not set it (migrationlint/`dq doctor` check). `app.set_context` (01 3.0) calls `app.assert_fence(ws, placement_epoch, NOT read_only_tx)` as its second statement in the same round trip (DO block or function body), not a second client call.
The orchestrators change fence rows only through `app.set_fence(ws, epoch, state)` (`SECURITY DEFINER`, role `draqen_control`/`draqen_migrate`).

### 30.7 `control.tenant_realm_index`, `control.tenant_member_index`, `control.tenant_summary`, `control.tenant_usage_rollup`
```sql
CREATE TABLE control.tenant_realm_index (                       -- written by event consumer `tenancy.index_realm` from realm.created|updated|deleted
  realm_id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES control.tenant_placements(workspace_id),
  provider text NOT NULL, issuer text NOT NULL, audience text NOT NULL,
  member_type text, is_enabled boolean NOT NULL DEFAULT true, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_realm_index_lookup ON control.tenant_realm_index (issuer, audience) WHERE is_enabled;
CREATE INDEX ix_realm_index_ws ON control.tenant_realm_index (workspace_id);

CREATE TABLE control.tenant_member_index (                      -- written by `tenancy.index_member` from member.joined|removed|suspended|unsuspended
  user_id uuid NOT NULL, workspace_id uuid NOT NULL REFERENCES control.tenant_placements(workspace_id),
  member_type text NOT NULL CHECK (member_type IN ('internal','customer','guest')),
  status text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, workspace_id)
);
CREATE INDEX ix_member_index_ws ON control.tenant_member_index (workspace_id);

CREATE TABLE control.tenant_summary (                           -- replaces the single-DB view instance.workspace_summary in multi-DB mode
  workspace_id uuid PRIMARY KEY REFERENCES control.tenant_placements(workspace_id),
  slug citext NOT NULL, name text NOT NULL, status text NOT NULL, plan_key text, billable_seats numeric(10,2) NOT NULL DEFAULT 0,
  storage_bytes bigint NOT NULL DEFAULT 0, db_bytes bigint NOT NULL DEFAULT 0, member_count int NOT NULL DEFAULT 0,
  owner_email citext, tier text NOT NULL, region text NOT NULL, ring text NOT NULL, created_at timestamptz NOT NULL, last_active_at timestamptz,
  synced_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_tenant_summary_status ON control.tenant_summary (status, plan_key);

CREATE TABLE control.tenant_usage_rollup (
  workspace_id uuid NOT NULL REFERENCES control.tenant_placements(workspace_id), day date NOT NULL,
  metrics jsonb NOT NULL CHECK (jsonb_typeof(metrics) = 'object'),                -- {"v":1,"api_requests":..,"lambda_ms":..,"queue_messages":..,"db_bytes":..,"storage_bytes":..,"egress_bytes":..,"email_sent":..,"ai_tokens":..,"seats":..}
  PRIMARY KEY (workspace_id, day)
) PARTITION BY RANGE (day);                                                         -- monthly partitions, retention 25 months
```
Instance console role `draqen_instance` gets `SELECT` on `tenant_summary`, `tenant_usage_rollup`, `tenant_placements`, `tenant_databases` (minus secret-ref columns through the view `control.tenant_databases_public`), `tenant_limits`, `fleet_*`, `tenant_moves`. `owner_email` is the only personal data in `control`; the member index holds ids only.
Jobs: `tenant.summary_sync` (every 5 minutes per placement through system role: counts and seat data), `tenant.usage_rollup` (daily). Both read through `usage_counters`/`workspace_plans` of the placement; they never read content tables.

### 30.8 `support_access_grants` (tenant table, RLS-STD) and `instance_operator_scopes`
```sql
CREATE TABLE support_access_grants (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  requested_by_id uuid NOT NULL,                            -- operator (instance_admins) or company admin who created it; no FK (instance users are not tenant users)
  requested_by_kind text NOT NULL CHECK (requested_by_kind IN ('operator','company_admin','superadmin')),
  grantee_user_id uuid NOT NULL,                                 -- the operator who may use it
  access_level text NOT NULL CHECK (access_level IN ('diagnostics','read','write')),
  scope_type text NOT NULL DEFAULT 'workspace' CHECK (scope_type IN ('workspace','team')),
  scope_ids uuid[] NOT NULL DEFAULT '{}',                        -- team ids when scope_type='team'
  reason text NOT NULL CHECK (length(reason) BETWEEN 10 AND 1000),
  ticket_ref text,
  consent_state text NOT NULL DEFAULT 'pending' CHECK (consent_state IN ('pending','approved','denied','emergency')),
  customer_consent boolean NOT NULL DEFAULT false,               -- true only when consent_state='approved' by a company Owner/Admin
  consent_by_id uuid, consent_at timestamptz,
  cosigned_by_id uuid,                                      -- second instance admin for emergency grants
  starts_at timestamptz, expires_at timestamptz NOT NULL,
  revoked_at timestamptz, revoked_by_id uuid, revoke_reason text,
  last_used_at timestamptz, use_count int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version int NOT NULL DEFAULT 1,
  CHECK (expires_at > coalesce(starts_at, created_at)),
  CHECK (expires_at <= coalesce(starts_at, created_at) + CASE access_level WHEN 'write' THEN interval '8 hours' ELSE interval '72 hours' END),
  CHECK (consent_state <> 'approved' OR (customer_consent AND consent_by_id IS NOT NULL)),
  CHECK (consent_state <> 'emergency' OR cosigned_by_id IS NOT NULL),
  CHECK (scope_type = 'workspace' OR cardinality(scope_ids) > 0),
  UNIQUE (workspace_id, id)
);
CREATE INDEX ix_support_grants_active ON support_access_grants (workspace_id, grantee_user_id) WHERE revoked_at IS NULL;
CREATE INDEX ix_support_grants_expiry ON support_access_grants (expires_at) WHERE revoked_at IS NULL;
```
Active iff `consent_state IN ('approved','emergency')`, `revoked_at IS NULL`, `starts_at <= now() < expires_at`. The `emergency` state is allowed only when `control.tenant_placements.support_access_policy='operator_emergency'`; trigger copies that fact via `app.workspace_support_policy()` (set by the placement, readable function). Retention: kept for life of the workspace (security audit). `trg_bump_authz_version` attached (column `revoked_at`, `expires_at`, `consent_state`). Events: `support_access.requested|approved|denied|used|revoked|expired`. Atoms: `workspace.support_access.manage` (company), `instance.tenant.support_access.request` (instance operator), `instance.tenant.support_access.cosign` (superadmin). Session behaviour: `multi-company-deployment.md` 4.4.

```sql
CREATE TABLE instance_operator_scopes (                          -- instance level (role draqen_auth/draqen_instance), no tenant access
  id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES instance_admins(user_id),   -- must have instance_admins.tier = 'operator'
  atoms text[] NOT NULL CHECK (cardinality(atoms) > 0),            -- subset of instance.* atoms (validated against permission_atoms where scope='instance')
  scope_kind text NOT NULL DEFAULT 'all' CHECK (scope_kind IN ('all','rings','workspaces','databases')),
  rings text[], workspace_ids uuid[], database_refs text[],
  expires_at timestamptz, granted_by_id uuid NOT NULL, revoked_at timestamptz, note text,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((scope_kind='rings') = (rings IS NOT NULL)), CHECK ((scope_kind='workspaces') = (workspace_ids IS NOT NULL)), CHECK ((scope_kind='databases') = (database_refs IS NOT NULL))
);
CREATE INDEX ix_operator_scopes_user ON instance_operator_scopes (user_id) WHERE revoked_at IS NULL;
```
Rules: only a superadmin (`instance.operator.manage`) writes it; the atoms `instance.account.ban`, `instance.plan.assign`, `instance.license.manage`, `instance.voucher.manage`, `instance.user.manage`, `instance.operator.manage`, `instance.tenant.delete` and `instance.tenant.support_access.cosign` can **never** be placed in `atoms` of an operator (CHECK in trigger); operators never receive atoms that read content. The authorizer evaluates `atoms` and scope against the target workspace's placement.

### 30.9 Other changes, seeds, migrations
- `feature_flags` gains `rings text[] null` (null = all rings; evaluated with the workspace's `tenant_placements.ring`).
- `usage_counters` metric registry (24.5) adds: `db_bytes` (gauge), `lambda_ms`, `queue_messages`, `egress_bytes`, `email_sent` (exists), `api_requests` (exists).
- `feature_registry` and `plan_entitlements` additions: `tenancy.schema`, `tenancy.silo`, `tenancy.region_choice`, `tenancy.dedicated_kms` (boolean, Enterprise true, all other plans false, `lock_mode='hide'`, alias none). An operator may place a company regardless of the entitlement (operator override recorded as `workspace_entitlement_overrides` with reason) so contracts can be honoured.
- `instance_config` seed keys: `tenancy.mode` (`single_db` | `multi_db`, default `single_db`), `tenancy.max_schemas_per_database` (200), `tenancy.default_ring` (`standard`), `tenancy.resolver.ttl_s` (30), `tenancy.resolver.stale_if_error_s` (600), `tenancy.limits.pooled.*`, `tenancy.limits.schema.*`, `tenancy.limits.silo.*` (rate_rps, burst, max_concurrency, jobs_max_running, jobs_per_minute), `tenancy.support_access.default_hours` (4), `tenancy.support_access.max_hours` (72), `tenancy.move.write_pause_target_s` (30), `tenancy.move.write_pause_max_s` (120), `tenancy.move.soak_hours` (48), `tenancy.move.max_readonly_s` (900), `tenancy.delete_grace_days` (30), `tenancy.slug_quarantine_days` (30), `tenancy.queue.max_batch_share` (0.5).
- View `instance.workspace_summary`: in `tenancy.mode='multi_db'` it is `SELECT ... FROM control.tenant_summary`; in `single_db` it stays the current definition.
- **Migrations (module `tenancy`, expand-only, folder `db/migrations/tenancy/`):** `0001_control_schema` (schema, roles, `tenant_databases`, `tenant_placements`, `set_placement`, guards, seed `primary` placement for every existing workspace); `0002_limits_moves_fleet` (`tenant_limits`, `tenant_moves`, fleet tables); `0003_indexes_summary` (realm/member index, `tenant_summary`, `tenant_usage_rollup` and first partitions); `0004_fence_keys` (`app.tenant_fence`, `assert_fence`, `set_fence`, `tenant_data_keys`, `set_context` extension in cooperation with 01); `0005_support_operator` (`support_access_grants`, `instance_operator_scopes`, `instance_admins.tier`, seeds above). Backfill for an existing single-DB deployment: one `tenant_placements` row per workspace (`database_ref='primary'`, `tier='pooled'`, `epoch=1`, `status` from `workspaces.status`), one `tenant_fence` row, indexes filled from existing `auth_realms`/`workspace_members`; the migration is idempotent.

### 30.10 Invariants
| # | Invariant | Enforced by |
|---|---|---|
| T1 | A company has exactly one placement row; `database_ref/tier/schema_name` change only through `control.set_placement` with the expected epoch | PK, trigger, function |
| T2 | At most one active company per silo database; schema names unique per database | partial unique indexes |
| T3 | Every transaction of a tenant runs only if the target database fence for `(workspace_id, epoch)` is `active` (or `read_only` for read-only transactions) | `app.assert_fence` in `set_context` |
| T4 | Secrets columns of `control` contain references, never DSNs or passwords | CHECK constraints, secret-scan test |
| T5 | Slug unique across the deployment, quarantined 30 days after deletion | unique index + tombstone |
| T6 | An operator can never hold ban/plan/licence/user/operator-management atoms | trigger on `instance_operator_scopes` |
| T7 | Support grants have a hard expiry (<= 72 h, `write` <= 8 h) and only an Owner/Admin consent (or a co-signed emergency where the placement policy allows) activates them | CHECKs, trigger |
| T8 | Move and delete never run while another move is active for the company | `ux_tenant_moves_active` |

### 30.11 DECISIONS-NEEDED (this section)
`D-MC-3` (control plane location), `D-MC-5` (emergency support), `D-MC-6` (key model), `D-MC-7` (user projection), `D-MC-12` (schema cap), `D-MC-13` (operator modelling); defaults as in `multi-company-deployment.md` section 14. Requests to 01 (`instance_admins.tier`, `set_context` argument, user projection flag) are listed in section 11 of that guide.

## 31. Archive tiering (F30, Nov 20): cold storage for old closed issues

Owner of this section: 06 (platform), written for `features/F30-archive-tiering.md`. Owner decision (batch 13, Nov 20): issues closed more than `archive.after_days` (default 365) move from hot Postgres to object storage; the `issues` row stays as a **stub** so keys, links, parent and relation pointers and title search keep working. Feature flag `features.archive`, default off. Migrations: `db/migrations/platform/0040_archive_tiering.sql` (tags continue the section 22 numbering of this file).

### 31.1 Overview and ownership
| Table | Purpose | Written by |
|---|---|---|
| `archive_manifests` | one row per archive object (one JSONL file of zstd frames per workspace, month and sequence) with checksum, size, key reference and state | job `archive.tier_issues` and `archive.rewrite_object` |
| `archive_runs` | one row per workspace and day: cutoff, counters, state (idempotence and admin visibility) | job `archive.tier_issues` |
| `archive_tombstones` | pending and applied removals of single issues inside immutable archive objects (GDPR erasure, retention purge, legal removal) | erasure and purge paths, job `archive.rewrite_object` |
| `issue_external_ids` (31.9) | every external or source id an issue has from migration (Jira key, Linear identifier and uuid, GitHub or GitLab ref, other importer ids); searchable on stubs (D-F30-3, owner decision Nov 20) | importers (same transaction as `external_refs`), sync connectors, F04 manual add |
| `issue_archive_search` (31.10) | 1:1 search projection of a stub: settings version and the optional description excerpt | job `archive.tier_issues`, job `archive.rebuild_stubs` |
| `issues` (additive columns, 31.5) | stub marker and archive pointer | job and restore path |

Archived content = the issue row payload (`description_json`, `description_text`, `acceptance_criteria_json`, `resolution_notes_json`, `custom`) plus the child rows keyed by `issue_id` that carry content: `comments` (with `reactions`, `mentions`), `attachments` metadata and, via the object store, the files themselves are **not** copied (they stay in the files bucket with their own retention; the archive record keeps the file ids), `checklist_items`, `worklogs`, `issue_events` (history), `issue_text_versions`, `issue_versions`, `field_change_backups`, `issue_undo_entries`, `issue_sla`/`issue_sla_pauses`, `email_messages` and `issue_email_participants`, `csat_*`, `git_links`, `chat_thread_links`. Rows that other tables point at and that are cheap stay hot: `issue_assignees`, `issue_labels`, `issue_components`, `issue_relations`, `issue_subscribers`, `cycle_completion_items`, `customer_request_issues`, `kb_deflections`, `notifications` (user inbox rows keep their own retention). The exact per-table decision (archive, keep hot, drop) is the F30-U02 inventory and is validated by the S12 spike.

### 31.2 `archive_manifests`
```sql
CREATE TABLE archive_manifests (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  period date NOT NULL CHECK (period = date_trunc('month', period)::date),   -- month of closed_at (UTC)
  seq smallint NOT NULL DEFAULT 1,                                            -- several objects per month when one exceeds 256 MB
  store_ref text NOT NULL,                                                    -- ObjectStore adapter id, e.g. 's3:archive' (ADR-014)
  object_key text NOT NULL,                                                   -- ws/<workspace_id>/issues/<yyyy>/<mm>/<seq>.jsonl.zst-frames
  index_key text NOT NULL,                                                    -- sidecar index object: issue_id, key, offset, length, sha256 per frame
  format text NOT NULL DEFAULT 'jsonl_zstd_frames' CHECK (format IN ('jsonl_zstd_frames')),
  schema_version smallint NOT NULL DEFAULT 1,
  issue_count int NOT NULL CHECK (issue_count >= 0),
  byte_size bigint NOT NULL CHECK (byte_size >= 0),
  sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),                     -- of the whole object, checked before any hot row is cleared
  data_key_enc bytea NOT NULL,                                                -- per-object data key wrapped by the workspace key (tenant_data_keys); never the plain key
  key_epoch int NOT NULL,
  state text NOT NULL DEFAULT 'writing' CHECK (state IN ('writing','verified','live','rewriting','deleted')),
  verified_at timestamptz NULL, deleted_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, object_key),
  UNIQUE (workspace_id, period, seq)
);
-- RLS-STD
CREATE INDEX ix_am_period ON archive_manifests (workspace_id, period DESC) WHERE state IN ('verified','live');
CREATE INDEX ix_am_open ON archive_manifests (updated_at) WHERE state IN ('writing','rewriting');   -- janitor for abandoned writes
```
Indexes: `ix_am_period (workspace_id, period DESC) WHERE state IN ('verified','live')` (manifest list for the admin page and rewrite jobs); `ix_am_open (updated_at) WHERE state IN ('writing','rewriting')` (janitor for abandoned writes).

State flow: `writing` (object upload) -> `verified` (read back, checksum and frame count equal) -> `live` (hot rows cleared, stubs point here). `rewriting` while a tombstone batch is applied; `deleted` after the whole object is purged (workspace deletion or all issues erased). Events: `archive.object_written`, `archive.object_deleted` (audit_log; see `catalogs/addenda/F30-events.md`).

### 31.3 `archive_runs`
```sql
CREATE TABLE archive_runs (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  day date NOT NULL,
  cutoff timestamptz NOT NULL,                        -- now() - archive.after_days at run start
  state text NOT NULL DEFAULT 'running' CHECK (state IN ('running','done','partial','failed','skipped')),
  skip_reason text NULL CHECK (skip_reason IN ('flag_off','legal_hold','banned','object_store_down','lock_busy')),
  candidates int NOT NULL DEFAULT 0, archived int NOT NULL DEFAULT 0, failed int NOT NULL DEFAULT 0,
  bytes_written bigint NOT NULL DEFAULT 0, hot_bytes_freed_estimate bigint NULL,
  cursor jsonb NULL,                                  -- {closed_at, id} resume position
  error_code text NULL, finished_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, day)
);
-- RLS-STD
CREATE INDEX ix_ar_day ON archive_runs (workspace_id, day DESC);
```
Indexes: `ix_ar_day (workspace_id, day DESC)` (admin history). Retention: 400 days (SYS purge, same job as `daily_job_runs`). Idempotence: the unique `(workspace_id, day)` makes a re-delivered job resume the same run.

### 31.4 `archive_tombstones`
```sql
CREATE TABLE archive_tombstones (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  issue_id uuid NOT NULL,                             -- no FK: the stub may already be purged
  manifest_id uuid NOT NULL,                          -- composite FK archive_manifests
  reason text NOT NULL CHECK (reason IN ('erasure_request','retention_purge','workspace_delete','legal_removal')),
  requested_by_id uuid NULL, requested_at timestamptz NOT NULL DEFAULT now(),
  state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','applied','blocked_legal_hold')),
  applied_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, issue_id, manifest_id)
);
-- RLS-STD
CREATE INDEX ix_at_pending ON archive_tombstones (workspace_id, manifest_id) WHERE state = 'pending';
```
Indexes: `ix_at_pending (workspace_id, manifest_id) WHERE state = 'pending'` (rewrite job input).

A pending tombstone hides the issue immediately (the read path checks it); the physical removal happens when job `archive.rewrite_object` rewrites the object without that frame (batched, at most once a day per object, and within 30 days of the request). Retention: applied rows kept 400 days as the erasure record (no personal data: ids only).

### 31.5 Additive columns on `issues`
```sql
ALTER TABLE issues
  ADD COLUMN storage_tier text NOT NULL DEFAULT 'hot' CHECK (storage_tier IN ('hot','archived')),
  ADD COLUMN archive_manifest_id uuid NULL,           -- composite FK archive_manifests(workspace_id, id) ON DELETE RESTRICT
  ADD COLUMN archive_offset bigint NULL,              -- byte range of this issue's frame in the object
  ADD COLUMN archive_length int NULL,
  ADD COLUMN tiered_at timestamptz NULL,              -- when the job cleared the hot payload
  ADD COLUMN archive_exempt_until timestamptz NULL,   -- set by admin unarchive: the job skips the issue until then
  ADD CONSTRAINT issues_archive_ptr CHECK ((storage_tier = 'archived') = (archive_manifest_id IS NOT NULL AND archive_offset IS NOT NULL AND archive_length IS NOT NULL));
CREATE INDEX ix_issues_archive_candidates ON issues (workspace_id, (COALESCE(completed_at, canceled_at)), id)
  WHERE storage_tier = 'hot' AND status_category IN ('completed','canceled') AND deleted_at IS NULL;
CREATE INDEX ix_issues_archive_manifest ON issues (workspace_id, archive_manifest_id) WHERE storage_tier = 'archived';
```
Indexes added to `issues`: `ix_issues_archive_candidates (workspace_id, (COALESCE(completed_at, canceled_at)), id) WHERE storage_tier = 'hot' AND status_category IN ('completed','canceled') AND deleted_at IS NULL` (daily candidate scan; partial, so only closed hot rows are indexed); `ix_issues_archive_manifest (workspace_id, archive_manifest_id) WHERE storage_tier = 'archived'` (rewrite and purge by object).

A stub keeps: `id`, `workspace_id`, `team_id`, `number`, `issue_type_id`, `title`, `status_id`, `status_category`, `priority`, `assignee_id`, `created_by_id`, `parent_id`, `project_id`, `cycle_id`, `merged_into_issue_id`, `completed_at`, `canceled_at`, `visibility`, `security_level_id`, `created_at`, `updated_at`, `version`, the counters and the archive pointer. The job sets `description_json`, `description_text`, `acceptance_criteria_json`, `resolution_notes_json` to NULL and `custom` to `'{}'`; the generated `search` vector then contains the title only. A trigger `issues_archive_guard` rejects any user-facing update of a stub (service error `issue_archived`, HTTP 409) unless the session flag `app.archive_restore='on'` (admin unarchive and the job) is set. Counters `team_issue_counts` are unchanged by tiering (closed issues are not counted as LIVE open work; archived-by-tier issues still count as existing for the plan limit, see F30 RULE-14).

### 31.6 Registry contributions
| Kind | Key | Value |
|---|---|---|
| Feature flag | `features.archive` | boolean, default **false**, workspace scope, admin-enabled (superadmin can force off) |
| Setting | `archive.after_days` | int 90..1825, default 365, workspace scope, lockable, `sync.scope_days` is capped at this value |
| Setting | `archive.restore_cache_ttl_s` | int 0..3600, default 300 |
| Setting | `archive.include_in_search_default` | boolean, default false |
| Setting | `archive.stub_search_fields` | json (schema 31.11), workspace scope, written by the migration wizard step "What stays searchable after archive" and editable by admins with `archive.manage`; defaults in 31.11; a change enqueues `archive.rebuild_stubs` |
| Entitlement | `archive_tiering` | boolean per plan (F30 D-F30-6 default: Plus and above) |
| Usage metrics (`usage_counters`) | `archive_bytes`, `archive_issues`, `archive_restores` | gauges and counter, metered for storage billing |
| Job kinds | `archive.tier_issues`, `archive.verify_object`, `archive.rewrite_object`, `archive.janitor`, `archive.meter`, `archive.rebuild_stubs` | see `jobs-and-schedulers.md` 4.9a |

### 31.7 Invariants
| # | Invariant | Enforced by |
|---|---|---|
| A1 | A stub points at exactly one `live` manifest, offset and length | CHECK `issues_archive_ptr`, FK, job order |
| A2 | Hot payload is cleared only after the object is read back and its checksum and frame count match | job state machine, test |
| A3 | Archive objects are encrypted with a per-object key wrapped by the workspace key and live under the per-tenant prefix `ws/<workspace_id>/`; only the API reads them | KMS grants, bucket policy, adapter tests |
| A4 | A workspace with `legal_hold` is never tiered and never rewritten; erasure tombstones stay `blocked_legal_hold` | job guard |
| A6 | Every external id an issue had at tiering time is on `issue_external_ids` (the table is never cleared by tiering) and inside the frame; unique per `(workspace_id, source, external_id)` | unique index, job test |
| A7 | `issue_archive_search.excerpt` is NULL unless `archive.stub_search_fields.excerpt.enabled`, never longer than `excerpt.chars`, and is deleted with an erasure tombstone in the same transaction | CHECK, tombstone path, test |
| A5 | Every read of an archived issue passes the same visibility and security-level predicate as a hot read, evaluated on the stub columns | handler, tenant isolation tests |

### 31.8 Migrations
`0040_archive_tiering.sql` (tables incl. `issue_external_ids` and `issue_archive_search`, columns, indexes, trigger), `0041_archive_seed.sql` (registry rows, entitlement, job kinds), `0042_issue_external_ids_backfill.sql` (batched copy of `external_refs` rows with `entity_type='issue'` and `kind IN ('origin','link','old_key')` into `issue_external_ids`, idempotent on the unique index; runs before the first tiering run, see F30 RULE-21). Additive and expand-only; `issues` gets a metadata-only `ADD COLUMN ... DEFAULT 'hot'` on Postgres 11+ (no table rewrite); the candidate index is built `CONCURRENTLY` in its own migration step.

### 31.9 `issue_external_ids`
Purpose (D-F30-3, owner decision Nov 20): the typed, indexed list of **every** external id an issue carries from migration, so stubs of archived issues can be found by Jira key (`ABC-123`), Linear identifier (`ENG-45`) or Linear uuid, GitHub or GitLab issue ref, or any other importer source id. An issue can have several rows (migrated from Jira and then Linear, or a Linear issue with identifier and uuid). The table is a **lookup projection** of `external_refs` (02 3.27, kinds `origin` and `link`, plus `old_key`): `external_refs` stays the idempotency and sync map; this table exists because it carries the issue-only, lower-cased trigram index that a polymorphic table cannot afford. Writers keep both in one transaction.
```sql
CREATE TABLE issue_external_ids (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  issue_id uuid NOT NULL,                              -- composite FK issues(workspace_id, id) ON DELETE CASCADE
  source text NOT NULL CHECK (source ~ '^[a-z][a-z0-9_]{1,31}$'),   -- jira, jira_server, linear, github, gitlab, csv, other importer ids (open set, registry validated)
  id_kind text NOT NULL CHECK (id_kind IN ('key','uuid','ref','number')),   -- key = human key (ABC-123, ENG-45); uuid = source primary id; ref = owner/repo#123 or group/project#45; number = bare number
  external_id text NOT NULL CHECK (length(external_id) BETWEEN 1 AND 300),  -- the value people type and the importer saw
  external_url text NULL,
  external_ref_id uuid NULL,                           -- logical pointer to external_refs.id (no FK: external_refs is polymorphic and is purged separately)
  import_job_id uuid NULL,                             -- composite FK import_jobs(workspace_id, id) ON DELETE SET NULL (import_job_id)
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, source, external_id)
);
-- RLS-STD
CREATE INDEX ix_iei_issue ON issue_external_ids (workspace_id, issue_id);
CREATE INDEX ix_iei_lookup ON issue_external_ids (workspace_id, lower(external_id));
CREATE INDEX ix_iei_trgm ON issue_external_ids USING gin (workspace_id, lower(external_id) gin_trgm_ops);
CREATE INDEX ix_iei_import_job ON issue_external_ids (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL;
```
Constraints: PK; `unique(workspace_id, id)`; **unique `(workspace_id, source, external_id)`** (one issue per source id; a second claim of the same source id is a conflict the importer resolves through `on_existing`, F21 RULE-21); composite tenant FKs `issue_id` (CASCADE) and `import_job_id` (SET NULL (import_job_id)).
Indexes: `ix_iei_issue (workspace_id, issue_id)` (child list of an issue and the cascade FK check); `ix_iei_lookup (workspace_id, lower(external_id))` (exact, case-insensitive lookup for `GET /v1/issues/by-external-id` and the search box when the query looks like a key); `ix_iei_trgm gin (workspace_id, lower(external_id) gin_trgm_ops)` (prefix and substring lookup of source ids in search; `btree_gin` makes the tenant column leading; ids are short so posting lists stay small); `ix_iei_import_job (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL` (rollback and import report).
RLS: standard. Retention: kept with the issue and the stub; deleted by the cascade when the stub is purged (including erasure) and by import rollback; **never** cleared by tiering. Events: none directly (changes ride `issue.updated` for hot issues; the importer logs counts in `import_jobs.stats`). Permissions: read through `issue.read` and the issue's visibility predicate (the lookup joins `issues`); writes only by the importer (`import.create`), sync connectors and F04 add-external-id (`issue.update`), never on a stub. Backfill: migration `0042` copies existing `external_refs` rows.
Key rules: Linear gets two rows per issue (`id_kind='key'` `ENG-45`, `id_kind='uuid'`); `old_key` aliases (`DQ-5`) are copied with `source='draqen_key'`; Jira gets the issue key and, when known, the numeric id (`id_kind='number'`); GitHub and GitLab store `owner/repo#123` (`ref`). A moved Jira issue (old key) is stored as an additional `key` row. The frame of an archived issue contains these rows so `archive.rebuild_stubs` can recreate them.

### 31.10 `issue_archive_search`
Purpose: the searchable projection of a stub that goes beyond the stub columns. One row per tiered issue, written by `archive.tier_issues` in the clearing transaction and rewritten by `archive.rebuild_stubs`. It carries the **version of the workspace setting** `archive.stub_search_fields` the stub was built with and, only if the admin enabled it, a short **excerpt** of the description (first N characters, default 200). Full text and body search still do not exist for archived issues (F30 D-F30-3).
```sql
CREATE TABLE issue_archive_search (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  issue_id uuid NOT NULL,                              -- composite FK issues(workspace_id, id) ON DELETE CASCADE
  fields_version int NOT NULL,                         -- archive.stub_search_fields.version used to build this row
  excerpt text NULL CHECK (excerpt IS NULL OR length(excerpt) <= 1000),   -- first N characters of description_text; NULL when the excerpt is off
  excerpt_chars smallint NULL CHECK (excerpt_chars IS NULL OR excerpt_chars BETWEEN 50 AND 1000),
  search tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(excerpt, ''))) STORED,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, issue_id),
  CHECK ((excerpt IS NULL) = (excerpt_chars IS NULL))
);
-- RLS-STD
CREATE INDEX ix_ias_search ON issue_archive_search USING gin (workspace_id, search) WHERE excerpt IS NOT NULL;
CREATE INDEX ix_ias_version ON issue_archive_search (workspace_id, fields_version);
```
Indexes: `ix_ias_search gin (workspace_id, search) WHERE excerpt IS NOT NULL` (excerpt search, partial: only workspaces that turned the excerpt on pay for it); `ix_ias_version (workspace_id, fields_version)` (the rebuild job finds stubs with `fields_version < current`, resumable by cursor); the unique `(workspace_id, issue_id)` doubles as the FK index.
RLS: standard; the excerpt is read only through the issue's visibility predicate (security level, customer visibility), as the title is. Retention: deleted by the cascade with the stub, **and** the row's excerpt is deleted in the same transaction as an erasure tombstone is written (A7), and when an admin unarchives the issue (the row is removed). The excerpt is plaintext in Postgres: it is the only archived body text that stays hot, so it is off by default and the admin page and wizard say so. Events: none; `setting.updated` covers the change, `archive.stub_rebuild_completed` the rebuild.

### 31.11 `archive.stub_search_fields` (setting schema)
Workspace setting, JSON, validated by the registry (`additionalProperties: false`). Written at migration time (wizard step "What stays searchable after archive") and editable later with `archive.manage` (Admin > Data > Archive).
```json
{"v":1,"version":1,
 "fields":{"assignee":true,"labels":true,"status":true,"project":true,"team":true,"created_at":true,"closed_at":true},
 "excerpt":{"enabled":false,"chars":200}}
```
| Field | Always on | Default | Meaning on archived results |
|---|---|---|---|
| title, Draqen key | yes, not removable | on | match by word prefix (title) and key prefix |
| source ids (`issue_external_ids`) | yes, not removable | on | match by exact or prefix value, any source |
| `assignee`, `labels`, `status`, `project`, `team` | no | on | the filter is offered and accepted on archived results; when off the API answers `422 filter_not_searchable` for that field with `include_archived=true` |
| `created_at`, `closed_at` | no | on | date range filters and sort |
| `excerpt.enabled` | no | **off** | matches the first `chars` characters of the description; `chars` 50..1000, default 200 |
`version` is incremented by the service on every change. Only stub **facets** are gated by the setting; the stub columns themselves stay because pointers, visibility and relation chips need them. Rebuild cost: toggling a facet is metadata only (no object reads). Enabling the excerpt or raising `chars` needs one ranged object GET plus decrypt per archived issue (job `archive.rebuild_stubs`, same read path as restore-on-read): about 20,000 issues per invocation, so a 100,000-issue workspace is about 100,000 GET requests (about USD 0.04 at the S3 list price for GET, unverified) and 5 invocations, throttled to protect Neon. Turning the excerpt off or lowering `chars` is a database-only update. The change is accepted at once; results use the old values until the job finishes (admin page shows progress).

## 32. Strict data rules: per-device browser store keys (F17, Nov 20, D-BDB-8)

Owner of this section: 06 (platform), written for `features/F17-notifications-realtime.md` section 8.9a and `browser-database.md` section 16. Owner decision (batch 14, Nov 20): browser-side encryption at rest is **off by default**; the workspace policy `security.strict_data_rules` (entitlement `strict_data_rules`, default off, Enterprise or add-on) forces the strict profile, whose encryption uses a **server-issued per-device key** derived by HKDF. This section holds the only new table, the registry contributions and the invariants. The policy value itself is an ordinary `settings` row (R4); no policy table exists. Migration: `db/migrations/platform/0043_browser_store_keys.sql` (tags continue the section 22 numbering of this file).

### 32.1 `browser_store_keys`
Purpose: one row per (workspace, user, browser profile) that has asked for an encryption key. It stores **no key**: it stores the random **salt** and the **epoch** from which the device key is derived (HKDF-SHA256 over the workspace data key `tenant_data_keys.generation = root_generation`, with `key_salt` as salt and `workspace|user|device|epoch` in `info`). Zeroing `key_salt` is the **crypto-shred**: the device key can no longer be derived, so the encrypted IndexedDB copy on that device is unreadable for good. A graceful rotation keeps the previous epoch and salt for 7 days so the client can re-encrypt without losing unsent work.
```sql
CREATE TABLE browser_store_keys (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL,                                -- FK users(id), R21 credential kind
  device_id uuid NOT NULL,                              -- random id created by the browser once per profile (meta and device index); not a fingerprint
  session_id uuid NULL,                                 -- composite FK user_sessions(workspace_id, id) ON DELETE SET NULL (session_id); the session of the last unlock
  label text NULL CHECK (label IS NULL OR char_length(label) <= 80),   -- browser family and OS, from the user agent (display in "my devices")
  last_ip inet NULL,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','revoked')),
  key_epoch int NOT NULL DEFAULT 1 CHECK (key_epoch >= 1),
  key_salt bytea NULL CHECK (key_salt IS NULL OR octet_length(key_salt) = 32),   -- NULL when revoked (shredded)
  root_generation int NOT NULL,                         -- composite FK tenant_data_keys(workspace_id, generation); the workspace data key generation used as HKDF input
  prev_key_epoch int NULL,                              -- graceful rotation window: previous epoch, salt and generation
  prev_key_salt bytea NULL CHECK (prev_key_salt IS NULL OR octet_length(prev_key_salt) = 32),
  prev_root_generation int NULL,                        -- logical reference to tenant_data_keys.generation (no FK: that generation may be retired before the row is cleaned)
  prev_valid_until timestamptz NULL,
  rotated_at timestamptz NOT NULL DEFAULT now(),        -- when key_epoch last changed (drives security.strict_key_rotate_days)
  policy_version int NOT NULL,                          -- strict policy version at the last issue
  last_issued_at timestamptz NOT NULL DEFAULT now(),
  issue_count int NOT NULL DEFAULT 1 CHECK (issue_count >= 1),
  revoked_at timestamptz NULL,
  revoke_reason text NULL CHECK (revoke_reason IN ('sign_out','device_removed','session_revoked','member_removed','banned','user_rotated','admin_rotated','policy_disabled','workspace_deleted','cap_evicted','idle_expired')),
  revoked_by_type text NULL, revoked_by_id uuid NULL,   -- polymorphic actor (S9 vocabulary): user, system; NULL id = system
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, user_id, device_id),
  CHECK ((status = 'active') = (key_salt IS NOT NULL)),
  CHECK ((status = 'revoked') = (revoked_at IS NOT NULL AND revoke_reason IS NOT NULL)),
  CHECK ((prev_key_epoch IS NULL) = (prev_key_salt IS NULL) AND (prev_key_epoch IS NULL) = (prev_valid_until IS NULL) AND (prev_key_epoch IS NULL) = (prev_root_generation IS NULL))
);
-- RLS-STD plus a second RESTRICTIVE policy: user_id = app.user_id (the unlock path only ever touches the caller's own rows)
CREATE INDEX ix_bsk_user ON browser_store_keys (workspace_id, user_id) WHERE status = 'active';
CREATE INDEX ix_bsk_session ON browser_store_keys (workspace_id, session_id) WHERE status = 'active' AND session_id IS NOT NULL;
CREATE INDEX ix_bsk_root ON browser_store_keys (workspace_id, root_generation);
CREATE INDEX ix_bsk_idle ON browser_store_keys (last_issued_at) WHERE status = 'active';
CREATE INDEX ix_bsk_prev ON browser_store_keys (prev_valid_until) WHERE prev_key_epoch IS NOT NULL;
CREATE INDEX ix_bsk_purge ON browser_store_keys (revoked_at) WHERE status = 'revoked';
```
Constraints: PK; `unique(workspace_id, id)`; `unique(workspace_id, user_id, device_id)` (the upsert target of the unlock call); the four CHECKs above (an active row has a salt, a revoked row has none and a reason; the previous-epoch columns are all set or all null); FKs `user_id` to `users(id)`, `(workspace_id, session_id)` to `user_sessions` (SET NULL (session_id)), `(workspace_id, root_generation)` to `tenant_data_keys` (no action: a generation with `status='shredded'` keeps its row).
Indexes: `ix_bsk_user (workspace_id, user_id) WHERE status = 'active'` (device cap check of 10 per user, "my devices", revoke all for a member); `ix_bsk_session (workspace_id, session_id) WHERE status = 'active' AND session_id IS NOT NULL` (revoke on `auth.session_revoked`, also the FK check); `ix_bsk_root (workspace_id, root_generation)` (FK support and "which devices depend on this data key generation" when a generation is shredded); `ix_bsk_idle (last_issued_at) WHERE status = 'active'` (revoke after 180 days without an unlock, `idle_expired`); `ix_bsk_prev (prev_valid_until) WHERE prev_key_epoch IS NOT NULL` (clear expired previous keys); `ix_bsk_purge (revoked_at) WHERE status = 'revoked'` (purge 90 days after revoke).
RLS: tenant policy plus a **RESTRICTIVE** policy `AS RESTRICTIVE FOR ALL USING (user_id = nullif(current_setting('app.user_id', true), '')::uuid)`; admins never read rows: the admin page reads aggregates through the `SECURITY DEFINER` function `app.strict_device_stats(workspace_id)` (counts of active devices, devices per user bucket, oldest epoch age; no ids, no salts) and per-user lists through the service with the target user set explicitly (needs `security_policy.manage`, audited). `GRANT SELECT, INSERT, UPDATE, DELETE` to `draqen_app`; `key_salt` and `prev_key_salt` are never selected by list queries (a view `browser_store_keys_public` omits them; code reads the salts only inside the derive function).
Retention: purged 90 days after `revoked_at`; active rows unused for 180 days are revoked (`idle_expired`) first. Both run in the existing hourly job `auth.gc_sessions` (extended, no new job kind); expired `prev_*` columns are cleared by the same sweep. No separate retention key (it follows `identity.sessions`, 90 d).
Events (see `catalogs/addenda/F17-events.md`): `browser_store_key.registered`, `.rotated`, `.revoked`, `.denied`; `strict_data_rules.enabled`, `.disabled`. Atoms: none new; `security_policy.manage` (write the policy, rotate all keys, remove a user's devices), `security_policy.read`, `me.sessions.manage` (own devices).

### 32.2 Registry contributions
| Kind | Key | Value |
|---|---|---|
| Entitlement (`feature_registry`) | `strict_data_rules` | boolean, `lock_mode` `write_block` with one exception: **turning the policy off is always allowed** (a downgrade or an expired add-on never silently removes the protection; the admin can only switch it off, and the UI says why). Plan x entitlement: Free F, Pro F, Plus F, Enterprise T, Internal T; below Enterprise through the add-on `strict_data_rules` (13.5a) |
| Add-on key | `strict_data_rules` | added to the `workspace_addons.addon_key` CHECK list by migration `0043`; same rules as `docs_collab` (enabled by the instance superadmin, `409 already_included` on Enterprise) |
| Setting | `security.strict_data_rules` | boolean, default false, scope workspace only, `is_sensitive`, writer `security_policy.manage`; write refused with `403 entitlement_required` unless entitled (the disable direction is exempt) |
| Setting | `security.strict_local_storage` | enum `encrypted`, `memory`, default `encrypted`, workspace |
| Setting | `security.strict_key_rotate_days` | integer 0..365, default 90, 0 = never |
| Setting | `sync.at_rest_encryption` | enum `off`, `device_key`, default `off`; while the policy is on the resolver returns `device_key` with source `strict_data_rules` and writes return `409 setting_locked` |
| Settings overlay | strict profile rows | the caps and forced values of `browser-database.md` 16.2 live in code (`internal/strictdata/overlay.go`) as one declarative table, not as rows |
| Rate limits (`rate_limit_buckets`) | `endpoint:sync.storage_key` | subjects `user` (20 per hour, burst 10), `identifier` (sha256 of `device_id`, 6 per minute), `ip` (60 per minute) |
| Instance config | `strict_data.max_devices_per_user` (10), `strict_data.prev_key_days` (7) | deploy-time defaults, not registry rows |

### 32.3 Invariants
| # | Invariant | Enforced by |
|---|---|---|
| K1 | No device key, no workspace data key and no salt is ever returned by a list or read API, written to a log, an event payload or the audit log; the only response carrying a key is `POST /v1/sync/storage-key` with `Cache-Control: no-store` | log scrubber field names, contract test, code review checklist |
| K2 | An `active` row always has `key_salt`; a `revoked` row never has one (and never has `prev_key_salt`) | CHECKs, revoke function zeroes both in one statement |
| K3 | A device key is a pure function of (data key generation, salt, workspace, user, device, epoch); the server stores nothing from which it could be read | derive function, known-answer tests |
| K4 | Enabling the policy never issues keys retroactively for plaintext data: the client migrates (browser-database 16.2) | client tests |
| K5 | Disabling the policy revokes every active row of the workspace in one transaction before the setting change is committed (no window with the policy off and live keys) | `strictdata.Disable` transaction, test |
| K6 | At most `strict_data.max_devices_per_user` active rows per user; the least recently issued one is revoked (`cap_evicted`) | unlock transaction, test |
| K7 | A row can only be read or changed through the caller's own `user_id` (RESTRICTIVE policy) except by the `SECURITY DEFINER` stats function and the service-role revoke paths | RLS tests |

### 32.4 Migrations
`0043_browser_store_keys.sql` (table, indexes, RLS, view, stats function, `workspace_addons.addon_key` CHECK extended to `('docs_collab','strict_data_rules')`), `0044_strict_data_rules_seed.sql` (registry rows, entitlement and plan matrix, rate-limit dimension, `auth.gc_sessions` sweep clauses). Additive and expand-only; the CHECK extension is a constraint swap (`NOT VALID` then `VALIDATE`).

## DB fix pass (Nov 20)

Generated from the findings of `db/EXTRACT-REPORT.md` and verified in `db/DATA-MODEL-FIX-LIST.md`. Everything below is additive and uses the existing table and column names; the statements are one per line so `db/extract.py` merges them into the tables above (they appear in `schema.json` and the explorer). Nothing here changes an event name, a permission atom or a column meaning.

Summary for this file: 9 unique constraints, 72 foreign keys (composite tenant FKs unless noted), 46 FK-support indexes, 5 `created_at`/`updated_at` columns, 237 reference decisions.

### What else changed in this file

- **Prose-only definitions converted to `Columns` tables** (11): `daily_job_runs`, `invoices`, `managed_secret_versions`, `managed_secrets`, `plan_entitlements`, `retention_targets`, `subscriptions`, `translation_settings`, `usage_events`, `voucher_redemptions`, `workspace_discounts`. Each got a `**Columns of ...**` block next to its prose with name, type, null, default and notes, plus PK / unique / FK / check / index lines. Types, nullability or defaults the prose did not state use the convention default and are marked `(assumed)` in the notes; no semantics were added.
- `daily_job_runs.workspace_id` is stored as the nil uuid for instance sweeps instead of NULL so the PK `(job, day, workspace_id)` is expressible; `text_conditions` (7.1.1) is a JSONB value schema, not a table (extractor fix).
- `audit_log.elevation_id` is documented as a logical reference without FK (it was read as an FK).
- Composite-FK convention reminder (00-conventions section 2): every `x_id` pointing at a tenant table is `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; user references in tenant tables point at `workspace_members(workspace_id, user_id)` in 04 and at `users(id)` elsewhere (decision D-DB-1 in `db/DATA-MODEL-FIX-LIST.md`).

### DDL additions (this file's tables)

```ddl
ALTER TABLE browser_store_keys ADD CONSTRAINT fk_browser_store_keys_root_generation FOREIGN KEY (workspace_id, root_generation) REFERENCES tenant_data_keys (workspace_id, generation); -- composite tenant FK (32.1); `tenant_data_keys` has unique (workspace_id, generation)
ALTER TABLE browser_store_keys ADD CONSTRAINT fk_browser_store_keys_session_id FOREIGN KEY (workspace_id, session_id) REFERENCES user_sessions (workspace_id, id) ON DELETE SET NULL; -- composite tenant FK (32.1); the DB action is SET NULL (session_id)
ALTER TABLE browser_store_keys ADD CONSTRAINT fk_browser_store_keys_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE issue_archive_search ADD CONSTRAINT fk_issue_archive_search_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK (F30 31.10)
ALTER TABLE issue_external_ids ADD CONSTRAINT fk_issue_external_ids_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id) ON DELETE SET NULL; -- composite tenant FK (F30 31.9); the DB action is SET NULL (import_job_id)
ALTER TABLE issue_external_ids ADD CONSTRAINT fk_issue_external_ids_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id) ON DELETE CASCADE; -- composite tenant FK (F30 31.9)
ALTER TABLE chat_thread_links ADD CONSTRAINT uq_chat_thread_links_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE deployment_licences ADD CONSTRAINT uq_deployment_licences_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE glossaries ADD CONSTRAINT uq_glossaries_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE import_jobs ADD CONSTRAINT uq_import_jobs_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE import_mapping_presets ADD CONSTRAINT uq_import_mapping_presets_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE jobs ADD CONSTRAINT uq_jobs_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE notification_digests ADD CONSTRAINT uq_notification_digests_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE notifications ADD CONSTRAINT uq_notifications_workspace_id_id_created_at UNIQUE (workspace_id, id, created_at); -- target of composite FKs (referenced columns not covered by the PK)
ALTER TABLE sync_connectors ADD CONSTRAINT uq_sync_connectors_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE automation_detections ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE job_schedules ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_addons ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_addons ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workspace_plans ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE automation_detections ADD CONSTRAINT fk_automation_detections_api_key_id FOREIGN KEY (workspace_id, api_key_id) REFERENCES api_keys (workspace_id, id); -- composite tenant FK
ALTER TABLE automation_detections ADD CONSTRAINT fk_automation_detections_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE ban_events ADD CONSTRAINT fk_ban_events_actor_user_id FOREIGN KEY (actor_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE ban_events ADD CONSTRAINT fk_ban_events_deployment_licence_id FOREIGN KEY (workspace_id, deployment_licence_id) REFERENCES deployment_licences (workspace_id, id); -- composite tenant FK
ALTER TABLE channel_route_posts ADD CONSTRAINT fk_channel_route_posts_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE channel_route_targets ADD CONSTRAINT fk_channel_route_targets_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE channel_routes ADD CONSTRAINT fk_channel_routes_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE chat_thread_links ADD CONSTRAINT fk_chat_thread_links_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE chat_thread_links ADD CONSTRAINT fk_chat_thread_links_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE chat_thread_messages ADD CONSTRAINT fk_chat_thread_messages_comment_id FOREIGN KEY (workspace_id, comment_id) REFERENCES comments (workspace_id, id); -- composite tenant FK
ALTER TABLE export_jobs ADD CONSTRAINT fk_export_jobs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE export_jobs ADD CONSTRAINT fk_export_jobs_source_view_id FOREIGN KEY (workspace_id, source_view_id) REFERENCES saved_views (workspace_id, id); -- composite tenant FK
ALTER TABLE export_jobs ADD CONSTRAINT fk_export_jobs_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE export_schedules ADD CONSTRAINT fk_export_schedules_source_view_id FOREIGN KEY (workspace_id, source_view_id) REFERENCES saved_views (workspace_id, id); -- composite tenant FK
ALTER TABLE git_links ADD CONSTRAINT fk_git_links_author_user_id FOREIGN KEY (author_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE git_links ADD CONSTRAINT fk_git_links_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE git_links ADD CONSTRAINT fk_git_links_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pr_reviewers ADD CONSTRAINT fk_git_pr_reviewers_reviewer_user_id FOREIGN KEY (reviewer_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_author_user_id FOREIGN KEY (author_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_primary_issue_id FOREIGN KEY (workspace_id, primary_issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_project_id FOREIGN KEY (workspace_id, project_id) REFERENCES projects (workspace_id, id); -- composite tenant FK
ALTER TABLE git_pull_requests ADD CONSTRAINT fk_git_pull_requests_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE git_repo_links ADD CONSTRAINT fk_git_repo_links_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE git_repo_links ADD CONSTRAINT fk_git_repo_links_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE git_status_mappings ADD CONSTRAINT fk_git_status_mappings_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE git_status_mappings ADD CONSTRAINT fk_git_status_mappings_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE git_status_mappings ADD CONSTRAINT fk_git_status_mappings_to_status_id FOREIGN KEY (workspace_id, to_status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE glossaries ADD CONSTRAINT fk_glossaries_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE glossaries ADD CONSTRAINT fk_glossaries_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE glossary_entries ADD CONSTRAINT fk_glossary_entries_glossary_id FOREIGN KEY (workspace_id, glossary_id) REFERENCES glossaries (workspace_id, id); -- composite tenant FK
ALTER TABLE import_created_entities ADD CONSTRAINT fk_import_created_entities_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_errors ADD CONSTRAINT fk_import_errors_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_preset_id FOREIGN KEY (workspace_id, preset_id) REFERENCES import_mapping_presets (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_previous_job_id FOREIGN KEY (workspace_id, previous_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE import_jobs ADD CONSTRAINT fk_import_jobs_source_file_id FOREIGN KEY (workspace_id, source_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE import_placeholder_users ADD CONSTRAINT fk_import_placeholder_users_claimed_by_id FOREIGN KEY (claimed_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE import_placeholder_users ADD CONSTRAINT fk_import_placeholder_users_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE inbox_counters ADD CONSTRAINT fk_inbox_counters_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE incoming_webhook_endpoints ADD CONSTRAINT fk_incoming_webhook_endpoints_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE instance_operator_scopes ADD CONSTRAINT fk_instance_operator_scopes_granted_by_id FOREIGN KEY (granted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE integrations ADD CONSTRAINT fk_integrations_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE notification_deliveries ADD CONSTRAINT fk_notification_deliveries_digest_id FOREIGN KEY (workspace_id, digest_id) REFERENCES notification_digests (workspace_id, id); -- composite tenant FK
ALTER TABLE notification_digests ADD CONSTRAINT fk_notification_digests_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE notification_digests ADD CONSTRAINT fk_notification_digests_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE notification_prefs ADD CONSTRAINT fk_notification_prefs_set_by_id FOREIGN KEY (set_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE notification_user_settings ADD CONSTRAINT fk_notification_user_settings_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE purge_runs ADD CONSTRAINT fk_purge_runs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE push_subscriptions ADD CONSTRAINT fk_push_subscriptions_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE reminders ADD CONSTRAINT fk_reminders_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE retention_policies ADD CONSTRAINT fk_retention_policies_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE review_preferences ADD CONSTRAINT fk_review_preferences_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE review_user_state ADD CONSTRAINT fk_review_user_state_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE rule_chain_visits ADD CONSTRAINT fk_rule_chain_visits_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rule_delays ADD CONSTRAINT fk_rule_delays_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rule_references ADD CONSTRAINT fk_rule_references_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rule_schedules ADD CONSTRAINT fk_rule_schedules_rule_id FOREIGN KEY (workspace_id, rule_id) REFERENCES rules (workspace_id, id); -- composite tenant FK
ALTER TABLE rules ADD CONSTRAINT fk_rules_config_version_id FOREIGN KEY (workspace_id, config_version_id) REFERENCES config_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_consent_by_id FOREIGN KEY (consent_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_cosigned_by_id FOREIGN KEY (cosigned_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_grantee_user_id FOREIGN KEY (grantee_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_requested_by_id FOREIGN KEY (requested_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE support_access_grants ADD CONSTRAINT fk_support_access_grants_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE sync_connectors ADD CONSTRAINT fk_sync_connectors_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE user_integration_accounts ADD CONSTRAINT fk_user_integration_accounts_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE webhook_teams ADD CONSTRAINT fk_webhook_teams_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE webhook_teams ADD CONSTRAINT fk_webhook_teams_webhook_id FOREIGN KEY (workspace_id, webhook_id) REFERENCES webhooks (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_account_state ADD CONSTRAINT fk_workspace_account_state_deployment_licence_id FOREIGN KEY (workspace_id, deployment_licence_id) REFERENCES deployment_licences (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_account_state ADD CONSTRAINT fk_workspace_account_state_granted_by_id FOREIGN KEY (granted_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE workspace_account_state ADD CONSTRAINT fk_workspace_account_state_revoked_by_id FOREIGN KEY (revoked_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
CREATE INDEX ix_automation_detections_api_key_id ON automation_detections (workspace_id, api_key_id) WHERE api_key_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (api_keys)
CREATE INDEX ix_ban_events_deployment_licence_id ON ban_events (workspace_id, deployment_licence_id) WHERE deployment_licence_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (deployment_licences)
CREATE INDEX ix_channel_route_posts_issue_id ON channel_route_posts (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_chat_thread_messages_thread_link_id ON chat_thread_messages (workspace_id, thread_link_id); -- FK support: parent delete check and the children list of the parent (chat_thread_links)
CREATE INDEX ix_export_jobs_job_id ON export_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_export_jobs_source_view_id ON export_jobs (workspace_id, source_view_id) WHERE source_view_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (saved_views)
CREATE INDEX ix_export_jobs_source_view_id ON export_jobs (workspace_id, source_view_id) WHERE source_view_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (saved_views)
CREATE INDEX ix_export_jobs_team_id ON export_jobs (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_export_schedules_source_view_id ON export_schedules (workspace_id, source_view_id) WHERE source_view_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (saved_views)
CREATE INDEX ix_export_schedules_source_view_id ON export_schedules (workspace_id, source_view_id) WHERE source_view_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (saved_views)
CREATE INDEX ix_git_pull_requests_primary_issue_id ON git_pull_requests (workspace_id, primary_issue_id) WHERE primary_issue_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_git_pull_requests_project_id ON git_pull_requests (workspace_id, project_id) WHERE project_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (projects)
CREATE INDEX ix_git_pull_requests_team_id ON git_pull_requests (workspace_id, team_id); -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_git_status_mappings_rule_id ON git_status_mappings (workspace_id, rule_id) WHERE rule_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (rules)
CREATE INDEX ix_git_status_mappings_to_status_id ON git_status_mappings (workspace_id, to_status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_git_status_mappings_to_status_id ON git_status_mappings (workspace_id, to_status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_glossaries_customer_id ON glossaries (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_glossaries_customer_id ON glossaries (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_glossaries_team_id ON glossaries (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_import_jobs_integration_id ON import_jobs (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_import_jobs_job_id ON import_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_import_jobs_preset_id ON import_jobs (workspace_id, preset_id) WHERE preset_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_mapping_presets)
CREATE INDEX ix_import_jobs_preset_id ON import_jobs (workspace_id, preset_id) WHERE preset_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_mapping_presets)
CREATE INDEX ix_import_jobs_previous_job_id ON import_jobs (workspace_id, previous_job_id) WHERE previous_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_import_jobs_source_file_id ON import_jobs (workspace_id, source_file_id) WHERE source_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_import_jobs_source_file_id ON import_jobs (workspace_id, source_file_id) WHERE source_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_import_placeholder_users_import_job_id ON import_placeholder_users (workspace_id, import_job_id); -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_instance_operator_scopes_user_id ON instance_operator_scopes (workspace_id, user_id); -- FK support: parent delete check and the children list of the parent (instance_admins)
CREATE INDEX ix_managed_secrets_current_version_id ON managed_secrets (workspace_id, current_version_id); -- FK support: parent delete check and the children list of the parent (managed_secret_versions)
CREATE INDEX ix_managed_secrets_next_version_id ON managed_secrets (workspace_id, next_version_id) WHERE next_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (versions)
CREATE INDEX ix_notification_deliveries_digest_id ON notification_deliveries (workspace_id, digest_id) WHERE digest_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (notification_digests)
CREATE INDEX ix_notification_deliveries_digest_id ON notification_deliveries (workspace_id, digest_id) WHERE digest_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (notification_digests)
CREATE INDEX ix_notification_digests_job_id ON notification_digests (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_purge_runs_job_id ON purge_runs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_reminders_issue_id ON reminders (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_reminders_issue_id ON reminders (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_retention_policies_team_id ON retention_policies (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_rule_chain_visits_rule_id ON rule_chain_visits (workspace_id, rule_id); -- FK support: parent delete check and the children list of the parent (rules)
CREATE INDEX ix_rules_config_version_id ON rules (workspace_id, config_version_id) WHERE config_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_versions)
CREATE INDEX ix_rules_config_version_id ON rules (workspace_id, config_version_id) WHERE config_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_versions)
CREATE INDEX ix_rules_run_as_role_id ON rules (workspace_id, run_as_role_id) WHERE run_as_role_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (roles)
CREATE INDEX ix_sync_connectors_integration_id ON sync_connectors (workspace_id, integration_id); -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_voucher_redemptions_discount_id ON voucher_redemptions (workspace_id, discount_id) WHERE discount_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_discounts)
CREATE INDEX ix_workspace_account_state_deployment_licence_id ON workspace_account_state (workspace_id, deployment_licence_id) WHERE deployment_licence_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (deployment_licences)
CREATE INDEX ix_workspace_account_state_deployment_licence_id ON workspace_account_state (workspace_id, deployment_licence_id) WHERE deployment_licence_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (deployment_licences)
CREATE INDEX ix_workspace_discounts_voucher_redemption_id ON workspace_discounts (workspace_id, voucher_redemption_id) WHERE voucher_redemption_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (voucher_redemptions)
```

ON DELETE actions: promoted FKs keep the action stated in the owning table text (default `NO ACTION`); user references never need one (users are not deleted). `DEFERRABLE INITIALLY DEFERRED` is used where two tables point at each other.

### Reference decisions (polymorphic, inferred, intentionally unconstrained)

| Table | Column(s) | Kind | Decision | Reason |
|---|---|---|---|---|
| account_identifiers | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| account_identifiers | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| ai_providers | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| api_usage_hourly | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| api_usage_hourly | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| api_usage_hourly | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| app.tenant_fence | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| app.tenant_fence | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| audit_anchors | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| audit_anchors | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| audit_chain_heads | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| audit_chain_heads | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| audit_log | actor_type, actor_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| audit_log | on_behalf_of_user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| audit_log | target_type, target_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| audit_sinks | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| audit_verifications | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| automation_detections | api_key_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| automation_detections | retention | retention | default | no retention of its own: rows live and die with the parent row (api_keys); removed by cascade or by the parent purge job |
| automation_detections | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| automation_detections | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| ban_events | actor_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| ban_events | deployment_licence_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| ban_events | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| billing_events | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| change_log | entity_type, entity_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| change_log | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| channel_route_posts | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| channel_route_posts | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| channel_route_posts | retention | retention | default | no retention of its own: rows live and die with the parent row (issues); removed by cascade or by the parent purge job |
| channel_route_targets | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| channel_route_targets | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations); removed by cascade or by the parent purge job |
| channel_routes | retention | retention | default | no retention of its own: rows live and die with the parent row (rules); removed by cascade or by the parent purge job |
| channel_routes | rule_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| chat_conversation_refs | external_user_id | inferred | no-fk | chat-provider user id (text), not a Draqen user id |
| chat_conversation_refs | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations); removed by cascade or by the parent purge job |
| chat_thread_links | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| chat_thread_links | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| chat_thread_links | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations, issues); removed by cascade or by the parent purge job |
| chat_thread_messages | comment_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| consumer_inbox | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| control.tenant_limits | retention | retention | default | no retention of its own: rows live and die with the parent row (control.tenant_placements); removed by cascade or by the parent purge job |
| control.tenant_limits | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| control.tenant_member_index | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| control.tenant_member_index | retention | retention | default | no retention of its own: rows live and die with the parent row (control.tenant_placements); removed by cascade or by the parent purge job |
| control.tenant_member_index | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| control.tenant_moves | retention | retention | default | no retention of its own: rows live and die with the parent row (control.tenant_placements); removed by cascade or by the parent purge job |
| control.tenant_placements | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| control.tenant_realm_index | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| control.tenant_realm_index | retention | retention | default | no retention of its own: rows live and die with the parent row (control.tenant_placements); removed by cascade or by the parent purge job |
| control.tenant_summary | retention | retention | default | no retention of its own: rows live and die with the parent row (control.tenant_placements); removed by cascade or by the parent purge job |
| control.tenant_usage_rollup | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| control.tenant_usage_rollup | retention | retention | default | no retention of its own: rows live and die with the parent row (control.tenant_placements); removed by cascade or by the parent purge job |
| daily_job_runs | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_job_runs | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| embeddings | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| embeddings | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| embeddings | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| export_allowed_recipients | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| export_allowed_recipients | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| export_jobs | job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| export_jobs | retention | retention | default | no retention of its own: rows live and die with the parent row (jobs, saved_views, teams); removed by cascade or by the parent purge job |
| export_jobs | source_view_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| export_jobs | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| export_schedules | retention | retention | default | no retention of its own: rows live and die with the parent row (saved_views); removed by cascade or by the parent purge job |
| export_schedules | source_view_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| feature_flags | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| feature_flags | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| git_links | author_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| git_links | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_links | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| git_pr_reviewers | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| git_pr_reviewers | reviewer_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| git_pull_requests | author_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| git_pull_requests | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_pull_requests | primary_issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_pull_requests | project_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_pull_requests | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations, issues, projects); removed by cascade or by the parent purge job |
| git_pull_requests | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_repo_links | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_repo_links | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations, teams); removed by cascade or by the parent purge job |
| git_repo_links | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| git_status_mappings | retention | retention | default | no retention of its own: rows live and die with the parent row (rules, statuses, teams); removed by cascade or by the parent purge job |
| git_status_mappings | rule_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_status_mappings | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| git_status_mappings | to_status_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| glossaries | customer_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| glossaries | retention | retention | default | no retention of its own: rows live and die with the parent row (customers, teams); removed by cascade or by the parent purge job |
| glossaries | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| glossary_entries | glossary_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| glossary_entries | retention | retention | default | no retention of its own: rows live and die with the parent row (glossaries); removed by cascade or by the parent purge job |
| idempotency_keys | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| import_created_entities | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| import_created_entities | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| import_created_entities | retention | retention | default | no retention of its own: rows live and die with the parent row (import_jobs); removed by cascade or by the parent purge job |
| import_errors | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| import_errors | retention | retention | default | no retention of its own: rows live and die with the parent row (import_jobs); removed by cascade or by the parent purge job |
| import_jobs | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| import_jobs | job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| import_jobs | preset_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| import_jobs | previous_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| import_jobs | source_file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| import_mapping_presets | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| import_mapping_presets | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| import_placeholder_users | claimed_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| import_placeholder_users | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| import_placeholder_users | retention | retention | default | no retention of its own: rows live and die with the parent row (import_jobs); removed by cascade or by the parent purge job |
| import_placeholder_users | source_user_id | inferred | no-fk | user id in the source system of the import (text), not a Draqen user id |
| inbox_counters | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| inbox_counters | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| incoming_webhook_endpoints | retention | retention | default | no retention of its own: rows live and die with the parent row (rules); removed by cascade or by the parent purge job |
| incoming_webhook_endpoints | rule_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| incoming_webhook_receipts | retention | retention | default | no retention of its own: rows live and die with the parent row (webhooks); removed by cascade or by the parent purge job |
| incoming_webhook_receipts | webhook_id | inferred | no-fk | sender-side delivery id (text) of the incoming webhook, not `webhooks.id` |
| instance_config | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| instance_operator_scopes | granted_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| instance_operator_scopes | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| integration_event_receipts | integration_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| integration_event_receipts | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations); removed by cascade or by the parent purge job |
| integrations | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| invoices | retention | retention | default | no retention of its own: rows live and die with the parent row (subscriptions); removed by cascade or by the parent purge job |
| licenses | license_id | inferred | no-fk | vendor licence key (text, unique), not a reference to `licenses.id` |
| managed_secret_versions | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| managed_secret_versions | retention | retention | default | no retention of its own: rows live and die with the parent row (managed_secrets); removed by cascade or by the parent purge job |
| managed_secrets | retention | retention | default | no retention of its own: rows live and die with the parent row (managed_secret_versions, versions); removed by cascade or by the parent purge job |
| mcp_settings | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| mcp_settings | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| mcp_usage_log | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| notification_deliveries | digest_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| notification_deliveries | retention | retention | default | no retention of its own: rows live and die with the parent row (notification_digests, notifications); removed by cascade or by the parent purge job |
| notification_deliveries | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| notification_digests | job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| notification_digests | retention | retention | default | no retention of its own: rows live and die with the parent row (jobs); removed by cascade or by the parent purge job |
| notification_digests | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| notification_prefs | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| notification_prefs | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| notification_prefs | set_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| notification_user_settings | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| notification_user_settings | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| notifications | actor_type, actor_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| notifications | issue_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| notifications | subject_type, subject_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| outbox | entity_type, entity_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| purge_runs | job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| purge_runs | retention | retention | default | no retention of its own: rows live and die with the parent row (jobs); removed by cascade or by the parent purge job |
| push_subscriptions | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| push_subscriptions | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| rate_limit_buckets | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| rate_limit_buckets | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| rate_limit_overrides | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| reminders | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| repo_review_settings | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| retention_policies | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| retention_policies | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| retention_policies | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| review_cache_entries | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| review_guides | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| review_preferences | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| review_preferences | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| review_threads_sync | retention | retention | default | no retention of its own: rows live and die with the parent row (comments); removed by cascade or by the parent purge job |
| review_threads_sync | root_comment_id | inferred | no-fk | provider-side comment id (text), not `comments.id` |
| review_user_state | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| review_user_state | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| rule_chain_visits | retention | retention | default | no retention of its own: rows live and die with the parent row (rules); removed by cascade or by the parent purge job |
| rule_chain_visits | rule_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| rule_delays | rule_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| rule_delays | subject_type, subject_id | polymorphic | unconstrained | polymorphic target (`subject_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| rule_references | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| rule_references | ref_type, ref_id | polymorphic | unconstrained | polymorphic target (`ref_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| rule_references | retention | retention | default | no retention of its own: rows live and die with the parent row (rules); removed by cascade or by the parent purge job |
| rule_references | rule_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| rule_run_actions | retention | retention | default | no retention of its own: rows live and die with the parent row (rule_runs); removed by cascade or by the parent purge job |
| rule_run_actions | target_type, target_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| rule_runs | actor_type, actor_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| rule_runs | caused_by_actor_type, caused_by_actor_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| rule_runs | parent_run_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| rule_runs | subject_type, subject_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| rule_schedules | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| rule_schedules | retention | retention | default | no retention of its own: rows live and die with the parent row (rules); removed by cascade or by the parent purge job |
| rule_schedules | rule_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| rule_scope_items | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| rule_scope_items | retention | retention | default | no retention of its own: rows live and die with the parent row (rules); removed by cascade or by the parent purge job |
| rule_scope_items | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| rule_stats_daily | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| rule_stats_daily | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| rule_stats_daily | rule_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| rules | config_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| rules | managed_by_type, managed_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| seat_snapshots | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| subscriptions | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| support_access_grants | consent_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| support_access_grants | cosigned_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| support_access_grants | grantee_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| support_access_grants | requested_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| support_access_grants | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| support_access_grants | revoked_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| sync_conflicts | entity_type, entity_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| sync_conflicts | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| sync_connectors | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| sync_connectors | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations); removed by cascade or by the parent purge job |
| sync_errors | entity_type, entity_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| sync_errors | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| sync_field_sets | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| sync_log | entity_type, entity_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| sync_log | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| tenant_data_keys | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| translation_cache | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| translation_providers | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| translation_settings | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| translation_usage | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| translation_usage | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| trial_abuse_signals | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| usage_counters | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| usage_counters | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| usage_events | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| user_integration_accounts | external_user_id | inferred | no-fk | provider-side user id (text), not a Draqen user id |
| user_integration_accounts | integration_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| user_integration_accounts | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations); removed by cascade or by the parent purge job |
| voucher_redemptions | retention | retention | default | no retention of its own: rows live and die with the parent row (workspace_discounts); removed by cascade or by the parent purge job |
| vouchers | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| webhook_deliveries | event_type, event_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| webhook_teams | retention | retention | default | no retention of its own: rows live and die with the parent row (teams, webhooks); removed by cascade or by the parent purge job |
| webhook_teams | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| webhook_teams | webhook_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| workspace_account_state | deployment_licence_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workspace_account_state | granted_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| workspace_account_state | retention | retention | default | no retention of its own: rows live and die with the parent row (deployment_licences); removed by cascade or by the parent purge job |
| workspace_account_state | revoked_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| workspace_account_state | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| workspace_discounts | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| workspace_discounts | retention | retention | default | no retention of its own: rows live and die with the parent row (voucher_redemptions); removed by cascade or by the parent purge job |
| workspace_entitlement_overrides | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| workspace_entitlement_overrides | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| workspace_plans | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| workspace_plans | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| workspace_sync | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| workspace_sync | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |

