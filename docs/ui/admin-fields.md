# UI: Admin / Fields configuration (reviewed)

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: `11-data-model.md` 3.3, 3.15, 6.8; `ui/issue-detail.md` section 2; `ui/issue-create.md`.

## 1. Field catalogue page
List of all fields: built-in (title, description, acceptance criteria, resolution notes, resolution, priority, assignees, reporter, labels, components, project, milestone, cycle, parent, estimate, original/remaining/spent time, due date, start date, affects/fix versions, environment...), role fields (Developer, Dev lead, Product lead...), and custom fields (text, number, date, checkbox, url, select, multiselect, user, multiuser, issue_ref, project_ref, file). Create custom field: key (immutable slug), type, options (select), allowed roles/groups (user fields), validation (min/max, regex), default.

## 2. Configuration matrix (decided)
Rows = fields. Scope selector at top: **Workspace default -> Team -> Issue type -> Team + type** (layered overrides; each cell shows effective value and source badge; edit at the selected layer; "reset to inherited").
| Column | Values |
|---|---|
| Visible | yes / no (staff) |
| Required mode | never / on create / on transition to... (pick statuses or categories) / always |
| Customer visible | yes / no |
| Customer editable | never / until triaged / always |
| Edit permission | anyone who can edit the issue / specific roles or groups |
| Label and help text | per language, with fallback language |
| Default value | static, current user, team default, from project/team role defaults |
| Position and group | order and group in form/sidebar (drag) |
| Placement | create form, issue sidebar, list default column, board card |
Row actions: archive, change type, usage report, duplicate config to another scope. Live preview pane shows the create form and issue sidebar for the selected scope and a chosen role (incl. customer).

## 3. Lifecycle tools (decided)
| Tool | Behaviour |
|---|---|
| Archive | Hides field from forms/filters/columns; data kept; restorable; API still returns it with `archived` flag for integrations |
| Change type | Compatibility table (text->number needs parseable values...), preview of rows that would fail, conversion job with audit, rollback window |
| Backfill when required | When making a field required (create or transition), offer: set a value on existing issues matching a filter, or exempt existing issues until next edit, or block publish until resolved; progress job |
| Usage report | Issues with a value, rules/gates, saved views, dashboards, webhooks, templates that reference the field |

## 4. Draft and publish
**Scope of the draft (F06 wins):** only the field **configuration matrix** (`field_configs`) and backfills are a draft. **Custom field definitions and options (create, rename, options, archive) apply immediately** (inert until configured; hidden by default) and are not shown in the draft diff. On plans without `draft_publish` (Free/Pro) matrix edits also apply at once ("Save", no Publish). Matrix edits are a draft (decided); diff, validation (required field without default on create flow, fields hidden but required, customer-editable without customer-visible), publish creates version with restore; effective-config cache invalidated by event.

## 5. How the config is consumed
`GET /v1/teams/{id}/create-config?type=` and `GET /v1/issues/{id}/field-config` return the resolved list for the current user (visibility, required, labels, defaults, permissions). Server validation uses the same resolver on create/update/transition (gates), imports, API. UI never decides on its own.

## 6. API
Owned by F06 (`features/F06-workflow-fields-gates.md` section 4.1): definitions (immediate): `GET/POST /v1/fields`, `GET/PATCH /v1/fields/{id}`, `PUT /v1/fields/{id}/options`, `POST /v1/fields/{id}/archive|restore`, `GET /v1/fields/{id}/usage`; conversion and backfill (jobs): `POST /v1/fields/{id}/convert-preview|convert|backfill`, `GET /v1/field-change-jobs/{id}`, `POST .../rollback|cancel`; matrix (draft): `GET /v1/field-configs?scope=&team_id=&issue_type_id=`, `PUT /v1/field-configs` (draft cells at one scope), `POST /v1/field-configs/validate|publish`, `DELETE /v1/field-configs/draft`, `GET /v1/field-configs/versions`, `POST /v1/field-configs/versions/{number}/restore`, `GET /v1/field-configs/role-access`; consumption: `GET /v1/teams/{id}/create-config?type=`, `GET /v1/issues/{id}/field-config`, `GET/PUT /v1/teams/{id}/role-defaults`.

## 7. Decisions (Nov 16)
Max 200 custom fields per workspace (plan-limited); `sensitive` flag deferred. Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Group, Status, Workflow, IssueType, Label, Component, CustomFieldDef, FieldConfig, Setting, Branding, Terminology are synced metadata: after an admin change the delta refreshes them (config epochs), the admin page does not write them locally |
| On demand / RTK Query | admin lists and editors are server-driven RTK Query endpoints (`api` in `defineFeature`); drafts, publish and impact previews are server calls |
| Mutations | admin saves are online-only (not queued), with the effective value and source taken from the response |
| Server fallback | server only |
