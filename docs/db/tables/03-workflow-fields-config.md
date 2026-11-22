# Workflow, fields, config: table reference (35 tables)

Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.

## Contents

[`team_issue_types`](#team_issue_types), [`workflows`](#workflows), [`statuses`](#statuses), [`workflow_transitions`](#workflow_transitions), [`workflow_transition_acl`](#workflow_transition_acl), [`workflow_gates`](#workflow_gates), [`status_visibility`](#status_visibility), [`status_deletion_plans`](#status_deletion_plans), [`custom_field_defs`](#custom_field_defs), [`custom_field_options`](#custom_field_options), [`field_configs`](#field_configs), [`effective_field_configs`](#effective_field_configs), [`field_change_jobs`](#field_change_jobs), [`field_change_backups`](#field_change_backups), [`field_requirement_exemptions`](#field_requirement_exemptions), [`config_references`](#config_references), [`team_role_defaults`](#team_role_defaults), [`project_role_defaults`](#project_role_defaults), [`terminology`](#terminology), [`blueprints`](#blueprints), [`blueprint_versions`](#blueprint_versions), [`blueprint_trusted_keys`](#blueprint_trusted_keys), [`workspace_blueprint_applications`](#workspace_blueprint_applications), [`branding`](#branding), [`custom_domains`](#custom_domains), [`workspace_regional`](#workspace_regional), [`languages`](#languages), [`workspace_languages`](#workspace_languages), [`setting_defs`](#setting_defs), [`settings`](#settings), [`config_epochs`](#config_epochs), [`config_drafts`](#config_drafts), [`config_versions`](#config_versions), [`user_prefs`](#user_prefs), [`ui_string_overrides`](#ui_string_overrides)

### `team_issue_types`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#36-team_issue_types-owner-03-r2) (line 232, section 3.6)

**Purpose.** enable an issue type (02 `issue_types`, workspace-level) in a team and bind it to a workflow; per-(team,type) template and SLA policy overrides. **Edited immediately by its own endpoints, not through the workflow draft** (F06 D-F06-4; resolved, see section F-doc requests resolved): each write is one transaction (rows + `config.bump(workflow)` + audit + events).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | composite FK `(workspace_id, team_id) -&gt; teams(workspace_id, id)` (01 3.12) |
| `issue_type_id` | uuid | no |  | PK, FK -&gt; `issue_types`.id | composite FK `(workspace_id, issue_type_id) -&gt; issue_types(workspace_id, id)` (02 3.2) |
| `workflow_id` | uuid | no |  | FK -&gt; `workflows`.id | composite FK `(workspace_id, workflow_id) -&gt; workflows(workspace_id, id)`; default = `teams.default_workflow_id` when created |
| `enabled` | boolean | no | true |  | R2 column name. Disabling keeps existing issues; hides the type from pickers |
| `position` | int | no | 0 |  | R2 column name (not `sort_key`); order in the picker, ascending; the first enabled row is the composer default type |
| `default_template_id` | uuid | yes |  | FK -&gt; `issue_templates`.id | composite FK `(workspace_id, default_template_id) -&gt; issue_templates(workspace_id, id)` (02 3.23) |
| `sla_policy_id` | uuid | yes |  | FK -&gt; `sla_policies`.id | composite FK `(workspace_id, sla_policy_id) -&gt; sla_policies(workspace_id, id)` (05 4.6); overrides the team SLA policy (admin-teams §4) |
| `created_at` | timestamptz | no | now() |  | standard columns |
| `updated_at` | timestamptz | no | now() |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `team_id`, `issue_type_id`
- **Unique** (workspace_id, team_id, issue_type_id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, workflow_id) -> `workflows`(workspace_id, id)
- **tenant composite FK**: (workspace_id, default_template_id) -> `issue_templates`(workspace_id, id)
- **tenant composite FK**: (workspace_id, sla_policy_id) -> `sla_policies`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, workflow_id |  |  | serves workflow usage counts and the archive guard |
|  | workspace_id, team_id, position | enabled |  | serves the type picker (`GET /v1/teams/{id}/issue-types`) |
|  | workspace_id, issue_type_id |  |  | (FK index, type archive impact) |
|  | workspace_id, sla_policy_id | sla_policy_id IS NOT NULL |  |  |
|  | workspace_id, default_template_id | default_template_id IS NOT NULL |  | (FK indexes) |

- RLS: **tenant** - RLS: tenant
- Events: `issue_type.team_enabled`, `issue_type.team_disabled`, `issue_type.team_updated`
- Permission atoms: `issue_type.enable`, `team.settings.workflow.edit`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `workflows`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#31-workflows) (line 95, section 3.1)

**Purpose.** named set of statuses + transitions.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app UUIDv7 | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `name_i18n` | jsonb | no |  |  | `{"en":"Software"}` |
| `name_default` | text | no |  |  | name in workspace default language (service-maintained; used for sort/unique) |
| `description_i18n` | jsonb | yes |  |  |  |
| `seed_key` | text | yes |  |  | e.g. `software`, `support`, `blank` |
| `cloned_from_workflow_id` | uuid | yes |  |  | FK same table (composite); informational |
| `published_version` | int | no | 0 |  | latest `config_versions.version` for (`workflow`, id); 0 = never published via draft |
| `version` | int | no | 1 |  |  |
| `archived_at` | timestamptz | yes |  |  | archive blocked while in use by a `team_issue_types` row or `teams.default_workflow_id` |
| `created_by_type` | text | no |  |  |  |
| `created_by_id` | uuid | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, seed_key)
- **Unique** (workspace_id, lower(name_default)) WHERE archived_at IS NULL
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id | archived_at IS NULL |  | for the workflows list page |

- RLS: **tenant** - RLS: tenant
- Retention: never hard-deleted while any status of it is referenced by `issue_events`; archived workflows kept forever (tiny)
- Events: `workflow.created`, `workflow.updated`, `workflow.archived`, `workflow.restored`, `workflow.deleted`, `config_version.published`
- Permission atoms: `workflow.read`, `workflow.edit`, `workflow.publish`
- JSONB columns: `name_i18n`, `description_i18n`
- Referenced by (6): `status_deletion_plans`, `statuses`, `team_issue_types`, `teams`, `workflow_gates`, `workflow_transitions`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `statuses`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#32-statuses) (line 117, section 3.2)

**Purpose.** a status inside one workflow.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `workflow_id` | uuid | no |  | FK -&gt; `workflows`.id | composite FK -&gt; workflows |
| `name_i18n` | jsonb | no |  |  | per-language names (admin-set) |
| `name_default` | text | no |  |  | default-language name, service-maintained, used for filters/sort/API `name` |
| `description_i18n` | jsonb | yes |  |  |  |
| `category` | text | no |  |  | CHECK in (`triage`,`backlog`,`unstarted`,`started`,`completed`,`canceled`); reports/rules use category |
| `color` | text | no | '#8A8F98' |  | CHECK `~ '^#[0-9A-Fa-f]{6}$'` |
| `customer_label` | jsonb | yes |  |  | per-language name shown to customers instead of `name_i18n` (R24; e.g. internal "Waiting on customer" shown as "Awaiting your reply"). Same map shape as `*_i18n`; NULL = show `name_i18n` |
| `system_key` | text | yes |  |  | CHECK in (`duplicate`,`reopen_target`); marker for behaviour that code relies on (02 duplicate behaviour, reopen). Partial unique `(workflow_id, system_key) WHERE system_key IS NOT NULL AND deleted_a… |
| `is_default` | boolean | no | false |  | initial status for new issues of this workflow |
| `is_duplicate_target` | boolean | no | generated |  | `GENERATED ALWAYS AS (system_key = 'duplicate') STORED`; status used by "mark duplicate"; category must be `canceled` |
| `sort_key` | text | no |  |  | order within workflow (category groups are rendered in category rank order, sort_key inside) |
| `seed_key` | text | yes |  |  | e.g. `software.in_progress` |
| `version` | int | no | 1 |  |  |
| `deleted_at` | timestamptz | yes |  |  | soft delete after replacement plan completes |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workflow_id, lower(name_default)) WHERE deleted_at IS NULL
- **Unique** (workspace_id, seed_key) WHERE seed_key IS NOT NULL AND deleted_at IS NULL
- **tenant composite FK**: (workspace_id, workflow_id) -> `workflows`(workspace_id, id)
- **CHECK** `NOT is_duplicate_target OR category='canceled'`
- **CHECK** `NOT is_default OR category IN ('triage','backlog','unstarted')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workflow_id, sort_key | deleted_at IS NULL |  | (status pickers, board columns, editor list) |
|  | workspace_id, workflow_id, category | deleted_at IS NULL |  | (category-level mapping on type change and reports) |

- RLS: **tenant** - RLS: tenant
- Retention: soft-deleted rows kept indefinitely (history)
- Events: `status.created`, `status.updated`, `status.reordered`, `status.deleted`
- Permission atoms: `workflow.edit`, `workflow.publish`, `workflow.status.delete`
- JSONB columns: `name_i18n`, `description_i18n`, `customer_label`
- Referenced by (8): `cycle_completion_items`, `git_status_mappings`, `issue_sla_pauses`, `issues`, `sla_pause_rules`, `status_deletion_plans`, `status_visibility`, `workflow_transitions`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `workflow_transitions`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#33-workflow_transitions) (line 147, section 3.3)

**Purpose.** edges of the transition map.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `workflow_id` | uuid | no |  | FK -&gt; `workflows`.id | composite FK |
| `from_status_id` | uuid | yes |  | FK -&gt; `statuses`.id | NULL = from any status |
| `to_status_id` | uuid | no |  | FK -&gt; `statuses`.id | composite FK -&gt; statuses |
| `name_i18n` | jsonb | yes |  |  | optional action label ("Start review") |
| `is_enabled` | boolean | no | true |  | disabled edge = not allowed in strict mode, gates ignored |
| `access_mode` | text | no | 'everyone' |  | CHECK in (`everyone`,`restricted`); `restricted` =&gt; only subjects with `allow` rows in `workflow_transition_acl` |
| `sort_key` | text | no |  |  | order in the matrix/panel |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workflow_id, from_status_id, to_status_id)
- **tenant composite FK**: (workspace_id, from_status_id) -> `statuses`(workspace_id, id)
- **tenant composite FK**: (workspace_id, to_status_id) -> `statuses`(workspace_id, id)
- **tenant composite FK**: (workspace_id, workflow_id) -> `workflows`(workspace_id, id)
- **CHECK** `from_status_id IS DISTINCT FROM to_status_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workflow_id, to_status_id |  |  | serves gate lookup on entry |
| ix_workflow_transitions_from_status_id | workspace_id, from_status_id | from_status_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (statuses) |
| ix_workflow_transitions_to_status_id | workspace_id, to_status_id |  |  | FK support: parent delete check and the children list of the parent (statuses) |

- RLS: **tenant** - RLS: tenant
- Retention: hard-deleted with draft publish (versions keep history)
- Events: `config_version.published`, `workflow.updated`
- Permission atoms: `workflow.transition.<from_status_id>.<to_status_id>`, `workflow.transitions.edit`
- JSONB columns: `name_i18n`
- Referenced by (2): `workflow_gates`, `workflow_transition_acl`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `workflow_transition_acl`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#34-workflow_transition_acl) (line 168, section 3.4)

**Purpose.** **authoritative storage (S10)** behind the dynamic atoms `workflow.transition.&lt;from&gt;.&lt;to&gt;`: per-transition allowed/denied roles, groups and member types (R7.6: all configurable, default unrestricted).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `transition_id` | uuid | no |  | FK -&gt; `workflow_transitions`.id | composite FK -&gt; workflow_transitions ON DELETE CASCADE |
| `subject_type` | text | no |  |  | CHECK in (`role`,`group`,`member_type`) |
| `role_id` | uuid | yes |  | FK -&gt; `roles`.id | composite FK -&gt; roles (01) |
| `group_id` | uuid | yes |  | FK -&gt; `groups`.id | composite FK -&gt; groups (01) |
| `member_type` | text | yes |  |  | CHECK in (`internal`,`customer`,`guest`) |
| `effect` | text | no | 'allow' |  | CHECK in (`allow`,`deny`) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (transition_id, subject_type, role_id, group_id, member_type)
- **tenant composite FK**: (workspace_id, group_id) -> `groups`(workspace_id, id)
- **tenant composite FK**: (workspace_id, role_id) -> `roles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, transition_id) -> `workflow_transitions`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | transition_id |  |  |  |
|  | workspace_id, role_id | role_id IS NOT NULL |  | (role deletion impact check) |
|  | workspace_id, group_id | group_id IS NOT NULL |  |  |

- RLS: **tenant**
- Events: `config_version.published`, `workflow.updated`
- Permission atoms: `workflow.transitions.edit`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `workflow_gates`

domain `workflow-fields-config` · scope **instance** · tags: `instance-level`  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#35-workflow_gates) (line 187, section 3.5)

**Purpose.** gate definitions evaluated in the issue write transaction on a status change (and `on_create` into initial status). **Table name `workflow_gates` is final (R15); 06 references it by this exact name** and keeps only the read-only registry table `gate_types` (06 3.11).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `workflow_id` | uuid | no |  | FK -&gt; `workflows`.id | composite FK |
| `transition_id` | uuid | no |  | FK -&gt; `workflow_transitions`.id | composite FK -&gt; workflow_transitions ON DELETE CASCADE |
| `gate_type` | text | no |  | FK -&gt; `gate_types`.key | FK-by-value `-&gt; gate_types(key)` (06 3.11, instance-level, read-only); keys `required_fields`, `role_in`, `pr_merged` (seeded by 06), `comment_required` (06 must add, section 13) |
| `config` | jsonb | no |  |  | per-type schema below; validated against `gate_types.params_schema` (06) at save |
| `config_schema_version` | int | no | 1 |  | version of the type's JSON schema |
| `when_filter` | jsonb | yes |  |  | optional filter AST (same grammar as saved views); gate only applies when the issue matches |
| `message_i18n` | jsonb | yes |  |  | custom failure message per language |
| `position` | int | no | 0 |  | evaluation/report order |
| `is_enabled` | boolean | no | true |  |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (gate_type) -> `gate_types`(key)
- **tenant composite FK**: (workspace_id, transition_id) -> `workflow_transitions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, workflow_id) -> `workflows`(workspace_id, id)
- **CHECK** `jsonb_typeof(config)='object'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | transition_id, position | is_enabled |  | (gate fetch on a move) |
|  | workflow_id |  |  |  |
|  | workspace_id, workflow_id, is_enabled |  |  | (F06: `gates.max` entitlement count) |

- RLS: **tenant** - RLS: tenant
- Events: `gate.created`, `gate.updated`, `gate.deleted`, `gate.failed`, `gate.bypassed`, `gate.created.type`
- Permission atoms: `gate.read`, `gate.manage`, `gate.override`, `import.bypass_gates`
- JSONB columns: `config`, `when_filter`, `message_i18n`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `status_visibility`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#37-status_visibility) (line 253, section 3.7)

**Purpose.** hide a status (picker, board column, filter option) from a whole team, or from roles/groups/member types within a team.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | composite FK -&gt; teams |
| `status_id` | uuid | no |  | FK -&gt; `statuses`.id | composite FK -&gt; statuses |
| `subject_type` | text | no |  |  | CHECK in (`everyone`,`role`,`group`,`member_type`) (`everyone` = whole team) |
| `role_id` | uuid | yes |  | FK -&gt; `roles`.id | composite FKs to 01 |
| `group_id` | uuid | yes |  | FK -&gt; `groups`.id | composite FKs to 01 |
| `member_type` | text | yes |  |  | CHECK in (`internal`,`customer`,`guest`) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (team_id, status_id, subject_type, role_id, group_id, member_type)
- **tenant composite FK**: (workspace_id, group_id) -> `groups`(workspace_id, id)
- **tenant composite FK**: (workspace_id, role_id) -> `roles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, status_id) -> `statuses`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | team_id, status_id |  |  | (picker filtering per team) |
|  | workspace_id, role_id |  |  |  |
|  | workspace_id, group_id |  |  | for FK/impact checks |
| ix_status_visibility_status_id | workspace_id, status_id |  |  | FK support: parent delete check and the children list of the parent (statuses) |

- RLS: **tenant**
- Events: `status.visibility_changed`
- Permission atoms: `workflow.status.visibility.manage`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `status_deletion_plans`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#38-status_deletion_plans) (line 270, section 3.8)

**Purpose.** audited batch plan for deleting/archiving a status.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `workflow_id` | uuid | no |  | FK -&gt; `workflows`.id |  |
| `status_id` | uuid | no |  | FK -&gt; `statuses`.id | composite FK -&gt; statuses |
| `replacements` | jsonb | no |  |  | `[{"issue_type_id":null,"to_status_id":"..."}]`; `issue_type_id` null = default replacement; per-type entries override; `to_status_id` must be live, same workflow |
| `issue_count` | int | no | 0 |  | computed at plan time |
| `impact` | jsonb | no | '{}' |  | referencing rules, gates, saved views, dashboards, webhooks, templates, SLA pause rules (05 `sla_pause_rules`, read via 05 API) (from `config_references`) with auto-remap flag per item |
| `status` | text | no | 'planned' |  | CHECK in (`planned`,`queued`,`running`,`completed`,`failed`,`cancelled`) |
| `job_id` | uuid | yes |  | FK -&gt; `jobs`.id | -&gt; jobs(id) (06 9.1; jobs has `workspace_id` and `id`) |
| `moved_count` | int | no | 0 |  | progress |
| `failed_count` | int | no | 0 |  | progress |
| `error` | text | yes |  |  |  |
| `requested_by_id` | uuid | no |  | FK -&gt; `users`.id? | user |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, job_id) -> `jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, status_id) -> `statuses`(workspace_id, id)
- **tenant composite FK**: (workspace_id, workflow_id) -> `workflows`(workspace_id, id)
- **FK (inferred)**: (requested_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status_id |  |  |  |
|  | workspace_id, status, created_at |  |  | for the job monitor |
| ix_status_deletion_plans_job_id | workspace_id, job_id | job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (jobs) |
| ix_status_deletion_plans_workflow_id | workspace_id, workflow_id |  |  | FK support: parent delete check and the children list of the parent (workflows) |

- RLS: **tenant**
- Retention: 2 years.
- Events: `status.deleted`, `status_deletion.planned`, `status_deletion.failed`
- Permission atoms: `workflow.status.delete`, `workflow.publish`
- JSONB columns: `replacements`, `impact`
- Diagram: [Workflow engine](../er/03-workflow-fields-config-workflow-engine.md)

### `custom_field_defs`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#39-custom_field_defs) (line 296, section 3.9)

**Purpose.** workspace-wide definition of a custom field (including role fields).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; also the key inside `issues.custom` |
| `workspace_id` | uuid | no |  |  |  |
| `key` | text | no |  |  | immutable slug, CHECK `~ '^[a-z][a-z0-9_]{1,39}$'`, not a reserved built-in key; used in API `custom_fields.&lt;key&gt;` and filters |
| `type` | text | no |  |  | CHECK in (`text`,`number`,`date`,`checkbox`,`url`,`select`,`multiselect`,`user`,`multiuser`,`issue_ref`,`project_ref`,`file`) |
| `name_i18n` | jsonb | no |  |  |  |
| `description_i18n` | jsonb | yes |  |  |  |
| `is_role_field` | boolean | no | false |  | CHECK (`NOT is_role_field OR type IN ('user','multiuser')`) |
| `entity_type` | text | no | 'issue' |  | CHECK in (`issue`,`project`) (04 D-plan-8 accepted; customers need no custom fields in 05, which only references issue custom fields). `project` fields live in `projects.custom` (04) keyed by field i… |
| `type_config` | jsonb | no | '{}' |  | schema below |
| `is_filterable` | boolean | no | true |  | F07 Q9: admin may hide the field from the filter builder and query language |
| `filter_group` | text | yes |  |  | F07 Q9: optional grouping label of the field in the filter builder (free text, &lt;= 40 chars, i18n by the admin) |
| `is_indexed` | boolean | no | false |  | job creates expression index on `issues.custom-&gt;&gt;'&lt;id&gt;'` (hot fields) |
| `schema_version` | int | no | 1 |  | version of the `type_config` / value-shape schema for this field type (02 request); bumped by `field_change_jobs` convert |
| `index_suggested_at` | timestamptz | yes |  |  | set by nightly job `fields.suggest_index` when a field is filtered/sorted often (computed from query telemetry; 02 asked for usage counters, solved without a counters table) |
| `seed_key` | text | yes |  |  |  |
| `sort_key` | text | no |  |  | order in the catalogue |
| `version` | int | no | 1 |  |  |
| `archived_at` | timestamptz | yes |  |  | hidden from forms/filters/columns; data kept; API still returns with `archived:true` |
| `created_by_type` | text | no | 'user' |  |  |
| `created_by_id` | uuid | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, key)
- **Unique** (workspace_id, seed_key) WHERE seed_key IS NOT NULL
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sort_key | archived_at IS NULL |  | (catalogue) |
|  | workspace_id | is_role_field AND archived_at IS NULL |  | (People group, role defaults pickers) |

- RLS: **tenant** - RLS: tenant
- Events: `field.created`, `field.updated`, `field.archived`, `field.restored`, `field.type_converted`, `field.indexed`
- Permission atoms: `field.definition.read`, `field.definition.manage`, `role_field.manage`, `field.convert`, `field.usage.read`, `field.<key>.view`, `field.<key>.edit`
- JSONB columns: `name_i18n`, `description_i18n`, `type_config`
- Referenced by (6): `custom_field_options`, `field_change_jobs`, `field_configs`, `field_requirement_exemptions`, `project_role_defaults`, `team_role_defaults`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `custom_field_options`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#310-custom_field_options) (line 340, section 3.10)

**Purpose.** options of `select`/`multiselect` fields (ids stable, labels editable, archived not deleted so old values still render).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; stored in issue values |
| `workspace_id` | uuid | no |  |  |  |
| `field_id` | uuid | no |  | FK -&gt; `custom_field_defs`.id | composite FK -&gt; custom_field_defs |
| `key` | text | no |  |  | stable slug for import/API (`production`) |
| `label_i18n` | jsonb | no |  |  |  |
| `color` | text | yes |  |  | `#RRGGBB` |
| `sort_key` | text | no |  |  |  |
| `seed_key` | text | yes |  |  |  |
| `archived_at` | timestamptz | yes |  |  | archived options can't be newly chosen |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (field_id, key)
- **tenant composite FK**: (workspace_id, field_id) -> `custom_field_defs`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | field_id, sort_key | archived_at IS NULL |  | (option pickers, filter dropdown) |

- RLS: **tenant**
- Events: `field.updated`
- Permission atoms: `field.definition.manage`
- JSONB columns: `label_i18n`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `field_configs`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#311-field_configs) (line 357, section 3.11)

**Purpose.** layered, attribute-level configuration of one field (built-in or custom) at one scope. **NULL attribute = inherit from the next lower layer.** One row per (field, team, issue type).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `builtin_key` | text | yes |  |  | built-in field key (registry in 4.1) |
| `custom_field_id` | uuid | yes |  | FK -&gt; `custom_field_defs`.id | composite FK -&gt; custom_field_defs; exactly one of builtin_key / custom_field_id (CHECK) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | composite FK -&gt; teams; NULL = not team-specific |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | composite FK -&gt; issue_types (02); NULL = not type-specific |
| `level` | smallint | no | generated |  | `(CASE WHEN team_id IS NOT NULL THEN 1 ELSE 0 END)+(CASE WHEN issue_type_id IS NOT NULL THEN 2 ELSE 0 END)`: 0 workspace, 1 team, 2 type, 3 team+type (precedence ascending) |
| `is_visible` | boolean | yes |  |  | staff visibility |
| `required_mode` | text | yes |  |  | CHECK in (`never`,`on_create`,`on_transition`,`always`) |
| `required_status_ids` | uuid[] | yes |  |  | for `on_transition`: entering any of these statuses |
| `required_status_categories` | text[] | yes |  |  | for `on_transition`: entering any status of these categories (CHECK subset of the 6 categories) |
| `customer_visible` | boolean | yes |  |  |  |
| `customer_editable` | text | yes |  |  | CHECK in (`never`,`until_triaged`,`always`) |
| `edit_mode` | text | yes |  |  | CHECK in (`anyone`,`restricted`) on top of atom `field.&lt;key&gt;.edit` |
| `editable_by` | jsonb | yes |  |  | `{"role_ids":[],"group_ids":[]}` used when `edit_mode='restricted'` |
| `label_i18n` | jsonb | yes |  |  | merged per language key across layers |
| `help_i18n` | jsonb | yes |  |  | merged per language key |
| `default_kind` | text | yes |  |  | CHECK in (`none`,`static`,`current_user`,`team_default`,`role_default`); `none` = explicitly no default (overrides an inherited one) |
| `default_value` | jsonb | yes |  |  | for `static` (shape = value shape of the field type) |
| `group_key` | text | yes |  |  | CHECK in (`people`,`classification`,`planning`,`effort_dates`,`versions_env`,`custom`,`customer`) (custom group names deferred, D-wfc-8) |
| `sort_key` | text | yes |  |  | order within group/form |
| `placement` | jsonb | yes |  |  | `{"create_form":true,"issue_sidebar":true,"list_default_column":false,"board_card":false}`; merged per key across layers |
| `version` | int | no | 1 |  |  |
| `seed_key` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, builtin_key, custom_field_id, team_id, issue_type_id)
- **tenant composite FK**: (workspace_id, custom_field_id) -> `custom_field_defs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id | team_id IS NOT NULL |  | (team layer load for resolver) |
|  | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  |  |
|  | workspace_id, level |  |  | for the matrix scope selector; GIN |
|  | required_status_ids |  |  | for status-deletion impact (also covered by `config_references`) |
| ix_field_configs_custom_field_id | workspace_id, custom_field_id | custom_field_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (custom_field_defs) |

- RLS: **tenant** - RLS: tenant
- Retention: rows deleted only by publish (reset to inherited removes the row when all attributes are NULL)
- Events: `field_config.updated`, `config_version.published`
- Permission atoms: `field.config.read`, `field.config.edit`, `field.config.publish`
- JSONB columns: `editable_by`, `label_i18n`, `help_i18n`, `default_value`, `placement`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `effective_field_configs`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#312-effective_field_configs-materialised-cache) (line 406, section 3.12)

**Purpose.** pre-folded resolver output per (team, issue type) so `create-config`, `field-config` and server validation never fold layers per request.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | composite FK -&gt; teams |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | NULL = team-level context without type (lists/columns) |
| `fields` | jsonb | no |  |  | array of resolved fields, ordered by group then sort_key (schema below) |
| `source_map` | jsonb | no |  |  | per field per attribute: `{ "title": {"required_mode":"workspace","is_visible":"team+type"} }` for the "source badge" in the matrix |
| `fields_epoch` | bigint | no |  |  | `config_epochs.fields_epoch` at compute time |
| `etag` | text | no |  |  | sha256 of `fields`; used as HTTP ETag |
| `computed_at` | timestamptz | no | now() |  | no updated_at |

- **PK** (documented): `id`
- **Unique** (workspace_id, team_id, issue_type_id)
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, fields_epoch |  |  | for the stale-row sweeper (rows with epoch &lt; current) |
| ix_effective_field_configs_issue_type_id | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_types) |

- RLS: **tenant** - RLS: tenant
- Retention: rows for removed `team_issue_types` combos deleted by the sweeper
- Events: `config_version.published`
- JSONB columns: `fields`, `source_map`
- Referenced by (1): `field_configs`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `field_change_jobs`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#313-field_change_jobs) (line 435, section 3.13)

**Purpose.** preview + execution record for type conversion and backfill (admin-fields §3).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `field_id` | uuid | no |  | FK -&gt; `custom_field_defs`.id | composite FK -&gt; custom_field_defs |
| `kind` | text | no |  |  | CHECK in (`convert`,`backfill`) |
| `status` | text | no | 'previewed' |  | CHECK in (`previewed`,`queued`,`running`,`completed`,`failed`,`rolled_back`,`expired`,`cancelled`) |
| `params` | jsonb | no |  |  | convert: `{"from_type":"text","to_type":"number","mapping":{"option_map":{"Prod":"&lt;option id&gt;"},"on_fail":"clear" |
| `preview` | jsonb | yes |  |  | `{"total":1240,"convertible":1200,"failing":40,"samples":[{"issue":"DQ-12","value":"abc","reason":"not_a_number"}]}` |
| `processed` | int | no | 0 |  | progress |
| `failed` | int | no | 0 |  | progress |
| `job_id` | uuid | yes |  | FK -&gt; `jobs`.id | -&gt; jobs(id) (06 9.1) |
| `rollback_until` | timestamptz | yes |  |  | convert only; default now()+14 days (D-wfc-5) |
| `requested_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `error` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, field_id) -> `custom_field_defs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, job_id) -> `jobs`(workspace_id, id)
- **FK (inferred)**: (requested_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, field_id, created_at desc |  |  |  |
|  | workspace_id, status |  |  | job monitor |
|  | rollback_until | status='completed' AND kind='convert' |  | for the expiry sweeper |
| ix_field_change_jobs_job_id | workspace_id, job_id | job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (jobs) |

- RLS: **tenant**
- Retention: 1 year
- Events: `field.type_converted`, `field.backfill_completed`, `field.change_failed`
- Permission atoms: `field.convert`, `field.backfill`
- JSONB columns: `params`, `preview`
- Referenced by (2): `field_change_backups`, `field_requirement_exemptions`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `field_change_backups`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#314-field_change_backups) (line 458, section 3.14)

**Purpose.** original values for rollback during the window.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `job_id` | uuid | no |  | PK, FK -&gt; `field_change_jobs`.id | FK -&gt; field_change_jobs ON DELETE CASCADE |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | composite FK -&gt; issues (02) |
| `old_value` | jsonb | yes |  |  | NULL = key was absent |
| `created_at` | timestamptz | no |  |  |  |

- **PK** (documented): `job_id`, `issue_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, job_id) -> `field_change_jobs`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_field_change_backups_issue_id | workspace_id, issue_id |  |  | FK support: parent delete check and the children list of the parent (issues) |

- RLS: **tenant** - RLS tenant
- Retention: deleted when job is `expired`/`rolled_back` (sweeper after `rollback_until`)
- JSONB columns: `old_value`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `field_requirement_exemptions`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#315-field_requirement_exemptions) (line 471, section 3.15)

**Purpose.** backfill strategy `exempt`: existing issues that lack a now-required field are exempt until their next edit of that field/issue.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `field_id` | uuid | no |  | PK, FK -&gt; `custom_field_defs`.id | composite FK -&gt; custom_field_defs (built-in fields: `builtin_key text` column alternative: see below) |
| `builtin_key` | text | yes |  | PK | for built-in fields (then field_id null) |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | composite FK -&gt; issues |
| `job_id` | uuid | no |  | FK -&gt; `field_change_jobs`.id | FK -&gt; field_change_jobs |
| `created_at` | timestamptz | no |  |  |  |

- **PK** (documented): `workspace_id`, `issue_id`, `field_id`, `builtin_key`
- **Unique** (workspace_id, issue_id, field_id, builtin_key)
- **Unique** (gate check: "is this issue exempt for t…)
- **tenant composite FK**: (workspace_id, field_id) -> `custom_field_defs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, job_id) -> `field_change_jobs`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | job_id |  |  | (cleanup). Rule: the row is deleted when the issue's field gets a value or when the issue is next updated via… |
| ix_field_requirement_exemptions_field_id | workspace_id, field_id |  |  | FK support: parent delete check and the children list of the parent (custom_field_defs) |

- RLS: **tenant**
- Retention: unlimited until deleted by the rule; job cancel/rollback deletes by `job_id`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `config_references`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#316-config_references) (line 485, section 3.16)

**Purpose.** generic reference index so deleting/renaming a status, field, option, workflow or type can list what depends on it (status deletion impact, field usage report, publish validation).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `referrer_type` | text | no |  |  | CHECK in (`rule`,`saved_view`,`dashboard_widget`,`webhook`,`issue_template`,`workflow_gate`,`field_config`,`sla_policy`,`team_issue_type`,`macro`,`channel_route`,`blueprint`) |
| `referrer_id` | uuid | no |  |  |  |
| `target_type` | text | no |  |  | CHECK in (`status`,`field`,`field_option`,`workflow`,`issue_type`,`label`) |
| `target_id` | uuid | no |  |  |  |
| `ref_path` | text | no |  |  | JSON pointer inside the referrer (`/conditions/1/status`), `''` if n/a |

- **PK** (documented): `id`
- **Unique** (workspace_id, referrer_type, referrer_id, target_type, target_id, ref_path)
- **Polymorphic ref**: (`referrer_type`, `referrer_id`) -> `rules`, `saved_views`, `dashboard_widgets`, `webhooks`, `issue_templates`, `workflow_gates`, `field_configs`, `sla_policies`, `team_issue_types`, `macros`, `channel_routes`, `blueprints`
- **Polymorphic ref**: (`target_type`, `target_id`) -> `statuses`, `workflows`, `issue_types`, `labels`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, target_type, target_id |  |  | (impact/usage: "who references X") |
|  | workspace_id, referrer_type, referrer_id |  |  | (replace on update, delete on referrer delete) |

- RLS: **tenant** - RLS tenant
- Retention: removed with the referrer; nightly consistency job rebuilds from sources (self-healing)
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `team_role_defaults`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#317-team_role_defaults) (line 504, section 3.17)

**Purpose.** default people for a role field (e.g.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | composite FK -&gt; teams |
| `field_id` | uuid | no |  | FK -&gt; `custom_field_defs`.id | composite FK -&gt; custom_field_defs (must have `is_role_field`) |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | optional per-type override (NULL = all types) |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | composite FK `(workspace_id,user_id) -&gt; workspace_members(workspace_id,user_id)` (01 3.9, unique); NULL = **explicit "no default"** (blocks inheritance from workspace) |
| `sort_key` | text | no |  |  | order for multiuser (first = primary) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (team_id, field_id, issue_type_id, user_id)
- **tenant composite FK**: (workspace_id, field_id) -> `custom_field_defs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | team_id, field_id |  |  | (create-time lookup) |
|  | workspace_id, user_id |  |  | (member removal impact: removed members' defaults are deleted by 01's offboarding hook) |
| ix_team_role_defaults_field_id | workspace_id, field_id |  |  | FK support: parent delete check and the children list of the parent (custom_field_defs) |
| ix_team_role_defaults_issue_type_id | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_types) |

- RLS: **tenant** - RLS tenant
- Events: `team_role_default.updated`
- Permission atoms: `role_field.defaults.manage`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `project_role_defaults`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#318-project_role_defaults) (line 519, section 3.18)

**Purpose.** **Columns of `project_role_defaults`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `project_id` | uuid | no |  | FK -&gt; `projects`.id | FK projects |
| `field_id` | uuid | no |  | FK -&gt; `custom_field_defs`.id | FK `custom_field_defs` (role field) |
| `user_id` | uuid | yes |  | FK -&gt; `users`.id | NULL = explicit "none" (an empty list); FK users |
| `sort_key` | text | no |  |  | collate "C" |
| `created_at` | timestamptz | no | now() |  | (assumed: not stated in the prose) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (project_id, field_id, user_id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, field_id) -> `custom_field_defs`(workspace_id, id) ON DELETE CASCADE
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | project_id, field_id |  |  | resolution at issue create |
|  | workspace_id, user_id |  |  | Resolution at issue create: first level that has **any row** for the field (project -&gt; team+type -&gt; team -&gt; w… |
| ix_project_role_defaults_field_id | workspace_id, field_id |  |  | FK support: parent delete check and the children list of the parent (custom_field_defs) |

- RLS: **tenant**
- Permission atoms: `role_field.defaults.manage`
- Diagram: [Custom fields and field configuration](../er/03-workflow-fields-config-custom-fields.md)

### `terminology`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#319-terminology) (line 549, section 3.19)

**Purpose.** the 14 renameable terms, per language.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `term_key` | text | no |  | PK | CHECK in (`issue`,`sub_issue`,`team`,`project`,`milestone`,`cycle`,`customer`,`label`,`component`,`version`,`workspace`,`status`,`priority`,`resolution`) |
| `language` | text | no |  | PK, FK -&gt; `languages`.code | FK -&gt; languages(code) |
| `singular` | text | no |  |  | 1..60 chars, plain text |
| `plural` | text | no |  |  | 1..60 chars |
| `forms` | jsonb | yes |  |  | optional grammatical forms for languages needing them, `{"genitive":{"singular":"...","plural":"..."}}`; schema v1; unused by default |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `term_key`, `language`
- **FK**: (language) -> `languages`(code)
- **FK (inferred)**: (updated_by_id) -> `users`(id)

- RLS: **tenant**
- Events: `terminology.updated`
- Permission atoms: `workspace.terminology.manage`, `issue_types.name_i18n`
- JSONB columns: `forms`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `blueprints`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#320-blueprints) (line 564, section 3.20)

**Purpose.** identity of a blueprint (built-in, custom, imported).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK, UK | PK |
| `workspace_id` | uuid | yes |  |  | NULL = instance-level (built-in or deployment-bootstrapped) |
| `key` | text | no |  |  | slug; built-ins `software-team`, `support`, `blank` |
| `name_i18n` | jsonb | no |  |  |  |
| `description_i18n` | jsonb | yes |  |  |  |
| `source` | text | no |  |  | CHECK in (`builtin`,`custom`,`imported`,`registry`) |
| `source_url` | text | yes |  |  | registry URL for `registry` |
| `is_builtin` | boolean | no | false |  | CHECK `(is_builtin) = (source='builtin')` |
| `latest_version` | int | no | 1 |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (id)
- **Unique** (workspace_id, key)

- RLS: **tenant-custom** - RLS: instance-row variant (section 3.0)
- Events: `blueprint.created`, `blueprint.exported`, `blueprint.imported`, `blueprint.archived`
- Permission atoms: `blueprint.read`, `blueprint.manage`, `blueprint.export`, `blueprint.import`
- JSONB columns: `name_i18n`, `description_i18n`
- Referenced by (2): `blueprint_versions`, `workspace_blueprint_applications`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `blueprint_versions`

domain `workflow-fields-config` · scope **tenant** · tags: `append-only`  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#321-blueprint_versions) (line 581, section 3.21)

**Purpose.** immutable, versioned content + signature.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | yes |  |  | same as parent blueprint |
| `blueprint_id` | uuid | no |  | FK -&gt; `blueprints`.id | FK -&gt; blueprints(id) |
| `version` | int | no |  |  | monotonically increasing per blueprint |
| `format_version` | int | no |  |  | package format (1) |
| `content` | jsonb | no |  |  | package `content` (schema 5.1) |
| `parts` | text[] | no |  |  | which parts the package contains (`issue_types`,`workflows`,`fields`,`roles`,`terminology`,`notifications`,`templates`,`rules`,`settings`,`sla`,`dashboards`,`security_levels`,`project_templates`,`doc… |
| `min_app_version` | text | yes |  |  | semver |
| `checksum` | text | no |  |  | `sha256:&lt;hex&gt;` of canonical (RFC 8785) JSON of `content` |
| `signature` | text | yes |  |  | base64 Ed25519 over checksum bytes |
| `signing_key_id` | text | yes |  | FK -&gt; `blueprint_trusted_keys`.key_id | FK -&gt; blueprint_trusted_keys(key_id) |
| `changelog` | text | yes |  |  |  |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no |  |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (blueprint_id, version)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, blueprint_id) -> `blueprints`(workspace_id, id)
- **FK**: (signing_key_id) -> `blueprint_trusted_keys`(key_id)
- **FK (inferred)**: (created_by_id) -> `users`(id)
- **CHECK** `octet_length(content::text) &lt;= 2_000_000`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_blueprint_versions_signing_key_id | workspace_id, signing_key_id | signing_key_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (blueprint_trusted_keys) |

- RLS: **tenant**
- Retention: all versions kept (small); custom blueprints' versions deletable with the blueprint
- Events: `blueprint.created`
- JSONB columns: `content`
- Referenced by (1): `workspace_blueprint_applications`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `blueprint_trusted_keys`

domain `workflow-fields-config` · scope **instance** · tags: `instance-level`  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#322-blueprint_trusted_keys-instance-level) (line 603, section 3.22)

**Purpose.** . Product key seeded by migration; instance admin may add keys for partner registries.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key_id` | text | no |  | PK | PK |
| `label` | text | no |  |  | (nullability assumed) |
| `public_key` | text | no |  |  | base64 Ed25519 |
| `is_builtin` | boolean | no | false |  | (default assumed) |
| `revoked_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `key_id`

- RLS: **none** - RLS: none (instance-level; tenants have SELECT only)
- Referenced by (1): `blueprint_versions`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `workspace_blueprint_applications`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#323-workspace_blueprint_applications) (line 621, section 3.23)

**Purpose.** apply log; also the "remembered `blueprint_id@version`" for update hints.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `blueprint_id` | uuid | no |  | FK -&gt; `blueprints`.id | FK -&gt; blueprints(id) |
| `blueprint_version_id` | uuid | no |  | FK -&gt; `blueprint_versions`.id | FK -&gt; blueprint_versions(id) |
| `mode` | text | no |  |  | CHECK in (`creation`,`additive`) (catalogue `blueprint.applied.mode`) |
| `status` | text | no | 'applied' |  | CHECK in (`previewed`,`applied`,`failed`,`reverted`) |
| `selections` | jsonb | no | '{}' |  | which merge items the admin ticked + target team ids: `{"team_ids":["..."],"overwrite":["workflow:software/status:in_progress"],"parts":[...]}` |
| `merge_report` | jsonb | no |  |  | schema 5.1.2 (added/changed/skipped/conflicts/forbidden) |
| `draft_id` | uuid | yes |  | FK -&gt; `config_drafts`.id | FK -&gt; config_drafts (additive applies are staged as a draft, `domain='blueprint'`) |
| `config_version_ids` | uuid[] | no | '{}' |  | versions created by this application |
| `applied_by_id` | uuid | yes |  | FK -&gt; `users`.id? | NULL when applied at workspace bootstrap |
| `applied_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, blueprint_id) -> `blueprints`(workspace_id, id)
- **tenant composite FK**: (workspace_id, blueprint_version_id) -> `blueprint_versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, draft_id) -> `config_drafts`(workspace_id, id)
- **FK (inferred)**: (applied_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, applied_at desc |  |  | (history page) |
|  | workspace_id, blueprint_id, applied_at desc |  |  | (newer-version check) |
| ix_workspace_blueprint_applications_blueprint_version_id | workspace_id, blueprint_version_id |  |  | FK support: parent delete check and the children list of the parent (blueprint_versions) |
| ix_workspace_blueprint_applications_draft_id | workspace_id, draft_id | draft_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (config_drafts) |

- RLS: **tenant**
- Retention: forever (audit).
- Events: `blueprint.applied`, `blueprint.apply_failed`, `blueprint.update_available`
- Permission atoms: `blueprint.apply`
- JSONB columns: `selections`, `merge_report`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `branding`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#324-branding) (line 644, section 3.24)

**Purpose.** per-scope branding; attribute-level inheritance instance -&gt; workspace (NULL = inherit).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `scope` | text | no |  |  | CHECK in (`instance`,`workspace`); `(scope='instance') = (workspace_id IS NULL)` |
| `workspace_id` | uuid | yes |  |  | unique (one row per workspace); single instance row (`unique (scope) WHERE scope='instance'`) |
| `app_name` | text | yes |  |  | product name shown in header/emails |
| `logo_file_id` | uuid | yes |  | FK -&gt; `files`.id | composite FK -&gt; files (02) for workspace rows |
| `logo_dark_file_id` | uuid | yes |  | FK -&gt; `files`.id | composite FK -&gt; files (02) for workspace rows |
| `favicon_file_id` | uuid | yes |  | FK -&gt; `files`.id | composite FK -&gt; files (02) for workspace rows |
| `logo_url` | text | yes |  |  | used by the instance row |
| `logo_dark_url` | text | yes |  |  | used by the instance row |
| `favicon_url` | text | yes |  |  | used by the instance row |
| `accent_color` | text | yes |  |  | `#RRGGBB` |
| `tokens` | jsonb | yes |  |  | theme tokens (schema below) |
| `allow_follow_host_theme` | boolean | yes |  |  | host theme may win (R2.3) |
| `email_templates` | jsonb | yes |  |  | schema below |
| `footer_i18n` | jsonb | yes |  |  | `{"en":"© Acme ..."}` customer-facing footer |
| `legal_i18n` | jsonb | yes |  |  | `{"en":{"terms_url":"..","privacy_url":"..","text":".."}}` |
| `contrast_report` | jsonb | yes |  |  | last contrast-check result `{"min_ratio":4.7,"failing":[]}` |
| `version` | int | no |  |  | 1 |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, favicon_file_id) -> `files`(workspace_id, id)
- **tenant composite FK**: (workspace_id, logo_dark_file_id) -> `files`(workspace_id, id)
- **tenant composite FK**: (workspace_id, logo_file_id) -> `files`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_branding_favicon_file_id | workspace_id, favicon_file_id | favicon_file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |
| ix_branding_logo_dark_file_id | workspace_id, logo_dark_file_id | logo_dark_file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |
| ix_branding_logo_file_id | workspace_id, logo_file_id | logo_file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |

- RLS: **tenant-custom** - RLS: instance-row variant
- Events: `branding.updated`
- Permission atoms: `workspace.branding.manage`, `instance.settings.manage`
- JSONB columns: `tokens`, `email_templates`, `footer_i18n`, `legal_i18n`, `contrast_report`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `custom_domains`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#325-custom_domains) (line 669, section 3.25)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `hostname` | citext | no |  | UK | lower-case FQDN, CHECK format |
| `purpose` | text | no | 'app' |  | CHECK in (`app`,`customer_links`,`email`) |
| `verification_method` | text | no | 'txt' |  | CHECK in (`txt`,`cname`) |
| `verification_token` | text | no |  |  | random 32 bytes base64url; TXT record `_draqen-verify.&lt;host&gt;` |
| `status` | text | no | 'pending' |  | CHECK in (`pending`,`verified`,`cert_pending`,`active`,`failed`,`disabled`) |
| `last_check_at` | timestamptz | yes |  |  |  |
| `verified_at` | timestamptz | yes |  |  |  |
| `failure_reason` | text | yes |  |  |  |
| `certificate_arn` | text | yes |  |  | ACM/CloudFront managed cert reference |
| `cors_allowed` | boolean | no | true |  | adds the host to the per-workspace CORS allow-list when `active` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (hostname)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | workspace_id, status |  |  |  |
|  | status, last_check_at | status IN ('pending','cert_pending') |  | for the verification poller (retry 5 min x 24 h, then `failed`) |

- RLS: **tenant-custom** - RLS hides other tenants' rows, request routing resolves a host with `SECURITY DEFINER` function `resolve_custom_domain(hostname) -&gt; (workspace_id, purpose)` returning only active rows
- Events: `workspace_domain.verified`, `workspace_domain.added`, `workspace_domain.activated`, `workspace_domain.removed`
- Permission atoms: `workspace.domain.manage`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `workspace_regional`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#326-workspace_regional) (line 687, section 3.26)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (one row per workspace); FK |
| `default_language` | text | no | 'en' | FK -&gt; `languages`.code | FK -&gt; languages(code); must be enabled in `workspace_languages` (trigger) |
| `timezone` | text | no | 'UTC' |  | IANA name, CHECK against `pg_timezone_names` via trigger |
| `formats` | jsonb | no | see below |  |  |
| `first_weekday` | smallint | no | 1 |  | CHECK 0..6 (0=Sunday) |
| `working_days` | smallint[] | no | '{1,2,3,4,5}' |  | CHECK subset 0..6 |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`
- **FK**: (default_language) -> `languages`(code)

- RLS: **tenant**
- Events: `regional.updated`
- Permission atoms: `workspace.regional.manage`
- JSONB columns: `formats`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `languages`

domain `workflow-fields-config` · scope **instance** · tags: `instance-level`  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#327-languages-instance-level) (line 702, section 3.27)

**Purpose.** **Columns of `languages`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `code` | text | no |  | PK | PK; BCP 47 (`en`, `es`, `pt-BR`, `ar`) |
| `name_en` | text | no |  |  |  |
| `name_native` | text | no |  |  |  |
| `rtl` | boolean | no | false |  |  |
| `is_enabled` | boolean | no | true |  | instance admin can disable a language |
| `fallback_code` | text | yes |  | FK -&gt; `languages`.code | FK languages(code); e.g. `pt-BR` -&gt; `pt` -&gt; `en` |
| `catalog_version` | text | no |  |  | (nullability assumed) |
| `completeness_pct` | smallint | no | 0 |  | (default assumed) |
| `sort_key` | text | no |  |  | collate "C" |

- **PK** (documented): `code`
- **FK**: (fallback_code) -> `languages`(code)

- RLS: **none** - RLS: none (read-only grant to app role)
- Referenced by (11): `canned_response_translations`, `canned_responses`, `csat_surveys`, `customer_contacts`, `email_templates`, `languages`, `terminology`, `ui_string_overrides`, `user_prefs`, `workspace_languages`, `workspace_regional`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `workspace_languages`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#328-workspace_languages) (line 725, section 3.28)

**Purpose.** **Columns of `workspace_languages`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `language_code` | text | no |  | PK, FK -&gt; `languages`.code | PK (part 2); FK `languages(code)` |
| `is_enabled` | boolean | no | true |  |  |
| `sort_key` | text | no |  |  | collate "C" |

- **PK** (documented): `workspace_id`, `language_code`
- **FK**: (language_code) -> `languages`(code)

- RLS: **tenant**
- Events: `regional.updated`
- Permission atoms: `workspace.regional.manage`
- Diagram: [Terminology, blueprints, branding, regional](../er/03-workflow-fields-config-blueprints-branding.md)

### `setting_defs`

domain `workflow-fields-config` · scope **instance** · tags: `instance-level`  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#329-setting_defs-instance-level-registry-mirror) (line 747, section 3.29)

**Purpose.** the **key registry**. Source of truth is code (`internal/settings/registry/*.json`, embedded); a boot/migration step upserts it into this table so the DB can FK-validate `settings.key`, the admin API can introspect, and BI can join.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | PK, dotted lower-case (`csat.enabled`) |
| `category` | text | no |  |  | UI grouping (`service_desk`,`workflow`,`comments`,`shell`,`limits`,`prefs`...) |
| `value_type` | text | no |  |  | CHECK in (`bool`,`int`,`string`,`enum`,`json`,`uuid_ref`) |
| `json_schema` | jsonb | no |  |  | JSON Schema of the value |
| `default_value` | jsonb | no |  |  | the code default (last link of the chain) |
| `scopes` | text[] | no |  |  | allowed scope types: subset of (`workspace`,`team`,`project`,`role`,`user`) |
| `inherit_group` | text | yes |  |  | sub-team inheritance group; names the toggle **setting key** `team.inherit.&lt;group&gt;` (bool, scope `team`, default true; 01 3.12.1 has no column, D-wfc-6): `workflow`,`cycles`,`labels`,`templates`,`sla… |
| `lockable` | boolean | no | true |  | higher scope may lock lower scopes |
| `writer` | text | no | 'workspace_admin' |  | CHECK in (`workspace_admin`,`instance_admin`); `instance_admin` keys can be written only with `instance.settings.manage` (workspace admins get `403 setting_instance_only`); Nov 17 |
| `affects_authz` | boolean | no | false |  | a write bumps `workspaces.authz_version` (01 trigger) because the authorizer reads the key from its snapshot; Nov 17 |
| `min_plan` | text | yes |  |  | entitlement gate |
| `feature_key` | text | yes |  |  | entitlement gate |
| `is_sensitive` | boolean | no | false |  | changes are audit-logged at `security` level |
| `instance_max` | jsonb | yes |  |  | hard cap set by instance config, e.g. `{"max":104857600}` |
| `since_version` | text | ? |  |  |  |
| `deprecated_at` | timestamptz | ? |  |  |  |

- **PK** (documented): `key`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | category |  |  |  |

- RLS: **none**
- Retention: keys never dropped; `deprecated_at` set
- JSONB columns: `json_schema`, `default_value`, `instance_max`
- Referenced by (1): `settings`
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)

### `settings`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#330-settings) (line 987, section 3.30)

**Purpose.** stored overrides.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `scope_type` | text | no |  |  | CHECK in (`workspace`,`team`,`project`,`role`,`user`) (`project` added Nov 17 for `service_desk.email.sender_name_mode`) |
| `scope_id` | uuid | no |  |  | workspace id / team id / role id / user id; for `workspace` equals `workspace_id` |
| `key` | text | no |  | FK -&gt; `setting_defs`.key | FK -&gt; setting_defs(key) |
| `value` | jsonb | no |  |  | validated against `setting_defs.json_schema` (service; trigger rechecks type class) |
| `is_locked` | boolean | no | false |  | when true, lower scopes can neither read an override nor write one |
| `locked_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `version` | int | no | 1 |  |  |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, scope_type, scope_id, key)
- **Unique** (point lookup per scope/key)
- **FK**: (key) -> `setting_defs`(key)
- **FK (inferred)**: (locked_by_id) -> `users`(id)
- **FK (inferred)**: (updated_by_id) -> `users`(id)
- **Polymorphic ref**: (`scope_type`, `scope_id`) -> `workspaces`, `teams`, `projects`, `roles`, `users`
- **CHECK** `scope_type='workspace' → scope_id=workspace_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope_type, scope_id |  |  | (load all settings of a team/user, the hot path for `GET /v1/teams/{id}/settings`) |
|  | workspace_id, key |  |  | (find all overrides of a key, e.g. before changing a default) |

- RLS: **tenant** - RLS tenant
- Retention: forever; history through `audit_log`
- Events: `setting.updated`, `setting.locked`, `setting.unlocked`, `setting.updated.scope_type`, `workspace.settings.edit`, `team.settings.<area>.edit`, `team.settings.workflow.edit`, `team.settings.cycles.edit`, `team.settings.triage.edit`, `team.settings.estimates.edit`, `team.settings.servicedesk.edit`, `team.settings.collaboration.edit`, `team.settings.git.edit`, `issues.list` ...
- JSONB columns: `value`
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)

### `config_epochs`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#331-config_epochs) (line 1008, section 3.31)

**Purpose.** monotonic counters per workspace for cache invalidation and ETags (clients and server).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK; FK `workspaces(id)` ON DELETE CASCADE (one row per workspace) |
| `fields_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `workflow_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `terminology_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `settings_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `branding_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `regional_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `roles_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `rules_epoch` | bigint | no | 1 |  | bumped by `config.bump(ws, kind)` |
| `updated_at` | timestamptz | no | now() |  | trigger |

- **PK** (documented): `workspace_id`

- RLS: **tenant** - RLS tenant policy
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)

### `config_drafts`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#332-config_drafts) (line 1024, section 3.32)

**Purpose.** one editable, validated working copy of a configuration subject; publish applies it atomically.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `domain` | text | no |  |  | CHECK in (`workflow`,`fields`,`roles`,`rules`,`blueprint`) (R23) |
| `subject_id` | uuid | yes |  |  | workflow id for `workflow`; `rules.id` for `rules`; blueprint application id for `blueprint`; NULL for `fields`, `roles` |
| `title` | text | yes |  |  | optional label |
| `document` | jsonb | no |  |  | full proposed snapshot (schemas 5.4) |
| `base_version` | int | no | 0 |  | `config_versions.version` the draft started from; publish fails (409) if live version differs, unless rebased |
| `status` | text | no | 'open' |  | CHECK in (`open`,`publishing`,`published`,`discarded`,`conflicted`) |
| `validation` | jsonb | yes |  |  | latest validation result (schema below) |
| `validated_at` | timestamptz | yes |  |  |  |
| `published_version_id` | uuid | yes |  | FK -&gt; `config_versions`.id | FK -&gt; config_versions |
| `version` | int | no | 1 |  | optimistic concurrency for editors |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `updated_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `published_at` | timestamptz | yes |  |  |  |
| `discarded_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, domain, subject_id)
- **tenant composite FK**: (workspace_id, published_version_id) -> `config_versions`(workspace_id, id)
- **FK (inferred)**: (created_by_id) -> `users`(id)
- **FK (inferred)**: (updated_by_id) -> `users`(id)
- **CHECK** `octet_length(document::text) &lt;= 5_000_000`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status, updated_at desc |  |  | (drafts list/banner "draft in progress") |
|  | workspace_id, base_version |  |  |  |
| ix_config_drafts_published_version_id | workspace_id, published_version_id | published_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (config_versions) |

- RLS: **tenant** - RLS tenant
- Retention: published/discarded drafts purged after 30 days (versions persist)
- Events: `config_draft.discarded`
- Permission atoms: `workflow.edit`, `workflow.transitions.edit`, `gate.manage`, `field.config.edit`, `field.definition.manage`, `config.version.read`, `workflow.publish`, `field.config.publish`
- JSONB columns: `document`, `validation`
- Referenced by (1): `workspace_blueprint_applications`
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)

### `config_versions`

domain `workflow-fields-config` · scope **tenant** · tags: `append-only`  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#333-config_versions) (line 1057, section 3.33)

**Purpose.** immutable published snapshots; basis for diff and restore.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `domain` | text | no |  |  | same enum as drafts minus `blueprint` |
| `subject_id` | uuid | yes |  |  |  |
| `version` | int | no |  |  | 1..n per (domain, subject) |
| `snapshot` | jsonb | no |  |  | full state after publish (schemas 5.4); gzip-compressed by TOAST |
| `diff` | jsonb | yes |  |  | RFC 6902 JSON Patch from previous version (for the diff viewer; recomputable) |
| `source` | text | no | 'publish' |  | CHECK in (`publish`,`restore`,`blueprint`,`import`,`system`,`autopublish`) |
| `restored_from_version` | int | yes |  |  |  |
| `comment` | text | yes |  |  | publish note |
| `checksum` | text | no |  |  | sha256 of snapshot |
| `published_by_type` | text | ? |  |  |  |
| `published_by_id` | uuid | ? |  |  |  |
| `published_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, domain, subject_id, version)
- **Polymorphic ref**: (`published_by_type`, `published_by_id`) (targets not stated)

- RLS: **tenant** - RLS tenant
- Retention: keep last 50 versions per subject plus anything &lt; 12 months old; older ones pruned (snapshots only; `audit_log` keeps the fact)
- Events: `config_version.published`, `config_version.restored`, `workflow.updated`, `status.*`, `gate.*`, `field.*`, `field_config.updated`, `issue_type.team_*`
- Permission atoms: `config.version.read`, `config.version.restore`, `workspace.config_changed`
- JSONB columns: `snapshot`, `diff`
- Referenced by (2): `config_drafts`, `rules`
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)

### `user_prefs`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#334-user_prefs) (line 1082, section 3.34)

**Purpose.** personal preferences per workspace (`NULL` column = inherit workspace default setting `prefs.default.&lt;name&gt;`, then code default).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK part |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.id | PK part; composite FK `(workspace_id, user_id) -&gt; workspace_members` |
| `theme` | text | yes |  |  | CHECK in (`light`,`dark`,`system`,`host`) (N4 a, Nov 20: `custom` removed; `system` = follow the OS colour scheme, `host` = follow the embedding host app). Extension path for user custom themes: see … |
| `custom_theme` | jsonb | yes |  |  | **Reserved, unused in v1**: always NULL, not exposed in the API UI, rejected by the service while `ui.user_custom_themes` is off. Shape when enabled: token map as `branding.tokens` |
| `density` | text | yes |  |  | CHECK in (`compact`,`comfortable`); NULL = compact for internal, comfortable for customers |
| `font_size` | text | yes |  |  | CHECK in (`small`,`medium`,`large`) |
| `ui_language` | text | yes |  | FK -&gt; `languages`.code | FK languages |
| `timezone` | text | yes |  |  | IANA |
| `date_format` | text | yes |  |  | same enums as `workspace_regional.formats` |
| `time_format` | text | yes |  |  | same enums as `workspace_regional.formats` |
| `number_format` | text | yes |  |  | same enums as `workspace_regional.formats` |
| `first_weekday` | smallint | yes |  |  | 0..6 |
| `pointer_cursor` | boolean | yes |  |  | accessibility/appearance |
| `underline_links` | boolean | yes |  |  | accessibility/appearance |
| `reduce_motion` | boolean | yes |  |  | accessibility/appearance |
| `high_contrast` | boolean | yes |  |  | accessibility/appearance |
| `larger_targets` | boolean | yes |  |  | accessibility/appearance |
| `focus_ring` | text | yes |  |  | CHECK in (`default`,`strong`) |
| `disable_single_key_shortcuts` | boolean | yes |  |  |  |
| `shortcut_overrides` | jsonb | no | '{}' |  | `{"v":1,"bindings":{"issue.create":"c"}}`; ids from `shortcuts.json`; max 200 keys |
| `default_home` | text | yes |  |  | CHECK in (`inbox`,`my_issues`,`home`,`team`,`dashboard`,`saved_view`,`my_tickets`) (F09: `home` = the Home dashboard of `home_layout`, `my_tickets` = customer default) |
| `default_home_ref_id` | uuid | yes |  |  | when `default_home` is `team`: `teams.id` (01), `dashboard`: `dashboards.id` (04 11.1), `saved_view`: `saved_views.id` (04 9.1); polymorphic, no FK; validated by service and nulled by 01/04 on delete… |
| `auto_assign_on_create` | boolean | yes |  |  |  |
| `auto_assign_on_start` | boolean | yes |  |  |  |
| `comment_submit_key` | text | yes |  |  | CHECK in (`enter`,`mod_enter`) |
| `emoji_conversion` | boolean | yes |  |  |  |
| `open_links_same_tab` | boolean | yes |  |  |  |
| `remember_last_type_team` | boolean | yes |  |  |  |
| `default_issue_layout` | text | yes |  |  | CHECK in (`list`,`board`,`timeline`,`table`) |
| `translate_mode` | text | yes |  |  | CHECK in (`off`,`on_demand`,`auto`) |
| `translate_to` | text | yes |  | FK -&gt; `languages`.code | FK languages |
| `show_original` | boolean | yes |  |  |  |
| `shell_layout` | jsonb | no | '{}' |  | schema below |
| `home_layout` | jsonb | no | '{}' |  | F09: per-user Home widgets, schema `home_layout_v1` (owned by F09 5.2: `{"v":1,"widgets":[...]}`, max 32 KB, unknown widget ids ignored at render and stripped on save). `{}` = inherit setting `home.l… |
| `my_issues_state` | jsonb | no | '{}' |  | F09: per-tab display/filter of My issues, `{"v":1,"tabs":{"assigned":{"filter":{},"display":{...},"show_closed":false}},"last_tab":"assigned"}`; `display` validates against 04 9.8 v1, `filter` agains… |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `user_id`
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)
- **FK**: (ui_language) -> `languages`(code)
- **FK**: (translate_to) -> `languages`(code)
- **CHECK** `or moves to a 'themes' lookup table with an FK`

- RLS: **tenant** - RLS tenant; additionally the API only lets a user read/write own row (service; admins cannot read other users' prefs except `shell_layout` reset)
- Events: `user_prefs.updated`
- Permission atoms: `workspace.settings.edit`
- JSONB columns: `custom_theme`, `shortcut_overrides`, `shell_layout`, `home_layout`, `my_issues_state`
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)

### `ui_string_overrides`

domain `workflow-fields-config` · scope **tenant**  
Source: [`03-workflow-fields-config.md`](../../data-model/03-workflow-fields-config.md#335-ui_string_overrides-internal-use-only) (line 1130, section 3.35)

**Purpose.** our own support/white-label overrides of catalogue strings. **Not exposed** in admin UI, API or blueprints.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `key` | text | no |  | PK | catalogue key (`nav.inbox`), must exist in the shipped catalogue (CI check) |
| `language` | text | no |  | PK, FK -&gt; `languages`.code | FK languages |
| `value` | text | no |  |  | ICU MessageFormat, validated parse, max 500 chars |
| `reason` | text | yes |  |  | support ticket reference |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id? | instance admin |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `key`, `language`
- **FK**: (language) -> `languages`(code)
- **FK (inferred)**: (created_by_id) -> `users`(id)

- RLS: **tenant** - RLS tenant for SELECT; INSERT/UPDATE/DELETE only by instance-admin DB role (no tenant write policy)
- Permission atoms: `instance.settings.manage`
- Diagram: [Settings, drafts, versions, preferences](../er/03-workflow-fields-config-settings-config.md)
