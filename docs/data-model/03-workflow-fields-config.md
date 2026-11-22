# Data model v0.4 (interview patch P03, Nov 17): workflows, fields, configuration, blueprints, i18n (domain `workflow-fields-config`)

Owner file for: `workflows, statuses, workflow_transitions, workflow_transition_acl, workflow_gates, team_issue_types, status_visibility, status_deletion_plans, custom_field_defs, custom_field_options, field_configs, effective_field_configs, field_change_jobs, field_change_backups, field_requirement_exemptions, config_references, team_role_defaults, project_role_defaults, terminology, blueprints, blueprint_versions, blueprint_trusted_keys, workspace_blueprint_applications, branding, custom_domains, workspace_regional, languages, workspace_languages, setting_defs, settings, config_epochs, config_drafts, config_versions, user_prefs, ui_string_overrides` (35 tables). Binding rules: `00-conventions.md`; rulings of `99-reconciliation.md` applied (R2, R3, R4, R10, R15, R23, R24; resolved requests in section 13). Postgres 16+ (uses `NULLS NOT DISTINCT`).

## 1. Scope and decisions

Covers everything an admin configures that is not identity/roles (01), issue rows (02), planning (04), service desk (05) or automation (06): the workflow engine data, field definitions and layered field configuration, role-field defaults, terminology, blueprints, branding, regional settings, the generic settings inheritance framework (X1), draft/publish versioning, languages and personal preferences.

| # | Decision | Source |
|---|---|---|
| 1 | Statuses belong to a **workflow**, not a team; teams enable issue types and map each to a workflow (`team_issue_types`) | ui/admin-workflow.md, 11 §6.7 |
| 2 | Status category fixed set: triage, backlog, unstarted, started, completed, canceled; max 30 statuses/workflow; statuses copied (new ids) on workflow clone | R4.1, admin-workflow §6 |
| 3 | **No `pauses_sla` column (R3).** SLA pause is `sla_pause_rules` (05, authoritative); the workflow editor toggle reads/writes a `kind='status'` pause rule through 05's API. A "Duplicate" status (canceled category) is seeded by every blueprint (`system_key='duplicate'`) | R8.2 (superseded), R3, issue-detail §11 |
| 4 | Transition mode per team (`free`/`strict`) is a **registry setting** `workflow.transition_mode` (not a column) | R4.2, X1 |
| 5 | Default is **unrestricted**; per-transition ACL (role/group) and gates are opt-in. Gate types are a pluggable registry (read-only `gate_types` table in 06, R15); gate definitions live in `workflow_gates` (this file); phase-1 types `required_fields`, `role_in`; `pr_merged` ships with git; `comment_required` supported by the schema (06 must seed it, section 13) | R4.3, R7.6 |
| 6 | Gate failure -> `422 gate_failed` with `missing[]`; client resends one atomic PATCH | R4.4, API §6 |
| 7 | Custom field defs are workspace-wide; enablement/required/visibility live in `field_configs`; 12 field types; role fields are `user`/`multiuser` defs with `is_role_field` | R5.1, R5.2, issue-detail §4.1 |
| 8 | Field config layers: workspace default -> team -> issue type -> team+type, **attribute-level** merge (NULL = inherit) | admin-fields §2 |
| 9 | Required modes: `never`, `on_create`, `on_transition` (statuses/categories), `always` | admin-fields §2 |
| 10 | Archive, type-change (preview + job + rollback), backfill (set value / exempt / block publish), usage report | admin-fields §3 |
| 11 | Draft/publish + versions + restore for **workflow, fields (configs and backfills only), roles, rules** (+ `blueprint` apply plans, R23); effective-config cache invalidated by event/epoch | R9.1, R15 |
| 12 | 14 renameable terms, singular+plural per language; no arbitrary UI-string override for admins (`ui_string_overrides` is internal) | admin-workspace §2 |
| 13 | Blueprints: built-in Software team / Support / Blank, custom, export/import signed package (config only, no secrets), additive merge preview, apply log | admin-workspace §3 |
| 14 | Branding inherits instance default -> workspace; custom domain with DNS verification | admin-workspace §4 |
| 15 | Regional: languages, timezone, formats, first weekday, working days (RTL derived from language). **Business hours are not stored here (R10)**: the regional editor reads/writes the default calendar (`calendars.is_default`, 05) through 05's API | admin-workspace §5, R10 |
| 16 | Settings inheritance X1: value + source, workspace -> team (-> user), locks; **the `settings` table is the only store of registry keys (R4)**; consolidated registry in 3.29.1 | R1.5, issue-detail §11, shell §3, R4 |
| 17 | Private teams, plans: draft/publish is a Plus+ feature; Free/Pro auto-publish on save (same tables, no draft UI) | 16-editions-and-plans |
| 18 | Ordering by `sort_key text collate "C"`; i18n names are `*_i18n jsonb` maps `{lang: text}` with fallback chain user -> workspace default -> `en` -> first | ADR-009, conventions |

**Deviation from conventions (documented, deliberate):** `blueprints`, `branding` may have rows with `workspace_id IS NULL` (instance-level / built-in). Their RLS policy allows tenants to `SELECT` those rows but never to write them. Instance-only tables (`languages`, `setting_defs`, `blueprint_trusted_keys`) have no `workspace_id` and are read-only to tenants.

## 2. ERD

```mermaid
erDiagram
  workspaces ||--o{ workflows : owns
  workflows ||--o{ statuses : contains
  workflows ||--o{ workflow_transitions : has
  workflow_transitions ||--o{ workflow_transition_acl : restricts
  workflow_transitions ||--o{ workflow_gates : guards
  statuses ||--o{ workflow_transitions : "from/to"
  statuses ||--o{ status_visibility : hidden_for
  statuses ||--o{ status_deletion_plans : deleted_by
  statuses ||--o{ sla_pause_rules : "paused by (05)"
  teams ||--o{ settings : "scope team"
  teams ||--o{ team_issue_types : enables
  issue_types ||--o{ team_issue_types : "enabled as"
  workflows ||--o{ team_issue_types : used_by
  custom_field_defs ||--o{ custom_field_options : has
  custom_field_defs ||--o{ field_configs : configured_by
  teams ||--o{ field_configs : "team layer"
  issue_types ||--o{ field_configs : "type layer"
  field_configs }o--|| effective_field_configs : "folded into"
  custom_field_defs ||--o{ field_change_jobs : changed_by_id
  field_change_jobs ||--o{ field_change_backups : backs_up
  custom_field_defs ||--o{ field_requirement_exemptions : exempts
  custom_field_defs ||--o{ team_role_defaults : defaults
  custom_field_defs ||--o{ project_role_defaults : defaults
  teams ||--o{ team_role_defaults : has
  projects ||--o{ project_role_defaults : has
  blueprints ||--o{ blueprint_versions : versions
  blueprint_versions ||--o{ workspace_blueprint_applications : applied
  blueprint_trusted_keys ||--o{ blueprint_versions : signs
  workspaces ||--o| branding : overrides
  workspaces ||--o{ custom_domains : verifies
  workspaces ||--|| workspace_regional : has
  languages ||--o{ workspace_languages : enabled_in
  setting_defs ||--o{ settings : valued_by
  workspaces ||--|| config_epochs : tracks
  config_drafts }o--o| config_versions : "publishes to"
  users ||--o{ user_prefs : has
  workspaces ||--o{ terminology : renames
```

## 3. Tables

### 3.0 Shared rules for every table below
- Columns `created_at timestamptz not null default now()` and `updated_at timestamptz not null default now()` (trigger) exist on every table unless the block says "no updated_at" (append-only/immutable).
- Every `workspace_id`-bearing table: `workspace_id uuid not null` (exceptions in section 1), `unique (workspace_id, id)`, composite FKs to tenant parents, and RLS:
```sql
ALTER TABLE <t> ENABLE ROW LEVEL SECURITY; ALTER TABLE <t> FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON <t>
  USING (workspace_id = current_setting('app.workspace_id')::uuid)
  WITH CHECK (workspace_id = current_setting('app.workspace_id')::uuid);
```
  Tables with instance rows use instead: `USING (workspace_id IS NULL OR workspace_id = current_setting('app.workspace_id')::uuid) WITH CHECK (workspace_id = current_setting('app.workspace_id')::uuid)`; instance rows are written by the migration/instance-admin role only (bypasses RLS).
- `*_i18n jsonb` columns: JSON object `{ "<bcp47>": "<text>" }`, `CHECK (jsonb_typeof(x)='object')`, keys must exist in `languages.code` (service-validated), values 1..200 chars (help text 1..2000), no HTML (plain text; ICU placeholders allowed only in `message_i18n`). Schema version key not needed (flat map).
- `version int not null default 1` on user-editable aggregates (bumped on every update; API `expected_version`).
- Actor columns `created_by_type text` (S9 list: `user`,`api_key`,`app`,`rule`,`loop`,`integration`,`sync`,`import`,`system`,`share_link`; seeds written by blueprint application use `system`) + `created_by_id uuid` where the block lists them.
- Seed matching: `seed_key text null` identifies objects created by a blueprint (unique per workspace per table where not null); used by additive re-apply and "newer blueprint version" detection.

---
## A. Workflow engine

### 3.1 `workflows`
Purpose: named set of statuses + transitions. Teams/types are bound via `team_issue_types`. Config is edited through drafts (`config_drafts.domain='workflow'`); live rows are the published state. The workflow draft carries workflow, statuses, transitions, ACL, gates, `sla_pause_status_ids` and `deletions` only; `team_issue_types` and `status_visibility` are **not** part of it (3.6, 3.7; F06 D-F06-4).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app UUIDv7 | PK |
| workspace_id | uuid | no | | |
| name_i18n | jsonb | no | | `{"en":"Software"}` |
| name_default | text | no | | name in workspace default language (service-maintained; used for sort/unique) |
| description_i18n | jsonb | yes | | |
| seed_key | text | yes | | e.g. `software`, `support`, `blank` |
| cloned_from_workflow_id | uuid | yes | | FK same table (composite); informational |
| published_version | int | no | 0 | latest `config_versions.version` for (`workflow`, id); 0 = never published via draft |
| version | int | no | 1 | |
| archived_at | timestamptz | yes | | archive blocked while in use by a `team_issue_types` row or `teams.default_workflow_id` |
| created_by_type / created_by_id | text / uuid | no / yes | | |

Constraints: PK(id); `unique(workspace_id,id)`; `unique(workspace_id, seed_key)` (nulls distinct); `unique(workspace_id, lower(name_default)) WHERE archived_at IS NULL`.
Indexes: the unique indexes above serve "list workflows" (`ORDER BY name_default`) and the import-by-name lookups; `(workspace_id) WHERE archived_at IS NULL` for the workflows list page.
RLS: tenant. Retention: never hard-deleted while any status of it is referenced by `issue_events`; archived workflows kept forever (tiny).
Events: `workflow.created`, `workflow.updated` (catalogue); `workflow.archived`, `workflow.restored` (addenda; the catalogue's `workflow.deleted` applies only to a hard delete of a never-published unused workflow); publication is `config_version.published`. Permissions: `workflow.read`, `workflow.edit`, `workflow.publish`.

### 3.2 `statuses`
Purpose: a status inside one workflow. Never hard-deleted (issue history references the id); deletion = soft delete via `status_deletion_plans`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| workflow_id | uuid | no | | composite FK -> workflows |
| name_i18n | jsonb | no | | per-language names (admin-set) |
| name_default | text | no | | default-language name, service-maintained, used for filters/sort/API `name` |
| description_i18n | jsonb | yes | | |
| category | text | no | | CHECK in (`triage`,`backlog`,`unstarted`,`started`,`completed`,`canceled`); reports/rules use category |
| color | text | no | `'#8A8F98'` | CHECK `~ '^#[0-9A-Fa-f]{6}$'` |
| customer_label | jsonb | yes | | per-language name shown to customers instead of `name_i18n` (R24; e.g. internal "Waiting on customer" shown as "Awaiting your reply"). Same map shape as `*_i18n`; NULL = show `name_i18n` |
| system_key | text | yes | | CHECK in (`duplicate`,`reopen_target`); marker for behaviour that code relies on (02 duplicate behaviour, reopen). Partial unique `(workflow_id, system_key) WHERE system_key IS NOT NULL AND deleted_at IS NULL` |
| is_default | boolean | no | false | initial status for new issues of this workflow |
| is_duplicate_target | boolean | no | generated | `GENERATED ALWAYS AS (system_key = 'duplicate') STORED`; status used by "mark duplicate"; category must be `canceled` |
| sort_key | text collate "C" | no | | order within workflow (category groups are rendered in category rank order, sort_key inside) |
| seed_key | text | yes | | e.g. `software.in_progress` |
| version | int | no | 1 | |
| deleted_at | timestamptz | yes | | soft delete after replacement plan completes |

Constraints: PK; `unique(workspace_id,id)`; FK `(workspace_id, workflow_id) -> workflows(workspace_id,id)`; `CHECK (NOT is_duplicate_target OR category='canceled')`; `CHECK (NOT is_default OR category IN ('triage','backlog','unstarted'))`; default uniqueness as `EXCLUDE (workflow_id WITH =) WHERE (is_default AND deleted_at IS NULL) DEFERRABLE INITIALLY DEFERRED` (a partial unique index cannot be deferred; F06 request modified) so a publish can swap the default in one transaction; unique `(workflow_id, lower(name_default)) WHERE deleted_at IS NULL`; unique `(workspace_id, seed_key) WHERE seed_key IS NOT NULL AND deleted_at IS NULL`; trigger: max 30 live statuses per workflow.
Indexes: `(workflow_id, sort_key) WHERE deleted_at IS NULL` (status pickers, board columns, editor list); `(workspace_id, workflow_id, category) WHERE deleted_at IS NULL` (category-level mapping on type change and reports).
RLS: tenant. Retention: soft-deleted rows kept indefinitely (history).
Events (catalogue names): `status.created`, `status.updated` (rename/colour/category/customer_label), `status.reordered`, `status.deleted`. Permissions: `workflow.edit`, `workflow.publish`, `workflow.status.delete`.

**SLA pause toggle (R3).** The workflow editor shows a "Pause SLA clock in this status" switch per status. It is **not stored on `statuses`**. Reading: the editor loads `sla_pause_rules` (05 4.10) rows with `kind='status' AND status_id = <status>` of the current policy versions via `GET /v1/sla/pause-rules?status_id=` (05). Writing: toggling on calls 05 `POST /v1/sla/pause-rules` `{status_id, applies_to:'resolution', reason_key:'waiting_on_customer'}` for each affected current policy version; off removes them. This happens in the same request as the workflow draft publish (draft document carries `sla_pause_status_ids` for display only; the write-through is executed by the publish applier inside the publish transaction using 05's service function, so a failed publish leaves no pause rule changes). `status.updated` emitted on a toggle sets `changed:["sla_pause"]` so the SLA consumer recomputes. Status deletion consults 05: refused (or replacement offered) while a current pause rule references the status (05 4.10).
Invariants (service, validated at publish): >=1 default; >=1 `completed`; >=1 `canceled`; strict-mode reachability; a category change does NOT recompute `started_at/completed_at` (applies going forward) but **does enqueue job `issues.recompute_status_category`** (owned by 02) to refresh the denormalised `issues.status_category`.

### 3.3 `workflow_transitions`
Purpose: edges of the transition map. In **strict** teams a move is allowed only if an enabled edge `(from,to)` or `(NULL,to)` exists. In **free** teams edges are optional and exist only to hang ACL/gates on (gates attached to `(NULL,to)` apply to every entry into `to`).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| workflow_id | uuid | no | | composite FK |
| from_status_id | uuid | yes | | NULL = from any status |
| to_status_id | uuid | no | | composite FK -> statuses |
| name_i18n | jsonb | yes | | optional action label ("Start review") |
| is_enabled | boolean | no | true | disabled edge = not allowed in strict mode, gates ignored |
| access_mode | text | no | `'everyone'` | CHECK in (`everyone`,`restricted`); `restricted` => only subjects with `allow` rows in `workflow_transition_acl` |
| sort_key | text collate "C" | no | | order in the matrix/panel |
| version | int | no | 1 | |

Constraints: PK; `unique(workspace_id,id)`; `unique (workflow_id, from_status_id, to_status_id) NULLS NOT DISTINCT DEFERRABLE INITIALLY DEFERRED` (constraint, so edge replacement works inside one publish); composite FKs to workflows and statuses (both statuses must belong to `workflow_id`: enforced by trigger `check_transition_workflow`); `CHECK (from_status_id IS DISTINCT FROM to_status_id)`.
Indexes: unique index above serves "allowed moves from status X" (`WHERE workflow_id=$1 AND (from_status_id=$2 OR from_status_id IS NULL)`); `(workflow_id, to_status_id)` serves gate lookup on entry.
RLS: tenant. Retention: hard-deleted with draft publish (versions keep history).
Events: none of its own (transitions are published with the workflow: `config_version.published` with the diff, plus `workflow.updated`). Permission atoms: dynamic `workflow.transition.<from_status_id>.<to_status_id>` (open by default, catalogue 3.2) and `workflow.transitions.edit` (edit matrix).

### 3.4 `workflow_transition_acl`
Purpose: **authoritative storage (S10)** behind the dynamic atoms `workflow.transition.<from>.<to>`: per-transition allowed/denied roles, groups and member types (R7.6: all configurable, default unrestricted). There are no per-transition rows in `role_permissions` (01 rejects them); `catalogs/permissions.md` 1.6 is only a description of how the atom is evaluated against this table. The authz layer (01, evaluation step 10) reads this table for every dynamic transition atom; no rows + `access_mode='everyone'` = allow.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| transition_id | uuid | no | | composite FK -> workflow_transitions ON DELETE CASCADE |
| subject_type | text | no | | CHECK in (`role`,`group`,`member_type`) |
| role_id | uuid | yes | | composite FK -> roles (01) |
| group_id | uuid | yes | | composite FK -> groups (01) |
| member_type | text | yes | | CHECK in (`internal`,`customer`,`guest`) |
| effect | text | no | `'allow'` | CHECK in (`allow`,`deny`) |

Constraints: `CHECK` exactly one of role_id/group_id/member_type non-null and matching `subject_type`; `unique (transition_id, subject_type, role_id, group_id, member_type) NULLS NOT DISTINCT`.
Semantics: effective = NOT(any matching `deny`) AND (`access_mode='everyone'` OR any matching `allow`). Match = user holds role (any scope covering the issue's team) / is in group / has member_type. Most specific edge wins: if the `(from,to)` edge exists and `access_mode='restricted'` it is used alone; else the `(NULL,to)` edge applies.
Indexes: `(transition_id)`; `(workspace_id, role_id) WHERE role_id IS NOT NULL` (role deletion impact check); `(workspace_id, group_id) WHERE group_id IS NOT NULL`.
Events: part of `config_version.published` / `workflow.updated` (AU audit row with before/after). Permissions: `workflow.transitions.edit`.

### 3.5 `workflow_gates`
Purpose: gate definitions evaluated in the issue write transaction on a status change (and `on_create` into initial status). **Table name `workflow_gates` is final (R15); 06 references it by this exact name** and keeps only the read-only registry table `gate_types` (06 3.11). This table stores `gate_type` + validated `config`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| workflow_id | uuid | no | | composite FK |
| transition_id | uuid | no | | composite FK -> workflow_transitions ON DELETE CASCADE |
| gate_type | text | no | | FK-by-value `-> gate_types(key)` (06 3.11, instance-level, read-only); keys `required_fields`, `role_in`, `pr_merged` (seeded by 06), `comment_required` (06 must add, section 13) |
| config | jsonb | no | | per-type schema below; validated against `gate_types.params_schema` (06) at save |
| config_schema_version | int | no | 1 | version of the type's JSON schema |
| when_filter | jsonb | yes | | optional filter AST (same grammar as saved views); gate only applies when the issue matches |
| message_i18n | jsonb | yes | | custom failure message per language |
| position | int | no | 0 | evaluation/report order |
| is_enabled | boolean | no | true | |
| version | int | no | 1 | |

Constraints: `unique(workspace_id,id)`; `FOREIGN KEY (gate_type) REFERENCES gate_types(key)` (instance table, no tenant column); `CHECK (jsonb_typeof(config)='object')`; for `pr_merged` entitlement `integrations_git` is checked at publish (service), plan entitlement `gates` for any gate.
Indexes: `(transition_id, position) WHERE is_enabled` (gate fetch on a move); `(workflow_id)`; `(workspace_id, workflow_id, is_enabled)` (F06: `gates.max` entitlement count).
RLS: tenant. Events (catalogue): `gate.created`, `gate.updated`, `gate.deleted` (emitted at publish, emitter `workflow`); runtime failures emit `gate.failed` and importer bypass emits `gate.bypassed` (emitter 06). Catalogue `gate.created.type` enum lacks `comment_required` (errata in addenda).
Permissions: `gate.read`, `gate.manage`; override of a failing gate `gate.override`; importer bypass `import.bypass_gates` (06).

JSONB schemas (all `config` objects have `additionalProperties:false`):
```json
// required_fields (schema v1)
{ "fields": [ {"field": "builtin:resolution_notes"}, {"field": "custom:7f2c..."} ],
  "allow_exempt": true }
// role_in (schema v1): holder must have one of the roles OR be in one of the groups
{ "role_ids": ["0194...a1"], "group_ids": [], "member_types": ["internal"] }
// pr_merged (schema v1)
{ "min_merged_links": 1, "link_kinds": ["pr"], "providers": ["github","gitlab","bitbucket"], "all_must_be_merged": true }
// comment_required (schema v1)
{ "visibility": "external", "min_length": 5, "must_be_new_in_this_change": true }
```
Failure result (returned in `422 gate_failed`): `{"gate":{"gate_id":"<gate id>","gate_type":"required_fields","message":"...","missing":[{"field":"resolution_notes","reason":"required"}]}}`.
Example row (Support blueprint, "Resolved" needs an external comment and a resolution):
```json
{"transition":{"from":null,"to":"support.resolved"},
 "gates":[
  {"gate_type":"required_fields","config":{"fields":[{"field":"builtin:resolution"}],"allow_exempt":true},"message_i18n":{"en":"Choose a resolution before resolving."}},
  {"gate_type":"comment_required","config":{"visibility":"external","min_length":5,"must_be_new_in_this_change":true}}]}
```
Relation to `field_configs.required_mode='on_transition'`: both are evaluated; the missing-field lists are unioned. Field-config requirements are global per field; a `required_fields` gate is specific to one edge.

### 3.6 `team_issue_types` (owner: 03, R2)
Purpose: enable an issue type (02 `issue_types`, workspace-level) in a team and bind it to a workflow; per-(team,type) template and SLA policy overrides. **Edited immediately by its own endpoints, not through the workflow draft** (F06 D-F06-4; resolved, see section F-doc requests resolved): each write is one transaction (rows + `config.bump(workflow)` + audit + events). Changing `workflow_id` with existing issues runs the status-mapping job `workflow.rebind_run`; the write is refused (`workflow.unmapped_issues`) without a complete mapping. 02 references this table only (its former 3.4 definition is removed by R2).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| team_id | uuid | no | | composite FK `(workspace_id, team_id) -> teams(workspace_id, id)` (01 3.12) |
| issue_type_id | uuid | no | | composite FK `(workspace_id, issue_type_id) -> issue_types(workspace_id, id)` (02 3.2) |
| workflow_id | uuid | no | | composite FK `(workspace_id, workflow_id) -> workflows(workspace_id, id)`; default = `teams.default_workflow_id` when created |
| enabled | boolean | no | true | R2 column name. Disabling keeps existing issues; hides the type from pickers |
| position | int | no | 0 | R2 column name (not `sort_key`); order in the picker, ascending; the first enabled row is the composer default type |
| default_template_id | uuid | yes | | composite FK `(workspace_id, default_template_id) -> issue_templates(workspace_id, id)` (02 3.23) |
| sla_policy_id | uuid | yes | | composite FK `(workspace_id, sla_policy_id) -> sla_policies(workspace_id, id)` (05 4.6); overrides the team SLA policy (admin-teams §4) |
| created_at / updated_at / version | | | | standard columns |

Constraints: **PK `(team_id, issue_type_id)`** (pure join table); `unique (workspace_id, team_id, issue_type_id)`; all FKs composite. Changing `workflow_id` with existing issues of that type requires a status-mapping job (service) and is rejected if an open mapping is missing (publish error `workflow.unmapped_issues`). `ON DELETE` of issue types/teams: types are archived not deleted; teams soft-deleted only when empty, so no cascade needed.
Indexes: PK serves "resolve workflow for create/move" (02 trigger `issues_status_guard` reads it); `(workspace_id, workflow_id)` serves workflow usage counts and the archive guard; `(workspace_id, team_id, position) WHERE enabled` serves the type picker (`GET /v1/teams/{id}/issue-types`); `(workspace_id, issue_type_id)` (FK index, type archive impact); `(workspace_id, sla_policy_id) WHERE sla_policy_id IS NOT NULL`; `(workspace_id, default_template_id) WHERE default_template_id IS NOT NULL` (FK indexes).
RLS: tenant. Events (catalogue 3.5): `issue_type.team_enabled`, `issue_type.team_disabled`; rebinding of workflow/template/SLA emits `issue_type.team_updated` (addenda). Permissions: `issue_type.enable` (team/workspace scope), `team.settings.workflow.edit` (default workflow). Changes that alter the workflow binding travel inside the workflow draft (`config_drafts.domain='workflow'`, schema 5.4) and are applied at publish.

### 3.7 `status_visibility`
Purpose: hide a status (picker, board column, filter option) from a whole team, or from roles/groups/member types within a team. A row = hidden. Issues already in the status stay visible read-only where the user can see the issue. **Edited immediately by its own endpoint, not carried in the workflow draft** (F06 D-F06-4); one transaction with `config.bump(workflow)`, audit and event.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | no | | composite FK -> teams |
| status_id | uuid | no | | composite FK -> statuses |
| subject_type | text | no | | CHECK in (`everyone`,`role`,`group`,`member_type`) (`everyone` = whole team) |
| role_id / group_id | uuid | yes | | composite FKs to 01 |
| member_type | text | yes | | CHECK in (`internal`,`customer`,`guest`) |

Constraints: exactly-one-of check as in 3.4; `unique (team_id, status_id, subject_type, role_id, group_id, member_type) NULLS NOT DISTINCT`.
Indexes: `(team_id, status_id)` (picker filtering per team); `(workspace_id, role_id)`, `(workspace_id, group_id)` for FK/impact checks.
Events (catalogue): `status.visibility_changed`. Permission: `workflow.status.visibility.manage` (team admin).

### 3.8 `status_deletion_plans`
Purpose: audited batch plan for deleting/archiving a status. Created by `POST /v1/statuses/{id}/delete-plan` (impact), executed as a job.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| workflow_id | uuid | no | | |
| status_id | uuid | no | | composite FK -> statuses |
| replacements | jsonb | no | | `[{"issue_type_id":null,"to_status_id":"..."}]`; `issue_type_id` null = default replacement; per-type entries override; `to_status_id` must be live, same workflow |
| issue_count | int | no | 0 | computed at plan time |
| impact | jsonb | no | `'{}'` | referencing rules, gates, saved views, dashboards, webhooks, templates, SLA pause rules (05 `sla_pause_rules`, read via 05 API) (from `config_references`) with auto-remap flag per item |
| status | text | no | `'planned'` | CHECK in (`planned`,`queued`,`running`,`completed`,`failed`,`cancelled`) |
| job_id | uuid | yes | | -> jobs(id) (06 9.1; jobs has `workspace_id` and `id`) |
| moved_count / failed_count | int | no | 0 | progress |
| error | text | yes | | |
| requested_by_id | uuid | no | | user |
| started_at / finished_at | timestamptz | yes | | |

Rules: per-category replacement guidance (UI): when the status is the only one of its category in the workflow the replacement must be another status; replacement of a different category requires `confirm_category_change=true` (stored in `impact.confirm_category_change`). Execution: batches of 500 issues; each update goes through the normal issue write path (emits `issue.status_changed` with actor `system`, `via: status_deletion_plan`), gates bypassed with audit; at completion `statuses.deleted_at` set in the same transaction as the final batch; `workflow.published` NOT emitted (it is a draft publish step).
Constraints: unique partial `(status_id) WHERE status IN ('queued','running')`. Indexes: `(workspace_id, status_id)`, `(workspace_id, status, created_at)` for the job monitor.
Events: `status.deleted` on completion (catalogue payload `status_id, replacement_status_id, affected_issue_count, job_id`); plan creation/failure emit `status_deletion.planned` and `status_deletion.failed` (addenda; internal). Permission: `workflow.status.delete`, `workflow.publish`. Retention: 2 years.

---
## B. Custom fields and field configuration

### 3.9 `custom_field_defs`
Purpose: workspace-wide definition of a custom field (including role fields). Values live in `issues.custom` (02) as `{ "<field_id>": value }`. **Definitions and options apply immediately and are not part of any draft** (F06 D-F06-2): a new or edited def is inert until a `field_configs` row enables it (defaults `is_visible=false`), so there is nothing to stage. Each immediate write is one transaction (row + `config.bump(fields)` + audit + event); effects on resolution (archive, restore, option change, type convert) enqueue `fields.recompute`. Only `field_configs` and `backfills` go through the `fields` draft.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK; also the key inside `issues.custom` |
| workspace_id | uuid | no | | |
| key | text | no | | immutable slug, CHECK `~ '^[a-z][a-z0-9_]{1,39}$'`, not a reserved built-in key; used in API `custom_fields.<key>` and filters |
| type | text | no | | CHECK in (`text`,`number`,`date`,`checkbox`,`url`,`select`,`multiselect`,`user`,`multiuser`,`issue_ref`,`project_ref`,`file`) |
| name_i18n | jsonb | no | | |
| description_i18n | jsonb | yes | | |
| is_role_field | boolean | no | false | CHECK (`NOT is_role_field OR type IN ('user','multiuser')`) |
| entity_type | text | no | `'issue'` | CHECK in (`issue`,`project`) (04 D-plan-8 accepted; customers need no custom fields in 05, which only references issue custom fields). `project` fields live in `projects.custom` (04) keyed by field id, same value shapes; they are not governed by `field_configs`/teams/issue types and `is_role_field`, `is_indexed` must be false for them (CHECK `entity_type='issue' OR (NOT is_role_field AND NOT is_indexed)`). Immutable after create |
| type_config | jsonb | no | `'{}'` | schema below |
| is_filterable | boolean | no | true | F07 Q9: admin may hide the field from the filter builder and query language |
| filter_group | text | yes | | F07 Q9: optional grouping label of the field in the filter builder (free text, <= 40 chars, i18n by the admin) |
| is_indexed | boolean | no | false | job creates expression index on `issues.custom->>'<id>'` (hot fields) |
| schema_version | int | no | 1 | version of the `type_config` / value-shape schema for this field type (02 request); bumped by `field_change_jobs` convert |
| index_suggested_at | timestamptz | yes | | set by nightly job `fields.suggest_index` when a field is filtered/sorted often (computed from query telemetry; 02 asked for usage counters, solved without a counters table) |
| seed_key | text | yes | | |
| sort_key | text collate "C" | no | | order in the catalogue |
| version | int | no | 1 | |
| archived_at | timestamptz | yes | | hidden from forms/filters/columns; data kept; API still returns with `archived:true` |
| created_by_type / created_by_id | | | | |

Constraints: `unique(workspace_id,id)`; `unique(workspace_id, key)` (includes archived: keys are never reused); `unique(workspace_id, seed_key) WHERE seed_key IS NOT NULL`. Limit: max 200 non-archived per workspace (trigger) and plan limit via entitlements (06).
Indexes: `(workspace_id, sort_key) WHERE archived_at IS NULL` (catalogue); `(workspace_id) WHERE is_role_field AND archived_at IS NULL` (People group, role defaults pickers).
JSONB `type_config` schema (v1, `"v":1`):
```json
{ "v": 1,
  "text":   {"multiline": false, "max_length": 255, "regex": null},
  "number": {"min": 0, "max": 1000, "precision": 2, "unit": "h"},
  "date":   {"min": null, "max": null, "with_time": false},
  "url":    {"allowed_schemes": ["https"]},
  "user":   {"allowed_role_ids": ["..."], "allowed_group_ids": [], "allow_customers": false},
  "issue_ref":   {"filter": {"issue_type": {"key": {"in": ["epic"]}}}, "same_team_only": false},
  "project_ref": {"filter": null},
  "file":   {"max_files": 5, "allowed_mime": ["image/*","application/pdf"]} }
```
Only the block matching `type` is present. Value shapes in `issues.custom`: text string; number JSON number; date `"YYYY-MM-DD"` (or ISO if `with_time`); checkbox bool; url string; select `"<option_id>"`; multiselect `["<option_id>"]`; user `"<user_id>"`; multiuser `["<user_id>"]` (first = primary where relevant); issue_ref `"<issue_id>"`; project_ref `"<project_id>"`; file `["<file_id>"]`.
Type is changeable only through `field_change_jobs` (kind `convert`).
RLS: tenant. Events (catalogue): `field.created`, `field.updated`, `field.archived`, `field.restored`, `field.type_converted`; `field.indexed` (addenda, internal). Permissions: `field.definition.read`, `field.definition.manage`, `role_field.manage` (role fields), `field.convert`, `field.usage.read`; `field.<key>.view`/`field.<key>.edit` atoms are generated from `key` (role fields too).

### 3.10 `custom_field_options`
Purpose: options of `select`/`multiselect` fields (ids stable, labels editable, archived not deleted so old values still render).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK; stored in issue values |
| workspace_id | uuid | no | | |
| field_id | uuid | no | | composite FK -> custom_field_defs |
| key | text | no | | stable slug for import/API (`production`) |
| label_i18n | jsonb | no | | |
| color | text | yes | | `#RRGGBB` |
| sort_key | text collate "C" | no | | |
| seed_key | text | yes | | |
| archived_at | timestamptz | yes | | archived options can't be newly chosen |

Constraints: `unique(workspace_id,id)`; `unique (field_id, key)`; check parent field type in (select, multiselect) (trigger). Indexes: `(field_id, sort_key) WHERE archived_at IS NULL` (option pickers, filter dropdown). Events: option changes are carried by `field.updated` (catalogue: "edit label, options"); no separate event. Permission: `field.definition.manage`.

### 3.11 `field_configs`
Purpose: layered, attribute-level configuration of one field (built-in or custom) at one scope. **NULL attribute = inherit from the next lower layer.** One row per (field, team, issue type).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| builtin_key | text | yes | | built-in field key (registry in 4.1) |
| custom_field_id | uuid | yes | | composite FK -> custom_field_defs; exactly one of builtin_key / custom_field_id (CHECK) |
| team_id | uuid | yes | | composite FK -> teams; NULL = not team-specific |
| issue_type_id | uuid | yes | | composite FK -> issue_types (02); NULL = not type-specific |
| level | smallint | no | generated | `(CASE WHEN team_id IS NOT NULL THEN 1 ELSE 0 END)+(CASE WHEN issue_type_id IS NOT NULL THEN 2 ELSE 0 END)`: 0 workspace, 1 team, 2 type, 3 team+type (precedence ascending) |
| is_visible | boolean | yes | | staff visibility |
| required_mode | text | yes | | CHECK in (`never`,`on_create`,`on_transition`,`always`) |
| required_status_ids | uuid[] | yes | | for `on_transition`: entering any of these statuses |
| required_status_categories | text[] | yes | | for `on_transition`: entering any status of these categories (CHECK subset of the 6 categories) |
| customer_visible | boolean | yes | | |
| customer_editable | text | yes | | CHECK in (`never`,`until_triaged`,`always`) |
| edit_mode | text | yes | | CHECK in (`anyone`,`restricted`) on top of atom `field.<key>.edit` |
| editable_by | jsonb | yes | | `{"role_ids":[],"group_ids":[]}` used when `edit_mode='restricted'` |
| label_i18n | jsonb | yes | | merged per language key across layers |
| help_i18n | jsonb | yes | | merged per language key |
| default_kind | text | yes | | CHECK in (`none`,`static`,`current_user`,`team_default`,`role_default`); `none` = explicitly no default (overrides an inherited one) |
| default_value | jsonb | yes | | for `static` (shape = value shape of the field type) |
| group_key | text | yes | | CHECK in (`people`,`classification`,`planning`,`effort_dates`,`versions_env`,`custom`,`customer`) (custom group names deferred, D-wfc-8) |
| sort_key | text collate "C" | yes | | order within group/form |
| placement | jsonb | yes | | `{"create_form":true,"issue_sidebar":true,"list_default_column":false,"board_card":false}`; merged per key across layers |
| version | int | no | 1 | |
| seed_key | text | yes | | |

Constraints: `unique(workspace_id,id)`; `unique (workspace_id, builtin_key, custom_field_id, team_id, issue_type_id) NULLS NOT DISTINCT`; CHECKs: `(builtin_key IS NULL) <> (custom_field_id IS NULL)`; `required_mode='on_transition'` requires (`required_status_ids` or `required_status_categories` non-empty) at the **same** row (CHECK) and the arrays only allowed with that mode; `default_kind='static'` requires `default_value IS NOT NULL`; `default_kind IN ('current_user','role_default')` only for fields of user type (service); `editable_by` required iff `edit_mode='restricted'`; `team_id`/`issue_type_id` FKs.
Cross-attribute rules enforced at publish validation (not CHECK, because attributes are layered): customer_editable<>never needs customer_visible; required+hidden warning; required on create without default for customers.
Indexes: unique index serves "all layers of a field" (matrix cell lookup); `(workspace_id, team_id) WHERE team_id IS NOT NULL` (team layer load for resolver); `(workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL`; `(workspace_id, level)` for the matrix scope selector; GIN `(required_status_ids)` for status-deletion impact (also covered by `config_references`).
RLS: tenant. Retention: rows deleted only by publish (reset to inherited removes the row when all attributes are NULL).
Events (catalogue): `field_config.updated` (one per applied matrix cell at publish; reset to inherited is `field_config.updated` with `changes` all null); cache recompute is triggered by `config_version.published`. Permissions: `field.config.read`, `field.config.edit`, `field.config.publish`.
Example rows (JSON representation as in the package and in `config_drafts.document`; omitted attribute = NULL = inherit):
```json
[
 {"field":"builtin:title","team":null,"issue_type":null,"is_visible":true,"required_mode":"always","customer_visible":true,"customer_editable":"until_triaged","group_key":null,"sort_key":"a0","placement":{"create_form":true,"issue_sidebar":false,"list_default_column":true,"board_card":true}},
 {"field":"builtin:resolution_notes","team":null,"issue_type":"bug","is_visible":true,
  "required_mode":"on_transition","required_status_categories":["completed"],
  "label_i18n":{"en":"Root cause and fix","es":"Causa raíz y solución"},"help_i18n":{"en":"What was wrong and how it was fixed."}},
 {"field":"custom:environment","team":"<support team id>","issue_type":"incident","is_visible":true,"required_mode":"on_create",
  "customer_visible":true,"customer_editable":"until_triaged","default_kind":"static","default_value":"<option id: production>","group_key":"versions_env"},
 {"field":"custom:developer","team":"<team>","issue_type":null,"is_visible":true,"default_kind":"role_default","edit_mode":"restricted",
  "editable_by":{"role_ids":["<developer lead role>"],"group_ids":[]},"group_key":"people"}
]
```

### 3.12 `effective_field_configs` (materialised cache)
Purpose: pre-folded resolver output per (team, issue type) so `create-config`, `field-config` and server validation never fold layers per request. Derived, rebuildable, never authoritative.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | no | | composite FK -> teams |
| issue_type_id | uuid | yes | | NULL = team-level context without type (lists/columns) |
| fields | jsonb | no | | array of resolved fields, ordered by group then sort_key (schema below) |
| source_map | jsonb | no | | per field per attribute: `{ "title": {"required_mode":"workspace","is_visible":"team+type"} }` for the "source badge" in the matrix |
| fields_epoch | bigint | no | | `config_epochs.fields_epoch` at compute time |
| etag | text | no | | sha256 of `fields`; used as HTTP ETag |
| computed_at | timestamptz | no | now() | no updated_at |

Constraints: `unique (workspace_id, team_id, issue_type_id) NULLS NOT DISTINCT`; FK composite. Indexes: unique index = lookup path. `(workspace_id, fields_epoch)` for the stale-row sweeper (rows with epoch < current).
Strategy: (1) **write path**: publish bumps `config_epochs.fields_epoch` and enqueues job `fields.recompute(workspace)`; the job rebuilds rows for every enabled (`team_issue_types` + team-only) combination in one transaction per team (cheap: <= teams x types rows, each <= ~250 fields). (2) **read path**: service loads the row; if missing or `fields_epoch < current epoch` it recomputes inline for that key (single-flight lock, advisory lock on hash) and upserts. (3) The row contains no per-user data: per-user filtering (`field.<key>.view/edit`, member type, customer visible/editable, `editable_by`) is applied at read time from the cached array; response ETag = `etag + permission-set hash`. (4) Process-level LRU keyed by (workspace, team, type, epoch). Sizing: 100 teams x 10 types x 150 fields x ~400 B = ~60 MB worst case; typical < 2 MB.
`fields` element schema (v1, `"v":1` at array wrapper `{"v":1,"items":[...]}`):
```json
{"v":1,"items":[{
  "field":"builtin:resolution_notes","kind":"builtin","key":"resolution_notes","type":"richtext",
  "is_visible":true,"required_mode":"on_transition","required_status_ids":[],"required_status_categories":["completed"],
  "customer_visible":false,"customer_editable":"never","edit_mode":"anyone","editable_by":null,
  "label_i18n":{"en":"Root cause and fix"},"help_i18n":{},"default_kind":"none","default_value":null,
  "group_key":"classification","sort_key":"a3","placement":{"create_form":false,"issue_sidebar":false,"list_default_column":false,"board_card":false},
  "archived":false}]}
```
RLS: tenant. Retention: rows for removed `team_issue_types` combos deleted by the sweeper. Events: none (internal job log only; cache invalidation rides `config_version.published`).

### 3.13 `field_change_jobs`
Purpose: preview + execution record for type conversion and backfill (admin-fields §3). For a def with `entity_type='project'` the convert job rewrites `projects.custom` (04) instead of `issues.custom` and backfill is not offered (F10 RULE-38, D-F10-5); while a job is `queued`/`running` for a field, F06 `fields.IsLocked` makes 02 answer `409 field_locked` on writes of that field.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| field_id | uuid | no | | composite FK -> custom_field_defs |
| kind | text | no | | CHECK in (`convert`,`backfill`) |
| status | text | no | `'previewed'` | CHECK in (`previewed`,`queued`,`running`,`completed`,`failed`,`rolled_back`,`expired`,`cancelled`) |
| params | jsonb | no | | convert: `{"from_type":"text","to_type":"number","mapping":{"option_map":{"Prod":"<option id>"},"on_fail":"clear"|"abort"}}`; backfill: `{"strategy":"set_value"|"exempt"|"block_publish","filter":{<filter AST>},"value":<json>,"scope":{"team_id":null,"issue_type_id":null}}` |
| preview | jsonb | yes | | `{"total":1240,"convertible":1200,"failing":40,"samples":[{"issue":"DQ-12","value":"abc","reason":"not_a_number"}]}` |
| processed / failed | int | no | 0 | progress |
| job_id | uuid | yes | | -> jobs(id) (06 9.1) |
| rollback_until | timestamptz | yes | | convert only; default now()+14 days (D-wfc-5) |
| requested_by_id | uuid | no | | |
| started_at / finished_at | timestamptz | yes | | |
| error | text | yes | | |

Compatibility matrix (validated before preview): text->{number (parseable), date (ISO), url (valid), select/multiselect (value matches option label/key; creates options if `create_options=true`), checkbox (true/false/yes/no)}; number->{text,checkbox(0/1)}; date->text; select->{text,multiselect}; multiselect->text (joined); user->multiuser; multiuser->user (first); issue_ref/project_ref/file: not convertible. Anything else rejected.
Constraints: unique partial `(field_id) WHERE status IN ('queued','running')`. Indexes: `(workspace_id, field_id, created_at desc)`; `(workspace_id, status)` job monitor; `(rollback_until) WHERE status='completed' AND kind='convert'` for the expiry sweeper.
Events: `field.type_converted` (convert completed), `field.backfill_completed` (backfill completed) (catalogue); failure/rollback emit `field.change_failed` (addenda). Permissions: `field.convert`, `field.backfill`. Retention: 1 year.

### 3.14 `field_change_backups`
Purpose: original values for rollback during the window. No updated_at.

| Column | Type | Null | Notes |
|---|---|---|---|
| job_id | uuid | no | FK -> field_change_jobs ON DELETE CASCADE |
| workspace_id | uuid | no | |
| issue_id | uuid | no | composite FK -> issues (02) |
| old_value | jsonb | yes | NULL = key was absent |
| created_at | timestamptz | no | |

PK `(job_id, issue_id)`. Index: PK. RLS tenant. Retention: deleted when job is `expired`/`rolled_back` (sweeper after `rollback_until`). Size: bounded by affected issues (<= 1M rows x small).

### 3.15 `field_requirement_exemptions`
Purpose: backfill strategy `exempt`: existing issues that lack a now-required field are exempt until their next edit of that field/issue. No updated_at.

| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| field_id | uuid | no | composite FK -> custom_field_defs (built-in fields: `builtin_key text` column alternative: see below) |
| builtin_key | text | yes | for built-in fields (then field_id null) |
| issue_id | uuid | no | composite FK -> issues |
| job_id | uuid | no | FK -> field_change_jobs |
| created_at | timestamptz | no | |

PK `(workspace_id, issue_id, field_id, builtin_key)` is replaced by `unique (workspace_id, issue_id, field_id, builtin_key) NULLS NOT DISTINCT` + surrogate `id uuid` PK. CHECK exactly one of field_id/builtin_key. Index: unique index (gate check: "is this issue exempt for this field?"), `(job_id)` (cleanup). Rule: the row is deleted when the issue's field gets a value or when the issue is next updated via any path that touches the field (service, in the same transaction). Retention: unlimited until deleted by the rule; job cancel/rollback deletes by `job_id`.

### 3.16 `config_references`
Purpose: generic reference index so deleting/renaming a status, field, option, workflow or type can list what depends on it (status deletion impact, field usage report, publish validation). Maintained by **each owner in its own write transaction** through a shared helper `refs.Replace(referrer_type, referrer_id, targets[])`.

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | |
| referrer_type | text | no | CHECK in (`rule`,`saved_view`,`dashboard_widget`,`webhook`,`issue_template`,`workflow_gate`,`field_config`,`sla_policy`,`team_issue_type`,`macro`,`channel_route`,`blueprint`) |
| referrer_id | uuid | no | |
| target_type | text | no | CHECK in (`status`,`field`,`field_option`,`workflow`,`issue_type`,`label`) |
| target_id | uuid | no | |
| ref_path | text | no | JSON pointer inside the referrer (`/conditions/1/status`), `''` if n/a |

Constraints: `unique (workspace_id, referrer_type, referrer_id, target_type, target_id, ref_path)`. Indexes: `(workspace_id, target_type, target_id)` (impact/usage: "who references X"); `(workspace_id, referrer_type, referrer_id)` (replace on update, delete on referrer delete). RLS tenant. No events. Retention: removed with the referrer; nightly consistency job rebuilds from sources (self-healing).
Usage report (`GET /v1/fields/{id}/usage`) = this table + `count(*)` over `issues.custom ? '<field_id>'` using the GIN index on `issues.custom` (02), capped at an estimate above 100k rows (`reltuples`-style sampling) to keep it fast.

---
## C. Role-field defaults

### 3.17 `team_role_defaults`
Purpose: default people for a role field (e.g. Dev lead) at team level; copied into new issues when empty (inheritance: issue > project > team > workspace static default in `field_configs`).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | no | | composite FK -> teams |
| field_id | uuid | no | | composite FK -> custom_field_defs (must have `is_role_field`) |
| issue_type_id | uuid | yes | | optional per-type override (NULL = all types) |
| user_id | uuid | yes | | composite FK `(workspace_id,user_id) -> workspace_members(workspace_id,user_id)` (01 3.9, unique); NULL = **explicit "no default"** (blocks inheritance from workspace) |
| sort_key | text collate "C" | no | | order for multiuser (first = primary) |

Constraints: `unique (team_id, field_id, issue_type_id, user_id) NULLS NOT DISTINCT`; for `type='user'` fields at most one non-null user per (team, field, type) (trigger). Indexes: `(team_id, field_id)` (create-time lookup); `(workspace_id, user_id)` (member removal impact: removed members' defaults are deleted by 01's offboarding hook). RLS tenant. Events: `team_role_default.updated` (addenda). Permission: `role_field.defaults.manage` (team scope).

### 3.18 `project_role_defaults`
Same shape keyed by project (04 5.1 `projects`, `unique(workspace_id,id)` confirmed): `id, workspace_id, project_id (composite FK -> projects), field_id, user_id (null = explicit none), sort_key`. Unique `(project_id, field_id, user_id) NULLS NOT DISTINCT`; index `(project_id, field_id)`; `(workspace_id, user_id)`. Resolution at issue create: first level that has **any row** for the field (project -> team+type -> team -> workspace `field_configs` static default) is used as the whole list (a NULL-user row means empty). Events `project_role_default.updated` (addenda). Permission `role_field.defaults.manage` (project scope).

---


**Columns of `project_role_defaults`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK |
| workspace_id | uuid | no |  | tenant key |
| project_id | uuid | no |  | FK projects |
| field_id | uuid | no |  | FK `custom_field_defs` (role field) |
| user_id | uuid | yes |  | NULL = explicit "none" (an empty list); FK users |
| sort_key | text | no |  | collate "C" |
| created_at | timestamptz | no | now() | (assumed: not stated in the prose) |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(project_id, field_id, user_id)` NULLS NOT DISTINCT.
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
- `(workspace_id, field_id) -> custom_field_defs(workspace_id, id)` ON DELETE CASCADE
Indexes:
- `(project_id, field_id)` : resolution at issue create
- `(workspace_id, user_id)` : "where am I a default" / user reassign

## D. Terminology and blueprints

### 3.19 `terminology`
Purpose: the 14 renameable terms, per language. Lookup falls back to the language catalogue default.

| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| term_key | text | no | CHECK in (`issue`,`sub_issue`,`team`,`project`,`milestone`,`cycle`,`customer`,`label`,`component`,`version`,`workspace`,`status`,`priority`,`resolution`) |
| language | text | no | FK -> languages(code) |
| singular | text | no | 1..60 chars, plain text |
| plural | text | no | 1..60 chars |
| forms | jsonb | yes | optional grammatical forms for languages needing them, `{"genitive":{"singular":"...","plural":"..."}}`; schema v1; unused by default |
| updated_by_id | uuid | yes | |

PK `(workspace_id, term_key, language)` (pure join-like key table); FK `(workspace_id)`. Index: PK serves the load of all terms for a workspace+language (`GET /v1/workspace/terminology`); cached by `config_epochs.terminology_epoch`. Seeds: blueprints. Events: `terminology.updated` (catalogue payload `changes[]`). Permission: `workspace.terminology.manage`. Entitlement `terminology` (Pro+ per plans doc: "basic" on Free = 3 terms; enforced in service). Issue **type** names are separate (`issue_types.name_i18n`, 02).

### 3.20 `blueprints`
Purpose: identity of a blueprint (built-in, custom, imported). Content lives in `blueprint_versions`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | yes | | NULL = instance-level (built-in or deployment-bootstrapped) |
| key | text | no | | slug; built-ins `software-team`, `support`, `blank` |
| name_i18n / description_i18n | jsonb | no / yes | | |
| source | text | no | | CHECK in (`builtin`,`custom`,`imported`,`registry`) |
| source_url | text | yes | | registry URL for `registry` |
| is_builtin | boolean | no | false | CHECK `(is_builtin) = (source='builtin')` |
| latest_version | int | no | 1 | |
| archived_at | timestamptz | yes | | |

Constraints: `unique(workspace_id, id)` (+ `unique(id)` for NULL-workspace FK targets); `unique (workspace_id, key) NULLS NOT DISTINCT`. Index: unique index serves list. RLS: instance-row variant (section 3.0). Events: `blueprint.created`, `blueprint.exported`, `blueprint.imported` (catalogue); `blueprint.archived` (addenda). Permissions: `blueprint.read`, `blueprint.manage` (entitlement `blueprint_custom`), `blueprint.export`, `blueprint.import` (entitlement `blueprint_share`, Plus+).

### 3.21 `blueprint_versions`
Purpose: immutable, versioned content + signature. No updated_at.

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | yes | same as parent blueprint |
| blueprint_id | uuid | no | FK -> blueprints(id) |
| version | int | no | monotonically increasing per blueprint |
| format_version | int | no | package format (1) |
| content | jsonb | no | package `content` (schema 5.1) |
| parts | text[] | no | which parts the package contains (`issue_types`,`workflows`,`fields`,`roles`,`terminology`,`notifications`,`templates`,`rules`,`settings`,`sla`,`dashboards`,`security_levels`,`project_templates`,`document_templates`,`dashboard_templates`,`system_views`,`team_template`); unknown parts are skipped with a warning (5.1.1) |
| min_app_version | text | yes | semver |
| checksum | text | no | `sha256:<hex>` of canonical (RFC 8785) JSON of `content` |
| signature | text | yes | base64 Ed25519 over checksum bytes |
| signing_key_id | text | yes | FK -> blueprint_trusted_keys(key_id) |
| changelog | text | yes | |
| created_by_id | uuid | yes | |
| created_at | timestamptz | no | |

Constraints: `unique (blueprint_id, version)`; `CHECK (octet_length(content::text) <= 2_000_000)`. Index: unique serves "latest version" and "newer version available". Retention: all versions kept (small); custom blueprints' versions deletable with the blueprint. Events: none of its own (`blueprint.created` covers version 1; later versions emit `blueprint.created` with the new `version`).

### 3.22 `blueprint_trusted_keys` (instance-level)
`key_id text PK, label text, public_key text (base64 Ed25519), is_builtin bool, revoked_at timestamptz null, created_at`. Product key seeded by migration; instance admin may add keys for partner registries. No tenant access except `SELECT`. Used to mark an imported package `verified` vs `unverified` (D-wfc-3).


**Columns of `blueprint_trusted_keys`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| key_id | text | no |  | PK |
| label | text | no |  | (nullability assumed) |
| public_key | text | no |  | base64 Ed25519 |
| is_builtin | boolean | no | false | (default assumed) |
| revoked_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() |  |

PK `(key_id)`.
RLS: none (instance-level; tenants have SELECT only). Product key seeded by migration; used to mark an imported package `verified` vs `unverified` (D-wfc-3).

### 3.23 `workspace_blueprint_applications`
Purpose: apply log; also the "remembered `blueprint_id@version`" for update hints. No updated_at.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| blueprint_id | uuid | no | | FK -> blueprints(id) |
| blueprint_version_id | uuid | no | | FK -> blueprint_versions(id) |
| mode | text | no | | CHECK in (`creation`,`additive`) (catalogue `blueprint.applied.mode`) |
| status | text | no | `'applied'` | CHECK in (`previewed`,`applied`,`failed`,`reverted`) |
| selections | jsonb | no | `'{}'` | which merge items the admin ticked + target team ids: `{"team_ids":["..."],"overwrite":["workflow:software/status:in_progress"],"parts":[...]}` |
| merge_report | jsonb | no | | schema 5.1.2 (added/changed/skipped/conflicts/forbidden) |
| draft_id | uuid | yes | | FK -> config_drafts (additive applies are staged as a draft, `domain='blueprint'`) |
| config_version_ids | uuid[] | no | `'{}'` | versions created by this application |
| applied_by_id | uuid | yes | | NULL when applied at workspace bootstrap |
| applied_at | timestamptz | no | now() | |

Indexes: `(workspace_id, applied_at desc)` (history page); `(workspace_id, blueprint_id, applied_at desc)` (newer-version check). Events: `blueprint.applied` (catalogue), `blueprint.apply_failed` (addenda); timer `blueprint.update_available` (catalogue). Permission: `blueprint.apply`. Retention: forever (audit).

---
## E. Branding, domains, regional, languages

### 3.24 `branding`
Purpose: per-scope branding; attribute-level inheritance instance -> workspace (NULL = inherit).

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| scope | text | no | CHECK in (`instance`,`workspace`); `(scope='instance') = (workspace_id IS NULL)` |
| workspace_id | uuid | yes | unique (one row per workspace); single instance row (`unique (scope) WHERE scope='instance'`) |
| app_name | text | yes | product name shown in header/emails |
| logo_file_id / logo_dark_file_id / favicon_file_id | uuid | yes | composite FK -> files (02) for workspace rows |
| logo_url / logo_dark_url / favicon_url | text | yes | used by the instance row |
| accent_color | text | yes | `#RRGGBB` |
| tokens | jsonb | yes | theme tokens (schema below) |
| allow_follow_host_theme | boolean | yes | host theme may win (R2.3) |
| email_templates | jsonb | yes | schema below |
| footer_i18n | jsonb | yes | `{"en":"© Acme ..."}` customer-facing footer |
| legal_i18n | jsonb | yes | `{"en":{"terms_url":"..","privacy_url":"..","text":".."}}` |
| contrast_report | jsonb | yes | last contrast-check result `{"min_ratio":4.7,"failing":[]}` |
| version | int | no | 1 |

`tokens` (v1): `{"v":1,"light":{"--dq-accent":"#5B5BD6","--dq-bg":"#FFFFFF"},"dark":{"--dq-accent":"#8E8EF5"},"radius":"6px","font_family":"Inter, system-ui"}`; keys limited to the `--dq-*` allow-list; values validated (colors, lengths) — no `url()`/`expression`.
`email_templates` (v1): `{"v":1,"sender_name":"Acme Support","reply_to":"support@acme.com","header_html":null,"footer_i18n":{"en":".."},"templates":{"issue_created":{"subject_i18n":{"en":"[{{key}}] {{title}}"},"body_i18n":{"en":"..."}}}}`; HTML sanitised server side; sender domains must be verified in 06 channels.
Public projection (F13 R-6, F26 manifest): SQL function `config.branding_public(workspace_id) -> jsonb` returns the **effective** `{app_name, accent_color, tokens, logo_file_id, logo_dark_file_id, favicon_file_id, footer_i18n}` (no email templates, no contrast report); `auth.resolve_kb_site` (01) embeds it as `branding`, and logo bytes are copied to the public bucket by the KB renderer.
Resolution: effective(attr) = workspace row attr if non-NULL else instance row attr else code default; cached by `config_epochs.branding_epoch`. Index: unique constraints. RLS: instance-row variant. Events: `branding.updated`. Permission: `workspace.branding.manage` (workspace), `instance.settings.manage` (instance row). Entitlement: `custom_branding` (Pro+ logo/colours/email templates; custom domain `custom_domain`, Plus+).

### 3.25 `custom_domains`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| hostname | citext | no | | lower-case FQDN, CHECK format |
| purpose | text | no | `'app'` | CHECK in (`app`,`customer_links`,`email`) |
| verification_method | text | no | `'txt'` | CHECK in (`txt`,`cname`) |
| verification_token | text | no | | random 32 bytes base64url; TXT record `_draqen-verify.<host>` |
| status | text | no | `'pending'` | CHECK in (`pending`,`verified`,`cert_pending`,`active`,`failed`,`disabled`) |
| last_check_at / verified_at | timestamptz | yes | | |
| failure_reason | text | yes | | |
| certificate_arn | text | yes | | ACM/CloudFront managed cert reference |
| cors_allowed | boolean | no | true | adds the host to the per-workspace CORS allow-list when `active` |

Constraints: `unique(workspace_id,id)`; **global** `unique (hostname)` (a host can belong to one workspace only). Because RLS hides other tenants' rows, request routing resolves a host with `SECURITY DEFINER` function `resolve_custom_domain(hostname) -> (workspace_id, purpose)` returning only active rows. Indexes: unique hostname; `(workspace_id, status)`; `(status, last_check_at) WHERE status IN ('pending','cert_pending')` for the verification poller (retry 5 min x 24 h, then `failed`). Events: `workspace_domain.verified` (catalogue; payload `status` covers verified/failed/pending); `workspace_domain.added`, `workspace_domain.activated`, `workspace_domain.removed` (addenda). Permission: `workspace.domain.manage`. Entitlement `custom_domain`.

### 3.26 `workspace_regional`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | PK (one row per workspace); FK |
| default_language | text | no | `'en'` | FK -> languages(code); must be enabled in `workspace_languages` (trigger) |
| timezone | text | no | `'UTC'` | IANA name, CHECK against `pg_timezone_names` via trigger |
| formats | jsonb | no | see below | |
| first_weekday | smallint | no | 1 | CHECK 0..6 (0=Sunday) |
| working_days | smallint[] | no | `'{1,2,3,4,5}'` | CHECK subset 0..6 |
| version | int | no | 1 | |

`formats` (v1): `{"v":1,"date":"locale","time":"24h","number_locale":"locale","datetime_pattern":null}` where `date` in (`locale`,`YYYY-MM-DD`,`DD/MM/YYYY`,`MM/DD/YYYY`), `time` in (`locale`,`12h`,`24h`).
**Business hours (R10):** no column. The regional editor's "Business hours" section calls 05 (`GET/PUT /v1/calendars/default`) which reads/writes the workspace default calendar (`calendars.is_default`, `calendar_hours`, 05 4.2-4.3); `workspace.regional.manage` plus `sla.calendar.manage` are both required to save that section. At workspace creation `config.Init` calls 05's seeding function (two calendars, 05 section 9) using the workspace timezone. `workspace_regional.timezone` is also the day-boundary timezone for 04 rollups (`stat_date`). RTL is derived from `languages.rtl`, not stored here. Team overrides (language/timezone) are settings keys `regional.language`, `regional.timezone` (team scope). Events: `regional.updated` (catalogue; covers languages, timezone, formats, first weekday). Permission: `workspace.regional.manage`.

### 3.27 `languages` (instance-level)
`code text PK` (BCP 47: `en`,`es`,`pt-BR`,`ar`), `name_en text`, `name_native text`, `rtl bool default false`, `is_enabled bool default true` (instance admin can disable a language), `fallback_code text null` (e.g. `pt-BR`->`pt`->`en`), `catalog_version text`, `completeness_pct smallint`, `sort_key`. Seeded by migration from the shipped catalogues; changed only by deploys/instance admin. RLS: none (read-only grant to app role). Events: none (deploy-time).


**Columns of `languages`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| code | text | no |  | PK; BCP 47 (`en`, `es`, `pt-BR`, `ar`) |
| name_en | text | no |  |  |
| name_native | text | no |  |  |
| rtl | boolean | no | false |  |
| is_enabled | boolean | no | true | instance admin can disable a language |
| fallback_code | text | yes |  | FK languages(code); e.g. `pt-BR` -> `pt` -> `en` |
| catalog_version | text | no |  | (nullability assumed) |
| completeness_pct | smallint | no | 0 | (default assumed) |
| sort_key | text | no |  | collate "C" |

PK `(code)`.
FK:
- `(fallback_code) -> languages(code)`
RLS: none (instance-level, read-only grant to the app role). Seeded by migration from the shipped catalogues; changed only by deploys / instance admin.

### 3.28 `workspace_languages`
`workspace_id uuid`, `language_code text FK languages`, `is_enabled bool default true`, `sort_key text collate "C"`; PK `(workspace_id, language_code)`. Index: PK. Rule: the default language cannot be disabled; users whose `user_prefs.ui_language` is disabled fall back to default. Events: `regional.updated` (catalogue; `changes` lists enabled/disabled languages). Permission: `workspace.regional.manage`. Content-translation languages are the same set (06 translation).

---


**Columns of `workspace_languages`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| language_code | text | no |  | PK (part 2); FK `languages(code)` |
| is_enabled | boolean | no | true |  |
| sort_key | text | no |  | collate "C" |

PK `(workspace_id, language_code)`.
FK:
- `(language_code) -> languages(code)`
Rule: the default language cannot be disabled; users whose `user_prefs.ui_language` is disabled fall back to the default.

## F. Settings inheritance framework (X1)

### 3.29 `setting_defs` (instance-level registry mirror)
Purpose: the **key registry**. Source of truth is code (`internal/settings/registry/*.json`, embedded); a boot/migration step upserts it into this table so the DB can FK-validate `settings.key`, the admin API can introspect, and BI can join. Tenants read only.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| key | text | no | | PK, dotted lower-case (`csat.enabled`) |
| category | text | no | | UI grouping (`service_desk`,`workflow`,`comments`,`shell`,`limits`,`prefs`...) |
| value_type | text | no | | CHECK in (`bool`,`int`,`string`,`enum`,`json`,`uuid_ref`) |
| json_schema | jsonb | no | | JSON Schema of the value |
| default_value | jsonb | no | | the code default (last link of the chain) |
| scopes | text[] | no | | allowed scope types: subset of (`workspace`,`team`,`project`,`role`,`user`) |
| inherit_group | text | yes | | sub-team inheritance group; names the toggle **setting key** `team.inherit.<group>` (bool, scope `team`, default true; 01 3.12.1 has no column, D-wfc-6): `workflow`,`cycles`,`labels`,`templates`,`sla`; NULL = not inherited from the parent team (`team.inherit.access` is read by 01 authz and is never an `inherit_group`) |
| lockable | boolean | no | true | higher scope may lock lower scopes |
| writer | text | no | `'workspace_admin'` | CHECK in (`workspace_admin`,`instance_admin`); `instance_admin` keys can be written only with `instance.settings.manage` (workspace admins get `403 setting_instance_only`); Nov 17 |
| affects_authz | boolean | no | false | a write bumps `workspaces.authz_version` (01 trigger) because the authorizer reads the key from its snapshot; Nov 17 |
| min_plan / feature_key | text | yes | | entitlement gate |
| is_sensitive | boolean | no | false | changes are audit-logged at `security` level |
| instance_max | jsonb | yes | | hard cap set by instance config, e.g. `{"max":104857600}` |
| since_version / deprecated_at | text / timestamptz | | | |

Example registry entries (JSON as authored in code):
```json
[
 {"key":"csat.enabled","category":"service_desk","value_type":"bool","json_schema":{"type":"boolean"},"default_value":false,"scopes":["workspace","team"],"inherit_group":"sla","lockable":true,"feature_key":"service_desk"},
 {"key":"workflow.transition_mode","category":"workflow","value_type":"enum","json_schema":{"enum":["free","strict"]},"default_value":"free","scopes":["workspace","team"],"inherit_group":"workflow","lockable":true},
 {"key":"workflow.duplicate_behavior","category":"workflow","value_type":"enum","json_schema":{"enum":["move_and_link","link_only","off"]},"default_value":"move_and_link","scopes":["workspace","team"],"inherit_group":"workflow"},
 {"key":"service_desk.show_assignee_to_customers","category":"service_desk","value_type":"enum","json_schema":{"enum":["names","team","hidden"]},"default_value":"team","scopes":["workspace","team"],"lockable":true},
 {"key":"customers.visibility_mode","category":"service_desk","value_type":"enum","json_schema":{"enum":["org","own"]},"default_value":"org","scopes":["workspace","team"],"is_sensitive":true},
 {"key":"customers.hide_label_id","category":"service_desk","value_type":"uuid_ref","json_schema":{"type":["string","null"],"format":"uuid"},"default_value":null,"scopes":["workspace","team"]},
 {"key":"comments.allow_edit_window_minutes","category":"comments","value_type":"int","json_schema":{"type":"integer","minimum":0,"maximum":525600},"default_value":15,"scopes":["workspace","team"]},
 {"key":"comments.allow_threads","category":"comments","value_type":"bool","json_schema":{"type":"boolean"},"default_value":true,"scopes":["workspace","team"]},
 {"key":"files.max_upload_bytes","category":"files","value_type":"int","json_schema":{"type":"integer","minimum":1048576,"maximum":26214400},"default_value":10485760,"scopes":["workspace"],"instance_max":{"max":104857600},"is_sensitive":true},
 {"key":"shell.layout","category":"shell","value_type":"json","json_schema":{"$ref":"#/defs/shell_layout_v1"},"default_value":{"v":1,"sections":[]},"scopes":["workspace","role","user"],"lockable":true},
 {"key":"prefs.default.theme","category":"prefs","value_type":"enum","json_schema":{"enum":["light","dark","system","host"]},"default_value":"system","scopes":["workspace"],"lockable":true},
  {"key":"issues.max_sub_issue_depth","category":"issues","value_type":"int","json_schema":{"type":"integer","minimum":1,"maximum":10},"default_value":5,"scopes":["workspace"]}
]
```
Index: PK; `(category)`. Events: none (deploy-time). Retention: keys never dropped; `deprecated_at` set.

#### 3.29.1 Consolidated settings registry (R4: the one store; all requested keys)
All keys below are rows of `setting_defs` and valued only in `settings`. `teams.settings` and `workspaces.settings` jsonb columns do not exist (01 dropped them). Scope chain column: `W` workspace, `T` team (sub-team inheritance per `inherit_group`), `R` role, `U` user; chain is default -> W -> R -> T -> U restricted to the listed scopes. Lock = may a higher scope lock it. Type: b bool, i int, e enum, s string, j json, u uuid reference (the rows from `team.inherit.*` down to `ui.conflict_toasts` were added by the requests listed in section F-doc requests resolved), u uuid ref, a array.

| Key | Type / allowed values | Default | Scope chain | Lock | Owner domain (reader) | Requested by |
|---|---|---|---|---|---|---|
| `workflow.transition_mode` | e `free`,`strict` | `free` | W,T (inherit `workflow`) | yes | 03 | 01, 03 |
| `workflow.duplicate_behavior` | e `move_and_link`,`link_only`,`off` | `move_and_link` | W,T (inherit `workflow`) | no | 02 (reads) | 02 (`teams.duplicate_behavior`), 03 |
| `triage.enabled` | b | `false` (team_template sets true) | W,T | no | 02 | 01 (team settings) |
| `estimates.scale` | e `none`,`points`,`hours`,`tshirt`,`fibonacci` | `none` | W,T | no | 02 | 01 |
| `estimates.customer_visible_worklogs` | b | `false` | W,T | yes | 02, 05 | 05 R-6 |
| `time_tracking.remaining_mode` | e `manual`,`auto` | `auto` | W,T | no | 02 | 02 |
| `issues.max_sub_issue_depth` | i 1..10 | 5 | W | no | 02 | 02 |
| `issues.trash_retention_days` | i 1..365 | 30 | W | no | 02 | 02 |
| `issues.undo_window_hours` | i 0..168 | 24 | W | no | 02 | 02 |
| `files.max_upload_bytes` | i 1 MiB..25 MiB (instance cap 100 MiB) | 10485760 | W | no | 02 | 02 (replaces the earlier `limits.max_upload_bytes`; that key is renamed to this one, `is_sensitive`) |
| `comments.allow_edit_window_minutes` | i 0..525600 | 15 | W,T | no | 02 | 02 (`comments.settings`) |
| `comments.allow_threads` | b | true | W,T | no | 02 | 02 |
| `comments.allow_reactions` | b | true | W,T | no | 02 | 02 |
| `comments.allow_canned` | b | true | W,T | no | 05 | 05 R-4 (`comment_settings.allow_canned`) |
| `cycles.enabled` | b | false | W,T (inherit `cycles`) | no | 04 | 01, 04 |
| `cycles.start_weekday` | i 0..6 | 1 | W,T (inherit `cycles`) | no | 04 | 04 |
| `cycles.length_days` | i 1..42 | 14 | W,T (inherit `cycles`) | no | 04 | 04 |
| `cycles.cooldown_days` | i 0..14 | 0 | W,T (inherit `cycles`) | no | 04 | 04 |
| `cycles.auto_create_ahead` | i 0..6 | 2 | W,T (inherit `cycles`) | no | 04 | 04 |
| `cycles.auto_rollover` | b | true | W,T (inherit `cycles`) | no | 04 | 04 |
| `cycles.capacity_enabled` | b | false | W,T (inherit `cycles`) | no | 04 | 04 |
| `cycles.unit` | e `points`,`hours`,`issues` | `points` | W,T (inherit `cycles`) | no | 04 | 04 |
| `projects.progress_basis` | e `issue_count`,`estimate` | `issue_count` | W | no | 04 | 04 |
| `projects.auto_health_suggest` | b | false | W | no | 04 | 04 |
| `projects.update_reminder_cadence_days` | i, null = off | null | W | no | 04 | 04 |
| `docs.collab.max_editors` | deprecated alias, read for one release | maps to `docs.collab.max_editors_per_room` | W | no | 04 | superseded Nov 19 by `docs.collab.max_editors_per_room` (below) |
| `docs.collab.idle_timeout_s` | i 30..3600 | 300 | W | no | 04 | 04 |
| `share.default_expiry_days` | i 1..365 | 30 | W | yes | 04 | 04 |
| `share.max_expiry_days` | i 1..3650 | 365 | W | yes | 04 | 04 |
| `share.allow_public_snapshot` | b | false | W | yes | 04 | 04 (entitlement `public_snapshot`) |
| `dashboards.max_widgets` | i 1..100 | 30 | W | no | 04 | 04 |
| `dashboards.max_per_user` | i 1..500 | 50 | W | no | 04 | 04 |
| `analytics.today_refresh_s` | i 60..3600 | 300 | W | no | 04 | 04 |
| `kb.public_enabled` | b | false | W | no | 04 | 04 (entitlement `kb_public`) |
| `kb.default_language` | s language code | workspace default | W | no | 04 | 04 |
| `kb.review_due_days` | i 30..1095 | 180 | W | no | 04 | 04 |
| `kb.log_ticket_titles` | b | false | W | no | 04 | 04 (when true, `kb_deflections.query_text` keeps the typed title, <= 200 chars) |
| `service_desk.enabled` | b | false | W,T | no | 05 | 05, 01 |
| `service_desk.show_assignee_to_customers` | e `names`,`team`,`hidden` | `team` | W,T | yes | 05 | 05 R-6 (supersedes 03's earlier `customer.show_assignee`) |
| `service_desk.show_sla_to_customers` | b | false | W,T | yes | 05 | 05; **deprecated alias** of `customers.show_sla_due` (P03.2), resolves to it; `deprecated_at` set |
| `service_desk.default_visibility` | e `internal`,`customer_shared` | `internal` | W,T | no | 05 | 05 |
| `service_desk.reopen_on_customer_reply` | b | true | W,T | no | 05 | 05 |
| `service_desk.reopen_window_days` | i 0..365 | 30 | W,T | no | 05 | 05 |
| `service_desk.collision_window_s` | i 0..3600 | 120 | W,T | no | 05 | 05 |
| `service_desk.email.max_per_sender_per_hour` | i 1..1000 | 20 | W | no | 05 | 05 |
| `customers.show_labels` | b | false | W,T | yes | 05, 02 | P03.2 |
| `customers.show_components` | b | false | W,T | yes | 05, 02 | P03.2 |
| `customers.show_sla_due` | b | false | W,T | yes | 05 | P03.2, P05.1 (replaces `service_desk.show_sla_to_customers`) |
| `customers.show_priority` | b | true | W,T | yes | 05, 02 | P03.2 |
| `customers.show_issue_type` | b | true | W,T | yes | 05, 02 | P03.2 |
| `customers.currency` | s ISO 4217 | `USD` (workspace currency) | W | no | 05, 04 | P03.3 (customer revenue and rollups; P04.5) |
| `customers.fx_rates` | j `fx_rates_v1`: `{"v":1,"base":"<ccy>","rates":{"EUR":0.92},"as_of":"date"}` admin rate table | `{"v":1,"base":"USD","rates":{}}` | W | no | 05, 04 | P03.3 |
| `rules.leads_can_manage` | b | false | T | yes | 01 (authz reads), 06 | P03.3, P01.4, P06.7: atom `rule.manage.team` for lead roles is effective only when true |
| `security.admins_see_all` | b | true | W | yes (`is_sensitive`) | 01, 02 | P03.3, S1 section 2; when false only Owners override; override use audited |
| `security.show_hidden_counts` | b | false | W | yes | 04 | P03.3, S1 section 4; R2-S11: reserved, not launched, admin-visible only; the hidden-count figure is not shown on widgets or exports at launch |
| `seat_policy` mirror: `billing.seat_policy` | e `all_active_humans`,`internal_only`,`weighted` (read-only mirror of the instance/plan value, owner 06; weights in 06) | `all_active_humans` | W (read-only) | no | 06 | P03.3 (only if workspace-scoped; no write path from 03) |
| `customers.visibility_mode` | e `org`,`own` | `org` | W,T | yes (`is_sensitive`) | 05 | 05, 02 (`customer_visibility`), 01 (predicate) |
| `customers.hide_label_id` | u label or null | null | W,T | yes (`is_sensitive`) | 05, 01 | 05, 02 (`customer_visibility.hide_label_id`) |
| `customer_merge.undo_days` | i 0..30 | 7 | W | no | 05 | 05 |
| `retention.email_raw_days` | i 30..3650 | 180 | W | no | 05 (06 retention reads) | 05, P03.3 (renamed from `email.raw_retention_days`, default 365 -> 180; `keep` importance exempt) |
| `retention.notification_days` | i 7..3650 | 60 | W | no | 06 | P03.3 (D-auto-7; `keep` exempt) |
| `csat.enabled` | b | false | W,T (inherit `sla`) | no | 05 | 05, 03 |
| `csat.template_id` | u csat_templates or null | null | W,T | no | 05 | 05 |
| `csat.send_delay_s` | i 0..604800 | 3600 | W,T | no | 05 | 05 |
| `csat.min_interval_days_per_contact` | i 0..365 | 7 | W | no | 05 | 05 |
| `csat.alert_below` | i 1..5 | 2 | W | no | 05 | 05 |
| `csat.exclude_labels` | a of label uuid | `[]` | W,T | no | 05 | 05 |
| `rules.default_max_chain_depth` | i 1..10 (instance cap 10) | 5 | W | no | 06 | 06, events 1.6 |
| `rules.max_delay_days` | i 1..365 (plan cap `rules.max_delay_days`) | 30 | W | no | 06 | 06, P03.3 |
| `notifications.default_group_by_issue` | b | true | W | yes | 06 | 06 |
| `regional.language` | s language code | workspace default | T | no | 01, 04, 06 | 03 (team overrides) |
| `regional.timezone` | s IANA | workspace timezone | T | no | 04 | 03 |
| `blueprints.require_signature` | b | false | W (instance value true forces; instance flag is `instance_setting` of the same key, owner 06 console) | no | 03 | D-wfc-3 (answered): unsigned imports allowed with confirmation and "unverified" badge unless true |
| `shell.layout` | j `shell_layout_v1` | `{v:1,...}` | W,R,U | yes | 03/frontend | shell |
| `prefs.default.theme` | e `light`,`dark`,`system`,`host` | `system` | W | yes | 03 | preferences |
| `prefs.default.<name>` | per `user_prefs` column (density, font_size, comment_submit_key, default_issue_layout, translate_mode, ...) | code default | W | yes | 03 | preferences |
| `team.inherit.workflow`, `.cycles`, `.labels`, `.templates`, `.sla` | b | true | T (never inherited) | no (`lockable=false`) | 03 resolver; 01 reads `.access` | F03 (D-wfc-6, aligned with 01 3.12.1); sub-team inherits that group from its parent when true |
| `team.inherit.access` | b | true | T (never inherited) | no | 01 (authz; change calls `identity.BumpAuthzVersion`) | F03, F02 |
| `triage.default_assignee_id` | u user or null | null | W,T | no | 02 | F03 team tab Triage |
| `triage.who_can_triage` | j `{role_ids[],group_ids[]}` | `{}` (anyone who can edit) | W,T | no | 02 | F03 |
| `triage.snooze_options_days` | j int[] | `[1,3,7]` | W,T | no | 02 | F03 |
| `defaults.assignee_id` | u user or null | null | W,T (inherit `templates`) | no | 02 | F03 team tab Defaults |
| `defaults.priority` | i 0..4 | 0 | W,T (inherit `templates`) | no | 02 | F03 |
| `defaults.label_ids` | j uuid[] | `[]` | W,T (inherit `labels`) | no | 02 | F03 |
| `defaults.auto_assign_to_self` | b | false | W,T | no | 02 | F03 (team default; the user column is `user_prefs.auto_assign_on_create`) |
| `git.branch_format` | s | `{key}-{slug}` | W,T | no | F20 (git integration) | F03 team tab Git |
| `git.auto_link_by_key` | b | true | W,T | no | F20 | F03 |
| `git.status_map` | j `{pr_open,pr_merged}` status keys | `{}` | T | no | F20 | F03 |
| `issues.create.max_sub_issue_rows` | i 1..50 | 20 | W,T | no | 02/F04 | F04 3.1 |
| `ai.duplicate_detection` | b (feature `ai`, Phase 4) | false | W | no | 02/F04 | F04 (selects `vector_provider`) |
| `comments.allow_delete` | b | true | W,T | no | 02 | F05 (`allow_translate` also read by F24) |
| `comments.allow_resolve` | b | true | W,T | no | 02 | F05 (`allow_translate` also read by F24) |
| `comments.allow_translate` | b | true | W,T | no | 02 | F05 (`allow_translate` also read by F24) |
| `comments.allow_inline` | b | true | W,T | no | 02 | F05 (`allow_translate` also read by F24) |
| `comments.default_visibility` | e `last_used`,`internal`,`external` | `last_used` | W,T | no | 02 | F05 |
| `attachments.max_per_issue` | i 1..1000 | 200 | W | no | 02 | F05 |
| `attachments.blocked_extensions_extra` | j string[] | `[]` | W | yes | 02 (`is_sensitive`) | F05 |
| `time_tracking.billable_default` | b | false | W,T | no | 02 | 02, F05 |
| `time_tracking.hours_per_day` | i 1..24 | 8 | W | no | 02 | F05 |
| `workflow.duplicate_add_subscribers` | b | true | W,T (inherit `workflow`) | no | 02 | F05 |
| `views.max_personal` | i 1..1000 | 200 | W | no | 04 | F07 |
| `views.max_shared` | i 1..5000 | 500 | W | no | 04 | F07 |
| `views.max_subscriptions_per_user` | i 1..500 | 50 | W | no | 04 | F07 |
| `view_subscriptions.paused` | b (stops the match worker) | false | W | no | 04 | F07 (kill switch) |
| `search.log_queries` | b | false | W | no | 04 | F07 |
| `query.list_timeout_ms` | i 200..30000 (instance cap 30000) | 2000 | W | no | 04 | F07 |
| `query.risky_timeout_ms` | i 200..60000 (instance cap 60000) | 4000 | W | no | 04 | F07 |
| `issues.list.default_group_by` | e `status`,`assignee`,`priority`,`project`,`cycle`,`label`,`customer`,`issue_type`,`component`,`none` | `status` | W,T | yes (edit atom `team.settings.defaults.edit` / `workspace.settings.edit`) | 04 (F08) | F08 R-F08-4 |
| `issues.list.default_layout` | e `list`,`table`,`board` | `list` | W,T | no | 04 (F08) | F08 (user default stays `user_prefs.default_issue_layout`) |
| `issues.list.show_sub_issues` | b | false | W,T | no | 04 (F08) | F08 |
| `issues.board.wip_mode` | e `off`,`soft`,`hard` | `soft` | W,T | no | 04 (F08) | F08 (UI policy only, D-F08-6) |
| `triage.responsible_user_ids` | j uuid[] (max 20; members with `issue.triage` on the team) | `[]` | T | no | 02 (F09) | F09 3.6 |
| `triage.responsible_mode` | e `none`,`notify`,`assign_round_robin` (`assign_round_robin` needs Plus, `triage_rules`) | `notify` | W,T | no | 02 (F09) | F09 |
| `triage.restrict_to_responsible` | b | false | W,T | yes | 02 (F09) | F09 |
| `triage.accept_status_id` | u status of the team workflow (category backlog/unstarted) or null | null | T | no | 02 (F09) | F09 |
| `triage.decline_requires_text` | b | false | W,T | no | 02 (F09) | F09 |
| `triage.notify_requester_default` | b | true | W,T | no | 02 (F09) | F09 |
| `triage.show_decline_reason` | b | true | W,T | yes | 02 (F09) | F09 |
| `triage.snooze_max_days` | i 1..365 | 90 | W | no | 02 (F09) | F09 |
| `home.layout` | j `home_layout_v1` | code default (F09 5.2) | W,R | yes | F09 | F09 (user override is `user_prefs.home_layout`) |
| `home.default_target` | j `{kind,ref_id?}` (`kind` in the `default_home` list) | `{"kind":"my_issues"}`; customer role seeds `my_tickets` | W,R | yes | F09 | F09 (role scope allowed: D-wfc-7 extended to `shell.layout`, `home.layout`, `home.default_target`) |
| `cycles.default_rollover_action` | e `rollover`,`backlog`,`keep` | `rollover` | W,T (inherit `cycles`) | no | 04 | F11 R-F11-12 |
| `docs.collab.enabled` | b (live co-editing switch; default off, Nov 19) | **false** | W, T (team override) | no | 04 (F12) | F12 R-F12-7. A workspace or team admin can turn it on only while entitlement `docs.collab` is effective (plan or add-on, 06 `workspace_addons`) AND the instance deployment flag `features.collab` is not `off`; otherwise the write is refused `402 entitlement_required` or `409 collab_unavailable` and the effective mode is `lock` |
| `docs.collab.max_editors_per_room` | i 2..100 | 10 | W (workspace admins write 2..20; values above 20 only by the instance superadmin, `instance.settings.manage`, still capped by the instance value below) | no | 04 (F12) | F12 R-F12-7, RULE-44. Replaces `docs.collab.max_editors` |
| `docs.collab.instance_max_editors` | i 2..100 | 25 | I only (instance superadmin) | no | 04 (F12) | F12 R-F12-7. Hard ceiling for every workspace; effective cap = `min(room setting, this)`; above 25 the console shows the re-test warning |
| `docs.mode` | **computed, not stored** (`yjs` or `lock`) | n/a | n/a | n/a | 04 (F12 `docs.EffectiveMode`) | Not a registry key and never writable. Returned by `GET /v1/me` and the document payload. `yjs` only when `features.collab` != `off` AND entitlement `docs.collab` AND `docs.collab.enabled` AND `docs.collab.mode='yjs'`; otherwise `lock` (F12 RULE-41). It never depends on push settings (`features.push`, `realtime.*`) |
| `docs.collab.mode` | e `yjs`,`lock` | `yjs` (instance default overridable) | W | no | 04 (F12) | F12 |
| `docs.collab.max_viewers` | i 1..1000 | 100 | W | no | 04 (F12) | F12 |
| `docs.collab.client_idle_s` | i 30..3600 (client stops sending; distinct from server `docs.collab.idle_timeout_s`) | 300 | W | no | 04 (F12) | F12 |
| `docs.versions.auto_interval_min` | i 5..1440 | 30 | W | no | 04 (F12) | F12 |
| `docs.export.include_comments` | b | true | W | no | 04 (F12) | F12 |
| `embed.allowed_hosts` | j string[] of hostnames (external embeds) | `[]` | W | yes (`is_sensitive`) | 04 (F12) | F12 RULE-34 (R11.3) |
| `kb.require_review` | b (four-eyes publish) | false | W | no | 04 (F13) | F13 R-8; **D-F13-3 ANSWERED Nov 17** (review optional, switchable, default false) |
| `kb.insert_excerpt_max_blocks` | i 1..100 | 12 | W | no | 04 (F13) | F13 |
| `kb.deflection_enabled` | b | true | W | no | 04 (F13) | F13 |
| `kb.search_log_enabled` | b | true | W | no | 04 (F13) | F13 |
| `service_desk.queue.default_view` | s system-view key | `queue.mine` | W,T | no | 05 (F16) | F16-R5 |
| `service_desk.queue.auto_assign` | e `none`,`round_robin` | `none` | W,T | no | 05 (F16) | F16 |
| `service_desk.queue.claim_next_view` | s system-view key | `queue.unassigned` | W,T | no | 05 (F16) | F16 |
| `service_desk.composer.default_visibility` | e `internal`,`external` | `external` | W,T | no | 05 (F16) | F16 |
| `service_desk.composer.followup_default_hours` | i 1..720 | 24 | W,T | no | 05 (F16) | F16 |
| `service_desk.csat.in_ticket_prompt` | b | true | W,T | no | 05 (F16) | F16 |
| `service_desk.email.quote_reply_marker` | s (<= 120 chars) | `-- Reply above this line --` | W,T | no | 05 (F16) | F16 |
| `service_desk.email.sender_name_mode` | e `address`,`agent_first_name` | `address` | W,T,P (Nov 17: project scope added; chain default -> W -> T -> P, a ticket with a project uses the project row, else its team row) | no | 05 (F16) | F16 D-F16-2 **ANSWERED Nov 17**: customer emails come from the support address / team name; staff first names can be enabled per team or project (`agent_first_name_from_workspace` renamed `agent_first_name`) (`service_desk.merge.undo_window_hours` is not a key: F16 reuses `issues.undo_window_hours`) |
| `notify.email_grace_seconds` | i 0..3600 | 120 | W | no | 06 (F17) | F17 R8 |
| `notify.push_grace_seconds` | i 0..600 | 15 | W | no | 06 (F17) | F17 |
| `notify.group_mention_cap` | i 1..5000 | 200 | W | no | 06 (F17) | F17 |
| `notify.storm_threshold` | i 5..1000 (per user per 5 min) | 30 | W | no | 06 (F17) | F17 |
| `rt.sse_enabled` | b | true | W | no | 06 (F17) | F17 |
| `rt.poll_interval_ms` | i 250..10000 | 750 | W | no | 06 (F17) | F17; **deprecated Nov 18**: replaced by `realtime.poll_interval_s`; `rt.mode`, `rt.push_enabled` likewise map to `realtime.*` |
| `realtime.mode` | e `poll`,`hybrid`,`push` (the **requested** mode; the effective mode is computed, see note below the table) | `hybrid` | I (instance default), W, T; U only behind dev flag `realtime.allow_user_override` | no | 06 (F17 `realtime.PolicyFor`) | F17 8.6a (Nov 18; supersedes `rt.mode`, `push-all` = `push`) |
| `realtime.poll_interval_s` | i 1..60 (seconds) | 5 | W, T | no | 06 (F17) | F17 8.6a (Nov 18; supersedes `rt.poll_interval_ms`); effective = max(requested, floors, server hint) |
| `realtime.min_poll_interval_s` | i 1..60 | 1 | I only (instance admin; raising it clamps all lower values) | no | 06 (F17) | F17 8.6a, plan floors proposal in 16 |
| `realtime.push_channels` | set of `issue`,`inbox`,`thread`,`list`,`presence` (hybrid: only the first three) | `issue,inbox,thread` | W, T | no | 06 (F17) | F17 8.6a |
| `realtime.fallback_to_poll` | b | true | W | no | 06 (F17) | F17 8.6a |
| `realtime.max_connections_per_user` | i 1..10 | 3 | I, W | no | 06 (F17) | F17 8.6a |
| `realtime.instance_push_enabled` | b (push kill switch; false resolves every scope to effective `poll`; **does not affect collab**, Nov 19) | true | I only | no | 06 (F17), 04 (F12) | F17 8.6a (supersedes `rt.push_enabled`) |
| `realtime.allow_user_override` | b (dev flag, never on hosted) | false | I only | no | 06 (F17) | F17 8.6a |
| `security.log_probes` | b | false | W | yes (`is_sensitive`) | 02 (S1/F22) | F22 RULE-22 |
| `dashboards.enabled` | b (workspace kill switch) | true | W | no | 04 (F23) | F23 rollout |
| `dashboards.min_refresh_s` | e-int in (30,60,300) | 30 | W | no | 04 (F23) | F23 R-F23-6 |
| `dashboards.link_min_refresh_s` | e-int in (30,60,300) | 60 | W | no | 04 (F23) | F23 |
| `reports.allow_external_emails` | b | false | W | yes (`is_sensitive`) | 04 (F23) | F23 |
| `reports.max_recipients` | i 1..500 | 50 | W | no | 04 (F23) | F23 |
| `bi.expose_user_names` | b | false | W | yes (`is_sensitive`) | 04 (F23) | F23 |
| `bi.max_credentials` | i 0..50 | 5 | W | no | 04 (F23) | F23 |
| `sync.scope_days` | i 7..365 (alias of F17 `sync.bootstrap_days`) | 90 | W | yes | F26/06 | F26 R-F26-1, F17 R8 |
| `sync.max_issues` | i 1000..100000 (`instance_max` 100000) | 50000 | W | no | F26 | F26 |
| `sync.offline_enabled` | b | true | W | no | F26 | F26 |
| `sync.evict_closed_days` | i 7..365 (pressure horizon for closed issues; **strict**: cap 14) | 30 | W | no | F26 | `browser-database.md` 15 (proposal), strict overlay Nov 20 |
| `sync.cache_comments` | b (persist `comment_cache`; **strict**: forced false) | true | W | no | F26 | `browser-database.md` D-BDB-2 (accepted Nov 20) |
| `sync.pii_mode` | e `standard`,`minimal`,`none` (customer and guest member types default `minimal`; **strict**: floor `minimal` for them) | `standard` | W | yes | F26 | `browser-database.md` 15 (proposal), D-BDB-13 |
| `sync.engine` | e `local`,`server_only` (emergency fallback) | `local` | W | no | F26 | F26 (delivered in `me.settings{}`) |
| `sync.worker` | e `auto`,`inline` | `auto` | W | no | F26 | F26 |
| `ui.telemetry_sample_rate` | i 0..100 (percent) | 10 | W (instance row of the same key overrides, like `blueprints.require_signature`) | no | F26 | F26 (asked as scope instance; registry has no instance scope) |
| `ui.session_idle_wipe_hours` | i 0..720 (0 = never; standalone only; **strict data rules**: 0 resolves to 12, cap 72, also embedded) | 0 | W | no | F26 | F26; strict overlay Nov 20 |
| `security.strict_data_rules` | b (needs entitlement `strict_data_rules`; **turning it off is always allowed**; forces the strict profile of `browser-database.md` 16.2 for every member type; off = crypto-shred of all device keys) | false | W only (no team override) | yes (`is_sensitive`) | 06 (F17) | owner decision Nov 20 (batch 14, D-BDB-8); writer `security_policy.manage`, audit level `security`, events `strict_data_rules.enabled` / `.disabled`; 06 section 32 |
| `security.strict_local_storage` | e `encrypted`,`memory` (read only while the policy is on; `memory` = no IndexedDB, no Cache Storage, no keys for every member) | `encrypted` | W | yes | 06 (F17) | same; D-BDB-8 |
| `security.strict_key_rotate_days` | i 0..365 (0 = never; graceful device-key rotation age, read only while the policy is on) | 90 | W | no | 06 (F17) | D-BDB-17 (owner-approved Nov 21) |
| `sync.at_rest_encryption` | e `off`,`device_key` (**forced to `device_key` while `security.strict_data_rules` is on**, source `strict_data_rules`, writes return `409 setting_locked`) | `off` | W | yes | F26 / 06 (F17) | D-BDB-8; replaces the proposal value `session_key` |
| `ui.sw_enabled` | b (false: service worker unregisters itself) | true | W | no | F26 | F26 |
| `ui.conflict_toasts` | b | true | W,U | no | F26 | F26 RULE-31 |
| `archive.after_days` | i 90..1825 (needs `features.archive`; `sync.scope_days` is capped at it) | 365 | W | yes | 06 (F30) | F30, batch 13 (registry row also in 06 31.6) |
| `archive.restore_cache_ttl_s` | i 0..3600 | 300 | W | no | 06 (F30) | F30 |
| `archive.include_in_search_default` | b | false | W | no | 06 (F30) | F30 |
| `archive.stub_search_fields` | json (06 31.11): `{v:1, version, fields:{assignee,labels,status,project,team,created_at,closed_at: b, default true}, excerpt:{enabled: b default false, chars: i 50..1000 default 200}}`; title, Draqen key and source ids are always on and not in the object; `version` is set by the service | see schema | W | yes | 06 (F30) | F30 D-F30-3 (Nov 20); set in the F21 wizard step, edited by `archive.manage`; a change enqueues `archive.rebuild_stubs` |
| `ui.user_custom_themes` | b (reserved: enables `user_prefs.custom_theme` and the `custom` theme value; no effect in v1) | false | W | no | F26 | N4 a (Nov 20) |
| `sync.bootstrap_days` | alias (deprecated at birth) of `sync.scope_days` | 90 | W | yes | F26/06 | F17 R8 |
| `import.bypass_grant.max_hours` | i 1..168 (`instance_max` 168 = hard ceiling; the maximum lifetime of one import bypass grant, `expires_at - created_at`) | 72 | W only (changing needs `workspace.settings.edit`; the key is `is_sensitive`, audit level `security`; instance superadmin can lower the cap through `instance_max`; a grant already issued keeps its own `expires_at`) | no | 06 (F21) | F21 section 17, D-F21-15 |

**Instance deployment flags are NOT registry keys (Nov 19).** `features.collab` (`off` default, `apigw`, `container`) and `features.push` (`off` default, `ws`, `sse`) are CDK/deployment configuration (F27 6.11, env `DRAQEN_FEATURES_COLLAB`, `DRAQEN_FEATURES_PUSH`); they live in `config/<stage>.json`, are read by `internal/platform/transports` at boot, are not stored in `settings`, cannot be changed at run time and have no scope. Template deployments ship both `off`; our own production sets `features.push=ws` (collab stays off until wanted). Settings and flags combine only in computed values: **effective realtime mode** (F17 8.6a: `push`/`hybrid` only if `features.push` != `off` AND `realtime.instance_push_enabled` AND the plan/connection cap allows, else `poll`; reasons `push_disabled_instance`, `plan`, `scope_poll`) and **`docs.mode`** (above). `realtime.mode` stays the per-scope requested value with default `hybrid`; push and collab never share a transport.

Notes: (1) `customers.visibility_mode` / `customers.hide_label_id` are the workspace/team **defaults**; the per-customer override columns live on `customers` (05). (2) Keys are added by code release only; admins cannot create keys. (3) 06 consolidates entitlement/limit-bound keys into its registries (section 14). (4) `limits.max_upload_bytes` from the first draft no longer exists; the single key is `files.max_upload_bytes`.

Added with the F-doc requests: (5) `team.inherit.*` replace any column (D-wfc-6); the resolver reads the child team's own row and never inherits it. (6) `sync.bootstrap_days` (F17) is a **deprecated alias** of `sync.scope_days` (F26), same meaning and default 90; the F00 alias map (`alias.go`) resolves it. (7) F26 asked for instance scope on `ui.telemetry_sample_rate`; registry scopes stay `workspace|team|role|user`, an instance value is an `instance_setting` of the same key capping the workspace value (same pattern as `blueprints.require_signature`). (8) Instance-only flags named in F03 (`blueprints.apply_enabled`, `domains.verify_enabled`, `config.drafts_enabled`, `bootstrap.blueprint`) and F23 flags (`analytics.adapter`, `analytics.live_fallback_enabled`, `dashboards.reports_enabled`, `dashboards.links_enabled`, `bi.enabled`) are **06 `instance_config` keys**, not tenant registry rows. (9) Keys read from F10, F14, F15, F18, F22 that already existed (`projects.*`, `share.*`, `customers.*`, `rules.*`, `security.*`, `retention.*`) are unchanged. (10) F11's `notifications.cycle_system_notice` is not a key: it is a `notifications` blueprint default / `notification_prefs` row owned by 06. (11) `bounds` for newly registered keys are 03's choice where the F doc gave none; owners may tighten them in the registry file. (12) **Strict overlay (Nov 20, D-BDB-8).** The resolver gets a last stage after workspace, team, role and user values and locks: when `security.strict_data_rules` is true it applies the declarative overlay of `internal/strictdata/overlay.go` (`force`, `cap_max`, `floor` per key and member type: `sync.at_rest_encryption` force `device_key`; `sync.scope_days` cap 30; `sync.max_issues` cap 20,000; `sync.evict_closed_days` cap 14; `sync.cache_comments` force false; `sync.pii_mode` floor `minimal` for customer and guest member types; `ui.session_idle_wipe_hours` 0 becomes 12, cap 72) and reports `source: {scope:"policy", id:"strict_data_rules"}`, `locked: true` and `inherited` as the value it overrode (API shape of 4.x). Admins may set stricter values, never looser. The overlay is data in code, not registry rows, so later strict behaviours add rows to one table (`browser-database.md` 16.10).

### 3.30 `settings`
Purpose: stored overrides. Absence of a row = inherit.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| scope_type | text | no | | CHECK in (`workspace`,`team`,`project`,`role`,`user`) (`project` added Nov 17 for `service_desk.email.sender_name_mode`) |
| scope_id | uuid | no | | workspace id / team id / role id / user id; for `workspace` equals `workspace_id` |
| key | text | no | | FK -> setting_defs(key) |
| value | jsonb | no | | validated against `setting_defs.json_schema` (service; trigger rechecks type class) |
| is_locked | boolean | no | false | when true, lower scopes can neither read an override nor write one |
| locked_by_id | uuid | yes | | |
| version | int | no | 1 | |
| updated_by_id | uuid | yes | | |

Constraints: `unique(workspace_id,id)`; `unique (workspace_id, scope_type, scope_id, key)`; `CHECK (scope_type='workspace' → scope_id=workspace_id)`; scope validity (`key` allows `scope_type`) by trigger against `setting_defs.scopes`; `is_locked` only if `setting_defs.lockable`. Scope target FKs are polymorphic: validated by trigger (team in workspace, role in workspace, user member of workspace) and cleaned by owners' deletion hooks (01 deleting a team/role/member calls `settings.DeleteScope(scope_type, scope_id)`).
Indexes: unique index (point lookup per scope/key); `(workspace_id, scope_type, scope_id)` (load all settings of a team/user, the hot path for `GET /v1/teams/{id}/settings`); `(workspace_id, key)` (find all overrides of a key, e.g. before changing a default).
RLS tenant. Events (catalogue): `setting.updated` (payload `key, scope_type, scope_id, old, new`; a reset to inherited is `new = null`); lock/unlock emit `setting.locked` / `setting.unlocked` (addenda). Catalogue `setting.updated.scope_type` enum lacks `role` and `user` (errata in addenda). Permissions by key category: `workspace.settings.edit` (workspace scope), the matching `team.settings.<area>.edit` atom (team scope: `workflow`->`team.settings.workflow.edit`, `cycles`->`team.settings.cycles.edit`, `triage`->`team.settings.triage.edit`, `estimates`/`time_tracking`->`team.settings.estimates.edit`, `service_desk`/`csat`/`customers`->`team.settings.servicedesk.edit`, `comments`/`notifications`/`docs`->`team.settings.collaboration.edit`, `git`->`team.settings.git.edit`, `issues.list`/`defaults`/`issues.create`->`team.settings.defaults.edit`, `team.inherit.*`->`team.edit` (`team.inherit.access` also needs `team.reparent`-level confirmation in the UI), others `team.settings.defaults.edit`; keys with scope W only need only `workspace.settings.edit`; `home.*`/`shell.*` role scope uses `workspace.settings.edit`), locking `workspace.settings.lock` (addenda); personal user-scope writes are always allowed for own `user` scope (no atom, unless locked). Customers cannot write `team`/`workspace` scope.
Resolution algorithm: section 4.3. Retention: forever; history through `audit_log`. Cleanup hooks: 01 deleting a team/role/member calls `settings.DeleteScope`.

### 3.31 `config_epochs`
Purpose: monotonic counters per workspace for cache invalidation and ETags (clients and server). Updated in the same transaction as any config change via `config.bump(ws, kind)`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | PK; FK `workspaces(id)` ON DELETE CASCADE (one row per workspace) |
| fields_epoch, workflow_epoch, terminology_epoch, settings_epoch, branding_epoch, regional_epoch, roles_epoch, rules_epoch | bigint | no | 1 | bumped by `config.bump(ws, kind)` |
| updated_at | timestamptz | no | now() | trigger |

PK `(workspace_id)`. No `id` column: strict 1:1 extension of `workspaces`. RLS tenant policy. No `created_at` (row is created by `config.Init` and only ever updated).

Notes: `roles_epoch` and `rules_epoch` are bumped by domains 01 and 06 through the helper. Update statement `UPDATE config_epochs SET <col> = <col>+1 ...` takes a row lock; contention is negligible (config writes are rare). `GET /v1/me/navigation` and `GET /v1/me` return `config_epochs` so clients refetch only changed configuration. Realtime: bump emits channel `workspace.config_changed` (06 outbox). RLS tenant. Created with the workspace (01 calls `config.Init(ws)`).

---
## G. Drafts and versions

### 3.32 `config_drafts`
Purpose: one editable, validated working copy of a configuration subject; publish applies it atomically. Domains (R23): `workflow` (subject = workflow id; `NULL` subject = create new), `fields` (subject NULL = whole workspace field configs + backfills; **definitions and options are immediate and not in the draft**, F06 D-F06-2), `roles` (01 supplies snapshot/apply functions; subject NULL = the role catalogue), `rules` (06 supplies; **subject = `rules.id`**, one draft per rule, 06 request accepted), `blueprint` (additive blueprint re-apply plan; renamed from `blueprint_apply`). Other domains call this file's API; they never create rows directly.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| domain | text | no | | CHECK in (`workflow`,`fields`,`roles`,`rules`,`blueprint`) (R23) |
| subject_id | uuid | yes | | workflow id for `workflow`; `rules.id` for `rules`; blueprint application id for `blueprint`; NULL for `fields`, `roles` |
| title | text | yes | | optional label |
| document | jsonb | no | | full proposed snapshot (schemas 5.4) |
| base_version | int | no | 0 | `config_versions.version` the draft started from; publish fails (409) if live version differs, unless rebased |
| status | text | no | `'open'` | CHECK in (`open`,`publishing`,`published`,`discarded`,`conflicted`) |
| validation | jsonb | yes | | latest validation result (schema below) |
| validated_at | timestamptz | yes | | |
| published_version_id | uuid | yes | | FK -> config_versions |
| version | int | no | 1 | optimistic concurrency for editors |
| created_by_id / updated_by_id | uuid | no | | |
| published_at / discarded_at | timestamptz | yes | | |

Constraints: `unique(workspace_id,id)`; **one open draft per subject**: `unique (workspace_id, domain, subject_id) NULLS NOT DISTINCT WHERE status IN ('open','publishing','conflicted')` (shared team draft; D-wfc-1); `CHECK (octet_length(document::text) <= 5_000_000)`.
Indexes: unique partial index = "open draft for this editor page"; `(workspace_id, status, updated_at desc)` (drafts list/banner "draft in progress"); `(workspace_id, base_version)`.
Validation result schema (v1):
```json
{"v":1,"ok":false,"validated_at":"2026-11-16T10:00:00Z","stats":{"statuses":8,"transitions":14,"affected_issues":312},
 "errors":[{"code":"workflow.no_default_status","path":"/statuses","message_key":"validation.workflow.no_default_status","params":{}},
           {"code":"fields.required_without_default_on_create","path":"/field_configs/12","params":{"field":"custom:environment","team":"DQ"}}],
 "warnings":[{"code":"fields.hidden_but_required","path":"/field_configs/3","params":{}}],
 "resolutions":[{"code":"fields.required_backfill","options":["set_value","exempt","block_publish"],"job_id":null}]}
```
Validation codes: workflow: `workflow.no_default_status`, `workflow.no_completed_status`, `workflow.no_canceled_status`, `workflow.duplicate_target_not_canceled`, `workflow.too_many_statuses`, `workflow.status_unreachable` (strict mode), `workflow.strict_without_transitions`, `workflow.gate_unknown_type`, `workflow.gate_config_invalid`, `workflow.gate_entitlement_missing`, `workflow.unmapped_issues` (statuses removed or type workflow rebound with issues lacking mapping), `workflow.deleted_status_referenced` (rules/views, from `config_references`), `workflow.acl_empty_allow_list` (restricted with no allow rows); fields: `fields.required_without_default_on_create`, `fields.hidden_but_required`, `fields.customer_editable_not_visible`, `fields.status_unknown`, `fields.option_archived_default`, `fields.limit_exceeded`, `fields.required_backfill` (resolution needed), `fields.role_field_not_user_type`. Errors block publish; warnings do not. Validation runs on every save (debounced, async job for large drafts) and again inside the publish transaction.
RLS tenant. Events: drafts are private config and emit nothing on create/update (catalogue 3.6); `config_draft.discarded` (catalogue). Permissions: editing a draft needs the domain edit atom (`workflow.edit` / `workflow.transitions.edit` / `gate.manage`, `field.config.edit` / `field.definition.manage`, roles and rules per 01/06) and `config.version.read` to list drafts; publish atoms `workflow.publish`, `field.config.publish`, roles/rules publish atoms per 01/06. Entitlement `draft_publish` (Plus+); below Plus the API creates and publishes in one request. Retention: published/discarded drafts purged after 30 days (versions persist).

### 3.33 `config_versions`
Purpose: immutable published snapshots; basis for diff and restore. No updated_at.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| domain | text | no | | same enum as drafts minus `blueprint` |
| subject_id | uuid | yes | | |
| version | int | no | | 1..n per (domain, subject) |
| snapshot | jsonb | no | | full state after publish (schemas 5.4); gzip-compressed by TOAST |
| diff | jsonb | yes | | RFC 6902 JSON Patch from previous version (for the diff viewer; recomputable) |
| source | text | no | `'publish'` | CHECK in (`publish`,`restore`,`blueprint`,`import`,`system`,`autopublish`) |
| restored_from_version | int | yes | | |
| comment | text | yes | | publish note |
| checksum | text | no | | sha256 of snapshot |
| published_by_type / published_by_id | text / uuid | | | |
| published_at | timestamptz | no | now() | |

Constraints: `unique(workspace_id, id)` (06 FK target for rule versions); `unique (workspace_id, domain, subject_id, version) NULLS NOT DISTINCT`. Indexes: unique index serves "latest version" and the history list (`ORDER BY version DESC`). RLS tenant. Retention: keep last 50 versions per subject plus anything < 12 months old; older ones pruned (snapshots only; `audit_log` keeps the fact). Restore: create a new `open` draft from an old snapshot (subject to current validation, e.g. deleted statuses cannot be resurrected: soft-deleted statuses are revived only if plan allows), then publish creates version n+1 with `source='restore'`.
Events (catalogue): `config_version.published` (payload `version {id, kind, scope_type, scope_id, number, previous_version_id, diff_summary, validation_warnings}`), `config_version.restored`; object-level events (`workflow.updated`, `status.*`, `gate.*`, `field.*`, `field_config.updated`, `issue_type.team_*`) are emitted in the same transaction with `origin.type=publish`. Catalogue `kind` enum lacks `blueprint`-sourced versions (those use the target domain kinds). Permissions: `config.version.read`, `config.version.restore`. Consumers: effective-cache recompute, webhooks (admin-only visibility), realtime `workspace.config_changed`, audit.

---
## H. Preferences and internal strings

### 3.34 `user_prefs`
Purpose: personal preferences per workspace (`NULL` column = inherit workspace default setting `prefs.default.<name>`, then code default). Hot path: loaded with `GET /v1/me`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | PK part |
| user_id | uuid | no | | PK part; composite FK `(workspace_id, user_id) -> workspace_members` |
| theme | text | yes | | CHECK in (`light`,`dark`,`system`,`host`) (N4 a, Nov 20: `custom` removed; `system` = follow the OS colour scheme, `host` = follow the embedding host app). Extension path for user custom themes: see the note under this table |
| custom_theme | jsonb | yes | | **Reserved, unused in v1**: always NULL, not exposed in the API UI, rejected by the service while `ui.user_custom_themes` is off. Shape when enabled: token map as `branding.tokens` |
| density | text | yes | | CHECK in (`compact`,`comfortable`); NULL = compact for internal, comfortable for customers |
| font_size | text | yes | | CHECK in (`small`,`medium`,`large`) |
| ui_language | text | yes | | FK languages |
| timezone | text | yes | | IANA |
| date_format / time_format / number_format | text | yes | | same enums as `workspace_regional.formats` |
| first_weekday | smallint | yes | | 0..6 |
| pointer_cursor, underline_links, reduce_motion, high_contrast, larger_targets | boolean | yes | | accessibility/appearance |
| focus_ring | text | yes | | CHECK in (`default`,`strong`) |
| disable_single_key_shortcuts | boolean | yes | | |
| shortcut_overrides | jsonb | no | `'{}'` | `{"v":1,"bindings":{"issue.create":"c"}}`; ids from `shortcuts.json`; max 200 keys |
| default_home | text | yes | | CHECK in (`inbox`,`my_issues`,`home`,`team`,`dashboard`,`saved_view`,`my_tickets`) (F09: `home` = the Home dashboard of `home_layout`, `my_tickets` = customer default) |
| default_home_ref_id | uuid | yes | | when `default_home` is `team`: `teams.id` (01), `dashboard`: `dashboards.id` (04 11.1), `saved_view`: `saved_views.id` (04 9.1); polymorphic, no FK; validated by service and nulled by 01/04 on delete (04 request, modified: kept as text + ref instead of jsonb; `team` added by F09); CHECK `(default_home IN ('team','dashboard','saved_view')) = (default_home_ref_id IS NOT NULL)` |
| auto_assign_on_create / auto_assign_on_start | boolean | yes | | |
| comment_submit_key | text | yes | | CHECK in (`enter`,`mod_enter`) |
| emoji_conversion, open_links_same_tab, remember_last_type_team | boolean | yes | | |
| default_issue_layout | text | yes | | CHECK in (`list`,`board`,`timeline`,`table`) |
| translate_mode | text | yes | | CHECK in (`off`,`on_demand`,`auto`) |
| translate_to | text | yes | | FK languages |
| show_original | boolean | yes | | |
| shell_layout | jsonb | no | `'{}'` | schema below |
| home_layout | jsonb | no | `'{}'` | F09: per-user Home widgets, schema `home_layout_v1` (owned by F09 5.2: `{"v":1,"widgets":[...]}`, max 32 KB, unknown widget ids ignored at render and stripped on save). `{}` = inherit setting `home.layout` (role, then workspace), then code default |
| my_issues_state | jsonb | no | `'{}'` | F09: per-tab display/filter of My issues, `{"v":1,"tabs":{"assigned":{"filter":{},"display":{...},"show_closed":false}},"last_tab":"assigned"}`; `display` validates against 04 9.8 v1, `filter` against filter-AST v1 (04 9.7); max 16 KB; unknown tab keys rejected |
| version | int | no | 1 | |

**Extension path: user custom themes (not in v1).** Adding a theme value is a migration that replaces the `theme` CHECK (or moves to a `themes` lookup table with an FK), plus a bump of the `PrefsValues` schema version in the API contract. The server rejects any `theme` value outside the current set with 422 `validation_failed`, and the client falls back to `system` when it reads an unknown theme (older client, newer server). When enabled (setting `ui.user_custom_themes`, off by default) `custom_theme` is validated against the token whitelist (the same set `branding.tokens` allows) and the contrast guard (design-system 3.4); a failing theme is not saved. Workspace-admin custom theme (D-ds-18, `branding.tokens`) is unchanged.

PK `(workspace_id, user_id)`. Index: PK. RLS tenant; additionally the API only lets a user read/write own row (service; admins cannot read other users' prefs except `shell_layout` reset). Validation: ui_language must be enabled in `workspace_languages`; admin-locked prefs (`settings.is_locked` on `prefs.default.*`) reject writes with `setting_locked`. Customers: columns in the "reduced version" only (service allow-list).
`shell_layout` schema (v1, also value of setting `shell.layout`):
```json
{"v":1,"sidebar":{"collapsed":false,"width":248,
   "sections":[{"id":"personal","hidden":false,"collapsed":false,"items":["inbox","my_issues"]},
               {"id":"favorites","hidden":false,"collapsed":false},
               {"id":"teams","order":["<team id>","<team id>"],"items":{"<team id>":{"collapsed":true,"hidden_children":["cycles"]}}},
               {"id":"workspace","hidden":false,"items":["projects","views","customers","dashboards","roadmap"],"hidden_items":["roadmap"]}],
   "pinned":[{"type":"issue","id":"..."},{"type":"saved_view_pin","id":"<saved_view_pins.id (04 9.6)>"}]},  // pinned type in (issue, project, saved_view_pin, dashboard, document) (F26)
  "locked":["inbox","teams"]}
```
`locked` is only meaningful in the workspace/role default (user value cannot change locked ids; unknown/inaccessible ids ignored at render). Events: `user_prefs.updated` (catalogue; keys only; the `keys[]` enum includes `home_layout`, `my_issues_state`, `default_home`, `default_home_ref_id`, see addenda). `version` bumps on every column including `home_layout` and `my_issues_state`. F04's `remember_last_type_per_team` request is the existing column `remember_last_type_team` (code default true); `auto_assign_on_create` already exists. Permission: self only; resetting another user's layout needs `workspace.settings.edit`.

### 3.35 `ui_string_overrides` (internal use only)
Purpose: our own support/white-label overrides of catalogue strings. **Not exposed** in admin UI, API or blueprints.

| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| key | text | no | catalogue key (`nav.inbox`), must exist in the shipped catalogue (CI check) |
| language | text | no | FK languages |
| value | text | no | ICU MessageFormat, validated parse, max 500 chars |
| reason | text | yes | support ticket reference |
| created_by_id | uuid | yes | instance admin |

PK `(workspace_id, key, language)`. RLS tenant for SELECT; INSERT/UPDATE/DELETE only by instance-admin DB role (no tenant write policy). Cached via `config_epochs.terminology_epoch` (bumped together). Event `ui_string.overridden` (addenda, audit only). Permission: `instance.settings.manage` (instance admin console). Lookup order for UI text: ui_string_overrides -> terminology interpolation -> catalogue.

---
## 4. Algorithms

### 4.1 Built-in field registry (code, not a table)
`builtin_key` values and their code defaults (V = default visible, R = default required mode, CV = customer visible, CE = customer editable, flags: `req` can be required, `cust` customer-capable, `hide` can be hidden). Default `placement` is derived from group.

| builtin_key | Group | V | R | CV | CE | req | cust | hide |
|---|---|---|---|---|---|---|---|---|
| title | - | yes | always | yes | until_triaged | fixed | yes | no |
| description | - | yes | never | yes | until_triaged | yes | yes | yes |
| acceptance_criteria | - | yes | never | no | never | yes | no | yes |
| resolution_notes | - | yes | never | no | never | yes | yes | yes |
| resolution | classification | yes | never | yes | never | yes | yes | yes |
| status | people | yes | always | yes | never | fixed | yes | no |
| priority | people | yes | never | yes | never | yes | yes | yes |
| assignees | people | yes | never | yes | never | yes | yes | yes |
| reporter | people | yes | never | yes | never | no | yes | yes |
| labels | classification | yes | never | no | never | yes | no | yes |
| components | classification | yes | never | no | never | yes | no | yes |
| issue_type | classification | yes | always | yes | never | fixed | yes | no |
| project | planning | yes | never | no | never | yes | no | yes |
| milestone | planning | yes | never | no | never | yes | no | yes |
| cycle | planning | yes | never | no | never | yes | no | yes |
| parent | planning | yes | never | no | never | yes | no | yes |
| estimate | effort_dates | no | never | no | never | yes | no | yes |
| original_estimate / remaining_estimate / time_spent | effort_dates | no | never | no | never | yes | no | yes |
| due_date | effort_dates | no | never | no | never | yes | yes | yes |
| start_date | effort_dates | no | never | no | never | yes | no | yes |
| affects_versions / fix_versions | versions_env | no | never | no | never | yes | yes | yes |
| attachments | - | yes | never | yes | always | yes | yes | yes |
| worklog | - | yes | never | no | never | no | no | yes |
| relations | - | yes | never | no | never | no | no | yes |
| checklist | - | yes | never | no | never | no | no | yes |
| customer | customer | yes | never | yes | never | no | yes | yes |
| visible_to_customer | customer | yes | never | no | never | no | no | yes |
| sla | customer | yes | never | no | never | no | yes | yes |
Customer-visible defaults (P03.2): status, title, description, priority, issue type, assignee (display per `service_desk.show_assignee_to_customers`, default `team`) and external comments; **off by default** labels, components, SLA due. A `customer_visible` row is effective only if the matching `customers.show_*` setting (3.29.1) is also true where one exists (`show_labels`, `show_components`, `show_sla_due`, `show_priority`, `show_issue_type`).
Custom fields: code default `is_visible=false`, `required_mode='never'`, `customer_visible=false`, `customer_editable='never'`, `edit_mode='anyone'`, `default_kind='none'`, `group_key='custom'`, placement all false except `issue_sidebar` once visible.

### 4.2 Field resolver (layered, attribute-level)
Input `(workspace, team_id, issue_type_id|null, field)`; output one resolved record + `source_map`.
```
layers = rows of field_configs where field matches
         AND (team_id IS NULL OR team_id = :team)
         AND (issue_type_id IS NULL OR issue_type_id = :type)
order by level ASC            -- 0 workspace, 1 team, 2 type, 3 team+type
resolved := code_default(field)                 -- 4.1 registry or custom-field default
for row in layers:                              -- later (more specific) wins
   for attr in SCALAR_ATTRS:                    -- is_visible, required_mode(+status arrays as one unit),
       if row.attr IS NOT NULL: resolved.attr = row.attr; source[attr] = scope(row)
   for key in label_i18n / help_i18n / placement:   -- merged per language key / per placement key
       resolved.label[key] = row.label[key]
   required_mode, required_status_ids, required_status_categories are ONE unit (set together)
   default_kind + default_value are ONE unit; default_kind='none' clears an inherited default
   edit_mode + editable_by are ONE unit; group_key + sort_key are ONE unit
```
Set-based SQL used by the recompute job (per team/type; one `GROUP BY field`):
```sql
SELECT COALESCE(builtin_key,'c:'||custom_field_id::text) AS fkey,
  (array_agg(is_visible ORDER BY level DESC) FILTER (WHERE is_visible IS NOT NULL))[1] AS is_visible,
  (array_agg(required_mode ORDER BY level DESC) FILTER (WHERE required_mode IS NOT NULL))[1] AS required_mode,
  (array_agg(customer_editable ORDER BY level DESC) FILTER (WHERE customer_editable IS NOT NULL))[1] AS customer_editable
  /* ...same pattern per attribute unit; unit attributes use a row-picking lateral on the max(level) row where the unit's anchor attribute IS NOT NULL */
FROM field_configs
WHERE workspace_id=$1 AND (team_id IS NULL OR team_id=$2) AND (issue_type_id IS NULL OR issue_type_id=$3)
GROUP BY 1;
```
Per-user step at read time: drop fields where `NOT is_visible` or user lacks `field.<key>.view`; for customer member types require `customer_visible`; editability = `field.<key>.edit` AND (`edit_mode='anyone'` OR user in `editable_by`) AND (staff OR `customer_editable` permits given status category/triage); `required` is returned as flags for create vs transition. **Server validation** uses the same resolved record: on create evaluate `required_mode IN ('on_create','always')`; on update evaluate `always` (cannot clear) and, when status changes to status S (category C), `on_transition` where `S ∈ required_status_ids OR C ∈ required_status_categories`; exemptions (3.15) are consulted before reporting missing.
Edge cases: archived custom field -> not returned in create/edit, still returned on read with `archived:true`; field enabled for a team whose workflow lacks a referenced status id -> id ignored, category match still works; type with no `team_issue_types` row -> resolver not called (type not enabled).

### 4.3 Settings resolution (X1: value + source + locks)
Scope chain for context `(user?, team?, role_ids?)` of key K with def D:
```
chain (broad -> narrow): [default(code)] -> [instance cap/override] -> workspace -> role (only if 'role' in D.scopes; highest-precedence
        role among the user's roles by role priority) -> team ancestors (root -> ... -> team, each ancestor included only if
        D.inherit_group IS NULL for the team itself, or the child team's own `settings` row `team.inherit.<D.inherit_group>` (scope `team`, default true; resolved without inheritance, never itself inherited) is true; `team_closure` (01 3.13) supplies the ancestor list) -> user (only if 'user' in D.scopes)
walk broad -> narrow:
   row = settings[scope]; if none -> continue
   if D.lockable and an earlier row has is_locked -> stop (that earlier value stays; lower rows ignored)
   value = row.value; source = {scope_type, scope_id}; locked = row.is_locked
return {value, source, locked, locked_at: scope of the lock if any, default: D.default_value, inherited_from: previous source}
```
API shape per key: `{"key":"csat.enabled","value":true,"source":{"scope":"team","id":"…"},"locked":false,"inherited":{"value":false,"source":{"scope":"workspace"}}}`. Writing a lower-scope value while an upper lock exists returns `409 setting_locked`. Locking an upper scope does not delete lower rows (they are ignored and reappear if unlocked) — the admin UI lists "overrides ignored due to lock". `instance_max` clamps numeric/enum results (`files.max_upload_bytes`). Cache: per-workspace map loaded with one query `WHERE workspace_id=$1` (rows are few) keyed by `settings_epoch`; user scope loaded lazily with `GET /me`.

### 4.4 Publish algorithm (workflow/fields/roles/rules)
1. `SELECT … FROM config_drafts WHERE id=$1 FOR UPDATE`; status must be `open`; set `publishing`.
2. Compare `base_version` with `max(config_versions.version)`; mismatch -> `conflicted` (UI offers rebase: three-way merge of draft document vs new live snapshot; conflicts listed per path).
3. Re-run validation; any error aborts (status back to `open`).
4. Create required backfill jobs if the draft chose `set_value` (they must complete before publish when strategy is `block_publish`).
5. Diff live vs draft; apply with the domain applier in the **same** transaction (workflow applier also reconciles 05 `sla_pause_rules` for statuses whose pause toggle changed, R3): inserts/updates/deletes (statuses removed -> need an executed `status_deletion_plans`; otherwise error `workflow.unmapped_issues`), `config_references` refresh, `config.bump` epochs.
6. Insert `config_versions`, update `workflows.published_version`, mark draft `published`, emit `config_version.published`, enqueue `fields.recompute`/cache purge, write `audit_log`.
Failure at any step rolls back everything (single DB transaction except async jobs which are enqueued via the outbox).

---
## 5. JSONB schemas and package format

### 5.1 Blueprint package (`.draqen-blueprint.json`, `format_version: 1`)
Envelope:
```json
{
 "format": "draqen.blueprint", "format_version": 1,
 "key": "software-team", "name_i18n": {"en": "Software team"}, "description_i18n": {"en":"Linear-style dev workflow"},
 "version": 3, "min_app_version": "0.3.0",
 "publisher": {"name": "Draqen", "key_id": "draqen-2026"},
 "created_at": "2026-11-16T09:00:00Z",
 "parts": ["issue_types","workflows","fields","roles","terminology","notifications","templates","rules","settings","security_levels","team_template"],
 "content": { /* see 5.1.1 */ },
 "checksum": "sha256:9f2c…",                         // sha256 over RFC 8785 canonical JSON of `content`
 "signature": {"alg": "ed25519", "key_id": "draqen-2026", "value": "base64…"}   // over the checksum bytes; optional
}
```
Exclusions (enforced on export and re-checked on import; violations rejected): users, issues, comments, customers, API keys, OAuth secrets, webhook URLs/secrets, integration credentials, email addresses, file contents, role assignments. References between objects use **keys** (type key, workflow key, status key, field key, role template key), never UUIDs; files (logo) are not part of packages.

#### 5.1.1 `content` schema
```
content: {
  issue_types:   [{key, name_i18n, plural_name_i18n, description_i18n?, level, icon, color, is_default_for_create?, sort}],
  issue_type_rules: [{parent: type_key, child: type_key}],
  workflows:     [{key, name_i18n, description_i18n?, statuses:[{key, name_i18n, customer_label?, category, color, is_default?, is_duplicate_target?}],
                   transitions?: [{from: status_key|null, to: status_key, access_mode?, acl?:[{subject_type:"role"|"member_type"|"group_key", ref, effect}],
                                   gates?:[{gate_type, config, when_filter?, message_i18n?}]}]}],
  custom_fields: [{key, type, name_i18n, description_i18n?, is_role_field?, type_config?, options?:[{key,label_i18n,color?}]}],
  field_configs: [{field:"builtin:<key>"|"custom:<key>", team:null|"$team", issue_type:type_key|null, <attributes as in field_configs; omitted = inherit>}],
  roles:         {enable_templates:[role_template_key], permission_overrides?: [...] /* owned by 01 schema */},
  terminology:   [{term, language, singular, plural}],
  notifications: [{event, channel, enabled, locked?}],
  templates:     [{key, type_key, name_i18n, payload:{title_prefix?, description_md?, acceptance_md?, defaults?:{priority?,labels?[]}}}],
  rules:         [{preset: <06 rule preset key>, key, enabled, params}],
  sla:           [{preset: <05 preset key>, params, pause_rules?: [{status: status_key, applies_to: "resolution"|"first_response"|"all", reason_key}]}],  // pause rules are created by reference to 05 `sla_pause_rules` (R3)
  dashboards:    [{preset: <04 preset key>}],
  project_templates: [{preset: <04 preset key>}], document_templates: [{preset: <04 preset key>}], dashboard_templates: [{preset: <04 preset key>}], system_views: [{preset: <04 preset key>}],   // 04 section 16 embeds (accepted request)
  settings:      [{scope:"workspace"|"team", key, value, locked?}],
  security_levels: [{key, name_i18n, description_i18n?, color?, members?:[{subject_type:"role"|"dynamic", ref}]}],   // P03.6: tables owned by 02; EMPTY in all built-in blueprints; members reference role template keys or dynamic subjects (`reporter`, `assignees`, `customer_admins_of_issue_customer`), never users/groups
  security_default_rules: [{scope:"team"|"project"|"issue_type", scope_ref, level: level_key}],   // applied through 02's API in the same apply transaction; same exclusions as roles (no user ids)
  team_template: {default_workflow: workflow_key, issue_types:[{type: type_key, workflow: workflow_key, enabled}], settings:[{key,value}], role_defaults?:[...]}
}
```
Validation on import: JSON Schema `draqen.blueprint.v1`; unknown top-level keys listed as `unknown` and skipped; gate types/setting keys/event names/permission atoms checked against local registries (unknown => skipped with warning, never executed); plan entitlements checked per part (e.g. `rules` needs `feature.rules`); `min_app_version` vs running version; checksum recomputed; signature verified against `blueprint_trusted_keys` (`verified` / `unverified` / `invalid`; invalid is rejected).

#### 5.1.2 `merge_report` (also the preview response)
```json
{"v":1,"blueprint":"software-team@3","summary":{"add":14,"change":2,"skip_exists":31,"conflict":1,"forbidden":0,"unknown":0},
 "items":[
  {"kind":"status","key":"software.in_review","parent":"workflow:software","action":"skip_exists","reason":"seed_key_match"},
  {"kind":"status","key":"software.code_merged","action":"add","selected":true},
  {"kind":"field_config","key":"builtin:estimate|ws|-","action":"change","selected":false,"diff":{"is_visible":{"from":false,"to":true}}},
  {"kind":"custom_field","key":"environment","action":"conflict","reason":"key_exists_different_type","selected":false}]}
```
Matching: by `seed_key`, else by natural key (type key, workflow key, field key, status name_default+category); never overwrites unless the item is `selected` and action is `change`. Additive applies create a `blueprint_apply` draft -> published like other config (Plus+; below Plus auto-published).

### 5.2 Gate registry contract (consumed here, owned by 06)
`Gate{ Type string; ConfigSchema JSONSchema(v); Validate(cfg) error; Evaluate(ctx IssueChangeCtx, cfg) GateResult{Passed bool; Missing []MissingItem; Message}; RequiresEntitlement string; ApplicableOn ["transition","create"] }`. Adding a gate type = new Go file registering itself; no migration. Unknown `gate_type` rows (e.g. after downgrade) are treated as **failing closed** with `gate_unknown_type` so rules cannot be bypassed silently, and flagged in validation.

### 5.3 Settings registry file shape
As the example in 3.29, authored as one JSON file per category; a CI test asserts: unique keys, schema compiles, default validates against schema, `scopes` non-empty, every key has i18n description key.

### 5.4 Draft/version snapshot schemas
`workflow` (v1): `{"v":1,"workflow":{"id","name_i18n","description_i18n","seed_key"},"statuses":[{id,name_i18n,description_i18n,customer_label,category,color,is_default,system_key,sort_key,deleted:false}],"sla_pause_status_ids":["<status id>"] /* display copy of 05 pause rules; written through 05 at publish, R3 */,"transitions":[{id,from,to,name_i18n,is_enabled,access_mode,sort_key,acl:[{subject_type,subject_id,effect}],gates:[{id,gate_type,config,config_schema_version,when_filter,message_i18n,position,is_enabled}]}],"deletions":[{status_id,replacements:[...]}]}`. New objects get app-generated UUIDv7 inside the draft (stable on publish). `team_issue_types` and `status_visibility` are **not** carried in the workflow draft (immediate endpoints, F06 D-F06-4; changed from the first draft).
`fields` (v1): `{"v":1,"field_configs":[{...}],"backfills":[{field,strategy,filter,value}]}`. Definitions and options are **not** in the draft (F06 D-F06-2); `config_versions.snapshot` of domain `fields` additionally stores `defs_digest` (sha256 of defs + options at publish) so the diff viewer can show that definitions changed in between.
`roles`, `rules`: schemas owned by 01 / 06 (each must provide `Snapshot(ws) -> doc`, `Validate(doc)`, `Apply(tx, doc)`; this file only stores the document).
Size guard: documents > 5 MB rejected; fields draft of 200 fields x 40 layer rows ~ 1.5 MB.

---
## 6. Invariants and business rules

| Rule | Enforced in |
|---|---|
| Row belongs to one workspace; all refs composite | DB (FKs, RLS) |
| Status `category` in fixed set; `is_default` only triage/backlog/unstarted; duplicate target is canceled | DB CHECK |
| One default status and one duplicate target per live workflow | DB partial unique |
| Max 30 live statuses per workflow; max 200 live custom fields | DB trigger (+ plan limits in service) |
| Transition endpoints belong to `workflow_id` | DB trigger |
| `field_configs` exactly one of builtin/custom; uniqueness per layer | DB CHECK + unique NULLS NOT DISTINCT |
| `required_mode='on_transition'` has status/category targets | DB CHECK |
| `issue.status_id` belongs to the workflow resolved from `team_issue_types` (team, type) | Service (issue write path) |
| Strict mode: move allowed iff enabled edge exists AND ACL allows; free mode: ACL + gates still apply | Service (workflow engine) |
| Gates and field requirements evaluated inside the write transaction; unknown gate type fails closed | Service |
| Customer-editable implies customer-visible; hidden+required warns | Publish validation |
| Removing a status requires executed deletion plan; no status referenced by live issues is ever hard-deleted | Service + DB (no DELETE grant on `statuses`) |
| Draft publish: base version check, re-validation, single transaction | Service |
| Setting write rejected when a higher scope locks it; value must satisfy `json_schema` and `instance_max` | Service (+ DB scope trigger) |
| Default language enabled; user language must be enabled | DB trigger / service |
| Custom domain hostname globally unique; verified before active | DB unique + service poller |
| Blueprint packages never contain secrets/PII; checksum and signature verified | Service |
| `ui_string_overrides` writable only by instance-admin role | DB grants/RLS |
| Terms limited to the 14 keys | DB CHECK |
| Epochs bumped in the same transaction as the config write | Service helper (deferred constraint test in CI) |
| No `pauses_sla` on statuses; pause toggle writes `sla_pause_rules` (05) inside the publish transaction (R3) | Service (workflow applier calling 05) |
| `team_issue_types` unique per (team,type); workflow binding change needs a status-mapping job | DB PK + service |
| Registry keys exist only as `settings` rows (R4); a key cannot be stored on `teams`/`workspaces` | Service + 01 schema |
| `workflow_gates.gate_type` must exist in `gate_types`; unknown type at runtime fails closed | DB FK (by value) + service |
| Business hours are never stored in `workspace_regional` (R10) | Schema (no column) |

Sizing notes: all tables here are small (admin config) except `settings` (<= tens of thousands rows), `field_change_backups` / `field_requirement_exemptions` (<= issues x affected fields, temporary) and `config_versions` (snapshots; bounded by retention). The only hot reads are `effective_field_configs` (PK-like lookup), `statuses` by workflow, `workflow_transitions` by workflow, `settings` per workspace (one query, cached), `terminology` and `user_prefs` (PK) — all index lookups, none scale with issue count.

---
## 7. Example rows / seed data: built-in blueprints

Built-in blueprints are shipped as signed packages in the repo (`blueprints/*.draqen-blueprint.json`), upserted into `blueprints/blueprint_versions` at deploy (`workspace_id NULL`, `source='builtin'`, signed by key `draqen-2026`). Roles reference the built-in role templates of 01 (`owner, admin, developer, support_agent, project_manager, customer_admin, customer_user, guest`). `$team` in a field config means "the team being created/selected at apply time". All packages share this **status palette**: triage `#F2994A`, backlog `#95A2B3`, unstarted `#E2E2E2`, started `#F2C94C`, review `#26B5CE`, completed `#5E6AD2`/`#4CB782`, canceled `#8A8F98`.
Fields below not mentioned in `field_configs` use the registry default (4.1); rows are listed explicitly where a blueprint changes visibility/required/customer behaviour, and dates/effort/versions are written out as hidden (R3.2).

### 7.1 Blueprint `software-team` (Software team)
```json
{
 "key": "software-team", "version": 1, "parts": ["issue_types","workflows","fields","roles","terminology","notifications","templates","rules","settings","security_levels","team_template"],
 "content": {
  "issue_types": [
   {"key":"epic","name_i18n":{"en":"Epic"},"plural_name_i18n":{"en":"Epics"},"level":2,"icon":"layers","color":"#8E6EE8","sort":10},
   {"key":"issue","name_i18n":{"en":"Issue"},"plural_name_i18n":{"en":"Issues"},"level":1,"icon":"circle-dot","color":"#5E6AD2","is_default_for_create":true,"sort":20},
   {"key":"bug","name_i18n":{"en":"Bug"},"plural_name_i18n":{"en":"Bugs"},"level":1,"icon":"bug","color":"#EB5757","sort":30},
   {"key":"sub_issue","name_i18n":{"en":"Sub-issue"},"plural_name_i18n":{"en":"Sub-issues"},"level":0,"icon":"corner-down-right","color":"#95A2B3","sort":40}
  ],
  "issue_type_rules": [
   {"parent":"epic","child":"issue"},{"parent":"epic","child":"bug"},
   {"parent":"issue","child":"sub_issue"},{"parent":"bug","child":"sub_issue"}
  ],
  "workflows": [{
   "key":"software","name_i18n":{"en":"Software"},"description_i18n":{"en":"Triage to done, with review"},
   "statuses":[
    {"key":"triage","name_i18n":{"en":"Triage"},"category":"triage","color":"#F2994A"},
    {"key":"backlog","name_i18n":{"en":"Backlog"},"category":"backlog","color":"#95A2B3","is_default":true},
    {"key":"todo","name_i18n":{"en":"Todo"},"category":"unstarted","color":"#E2E2E2"},
    {"key":"in_progress","name_i18n":{"en":"In Progress"},"category":"started","color":"#F2C94C"},
    {"key":"in_review","name_i18n":{"en":"In Review"},"category":"started","color":"#26B5CE"},
    {"key":"done","name_i18n":{"en":"Done"},"category":"completed","color":"#5E6AD2"},
    {"key":"canceled","name_i18n":{"en":"Canceled"},"category":"canceled","color":"#8A8F98"},
    {"key":"duplicate","name_i18n":{"en":"Duplicate"},"category":"canceled","color":"#8A8F98","is_duplicate_target":true}
   ],
   "transitions":[
    {"from":null,"to":"done","gates":[
      {"gate_type":"required_fields","config":{"fields":[{"field":"builtin:resolution"}],"allow_exempt":true},"when_filter":{"issue_type":{"key":{"eq":"bug"}}},"message_i18n":{"en":"Choose a resolution before closing a bug."}}]}
   ]
  }],
  "custom_fields": [
   {"key":"environment","type":"select","name_i18n":{"en":"Environment"},"options":[
     {"key":"production","label_i18n":{"en":"Production"}},{"key":"staging","label_i18n":{"en":"Staging"}},
     {"key":"development","label_i18n":{"en":"Development"}},{"key":"local","label_i18n":{"en":"Local"}}]},
   {"key":"developer","type":"user","is_role_field":true,"name_i18n":{"en":"Developer"},"type_config":{"v":1,"user":{"allowed_role_ids":[],"allowed_group_ids":[],"allow_customers":false}}},
   {"key":"dev_lead","type":"user","is_role_field":true,"name_i18n":{"en":"Dev lead"},"type_config":{"v":1,"user":{"allowed_role_ids":[],"allowed_group_ids":[],"allow_customers":false}}},
   {"key":"product_lead","type":"user","is_role_field":true,"name_i18n":{"en":"Product lead"},"type_config":{"v":1,"user":{"allowed_role_ids":[],"allowed_group_ids":[],"allow_customers":false}}}
  ],
  "field_configs": [
   {"field":"builtin:title","team":null,"issue_type":null,"is_visible":true,"required_mode":"always","customer_visible":false,"customer_editable":"never","group_key":null,"sort_key":"a0"},
   {"field":"builtin:description","is_visible":true,"required_mode":"never","customer_visible":false,"customer_editable":"never","sort_key":"a1"},
   {"field":"builtin:acceptance_criteria","is_visible":true,"required_mode":"never","customer_visible":false,"sort_key":"a2"},
   {"field":"builtin:resolution_notes","is_visible":true,"required_mode":"never","customer_visible":false,"sort_key":"a3"},
   {"field":"builtin:resolution_notes","issue_type":"bug","is_visible":true,"required_mode":"on_transition","required_status_categories":["completed"],"label_i18n":{"en":"Resolution notes"}},
   {"field":"builtin:resolution","is_visible":true,"required_mode":"never","customer_visible":false,"group_key":"classification","sort_key":"b0"},
   {"field":"builtin:status","is_visible":true,"required_mode":"always","group_key":"people","sort_key":"c0"},
   {"field":"builtin:priority","is_visible":true,"required_mode":"never","group_key":"people","sort_key":"c1"},
   {"field":"builtin:assignees","is_visible":true,"required_mode":"never","group_key":"people","sort_key":"c2"},
   {"field":"builtin:reporter","is_visible":true,"required_mode":"never","group_key":"people","sort_key":"c3"},
   {"field":"builtin:labels","is_visible":true,"group_key":"classification","sort_key":"b1"},
   {"field":"builtin:components","is_visible":true,"group_key":"classification","sort_key":"b2"},
   {"field":"builtin:issue_type","is_visible":true,"required_mode":"always","group_key":"classification","sort_key":"b3"},
   {"field":"builtin:project","is_visible":true,"group_key":"planning","sort_key":"d0"},
   {"field":"builtin:milestone","is_visible":true,"group_key":"planning","sort_key":"d1"},
   {"field":"builtin:cycle","is_visible":true,"group_key":"planning","sort_key":"d2"},
   {"field":"builtin:parent","is_visible":true,"group_key":"planning","sort_key":"d3"},
   {"field":"builtin:estimate","is_visible":false,"group_key":"effort_dates","sort_key":"e0"},
   {"field":"builtin:original_estimate","is_visible":false,"group_key":"effort_dates","sort_key":"e1"},
   {"field":"builtin:remaining_estimate","is_visible":false,"group_key":"effort_dates","sort_key":"e2"},
   {"field":"builtin:time_spent","is_visible":false,"group_key":"effort_dates","sort_key":"e3"},
   {"field":"builtin:due_date","is_visible":false,"group_key":"effort_dates","sort_key":"e4"},
   {"field":"builtin:start_date","is_visible":false,"group_key":"effort_dates","sort_key":"e5"},
   {"field":"builtin:affects_versions","is_visible":false,"group_key":"versions_env","sort_key":"f0"},
   {"field":"builtin:fix_versions","is_visible":false,"group_key":"versions_env","sort_key":"f1"},
   {"field":"custom:environment","is_visible":false,"required_mode":"never","group_key":"versions_env","sort_key":"f2"},
   {"field":"custom:environment","issue_type":"bug","is_visible":false},
   {"field":"custom:developer","is_visible":true,"default_kind":"role_default","group_key":"people","sort_key":"c4"},
   {"field":"custom:dev_lead","is_visible":true,"default_kind":"role_default","group_key":"people","sort_key":"c5"},
   {"field":"custom:product_lead","is_visible":true,"default_kind":"role_default","group_key":"people","sort_key":"c6"},
   {"field":"builtin:attachments","is_visible":true,"customer_visible":false,"customer_editable":"never"},
   {"field":"builtin:checklist","is_visible":true},
   {"field":"builtin:customer","is_visible":false,"group_key":"customer"},
   {"field":"builtin:visible_to_customer","is_visible":false,"group_key":"customer"},
   {"field":"builtin:sla","is_visible":false,"group_key":"customer"}
  ],
  "roles": {"enable_templates":["owner","admin","developer","project_manager","guest"], "transition_acl":"default_allow"},
  "terminology": [
   {"term":"issue","language":"en","singular":"Issue","plural":"Issues"},{"term":"sub_issue","language":"en","singular":"Sub-issue","plural":"Sub-issues"},
   {"term":"team","language":"en","singular":"Team","plural":"Teams"},{"term":"project","language":"en","singular":"Project","plural":"Projects"},
   {"term":"milestone","language":"en","singular":"Milestone","plural":"Milestones"},{"term":"cycle","language":"en","singular":"Cycle","plural":"Cycles"},
   {"term":"customer","language":"en","singular":"Customer","plural":"Customers"},{"term":"label","language":"en","singular":"Label","plural":"Labels"},
   {"term":"component","language":"en","singular":"Component","plural":"Components"},{"term":"version","language":"en","singular":"Version","plural":"Versions"},
   {"term":"workspace","language":"en","singular":"Workspace","plural":"Workspaces"},{"term":"status","language":"en","singular":"Status","plural":"Statuses"},
   {"term":"priority","language":"en","singular":"Priority","plural":"Priorities"},{"term":"resolution","language":"en","singular":"Resolution","plural":"Resolutions"}
  ],
  "notifications": [
   {"event":"issue.assigned","channel":"inbox","enabled":true},{"event":"issue.assigned","channel":"email","enabled":true},
   {"event":"mention.created","channel":"inbox","enabled":true},{"event":"mention.created","channel":"email","enabled":true},
   {"event":"comment.created","channel":"inbox","enabled":true},{"event":"comment.created","channel":"email","enabled":false},
   {"event":"issue.status_changed","channel":"inbox","enabled":true},{"event":"issue.status_changed","channel":"email","enabled":false},
   {"event":"cycle.started","channel":"inbox","enabled":true},{"event":"sla.breached","channel":"inbox","enabled":false}
  ],
  "templates": [
   {"key":"bug_report","type_key":"bug","name_i18n":{"en":"Bug report"},"payload":{"title_prefix":"","description_md":"## Steps to reproduce\n1. \n\n## Expected\n\n## Actual\n\n## Environment\n","defaults":{"priority":3}}},
   {"key":"feature","type_key":"issue","name_i18n":{"en":"Feature"},"payload":{"description_md":"## Problem\n\n## Proposal\n\n## Out of scope\n","acceptance_md":"- [ ] \n"}}
  ],
  "rules": [
   {"preset":"git.pr_opened_set_status","key":"git_pr_open_to_review","enabled":false,"params":{"target_status":"in_review"}},
   {"preset":"git.pr_merged_set_status","key":"git_pr_merged_to_done","enabled":false,"params":{"target_status":"done"}},
   {"preset":"issue.parent_done_when_children_done","key":"cascade_parent_done","enabled":false,"params":{"target_status":"done"}}
  ],
  "settings": [
   {"scope":"workspace","key":"workflow.duplicate_behavior","value":"move_and_link"},
   {"scope":"workspace","key":"service_desk.show_assignee_to_customers","value":"team"},
   {"scope":"workspace","key":"customers.show_labels","value":false},{"scope":"workspace","key":"customers.show_components","value":false},{"scope":"workspace","key":"customers.show_sla_due","value":false},
   {"scope":"workspace","key":"customers.show_priority","value":true},{"scope":"workspace","key":"customers.show_issue_type","value":true},
   {"scope":"workspace","key":"security.admins_see_all","value":true},{"scope":"workspace","key":"security.show_hidden_counts","value":false},
   {"scope":"workspace","key":"retention.email_raw_days","value":180},{"scope":"workspace","key":"retention.notification_days","value":60},{"scope":"workspace","key":"rules.max_delay_days","value":30},
   {"scope":"workspace","key":"csat.enabled","value":false},
   {"scope":"workspace","key":"comments.allow_threads","value":true},
   {"scope":"workspace","key":"files.max_upload_bytes","value":10485760}
  ],
  "team_template": {
   "default_workflow":"software",
   "issue_types":[{"type":"epic","workflow":"software","enabled":true},{"type":"issue","workflow":"software","enabled":true},{"type":"bug","workflow":"software","enabled":true},{"type":"sub_issue","workflow":"software","enabled":true}],
   "settings":[{"key":"workflow.transition_mode","value":"free"},{"key":"triage.enabled","value":true},{"key":"cycles.enabled","value":true},{"key":"estimates.scale","value":"points"},{"key":"service_desk.enabled","value":false}]
  }
 }
}
```
Notes: role fields `developer`, `dev_lead`, `product_lead` are seeded **visible** (D-wfc-10 answered, Nov 17; the Support blueprint keeps them hidden/not seeded); R4.1 default Linear statuses plus Duplicate; "Code Review"/"Code Merged" are **not** seeded (admin-added); git rules ship disabled until a git integration exists. No transition ACL rows: everyone may move anywhere (R7.6).

### 7.2 Blueprint `support` (Support / service desk)
```json
{
 "key": "support", "version": 1, "parts": ["issue_types","workflows","fields","roles","terminology","notifications","templates","rules","settings","sla","dashboards","team_template"],
 "content": {
  "issue_types": [
   {"key":"request","name_i18n":{"en":"Request"},"plural_name_i18n":{"en":"Requests"},"level":1,"icon":"inbox","color":"#5E6AD2","is_default_for_create":true,"sort":10},
   {"key":"incident","name_i18n":{"en":"Incident"},"plural_name_i18n":{"en":"Incidents"},"level":1,"icon":"alert-triangle","color":"#EB5757","sort":20},
   {"key":"question","name_i18n":{"en":"Question"},"plural_name_i18n":{"en":"Questions"},"level":1,"icon":"help-circle","color":"#26B5CE","sort":30},
   {"key":"task","name_i18n":{"en":"Internal task"},"plural_name_i18n":{"en":"Internal tasks"},"level":0,"icon":"check-square","color":"#95A2B3","sort":40}
  ],
  "issue_type_rules": [{"parent":"request","child":"task"},{"parent":"incident","child":"task"},{"parent":"question","child":"task"}],
  "workflows": [{
   "key":"support","name_i18n":{"en":"Support"},"description_i18n":{"en":"Customer ticket lifecycle"},
   "statuses":[
    {"key":"new","name_i18n":{"en":"New"},"category":"triage","color":"#F2994A","is_default":false},
    {"key":"open","name_i18n":{"en":"Open"},"category":"unstarted","color":"#E2E2E2","is_default":true},
    {"key":"in_progress","name_i18n":{"en":"In progress"},"category":"started","color":"#F2C94C"},
    {"key":"waiting_on_customer","name_i18n":{"en":"Waiting on customer"},"category":"started","color":"#9B8AFB","customer_label":{"en":"Awaiting your reply"}},
    {"key":"resolved","name_i18n":{"en":"Resolved"},"category":"completed","color":"#4CB782"},
    {"key":"closed","name_i18n":{"en":"Closed"},"category":"completed","color":"#5E6AD2"},
    {"key":"duplicate","name_i18n":{"en":"Duplicate"},"category":"canceled","color":"#8A8F98","is_duplicate_target":true}
   ],
   "transitions":[
    {"from":null,"to":"waiting_on_customer","gates":[{"gate_type":"comment_required","config":{"visibility":"external","min_length":5,"must_be_new_in_this_change":true},"message_i18n":{"en":"Tell the customer what you need before waiting on them."}}]},
    {"from":null,"to":"resolved","gates":[{"gate_type":"required_fields","config":{"fields":[{"field":"builtin:resolution"}],"allow_exempt":true}}]}
   ]
  }],
  "custom_fields": [
   {"key":"environment","type":"select","name_i18n":{"en":"Environment"},"options":[
     {"key":"production","label_i18n":{"en":"Production"}},{"key":"staging","label_i18n":{"en":"Staging"}},{"key":"other","label_i18n":{"en":"Other"}}]},
   {"key":"affected_product","type":"text","name_i18n":{"en":"Affected product"},"type_config":{"v":1,"text":{"multiline":false,"max_length":120,"regex":null}}}
  ],
  "field_configs": [
   {"field":"builtin:title","is_visible":true,"required_mode":"always","customer_visible":true,"customer_editable":"until_triaged","sort_key":"a0"},
   {"field":"builtin:description","is_visible":true,"required_mode":"on_create","customer_visible":true,"customer_editable":"until_triaged","sort_key":"a1"},
   {"field":"builtin:acceptance_criteria","is_visible":false,"customer_visible":false},
   {"field":"builtin:resolution_notes","is_visible":true,"customer_visible":true,"customer_editable":"never","label_i18n":{"en":"Resolution summary"},"sort_key":"a3"},
   {"field":"builtin:resolution_notes","is_visible":true,"required_mode":"on_transition","required_status_categories":["completed"]},
   {"field":"builtin:resolution","is_visible":true,"customer_visible":true,"customer_editable":"never","group_key":"classification","sort_key":"b0"},
   {"field":"builtin:status","is_visible":true,"required_mode":"always","customer_visible":true,"group_key":"people","sort_key":"c0"},
   {"field":"builtin:priority","is_visible":true,"required_mode":"on_create","customer_visible":true,"customer_editable":"until_triaged","default_kind":"static","default_value":3,"group_key":"people","sort_key":"c1"},
   {"field":"builtin:assignees","is_visible":true,"customer_visible":true,"customer_editable":"never","group_key":"people","sort_key":"c2"},
   {"field":"builtin:reporter","is_visible":true,"customer_visible":true,"customer_editable":"never","default_kind":"current_user","group_key":"people","sort_key":"c3"},
   {"field":"builtin:labels","is_visible":true,"customer_visible":false,"group_key":"classification","sort_key":"b1"},
   {"field":"builtin:components","is_visible":true,"customer_visible":false,"group_key":"classification","sort_key":"b2"},
   {"field":"builtin:issue_type","is_visible":true,"required_mode":"always","customer_visible":true,"customer_editable":"until_triaged","group_key":"classification","sort_key":"b3"},
   {"field":"builtin:project","is_visible":false},{"field":"builtin:milestone","is_visible":false},{"field":"builtin:cycle","is_visible":false},
   {"field":"builtin:parent","is_visible":true,"customer_visible":false,"group_key":"planning","sort_key":"d3"},
   {"field":"builtin:estimate","is_visible":false},{"field":"builtin:original_estimate","is_visible":false},
   {"field":"builtin:remaining_estimate","is_visible":false},{"field":"builtin:time_spent","is_visible":false},
   {"field":"builtin:due_date","is_visible":false},{"field":"builtin:start_date","is_visible":false},
   {"field":"builtin:affects_versions","is_visible":false},{"field":"builtin:fix_versions","is_visible":false},
   {"field":"custom:environment","is_visible":true,"required_mode":"never","customer_visible":true,"customer_editable":"until_triaged","group_key":"versions_env","sort_key":"f2"},
   {"field":"custom:environment","issue_type":"incident","is_visible":true,"required_mode":"on_create"},
   {"field":"custom:affected_product","is_visible":true,"customer_visible":true,"customer_editable":"until_triaged","group_key":"custom","sort_key":"g0"},
   {"field":"builtin:attachments","is_visible":true,"customer_visible":true,"customer_editable":"always"},
   {"field":"builtin:checklist","is_visible":true,"customer_visible":false},
   {"field":"builtin:customer","is_visible":true,"required_mode":"on_create","customer_visible":false,"group_key":"customer","sort_key":"h0"},
   {"field":"builtin:visible_to_customer","is_visible":true,"default_kind":"static","default_value":true,"group_key":"customer","sort_key":"h1"},
   {"field":"builtin:sla","is_visible":true,"customer_visible":false,"group_key":"customer","sort_key":"h2"}
  ],
  "roles": {"enable_templates":["owner","admin","support_agent","project_manager","developer","customer_admin","customer_user","guest"], "transition_acl":"default_allow"},
  "terminology": [
   {"term":"issue","language":"en","singular":"Ticket","plural":"Tickets"},{"term":"sub_issue","language":"en","singular":"Sub-task","plural":"Sub-tasks"},
   {"term":"team","language":"en","singular":"Queue","plural":"Queues"},{"term":"project","language":"en","singular":"Project","plural":"Projects"},
   {"term":"milestone","language":"en","singular":"Milestone","plural":"Milestones"},{"term":"cycle","language":"en","singular":"Cycle","plural":"Cycles"},
   {"term":"customer","language":"en","singular":"Customer","plural":"Customers"},{"term":"label","language":"en","singular":"Tag","plural":"Tags"},
   {"term":"component","language":"en","singular":"Product area","plural":"Product areas"},{"term":"version","language":"en","singular":"Version","plural":"Versions"},
   {"term":"workspace","language":"en","singular":"Workspace","plural":"Workspaces"},{"term":"status","language":"en","singular":"Status","plural":"Statuses"},
   {"term":"priority","language":"en","singular":"Priority","plural":"Priorities"},{"term":"resolution","language":"en","singular":"Resolution","plural":"Resolutions"}
  ],
  "notifications": [
   {"event":"issue.assigned","channel":"inbox","enabled":true},{"event":"issue.assigned","channel":"email","enabled":true},
   {"event":"mention.created","channel":"inbox","enabled":true},{"event":"mention.created","channel":"email","enabled":true},
   {"event":"comment.created","channel":"inbox","enabled":true},{"event":"comment.created","channel":"email","enabled":true},
   {"event":"issue.status_changed","channel":"inbox","enabled":true},{"event":"sla.high_risk","channel":"inbox","enabled":true,"locked":true},
   {"event":"sla.breached","channel":"inbox","enabled":true,"locked":true},{"event":"sla.breached","channel":"email","enabled":true}
  ],
  "templates": [
   {"key":"customer_request","type_key":"request","name_i18n":{"en":"Customer request"},"payload":{"description_md":"**What do you need?**\n\n**Impact**\n\n**Contact details**\n","defaults":{"priority":3}}},
   {"key":"incident_report","type_key":"incident","name_i18n":{"en":"Incident report"},"payload":{"description_md":"## Impact\n\n## Started at\n\n## Steps to reproduce\n\n## Workaround\n","defaults":{"priority":2}}}
  ],
  "rules": [
   {"preset":"sla.start_on_create","key":"sla_start","enabled":true,"params":{}},
   {"preset":"issue.customer_reply_reopen","key":"reopen_on_customer_reply","enabled":true,"params":{"from_statuses":["waiting_on_customer","resolved"],"to_status":"open"}},
   {"preset":"issue.auto_close_resolved","key":"auto_close_resolved","enabled":false,"params":{"after_days":7,"to_status":"closed"}}
  ],
  "sla": [{"preset":"default_support_policy","pause_rules":[{"status":"waiting_on_customer","applies_to":"resolution","reason_key":"waiting_on_customer"}],"params":{"targets":{"urgent":{"first_response_s":3600,"resolution_s":14400},"high":{"first_response_s":14400,"resolution_s":86400},"medium":{"first_response_s":28800,"resolution_s":259200},"low":{"first_response_s":86400,"resolution_s":604800}},"escalations":[75,100],"calendar":"workspace_business_hours"}}],
  "dashboards": [{"preset":"support_overview"}],
  "settings": [
   {"scope":"workspace","key":"workflow.duplicate_behavior","value":"move_and_link"},
   {"scope":"workspace","key":"service_desk.show_assignee_to_customers","value":"team"},
   {"scope":"workspace","key":"customers.visibility_mode","value":"org"},
   {"scope":"workspace","key":"customers.show_labels","value":false},{"scope":"workspace","key":"customers.show_components","value":false},{"scope":"workspace","key":"customers.show_sla_due","value":false},
   {"scope":"workspace","key":"customers.show_priority","value":true},{"scope":"workspace","key":"customers.show_issue_type","value":true},
   {"scope":"workspace","key":"security.admins_see_all","value":true},{"scope":"workspace","key":"security.show_hidden_counts","value":false},
   {"scope":"workspace","key":"retention.email_raw_days","value":180},{"scope":"workspace","key":"retention.notification_days","value":60},{"scope":"workspace","key":"rules.max_delay_days","value":30},
   {"scope":"workspace","key":"csat.enabled","value":false},
   {"scope":"workspace","key":"comments.allow_threads","value":true},
   {"scope":"workspace","key":"files.max_upload_bytes","value":10485760}
  ],
  "team_template": {
   "default_workflow":"support",
   "issue_types":[{"type":"request","workflow":"support","enabled":true},{"type":"incident","workflow":"support","enabled":true},{"type":"question","workflow":"support","enabled":true},{"type":"task","workflow":"support","enabled":true}],
   "settings":[{"key":"workflow.transition_mode","value":"free"},{"key":"triage.enabled","value":true},{"key":"cycles.enabled","value":false},{"key":"estimates.scale","value":"none"},{"key":"service_desk.enabled","value":true},{"key":"csat.enabled","value":false}]
  }
 }
}
```
Notes: "New" is the triage-category landing status (inbound email/portal tickets are created in the workflow's `is_default` status, which is **Open**; the email channel (05) may set `New` explicitly when team triage is on). "Waiting on customer" pauses the SLA clock through a `sla_pause_rules` row (`kind='status'`, `applies_to='resolution'`, `reason_key='waiting_on_customer'`) created by the `sla` part of this package by reference to 05 (R3); it is not a status column. CSAT stays off (R1.5).

### 7.3 Blueprint `blank`
```json
{
 "key": "blank", "version": 1, "parts": ["issue_types","workflows","fields","roles","terminology","notifications","team_template"],
 "content": {
  "issue_types": [
   {"key":"issue","name_i18n":{"en":"Issue"},"plural_name_i18n":{"en":"Issues"},"level":1,"icon":"circle-dot","color":"#5E6AD2","is_default_for_create":true,"sort":10},
   {"key":"sub_issue","name_i18n":{"en":"Sub-issue"},"plural_name_i18n":{"en":"Sub-issues"},"level":0,"icon":"corner-down-right","color":"#95A2B3","sort":20}
  ],
  "issue_type_rules": [{"parent":"issue","child":"sub_issue"}],
  "workflows": [{
   "key":"basic","name_i18n":{"en":"Basic"},
   "statuses":[
    {"key":"todo","name_i18n":{"en":"Todo"},"category":"unstarted","color":"#E2E2E2","is_default":true},
    {"key":"in_progress","name_i18n":{"en":"In Progress"},"category":"started","color":"#F2C94C"},
    {"key":"done","name_i18n":{"en":"Done"},"category":"completed","color":"#5E6AD2"},
    {"key":"canceled","name_i18n":{"en":"Canceled"},"category":"canceled","color":"#8A8F98"},
    {"key":"duplicate","name_i18n":{"en":"Duplicate"},"category":"canceled","color":"#8A8F98","is_duplicate_target":true}
   ]
  }],
  "custom_fields": [],
  "field_configs": [
   {"field":"builtin:title","is_visible":true,"required_mode":"always","customer_visible":false,"sort_key":"a0"},
   {"field":"builtin:description","is_visible":true,"required_mode":"never","sort_key":"a1"},
   {"field":"builtin:acceptance_criteria","is_visible":false},{"field":"builtin:resolution_notes","is_visible":false},{"field":"builtin:resolution","is_visible":false},
   {"field":"builtin:status","is_visible":true,"required_mode":"always","group_key":"people","sort_key":"c0"},
   {"field":"builtin:priority","is_visible":true,"group_key":"people","sort_key":"c1"},
   {"field":"builtin:assignees","is_visible":true,"group_key":"people","sort_key":"c2"},
   {"field":"builtin:reporter","is_visible":true,"group_key":"people","sort_key":"c3"},
   {"field":"builtin:labels","is_visible":true,"group_key":"classification","sort_key":"b1"},
   {"field":"builtin:components","is_visible":false},{"field":"builtin:issue_type","is_visible":false},
   {"field":"builtin:project","is_visible":false},{"field":"builtin:milestone","is_visible":false},{"field":"builtin:cycle","is_visible":false},
   {"field":"builtin:parent","is_visible":true,"group_key":"planning","sort_key":"d3"},
   {"field":"builtin:estimate","is_visible":false},{"field":"builtin:original_estimate","is_visible":false},{"field":"builtin:remaining_estimate","is_visible":false},
   {"field":"builtin:time_spent","is_visible":false},{"field":"builtin:due_date","is_visible":false},{"field":"builtin:start_date","is_visible":false},
   {"field":"builtin:affects_versions","is_visible":false},{"field":"builtin:fix_versions","is_visible":false},
   {"field":"builtin:attachments","is_visible":true},{"field":"builtin:checklist","is_visible":true},
   {"field":"builtin:customer","is_visible":false},{"field":"builtin:visible_to_customer","is_visible":false},{"field":"builtin:sla","is_visible":false}
  ],
  "roles": {"enable_templates":["owner","admin","developer","guest"], "transition_acl":"default_allow"},
  "terminology": [
   {"term":"issue","language":"en","singular":"Issue","plural":"Issues"},{"term":"sub_issue","language":"en","singular":"Sub-issue","plural":"Sub-issues"},
   {"term":"team","language":"en","singular":"Team","plural":"Teams"},{"term":"project","language":"en","singular":"Project","plural":"Projects"},
   {"term":"milestone","language":"en","singular":"Milestone","plural":"Milestones"},{"term":"cycle","language":"en","singular":"Cycle","plural":"Cycles"},
   {"term":"customer","language":"en","singular":"Customer","plural":"Customers"},{"term":"label","language":"en","singular":"Label","plural":"Labels"},
   {"term":"component","language":"en","singular":"Component","plural":"Components"},{"term":"version","language":"en","singular":"Version","plural":"Versions"},
   {"term":"workspace","language":"en","singular":"Workspace","plural":"Workspaces"},{"term":"status","language":"en","singular":"Status","plural":"Statuses"},
   {"term":"priority","language":"en","singular":"Priority","plural":"Priorities"},{"term":"resolution","language":"en","singular":"Resolution","plural":"Resolutions"}
  ],
  "notifications": [
   {"event":"issue.assigned","channel":"inbox","enabled":true},{"event":"mention.created","channel":"inbox","enabled":true},
   {"event":"comment.created","channel":"inbox","enabled":true}
  ],
  "team_template": {
   "default_workflow":"basic",
   "issue_types":[{"type":"issue","workflow":"basic","enabled":true},{"type":"sub_issue","workflow":"basic","enabled":true}],
   "settings":[{"key":"workflow.transition_mode","value":"free"},{"key":"triage.enabled","value":false},{"key":"cycles.enabled","value":false},{"key":"service_desk.enabled","value":false}]
  }
 }
}
```
Blank has no templates, rules, SLA, dashboards or custom fields; it is the minimum that satisfies validation (default status, completed, canceled, duplicate target, one default issue type).

### 7.4 Other example rows
`settings` rows: `(ws, 'team', <DQ id>, 'csat.enabled', true, false)`; `(ws, 'workspace', ws, 'shell.layout', {...locked:["inbox"]}, is_locked=true)`.
`team_issue_types` rows (Software team DQ): `(ws, DQ, epic, workflow software, enabled true, position 10, NULL, NULL)`, `(ws, DQ, issue, software, true, 20, <feature template>, NULL)`, `(ws, DQ, bug, software, true, 30, <bug_report template>, NULL)`, `(ws, DQ, sub_issue, software, true, 40, NULL, NULL)`; Support team: `(ws, SUP, request, support, true, 10, <customer_request>, <default_support_policy id>)`.
`sla_pause_rules` (05, written by the Support blueprint): `(policy_version=<default_support_policy v1>, kind='status', status_id=<Waiting on customer>, applies_to='resolution', reason_key='waiting_on_customer')`.
`workflow_transition_acl`: transition `in_review -> done` `access_mode='restricted'` + `(role, <Developer lead role id>, allow)` = only dev leads close reviewed work; `(role, <Support agent role>, deny)`.
`status_visibility`: `(team DQ, status 'canceled', subject_type='role', role=<Support agent>)` hides Canceled from support agents.
`config_epochs` after a fields publish: `fields_epoch 7 -> 8`, `effective_field_configs.fields_epoch` rows rewritten to 8.

---
## 8. Events summary (names from `catalogs/events.md`; additions in `catalogs/addenda/03-events.md`)
Catalogue events used (3.5, 3.6, 3.22, 3.24 of the catalogue): `workflow.created|updated`, `status.created|updated|reordered|deleted|visibility_changed`, `gate.created|updated|deleted` (emitted here at publish) and `gate.failed|bypassed` (emitted by 06), `field.created|updated|archived|restored|type_converted|backfill_completed`, `field_config.updated`, `issue_type.team_enabled|team_disabled`, `config_version.published|restored`, `config_draft.discarded`, `setting.updated`, `terminology.updated`, `branding.updated`, `workspace_domain.verified`, `regional.updated`, `blueprint.created|exported|imported|applied|update_available`, `user_prefs.updated`.
Added by this domain (addenda 03, 17 events): `workflow.archived`, `workflow.restored`, `status_deletion.planned`, `status_deletion.failed`, `issue_type.team_updated`, `field.indexed`, `field.change_failed`, `team_role_default.updated`, `project_role_default.updated`, `workspace_domain.added`, `workspace_domain.activated`, `workspace_domain.removed`, `blueprint.archived`, `blueprint.apply_failed`, `setting.locked`, `setting.unlocked`, `ui_string.overridden`.
Events dropped from the first draft (no longer emitted): `workflow.published` (= `config_version.published`), `workflow_transition.*` (part of the publish diff), `status_deletion.started|completed` (= `status.deleted`), `field_option.*` (= `field.updated`), `field_config.reset|recomputed`, `field_change_job.*` (= `field.type_converted`, `field.backfill_completed`, `field.change_failed`), `workspace_regional.updated` and `workspace_language.*` (= `regional.updated`), `setting.changed|reset` (= `setting.updated`), `config_draft.created|updated` (drafts emit nothing), `config.published|restored` (= `config_version.*`), `blueprint.version_created`, `domain.*` (= `workspace_domain.*`).
Visibility: all `internal`; webhook delivery of these requires `webhook.internal.enable`. Idempotency key = `<entity>.<verb>:<id>:<version>` (catalogue IK `V`/`N`).

## 9. Permission atoms involved (names from `catalogs/permissions.md`; addenda in `catalogs/addenda/03-permissions.md`)
`workflow.read`, `workflow.edit`, `workflow.publish`, `workflow.transitions.edit`, `workflow.status.delete`, `workflow.status.visibility.manage`, `workflow.transition.<from>.<to>` (dynamic), `gate.read`, `gate.manage`, `gate.override`, `issue_type.enable`, `field.config.read`, `field.config.edit`, `field.config.publish`, `field.definition.read`, `field.definition.manage`, `field.convert`, `field.backfill`, `field.usage.read`, `role_field.manage`, `role_field.defaults.manage`, `field.<key>.view`, `field.<key>.edit` (dynamic), `config.version.read`, `config.version.restore`, `blueprint.read`, `blueprint.apply`, `blueprint.manage`, `blueprint.export`, `blueprint.import`, `workspace.settings.edit`, `workspace.terminology.manage`, `workspace.branding.manage`, `workspace.domain.manage`, `workspace.regional.manage`, `team.settings.read`, `team.settings.workflow.edit`, `team.settings.cycles.edit`, `team.settings.triage.edit`, `team.settings.estimates.edit`, `team.settings.servicedesk.edit`, `team.settings.defaults.edit`, `team.settings.collaboration.edit`, `instance.settings.manage`, `import.bypass_gates` (06), `webhook.internal.enable` (06). New in addenda: `workspace.settings.lock` (1 atom).
Renames from the first draft: `workflow.view`->`workflow.read`; `workflow.manage`->`workflow.edit` / `workflow.transitions.edit` / `gate.manage` by object; `status.visibility.manage`->`workflow.status.visibility.manage`; `field.manage`->`field.definition.manage`; `field.config.manage`->`field.config.edit`; `field.publish`->`field.config.publish`; `config.draft.edit` removed (domain edit atoms apply); `config.restore`->`config.version.restore`; `team.role_defaults.manage` / `project.role_defaults.manage`->`role_field.defaults.manage`; `terminology.manage`->`workspace.terminology.manage`; `branding.manage`->`workspace.branding.manage`; `domain.manage`->`workspace.domain.manage`; `regional.manage`->`workspace.regional.manage`; `setting.workspace.edit`->`workspace.settings.edit`; `setting.team.edit`->`team.settings.<area>.edit`; `setting.lock`->`workspace.settings.lock`; `team.settings.workflow`->`team.settings.workflow.edit`; `admin.user_prefs.reset_layout`->`workspace.settings.edit`; `instance.ui_strings.manage`->`instance.settings.manage`.
Plan entitlement keys (catalogue 1.7): `workflow_custom`, `gates`, `custom_fields`, `draft_publish`, `blueprint_custom`, `blueprint_share`, `terminology`, `custom_branding`, `custom_domain`, `integrations_git` (for `pr_merged`), `issue_types_custom`. First-draft names `feature.config_drafts`, `feature.blueprints_share`, `feature.terminology`, `feature.custom_domain`, `feature.email_branding` are replaced by these.

## 10. Requests to other domains
| To | Table.column / change | Type | Reason |
|---|---|---|---|
| 01 | `teams.default_workflow_id` already exists (01 3.12); **03's migration adds the composite FK `(workspace_id, default_workflow_id) -> workflows(workspace_id, id)`** | FK | avoids ordering cycle |
| 01 | confirm `teams.settings` / `workspaces.settings` jsonb are dropped (R4) and that 3.12.1 has **no** `inherit_flags` column: sub-team inheritance toggles are registry keys `team.inherit.*` (3.29.1; D-wfc-6 aligned with 01) | | R4 |
| 01 | offboarding hooks: on team/role/member removal call `settings.DeleteScope(scope_type, scope_id)`; delete `team_role_defaults`/`project_role_defaults` rows of removed members | function | polymorphic scope cleanup |
| 01 | `config.Init(workspace_id)` at workspace creation: creates `config_epochs`, `workspace_regional`, `workspace_languages`, applies chosen blueprint, calls 05 calendar seeding | function | bootstrap |
| 01 | roles snapshot/apply API for `config_drafts.domain='roles'`; bump `roles_epoch`; authz reads `workflow_transition_acl` for the dynamic atom | | draft/publish for roles |
| 01 | `roles(workspace_id,id)`, `groups(workspace_id,id)` uniques (confirmed present) for `workflow_transition_acl`, `status_visibility`; `editable_by` ids in `field_configs` are validated by service (jsonb, no FK) | | |
| 02 | `issues.status_id` composite FK -> `statuses(workspace_id,id)`; trigger `issues_status_guard` reads `team_issue_types(team_id, issue_type_id)` and `statuses.workflow_id/category`; **remove 02 3.4 `team_issue_types`** (R2, 02 keeps no definition); `issue_types` no longer carries composer default flag (first enabled `position` row is default) | | R2 |
| 02 | job `issues.recompute_status_category` (02) enqueued by 03 on status category change | job | denormalisation |
| 02 | `issues.custom` GIN + expression-index job for `custom_field_defs.is_indexed` | | hot fields |
| 02 | `issue_templates(workspace_id,id)` target of `default_template_id`; template payload of 5.1.1 | | blueprints |
| 02 | S1 apply hook: `SecurityLevels.ApplyBlueprint(ws, levels[], default_rules[])` (creates levels with role/dynamic members, default rules; idempotent by `key`); blueprint seeds are empty by default (P03.6) | function | blueprint `security_levels` part |
| 02 | `issue_events` keep status ids forever; `via=status_deletion_plan` | | history |
| 04 | `projects(workspace_id,id)` (confirmed) for `project_role_defaults`; presets `support_overview` and the 04 section 16 embeds | | blueprints |
| 05 | `sla_policies(workspace_id,id)` (confirmed) target of `team_issue_types.sla_policy_id`; pause rules API (`GET/POST/DELETE /v1/sla/pause-rules`) used by the workflow editor toggle; calendar seeding function and `GET/PUT /v1/calendars/default` for the regional editor; preset `default_support_policy` | | R3, R10 |
| 06 | `gate_types`: add `comment_required` to the seed (06 3.11 seeds only `required_fields`, `role_in`, `pr_merged`); `gate_types.key` must be unique/PK (it is) | | gate FK |
| 06 | `jobs` kinds from section 14; `AutomationSeeder.Apply(ws, blueprint_key)`; `notification_prefs` seeding from blueprint `notifications`; entitlements/retention keys from section 14; audit log for config changes; outbox topic `workspace.config_changed` | | integration |
| 06 | `webhooks.resource_types` must exclude config events unless `include_internal` / `webhook.internal.enable` | | visibility |

## 11. DECISIONS-NEEDED
| ID | Question | Options | Recommended default (already in schema) | Impact if wrong |
|---|---|---|---|---|
| D-wfc-1 | Draft concurrency: one shared open draft per (domain, subject) or one per user? | shared draft with optimistic `version` / per-user drafts with merge on publish | **Shared draft**; unique partial index per subject; editors see "draft by X" banner | Per-user needs three-way merge and a drafts-by-user index; migration moderate |
| D-wfc-2 | `user_prefs` scope: per workspace or global per user? | per (workspace,user) / global row + per-workspace overrides | **Per workspace** (RLS stays simple; embedded host usually has one workspace) | Users in several workspaces set language/theme repeatedly; add global `user_prefs_global` later |
| D-wfc-3 | **RESOLVED (Nov 17 interview)**: unsigned imports allowed with explicit confirmation and "unverified" badge; instance setting `blueprints.require_signature` can force signatures. Original question: Blueprint signature policy for imports | require valid signature / allow unsigned with admin confirmation / per-instance flag | **Allow unsigned with explicit confirmation and "unverified" badge**; setting `blueprints.require_signature` (default false) | Stricter policy blocks partner sharing; looser risks malicious configs (mitigated: config only, previewed, registries validated) |
| D-wfc-4 | **RESOLVED (Nov 17 interview)**: any replacement status in the same workflow; a different category requires `confirm_category_change` (already the default; no schema change). Original question: Status deletion replacement: same category only, or any status? | same category only / any live status in workflow with confirmation | **Any live status in the same workflow; different category requires `confirm_category_change`** (per issue type override allowed) | Category change distorts `completed_at` reports; stricter rule is easy to add |
| D-wfc-5 | Field type-change rollback window | 7 / 14 / 30 days | **14 days** (`field_change_backups` retained until then) | Storage vs undo time; trivial to change |
| D-wfc-6 | Sub-team inheritance: how are the toggles stored? (**aligned with 01 on Nov 17**: 01 3.12.1 and its migration have no `teams.inherit_flags`; R4 forbids settings jsonb on teams; F03 D-F03-1) | per-group settings keys / a jsonb column on `teams` | **Registry keys `team.inherit.workflow\|cycles\|labels\|templates\|sla\|access`** (bool, default true, scope `team`, `lockable=false`, no `inherit_group`); `setting_defs.inherit_group` names the toggle; no column | If 01 later adds a column, add a one-way sync and change `teamInherits()` in the resolver; API shape unchanged |
| D-wfc-7 | Do `role` scopes participate in the settings chain for all keys? | all keys / only keys declaring `role` | **Only keys declaring `role` in `scopes`** (`shell.layout`, `home.layout`, `home.default_target`) | Full role override raises resolution cost and admin complexity |
| D-wfc-8 | Custom field groups in forms/sidebar | fixed list (7 groups) / admin-defined groups with i18n names | **Fixed list**; custom fields use `custom` or any fixed group | Admin-defined groups need a `field_groups` table and one more layer attribute |
| D-wfc-9 | Instance default branding storage | DB row `scope='instance'` seeded from instance config / config file only | **DB row (workspace_id NULL) seeded and updated from instance config at deploy** | File-only makes inheritance resolution need two code paths; cache invalidation via deploy |
| D-wfc-10 | **RESOLVED (Nov 17 interview)**: role fields `developer`, `dev_lead`, `product_lead` are **visible by default** in the Software blueprint (Support blueprint keeps them hidden). Original question: Role fields in Software blueprint | seeded hidden / not seeded / seeded visible | ~~Seeded hidden~~ superseded; seeded visible | Admins must find them; visible by default would clutter the sidebar for teams that do not want them |
| D-wfc-11 | Composer default issue type now that R2 has no `is_default` column on `team_issue_types` | first enabled `position` row / add a column / user's last-used only | **First enabled row by `position`** (client still prefers the user's last used type) | Teams wanting a default that is not first reorder types; a column can be added later without breakage |
| D-wfc-12 | Settings key naming collision between 03's first draft (`customer.*`) and 05 (`customers.*`, `service_desk.*`) | 05 names / 03 names | **05's names** (table 3.29.1); first-draft keys dropped | Trivial now, a data migration after launch |
| D-wfc-13 | **RESOLVED (owner, Nov 17): project scope for settings and instance-only writers.** Question: how do `service_desk.email.sender_name_mode` (team or project) and `customers.invite_any_domain` (instance superadmin only) fit the registry? | (a) add scope `project` and a `writer` column to `setting_defs`; (b) separate tables | **(a)** | (b) splits the single store (R4) |
| D-wfc-14 | **RESOLVED (Nov 17): infra switches are not settings.** `failover` (`manual|auto`), `primaryRegion`, secondary regions and the `reportsRenderer` build switch are CDK context / `instance_config` (06), never tenant registry rows | | | |

## 12. Migration plan (module folder `db/migrations/wfc/`, expand/contract)
1. `0001_languages_settings_registry`: `languages`, `setting_defs`, `config_epochs`, shared helper functions (`config.bump`, tenant RLS template, `sort_key` collation check), seed languages and the registry of 3.29.1.
2. `0002_workflows_statuses`: `workflows`, `statuses` (no `pauses_sla`; partial uniques, triggers), then the FK `teams.default_workflow_id -> workflows` (column exists in 01; expand).
3. `0003_transitions_acl_gates`: `workflow_transitions`, `workflow_transition_acl`, `workflow_gates` (FK to 06 `gate_types(key)`; ordered after 06 `gate_types`), trigger `check_transition_workflow`.
4. `0004_team_issue_types_visibility`: `team_issue_types` (after 01 `teams`, 02 `issue_types`, `issue_templates`; the 05 `sla_policies` FK is added in a later contract migration if 05 ships later), `status_visibility`, `status_deletion_plans`.
5. `0005_custom_fields`: `custom_field_defs`, `custom_field_options`, `field_configs`, `effective_field_configs`.
6. `0006_field_lifecycle`: `field_change_jobs`, `field_change_backups`, `field_requirement_exemptions`, `config_references`.
7. `0007_role_defaults`: `team_role_defaults`, `project_role_defaults` (after 04 `projects`).
8. `0008_terminology_regional`: `terminology`, `workspace_regional` (no business hours), `workspace_languages`, `custom_domains`, `branding` (+ instance row seed).
9. `0009_settings`: `settings` + scope-validation triggers + first registry sync; data migration moving any registry keys left in 01's `teams.settings`/`workspaces.settings` into rows (expand); 01's later contract migration drops those columns (R4).
10. `0010_drafts_versions`: `config_drafts` (domains per R23), `config_versions` (+ unique partial for open drafts, `unique(workspace_id,id)`).
11. `0011_blueprints`: `blueprint_trusted_keys`, `blueprints`, `blueprint_versions`, `workspace_blueprint_applications`; seed built-in blueprints and the product signing key.
12. `0012_prefs_ui_strings`: `user_prefs`, `ui_string_overrides` (restricted grants).
13. `0013_rls_and_grants`: enable/force RLS on all tables, instance-row policies, revoke DELETE on `statuses`, grant instance-admin role writes to `ui_string_overrides`/`blueprints(instance)`/`branding(instance)`.
14. `0014_indexes_late`: indexes needing populated data (GIN on `field_configs.required_status_ids`), `resolve_custom_domain()` SECURITY DEFINER function.
15. `0015_f03_registry_keys`: registry rows of F03 section 8.5 and the F-doc keys of 3.29.1 (idempotent upsert; same content the boot sync produces). `0016_builtin_blueprints`: loads built-in blueprints (`workspace_id NULL`) with checksum and product signature from the files of section 7.

## 13. Resolved requests
Requests addressed to 03 from files 01, 02, 04, 05, 06 (read from their "Requests to other domains" sections), and the rulings applied.
| From | Request | Decision | Where implemented |
|---|---|---|---|
| R2 | `team_issue_types` owned by 03 with columns workspace_id, team_id, issue_type_id, workflow_id, enabled, position, default_template_id, sla_policy_id | accepted | 3.6 (PK `(team_id, issue_type_id)`; 02's `is_default` dropped, D-wfc-11) |
| R3 | drop `statuses.pauses_sla`; pause via 05 `sla_pause_rules`; editor toggle writes through 05; blueprint seeds create pause rules | accepted | 3.2, 5.1.1 (`sla.pause_rules`), 5.4, 7.2, 7.4 |
| R4 | `settings` is the only store; consolidated registry; `teams.default_workflow_id` FK | accepted | 3.29.1, 3.30, migration 2 and 9 |
| R10 | drop `workspace_regional.business_hours` | accepted | 3.26 |
| R15 | keep `workflow_gates`, 06 keeps `gate_types` | accepted | 3.5, `gate_type` FK |
| R23 | `config_drafts.domain` in `workflow, fields, roles, rules, blueprint` | accepted (renamed `blueprint_apply`->`blueprint`) | 3.32 |
| R24 | `statuses.customer_label` | accepted (jsonb `{lang:text}`) | 3.2 |
| 01 | `teams.default_workflow_id` FK added by 03 migration | accepted (column already in 01) | migration 2 |
| 01 | `roles` entity supported for draft/publish; team settings stored as `settings` rows | accepted | 3.32, 3.29.1 |
| 01 | `status_visibility`, `field_configs.editable_by` reference groups/roles | accepted for `status_visibility` and `workflow_transition_acl` (composite FKs); modified for `editable_by` (jsonb ids, service-validated, indexed via `config_references`) | 3.4, 3.7, 3.11 |
| 02 | `statuses`: `unique(workspace_id,id)`, `workflow_id`, `category`, `system_key` (`duplicate`,`reopen_target`) | accepted | 3.2 (`is_duplicate_target` now generated from `system_key`) |
| 02 | `statuses.pauses_sla` | **rejected** (R3) | n/a |
| 02 | enqueue `issues.recompute_status_category` on category change | accepted | 3.2 |
| 02 | `workflows` unique; confirm `team_issue_types` single owner of binding; `teams.default_workflow_id` exists | accepted (03 owns the table, R2) | 3.1, 3.6 |
| 02 | `custom_field_defs.is_indexed`, `schema_version`, `is_role_field`; usage counters for index suggestion | accepted for the three columns; counters modified: `index_suggested_at` set by job from query telemetry, no counter table | 3.9 |
| 02 | settings keys `issues.*`, `files.max_upload_bytes`, `comments.settings` flags, `teams.duplicate_behavior`, `time_tracking.remaining_mode`, `customer_visibility.hide_label_id` | accepted; renamed to `workflow.duplicate_behavior`, `customers.hide_label_id`; comment flags expanded to `comments.allow_*` | 3.29.1 |
| 02 | `field_configs` keys for `checklist`, `attachments`, `worklog`, `relations`, `components`, `labels`, `custom.*` | accepted: add built-in keys `worklog`, `relations` to the 4.1 registry (V yes, R never, CV no, hide yes, group `-`); the others exist; custom fields use `custom:<key>` | 4.1 |
| 04 | confirm status categories | accepted (unchanged six values) | 3.2 |
| 04 | `user_prefs.default_home jsonb` referencing dashboard/saved view; `shell_layout` references `saved_view_pins.id` | modified: `default_home` text + `default_home_ref_id`; pins item type `saved_view_pin` | 3.34 |
| 04 | register settings keys of 04 section 4 with defaults | accepted | 3.29.1 |
| 04 | blueprints may embed project/document/dashboard templates and system views | accepted: new parts, `content` keys | 5.1.1 |
| 04 | `workspace_regional` expose `timezone` for rollup day boundaries | accepted (column exists; also `regional.timezone` team key) | 3.26 |
| 05 | R-4 `field_configs.customer_visible/editable`, `status_visibility`, `statuses.customer_label`, `comment_settings.allow_canned`, drop `pauses_sla` | accepted; `allow_canned` is key `comments.allow_canned` | 3.2, 3.11, 3.29.1 |
| 05 | R-5 `workspace_regional.business_hours` not a second source of truth; seed two calendars at creation | accepted | 3.26, `config.Init` |
| 05 | R-6 settings keys (`customers.*`, `service_desk.*`, `csat.*`, `customer_merge.undo_days`, `retention.email_raw_days` (was `email.raw_retention_days`), `estimates.customer_visible_worklogs`) | accepted with 05's names (D-wfc-12); `service_desk.show_assignee_to_customers` enum `names,team,hidden` | 3.29.1 |
| 05 | pause rules reference `statuses`; status deletion refused while a current pause rule references it | accepted | 3.2, 3.8 |
| 06 | `config_drafts`/`config_versions` entity `rule` (id = `rules.id`); `config_versions(workspace_id,id)` unique | accepted | 3.32, 3.33 |
| 06 | gate definitions table with `type`, `params`, message i18n; FK-by-value to `gate_types.key` | modified: table `workflow_gates` keeps column names `gate_type`/`config`/`message_i18n` (R15); FK-by-value to `gate_types(key)` added | 3.5 |
| 06 | `statuses`, `workflows` unique `(workspace_id,id)` | accepted | 3.1, 3.2 |
| 06 | blueprint apply calls `AutomationSeeder.Apply(ws, blueprint_key)` | accepted | 5.1, 10 |
| 06 | settings keys `rules.default_max_chain_depth`, `rules.max_delay_days`, `notifications.default_group_by_issue` | accepted | 3.29.1 |
| 06 | `user_prefs` timezone/language available for digests | accepted (columns exist) | 3.34 |
| patch P03 (Nov 17) | 1 role fields visible in Software blueprint | applied (7.1, D-wfc-10 resolved) | 7.1 |
| patch P03 / P05.5 | 2 customer-visible defaults and `customers.show_labels|components|sla_due|priority|issue_type` | applied: 4.1 defaults (assignee CV yes, SLA CV no), keys in 3.29.1, blueprint seeds; Support blueprint `builtin:sla` customer_visible false | 4.1, 3.29.1, 7.2 |
| patch P03 / P01.4, P05.2, P06 | 3 `rules.leads_can_manage`, `security.admins_see_all`, `security.show_hidden_counts`, `retention.email_raw_days` (180), `retention.notification_days` (60), `rules.max_delay_days` (30), `customers.currency`, `customers.fx_rates`, `billing.seat_policy` mirror | applied (registry rows; `email.raw_retention_days` renamed; `service_desk.show_sla_to_customers` deprecated alias) | 3.29.1 |
| patch P03 / D-wfc-4 | 4 status deletion replacement | confirmed, no change | 3.8 |
| patch P03 / D-wfc-3 | 5 unsigned blueprint imports | confirmed; `blueprints.require_signature` (instance value forces) | 3.29.1, 5.1.1 |
| patch P03 / S1 | 6 blueprints seed `security_levels` (empty by default) and `security_default_rules` | applied: new `content` keys, 02 API at apply; no tables here | 5.1.1 |
| patch PCAT | atoms/events for 03 | no new atoms or events needed (S1 atoms/events owned by 02; `setting.updated`, `blueprint.imported`, `workspace.settings.lock` suffice); checked and noted in addenda | `catalogs/addenda/03-*` |

## F-doc requests resolved
Requests addressed to 03 found in `features/F00..F28` and `S1` (section 3 Data/Requests and registry contributions), applied on Nov 17. Registry additions are in 3.29.1 (all keys, with type, default, scopes, lock, owner).

| F-id | Request | Decision | Where | Reason |
|---|---|---|---|---|
| F00 | `config_epochs` columns exactly as 3.31; registry JSON per module merged and upserted at boot as `draqen_system`; settings alias map | accepted | 3.31, 3.29, 3.29.1 note 6 | 3.31 already lists the eight epochs F00 `Bump` uses; per-module `registry.json` files are only the authoring split of the same table |
| F02 | reads `team.inherit.access`, `security.admins_see_all`, `rules.leads_can_manage`; `settings.DeleteScope` | accepted (exist) | 3.29.1, 10 | no schema change |
| F03 D-F03-1 | register `team.inherit.workflow|cycles|labels|templates|sla|access` (b, true, scope team, not lockable); drop `teams.inherit_flags` | accepted; D-wfc-6 changed to match 01 | 3.29, 3.29.1, 4.3, 10, D-wfc-6 | 01 3.12.1 and its migration have no column; the resolver reads the child's own row, and F03 `ReparentPreview` already assumes keys |
| F03 | team-tab keys `triage.default_assignee_id`, `triage.who_can_triage`, `triage.snooze_options_days`, `defaults.*`, `git.*` | accepted | 3.29.1 (rows from `triage.default_assignee_id`) | `defaults.assignee_id`/`priority` inherit group `templates`, `defaults.label_ids` `labels`; `git.status_map` team-only |
| F03 | built-in/instance blueprints with `workspace_id NULL`; `bootstrap.blueprint` | accepted (rows exist); `bootstrap.blueprint` is a 06 `instance_config` key | 3.20, 12 migration 16, 3.29.1 note 8 | no tenant column needed |
| F03 | job kinds `config.domain_verify_poll`, `config.team_archive_move`, `config.blueprint_update_check`, `config.versions_prune`, `config.drafts_purge`; entitlements: none new | accepted (renames of the first-draft names) | 14 | one name per job; aliases kept until 06 consolidates |
| F03 | blueprint part appliers `terminology`, `settings`, `team_template` by F03; instance flags `blueprints.apply_enabled`, `domains.verify_enabled`, `config.drafts_enabled` | accepted; flags are instance config | 5.1.1, 3.29.1 note 8 | not tenant-editable |
| F04 | `issues.create.max_sub_issue_rows` (i 1..50, 20, W,T) | accepted | 3.29.1 | default of the code constant |
| F04 | `user_prefs.remember_last_type_per_team` (bool, true) | modified: existing column `remember_last_type_team`; code default true; `auto_assign_on_create` already exists | 3.34 | no duplicate column |
| F04 | `ai.duplicate_detection` (selects vector provider, Phase 4) | accepted (b, false, W) | 3.29.1 | feature gate for later |
| F05 | `comments.allow_delete|resolve|translate|inline`, `comments.default_visibility`, `attachments.max_per_issue`, `attachments.blocked_extensions_extra`, `time_tracking.billable_default`, `time_tracking.hours_per_day`, `workflow.duplicate_add_subscribers` | accepted (10 keys) | 3.29.1 | bounds chosen by 03 where F05 gave none; `blocked_extensions_extra` is lockable and sensitive |
| F06 D-F06-2 | custom field definitions and options apply immediately, not via the `fields` draft | **accepted** (departure from the first 03 draft) | 3.9, 3.32, 5.4, 4.4, 1 #11 | definitions are inert until a `field_configs` row enables them, so staging adds only cost; `field_configs` and `backfills` stay in the draft; `defs_digest` in version snapshots keeps diffs honest |
| F06 D-F06-4 | `team_issue_types` and `status_visibility` edited immediately by their own endpoints, not in the workflow draft; rebind runs `workflow.rebind_run` with a status mapping | **accepted** | 3.1, 3.6, 3.7, 5.4, 14 | a team rollout is not a workflow-content change; rebind needs a mapping job anyway and the immediate path keeps `issue_type.team_updated` honest. Draft snapshot `workflow` v1 no longer lists these two arrays |
| F06 | `statuses` default uniqueness and `workflow_transitions` edge uniqueness `DEFERRABLE INITIALLY DEFERRED` | accepted for transitions (constraint); modified for statuses (exclusion constraint, a partial unique index cannot be deferred) | 3.2, 3.3 | one publish transaction swaps default status and replaces edges |
| F06 | index `workflow_gates (workspace_id, workflow_id, is_enabled)`; `field_configs.scope_key` not needed | accepted index; column not added | 3.5, 3.11 | `gates.max` entitlement count |
| F06 | job kinds `workflow.rebind_run`, `config.publish_continue` | accepted | 14 | queues per F06 8.9 |
| F07 | `custom_field_defs.is_filterable bool default true`, `filter_group text null` (Q9) | accepted | 3.9 | admin may hide a field from filters |
| F07 | keys `views.max_personal|max_shared|max_subscriptions_per_user`, `search.log_queries`, `query.list_timeout_ms`, `query.risky_timeout_ms`, workspace setting `view_subscriptions.paused` | accepted | 3.29.1 | `view_subscriptions.paused` is the matcher kill switch |
| F07 | `system_views` seeded by blueprint application | accepted (part exists) | 5.1.1 | no change |
| F08 R-F08-4 | keys `issues.list.default_group_by|default_layout|show_sub_issues`, `issues.board.wip_mode` | accepted | 3.29.1 | user layout default stays `user_prefs.default_issue_layout` |
| F09 | `user_prefs.default_home` CHECK extended (`home`, `my_tickets`); `default_home_ref_id` also for `team` | accepted | 3.34 | spec allows team page and Home dashboard; customers default `my_tickets` |
| F09 | `user_prefs.home_layout jsonb not null '{}'`, `my_issues_state jsonb not null '{}'`; `version` bumps on both | accepted | 3.34 | per-user Home widgets and per-tab state; size caps in the notes |
| F09 | event `user_prefs.updated.keys` adds `home_layout`, `my_issues_state`, `default_home` (and `default_home_ref_id`) | accepted | 3.34, `catalogs/addenda/03-events.md` E | F09 addendum lists three, 03 adds the ref |
| F09 | 10 setting keys `triage.responsible_user_ids|responsible_mode|restrict_to_responsible|accept_status_id|decline_requires_text|notify_requester_default|show_decline_reason|snooze_max_days`, `home.layout`, `home.default_target` | accepted; role scope for `home.*` (D-wfc-7 extended) | 3.29.1, D-wfc-7 | role defaults for Home (customer role seeds `my_tickets`); `triage.responsible_*` is distinct from F03's `triage.default_assignee_id` |
| F09 | role deletion cascades role-scoped `shell.layout`/`home.*` rows | accepted (existing `settings.DeleteScope`) | 10 | already in the offboarding hook |
| F10 | custom fields on projects (`entity_type='project'`), convert rewrites `projects.custom`; terms `project`, `milestone` | accepted (exists) | 3.9, 3.13, 3.19 | D-plan-8 already accepted; job note added |
| F11 | `cycles.default_rollover_action` (e rollover/backlog/keep, W,T, inherit `cycles`) | accepted | 3.29.1 | dialog preselect |
| F12 R-F12-7 | `docs.collab.enabled|mode|max_viewers|client_idle_s`, `docs.versions.auto_interval_min`, `docs.export.include_comments`; `embed.allowed_hosts` | accepted (7 keys) | 3.29.1 | `docs.collab.client_idle_s` stays separate from 04's `docs.collab.idle_timeout_s` (client send idle vs server room idle) |
| F13 R-6 | `auth.resolve_kb_site` returns `branding jsonb` (request to 01/03) | accepted: 03 provides `config.branding_public(ws)` | 3.24 | effective branding without email templates; 01 embeds it |
| F13 R-8 | `kb.require_review`, `kb.insert_excerpt_max_blocks`, `kb.deflection_enabled`, `kb.search_log_enabled` | accepted | 3.29.1 | W scope |
| F14 | settings used `customers.*`, `service_desk.show_assignee_to_customers`, `customer_merge.undo_days` | accepted (exist); `customers.visibility_mode`/`hide_label_id` keep W,T registry scope, F14 predicates ignore team (D-sd-17) | 3.29.1 | no change |
| F15 Q-F15-7 | no new keys; reads `customers.show_sla_due` | accepted (nothing to do) | 3.29.1 | exists |
| F16 F16-R5 | 8 keys `service_desk.queue.default_view|auto_assign|claim_next_view`, `service_desk.composer.default_visibility|followup_default_hours`, `service_desk.csat.in_ticket_prompt`, `service_desk.email.quote_reply_marker|sender_name_mode`; `service_desk.merge.undo_window_hours` reuses `issues.undo_window_hours` | accepted (8 keys) | 3.29.1 | W,T scopes |
| F17 R8 | `notify.email_grace_seconds|push_grace_seconds|group_mention_cap|storm_threshold`, `rt.sse_enabled`, `rt.poll_interval_ms`, `sync.bootstrap_days` | accepted; `sync.bootstrap_days` registered as deprecated alias of `sync.scope_days` | 3.29.1 notes 6 | same concept as F26 `sync.scope_days`; one key |
| F18 | keys `rules.default_max_chain_depth`, `rules.max_delay_days`, `rules.leads_can_manage`; `SeedBlueprintRules` AutomationSeeder hook | accepted (exist; part `rules`) | 3.29.1, 5.1.1 | no change |
| F20 / F21 | git keys come from F03 team tabs; `fields.EnsureCustomField` (immediate, entitlement `custom_fields`) | accepted | 3.29.1, 3.9 | consistent with immediate definitions |
| F22 | `security.log_probes` (b, false, W, lockable, sensitive) | accepted | 3.29.1 | non-member probe logging |
| F23 R-F23-6 | `dashboards.min_refresh_s`, `dashboards.link_min_refresh_s`, `reports.allow_external_emails`, `reports.max_recipients`, `bi.expose_user_names`, `bi.max_credentials`; `dashboards.enabled` kill switch; `user_prefs.default_home*` nulling | accepted (7 keys) | 3.29.1, 3.34 | 04 nulls `default_home_ref_id` on dashboard delete |
| F24 | reads `user_prefs.translate_mode|translate_to|show_original`, `workspace_languages`, `comments.allow_translate` | accepted (exist; key added via F05) | 3.34, 3.29.1 | no change |
| F26 R-F26-1 | `sync.scope_days`, `sync.max_issues`, `sync.offline_enabled`, `ui.telemetry_sample_rate`, `ui.session_idle_wipe_hours`; plus `sync.engine`, `sync.worker`, `ui.sw_enabled`, `ui.conflict_toasts` named in F26 text | accepted; instance scope of the telemetry key becomes an instance cap on a workspace key | 3.29.1 note 7 | registry has no instance scope |
| F26 | `PrefsValues` = `user_prefs` columns; `shell_layout.pinned` types issue, project, saved_view_pin, dashboard, document; `default_home` enum subset of F09's | accepted; F09 enum wins | 3.34 | F26 schema is a subset |
| F00 / F19 / F25 / F27 / F28 / F01 / S1 | no requests addressed to 03 (06/01 tables, instance config, entitlements) | none | - | checked |

Counts: 42 decision rows; 92 new registry keys (+1 alias) in 3.29.1 (from `team.inherit.*` to `ui.conflict_toasts`). No request rejected outright; 3 modified (`remember_last_type_per_team`, statuses deferrable default, F26 instance scope), 1 alias (`sync.bootstrap_days`).

## 14. Registry contributions (R18; 06 consolidates)
- **Entitlement keys** (catalogue names): `workflow_custom`, `issue_types_custom`, `gates`, `custom_fields` (+ limit `custom_fields.max`, 200), `draft_publish`, `blueprint_custom`, `blueprint_share`, `terminology`, `custom_branding`, `custom_domain`, `config_as_code`, `integrations_git` (for `pr_merged`), plan limits `workflows.max`, `statuses.per_workflow.max` (30).
- **Job kinds**: `fields.recompute`, `fields.convert`, `fields.backfill`, `fields.index_build`, `fields.suggest_index`, `fields.rollback_expire`, `status_deletion.run`, `config.validate_draft`, `config.drafts_purge` (was `config.purge_drafts`), `config.versions_prune` (was `config.prune_versions`), `config.domain_verify_poll` (was `domain.verify_poll`), `config.team_archive_move` (F03), `blueprint.apply` (queue `jobs-bulk`, event kind `blueprint_apply`), `config.blueprint_update_check` (was `blueprint.check_updates`), `settings.sync_registry`, `config.sweep_effective_cache`, `workflow.rebind_run` (event kind `workflow_rebind`, F06), `config.publish_continue` (F06, queue `jobs-interactive`). Old names remain accepted aliases until 06 consolidates. (02 owns `issues.recompute_status_category`.)
- **Retention keys**: `config.drafts` (30 d after publish/discard), `config.versions` (last 50 + 12 months), `config.status_deletion_plans` (2 y), `config.field_change_jobs` (1 y), `config.field_change_backups` (until rollback window ends).
- **Notification types**: `system_notice` (existing; used for job completion: status deletion, field convert/backfill, blueprint applied/update_available, domain verified). No new types.
- **Settings keys**: all keys in 3.29.1, including P03 additions: `customers.show_labels|show_components|show_sla_due|show_priority|show_issue_type`, `customers.currency`, `customers.fx_rates`, `rules.leads_can_manage`, `security.admins_see_all`, `security.show_hidden_counts`, `retention.email_raw_days`, `retention.notification_days`, `rules.max_delay_days`, `billing.seat_policy` (read-only mirror).
- **Rule/gate hooks**: gate types consumed `required_fields`, `role_in`, `pr_merged`, `comment_required`.

## 15. User reference columns (R21)
Columns holding a user id, for `reassign_user()` and GDPR/export tooling. "Rewrite" = reassign to the target; "Delete" = remove row on member removal.
| Table.column | Kind | Action on reassign / erase |
|---|---|---|
| `workflows.created_by_id` (with `created_by_type='user'`) | audit actor | rewrite |
| `custom_field_defs.created_by_id` | audit actor | rewrite |
| `status_deletion_plans.requested_by_id` | actor | rewrite |
| `field_change_jobs.requested_by_id` | actor | rewrite |
| `team_role_defaults.user_id` | subject | **delete** (member removal) / rewrite on merge |
| `project_role_defaults.user_id` | subject | **delete** / rewrite on merge |
| `field_configs.editable_by` (jsonb `role_ids`, `group_ids`) | no user ids | none |
| `workflow_transition_acl` | role/group only | none |
| `settings.scope_id` where `scope_type='user'` | polymorphic subject | **delete** on removal; rewrite on merge (skip keys already set on target) |
| `settings.locked_by_id`, `settings.updated_by_id` | audit actor | rewrite |
| `terminology.updated_by_id` | audit actor | rewrite |
| `blueprint_versions.created_by_id` | audit actor | rewrite |
| `workspace_blueprint_applications.applied_by_id` | audit actor | rewrite |
| `config_drafts.created_by_id`, `config_drafts.updated_by_id` | actor | rewrite |
| `config_versions.published_by_id` (with `published_by_type='user'`) | audit actor (polymorphic) | rewrite |
| `user_prefs.user_id` | subject (PK part) | **delete** on removal; on merge keep target's row, drop source's |
| `ui_string_overrides.created_by_id` | instance admin | rewrite |
| `branding.updated_by_id` / `custom_domains` actors | none stored (audit_log) | none |
| `user_prefs.default_home_ref_id`, `shell_layout.pinned[].id` | refs to objects, not users | none |
JSONB paths with user ids: `custom_field_defs.type_config.user.*` (role/group ids only); `field_configs.default_value` when `default_kind='static'` on a `user`/`multiuser` field (user id inside jsonb: rewrite on merge); `config_drafts.document` and `config_versions.snapshot` (snapshots are immutable history, user ids in `default_value` are left as is and resolved as deleted users).

---

## Owner-answer patches (Nov 17)
Source: `features/DECISIONS-ANSWERED.md` batches 1-5. Registry keys follow 3.29.1 format (scope chain letters: W workspace, T team, **P project (new)**, R role, U user). Migration `0017_owner_answers_registry` (idempotent upsert, same as the boot sync) carries every row below.

### P1. Registry framework changes
| Change | Detail |
|---|---|
| Scope `project` | `setting_defs.scopes` and `settings.scope_type` accept `project`. Chain (4.3): default -> instance cap -> workspace -> role -> team ancestors -> **project** (the issue's project; the project's own row only, never inherited by other projects) -> user. Trigger validates `scope_id` = project of the workspace (04 `projects`); 04 project delete/archive calls `settings.DeleteScope('project', id)` (new hook). Index `(workspace_id, scope_type, scope_id)` already covers the lookup. Only keys that declare `P` use it (initially one). |
| `setting_defs.writer` | `workspace_admin` (default) or `instance_admin`. API: `PUT /v1/settings/{key}` with an `instance_admin` key requires `instance.settings.manage` on the instance console route (`PUT /v1/instance/workspaces/{id}/settings/{key}`); workspace routes answer `403 setting_instance_only` and show the value read-only. Every write is audited at `security` level (`setting.updated`, actor instance admin). |
| `setting_defs.affects_authz` | write bumps `authz_version` (01 `trg_bump_authz_version` on `settings` rows whose key has the flag). Used by `security.ip_allowlist_applies_to_tokens` and the existing `security.admins_see_all`. |
| Instance-only configuration | keys that are not tenant-settable stay in 06 `instance_config` (note 8 of 3.29.1): `integrations.custom_chat_apps`, `auth.break_glass_enabled`, `reports.renderer_available`, `failover`/`primaryRegion` (infra, CDK context). They never appear in `setting_defs`. |

### P2. Keys added or changed
| Key | Type / values | Default | Scope chain | Lock | Writer | Reader / consumer | Source |
|---|---|---|---|---|---|---|---|
| `sla.cancelled_in_compliance` | b | false | W,T (inherit `sla`) | yes | workspace admin | 05/04: SLA compliance rollup includes tickets stopped with `stop_reason='canceled'` only when true (05 patch P2, 04 `sla_stats_daily`) | D-F15-1 |
| `service_desk.email.sender_name_mode` | e `address`,`agent_first_name` | `address` | W,T,P | no | workspace admin (team lead for T, project lead for P through `team.settings.service_desk.edit` / `project.settings.edit`) | 05 outbound mail composer: `address` = From name is the support address / team name; `agent_first_name` = `<first name> from <team name>`; Reply-To always the support address | D-F16-2 (replaces the value `agent_first_name_from_workspace`; data migration maps it to `agent_first_name` at W,T) |
| `kb.require_review` | b | false | W | no | workspace admin | 04 F13 publish gate | D-F13-3 (confirmed, no change) |
| `security.ip_allowlist_applies_to_tokens` | b | **true** | W | yes (`is_sensitive`, `affects_authz`) | workspace admin with `security_policy.manage`; entitlement `ip_allowlist` (Enterprise) | 01 authorizer step 5: allow-list also applies to API keys, OAuth tokens and app users when true | D-F01-8 |
| `customers.invite_any_domain` | b | **false** | W | yes (`is_sensitive`) | **instance admin only** (`writer='instance_admin'`) | 01 invitation validation (customer admins invite only verified customer domains unless true) | D-F14-7 |
| `reports.renderer` | e `off`,`on` | `off` | W | no | workspace admin; effective only when instance `reports.renderer_available` is true AND entitlement `reports.snapshots` is on AND this key is `on` | 04 F23 PNG/PDF snapshots (container Lambda with headless Chromium); usage meter `report_renders` (06) | D-F27-13 / D-F23-5 |
| `organizations.grants.enabled` | b | false | W | yes | workspace Owner; entitlement `cross_company`, mode `cross_company` | 01 `organization_grants` and L1c extension | D-F10-3 (name from F02 4.4) |
| `organizations.grants.default_expiry_days` | i 1..365 | 90 | W | no | workspace admin | 01 | D-F10-3 |
| `organizations.grants.max_expiry_days` | i 1..365 | 365 | W | no | workspace admin | 01 | D-F10-3 |
| `organizations.grants.max_per_org` | i 1..5000 | 500 | W | no | workspace admin | 01 | D-F10-3 |

Notes: (1) `integrations.custom_chat_apps` (D-F20-1) is **not** a tenant key: one shared Slack app and one shared Teams app per instance; whether a workspace may register its own app is the instance config key `integrations.custom_chat_apps` (06 28.6; default false hosted, always true in the on-prem profile); 20's per-workspace app registration reads it. (2) `failover` is infrastructure (CDK context `failover: manual|auto`, profiles `haReplica` / `autoFailover`), not a setting. (3) `reports.renderer`: the deployment flag `reportsRenderer: off|on` is `instance_config` `reports.renderer_available`; with the instance flag off the workspace key is read-only `off` and the API answers `402 entitlement_required` / `409 renderer_unavailable`. (4) Deprecated: value `agent_first_name_from_workspace` (alias resolved to `agent_first_name`). (5) `kb.require_review` was already registered; D-F13-3 only confirms the default.

### P3. Seeds and blueprints
All blueprints (Software, Support, Blank) leave the new keys at their defaults (no seed rows). The Support blueprint seeds `service_desk.email.sender_name_mode=address` explicitly at W so the intent is visible in the admin UI. `sla.cancelled_in_compliance` is not seeded.

### P4. Resolved requests
| From | Request | Decision | Where |
|---|---|---|---|
| F16 D-F16-2 | sender name mode per team/project | Accepted: scope `project` added, values renamed | P1, P2 |
| F15 D-F15-1 / 05 | `sla.cancelled_in_compliance` | Accepted | P2 |
| F13 D-F13-3 | `kb.require_review` switchable | Confirmed | P2 |
| F01 D-F01-8 | `security.ip_allowlist_applies_to_tokens` | Accepted (+ `affects_authz`) | P1, P2 |
| F14 D-F14-7 | `customers.invite_any_domain`, instance-only writer | Accepted (+ `writer`) | P1, P2 |
| F23/F27 D-F27-13 | `reports.renderer` default off | Accepted; deployment flag in `instance_config` | P2 |
| F20 D-F20-1 | `integrations.custom_chat_apps` | Not a tenant key; 06 instance config | P2 note 1 |
| F27 D-F27-10 | `failover` switchable profile | Infrastructure, not a setting | P2 note 2 |
| F02 4.4 | `organizations.grants.*` keys | Accepted | P2 |
| D-F03-5 / D-F06-6 | Free-plan customisation caps removed (Linear parity) | Accepted: entitlements `custom_fields.max`, `workflow_custom`, `terminology`, `gates` carry **no Free-only cap beyond Linear's Free plan** (2 teams, 250 issues, 10 MB uploads); 06 matrix owns the cells (06 patch P7) | 14 |

### P5. Registry contributions (additions to section 14)
- Settings keys: the ten rows of P2 (`organizations.grants.*` four keys) and framework columns `writer`, `affects_authz`, scope `project`.
- Entitlement keys used: `reports.snapshots` (new, 06), `ip_allowlist`, `cross_company`, `kb`.
- Job kinds: none. Retention keys: none. Notification types: none.
- User reference columns: none new (`settings.scope_id` with `scope_type='project'` is not a user reference).

### P6. Migration plan addition
17. `0017_owner_answers_registry`: alter `setting_defs` (`writer`, `affects_authz`, scopes check), alter `settings.scope_type` check (+`project`), project scope trigger branch, registry rows of P2, data migration `agent_first_name_from_workspace` -> `agent_first_name`. Depends on 04 `projects` (trigger created in the deferred set) and 01 `trg_bump_authz_version`.

### P7. Owner answers, batches 6-8
| ID | Change |
|---|---|
| D-i18n-2 | **`languages` seed** (migration 0001), BCP 47 ids, mapped from the dashboard repo files (`en_AU` -> `en-AU`, etc., importer is optional): `en` (fallback null, root), `en-AU`, `en-GB`, `en-US` (`fallback_code='en'`), `es` (null; its own root, falls back to `en` at runtime), `es-MX` (`fallback_code='es'`), `fr` (null), `fr-CA` (`fallback_code='fr'`). `fallback_code` is `text null FK languages(code)` with a trigger rejecting cycles and depth > 2; resolution chain is `lang -> fallback_code -> en`. All eight rows `is_enabled=true`; `name_native` e.g. "English (Australia)", "Espanol (Mexico)", "Francais (Canada)"; `rtl=false`. `catalog_version` and `completeness_pct` come from the shipped i18n catalogues. More languages are added by later seed migrations only. |
| D-F03-5 / D-F06-6 | No Free-only customisation limit anywhere in 03 (blueprint seeds, workflow editor, field editor, terminology, gates): technical caps only (30 statuses per workflow, 200 custom fields). Plan gating of Free is limited to Linear's (2 teams, 250 issues, 10 MB upload via `files.max_upload_bytes`). The 06 matrix owns the cells. No 03 seed carried a Free cap, so only the matrix changed. |
| D-F17-3 | New registry key `notifications.sla_bypass_quiet_hours` (b, default true, scope W, lock no, writer workspace admin; read by 05/17 delivery planner) |
| D-F24-5 | Settings read by the translation service: workspace key `translation.enabled` (exists) AND NOT `customers.no_external_translation` (05) AND NOT `security_levels.no_external_translation` (02); user pref `translate_mode` unchanged |
Registry contributions: settings key `notifications.sla_bypass_quiet_hours`; no new job kind, retention key or notification type. Migration `0018_languages_seed_regional`: seed the eight languages (idempotent upsert), `fallback_code` cycle trigger.

## DB fix pass (Nov 20)

Generated from the findings of `db/EXTRACT-REPORT.md` and verified in `db/DATA-MODEL-FIX-LIST.md`. Everything below is additive and uses the existing table and column names; the statements are one per line so `db/extract.py` merges them into the tables above (they appear in `schema.json` and the explorer). Nothing here changes an event name, a permission atom or a column meaning.

Summary for this file: 2 unique constraints, 39 foreign keys (composite tenant FKs unless noted), 34 FK-support indexes, 36 `created_at`/`updated_at` columns, 72 reference decisions.

### What else changed in this file

- **Prose-only definitions converted to `Columns` tables** (4): `blueprint_trusted_keys`, `languages`, `project_role_defaults`, `workspace_languages`. Each got a `**Columns of ...**` block next to its prose with name, type, null, default and notes, plus PK / unique / FK / check / index lines. Types, nullability or defaults the prose did not state use the convention default and are marked `(assumed)` in the notes; no semantics were added.
- `config_epochs` now declares `PK (workspace_id)` in a Notes column (the PK marker used to sit in the Default column).
- Composite-FK convention reminder (00-conventions section 2): every `x_id` pointing at a tenant table is `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; user references in tenant tables point at `workspace_members(workspace_id, user_id)` in 04 and at `users(id)` elsewhere (decision D-DB-1 in `db/DATA-MODEL-FIX-LIST.md`).

### DDL additions (this file's tables)

```ddl
ALTER TABLE blueprint_versions ADD CONSTRAINT uq_blueprint_versions_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE field_change_jobs ADD CONSTRAINT uq_field_change_jobs_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE blueprint_versions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE blueprints ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE branding ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE branding ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE config_drafts ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE config_drafts ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE config_versions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE config_versions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE custom_domains ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE custom_field_defs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE custom_field_defs ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE custom_field_options ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE field_change_jobs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE field_configs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE field_configs ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE settings ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE settings ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE status_deletion_plans ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE status_visibility ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE statuses ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE statuses ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE team_role_defaults ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE terminology ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE ui_string_overrides ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE user_prefs ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE user_prefs ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workflow_gates ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflow_gates ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workflow_transition_acl ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflow_transitions ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflow_transitions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workflows ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workflows ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE workspace_blueprint_applications ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_regional ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(); -- standard column missing in the original text (00-conventions section 2)
ALTER TABLE workspace_regional ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(); -- standard column (trigger) on a versioned, user-editable aggregate (00-conventions section 2)
ALTER TABLE blueprint_versions ADD CONSTRAINT fk_blueprint_versions_blueprint_id FOREIGN KEY (workspace_id, blueprint_id) REFERENCES blueprints (workspace_id, id); -- composite tenant FK
ALTER TABLE branding ADD CONSTRAINT fk_branding_favicon_file_id FOREIGN KEY (workspace_id, favicon_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE branding ADD CONSTRAINT fk_branding_logo_dark_file_id FOREIGN KEY (workspace_id, logo_dark_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE branding ADD CONSTRAINT fk_branding_logo_file_id FOREIGN KEY (workspace_id, logo_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE config_drafts ADD CONSTRAINT fk_config_drafts_published_version_id FOREIGN KEY (workspace_id, published_version_id) REFERENCES config_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE custom_field_options ADD CONSTRAINT fk_custom_field_options_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE effective_field_configs ADD CONSTRAINT fk_effective_field_configs_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE effective_field_configs ADD CONSTRAINT fk_effective_field_configs_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_backups ADD CONSTRAINT fk_field_change_backups_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_backups ADD CONSTRAINT fk_field_change_backups_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES field_change_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_jobs ADD CONSTRAINT fk_field_change_jobs_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_change_jobs ADD CONSTRAINT fk_field_change_jobs_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_configs ADD CONSTRAINT fk_field_configs_custom_field_id FOREIGN KEY (workspace_id, custom_field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_configs ADD CONSTRAINT fk_field_configs_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE field_configs ADD CONSTRAINT fk_field_configs_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE field_requirement_exemptions ADD CONSTRAINT fk_field_requirement_exemptions_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE field_requirement_exemptions ADD CONSTRAINT fk_field_requirement_exemptions_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE field_requirement_exemptions ADD CONSTRAINT fk_field_requirement_exemptions_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES field_change_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE status_deletion_plans ADD CONSTRAINT fk_status_deletion_plans_job_id FOREIGN KEY (workspace_id, job_id) REFERENCES jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE status_deletion_plans ADD CONSTRAINT fk_status_deletion_plans_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE status_deletion_plans ADD CONSTRAINT fk_status_deletion_plans_workflow_id FOREIGN KEY (workspace_id, workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_group_id FOREIGN KEY (workspace_id, group_id) REFERENCES groups (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_role_id FOREIGN KEY (workspace_id, role_id) REFERENCES roles (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE status_visibility ADD CONSTRAINT fk_status_visibility_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE team_role_defaults ADD CONSTRAINT fk_team_role_defaults_field_id FOREIGN KEY (workspace_id, field_id) REFERENCES custom_field_defs (workspace_id, id); -- composite tenant FK
ALTER TABLE team_role_defaults ADD CONSTRAINT fk_team_role_defaults_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE team_role_defaults ADD CONSTRAINT fk_team_role_defaults_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_gates ADD CONSTRAINT fk_workflow_gates_transition_id FOREIGN KEY (workspace_id, transition_id) REFERENCES workflow_transitions (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_gates ADD CONSTRAINT fk_workflow_gates_workflow_id FOREIGN KEY (workspace_id, workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transition_acl ADD CONSTRAINT fk_workflow_transition_acl_group_id FOREIGN KEY (workspace_id, group_id) REFERENCES groups (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transition_acl ADD CONSTRAINT fk_workflow_transition_acl_role_id FOREIGN KEY (workspace_id, role_id) REFERENCES roles (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transition_acl ADD CONSTRAINT fk_workflow_transition_acl_transition_id FOREIGN KEY (workspace_id, transition_id) REFERENCES workflow_transitions (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transitions ADD CONSTRAINT fk_workflow_transitions_from_status_id FOREIGN KEY (workspace_id, from_status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transitions ADD CONSTRAINT fk_workflow_transitions_to_status_id FOREIGN KEY (workspace_id, to_status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE workflow_transitions ADD CONSTRAINT fk_workflow_transitions_workflow_id FOREIGN KEY (workspace_id, workflow_id) REFERENCES workflows (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_blueprint_applications ADD CONSTRAINT fk_workspace_blueprint_applications_blueprint_id FOREIGN KEY (workspace_id, blueprint_id) REFERENCES blueprints (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_blueprint_applications ADD CONSTRAINT fk_workspace_blueprint_applications_blueprint_version_id FOREIGN KEY (workspace_id, blueprint_version_id) REFERENCES blueprint_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE workspace_blueprint_applications ADD CONSTRAINT fk_workspace_blueprint_applications_draft_id FOREIGN KEY (workspace_id, draft_id) REFERENCES config_drafts (workspace_id, id); -- composite tenant FK
CREATE INDEX ix_blueprint_versions_signing_key_id ON blueprint_versions (workspace_id, signing_key_id) WHERE signing_key_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (blueprint_trusted_keys)
CREATE INDEX ix_branding_favicon_file_id ON branding (workspace_id, favicon_file_id) WHERE favicon_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_favicon_file_id ON branding (workspace_id, favicon_file_id) WHERE favicon_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_logo_dark_file_id ON branding (workspace_id, logo_dark_file_id) WHERE logo_dark_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_logo_dark_file_id ON branding (workspace_id, logo_dark_file_id) WHERE logo_dark_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_logo_file_id ON branding (workspace_id, logo_file_id) WHERE logo_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_branding_logo_file_id ON branding (workspace_id, logo_file_id) WHERE logo_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_config_drafts_published_version_id ON config_drafts (workspace_id, published_version_id) WHERE published_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_versions)
CREATE INDEX ix_config_drafts_published_version_id ON config_drafts (workspace_id, published_version_id) WHERE published_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_versions)
CREATE INDEX ix_effective_field_configs_issue_type_id ON effective_field_configs (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_field_change_backups_issue_id ON field_change_backups (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_field_change_backups_issue_id ON field_change_backups (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_field_change_jobs_job_id ON field_change_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_field_change_jobs_job_id ON field_change_jobs (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_field_configs_custom_field_id ON field_configs (workspace_id, custom_field_id) WHERE custom_field_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_field_configs_custom_field_id ON field_configs (workspace_id, custom_field_id) WHERE custom_field_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_field_requirement_exemptions_field_id ON field_requirement_exemptions (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_field_requirement_exemptions_field_id ON field_requirement_exemptions (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_project_role_defaults_field_id ON project_role_defaults (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_status_deletion_plans_job_id ON status_deletion_plans (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_status_deletion_plans_job_id ON status_deletion_plans (workspace_id, job_id) WHERE job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (jobs)
CREATE INDEX ix_status_deletion_plans_workflow_id ON status_deletion_plans (workspace_id, workflow_id); -- FK support: parent delete check and the children list of the parent (workflows)
CREATE INDEX ix_status_visibility_status_id ON status_visibility (workspace_id, status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_status_visibility_status_id ON status_visibility (workspace_id, status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_team_role_defaults_field_id ON team_role_defaults (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_team_role_defaults_field_id ON team_role_defaults (workspace_id, field_id); -- FK support: parent delete check and the children list of the parent (custom_field_defs)
CREATE INDEX ix_team_role_defaults_issue_type_id ON team_role_defaults (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_workflow_transitions_from_status_id ON workflow_transitions (workspace_id, from_status_id) WHERE from_status_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_workflow_transitions_to_status_id ON workflow_transitions (workspace_id, to_status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_workflow_transitions_to_status_id ON workflow_transitions (workspace_id, to_status_id); -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_workspace_blueprint_applications_blueprint_version_id ON workspace_blueprint_applications (workspace_id, blueprint_version_id); -- FK support: parent delete check and the children list of the parent (blueprint_versions)
CREATE INDEX ix_workspace_blueprint_applications_blueprint_version_id ON workspace_blueprint_applications (workspace_id, blueprint_version_id); -- FK support: parent delete check and the children list of the parent (blueprint_versions)
CREATE INDEX ix_workspace_blueprint_applications_draft_id ON workspace_blueprint_applications (workspace_id, draft_id) WHERE draft_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_drafts)
CREATE INDEX ix_workspace_blueprint_applications_draft_id ON workspace_blueprint_applications (workspace_id, draft_id) WHERE draft_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (config_drafts)
```

ON DELETE actions: promoted FKs keep the action stated in the owning table text (default `NO ACTION`); user references never need one (users are not deleted). `DEFERRABLE INITIALLY DEFERRED` is used where two tables point at each other.

### Reference decisions (polymorphic, inferred, intentionally unconstrained)

| Table | Column(s) | Kind | Decision | Reason |
|---|---|---|---|---|
| blueprint_versions | blueprint_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| blueprint_versions | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| blueprints | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| branding | favicon_file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| branding | logo_dark_file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| branding | logo_file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| branding | retention | retention | default | no retention of its own: rows live and die with the parent row (files); removed by cascade or by the parent purge job |
| config_drafts | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| config_drafts | published_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| config_drafts | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| config_epochs | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| config_epochs | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| config_references | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| config_references | referrer_type, referrer_id | polymorphic | unconstrained | polymorphic target (`referrer_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| config_references | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| config_versions | published_by_type, published_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| custom_domains | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| custom_field_defs | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| custom_field_defs | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| custom_field_options | field_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| custom_field_options | retention | retention | default | no retention of its own: rows live and die with the parent row (custom_field_defs); removed by cascade or by the parent purge job |
| effective_field_configs | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| effective_field_configs | issue_type_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| effective_field_configs | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_change_backups | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_change_backups | job_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_change_jobs | field_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_change_jobs | job_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_configs | custom_field_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_configs | issue_type_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_configs | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_requirement_exemptions | field_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_requirement_exemptions | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| field_requirement_exemptions | job_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| project_role_defaults | retention | retention | default | no retention of its own: rows live and die with the parent row (custom_field_defs, projects); removed by cascade or by the parent purge job |
| settings | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| settings | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| status_deletion_plans | job_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| status_deletion_plans | status_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| status_deletion_plans | workflow_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| status_visibility | group_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| status_visibility | retention | retention | default | no retention of its own: rows live and die with the parent row (groups, roles, statuses); removed by cascade or by the parent purge job |
| status_visibility | role_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| status_visibility | status_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| status_visibility | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| team_issue_types | retention | retention | default | no retention of its own: rows live and die with the parent row (issue_templates, issue_types, sla_policies); removed by cascade or by the parent purge job |
| team_role_defaults | field_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| team_role_defaults | issue_type_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| team_role_defaults | retention | retention | default | no retention of its own: rows live and die with the parent row (custom_field_defs, issue_types, teams); removed by cascade or by the parent purge job |
| team_role_defaults | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| terminology | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| terminology | updated_by_id | naming | keep | renamed from `updated_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| ui_string_overrides | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| ui_string_overrides | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| user_prefs | retention | retention | default | no retention of its own: rows live and die with the parent row (workspace_members); removed by cascade or by the parent purge job |
| workflow_gates | retention | retention | default | no retention of its own: rows live and die with the parent row (workflow_transitions, workflows); removed by cascade or by the parent purge job |
| workflow_gates | transition_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workflow_gates | workflow_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| workflow_transition_acl | group_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workflow_transition_acl | retention | retention | default | no retention of its own: rows live and die with the parent row (groups, roles, workflow_transitions); removed by cascade or by the parent purge job |
| workflow_transition_acl | role_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workflow_transition_acl | transition_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workflow_transitions | from_status_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| workflow_transitions | to_status_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workflow_transitions | workflow_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| workflows | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| workspace_blueprint_applications | blueprint_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workspace_blueprint_applications | blueprint_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workspace_blueprint_applications | draft_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| workspace_languages | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| workspace_languages | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| workspace_regional | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |

