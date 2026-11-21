# UI: Admin / Workflows, statuses, issue types (reviewed)

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: `11-data-model.md` 3.2, 3.17, 6.7; `09-automation-rules-and-loops.md`; ADR-008.

## 1. Concepts
- **Issue types** are defined at workspace level (name, plural, icon, colour, level, allowed parent/child) and **enabled per team**.
- **Workflows** are named sets of statuses (+ transitions). A team has a default workflow; each enabled issue type in that team can use its own workflow (e.g. Bug -> Software workflow, Support request -> Support workflow).
- **Statuses** have name (per language), category (triage/backlog/unstarted/started/completed/canceled), colour, SLA-pause flag, sort order.

## 2. Pages
| Page | Content |
|---|---|
| Issue types | Workspace list; create/edit/archive; hierarchy rules (allowed children); icon/colour; per-type default template and field set link |
| Workflows | List of workflows; usage counts (teams, types, issues) |
| Workflow editor (list first) | Statuses grouped by category with drag reorder, rename, colour, SLA-pause toggle, default status, "Duplicate" status marker; transition matrix (from rows x to columns) shown when the team is in strict mode; per-transition panel: allowed roles/groups, gates (required fields, role, PR merged), required comment; graph view later |
| Team workflow settings | Team default workflow, per issue type workflow mapping, transition mode (free/strict), triage on/off, duplicate behaviour |
| Status visibility | Per team: hide a status from the whole team, or from roles/groups (e.g. developers, support agents) |

## 3. Behaviour
- **Draft and publish** (decided; scope per F06: workflow document only, issue types, team enablement and status visibility are immediate): edits stay in a draft with diff; validation lists problems (unmapped issues, unreachable statuses, missing default, strict mode without transitions); publish creates a version, audit entry, and applies atomically.
- **Delete/archive status** requires choosing a **replacement per category**; shows affected issue count; runs as an audited batch job; rules, gates and views referencing the status are listed and must be updated or auto-remapped.
- **Hidden statuses:** hidden from pickers/columns/filters for the chosen scope; issues in a hidden status remain viewable by users who can see the issue (shown read-only label "status hidden for your role").
- **Changing an issue's type** to one with a different workflow opens a mapping dialog (by category, proposal pre-filled).
- Status changes in free mode are open to all by default; restrictions come from transition permissions and gates (R7.6).
- Blueprints seed: **Software team** (Triage, Backlog, Todo, In Progress, In Review, Done, Canceled, Duplicate) and **Support** (New, Open, Waiting on customer [pauses SLA], In progress, Resolved, Closed), plus Blank.

## 4. API
Owned by F06 (`features/F06-workflow-fields-gates.md` section 4.1; F06 wins). **Immediate (not in the workflow draft):** issue types (`GET/POST /v1/issue-types`, `PATCH /v1/issue-types/{id}`, `archive|restore`), team enablement and workflow binding (`GET/PUT /v1/teams/{id}/issue-types`, rebind with issues needs `status_mapping`), status visibility (`GET/PUT /v1/statuses/{id}/visibility`). **Draft and publish (workflow, statuses, transitions, ACL, gates, SLA pause):** `GET/POST /v1/workflows`, `GET /v1/workflows/{id}?include=draft`, `PATCH /v1/workflows/{id}` (typed ops applied to the draft; below Plus it auto-publishes), `POST /v1/workflows/{id}/validate|publish`, `DELETE /v1/workflows/{id}/draft`, `GET /v1/workflows/{id}/versions`, `POST .../versions/{number}/restore`, `GET /v1/workflows/{id}/status-mapping?to=`, `GET /v1/gate-types`. **Status deletion:** `POST /v1/statuses/{id}/delete-plan`, `GET /v1/status-deletion-plans/{id}`, `POST .../execute|cancel`. **Consumers:** `GET /v1/teams/{id}/transitions?type=&from_status_id=`. Gate override and retry use `PATCH /v1/issues/{id}` with `gate_override` and `comment` (no separate override endpoint).

## 5. Keyboard and accessibility
Drag reorder also via `Alt+Up/Down`; matrix navigable with arrows; screen-reader labels for allowed/denied cells.

## 6. Decisions (Nov 16)
Statuses are copied (distinct ids) when a workflow is cloned; max 30 statuses per workflow. Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Group, Status, Workflow, IssueType, Label, Component, CustomFieldDef, FieldConfig, Setting, Branding, Terminology are synced metadata: after an admin change the delta refreshes them (config epochs), the admin page does not write them locally |
| On demand / RTK Query | admin lists and editors are server-driven RTK Query endpoints (`api` in `defineFeature`); drafts, publish and impact previews are server calls |
| Mutations | admin saves are online-only (not queued), with the effective value and source taken from the response |
| Server fallback | server only |
