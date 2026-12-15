# F10 Projects and Roadmap

Status: draft (conventions v2)
Phase: 2 (launch scope)     Priority: P1     Stream: S2 (schema) + S6 (planning pages), UI unit U3
Depends on: F-identity/authz (01), F-issues (02), F-fields (03), F-rules (06), share-link resolver (04 14.1), sync engine F26     Blocks: F-cycles (shares `planning` module), F-releases (reads `projects`), F-customer-portal (reads `customer_visible` projects)

## 1. Summary and scope

Projects are cross-team deliverables with status, health, dates, lead, progress, milestones, updates, dependencies, resources, members, labels, templates and custom fields. The roadmap is a timeline of projects with filters, drag-to-reschedule, dependency arrows, zoom, export and token share links.

**In scope (launch)**
- Projects: list (group, filter, columns, saved views via F12 `entity_type=project`, favorites, inline pickers, create), detail tabs Overview, Issues, Updates, Documents (tab shell; content from F-docs), Dependencies, Graph, Settings.
- Status (category-based since PST-1; the earlier fixed set of six is superseded, see the reading note below), health (3, manual in updates, optional auto-suggest), progress (count or estimate, scope-change aware), burn-up graph from `project_snapshots`, priority, project labels, many teams per project.
- Dependencies (blocks/blocked by, cycle rejection, date-conflict warning), templates (milestones, issues, role defaults, documents, disabled reminder rule), updates (feed, mentions, subscribers, reminders OFF by default), resources, members, role-field defaults (`project_role_defaults`), milestones.
- Project custom fields (entity_type `project`; values in `projects.custom`).
- Roadmap: timeline, filters, drag dates, dependency arrows, today line, milestone markers, zoom month/quarter/year, export CSV and PNG, share link (token, expiry, revocable, optional customer-org restriction, hide-fields, guest principal).
- Project-level permissions (scope `project` role assignments, `own_only`, visibility) and rule delegation hooks (section 2.2, RULE-41..44).

**Batch 27 scope additions (Nov 24 2026):** (1) **Initiatives** are in scope: workspace-level groups of projects with owner, target date, health and updates, off by default (`planning.initiatives_enabled`), tier GA and counted (owner-approved); tables `initiatives`, `initiative_updates` and (since Dec 3 2026) the join table `initiative_projects` (`data-model/04` 5.13, 5.14, 5.16; there is no `projects.initiative_id` column in production, owner-approved Dec 3 2026, W1B7-O6); pages in `ui/planning.md` 4a.1; units U-F10-34 to U-F10-44. **Amended Dec 2 2026 (owner-approved Dec 2 2026, W1B7-O1): initiatives allow multiple parents** (sub-initiatives, up to five levels, a directed acyclic graph) through table `initiative_relations` (`data-model/04` 5.15); API section 4.1, rules RULE-63..70, units U-F10-47 to U-F10-51 and amendments of U-F10-34/36/38/39/40/43/44; the earlier "flat" wording is superseded (ADR-015 section 13). **Amended Dec 3 2026 (owner-approved Dec 3 2026, W1B7-Q1, adopt): a project may belong to several initiatives** through `initiative_projects` (`data-model/04` 5.16), never to an initiative and one of its ancestors or descendants; API section 4.2, rules RULE-71..74, units U-F10-52 to U-F10-57 and amendments of U-F10-34/36/38/39/40/43/44/48/49/51; D-F10-10 is resolved. **Initiative parity (owner-approved Dec 3 2026, W1B7-O7):** first release: initiative status (single choice proposed, planned, active, completed, canceled; the names are owner-approved Dec 3 2026, W1B7-P8), priority, labels and saved views of initiatives (section 4.1a, RULE-75..77, units U-F10-58 to U-F10-63); after the first release: lead team and private or team-visibility initiatives (RULE-78, units U-F10-64 to U-F10-68). Linear's Initiative corresponds to the Jira Plans Initiative level above Epic. (2) **Project statuses are category-based** (`backlog, planned, started, completed, canceled`, custom statuses inside each category, workspace level, table `project_statuses` 5.12): wherever this document says project `status` with the six values, read it as the **category** (`status_category`); the old `paused` is a custom status inside `started`; API: `status` is `{id, name, category}`, filter keys `status` (id) and `status_category`. (3) **Project roles** *Project lead* and *Project member* through `role_assignments` (U-F10-42). (4) Project labels, templates, statuses and update schedule have spec pages in `ui/admin-workspace.md` 3c to 3f. **Out of scope**: cycles (F-cycles), releases/versions (F-releases), project documents editor (F-docs; this doc renders the tab and links), customer-to-project link management UI (owned by F14 Projects tab; F10 only reads `customer_projects`), Gantt resource leveling, baselines, auto-scheduling from dependencies, roadmap for non-project items, public snapshot mode of roadmap links (entitlement `public_snapshot` handled by the share-link feature; F10 only provides the render function).

**Links**: `ui/planning.md` 1 and 3, `data-model/04-planning-views-content.md` 5.1 to 5.11 and 8.1 and 12.10, `data-model/03-workflow-fields-config.md` 3.18 (`project_role_defaults`) and `custom_field_defs.entity_type`, `catalogs/permissions.md` 2.8, `catalogs/events.md` 3.8, ADR-007 (rich text), ADR-008 (authorization), ADR-010 (API), ADR-012 (sync), `16-editions-and-plans.md` (entitlements `core`, `projects_adv`, `roadmap`, `share_links`).

**Reconciliation notes (binding for this doc)**
1. `projects.custom` is **activated** (D-plan-8 accepted by 03: `custom_field_defs.entity_type in ('issue','project')`). Values are stored keyed by **field id** (03 3.x rule), and the API exposes them as `custom_fields: {<field_key>: value}` (server maps key to id). The 04 example keyed by field key is superseded.
2. The 04 index `GIN (custom jsonb_path_ops)` on `projects` is created now (migration U-F10-01).
3. Event name for role defaults is `project_role_default.updated` (addendum 03); `catalogs/events.md` `role_field_default.updated` is the legacy name and is not emitted for project scope.

## 2. Dependencies

### 2.1 Consumed

| Module | Interface / API | Assumption |
|---|---|---|
| authz (01) | `authz.Can(ctx, atom string, res authz.Resource) (authz.Decision, error)`; `authz.VisibleProjectsPredicate(ctx) (sqlf.Cond, error)` (rows of `projects p` readable by the actor: `project.read` at workspace, at the project, or at any team in `project_teams`); `authz.GuestPrincipal` | predicate also appends `visibility='customer_visible'` for `member_type in (customer,guest)` |
| authz setting gate | `authz` step 2b reads `rules.leads_can_manage` per team from the snapshot | F10 supplies `planning.ProjectTeams` (2.2) |
| settings (03) | `settings.Get(ctx, key, scope) (any, error)`; keys `projects.progress_basis`, `projects.auto_health_suggest`, `projects.update_reminder_cadence_days`, `share.default_expiry_days`, `share.max_expiry_days`, `rules.leads_can_manage` | registered by 03 3.29.1 |
| fields (03) | `fieldcfg.ListDefs(ctx, entity="project") []FieldDef`; `fieldcfg.ValidateValue(def FieldDef, v any) (any, error)`; `fieldcfg.RoleDefaults.Get/Put(ctx, scope="project", projectID)` ; `fieldcfg.ResolveRoleDefault(ctx, teamID, projectID, fieldID) []uuid` | `project` custom fields are not governed by `field_configs`; `is_role_field` and `is_indexed` false |
| issues (02) | `issues.Service.CreateTx(ctx, tx, actor, in CreateInput, opt WriteOptions) (*Issue, CreateResult, error)` (F04-U31 tx variant of `Create`; runs defaults, numbering, gates, outbox; replaces `CreateInternal`); `issues` columns `project_id, milestone_id, status_category, estimate_points, security_level_id, visibility, deleted_at`; index `ix_issues_project_cat (workspace_id, project_id, status_category)` | |
| mentions (02) | `mentions.Record(ctx, tx, entityType="project_update", entityID, userIDs)` | |
| files (02) | `files.Attach(ctx, tx, fileID, purpose="project_resource")` | |
| docs (04/F-docs) | `docs.CreateFromTemplate(ctx, tx, scope=project, projectID, templateKey, title) (docID)` | |
| rules (06) | `rules.CreateFromDefinition(ctx, tx, in RuleInput) (ruleID)` with `is_enabled=false`, `kind='automation'`, scope item `project`; `rules.DisableByScope(ctx, tx, scopeType, scopeID, reason)` | `RuleInput.definition` is the `schedule` trigger form of 06 3.1.1 |
| security (S1) | `security.VisibleLevelIDs(ctx) ([]uuid, error)` (NIL-excluded set of levels the actor may see), `security.Override(ctx) bool` | for burn-up and counts (04 12.10) |
| share (04 14.1) | `share.TargetRenderer` registry and `auth.resolve_share(token_hash)` | F10 registers renderer `roadmap` (2.2) |
| outbox/sync | `outbox.Emit(ctx, tx, event Event)`; `sync.Allocate(ctx, tx) (syncID int64)` | event envelope per `catalogs/events.md` 3.0 |
| jobs (ADR-004) | `jobs.Schedule(name, cron)`, `jobs.Enqueue(name, payload)` | |
| customers (05) | `customers.Exists(ctx, id)` | for `restrict_customer_id` validation |

### 2.2 Provided

```go
// internal/planning/projects/service.go
type Service interface {
    Get(ctx context.Context, ref string) (Project, error)              // ref = uuid or slug
    List(ctx context.Context, q ListQuery) (Page[Project], error)
    Create(ctx context.Context, in CreateInput) (Project, []Warning, error)
    Patch(ctx context.Context, id uuid.UUID, in PatchInput) (Project, []Warning, error) // honours expected_version
    Archive(ctx context.Context, id uuid.UUID) error
    Delete(ctx context.Context, id uuid.UUID) error                    // soft, 30 d
    Restore(ctx context.Context, id uuid.UUID) error
    Graph(ctx context.Context, id uuid.UUID, from, to civil.Date) (Graph, error)
}
// Used by F-cycles, F-releases, issue pickers, command menu.
type ProjectTeams interface {            // rule delegation hook (authz step 2b and rules scope validation)
    TeamsOf(ctx context.Context, projectID uuid.UUID) (primary uuid.UUID, all []uuid.UUID, err error)
}
type ProjectLookup interface {           // issue project picker, milestone validation
    Pick(ctx context.Context, q string, teamID *uuid.UUID, limit int) ([]ProjectRef, error)
    MilestoneBelongs(ctx context.Context, milestoneID, projectID uuid.UUID) (bool, error)
}
type RuleScopeCleanup interface {        // called by 06 when a rule references a project
    OnProjectGone(ctx context.Context, tx pgx.Tx, projectID uuid.UUID, reason string) error // calls rules.DisableByScope
}
// internal/planning/roadmap
type Renderer interface {                // registered into share.TargetRenderer for target_type="roadmap"
    Render(ctx context.Context, link share.ResolvedLink) (RoadmapPayload, error)
}
type CountsResolver interface {          // exact visible counts when restricted_count > 0 or viewer is customer/guest
    VisibleCounts(ctx context.Context, p authz.Principal, kind string, ids []uuid.UUID) (map[uuid.UUID]Counts, error)
}
```

REST: section 4. Store entities (sync): `project`, `project_label`, `milestone`, `project_dependency`, `project_member`, `project_update` (last 20 per project, rest on demand). Events: section 5.

## 3. Data

All tables are owned by 04 section 5 (`projects, project_teams, project_members, project_labels, project_label_assignments, project_updates, project_dependencies, project_resources, project_templates, project_subscribers, project_snapshots, milestones`), 03 (`project_role_defaults`, `custom_field_defs`), 06 (`rules`, `rule_scope_items`). F10 defines no new tables. **Requests** (never redefining others' tables):

| # | To | Request | Reason |
|---|---|---|---|
| R-F10-1 | 04 | `projects.restricted_count int not null default 0` and `milestones.restricted_count` (already declared in 04 12.10; confirm present in migration) | hidden counts |
| R-F10-2 | 04 | add `projects.version` is present ([ver]); add index `(workspace_id, visibility, start_date, target_date) where archived_at is null and deleted_at is null and visibility='customer_visible'` | guest roadmap range query |
| R-F10-3 | 04 | partial index `(workspace_id, project_id) where completed_at is null` is NOT needed; instead add index on `project_updates (workspace_id, project_id, is_system, created_at desc) where deleted_at is null` | reminder rule "last human update" probe |
| R-F10-4 | 04 | `project_snapshots` add column `canceled_count int not null default 0` (needed to show scope removed) | scope-change awareness |
| R-F10-5 | 04 | GIN `projects.custom jsonb_path_ops where deleted_at is null` (activated by D-plan-8) | filter `custom_fields.<key>` |
| R-F10-6 | 02 | `issues.status_category` includes `review` (palette) so `started_count` counts `started` and `review`; confirm | counters |
| R-F10-7 | 05 | table `customer_projects(customer_id, project_id)` (DDL and migration f14_003 in F14; events `customer.project_linked|unlinked` exist); **accepted** (D-F10-3 answered) | per-org roadmap shares |
| R-F10-8 | 01 | table `organization_grants(grantor_org_id, grantee_org_id, scope_type, scope_id, level, expires_at, granted_by_id)` and L1c extension (F02 7.9, RULE-73); no F10 table | cross-company project sharing (Enterprise) |
| R-F10-8 | 08 | register shortcuts of section 9.7 (`G R`, roadmap-local `T`, `+`, `-`) | shortcuts |

Migration ordering: 04 `0004_projects` (tables) -> 03 `0007_role_defaults` -> **U-F10-01** `db/migrations/planning/<ts>_projects_custom_gin.sql` (R-F10-2/3/4/5) -> counters consumer deploy -> UI flag on. Backfill: none (new tables); `projects.custom` defaults `{}`.

Hot-path indexes used (all exist in 04 5.x): list `projects(workspace_id, sort_key, id)`, status/lead/health/priority/target-date variants, `(workspace_id, start_date, target_date)` roadmap overlap, `project_dependencies` both directions, `project_label_assignments(workspace_id, label_id, project_id)`, `project_teams(workspace_id, team_id, project_id)`, `ix_issues_project_cat`.

## 4. API contract

Conventions: `12-api-conventions.md` (keyset `first/after`, `expected_version`, `Idempotency-Key` 24 h on POST/PATCH, problem+json). Project `{id}` path params accept uuid or slug. Rate-limit cost: 1 per object, graph = 5, roadmap = min(items, 250) + 5, export = 50. Guest/link access is only through `GET /v1/share/{token}` (not in this fragment; F10 supplies the renderer).

Operation table (atom, entitlement):

| Operation | Atom | Entitlement | Notes |
|---|---|---|---|
| list/get project | `project.read` | `core` | customers 403; guests only `customer_visible` |
| create | `project.create` (scope workspace or any given team) | `core` | `template_id` also needs `projects_adv` |
| patch (incl. status, health, priority, dates, labels, teams, lead, custom_fields) | `project.edit` (`own_only`); lead change also needs `project.member.manage` | `core` | `expected_version`; `via` meta |
| archive / delete / restore | `project.archive` / `project.delete` / `project.delete` | `core` | |
| graph | `project.read` | `core` | |
| milestones | read `project.read`; write `milestone.manage` | `core` | |
| updates | read `project.read`; post `project.update.post`; edit/delete others `project.update.manage` | `core` | |
| dependencies | read `project.read`; write `project.dependency.manage` | `projects_adv` | |
| resources | read `project.read`; write `project.resource.manage` | `core` | |
| members | read `project.read`; write `project.member.manage` | `core` | |
| subscribers | self `project.read`; others `project.subscriber.manage` | `core` | |
| role defaults | read `field.config.read`; write `role_field.defaults.manage` (scope project) | `core` | `GET/PUT /projects/{id}/role-defaults` (`getProjectRoleDefaults`, `putProjectRoleDefaults`) are owned by F06 (`fields.yaml`); this doc does not paste them into `projects.yaml`; the read atom is `field.config.read`, not `project.read` (owner answer, Option A, Dec 15 2026) |
| convert issue to project | `issue.convert` with `project.create`, `issue.archive` and `issue.read` (all four) | `core` | `POST /v1/issues/{ref}/convert-to-project` (`convertIssueToProject`, `x-slice: after`) is owned by F04 (`issues.yaml`, lane B), not `projects.yaml`; the 201 body is the full `{project, moved_issue_ids[], closed_issue, change_group_id}` (a new response type, not `ProjectWrite`); the handler is still U-F10-45 (owner answer, Option B, Dec 15 2026) |
| project labels | read `project.read`; write `project.label.manage` | `core` | |
| templates | read `project.read`; write `project.template.manage` | `projects_adv` | |
| roadmap read | `roadmap.read` | `roadmap` | |
| roadmap shares | `roadmap.share.manage` | `roadmap` + `share_links` | token shown once |
| roadmap export | `roadmap.export` | `roadmap` | |

**Export is not idempotent (Dec 15 2026).** `exportRoadmap` sets `x-idempotent: false` (owner answer, Option A, board item 38, B71-EXPORTIDEM1). The generator then marks the route not idempotent and the idempotency layer does not claim it: an `Idempotency-Key` header, if a client sends one, is ignored (no claim, no replay, no `409 idempotency_key_reuse`; it is not rejected). Each call runs the handler, the `x-rate-cost` of 50 and the audit entry for png again, so a retry is a new export. The operation lists no `Idempotency-Key` parameter.

**Share token (Dec 15 2026).** `createRoadmapShare` carries both `x-mints-secret` and `x-reveal-once` (owner answer, Option A, Dec 15 2026, board item 37, B70-SHARETOKEN1). `x-reveal-once` makes the idempotency layer keep only the status and never the response body, so the share token is not stored and a replay of the same `Idempotency-Key` answers `409 replay_unavailable`. `x-mints-secret` puts the operation in the set that an explorer-token credential may not call (`403`) and marks it for the minting checks of `12-api-conventions.md`. Neither flag is an audit or log setting; `x-audit: security` is separate.

```yaml
# contract/projects.yaml
openapi: 3.1.0
info: {title: Draqen Projects and Roadmap, version: 1.0.0}
servers: [{url: /v1}]
security: [{bearer: []}]
tags: [{name: projects}, {name: roadmap}]
paths:
  /projects:
    get:
      tags: [projects]
      operationId: listProjects
      x-atom: project.read
      x-entitlement: core
      x-rate-cost: 1/object
      parameters:
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
        - {name: order_by, in: query, schema: {type: string, enum: [created_at, updated_at, manual, priority, target_date], default: manual}}
        - {name: filter, in: query, description: 'url-encoded JSON filter AST (ref 12 section 5); project fields id name slug status health priority lead members teams labels start_date target_date started_at completed_at created_at updated_at progress_pct milestones dependencies custom_fields.<key>', schema: {type: string}}
        - {name: include_archived, in: query, schema: {type: boolean, default: false}}
        - {name: count, in: query, schema: {type: boolean, default: false}}
        - {name: include, in: query, description: 'comma list: teams,labels,latest_update,milestones', schema: {type: string}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectPage'}}}}
        '400': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
    post:
      tags: [projects]
      operationId: createProject
      x-atom: project.create
      x-entitlement: core
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectCreate'}}}}
      responses:
        '201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectWrite'}}}}
        '400': {$ref: '#/components/responses/Problem'}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /issues/{ref}/convert-to-project:
    post:
      tags: [projects]
      operationId: convertIssueToProject
      summary: 'Convert an issue into a project (batch 33 proposal, after the first release, W1B7-C1). One transaction: creates the project, moves sub-issues into it, closes and archives the issue (resolution converted), writes the first project update. Not a delete'
      x-slice: after
      x-atom: issue.convert (+ project.create, issue.archive, issue.read)
      x-entitlement: core
      x-rate-cost: 10
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}, {name: ref, in: path, required: true, schema: {type: string}, description: 'issue uuid or key'}]
      requestBody:
        required: false
        content:
          application/json:
            schema:
              type: object
              properties:
                name: {type: string, maxLength: 200, description: 'default the issue title'}
                team_ids: {type: array, items: {type: string, format: uuid}, description: 'default the issue team (primary)'}
                lead_id: {type: string, format: uuid, description: 'default the primary assignee if able to lead, else the actor'}
                move_comments_as_update: {type: boolean, default: false}
      responses:
        '201': {description: 'created: {project, moved_issue_ids[], closed_issue, change_group_id}', content: {application/json: {schema: {$ref: '#/components/schemas/ProjectWrite'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /projects/{id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: getProject
      x-atom: project.read
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Project'}}}}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      tags: [projects]
      operationId: updateProject
      x-atom: project.edit
      x-condition: own_only
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectPatch'}}}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectWrite'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      tags: [projects]
      operationId: deleteProject
      x-atom: project.delete
      responses:
        '200': {description: soft deleted, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}
        '403': {$ref: '#/components/responses/Problem'}
  /projects/{id}/archive:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    post:
      tags: [projects]
      operationId: archiveProject
      x-atom: project.archive
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectWrite'}}}}, '403': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/unarchive:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    post:
      tags: [projects]
      operationId: unarchiveProject
      x-atom: project.archive
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectWrite'}}}}, '403': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/restore:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    post:
      tags: [projects]
      operationId: restoreProject
      x-atom: project.delete
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectWrite'}}}}, '404': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/graph:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: getProjectGraph
      x-atom: project.read
      x-rate-cost: 5
      parameters:
        - {name: from, in: query, schema: {type: string, format: date}}
        - {name: to, in: query, schema: {type: string, format: date}}
        - {name: unit, in: query, schema: {type: string, enum: [count, estimate], default: count}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Graph'}}}}
  /projects/{id}/milestones:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: listMilestones
      x-atom: project.read
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Milestone'}}}}}}}}
    post:
      tags: [projects]
      operationId: createMilestone
      x-atom: milestone.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/MilestoneWrite'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Milestone'}}}}, '409': {$ref: '#/components/responses/Problem'}, '422': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/milestones/{milestone_id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}, {name: milestone_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      tags: [projects]
      operationId: updateMilestone
      x-atom: milestone.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/MilestoneWrite'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Milestone'}}}}, '404': {$ref: '#/components/responses/Problem'}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      tags: [projects]
      operationId: deleteMilestone
      x-atom: milestone.manage
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /projects/{id}/updates:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: listProjectUpdates
      x-atom: project.read
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/UpdatePage'}}}}}
    post:
      tags: [projects]
      operationId: postProjectUpdate
      x-atom: project.update.post
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/UpdateCreate'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectUpdate'}}}}, '403': {$ref: '#/components/responses/Problem'}, '422': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/updates/{update_id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}, {name: update_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      tags: [projects]
      operationId: editProjectUpdate
      x-atom: project.update.post
      x-condition: own_only (others need project.update.manage)
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/UpdateEdit'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectUpdate'}}}}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      tags: [projects]
      operationId: deleteProjectUpdate
      x-atom: project.update.post
      x-condition: own_only (others need project.update.manage)
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /projects/{id}/dependencies:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: listProjectDependencies
      x-atom: project.read
      x-entitlement: projects_adv
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Dependency'}}}}}}}}
    post:
      tags: [projects]
      operationId: addProjectDependency
      x-atom: project.dependency.manage
      x-entitlement: projects_adv
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/DependencyCreate'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Dependency'}}}}, '402': {$ref: '#/components/responses/Problem'}, '409': {$ref: '#/components/responses/Problem'}, '422': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/dependencies/{dependency_id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}, {name: dependency_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      tags: [projects]
      operationId: updateProjectDependency
      x-atom: project.dependency.manage
      x-entitlement: projects_adv
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {anchor_blocker: {$ref: '#/components/schemas/Anchor'}, anchor_blocked: {$ref: '#/components/schemas/Anchor'}}}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Dependency'}}}}}
    delete:
      tags: [projects]
      operationId: removeProjectDependency
      x-atom: project.dependency.manage
      x-entitlement: projects_adv
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /projects/{id}/resources:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: listProjectResources
      x-atom: project.read
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Resource'}}}}}}}}
    post:
      tags: [projects]
      operationId: addProjectResource
      x-atom: project.resource.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ResourceCreate'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Resource'}}}}, '422': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/resources/{resource_id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}, {name: resource_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      tags: [projects]
      operationId: updateProjectResource
      x-atom: project.resource.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {title: {type: string, maxLength: 200}, position: {$ref: '#/components/schemas/Position'}}}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Resource'}}}}}
    delete:
      tags: [projects]
      operationId: removeProjectResource
      x-atom: project.resource.manage
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /projects/{id}/members:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: listProjectMembers
      x-atom: project.read
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Member'}}}}}}}}
    post:
      tags: [projects]
      operationId: addProjectMember
      x-atom: project.member.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [user_id], properties: {user_id: {type: string, format: uuid}}}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Member'}}}}, '422': {$ref: '#/components/responses/Problem'}}
  /projects/{id}/members/{user_id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}, {name: user_id, in: path, required: true, schema: {type: string, format: uuid}}]
    delete:
      tags: [projects]
      operationId: removeProjectMember
      x-atom: project.member.manage
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /projects/{id}/subscribers/{user_id}:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}, {name: user_id, in: path, required: true, description: 'uuid or "me"', schema: {type: string}}]
    put:
      tags: [projects]
      operationId: subscribeProject
      x-atom: project.read (self) / project.subscriber.manage (others)
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
    delete:
      tags: [projects]
      operationId: unsubscribeProject
      x-atom: project.read (self) / project.subscriber.manage (others)
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /projects/{id}/role-defaults:
    parameters: [{$ref: '#/components/parameters/ProjectRef'}]
    get:
      tags: [projects]
      operationId: getProjectRoleDefaults
      x-atom: field.config.read
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}}
    put:
      tags: [projects]
      operationId: putProjectRoleDefaults
      x-atom: role_field.defaults.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/RoleDefaults'}}}}, '422': {$ref: '#/components/responses/Problem'}}
  /project-labels:
    get:
      tags: [projects]
      operationId: listProjectLabels
      x-atom: project.read
      parameters: [{name: include_archived, in: query, schema: {type: boolean, default: false}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ProjectLabel'}}}}}}}}
    post:
      tags: [projects]
      operationId: createProjectLabel
      x-atom: project.label.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectLabelWrite'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectLabel'}}}}, '409': {$ref: '#/components/responses/Problem'}}
  /project-labels/{label_id}:
    parameters: [{name: label_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      tags: [projects]
      operationId: updateProjectLabel
      x-atom: project.label.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectLabelWrite'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ProjectLabel'}}}}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      tags: [projects]
      operationId: deleteProjectLabel
      x-atom: project.label.manage
      parameters: [{name: merge_into, in: query, schema: {type: string, format: uuid}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /project-templates:
    get:
      tags: [projects]
      operationId: listProjectTemplates
      x-atom: project.read
      x-entitlement: projects_adv
      parameters: [{name: team_id, in: query, schema: {type: string, format: uuid}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Template'}}}}}}}}
    post:
      tags: [projects]
      operationId: createProjectTemplate
      x-atom: project.template.manage
      x-entitlement: projects_adv
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/TemplateWrite'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Template'}}}}, '422': {$ref: '#/components/responses/Problem'}}
  /project-templates/from-project/{project_id}:
    parameters: [{name: project_id, in: path, required: true, schema: {type: string, format: uuid}}]
    post:
      tags: [projects]
      operationId: createTemplateFromProject
      x-atom: project.template.manage
      x-entitlement: projects_adv
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [name], properties: {name: {type: string, maxLength: 120}, team_id: {type: [string, 'null'], format: uuid}, include_issues: {type: boolean, default: false}}}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Template'}}}}}
  /project-templates/{template_id}:
    parameters: [{name: template_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      tags: [projects]
      operationId: updateProjectTemplate
      x-atom: project.template.manage
      x-entitlement: projects_adv
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/TemplateWrite'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Template'}}}}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      tags: [projects]
      operationId: deleteProjectTemplate
      x-atom: project.template.manage
      x-entitlement: projects_adv
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}}
  /roadmap:
    get:
      tags: [roadmap]
      operationId: getRoadmap
      x-atom: roadmap.read
      x-entitlement: roadmap
      x-rate-cost: 'min(items,250)+5'
      parameters:
        - {name: from, in: query, required: true, schema: {type: string, format: date}}
        - {name: to, in: query, required: true, schema: {type: string, format: date}}
        - {name: filter, in: query, description: 'url-encoded filter AST (teams, lead, labels, status, priority, health, custom_fields)', schema: {type: string}}
        - {name: group_by, in: query, schema: {type: string, enum: [none, team, lead, status, health, priority], default: none}}
        - {name: include, in: query, description: 'comma list: dependencies,milestones', schema: {type: string, default: 'dependencies,milestones'}}
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Roadmap'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
  /roadmap/shares:
    get:
      tags: [roadmap]
      operationId: listRoadmapShares
      x-atom: roadmap.share.manage
      x-entitlement: roadmap
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/RoadmapShare'}}}}}}}}
    post:
      tags: [roadmap]
      operationId: createRoadmapShare
      x-atom: roadmap.share.manage
      x-entitlement: roadmap + share_links
      x-audit: security
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RoadmapShareCreate'}}}}
      responses:
        '201': {description: created; token is returned once, content: {application/json: {schema: {$ref: '#/components/schemas/RoadmapShareCreated'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /roadmap/shares/{share_id}:
    parameters: [{name: share_id, in: path, required: true, schema: {type: string, format: uuid}}]
    delete:
      tags: [roadmap]
      operationId: revokeRoadmapShare
      x-atom: roadmap.share.manage
      x-audit: security
      responses: {'200': {description: revoked, content: {application/json: {schema: {$ref: '#/components/schemas/Ok'}}}}, '404': {$ref: '#/components/responses/Problem'}}
  /roadmap/exports:
    post:
      tags: [roadmap]
      operationId: exportRoadmap
      x-atom: roadmap.export
      x-entitlement: roadmap
      x-rate-cost: 50
      x-idempotent: false
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RoadmapExport'}}}}
      responses:
        '200': {description: csv body, content: {text/csv: {schema: {type: string}}}}
        '204': {description: png authorised and audited; client renders the image}
        '422': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes: {bearer: {type: http, scheme: bearer}}
  parameters:
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
    IdempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 128}}
    ProjectRef: {name: id, in: path, required: true, description: 'uuid or slug', schema: {type: string}}
  responses:
    Problem:
      description: 'problem+json. codes: unauthenticated forbidden not_found validation_failed conflict gate_failed ratelimited entitlement_required internal; planning codes: dependency_cycle, slug_taken, name_taken, template_invalid, share_expiry_too_long, customer_not_found, milestone_has_other_project, status_locked'
      content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}
  schemas:
    Ok: {type: object, required: [success, last_sync_id], properties: {success: {type: boolean}, last_sync_id: {type: integer, format: int64}}}
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object, additionalProperties: true}
    PageInfo:
      type: object
      required: [has_next_page, has_previous_page]
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    RichText:
      type: object
      required: [json, text]
      properties: {json: {type: object, additionalProperties: true}, text: {type: string}}
    Position:
      type: object
      description: exactly one of after_id or before_id, or first/last true
      properties: {after_id: {type: string, format: uuid}, before_id: {type: string, format: uuid}, first: {type: boolean}, last: {type: boolean}}
    Status: {type: string, enum: [backlog, planned, started, completed, canceled], description: 'category of the project status (batch 27); the object form is {id, name, category}'}
    Health: {type: string, enum: [on_track, at_risk, off_track]}
    Anchor: {type: string, enum: [start, end]}
    Counts:
      type: object
      required: [scope_count, started_count, completed_count, canceled_count, scope_estimate, completed_estimate, progress_pct]
      properties:
        scope_count: {type: integer}
        started_count: {type: integer}
        completed_count: {type: integer}
        canceled_count: {type: integer}
        scope_estimate: {type: number}
        completed_estimate: {type: number}
        progress_pct: {type: number, minimum: 0, maximum: 100}
        scope_changed_since_start: {type: integer}
        hidden_count: {type: [integer, 'null'], description: 'restricted issues not visible to the viewer; null for customer/guest/link and when unavailable'}
    ProjectRef:
      type: object
      required: [id, slug, name]
      properties: {id: {type: string, format: uuid}, slug: {type: string}, name: {type: string}, color: {type: [string, 'null']}, icon: {type: [string, 'null']}}
    Project:
      type: object
      required: [id, slug, name, status, priority, visibility, version, created_at, updated_at, counts, team_ids, label_ids, custom_fields]
      properties:
        id: {type: string, format: uuid}
        slug: {type: string, pattern: '^[a-z0-9-]{3,80}$'}
        name: {type: string, minLength: 1, maxLength: 200}
        summary: {type: [string, 'null'], maxLength: 255}
        description: {oneOf: [{$ref: '#/components/schemas/RichText'}, {type: 'null'}]}
        status: {$ref: '#/components/schemas/Status'}
        health: {oneOf: [{$ref: '#/components/schemas/Health'}, {type: 'null'}]}
        health_source: {type: string, enum: [manual, auto_suggested]}
        suggested_health: {oneOf: [{$ref: '#/components/schemas/Health'}, {type: 'null'}]}
        priority: {type: integer, minimum: 0, maximum: 4}
        lead_id: {type: [string, 'null'], format: uuid}
        start_date: {type: [string, 'null'], format: date}
        target_date: {type: [string, 'null'], format: date}
        started_at: {type: [string, 'null'], format: date-time}
        completed_at: {type: [string, 'null'], format: date-time}
        canceled_at: {type: [string, 'null'], format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
        icon: {type: [string, 'null']}
        color: {type: [string, 'null']}
        sort_key: {type: string}
        template_id: {type: [string, 'null'], format: uuid}
        visibility: {type: string, enum: [internal, customer_visible]}
        progress_basis: {type: [string, 'null'], enum: [issue_count, estimate, null]}
        counts: {$ref: '#/components/schemas/Counts'}
        team_ids: {type: array, items: {type: string, format: uuid}}
        primary_team_id: {type: [string, 'null'], format: uuid}
        label_ids: {type: array, items: {type: string, format: uuid}}
        member_ids: {type: array, items: {type: string, format: uuid}}
        custom_fields: {type: object, additionalProperties: true}
        latest_update: {oneOf: [{$ref: '#/components/schemas/ProjectUpdate'}, {type: 'null'}]}
        favorited: {type: boolean}
        origin: {type: object, additionalProperties: true}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        url: {type: string}
    ProjectPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Project'}}, page_info: {$ref: '#/components/schemas/PageInfo'}, total_count: {type: integer}}
    Warning:
      type: object
      required: [code, message]
      properties: {code: {type: string, enum: [dependency_date_conflict, open_issues_on_complete, target_before_milestone, no_teams]}, message: {type: string}, other_project_id: {type: string, format: uuid}, count: {type: integer}}
    ProjectWrite:
      type: object
      required: [success, project, last_sync_id]
      properties: {success: {type: boolean}, project: {$ref: '#/components/schemas/Project'}, warnings: {type: array, items: {$ref: '#/components/schemas/Warning'}}, last_sync_id: {type: integer, format: int64}}
    ProjectCreate:
      type: object
      required: [name, team_ids]
      additionalProperties: false
      properties:
        name: {type: string, minLength: 1, maxLength: 200}
        slug: {type: string, pattern: '^[a-z0-9-]{3,80}$'}
        summary: {type: string, maxLength: 255}
        description: {$ref: '#/components/schemas/RichText'}
        status: {$ref: '#/components/schemas/Status'}
        priority: {type: integer, minimum: 0, maximum: 4}
        lead_id: {type: string, format: uuid}
        start_date: {type: string, format: date}
        target_date: {type: string, format: date}
        team_ids: {type: array, minItems: 1, maxItems: 50, items: {type: string, format: uuid}}
        primary_team_id: {type: string, format: uuid}
        label_ids: {type: array, maxItems: 50, items: {type: string, format: uuid}}
        member_ids: {type: array, maxItems: 500, items: {type: string, format: uuid}}
        visibility: {type: string, enum: [internal, customer_visible]}
        icon: {type: string}
        color: {type: string}
        progress_basis: {type: string, enum: [issue_count, estimate]}
        custom_fields: {type: object, additionalProperties: true}
        template_id: {type: string, format: uuid}
        template_overrides: {type: object, properties: {skip_issues: {type: boolean}, skip_documents: {type: boolean}, skip_reminder: {type: boolean}}}
    ProjectPatch:
      type: object
      additionalProperties: false
      properties:
        expected_version: {type: integer}
        via: {type: string, enum: [form, roadmap_drag], default: form}
        name: {type: string, minLength: 1, maxLength: 200}
        slug: {type: string, pattern: '^[a-z0-9-]{3,80}$'}
        summary: {type: [string, 'null'], maxLength: 255}
        description: {oneOf: [{$ref: '#/components/schemas/RichText'}, {type: 'null'}]}
        status: {$ref: '#/components/schemas/Status'}
        health: {$ref: '#/components/schemas/Health'}
        priority: {type: integer, minimum: 0, maximum: 4}
        lead_id: {type: [string, 'null'], format: uuid}
        start_date: {type: [string, 'null'], format: date}
        target_date: {type: [string, 'null'], format: date}
        team_ids: {type: array, minItems: 1, items: {type: string, format: uuid}}
        primary_team_id: {type: string, format: uuid}
        label_ids: {type: array, items: {type: string, format: uuid}}
        visibility: {type: string, enum: [internal, customer_visible]}
        icon: {type: [string, 'null']}
        color: {type: [string, 'null']}
        progress_basis: {type: [string, 'null'], enum: [issue_count, estimate, null]}
        custom_fields: {type: object, description: 'partial map key -> value; null value clears', additionalProperties: true}
        position: {$ref: '#/components/schemas/Position'}
    Milestone:
      type: object
      required: [id, project_id, name, sort_key, counts]
      properties:
        id: {type: string, format: uuid}
        project_id: {type: string, format: uuid}
        name: {type: string}
        description: {type: [string, 'null']}
        target_date: {type: [string, 'null'], format: date}
        sort_key: {type: string}
        counts: {$ref: '#/components/schemas/Counts'}
        completed_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    MilestoneWrite:
      type: object
      properties: {name: {type: string, minLength: 1, maxLength: 120}, description: {type: [string, 'null'], maxLength: 2000}, target_date: {type: [string, 'null'], format: date}, position: {$ref: '#/components/schemas/Position'}}
    UpdateCreate:
      type: object
      required: [health, body]
      additionalProperties: false
      properties: {health: {$ref: '#/components/schemas/Health'}, body: {$ref: '#/components/schemas/RichText'}, mention_user_ids: {type: array, items: {type: string, format: uuid}}}
    UpdateEdit:
      type: object
      properties: {expected_version: {type: integer}, body: {$ref: '#/components/schemas/RichText'}, health: {$ref: '#/components/schemas/Health'}}
    ProjectUpdate:
      type: object
      required: [id, project_id, author_id, health, body, created_at, is_system]
      properties:
        id: {type: string, format: uuid}
        project_id: {type: string, format: uuid}
        author_id: {type: string, format: uuid}
        health: {$ref: '#/components/schemas/Health'}
        body: {$ref: '#/components/schemas/RichText'}
        scope_snapshot: {type: object, additionalProperties: true}
        is_system: {type: boolean}
        edited_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
        version: {type: integer}
    UpdatePage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ProjectUpdate'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    DependencyCreate:
      type: object
      required: [other_project_id, type]
      properties:
        other_project_id: {type: string, format: uuid}
        type: {type: string, enum: [blocks, blocked_by], description: 'relative to the path project'}
        anchor_blocker: {$ref: '#/components/schemas/Anchor'}
        anchor_blocked: {$ref: '#/components/schemas/Anchor'}
    Dependency:
      type: object
      required: [id, blocker_project_id, blocked_project_id, anchor_blocker, anchor_blocked, date_conflict]
      properties:
        id: {type: string, format: uuid}
        blocker_project_id: {type: string, format: uuid}
        blocked_project_id: {type: string, format: uuid}
        anchor_blocker: {$ref: '#/components/schemas/Anchor'}
        anchor_blocked: {$ref: '#/components/schemas/Anchor'}
        date_conflict: {type: boolean, description: 'computed at read: blocker anchor date is after blocked anchor date'}
        conflict_days: {type: [integer, 'null']}
    ResourceCreate:
      type: object
      required: [kind, title]
      properties: {kind: {type: string, enum: [link, file]}, title: {type: string, minLength: 1, maxLength: 200}, url: {type: string, maxLength: 2048, pattern: '^https://'}, file_id: {type: string, format: uuid}}
    Resource:
      type: object
      required: [id, kind, title, sort_key]
      properties: {id: {type: string, format: uuid}, kind: {type: string, enum: [link, file]}, title: {type: string}, url: {type: [string, 'null']}, file_id: {type: [string, 'null'], format: uuid}, sort_key: {type: string}, created_at: {type: string, format: date-time}}
    Member:
      type: object
      required: [user_id, added_at]
      properties: {user_id: {type: string, format: uuid}, added_by_id: {type: [string, 'null'], format: uuid}, added_at: {type: string, format: date-time}, is_lead: {type: boolean}}
    RoleDefaults:
      type: object
      required: [defaults]
      properties:
        defaults:
          type: array
          items:
            type: object
            required: [field_id, user_ids]
            properties: {field_id: {type: string, format: uuid}, field_key: {type: string}, user_ids: {type: array, maxItems: 20, items: {type: string, format: uuid}, description: 'empty array = explicit none (NULL-user row)'}, inherited_from: {type: [string, 'null'], enum: [team, workspace, null], readOnly: true}}
    ProjectLabel:
      type: object
      required: [id, name, color, sort_key]
      properties: {id: {type: string, format: uuid}, name: {type: string}, color: {type: string}, description: {type: [string, 'null']}, sort_key: {type: string}, archived_at: {type: [string, 'null'], format: date-time}, project_count: {type: integer}}
    ProjectLabelWrite:
      type: object
      properties: {name: {type: string, minLength: 1, maxLength: 60}, color: {type: string, pattern: '^#[0-9a-fA-F]{6}$'}, description: {type: [string, 'null'], maxLength: 255}, archived: {type: boolean}, position: {$ref: '#/components/schemas/Position'}}
    Template:
      type: object
      required: [id, name, definition, definition_schema_version, is_default]
      properties: {id: {type: string, format: uuid}, name: {type: string}, description: {type: [string, 'null']}, team_id: {type: [string, 'null'], format: uuid}, definition: {$ref: '#/components/schemas/TemplateDefinition'}, definition_schema_version: {type: integer}, is_default: {type: boolean}, sort_key: {type: string}, version: {type: integer}}
    TemplateWrite:
      type: object
      properties: {expected_version: {type: integer}, name: {type: string, minLength: 1, maxLength: 120}, description: {type: [string, 'null']}, team_id: {type: [string, 'null'], format: uuid}, definition: {$ref: '#/components/schemas/TemplateDefinition'}, is_default: {type: boolean}}
    TemplateDefinition:
      type: object
      required: [v]
      additionalProperties: false
      properties:
        v: {const: 1}
        project:
          type: object
          properties: {status: {$ref: '#/components/schemas/Status'}, priority: {type: integer, minimum: 0, maximum: 4}, summary: {type: string, maxLength: 255}, description_json: {type: [object, 'null']}, label_names: {type: array, maxItems: 50, items: {type: string}}, visibility: {type: string, enum: [internal, customer_visible]}, custom_fields: {type: object, additionalProperties: true}}
        milestones:
          type: array
          maxItems: 50
          items: {type: object, required: [name], properties: {name: {type: string}, offset_days: {type: integer, minimum: 0, maximum: 3650}}}
        issues:
          type: array
          maxItems: 100
          items: {type: object, required: [title], properties: {title: {type: string}, issue_type_key: {type: string}, milestone: {type: [string, 'null']}, labels: {type: array, items: {type: string}}, estimate: {type: [number, 'null']}, description_json: {type: [object, 'null']}}}
        role_defaults:
          type: array
          items: {type: object, required: [field_key, user_ids], properties: {field_key: {type: string}, user_ids: {type: array, items: {type: string, format: uuid}}}}
        documents:
          type: array
          maxItems: 20
          items: {type: object, required: [template_key, title], properties: {template_key: {type: string}, title: {type: string}}}
        update_reminder:
          type: object
          required: [enabled, cadence_days]
          properties: {enabled: {type: boolean, default: false}, cadence_days: {type: integer, minimum: 1, maximum: 90, default: 14}}
    Graph:
      type: object
      required: [project_id, unit, series, as_of]
      properties:
        project_id: {type: string, format: uuid}
        unit: {type: string, enum: [count, estimate]}
        start_date: {type: [string, 'null'], format: date}
        target_date: {type: [string, 'null'], format: date}
        series:
          type: array
          items: {type: object, required: [date, scope, completed], properties: {date: {type: string, format: date}, scope: {type: number}, started: {type: number}, completed: {type: number}, target_date: {type: [string, 'null'], format: date}, is_live: {type: boolean}}}
        ideal: {type: array, items: {type: object, properties: {date: {type: string, format: date}, value: {type: number}}}}
        forecast_date: {type: [string, 'null'], format: date, description: 'linear projection of completed rate over the last 28 days; null when rate is 0'}
        hidden_count: {type: [integer, 'null']}
        as_of: {type: string, format: date-time}
    RoadmapItem:
      type: object
      required: [id, slug, name, status, priority, counts]
      properties:
        id: {type: string, format: uuid}
        slug: {type: string}
        name: {type: string}
        status: {$ref: '#/components/schemas/Status'}
        health: {oneOf: [{$ref: '#/components/schemas/Health'}, {type: 'null'}]}
        priority: {type: integer}
        lead_id: {type: [string, 'null'], format: uuid}
        start_date: {type: [string, 'null'], format: date}
        target_date: {type: [string, 'null'], format: date}
        team_ids: {type: array, items: {type: string, format: uuid}}
        label_ids: {type: array, items: {type: string, format: uuid}}
        color: {type: [string, 'null']}
        counts: {$ref: '#/components/schemas/Counts'}
        milestones: {type: array, items: {type: object, required: [id, name], properties: {id: {type: string, format: uuid}, name: {type: string}, target_date: {type: [string, 'null'], format: date}, progress_pct: {type: number}, completed_at: {type: [string, 'null'], format: date-time}}}}
        version: {type: integer}
        can_edit: {type: boolean}
    Roadmap:
      type: object
      required: [items, as_of]
      properties:
        items: {type: array, items: {$ref: '#/components/schemas/RoadmapItem'}}
        unscheduled: {type: array, items: {$ref: '#/components/schemas/RoadmapItem'}, description: 'matching projects without start and target date; not paged, max 200'}
        dependencies: {type: array, items: {$ref: '#/components/schemas/Dependency'}}
        groups: {type: array, items: {type: object, required: [key, label, item_ids], properties: {key: {type: string}, label: {type: string}, item_ids: {type: array, items: {type: string, format: uuid}}}}}
        page_info: {$ref: '#/components/schemas/PageInfo'}
        as_of: {type: string, format: date-time}
    RoadmapShareCreate:
      type: object
      required: [expires_in_days]
      additionalProperties: false
      properties:
        expires_in_days: {type: integer, minimum: 1, maximum: 365}
        restrict_customer_id: {type: string, format: uuid}
        restrict_mode: {type: string, enum: [visibility, login], default: visibility}
        config:
          type: object
          additionalProperties: false
          properties:
            v: {const: 1}
            filter: {type: object, additionalProperties: true}
            group_by: {type: string, enum: [none, team, lead, status, health, priority]}
            zoom: {type: string, enum: [month, quarter, year]}
            hide_fields: {type: array, items: {type: string, enum: [lead, priority, health, progress, labels, teams, milestones, status]}}
            show_dependencies: {type: boolean}
    RoadmapShare:
      type: object
      required: [id, token_prefix, expires_at, config, created_at]
      properties: {id: {type: string, format: uuid}, token_prefix: {type: string}, mode: {type: string, enum: [live]}, restrict_customer_id: {type: [string, 'null'], format: uuid}, restrict_mode: {type: string}, config: {type: object, additionalProperties: true}, expires_at: {type: string, format: date-time}, revoked_at: {type: [string, 'null'], format: date-time}, access_count: {type: integer}, last_accessed_at: {type: [string, 'null'], format: date-time}, created_by_id: {type: string, format: uuid}, created_at: {type: string, format: date-time}}
    RoadmapShareCreated:
      type: object
      required: [share, token, url]
      properties: {share: {$ref: '#/components/schemas/RoadmapShare'}, token: {type: string, description: shown once}, url: {type: string}}
    RoadmapExport:
      type: object
      required: [format]
      properties: {format: {type: string, enum: [csv, png]}, from: {type: string, format: date}, to: {type: string, format: date}, filter: {type: object, additionalProperties: true}, group_by: {type: string}, columns: {type: array, items: {type: string, enum: [name, status, health, priority, lead, start_date, target_date, progress_pct, teams, labels, milestones]}}}
```

Error behaviours: `409 conflict` on `expected_version` mismatch returns current `project` in `extensions.current`. `dependency_cycle` 422 includes `extensions.path` (project ids, max 50). `entitlement_required` 402 carries `feature` (`projects_adv`, `roadmap`, `share_links`). `gate_failed` is not produced by F10 endpoints (no gates on projects); the code is listed for client uniformity only. Soft-deleted project returns 404 unless restoring within 30 days.

### 4.1 Initiative hierarchy API (Dec 2 2026, owner-approved multi-parent; contract fragment `contract/initiatives.yaml` is written by U-F10-47/U-F10-48, this section is normative)

*Status (Stage 1 review, Dec 4 2026): the decision that initiatives have several parents is owner-approved (W1B7-O1); the resource name `/v1/initiative-relations`, the filters and the error codes below are W1B7-H6, owner-approved Dec 5 2026 (batch 44, B44-13).* Conventions as above (keyset, `Idempotency-Key` 24 h on POST and PATCH, problem+json, `x-write-envelope: bare`). Every route answers `404 feature_disabled` while `planning.initiatives_enabled` is off, and `404` to guests and customers (initiatives are internal only). Initiative `{id}` accepts uuid or slug. The hierarchy is its own resource because a link has an id, a per-parent position, a history and a sync entity type.

| Operation | Method and path | Atom | Entitlement | Notes |
|---|---|---|---|---|
| list initiatives | `GET /v1/initiatives` | `initiative.read` | `core` | adds filters `parent_id` (direct children of X), `descendant_of` (any depth below X), `ancestor_of`, `root=true` (no parent); `include=parents,children`; fields `parent_count`, `child_count` are viewer-computed |
| get initiative | `GET /v1/initiatives/{id}` | `initiative.read` | `core` | `include=parents,children,rollup` |
| list links | `GET /v1/initiative-relations` | `initiative.read` | `core` | filters `parent_initiative_id`, `child_initiative_id`; ordered by `(sort_key, id)` within one parent; keyset `first/after`; rows with an unreadable end are omitted |
| add parent | `POST /v1/initiative-relations` | `initiative.relation.manage` (plus `initiative.project.manage` when the body carries `resolve`) | `core` | body `InitiativeRelationCreate`; `Idempotency-Key` required; `201` + `InitiativeRelation`; a project-link overlap is `422 initiative_project_conflict` unless the opt-in `resolve` of 4.2a is sent (owner-approved Dec 3 2026, W1B7-P7) |
| reorder | `PATCH /v1/initiative-relations/{id}` | `initiative.relation.manage` | `core` | body `{position: {after_id} or {before_id} or "first" or "last"}`; only the position among siblings of that parent changes; a reorder never creates a project-link conflict, so it has no `resolve` field |
| remove parent | `DELETE /v1/initiative-relations/{id}` | `initiative.relation.manage` | `core` | `204`; neither initiative is deleted, no project link changes; a second delete is `404 not_found` (replay of the same `Idempotency-Key` returns the first `204`) |
| rollup | `GET /v1/initiatives/{id}/rollup` | `initiative.read` | `core` | `scope=all` (default: the initiative and all descendants) or `direct`; always computed for the caller |

Shapes (JSON; `id` fields are uuids):

| Schema | Fields |
|---|---|
| `InitiativeRelationCreate` | `parent_initiative_id` (required), `child_initiative_id` (required; an initiative slug is accepted and resolved), `position` (optional, as in reorder; default last), `resolve` (optional object `{strategy: "unlink_conflicting_projects", link_ids: [uuid]}`, 4.2a; owner-approved Dec 3 2026, W1B7-P7) |
| `InitiativeRelation` | `id`, `parent_initiative_id`, `child_initiative_id`, `sort_key`, `created_at`, `created_by_id`; expandable `parent`, `child` (initiative summaries); the create response also carries `removed_project_links[]` (`InitiativeProjectLink` with initiative and project summaries, at most 100) ONLY when a `resolve` request removed links, absent otherwise |
| `InitiativeRollup` | `initiative_id`, `scope`, `project_count`, `by_status_category {backlog, planned, started, completed, canceled}`, `by_health {on_track, at_risk, off_track, none}`, `completed_project_count`, `sub_initiative_count`, `depth_below` (levels under this initiative, 0 for a leaf); all counts are over the set of distinct projects the caller may read (RULE-67); no percentage field |

Errors (problem+json, `code` is an open string): `404 not_found` (unknown or unreadable id, byte-identical), `404 feature_disabled`, `409 initiative_relation_exists` (`extensions.relation_id`), `422 initiative_cycle` (`extensions.path`: initiative ids from the child down to the parent, only initiatives the caller can read, max 10; never names an unreadable one), `422 initiative_depth_exceeded` (`extensions.max_depth` 5, `extensions.resulting_depth`), `422 initiative_not_linkable` (an end is archived or deleted; `extensions.initiative_id`), `422 validation_failed` with field code `same_initiative` (self link), `403 forbidden`, `409 idempotency_key_reuse` / `request_in_progress` (conventions), `429 ratelimited`. Rate-limit cost: 1 per object; rollup = 5.

Concurrency: there is no `expected_version` on a link (it has only a position). Two writers that would together close a cycle or exceed depth are serialised by the per-workspace advisory lock (RULE-64); the second fails with `initiative_cycle` or `initiative_depth_exceeded`.

### 4.1a Initiative properties (Dec 3 2026; including them is owner-approved W1B7-O7, the status set is owner-approved W1B7-P8, the label mechanism was decided by the assistant on the owner's delegation W1B7-P9 and confirmed by the owner Dec 3 2026 (batch 39, B39-6 h), the after-release shapes are owner-approved in principle W1B7-O8; `data-model/04` 5.4, 5.13, 5.17)

Same conventions and flag as 4.1. These are additions to the existing initiative resource and routes, not new endpoints.

| Field or filter | Where | Notes |
|---|---|---|
| `status` | `Initiative`, `POST/PATCH /v1/initiatives`, filter `status` (multi-value) | enum `proposed, planned, active, completed, canceled`, single choice, default `planned`; replaces `planned, started, completed, canceled` (owner-approved Dec 3 2026, W1B7-P8: statuses Proposed, Planned, Active, Completed, Canceled, default Planned); event `initiative.status_changed` (existing); `started_at` is set when the status first becomes `active` |
| `priority` | same | integer 0 to 4 (0 none, 1 urgent, 2 high, 3 medium, 4 low), same scale as projects; sort and group by priority, None last; `initiative.updated` carries `priority` in `changed[]` |
| `label_ids` | same, filter `label_id` (multi-value, any of) | ONE shared label set (decided by the assistant on the owner's delegation Dec 3 2026, W1B7-P9; confirmed by the owner Dec 3 2026 (batch 39)): the rows of `project_labels` (`data-model/04` 5.4, called planning labels in prose, table name unchanged) whose `applies_to` contains `initiative`, through `initiative_label_assignments` (5.17); `label_ids` replaces the set (idempotent); at most 20 (proposal awaiting owner); `initiative.updated` carries `label_ids` in `changed[]`; labels are managed on Settings > Initiative labels (`/admin/initiative-labels`, a view of the same table filtered by `applies_to`) with atom `project.label.manage`; label CRUD gains `applies_to` (array of `project`, `initiative`, at least one, default `[project]`); removing a scope that still has assignments is `409 label_scope_in_use` |
| saved views | existing `/v1/views` with `entity_type=initiative` | built-in system views `initiatives.active` (status `active`), `initiatives.planned` (status `planned`), `initiatives.all` (workspace scope, the tabs Active, Planned, All) plus custom views; filter keys `status`, `priority`, `owner`, `label`, `health`, `target_date`, `start_date`, `parent` (registry of F07 extended); `view.*` events and atoms unchanged |
| after the first release: `lead_team_id`, `visibility` | `Initiative`, PATCH, filter `lead_team` | owner-approved IN PRINCIPLE Dec 3 2026 (W1B7-O8, the owner said yes if simpler, clearer and secure): `lead_team_id` single team (`null` = No lead team); `visibility` `workspace` (default) or `team`; `team` = readable only by the lead team's members, the initiative owner and holders of `initiative.edit`, NOT derived from the projects (design and the two rejected alternatives in `data-model/04` 5.13); no new table; built by U-F10-64 to U-F10-68, not in the first release |
| after the first release: label groups | label CRUD (`parent_id`) | REQUIRED parity (owner rule D-B), timing and shape accepted by the owner Dec 3 2026 (batch 39) (W1B7-O9): `project_labels.parent_id` self FK, one level; U-F10-73 to U-F10-75 |
| after the first release: initiative id `I-n` | `Initiative.number`, `Initiative.identifier` (`I-12`); `{id}` also accepts `I-12` | REQUIRED parity, accepted by the owner Dec 3 2026 (batch 39) (W1B7-O9): per-workspace counter like issue numbers, no new table; U-F10-76, U-F10-77 |
| after the first release: initiative resources | `GET/POST /v1/initiatives/{id}/resources`, `PATCH/DELETE .../resources/{resource_id}` | REQUIRED parity, accepted by the owner Dec 3 2026 (batch 39) (W1B7-O9): the `project_resources` mechanism (link or file, 5.7) reused with a nullable `initiative_id`, no new table; atom `initiative.edit`; events `initiative.resource_added|removed` (`catalogs/addenda/F10d-events.md`); U-F10-78, U-F10-79 |

Errors: `422 validation_failed` with field codes `invalid_status`, `invalid_priority`, `label_not_found` (unknown, archived or unreadable label id, or a label whose `applies_to` lacks `initiative`), `too_many_labels`; plus `409 label_scope_in_use` (removing `project` or `initiative` from a label's `applies_to` while assignments of that kind exist; `extensions.assignment_count`); no other new error code.

### 4.2 Project-initiative links API (Dec 3 2026, owner-approved W1B7-Q1; resolve option owner-approved W1B7-P7; paths added to `contract/initiatives.yaml` (file created by U-F10-47) by U-F10-53, this section is normative)

A project belongs to zero or more initiatives. The resource `Project` no longer carries `initiative_id`; it carries `initiatives[]` (read-only, `[{id, name, slug}]`, only initiatives the caller can read, ordered by name; empty while the flag is off). `Project` has no `initiative_id` field and the table has no such column (owner-approved Dec 3 2026, W1B7-O6). Every route answers `404 feature_disabled` while `planning.initiatives_enabled` is off and `404` to guests and customers.

| Operation | Route | Atom | Entitlement | Notes |
|---|---|---|---|---|
| list initiatives of a project | `GET /v1/projects/{id}/initiatives` | `project.read` and `initiative.read` | `core` | keyset `first/after`; the same as `Project.initiatives[]` with link ids |
| add a project to an initiative | `POST /v1/projects/{id}/initiatives/{initiative_id}` | `initiative.project.manage` and `project.read` | `core` | `Idempotency-Key` required; `201` + `InitiativeProjectLink`; body optional `{position, resolve}` (`resolve` per 4.2a; the response then also carries `removed_project_links[]`) |
| remove | `DELETE /v1/projects/{id}/initiatives/{initiative_id}` | `initiative.project.manage` | `core` | `204`; a second delete is `404 not_found` (replay of the same `Idempotency-Key` returns the first `204`); neither the project nor the initiative changes otherwise |
| list projects of an initiative | `GET /v1/initiatives/{id}/projects` | `initiative.read` | `core` | `scope=direct` (default, the links of this initiative) or `all` (the distinct set of RULE-67); ordered by link `(sort_key, id)` for `direct`; only projects the caller can read; no hidden count |
| add (initiative side) | `POST /v1/initiatives/{id}/projects` | `initiative.project.manage` | `core` | body `{project_id (uuid or slug), position?, resolve?}`; same rules and answers as the project-side route |
| reorder / remove (initiative side) | `PATCH /v1/initiatives/{id}/projects/{project_id}` / `DELETE /v1/initiatives/{id}/projects/{project_id}` | `initiative.project.manage` | `core` | PATCH body `{position: {after_id} or {before_id} or "first" or "last"}`; only the position inside this initiative changes |

| Schema | Fields |
|---|---|
| `InitiativeProjectLink` | `id`, `initiative_id`, `project_id`, `sort_key`, `created_at`, `created_by_id`; expandable `initiative`, `project` (summaries) |

Errors (problem+json, `code` is an open string): `404 not_found` (unknown or unreadable initiative or project, byte-identical), `404 feature_disabled`, `409 initiative_project_exists` (`extensions.link_id`), `422 initiative_project_conflict` (the project is linked to an ancestor or descendant of this initiative, or a new hierarchy edge would put a linked project under an initiative and its ancestor; the body is specified in 4.2a: `extensions.conflicts[]`, `extensions.resolve_available`, `extensions.resolve`), `409 resolve_stale` (4.2a), `422 initiative_not_linkable` (initiative archived or deleted; `extensions.initiative_id`), `403 forbidden`, `409 idempotency_key_reuse` / `request_in_progress`, `429 ratelimited`. Rate-limit cost 1 per object (a resolve costs 1 plus one per removed link). The same `422 initiative_project_conflict` is returned by `POST /v1/initiative-relations` (4.1). Without the opt-in the server never removes a link by itself.

Concurrency: no `expected_version` on a link. Link writes and hierarchy writes take the same per-workspace advisory lock (RULE-64), so a link insert and a parent-edge insert that would together create a conflict serialise and the second fails.

### 4.2a Resolving a project-link conflict on the server (owner-approved Dec 3 2026, W1B7-P7; replaces the earlier client-side guided resolve)

**Batch 39 (Dec 3 2026):** the owner accepted the exact request shape of this section (body object `resolve {strategy, link_ids}`, exact `link_ids`, 100-link cap, `409 resolve_stale`) and the timing and shape of the after-release items (undo of a resolve U-F10-72, label groups, `I-n`, resources, U-F10-73 to U-F10-80).

**Default (unchanged):** `POST /v1/initiative-relations`, `POST /v1/initiatives/{id}/projects` and `POST /v1/projects/{id}/initiatives/{initiative_id}` reject an overlap with `422 initiative_project_conflict` and change nothing. Relation and link reorders (`PATCH`) cannot create an overlap and have no `resolve` field. Problem body `extensions` (readable items only, never an unreadable name, id or count):

| Field | Content |
|---|---|
| `conflicts[]` | at most 10 of `{project: {id, name, slug}, keep_initiative: {id, name}, remove_initiative: {id, name}, link_id}`; `keep_initiative` is the ancestor side that stays, `remove_initiative` is the side a resolve would unlink |
| `conflict_total` | number of conflicting links, counted only over readable items |
| `resolve_available` | `true` only when every conflicting link, project and initiative is readable by the caller, the caller holds the atoms below and the total is at most 100; otherwise `false` with no reason that names anything unreadable |
| `resolve` | present only when `resolve_available`: `{strategy: "unlink_conflicting_projects", link_ids: [uuid, ...], would_remove_count: N}` (all ids, at most 100) |

**Opt-in request field** (name `resolve`, in the JSON BODY, not the query): `{ "strategy": "unlink_conflicting_projects", "link_ids": [ ... ] }`. The conventions (`12-api-conventions.md`, idempotency) hash method, route, path parameters and the JSON body but not the query string, so a flag in the query would let a replay with and without the opt-in share one `Idempotency-Key`; in the body it is part of the hash. `strategy` has one value today; any other value is `422 validation_failed` (field code `invalid_resolve`). `link_ids` is the list the 422 returned; a missing list is `invalid_resolve`.

**What the server does** (one transaction, under the SAME per-workspace advisory lock as RULE-64, so a link write, an edge write and a resolve all serialise): (1) recompute the conflict set; (2) require it equals `link_ids` exactly, else `409 resolve_stale` with the new `422`-style `extensions` and nothing changes (this makes "remove exactly the listed links" true even if another writer changed links after the dialog was shown); (3) require `resolve_available` (otherwise `422 initiative_project_conflict` as without the opt-in); (4) delete exactly those links; (5) insert the edge or link; (6) emit `initiative.project_removed` for every removed link with `reason=hierarchy_resolve` and the same `change_group_id` as the main event (`initiative.parent_added` or `initiative.project_added`); (7) write one `audit_log` entry, action `initiative.hierarchy_resolved` (level `log`; before = the removed links, after = the new edge or link, actor, request id); (8) answer `201` with the created `InitiativeRelation` or `InitiativeProjectLink` plus `removed_project_links[]`. Which links go: for a new edge A -> B, every link of a conflicting project to an initiative in `descendants-or-self(B)` (the ancestor side stays; "N projects will be removed from <B or descendant> to keep <A> as parent of <B>"); for a new link of project P to X, every existing link of P to an ancestor or descendant of X (the requested link wins).

**Permissions and gates:** a relation resolve needs `initiative.relation.manage` AND `initiative.project.manage` (workspace scope; both exist, no new atom); a link resolve needs `initiative.project.manage`; a caller lacking an atom gets `403 forbidden` and nothing changes. Entitlement `core`. Never silent: the server removes a link only with the opt-in and the exact `link_ids`.

**Idempotent:** the same `Idempotency-Key` replays the stored `201` body (at most 100 removed links, well under the 64 KB replay limit); a new request after success finds the edge or link already present (`409 initiative_relation_exists` or `initiative_project_exists`) and removes nothing; sending `resolve` when nothing conflicts is an ordinary create with `removed_project_links: []`.

**Undo:** NOT in the first release. Undoing must also delete the new edge (re-linking the projects while the edge exists is exactly the overlap RULE-72 forbids) and restore up to 100 links with their positions in one step, and a later edit may make the restore invalid; that needs a server-held undo token. It is U-F10-72 (after the first release, accepted by the owner Dec 3 2026 (batch 39)). In the first release the toast has no Undo; it names the count and lists the removed projects, history shows each removal (`planning_events`), and a user can restore by removing the new edge and re-adding the links.

### 4.3 Issue labels attached to an initiative (AFTER the first release; batch 38, Dec 3 2026; set semantics and `initiative.edit` owner-approved, everything else adopted by the owner, batch 39; ADR-015 13.10)

Not a Linear parity feature (Linear's schema has no such link, verified Dec 3 2026). The labels are the ordinary issue labels (`labels`, `data-model/02` 3.8), not initiative labels. Table `initiative_issue_labels` (ADR-015 13.10, +1 table, 380 tables, generated in `data-model/04` 5.18). Every route answers `404 feature_disabled` while `planning.initiatives_enabled` is off and `404` to guests and customers. Conventions as in 4.1 (`Idempotency-Key` on POST and DELETE, problem+json, `x-write-envelope: bare`).

| Operation | Method and path | Atom | Notes |
|---|---|---|---|
| list attached labels | `GET /v1/initiatives/{id}/issue-labels` | `initiative.read` | `InitiativeIssueLabel {id, initiative_id, label {id, name, color, team_id}, created_at, created_by_id, issue_count}`; `issue_count` is viewer-computed (RULE-82); keyset `first/after` |
| attach | `POST /v1/initiatives/{id}/issue-labels` body `{label_id}` | `initiative.edit` | `201` + row; same label already on THIS initiative: `200` + the existing row; replay of the same key returns the first answer |
| detach | `DELETE /v1/initiatives/{id}/issue-labels/{label_id}` | `initiative.edit` | `204`; no issue row is touched; a second delete is `404 not_found` (a replay of the same key returns the first `204`) |
| label picker | `GET /v1/labels?include=initiative` | `label.read` | adds `initiative {id, name}` to a label that is attached, only when the caller can read that initiative; otherwise only `attached: true` |
| rollup | `GET /v1/initiatives/{id}/rollup` (extended) | `initiative.read` | new object `issues {total, completed, by_status_category, overdue}` over the set of RULE-82 |
| issue filter | filter field `initiative` on issues (`GET /v1/issues`, saved views, query language) | `issue.read` | `initiative = X` and `initiative in (X, Y)`; X includes descendants; matches through the project and through attached labels; the issue list column `initiatives` returns the first initiative and a count for the page |

Errors: `404 not_found` (unknown or unreadable initiative or label, byte-identical), `404 feature_disabled`, `403 forbidden`, `409 label_already_attached` (another initiative holds it; `extensions.initiative_id` only when the caller can read it), `409 label_attached_to_initiative` (on `DELETE /v1/labels/{id}` and on a merge of an attached label; detach first), `422 label_not_attachable` (a group or archived label), `422 label_limit_exceeded` (20 per initiative), `409 idempotency_key_reuse` / `request_in_progress`. Sync entity `InitiativeIssueLabel` (provider added by U-F10-82 to the set of U-F10-38). Events: attach and detach ride `initiative.updated` with `issue_label_ids` in `changed[]`; no new event, no new atom (`catalogs/addenda` unchanged).

### 4.4 Delete with "Convert to a label" (AFTER the first release; the concept is owner-approved Dec 3 2026, the mechanics were adopted with the owner's answers, batch 39; ADR-015 13.10)

`DELETE /v1/initiatives/{id}` is unchanged (Delete only, atom `initiative.delete`). New:

| Operation | Method and path | Atom | Notes |
|---|---|---|---|
| preview (step 3 counts) | `GET /v1/initiatives/{id}/convert-preview?label_name=&apply_projects=&apply_labels=` | `initiative.delete` | `{projects, sub_initiatives, attached_labels, issues_to_label, issues_already_labelled, updates, label_name_taken, label_id_if_taken}`; counts viewer-computed |
| start | `POST /v1/initiatives/{id}/convert-to-label` body `{label_name, reuse_label_id?, apply_projects, apply_labels}` | `initiative.delete` + `label.create` + `label.assign` (workspace scope, no new atom) | `Idempotency-Key` required; `202 {job_id}`; `409 label_name_taken` (with `extensions.label_id`, the UI offers reuse), `422 convert_too_large` (more than 5,000 linked projects), `409 conversion_in_progress`, `404`, `403` |
| status | `GET /v1/initiative-conversions/{job_id}` | the starting actor or an admin | `{state, done, total, label_id, drift {projects, labels}, errors[]}`; SSE `job:<id>` `initiative_convert.progress` |
| cancel | `POST /v1/initiative-conversions/{job_id}/cancel` | the starting actor or an admin | stops after the current chunk; the label and the applied issues stay; the initiative is not deleted |

The worker applies the label in keyset chunks of 500 (idempotent `ON CONFLICT DO NOTHING`, cursor in the job row), then finalises (project links removed in chunks of 250, label links removed, initiative soft-deleted, audit entry). The label is applied BEFORE anything is removed; a failure never leaves a deleted initiative without its label. See ADR-015 13.10 for what happens to projects, sub-initiatives, updates, links, activity and saved views.

## 5. Events, notifications, webhooks, realtime

**Emitted** (catalogue names, `catalogs/events.md` 3.8 and addenda 03/04; all written with the change in one transaction, rollup `project.updated` once per transaction with `changed[]` and `updated_from`):

| Trigger | Events |
|---|---|
| create | `project.created` (`template_id?`), plus `project.template_applied` (F10 addendum), `milestone.created` x n, `project.member_added` x n, `project_role_default.updated` per field |
| patch | `project.updated` (+`changed[]` may contain `team_ids`, `label_ids`, `custom_fields.<key>`), `project.status_changed`, `project.health_changed` (`source=manual`), `project.lead_changed`, `project.dates_changed` (`via=form|roadmap_drag`, `previous`) |
| archive / unarchive / delete / restore | `project.archived`, `project.unarchived`, `project.deleted`, `project.restored` |
| members | `project.member_added`, `project.member_removed` |
| dependency | `project.dependency_added` (payload `date_conflict`), `project.dependency_removed` (emitted from both projects' viewpoint: two rows with `type` blocks/blocked_by) |
| resource | `project.resource_added`, `project.resource_removed` |
| update | `project_update.created|updated|deleted`; with changed health also `project.health_changed` (`source=update_post`) |
| milestone | `milestone.created|updated|deleted`, `milestone.reached` (consumer) |
| counters | `project.progress_recomputed` (consumer; not sent to webhooks) |
| auto health | `project.health_changed` (`source=auto`) when auto-applied; `project.health_suggested` (F10 addendum) otherwise |
| labels / templates | `project_label.created|updated|deleted`, `project_template.created|updated|deleted` |
| share | `share_link.created`, `share_link.revoked`, `share_link.expired`, `share_link.accessed` (sampled 1/100; extra `restricted_excluded`) |
| export | `roadmap.exported` (F10 addendum) |
| favorites | `favorite.added|removed` target_type `project` or `roadmap` |
| initiative hierarchy (Dec 2 2026) | `initiative.parent_added`, `initiative.parent_removed` (addendum `F10b-events`); reorder emits `initiative.updated` on the parent with `changed[]` containing `child_order` |
| project-initiative links (Dec 3 2026) | `initiative.project_added`, `initiative.project_removed` (addendum `F10c-events`); reorder emits `initiative.updated` on the initiative with `changed[]` containing `project_order` |

**Consumed**:

| Event | Consumer (F10) | Action |
|---|---|---|
| `issue.created|completed|canceled|reopened|deleted|restored|project_changed|milestone_changed|estimate_changed|security_level_changed` | `events-rollups` handler `ProjectCounters` | debounce 5 s per project and per milestone, recompute counters (section 8.4), emit `project.progress_recomputed`, `milestone.reached` |
| `member.removed`, `user.deleted` | `project-cleanup` | delete `project_members`, `project_subscribers`, `project_role_defaults` rows of the user; clear `lead_id` (set null, emit `project.lead_changed`); keep authored updates |
| `team.archived` | `project-cleanup` | remove team from `project_teams`; if it was primary choose the oldest remaining team; if none remain set `visibility` unchanged and mark project `no_teams` warning (RULE-9) |
| `rule.deleted` | `project-cleanup` | none (reminder rules are owned by 06) |
| `config.published` (fields) | cache invalidation | refresh `project` custom field defs in sync bootstrap |
| `customer.deleted` | `roadmap-shares` | revoke shares with `restrict_customer_id` = that customer |
| `customer.project_linked`, `customer.project_unlinked` | `roadmap-shares` | invalidate share render cache (ETag) of shares restricted to that customer |
| `organization_grant.created`, `organization_grant.updated`, `organization_grant.revoked`, `organization_grant.expired` | `project-cleanup` | for `scope_type='project'|'team'`: refresh grantee project lists, send sync `access_revoke` on revoke/expiry (F02 4.4) |

**Notifications** (catalogue 4.2, no new types): `project_update` to lead, members, subscribers on `project_update.created`, `project.status_changed`, `project.health_changed`, `project.dates_changed`, `project.dependency_added`, `milestone.reached`; `assignment` on `project.lead_changed` (new lead) and `project.member_added`; `mention` for update mentions. The actor never self-notifies unless pref says. Customers and guests never get project notifications.

**Webhooks**: models `Project`, `ProjectUpdate`, `Milestone` per catalogue 4.x. Class B resources are delivered in full except permission-gated fields (`custom_fields` of a project are included; a field that is restricted by atom `field.<key>.view` is omitted). `project.progress_recomputed` is not delivered.

**Realtime/sync**: entity types `project`, `project_label`, `milestone`, `project_dependency`, `project_member`, `project_update` (and, with the flag on, `initiative`, `initiative_update`, `initiative_relation`, `initiative_project`) ride the sync change packets (visible fields only; revoked access sends `access_revoked` tombstone). Channels: `ws` for project entities, user channel for favorites. Roadmap shares are not realtime (poll every 5 min while open, `ETag`).

## 6. Permissions and visibility

Atoms exactly as section 4. New atom `project.subscriber.manage` in `catalogs/addenda/F10-permissions.md`; new atom `initiative.relation.manage` (W1B7-H4, owner-approved Dec 5 2026 (batch 44, B44-13)) in `catalogs/addenda/F10b-permissions.md`; new atom `initiative.project.manage` (owner-approved Dec 3 2026, W1B7-O5) in `catalogs/addenda/F10c-permissions.md`. Events addendum in `catalogs/addenda/F10-events.md`.

**Scopes**: workspace, team, project (assignments of role at scope `project` via `member.role.assign` in domain 01; `project_members` is notification/membership only and is **not** a permission source).

**Project read rule** (internal members): readable if the actor holds `project.read` at workspace scope, at the project scope, or at scope team for any team in `project_teams`. A project spanning a private team is visible to everyone who can read any of its teams; issue content inside stays gated by issue visibility (listing issues in the project tab shows only issues the actor can read; counts use the predicate when `restricted_count>0`, RULE-27).

**Create rule**: `project.create` at workspace or at team scope for every team in `team_ids` (D-F10-1, default: at least one team where the actor has the atom, and all teams must be readable by the actor).

**Edit rule**: `project.edit` with `own_only` means actor is lead or creator. Lead change requires `project.member.manage`. Changing `team_ids` requires `project.edit` plus read on every added team.

**Customers**: no access (atom member types internal/guest). **Guests**: only through share link principal, `visibility='customer_visible'`, never issues of `visibility='internal'`, never restricted issues (security levels), fields listed in `hide_fields` stripped server side.

**Issue security levels (S1)**: stored counters count all issues; every endpoint that returns `counts` computes visible counts via `CountsResolver` when `restricted_count > 0` and the viewer lacks override, and sets `hidden_count`. Graph sums `security_level_id = NIL` plus `security.VisibleLevelIDs`. Customer/guest/link get `hidden_count = null`.

**Audit** (`audit_log`): all writes `log` per atoms (status, dates, lead, visibility changes record before/after); share create/revoke and `member.role.assign` at project scope `security`; export `roadmap.exported` `log`; roadmap drag writes `project.dates_changed` with `via=roadmap_drag` (audited per ui/planning.md 3).

## 7. Business rules and edge cases

Numbered, each testable (RULE-n). i18n keys in brackets.

**Projects**
1. RULE-1: `name` 1..200 chars, unique case-insensitive among non-deleted projects of the workspace; duplicate -> 409 `name_taken` [`projects.err.name_taken`].
2. RULE-2: `slug` defaults to `slugify(name)` + `-` + 4 chars base36 random; unique per workspace case-insensitively; collision on explicit slug -> 409 `slug_taken`. Slug is editable (`project.edit`) but old slugs do not redirect; ids always resolve.
3. RULE-3: `target_date >= start_date` when both set; violation -> 422 `validation_failed` field `target_date` [`projects.err.dates_order`]. Dates are plain dates (no timezone conversion).
4. RULE-4: status machine is free-form (any to any) except timestamps: first entry into `started` sets `started_at` (kept); entering `completed` sets `completed_at`, clears `canceled_at`; entering `canceled` sets `canceled_at`, clears `completed_at`; leaving `completed`/`canceled` clears the matching timestamp. Setting `completed` with open issues succeeds and returns warning `open_issues_on_complete` with `count`.
5. RULE-5: `priority` 0..4; `priority_sort` generated (none last).
6. RULE-6: a project needs >=1 team; `primary_team_id` must be in `team_ids` (default first); exactly one primary (partial unique index).
7. RULE-7: `visibility='customer_visible'` requires at least one team and `project.edit`; switching back to `internal` revokes nothing at link level but the project disappears from live shared roadmaps at next read.
8. RULE-8: `PATCH` uses `expected_version`; mismatch 409 with current object; sync mutations send it. Non-conflicting concurrent field edits merge: a stale PATCH touching only fields that did not change since `expected_version` is accepted (field-level LWW), otherwise 409.
9. RULE-9: a project whose teams were all archived keeps working but shows warning `no_teams`; creating issues is blocked until a team is added [`projects.warn.no_teams`].
10. RULE-10: archive keeps data and hides from default lists (`include_archived=true` shows); issues keep `project_id`; archived project cannot receive new issues (issue service rejects `project_archived`); unarchive restores.
11. RULE-11: delete is soft (30 d). Issues keep `project_id` NULL-ed only on purge (`SET NULL`); during soft delete issue lists hide the project chip. Restore within 30 d restores milestones, updates, dependencies, resources, members. Undo toast `Mod+Z` calls restore.
12. RULE-12: plan limit: Free plan has `core` only; max projects is not limited. `projects_adv` features return 402 on Free.
13. RULE-13: import/sync origin: projects created by importers carry `origin`; synced projects (origin_kind synced) reject PATCH of synced fields (name, status, dates) with 422 `origin_locked` unless `?force=true` with `project.edit` + admin role; edits to local-only fields (labels, custom fields, members, role defaults) are allowed.
14. RULE-14: tenant isolation: every query includes `workspace_id`; RLS standard; `id`/`slug` lookups of another workspace return 404 not 403.

**Health, progress, graph**
15. RULE-15: health is set only by posting an update (`POST .../updates`), by manual PATCH of `health` (creates a system update `is_system=true` with body "Health set to X by <user>"), or by accepted auto-suggest. `health_source` follows the last writer.
16. RULE-16: auto-suggest (`projects.auto_health_suggest`, default off) runs nightly for projects `status in (started)` with both dates set: `expected = clamp((today - start) / (target - start), 0, 1)`; `actual = progress_pct/100`; `gap = expected - actual`; suggested = `on_track` if gap <= 0.10, `at_risk` if gap <= 0.25, else `off_track`; if `today > target_date` and not completed: `off_track`. It only **applies** (health set, `health_source='auto_suggested'`, `project.health_changed source=auto`) when no manual update exists within the last 14 days AND setting on; otherwise it stores the suggestion (`project.health_suggested`) shown as a chip with "Accept".
17. RULE-17: `progress_basis` per project (null = setting `projects.progress_basis`, default `issue_count`). `progress_pct = round(100 * completed / scope, 2)` using counts or estimates; scope 0 -> 0; scope = non-canceled issues; completed = `status_category='completed'`.
18. RULE-18: `scope_changed_since_start` = `scope_count_now - scope_count_at(first snapshot on/after started_at)` (can be negative); `0` when never started. Shown as "+12 scope since start" in header.
19. RULE-19: snapshots are written nightly per workspace timezone per level present (04 5.10); the graph appends one live row (`is_live=true`) for today computed on demand and not stored. Graph range default: `start_date` (or `started_at`, or first snapshot) to `max(today, target_date)`, capped at 730 days.
20. RULE-20: `ideal` line = straight line from first scope value at range start to final scope at `target_date`; `forecast_date` = date when `scope - completed` reaches 0 at the last-28-day completion rate, null if rate 0 or no target.
21. RULE-21: when `estimate` basis is selected but >50% of issues have no estimate the UI shows hint "Estimate coverage 38%" (computed from counters: issues with estimate / scope; field `estimate_coverage_pct` is derived by graph endpoint extension in `Graph.series` is not needed: shown only on Overview via `GET /projects/{id}?include=estimate_coverage` computed live count; optional, no schema).

**Updates**
22. RULE-22: update requires `health` and non-empty `body.text` (<= 20,000 chars); inserts, then in the same transaction sets `projects.health, health_source='manual', latest_update_id, latest_update_at`, copies `scope_snapshot` v1 `{v,scope_count,completed_count,progress_pct,target_date,suggested_health}`, records mentions, adds mentioned users as `project_subscribers(source='mention')`, adds the author as subscriber if not yet (`source='auto'`).
23. RULE-23: editing an update (`edited_at` set) re-evaluates new mentions only; changing `health` of the **latest** update also updates `projects.health`; editing older updates never changes project health. Delete (soft) of the latest update re-points `latest_update_id` to the previous non-deleted update and restores its health (or null when none).
24. RULE-24: reminders are **off by default**. The workspace setting `projects.update_reminder_cadence_days` is null by default and the template's reminder rule is created disabled. When a rule is enabled by an admin it sends a `project_update` notification (summary_key `projects.reminder.update_due`) to the lead (fallback: members with `project.update.post`) when `status = started` and the latest non-system update is older than `cadence_days`; max one reminder per project per cadence period; no reminder for paused/completed/canceled/archived. Reminder never posts an update itself (`is_system` updates exist only for manual health set and auto health apply).
25. RULE-25: updates of a deleted/archived project are read-only.

**Counts, restricted**
26. RULE-26: counters are maintained by the consumer (debounce 5 s) and hourly reconciled; drift beyond 1 triggers a corrective recompute and a metric `planning_counter_drift_total`. After an issue event, the API serving counts may lag <= 10 s p95; clients may show optimistic local deltas.
27. RULE-27: when `restricted_count > 0` and viewer has no override, `counts` come from one predicate query (SQL 8.4b) and `hidden_count = restricted_count - restricted visible` (null for customer/guest/link).

**Dependencies**
28. RULE-28: `blocker <> blocked`; unique pair; acyclic via deferred trigger `project_dependency_acyclic` (depth 50); a violating insert returns 422 `dependency_cycle` with the path. Both projects must be readable by the actor; adding requires `project.dependency.manage` on **either** project (not both) and write access is audited on both.
29. RULE-29: `date_conflict` (read-time): `anchor_date(blocker, anchor_blocker) > anchor_date(blocked, anchor_blocked)` where start anchor uses `start_date`, end anchor `target_date`; if a needed date is null, no conflict. Conflicts surface as warnings on add and on date patches (`dependency_date_conflict`), non-blocking.
30. RULE-30: max 200 dependencies per project; deleting a project removes edges (soft delete keeps them, hidden until restore).

**Milestones**
31. RULE-31: name unique within project case-insensitive (409 `name_taken`); `target_date` may exceed project target (warning `target_before_milestone`); milestone moves with issues: setting `issues.milestone_id` to a milestone of another project is rejected by 02 (`milestone_has_other_project`); changing an issue's project clears its milestone (event `issue.milestone_changed`).
32. RULE-32: `milestone.reached` fires once when `scope>0 and completed=scope` first becomes true (`completed_at` set); reopening clears `completed_at` without an event; re-reaching fires again only after a reopen.
33. RULE-33: deleting a milestone keeps its issues in the project (`milestone_id` cleared, event per issue via batch).

**Labels, resources, members**
34. RULE-34: project labels are workspace-wide, unique case-insensitive; delete with `merge_into` moves assignments; max 50 labels per project.
35. RULE-35: resource `link` url must be `https://` (rejected: `javascript:`, `data:`, `http:`), max 2048; `file` attach checks `files.purpose in (project_resource)` and that the file belongs to the workspace; max 100 resources per project.
36. RULE-36: lead is auto-added to `project_members` and `project_subscribers`; removing the lead from members is rejected (422) — change lead first. Max 500 members.
37. RULE-37: role defaults: `PUT` replaces the full set; a field with explicit empty `user_ids` is stored as one NULL-user row (explicit none, blocks team defaults); users must be active internal members; inheritance on issue create is resolved by 03 (project -> team+type -> team -> workspace) and applies at issue creation only (never rewrites existing issues).

**Custom fields**
38. RULE-38: project custom fields exist only if `custom_field_defs.entity_type='project'`; values validated by `fieldcfg.ValidateValue`; unknown key -> 422; required is not enforced for projects (D-F10-5); archived field values are kept but not returned; type convert (03) rewrites `projects.custom` inside 03's job.
39. RULE-39: `custom_fields` appear in list columns, group-by (select, user types), filter `custom_fields.<key>` (comparators per type), roadmap filters and export columns (limited to 5 custom columns).
40. RULE-40: custom field value limits: text 2000 chars, multiselect 50 values; total `custom` JSON <= 32 KB.

**Delegation (rule hooks)**
41. RULE-41: `rule.manage.team` for a project-scoped rule is effective when `rules.leads_can_manage` is true for the project's **primary team** and the actor is Developer lead/Support lead of **any** team of the project (via `ProjectTeams.TeamsOf`); owners/admins use plain `rule.*` atoms.
42. RULE-42: rule scope items of type `project` are validated against `projects` (exists, not deleted); on `project.deleted` and `project.archived` F10 calls `RuleScopeCleanup.OnProjectGone` which pauses rules whose only scope is that project (`pause_reason='broken_reference'`); `project.restored` does not auto-resume (admin action).
43. RULE-43: template reminder rule is created via `rules.CreateFromDefinition` disabled, scope item `project=<new project id>`, `owner_id` = project creator, `run_as` system; it is never enabled by F10. Creating it needs `rule.create` OR template `update_reminder.enabled=false` creation is allowed for anyone with `project.create` because it is disabled (RULE-44).
44. RULE-44: if the creator lacks `rule.create` and the plan lacks `rules`, the reminder rule is skipped silently (response warning code not defined; event payload `reminder_rule_id: null`). Project creation never fails because of the reminder rule.

**Templates**
45. RULE-45: applying a template is a one-time copy; later template edits do not change projects. Application is atomic: project, labels (created if missing by name only if actor has `project.label.manage`, otherwise skipped), milestones (`target_date = base + offset_days`, base = `start_date` else creation date), issues (<=100, created through `issues.CreateInternal` as the actor with project set, team = primary team, issue type by key with fallback to team default type, role defaults from this project already applied), role defaults, documents (`docs.CreateFromTemplate`), reminder rule. Any failure rolls back everything (422 `template_invalid` with `extensions.step`).
46. RULE-46: `is_default` template per team (partial unique); at most one workspace-wide default; the create dialog preselects `team default > workspace default > none`.
47. RULE-47: template referencing a deleted user/label/field key is accepted at save but dropped at apply with a note list returned in `project.template_applied.skipped`.
48. RULE-48: "create template from project" copies metadata, milestones as offsets from `start_date` (or 0..), role defaults, optional issue titles (not statuses/assignees), documents are not copied.

**Roadmap**
49. RULE-49: items = projects overlapping window `[from, to]`: `start_date <= to AND coalesce(target_date, start_date) >= from`; projects with only one date render as a point/short bar (14 days); projects with no dates go to `unscheduled`.
50. RULE-50: drag writes through `PATCH /projects/{id}` `via=roadmap_drag`, requires `project.edit` (`own_only` honoured per item `can_edit`); dragging the whole bar shifts both dates keeping duration; dragging an end changes one date; resulting `target < start` is prevented client side and rejected server side.
51. RULE-51: dependency arrows from blocker anchor to blocked anchor; conflict arrows are red with text "Starts 12 d before blocker ends"; dragging shows live conflict state; dependencies where either side is not visible to the viewer are omitted.
52. RULE-52: filters: team, lead, label, status, priority, health, custom fields; saved filter in URL and in `saved_views` (`entity_type='project'` with `display.roadmap`); default filter excludes `completed` and `canceled` older than 30 days (`status` filter chip "Hide completed" default on).
53. RULE-53: zoom levels `month` (px/day 12), `quarter` (4), `year` (1.2); default `quarter`; today line; milestone markers diamonds at `target_date`.
54. RULE-54: export CSV max 5,000 rows, columns selectable, UTF-8 BOM, formulas escaped (`=,+,-,@,\t,\r` prefix with `'`); PNG authorised through `POST /roadmap/exports` format png (audit, rate-limit) and rendered client-side at <= 8,000 px width; items capped 500 for PNG with a notice.
55. RULE-55: **share link** (`share_links` target_type `roadmap`, `target_id null`, `mode='live'`): token 32 random bytes base64url, stored as sha256, shown once; expiry default `share.default_expiry_days` (30), max `share.max_expiry_days` (365), above max -> 422 `share_expiry_too_long`; revocable (`revoked_at`); `restrict_customer_id` must exist (`customer_not_found`); `restrict_mode='login'` requires an authenticated customer member of that org, `'visibility'` serves anonymously with that org's customer visibility filter. Config `filter` is stored as given then **always ANDed** with `visibility = customer_visible` and `archived_at is null`; the guest principal is never internal; `hide_fields` removes the listed properties from the payload (not only hidden in UI); `include_internal` and `include_restricted` keys are rejected by the schema. Restricted issues never affect counts shown to links: progress uses `CountsResolver` live predicate.
56. RULE-56 (D-F10-3 answered): a `restrict_customer_id` roadmap share shows **only projects linked to that customer via `customer_projects`** (F14 RULE-74) AND `visibility='customer_visible'`, still ANDed with the share `filter`; the renderer calls `customers.LinkedProjectIDs(ctx, customer_id)` and adds `p.id = ANY($ids)` (empty list -> empty roadmap, never "all"). Creating a restricted share for a customer with no linked projects succeeds but the dialog shows a warning "No projects are linked to this customer" with a link to the customer's Projects tab. Link/unlink events (`customer.project_linked|unlinked`) refresh live shares; shares without `restrict_customer_id` are unchanged.
56a. RULE-56a (cross-company grants, F02 RULE-70..75, Enterprise): in `cross_company` mode a `project` row in `organization_grants` makes the project visible read-only to the grantee organisation's internal members through the normal projects list and roadmap (L1c extension, shared `visibility` function; F10 adds no SQL of its own) with a "Shared by <org>" badge and no edit controls (`can_edit=false` computed from `GrantLevelResolver`); only issues owned by the grantor's teams count toward progress shown to the grantee; `team` grants surface the team's projects only if the project's own team set is entirely within the granted teams, otherwise the project needs its own grant. Roadmap share links and the guest principal never use grants. Revoke or expiry removes the project from the grantee within seconds (sync `access_revoke`).
57. RULE-57: expired or revoked token returns 404 with no detail (same as unknown token); `share_link.expired` is emitted by `tick-expiry`; a share whose creator loses `roadmap.share.manage` keeps working until revoked (admins see creator in list).
58. RULE-58: max 20 active roadmap shares per workspace (plan config), 429-style 422 `share_limit`.

**General**
59. RULE-59: all list endpoints use keyset with `(order value, id)`; no OFFSET.
60. RULE-60: every user-facing string is an i18n key; project status/health/priority names go through terminology (`term_key` `project`, `milestone`, status names).
61. RULE-61: favorites (`target_type='project'` or `'roadmap'`) are per user, max 200, dangling rows skipped at render.
62. RULE-62: optimistic UI mutations must roll back on 4xx/409 and show an actionable toast; the sync queue sends `Idempotency-Key` per mutation.

**Initiative hierarchy (Dec 2 2026, owner-approved multi-parent; ADR-015 section 13)**

*Status of rules 63 to 70 (Stage 1 review, Dec 4 2026): owner-approved are several parents, up to five levels, cycle safety, tenant scope and visibility-filtered rollups (W1B7-O1, batch 34). The details marked W1B7-H1 to H8 (how depth is counted, delete and restore behaviour, the atom `initiative.relation.manage`, no plan gate, route and error shapes, importer, housekeeping fix) are all owner-approved Dec 5 2026 (batch 44, B44-13); the distinct-set rollup semantics and the project-to-initiative link import were approved earlier (W1B7-O4). Status of the batch 34 questions in DECISIONS-ANSWERED: question 1 answered (batch 35); question 2 (hierarchy picks H1 to H8) is answered by batch 44 (B44-13: accept all); question 3 (initiative property parity) is resolved for inclusion and timing by W1B7-O7 and the status names by W1B7-P8, with the after-release shapes still proposals (W1B7-O8, O9); questions 4 (ledger classification) and 5 (spikes) have no recorded answer in DECISIONS-ANSWERED (not verified elsewhere).*
63. RULE-63: an initiative may have several parents and several children (a directed acyclic graph); the pair `(parent, child)` is unique; `parent <> child`; both initiatives are in the caller's workspace (composite FKs, RLS). Adding a link needs both initiatives to be neither archived nor deleted (`422 initiative_not_linkable`); removing and reordering always work. Removing a link never deletes an initiative or changes a project link.
64. RULE-64 (cycle): a link is rejected when the child is the parent or an ancestor of the parent. The check runs in the service in the same transaction as the insert, after `pg_advisory_xact_lock(hashtext('initiative_relations'), hashtext(workspace_id::text))`, so two concurrent inserts that would together close a cycle serialise; the deferred constraint trigger `initiative_relations_guard` is the database backstop. The walk includes soft-deleted and archived initiatives so a restore can never close a cycle.
65. RULE-65 (depth): at most 5 levels, a root is level 1; `levels_above(parent) + levels_below(child) <= 5` (both include the node itself), computed over all rows (including soft-deleted and archived endpoints) in the same transaction and by the same trigger. The limit is a constant in v1, not a setting (W1B7-H1: the counting convention and the constant are owner-approved Dec 5 2026 (batch 44, B44-13); the five-level limit itself is owner-approved, W1B7-O1).
66. RULE-66 (delete, archive, restore; W1B7-H3, owner-approved Dec 5 2026 (batch 44, B44-13)): a soft-deleted initiative keeps its link rows, which reads hide; a child whose only parent is deleted shows as a root until the restore; the restore brings the links back; the purge job deletes them (FK cascade). Archiving changes nothing in the links; archived initiatives are hidden from default lists and from rollups unless `include_archived`.
67. RULE-67 (rollup; the distinct-set semantics are owner-approved Dec 3 2026, W1B7-O4, extending the proposal W1B7-H2; the display option and the health wording are proposals awaiting owner; links are `initiative_projects` since Dec 3 2026): for initiative X, `projects(X)` is the SET of distinct projects linked to X or to any descendant of X (scope `all`) or only to X (`direct`), restricted to projects the caller may read. Totals, distributions and the "completed of total" text are computed over that set, never as a sum of the children's totals: a project reachable through two children of X, or linked to X and to a descendant of X, counts once in X; it counts once in each of two different parents. Nothing is stored (R2-S3: no stored rollups; counts are viewer-computed, no "N hidden", no aggregate percentage). The initiative's own health stays the health of its latest update; the rollup shows the distribution of its projects' health.
68. RULE-68 (visibility): initiatives and links are internal only (guests and customers get 404). A link row is returned only when the caller can read both ends. The walks and rollups traverse only initiatives the caller can read, so an unreadable intermediate initiative contributes nothing and is never named in an error or a count (relevant when private or team-led initiatives are added). Project readability is the existing project read rule (section 6); a project of a private team stays unreadable to callers outside it even though its initiative is listed (Linear behaviour, `https://linear.app/docs/initiatives`).
69. RULE-69 (filters and roadmap): the filter `initiative = X` on projects matches projects of X and of all descendants of X (a project in several initiatives matches when any of its initiatives matches; a multi-value filter `initiative in (X, Y)` is a union, each project once); the roadmap group-by "Initiative" shows a child initiative under each of its parents (marked "also under N others") and a project that belongs to several initiatives as a bar under EACH of its initiative rows (marked "also in N others"); each group's row span and totals follow RULE-67 for that group.
70. RULE-70 (events and sync): one mutation emits one event (`initiative.parent_added` or `initiative.parent_removed`) and writes two `planning_events` rows (child and parent viewpoint, same `change_group_id`); the sync entity `InitiativeRelation` carries `{id, parent_initiative_id, child_initiative_id, sort_key}` and a tombstone on removal; a change of readability sends `access_revoked`.

**Project-initiative links (Dec 3 2026, owner-approved W1B7-Q1; ADR-015 section 13.6; `data-model/04` 5.16)**
71. RULE-71 (membership; owner-approved Dec 3 2026, W1B7-O3, O5 for the delete behaviour): a project may belong to several initiatives and an initiative holds many projects; the pair `(initiative, project)` is unique; both are in the caller's workspace (composite FKs, RLS). Adding needs the initiative to be neither archived nor deleted (`422 initiative_not_linkable`) and the project to be readable and not deleted. Removing and reordering always work. Deleting an initiative removes its links (one `initiative.project_removed` per project, a job above 250 projects); deleting or archiving a project keeps its links hidden until the purge.
72. RULE-72 (ancestor rule; owner-approved Dec 3 2026, W1B7-O3): a project is never linked to an initiative and also to one of its ancestors or descendants (any depth). The check runs in the service in the same transaction as the insert, after the SAME advisory lock as RULE-64; the deferred constraint trigger `initiative_projects_guard` is the database backstop. The walk includes soft-deleted and archived initiatives and projects.
73. RULE-73 (hierarchy edits re-check links; owner-approved Dec 3 2026, W1B7-P7): adding the parent edge A -> B (`POST /v1/initiative-relations`) and adding a project link (RULE-72) are, by default, rejected with `422 initiative_project_conflict` when some project is linked to an initiative in `ancestors-or-self(A)` and to one in `descendants-or-self(B)` (or the link would sit under an initiative and its ancestor); the problem body lists the conflicting projects, the initiatives involved and what a resolve would remove (4.2a). An explicit opt-in body object `resolve {strategy: unlink_conflicting_projects, link_ids}` makes the SERVER remove exactly the listed overlapping links in the same transaction under the same advisory lock, with `initiative.project_removed` (`reason=hierarchy_resolve`) per link, one audit entry and the removed links in the response; it needs `initiative.relation.manage` and `initiative.project.manage` (relation) or `initiative.project.manage` (link), is idempotent, answers `409 resolve_stale` when the set changed, and is never silent without the opt-in. The UI shows a confirmation dialog first and a toast after (`ui/planning.md` 4a.1); Undo is not in the first release (4.2a, U-F10-72). Evidence about Linear (do not overstate): its GraphQL schema says a project link is rejected on overlap and that creating or moving an initiative parent link removes overlapping PARENT links; what Linear does for an already-linked project when a relation edit would put it under an initiative and its ancestor is UNDETERMINED, so the Draqen rule is a product choice. Removing an edge, reordering and deleting or restoring an initiative never create a conflict (links of a deleted initiative are already removed, RULE-71).
74. RULE-74 (rollup set semantics; owner-approved Dec 3 2026, W1B7-O4): counts, distributions and the "completed of total" text of RULE-67 are over the set of distinct projects the caller may read, each project once per initiative; a project in two sibling initiatives counts once in each and once in their common ancestor; a project reachable through two children of X counts once in X (diamond). Never a sum of child totals. Nothing is stored. Imports follow F21 RULE-20b (owner-approved Dec 3 2026, W1B7-O4).
75. RULE-75 (initiative status and priority, first release; owner-approved Dec 3 2026, W1B7-O7 and W1B7-P8, default status `planned`): status is a single choice of `proposed, planned, active, completed, canceled`; any status may follow any status (no workflow); the status changes `started_at`, `completed_at`, `canceled_at` the way a project's category does; priority 0 to 4 as for projects; neither value affects rollups or the hierarchy.
76. RULE-76 (initiative labels, first release; mechanism decided by the assistant on the owner's delegation Dec 3 2026, W1B7-P9, confirmed by the owner Dec 3 2026 (batch 39)): ONE shared label set. An initiative has zero to 20 labels taken from the rows of `project_labels` whose `applies_to` contains `initiative`; the project label pickers show rows whose `applies_to` contains `project`; a row can be both; a label created on Settings > Initiative labels defaults to `[initiative]`, on Settings > Projects > Labels to `[project]`. Assigning needs `initiative.edit`; the filter `label_id` is a union; an archived label stays on old initiatives and is hidden from pickers; removing a scope that still has assignments is `409 label_scope_in_use`; `merge_into` needs the target's `applies_to` to contain the source's; deleting an initiative keeps its assignment rows hidden until the purge. Label groups are required parity after the first release (RULE-79).
77. RULE-77 (initiative saved views, first release): `saved_views.entity_type='initiative'`; the tabs Active, Planned, All are the system views `initiatives.active|planned|all` (workspace scope, not deletable, admin may hide or reorder, as for other system views); custom views follow RULE-25..28 of F07; a view only returns initiatives the caller can read (RULE-68).
78. RULE-78 (lead team and private initiatives, AFTER the first release; owner-approved IN PRINCIPLE Dec 3 2026, W1B7-O8, subject to simple, clear and secure; a new table would need owner reconfirmation): `lead_team_id` is a nullable single team FK; the picker groups are No lead team, Contributing teams (teams of the initiative's visible projects, derived client-side, display only, NEVER an access grant) and Your teams; `visibility` is `workspace` (default) or `team`; `team` makes the initiative readable only by members of the lead team, the initiative owner and holders of `initiative.edit` (workspace scope), and requires `lead_team_id` (check); the readable set does not depend on project links. Every read path (list, get, rollup, relations walk, links, sync, search, webhooks, notifications) applies the visibility function and an unreadable initiative is never named (RULE-68); no leak is allowed through counts or error bodies. A child under a private parent stays visible by its own visibility; a rollup skips what the viewer cannot read. Team archive keeps the lead team; hard delete of a team that leads an initiative is refused until it is reassigned.
79. RULE-79 (label groups, AFTER the first release; REQUIRED parity under D-B, shape and timing accepted by the owner, batch 39, W1B7-O9): `project_labels.parent_id uuid null` self composite FK, one level only (a group has no parent, a child has one), a group label is a heading whose children are the assignable labels; `applies_to` of a child must be a subset of its group's; deleting or archiving a group archives its children with it; the same rows serve project and initiative pickers.
80. RULE-80 (initiative id `I-n`, AFTER the first release; REQUIRED parity, owner-accepted Dec 3 2026, batch 39, W1B7-O9): `initiatives.number bigint` unique per workspace, allocated from a per-workspace counter column in the same transaction as the insert (row lock, like issue numbers in `team_counters`), never reused, back-filled in creation order by the migration; display `I-<number>`; the API accepts `I-12` wherever it accepts a slug or uuid; a slug and an id stay valid.
81. RULE-81 (initiative resources, AFTER the first release; REQUIRED parity, owner-accepted Dec 3 2026, batch 39, W1B7-O9): documents (files) and links on an initiative, reusing the `project_resources` row shape (5.7 of the data model): `initiative_id uuid null` is added and `project_id` becomes nullable with the check that exactly one of the two is set; same kinds (`link`, `file`), same https-only and file rules, same ordering; permission `initiative.edit` to add, remove and reorder, `initiative.read` to list; events `initiative.resource_added|removed`.
82. RULE-82 (issue rollup set; set semantics owner-approved Dec 3 2026, batch 38; AFTER the first release, the rest adopted by the owner, batch 39): `issues(X) = issues of projects(X) UNION issues carrying a label attached to X` (and, for `scope=all`, to any descendant of X), DISTINCT by issue id, restricted to issues the caller may read and excluding deleted issues. An issue in a project of X that also carries an attached label counts once; so does an issue with two attached labels; an issue counts once per initiative (siblings count it once each, their common parent once). Nothing is stored (R2-S3); the unfiltered p95 budget and the optional job-refreshed counter for list sorting are in ADR-015 13.10.
83. RULE-83 (attach and detach; owner-approved permission): `initiative.edit` attaches and detaches; reading needs `initiative.read`; the label must be readable by the caller; a group or archived label is `422 label_not_attachable`; at most 20 labels per initiative; a label belongs to at most ONE initiative (`409 label_already_attached`), a repeat on the same initiative is `200`. Attach and detach never change an issue row and take effect in the same transaction (rollups and the `initiative` filter are exact immediately).
84. RULE-84 (label lifecycle): archiving a label keeps the link and the counts; deleting or merging an attached label is `409 label_attached_to_initiative`; deleting an initiative removes its link rows and a restore does not re-attach (the same rule as project links, RULE-71).
85. RULE-85 (the issues are not listed on the initiative page): the page shows the numbers, the attached labels with **Detach label** and a **See issues** link to the issue list filtered by `initiative = X`; issue rows are never rendered on the initiative page.
86. RULE-86 (computed Initiative filter and column; auto-created name labels are NOT created): the `initiative` filter on issues compiles to `project_id IN (linked projects of X and descendants) OR EXISTS (issue_labels JOIN initiative_issue_labels)` with the viewer's visibility composed (F07-U04) and has a Go evaluator and a JS engine form that must agree with SQL on the conformance suite (F07-U10); the browser database syncs the link tables it needs (`InitiativeProject`, `InitiativeIssueLabel`, `InitiativeRelation`); when a client lacks them the filter is evaluated by the server only.
87. RULE-87 (delete and convert, owner-approved concept): deleting an initiative always offers Convert to a label (dialog of three steps, ADR-015 13.10); one job, label applied before anything is removed, chunked, idempotent and resumable, cancel keeps the label; projects, sub-initiatives and issues are never deleted or moved; the label name defaults to the initiative name; a name clash offers reuse of the existing label; updates and activity follow the 30-day trash window; audit entry `initiative.converted_to_label`; event `initiative.deleted` carries `converted_to_label_id`.
88. RULE-88 (conversions, simplest safe subset, owner-accepted Dec 3 2026, batch 39): Initiative to label only through the delete flow; Project to initiative only as "Promote to initiative" (new initiative plus one link, nothing moves, U-F10-91); Initiative to project and generic type switching are not proposed (ADR-015 13.10). Auto-created labels named after an initiative or project are not created.

## 8. Backend design

### 8.1 Package layout (Go, one handler per file, target <= 80 lines)

```
internal/planning/
  projects/
    service.go            // Service interface + wiring
    model.go              // Project, Counts, ListQuery, errors
    repo_projects.go      // SQL: get/list/insert/update/soft delete
    repo_teams_labels.go  // project_teams, label assignments
    repo_members.go
    custom_fields.go      // validate/map key<->id
    slug.go
    status.go             // status machine + timestamps
    health.go             // suggestion + apply
    progress.go           // progress_pct from counters
    counts_visible.go     // CountsResolver
    sort_key.go           // fractional index helpers
    handler_list.go  handler_get.go  handler_create.go  handler_patch.go
    handler_archive.go  handler_delete.go  handler_restore.go  handler_graph.go
    graph.go              // series + ideal + forecast
  milestones/ service.go repo.go handler_*.go
  updates/    service.go repo.go mentions.go reminder_probe.go handler_*.go
  dependencies/ service.go repo.go conflict.go handler_*.go
  resources/  service.go repo.go validate_url.go handler_*.go
  members/    service.go repo.go subscribers.go handler_*.go
  rolesdefaults/ handler_get.go handler_put.go   // thin adapter over fieldcfg
  labels/     service.go repo.go handler_*.go
  templates/  service.go repo.go schema_v1.go apply.go from_project.go handler_*.go
  rollups/
    project_counters.go   // events-rollups handler ProjectCounters
    milestone_counters.go
    snapshots_job.go      // planning.project_snapshots nightly
    reconcile_job.go      // hourly drift fix
    auto_health_job.go    // nightly suggestion/apply
  cleanup/ project_cleanup.go rule_scope.go
  roadmap/
    service.go  query.go  filter_compile.go  deps.go
    handler_get.go handler_share_create.go handler_share_list.go handler_share_revoke.go handler_export.go
    share_renderer.go     // registered in share.TargetRenderer
    csv.go
db/migrations/planning/<ts>_projects_custom_gin.sql
contract/projects.yaml   contract/schemas/project-template.v1.json
```

### 8.2 Write path (patch) pseudocode

```go
func (s *service) Patch(ctx, id, in) (Project, []Warning, error) {
  tx := s.db.Begin(ctx); defer tx.Rollback()
  cur := repo.LockForUpdate(tx, id)                 // SELECT ... FOR UPDATE, workspace scoped
  authz.Must(ctx, "project.edit", res(cur))         // own_only: lead or creator
  if in.LeadID.Set { authz.Must(ctx, "project.member.manage", res(cur)) }
  if in.ExpectedVersion != nil && *in.ExpectedVersion != cur.Version {
      if conflicting(cur, in, tx.ChangedFieldsSince(id, *in.ExpectedVersion)) { return 409 with cur }
  }
  next := apply(cur, in)                            // status machine, dates order, slug, custom_fields validate
  repo.Update(tx, next)                             // version = version + 1, updated_at via trigger
  if in.TeamIDs.Set  { repo.ReplaceTeams(tx, ...) }
  if in.LabelIDs.Set { repo.ReplaceLabels(tx, ...) }
  warnings := checkWarnings(tx, cur, next)          // dependency_date_conflict, open_issues_on_complete
  syncID := sync.Allocate(tx)
  emit(tx, rollup "project.updated" (changed[], updated_from))
  emit fine-grained: status_changed, health_changed, lead_changed, dates_changed(via)
  history.Write(tx, "planning_events", entity_kind="project", ...)
  tx.Commit()
  return next, warnings, nil
}
```

### 8.3 Hot SQL

(a) Project list (default order, keyset, visibility predicate):
```sql
SELECT p.* FROM projects p
WHERE p.workspace_id = $1 AND p.archived_at IS NULL AND p.deleted_at IS NULL
  AND (p.sort_key, p.id) > ($2, $3)
  AND <authz.VisibleProjectsPredicate>
  AND <compiled filter AST>
ORDER BY p.sort_key, p.id
LIMIT $4;               -- index (workspace_id, sort_key, id) partial
```
Other `order_by` map: `priority -> (priority_sort, sort_key, id)`, `target_date -> (target_date nulls last, id)`, `updated_at -> (updated_at desc, id desc)`, `created_at`. Filter by label: `EXISTS (SELECT 1 FROM project_label_assignments a WHERE a.workspace_id=p.workspace_id AND a.project_id=p.id AND a.label_id = ANY($n))`. Custom field filter: `p.custom @> '{"<field_id>": <value>}'` (GIN) or comparator expression for ranges.

(b) Visible counts for one scope with restricted rows (viewer principal):
```sql
SELECT count(*) FILTER (WHERE status_category <> 'canceled')              AS scope_count,
       count(*) FILTER (WHERE status_category IN ('started','review'))     AS started_count,
       count(*) FILTER (WHERE status_category = 'completed')              AS completed_count,
       count(*) FILTER (WHERE status_category = 'canceled')               AS canceled_count,
       coalesce(sum(estimate_points) FILTER (WHERE status_category <> 'canceled'),0)  AS scope_estimate,
       coalesce(sum(estimate_points) FILTER (WHERE status_category = 'completed'),0)  AS completed_estimate
FROM issues i
WHERE i.workspace_id=$1 AND i.project_id = ANY($2) AND i.deleted_at IS NULL
  AND <authz.IssueVisibilityPredicate (team privacy, security level, guest customer_shared)>
GROUP BY i.project_id;             -- ix_issues_project_cat
```

(c) Roadmap window:
```sql
SELECT p.* FROM projects p
WHERE p.workspace_id=$1 AND p.archived_at IS NULL AND p.deleted_at IS NULL
  AND p.start_date <= $to AND coalesce(p.target_date, p.start_date) >= $from
  AND <visible predicate> AND <filter>
ORDER BY p.target_date NULLS LAST, p.id LIMIT $first;   -- (workspace_id, start_date, target_date)
-- unscheduled
SELECT ... WHERE start_date IS NULL AND target_date IS NULL AND ... LIMIT 200;
-- dependencies among returned ids
SELECT d.* FROM project_dependencies d
WHERE d.workspace_id=$1 AND (d.blocker_project_id = ANY($ids) OR d.blocked_project_id = ANY($ids));
-- milestones for returned ids
SELECT * FROM milestones WHERE workspace_id=$1 AND project_id = ANY($ids) AND deleted_at IS NULL ORDER BY project_id, sort_key;
```
Dependency edges where one endpoint is not in the visible set are dropped after the fetch (no existence leak).

(d) Graph:
```sql
SELECT snapshot_date,
       sum(scope_count) scope, sum(started_count) started, sum(completed_count) completed,
       sum(scope_estimate) scope_est, sum(completed_estimate) comp_est, max(target_date) target_date
FROM project_snapshots
WHERE workspace_id=$1 AND project_id=$2 AND snapshot_date BETWEEN $from AND $to
  AND security_level_id = ANY($visible_level_ids_plus_nil)
GROUP BY snapshot_date ORDER BY snapshot_date;    -- PK (project_id, snapshot_date, security_level_id)
```
plus one live row computed by query (b) variant for today.

(e) Cycle detection (also in the DB trigger):
```sql
WITH RECURSIVE r(id, depth, path) AS (
  SELECT $blocked, 1, ARRAY[$blocked]::uuid[]
  UNION ALL
  SELECT d.blocked_project_id, r.depth+1, r.path || d.blocked_project_id
  FROM project_dependencies d JOIN r ON d.blocker_project_id = r.id
  WHERE r.depth < 50 AND NOT d.blocked_project_id = ANY(r.path))
SELECT path FROM r WHERE id = $blocker LIMIT 1;   -- non-empty => cycle; uses (workspace_id, blocker_project_id)
```

### 8.4 Counters consumer and snapshots

`ProjectCounters` (events-rollups, key `project_id`, coalesced 5 s):
```sql
UPDATE projects p SET
  scope_count = s.scope, started_count = s.started, completed_count = s.completed, canceled_count = s.canceled,
  scope_estimate = s.scope_est, completed_estimate = s.comp_est,
  restricted_count = s.restricted,
  progress_pct = CASE WHEN coalesce(p.progress_basis, $default) = 'estimate'
                      THEN CASE WHEN s.scope_est = 0 THEN 0 ELSE round(100 * s.comp_est / s.scope_est, 2) END
                      ELSE CASE WHEN s.scope = 0 THEN 0 ELSE round(100.0 * s.completed / s.scope, 2) END END,
  progress_updated_at = now()
FROM (SELECT count(*) FILTER (WHERE status_category <> 'canceled') scope, ... ,
             count(*) FILTER (WHERE security_level_id IS NOT NULL) restricted
      FROM issues WHERE workspace_id=$1 AND project_id=$2 AND deleted_at IS NULL) s
WHERE p.workspace_id=$1 AND p.id=$2
RETURNING p.progress_pct, (previous values via CTE);
```
Then emit `project.progress_recomputed` only if `progress_pct` or counts changed; same pattern for milestones by `milestone_id` (emit `milestone.reached`). Setting default progress basis read once per batch.

`snapshots_job` (`planning.project_snapshots`, cron hourly checking workspaces whose local midnight passed): for each active project (`status_category in (started, planned)` or any with issues changes today) `INSERT ... SELECT project_id, today, coalesce(security_level_id, NIL), counts... FROM issues GROUP BY security_level_id ON CONFLICT (project_id, snapshot_date, security_level_id) DO UPDATE`. Batch 500 projects per statement, `draqen_rollup` role. Missing days are carried forward by the graph endpoint (fill last value).

`auto_health_job` (`planning.auto_health`, 02:00 workspace tz): select projects of workspaces where `projects.auto_health_suggest=true`; apply RULE-16.

### 8.5 Template apply (transaction)

```go
func (s *service) Apply(ctx, tx, in ProjectCreate, tpl Template) (res Result, err error) {
  p := projects.insert(tx, merge(tpl.project, in))
  labels := resolveLabels(tx, tpl.project.label_names)          // by name; create only with project.label.manage
  for m in tpl.milestones { milestones.insert(tx, p.ID, m.name, base.AddDays(m.offset_days)) }
  for i in tpl.issues     { issues.Service.CreateTx(ctx, tx, actor, CreateInput{Title: i.title, TeamID: p.Primary, ProjectID: p.ID,
                              MilestoneName: i.milestone, TypeKey: i.issue_type_key, Labels: i.labels, Estimate: i.estimate}) }
  for d in tpl.role_defaults { fieldcfg.RoleDefaults.Put(ctx, tx, "project", p.ID, d.field_key, filterActive(d.user_ids)) }
  for d in tpl.documents  { docs.CreateFromTemplate(ctx, tx, projectScope(p.ID), d.template_key, d.title) }
  if tpl.update_reminder.cadence_days > 0 && can(ctx,"rule.create") {
      id = rules.CreateFromDefinition(ctx, tx, reminderRule(p, tpl.update_reminder))   // is_enabled=false ALWAYS
  }
  emit project.created, project.template_applied, milestone.created...
}
```
Reminder rule definition (06 3.1.1 schedule trigger): `{trigger:{type:"schedule", cron:"0 9 * * 1"}, conditions:[{project:{id:{eq:"<id>"}}},{project_status:"started"},{days_since_last_update:{gte:<cadence>}}], actions:[{type:"notify", notification_type:"project_update", to:"project_lead", summary_key:"projects.reminder.update_due"}]}` (request to 06: support `days_since_last_update` condition via `project_updates` probe, R-F10-3 index; if unavailable fallback is a `planning.update_reminder_probe` function exposed to rules as a condition provider).

### 8.6 Roadmap share render

`share_renderer.Render(link)`: load config; compile `filter AND visibility='customer_visible' AND archived_at IS NULL AND deleted_at IS NULL` and, when `restrict_customer_id` is set, `id = ANY(customers.LinkedProjectIDs(restrict_customer_id))` (RULE-56); if `restrict_mode='visibility'` apply customer visibility predicate of `restrict_customer_id`; run 8.3(c) as the guest principal (RLS guard restricts rows to `customer_visible`); counts via `CountsResolver` (live predicate); strip `hide_fields`; omit `lead_id`, `custom_fields`, member ids always (never exposed to links); response `Cache-Control: private, max-age=60`, `ETag`. Public path is the shared `GET /v1/share/{token}` handler (04 14.1) which calls `Renderer`; access counted in batches; `share_link.accessed` sampled with `restricted_excluded`.

### 8.7 Jobs / schedulers

| Job | Schedule | Notes |
|---|---|---|
| `planning.project_snapshots` | hourly tick, per workspace local midnight | idempotent upsert |
| `planning.counter_reconcile` | hourly | recompute all projects/milestones touched in last 24 h or sampled 5% others |
| `planning.auto_health` | daily 02:00 workspace tz | RULE-16 |
| `planning.purge_projects` | daily | purge soft-deleted > 30 d, then cascade |
| `tick-expiry` (existing) | 1 min | expires `share_links`; emits `share_link.expired` |
| `planning.share_cleanup` | daily | delete expired/revoked shares > 90 d |

Transactions: all writes single transaction with the outbox row(s); consumers idempotent by event id.

## 9. UI design

Folders: `src/features/projects/` and `src/features/roadmap/` (lazy chunk `roadmap`, gantt/graph libs lazy: chunk `project-graph`). Routes: `/projects` (`G P`), `/projects/:slug/:tab?` (`overview|issues|updates|documents|dependencies|graph|settings`), `/roadmap` (`G R`), shared view `/r/:token` (public shell, read-only, separate minimal bundle).

### 9.1 Sync-store entities and local indexes

| Entity | Fields (store) | Local indexes | Notes |
|---|---|---|---|
| `project` | all `Project` fields minus heavy description (loaded on detail) | by `status`, `lead_id`, `health`, `priority`, `team_id` (multi), `label_id` (multi), `target_date`, `slug` | whole visible set synced (typically < 2,000) |
| `project_label` | id, name, color | by name | |
| `milestone` | all | by `project_id` | |
| `project_dependency` | all | by `blocker`, `blocked` | |
| `project_member` | user_id, project_id | by `project_id`, by `user_id` | |
| `project_update` | last 20 per project (+on demand) | by `project_id`, created desc | |
| `initiative_project` (flag on, Dec 3 2026) | id, initiative_id, project_id, sort_key | by `initiative_id` (ordered), by `project_id` | delivered only for projects the viewer can read; the project's Initiatives property, the breadcrumb and the initiative Projects list are computed locally; rollups are server calls (RULE-67, 74) |
| `initiative_relation` (flag on, Dec 2 2026) | id, parent_initiative_id, child_initiative_id, sort_key | by `parent_initiative_id` (ordered), by `child_initiative_id` | the whole visible hierarchy is synced (typically < 500 links); the tree and the parent chips are computed locally; rollups are server calls (RULE-67) |
| `favorite` (04) | target project/roadmap | | |

Server fallbacks (RTK Query, not synced): graph, roadmap beyond local data (> window fetch), templates admin list, export, shares list, role defaults.

### 9.2 Components (props, states)

| Component | Props | States |
|---|---|---|
| `ProjectsPage` | none (route) | loading skeleton first-ever, empty ("No projects yet" + create), error, forbidden (no `project.read`), offline banner (reads local, writes queued) |
| `ProjectsToolbar` | `groupBy, onGroup, filter, onFilter, columns, view` | |
| `ProjectList` | `rows: ProjectRow[], groupBy, columns, selection` | virtualised fixed row height 40 px, windowed groups |
| `ProjectRow` | `projectId` (selects by id; fine-grained subscription) | hover actions: favorite, lead, status |
| `StatusPicker`, `HealthPicker`, `PriorityPicker`, `LeadPicker`, `LabelPicker`, `TeamPicker`, `DatePicker` | `value, onChange, disabled` | disabled when `!can(project.edit)` with tooltip |
| `CreateProjectDialog` | `defaultTeamId?, templateId?` | step: template picker (if `projects_adv`), form, advanced; submit disabled until valid; shows entitlement upsell for templates |
| `ProjectDetail` | `slug, tab` | tabs; 404 state; archived banner with Unarchive; deleted banner with Undo |
| `OverviewTab` | `project` | rich text description editor (ADR-007) with autosave debounce 800 ms; properties sidebar (`Mod+I` toggles), latest update card, milestones list with progress bars, resources list |
| `PropertiesSidebar` | `project, collapsed` | custom fields section rendered from `custom_field_defs(entity=project)` |
| `ProjectIssuesTab` | `projectId` | reuses `IssueList/IssueBoard` with scope filter `project=<id>`; group by milestone option |
| `UpdatesTab` | `projectId` | feed (keyset, infinite), composer with health picker + suggestion chip "Suggested: At risk (Accept)", mentions; empty state; reminders info |
| `DependenciesTab` | `projectId` | two lists (blocks / blocked by), add dialog (project picker), conflict badges; upsell when no `projects_adv` |
| `GraphTab` | `projectId` | lazy chart: burn-up with scope line, completed area, target marker (vertical), ideal dashed, forecast point; unit toggle count/estimate; range picker; hidden count note ("N restricted issues not shown"); tooltip; keyboard focusable points |
| `SettingsTab` | `project` | General, Teams, Labels, Members (+lead), Role defaults, Access (project-scoped role assignments list with link to assign `member.role.assign`), Visibility (internal/customer_visible), Archive/Delete, Progress basis |
| `MilestonesPanel` | `projectId` | add inline, drag reorder (`position`), date picker |
| `RoleDefaultsEditor` | `projectId` | per role field user multi-picker, shows "Inherited from team" badge; save via PUT |
| `ProjectTemplateAdmin` (admin page `/admin/project-templates`) | | list, editor with JSON-schema-driven form, reminder switch (off by default, tooltip) |
| `RoadmapPage` | `search params` | loading, empty ("No projects in this window"), error, forbidden (no `roadmap.read`) or upsell (no `roadmap` entitlement), offline (local data) |
| `RoadmapToolbar` | `zoom, group, filter, onShare, onExport` | |
| `RoadmapTimeline` | `items, deps, zoom, range, groups` | virtualised rows (row height 36), windowed time axis (render only visible days; header cells memoised) |
| `RoadmapBar` | `item, scale, canEdit` | drag body/left/right handles, progress fill, milestone diamonds, health dot; keyboard: focus + `Shift+Left/Right` shift 1 day, `Shift+Up/Down` 7 days, `[` / `]` move start/end |
| `DependencyLayer` | `edges, positions` | single SVG overlay, redraws via `requestAnimationFrame` only for visible edges |
| `ShareRoadmapDialog` | | expiry (default 30 d), customer org restriction (+ mode), hide fields, filter snapshot, list of links with copy/revoke; token shown once with copy button |
| `ExportMenu` | | CSV (columns picker), PNG |
| `SharedRoadmapView` (public) | `token` | read-only, no sync store, loading, expired ("link expired or revoked"), error |

### 9.3 Mutations (optimistic behaviour)

| Mutation | Optimistic | Rollback |
|---|---|---|
| status/health/priority/lead/labels/teams/dates/custom field | apply to `project` entity immediately | revert + toast with Undo/Retry; 409 refetch and show "changed by X" |
| roadmap drag | bar moves live (transform), on drop write both dates | snap back (200 ms) + toast; dependency conflict warning toast (non-blocking) |
| reorder (manual) | `sort_key` computed locally (fractional) | revert on failure |
| post update | append to feed with pending state | remove + keep draft |
| add milestone/resource/member/dependency | add locally | remove |
| create project | placeholder row; server id replaced | remove |
| archive/delete | hide row, toast Undo (`Mod+Z`) within 10 s calls restore | restore row |
| share create | not optimistic (token needed) | n/a |

### 9.4 Roadmap rendering rules (smoothness, ADR-012)

- `pxPerDay` month 12, quarter 4, year 1.2; time axis offset computed once; bars positioned with `transform: translate3d`; no layout reads in pointer move; drag uses pointer capture and `requestAnimationFrame`; snap to whole day; `prefers-reduced-motion` disables snap-back animation.
- Rows virtualised; >200 bars OK at 60 fps; `content-visibility: auto` on off-screen groups.
- Arrows drawn only for edges whose endpoints intersect the viewport; anchor start/end per dependency; red for conflicts.
- Zoom with `+`/`-` or Ctrl+wheel keeps the center date fixed; horizontal scroll via drag on empty space, shift+wheel, or `T` (today).
- Data: reads local `project` entities when the whole workspace set is synced (default); otherwise calls `GET /v1/roadmap`. Shared view always uses the server payload.

### 9.5 Keyboard (see `08-keyboard-shortcuts.md`)

Existing: `G P` Projects, `C` create (in project: create issue; in `/projects`: create project), `Shift+P` add selected issues to project, `Mod+I` toggle details sidebar, `Shift+F` favorite, `Mod+Z` undo. New (R-F10-8): `G R` Roadmap, roadmap-local: `T` today, `+`/`-` zoom, `Shift+Left/Right` nudge selected bar, `Shift+Z` cycle zoom. Command menu actions: "Go to project...", "Create project", "Post project update", "Open roadmap", "Share roadmap", "Export roadmap CSV".

### 9.6 i18n keys (excerpt, all under `projects.*` and `roadmap.*`)

`projects.list.title`, `projects.list.empty`, `projects.list.group.status|lead|team|health|priority`, `projects.col.lead|health|progress|target_date|teams|priority|labels`, `projects.status.backlog|planned|started|paused|completed|canceled`, `projects.health.on_track|at_risk|off_track|none`, `projects.create.title`, `projects.create.template`, `projects.tab.overview|issues|updates|documents|dependencies|graph|settings`, `projects.update.compose`, `projects.update.suggested`, `projects.update.accept_suggestion`, `projects.reminder.update_due`, `projects.reminder.off_by_default`, `projects.graph.scope`, `projects.graph.completed`, `projects.graph.target`, `projects.graph.forecast`, `projects.graph.hidden_count`, `projects.dep.blocks`, `projects.dep.blocked_by`, `projects.dep.conflict`, `projects.err.name_taken|slug_taken|dates_order|dependency_cycle|origin_locked|template_invalid`, `projects.warn.no_teams|open_issues_on_complete|dependency_date_conflict`, `projects.milestone.reached`, `projects.settings.role_defaults|access|visibility|progress_basis`, `roadmap.title`, `roadmap.zoom.month|quarter|year`, `roadmap.today`, `roadmap.unscheduled`, `roadmap.hide_completed`, `roadmap.conflict`, `roadmap.share.title|expiry|restrict_org|restrict_visibility|restrict_login|hide_fields|copy|revoke|once_notice|org_warning`, `roadmap.export.csv|png`, `roadmap.shared.expired`, `roadmap.upsell`. Pseudo-locale (`en-XA`) must render without truncation of picker chips.

### 9.7 a11y, responsive, Shadow DOM

- Lists use roving tabindex, `aria-rowcount`; pickers are comboboxes (`aria-expanded`); timeline is `role="grid"` with bars as `role="gridcell"` focusable, `aria-label` "Name, start 3 Mar, target 15 Apr, 45 percent"; drag has the keyboard alternative above; dependency arrows have a textual list in the Dependencies tab and an `aria-describedby` summary; graph provides a data table toggle; health is never color-only (icon + text); focus-visible rings; live region announces optimistic failures.
- Responsive: <= 768 px: list shows name, status, health, target date; detail tabs scroll horizontally; roadmap is read-only on mobile with pinch zoom disabled and zoom buttons, drag and share disabled (tooltip "Use desktop to reschedule"); shared view is responsive.
- Shadow DOM: styles scoped inside the module root; popovers/portals mount inside the module's shadow root container; `pointer capture` and key handlers attach to the root (not `document`); no host storage keys; IndexedDB name `draqen:<workspace>:<user>`; PNG export draws from SVG inside the root.

## 10. Work units

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| U-F10-01 | Migration: GIN custom, snapshot canceled_count, indexes | infra | | `db/migrations/planning/<ts>_projects_custom_gin.sql`, `.../<ts>_project_snapshots_canceled.sql` | 04 tables | migration up/down passes on empty and 1M-issue seed; `EXPLAIN` of custom filter uses GIN | S | U-F10-02 |
| U-F10-02 | Contract + schemas | docs | | `contract/projects.yaml`, `contract/schemas/project-template.v1.json` | this doc | `openapi lint` clean, template schema validates 04 5.8 example | S | U-F10-01 |
| U-F10-03 | Fixtures, seed, mocks | infra | | `internal/planning/testdata/projects_seed.go`, `ui/src/features/projects/__mocks__/handlers.ts`, `ui/src/features/roadmap/__mocks__/handlers.ts` | U-F10-02 | seeds 2,000 projects/10 teams/20k deps; MSW mocks satisfy contract tests | M | U-F10-04 |
| U-F10-04 | Projects repo + service core (CRUD, slug, status machine, teams, labels assign) | api | | `internal/planning/projects/{service,model,repo_projects,repo_teams_labels,slug,status,sort_key}.go` | U-F10-01 | RULE-1..7,10,11,14 unit + integration tests green | L | U-F10-08 |
| U-F10-05 | Project handlers (list, get, create, patch, archive, delete, restore) | api | | `internal/planning/projects/handler_{list,get,create,patch,archive,delete,restore}.go` | U-F10-04 | contract tests; keyset p95 < 150 ms at 2k projects; expected_version conflict test | M | U-F10-06 |
| U-F10-06 | Custom fields for projects | api | | `internal/planning/projects/custom_fields.go` | U-F10-04, 03 `fieldcfg` | RULE-38..40; filter by custom field uses GIN | S | U-F10-05 |
| U-F10-07 | Filter compiler for project AST | api | | `internal/planning/projects/filter_compile.go` | U-F10-04 | all comparators of ref 12 section 5 on project fields incl. `custom_fields.<key>`, `members`, `teams`, `labels`, `milestones`, `dependencies` | M | U-F10-05 |
| U-F10-08 | Members, subscribers | api | | `internal/planning/members/{service,repo,subscribers,handler_list,handler_add,handler_remove,handler_subscribe}.go` | U-F10-04 | RULE-36; notifications recipients test | S | U-F10-09 |
| U-F10-09 | Milestones | api | | `internal/planning/milestones/{service,repo,handler_list,handler_create,handler_patch,handler_delete}.go` | U-F10-04 | RULE-31..33 | S | U-F10-08 |
| U-F10-10 | Updates + mentions + health set | api | | `internal/planning/updates/{service,repo,mentions,handler_list,handler_post,handler_edit,handler_delete}.go` | U-F10-04, 02 mentions | RULE-15,22,23,25; update post sets health atomically | M | U-F10-11 |
| U-F10-11 | Dependencies | api | | `internal/planning/dependencies/{service,repo,conflict,handler_*}.go` | U-F10-04 | RULE-28..30; cycle rejected with path; 402 on Free | M | U-F10-10 |
| U-F10-12 | Resources, project labels, role defaults adapter | api | | `internal/planning/resources/*.go`, `internal/planning/labels/*.go`, `internal/planning/rolesdefaults/*.go` | U-F10-04, 03 | RULE-34,35,37 | M | U-F10-13 |
| U-F10-13 | Templates (CRUD, apply, from project) | api | | `internal/planning/templates/{service,repo,schema_v1,apply,from_project,handler_*}.go` | U-F10-04,09,12, 06 rules, F-docs | RULE-43..48; atomic rollback test; disabled reminder rule created | L | U-F10-12 |
| U-F10-14 | Counters consumer, snapshots, reconcile | api | | `internal/planning/rollups/{project_counters,milestone_counters,snapshots_job,reconcile_job}.go` | U-F10-04 | RULE-17,18,26,32; consumer idempotent; drift test | L | U-F10-15 |
| U-F10-15 | Visible counts + graph endpoint | api | | `internal/planning/projects/{counts_visible,graph,handler_graph}.go` | U-F10-14, S1 | RULE-19,20,27; restricted-level tests from 04 12.10 (1..8) | M | U-F10-16 |
| U-F10-16 | Auto health + reminder probe | api | | `internal/planning/rollups/auto_health_job.go`, `internal/planning/updates/reminder_probe.go`, `internal/planning/projects/health.go` | U-F10-10,14 | RULE-16,24; table-driven tests | S | U-F10-15 |
| U-F10-17 | Cleanup consumers + rule delegation hooks | api | | `internal/planning/cleanup/{project_cleanup,rule_scope}.go`, `internal/planning/projects/teams_provider.go` | U-F10-04, 06, 01 | RULE-41,42; `ProjectTeams` used by authz gate 2b | M | U-F10-16 |
| U-F10-18 | Roadmap read API + filters + export | api | | `internal/planning/roadmap/{service,query,filter_compile,deps,handler_get,handler_export,csv}.go` | U-F10-04,11 | RULE-49,52,54; p95 < 200 ms at 500 bars | M | U-F10-19 |
| U-F10-19 | Roadmap shares + renderer | api | | `internal/planning/roadmap/{handler_share_create,handler_share_list,handler_share_revoke,share_renderer}.go` | U-F10-18, 04 share resolver | RULE-55..58; guest principal never sees internal/restricted; revoked 404 | M | U-F10-18 |
| U-F10-20 | UI: projects list, pickers, create dialog, store slices | ui | | `src/features/projects/{ProjectsPage,ProjectList,ProjectRow,ProjectsToolbar,CreateProjectDialog,store/projectSlice,store/selectors,pickers/*}.tsx` | U-F10-03 | virtualised 2k rows 60 fps; optimistic edits roll back; a11y axe clean | L | U-F10-21 |
| U-F10-21 | UI: project detail (overview, sidebar, settings, role defaults) | ui | | `src/features/projects/{ProjectDetail,OverviewTab,PropertiesSidebar,SettingsTab,RoleDefaultsEditor,MilestonesPanel,ResourcesPanel}.tsx` | U-F10-20 | `Mod+I`, custom fields render from defs; autosave | L | U-F10-22 |
| U-F10-22 | UI: updates, dependencies, issues tab | ui | | `src/features/projects/{UpdatesTab,UpdateComposer,DependenciesTab,ProjectIssuesTab}.tsx` | U-F10-20 | update posts optimistic; suggestion chip; upsell state | M | U-F10-21 |
| U-F10-23 | UI: graph tab (lazy) | ui | | `src/features/projects/graph/{GraphTab,BurnupChart,useGraph}.tsx` | U-F10-15 | lazy chunk < 80 KB gz; table toggle; hidden count note | M | U-F10-24 |
| U-F10-24 | UI: roadmap timeline | ui | | `src/features/roadmap/{RoadmapPage,RoadmapToolbar,RoadmapTimeline,RoadmapBar,DependencyLayer,useScale,useDrag}.tsx` | U-F10-03 | drag 60 fps, keyboard nudge, zoom, today, conflicts | L | U-F10-23 |
| U-F10-25 | UI: roadmap share, export, shared view | ui | | `src/features/roadmap/{ShareRoadmapDialog,ExportMenu,exportPng,SharedRoadmapView}.tsx` | U-F10-24, U-F10-19 | token once, copy, revoke; shared view bundle < 40 KB gz | M | U-F10-23 |
| U-F10-26 | UI: template admin page | ui | | `src/features/projects/admin/{ProjectTemplatesPage,TemplateEditor}.tsx` | U-F10-13 | schema-driven form, reminder off by default | S | U-F10-25 |
| U-F10-27 | Contract tests | infra | | `tests/contract/projects_test.go`, `tests/contract/roadmap_test.go` | U-F10-02,05,18 | all operations conform; error codes asserted | M | U-F10-28 |
| U-F10-28 | E2E | infra | | `e2e/projects.spec.ts`, `e2e/roadmap.spec.ts`, `e2e/roadmap-share.spec.ts` | UI units | flows in section 11 pass on Chromium+WebKit | M | none |
| U-F10-29 | Sync providers for project, milestone, project update | api | | `internal/planning/syncprov/{project,milestone,project_update}.go` | U-F10-04, U-F10-09, U-F10-10, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Project, Milestone and ProjectUpdate with `authz.SQL` / S1 projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F17-U14 |
| U-F10-30 | Per-customer roadmap share filter (customer_projects) | api | | `internal/planning/roadmap/share_linked_projects.go`, `internal/planning/roadmap/consumer_customer_links.go` | U-F10-19, F14-U-35 | RULE-56: restricted share lists only linked projects; empty links -> empty roadmap; link/unlink event refreshes ETag; share without restriction unchanged; creation warning flag `no_linked_projects` in the response | S | U-F10-31 |
| U-F10-31 | Grant-aware project reads (cross-company) (after first release, batch 27) | api | after | `internal/planning/projects/grant_view.go`, `internal/planning/projects/grant_progress.go`, `internal/planning/projects/consumer_org_grants.go` | U-F10-04, F02-41 | RULE-56a: granted project appears in list/get/roadmap for the grantee, `can_edit=false`, progress counts only grantor-team issues; revoke emits `access_revoke`; non-grantee org gets 404; no SQL outside the shared `visibility` function | M | U-F10-30 |
| U-F10-32 | UI: share dialog warning and shared-by badge (after first release, batch 27) | ui | after | `src/features/roadmap/share/NoLinkedProjectsWarning.tsx`, `src/features/projects/shared/SharedByOrgBadge.tsx`, `src/features/projects/shared/useGrantReadOnly.ts` | U-F10-19, F02-44 | warning shown with link to the customer Projects tab; badge and read-only controls on granted projects; axe clean | S | U-F10-31 |
| U-F10-33 | Tests: per-org share and cross-org project leakage (after first release, batch 27) | infra | after | `tests/planning/roadmap_share_linked_test.go`, `tests/planning/project_grants_leakage_test.go`, `e2e/roadmap-org-share.spec.ts` | U-F10-30, U-F10-31, U-F10-32 | org X share shows only linked projects; A->B project grant visible to B, never to C, revoke/expiry live; restricted issues excluded from counts | M | none |
| U-F10-34 | Migration: `project_statuses`, `projects.status_id/status_category` (no `initiative_id` column: the join table of U-F10-52 is the only storage, owner-approved Dec 3 2026), `initiatives` (created with the final `status` set `proposed, planned, active, completed, canceled` and `priority`, W1B7-O7), `initiative_updates` (`initiative_relations` is U-F10-47); backfill the six old statuses to the seed rows | infra | | `db/migrations/planning/<ts>_project_statuses.sql`, `.../<ts>_initiatives.sql` | U-F10-01, 04 5.12 to 5.14 | up/down on empty and 1M-issue seed; backfill maps `backlog,planned,started,completed,canceled` to the seeded rows and `paused` to the Paused status in `started`; every project has a non-null `status_id`; initiative checks reject any other status and priority outside 0..4; RLS test per table | M | U-F10-35 |
| U-F10-35 | Project statuses service + handlers (category-based, custom per category, default, replace-on-delete, import-managed rows) | api | | `internal/planning/statuses/{service,repo,replace,seed,handler_*}.go` | U-F10-34, U-F10-04 | at least one active status per category; status in use cannot be deleted, replace re-points projects in one job with one `project.status_changed` each; category immutable; `managed_by_source` rows locked; status machine of RULE-1 works on categories | M | U-F10-36 |
| U-F10-36 | Initiatives service + handlers (CRUD, archive, delete detaches projects, flag `planning.initiatives_enabled`; assigning projects is U-F10-53) | api | | `internal/planning/initiatives/{service,repo,model,handler_*}.go` | U-F10-34, U-F10-04 | flag off returns `404 feature_disabled` on every route; no single-membership assumption anywhere (a project belongs to several initiatives, W1B7-Q1 adopted Dec 3 2026; the link service is U-F10-53); only projects the viewer may read are listed, counts viewer-computed, no hidden count; guests and customers get 404; no aggregate percentage; delete above 250 projects is a job; delete and restore keep the hierarchy links (RULE-66; amended Dec 2 2026: the service exposes `Initiatives.Ancestors/Descendants` for U-F10-48/49) | L | U-F10-35 |
| U-F10-37 | Initiative updates: shared update service with projects, health set, reminder by schedule, Slack route | api | | `internal/planning/updates/{kind_initiative,schedule}.go`, `internal/planning/initiatives/updates_{handler_*}.go` | U-F10-10, U-F10-36, F20-U17 | one service parameterised by entity kind; post sets `initiatives.health` atomically; reminder per `planning.initiative_update_schedule` goes to the owner; Slack post only when `planning.updates_slack_route_id` is set and at least one project is in a non-private team | M | U-F10-38 |
| U-F10-38 | Sync providers for initiative, initiative update, initiative relation and initiative project (amended Dec 2 2026 and Dec 3 2026) | api | | `internal/planning/syncprov/{initiative,initiative_update,initiative_relation,initiative_project}.go` | U-F10-36, U-F10-37, U-F10-48, U-F10-53, F17-U14 | `Initiative`, `InitiativeUpdate`, `InitiativeRelation` and `InitiativeProject` (rows only for projects the viewer can read, `access_revoked` tombstone otherwise) registered in the F26 registry with `authz.SQL` projection; leak matrix (guest, customer, flag off, link with one unreadable end); tombstone on link removal; Hydrate(500 ids) p95 < 120 ms | M | U-F10-37 |
| U-F10-39 | UI: Initiatives list and detail (overview, Projects tab, Updates tab, settings, composer) | ui | | `src/features/initiatives/{InitiativesPage,InitiativeList,InitiativeRow,InitiativeDetail,InitiativeProjectsTab,InitiativeUpdatesTab,InitiativeSettings,CreateInitiativeDialog}.tsx` | U-F10-20, U-F10-36, U-F10-37 | spec `ui/planning.md` 4a; page hidden when the flag is off; update composer reuses the project composer; keyboard and axe 0 serious; projects shown with their own progress, no aggregate; list and detail are hierarchy-aware (parent chips, sub-initiatives section, rollup block from U-F10-49; the tree itself is U-F10-50) | L | U-F10-40 |
| U-F10-40 | UI: roadmap grouped by initiative (a project of several initiatives is a bar under each, "also in N others"), settings toggle and update schedule (the project Initiatives property is U-F10-55) | ui | | `src/features/roadmap/{GroupByInitiative}.tsx`, `src/features/admin-workspace/InitiativesSettings.tsx` | U-F10-24, U-F10-39, U-F10-53 | roadmap group-by option appears only when the flag is on; an initiative row spans the earliest start to the latest target of its visible projects (RULE-67, 69: a child initiative with several parents appears under each, marked "also under N others"); setting page enables the flag and sets schedule and Slack route | M | U-F10-39 |
| U-F10-41 | UI: Settings > Projects pages (Statuses by category, Labels, Updates schedule and Slack route) | ui | | `src/features/admin-workspace/projects/{ProjectStatusesPage,StatusCategoryGroup,StatusDialog,ReplaceStatusDialog,ProjectLabelsPage,ProjectUpdatesSettings}.tsx` | U-F10-35, U-F10-12, F26-U21 | spec `ui/admin-workspace.md` 3c to 3e; drag order inside a category; replace-on-delete dialog shows the project count; import-managed rows read-only; axe clean | M | U-F10-39 |
| U-F10-42 | Project roles: seeded *Project lead* and *Project member* templates, lead to assignment sync, Members tab wiring | api | | `internal/planning/projectroles/{seed,lead_sync,handler_members}.go`, `src/features/projects/MembersTab.tsx` | U-F10-08, F02-13 | assignments at `scope_type='project'` through the existing engine, escalation check applies; setting the lead creates the Project lead assignment; roles only widen project access, never override security levels; no per-project permission matrix | M | U-F10-43 |
| U-F10-43 | Tests: initiatives, statuses and project roles (flag off, leaks, replace, detach, update model) | infra | | `tests/planning/{initiatives,project_statuses,project_roles}_test.go` | U-F10-36, U-F10-37, U-F10-35, U-F10-42 | restricted-level, guest and customer matrices; deleting an initiative detaches projects (removes its project links, RULE-71) and keeps the hierarchy links (the hierarchy suite is U-F10-51); replace-status job idempotent; project role escalation refused | M | U-F10-44 |
| U-F10-45 | API: Convert an issue to a project (`POST /v1/issues/{ref}/convert-to-project`, `projects.converted_from_issue_id`, resolution `converted`, undo) (after first release, batch 33, proposal) | api | after | `internal/projects/convert/{convert.go,children.go,undo.go}`, `internal/projects/http/convert_issue.go`, migration request (`projects.converted_from_issue_id`) | U-F10-04, U-F10-05, U-F10-35 | Atomic; sub-issues get `project_id` and lose `parent_id`; the issue ends canceled with resolution `converted` and archived; project update "Converted from DQ-n"; atoms `issue.convert` + `project.create` + `issue.archive` all required (403 otherwise); events `issue.converted`, `project.created {origin: issue_convert}`; undo within 24 h restores everything; idempotent; flag `issues.convert_project.enabled` | M | U-F10-46 |
| U-F10-46 | UI: Convert to > Project dialog (what will happen, lead, teams, comments checkbox) (after first release, batch 33, proposal) | ui | after | `src/features/projects/convert/{ConvertToProjectDialog,useConvertIssue}.tsx` | U-F10-45, F08-U37, U-F10-20 | Dialog shows sub-issue count and rules; omitted without the three atoms; result opens the project; Undo toast; axe 0 serious | S | U-F10-45 |
| U-F10-47 | Migration: `initiative_relations` (+ `initiative_relations_guard` deferred constraint trigger, indexes, RLS) and the `planning_events.entity_kind` list extension (Dec 2 2026, owner-approved multi-parent) | infra | | `db/migrations/planning/<ts>_initiative_relations.sql`, `contract/initiatives.yaml` | U-F10-34, 04 5.15 | up/down on empty seed; composite FKs and RLS test (workspace B cannot link or read workspace A rows, missing GUC fails closed); trigger rejects self link, cycle and depth 6 chains in SQL tests (diamond accepted, chain of 5 accepted); soft-deleted endpoints still counted by the walk; `migrationlint` clean | S | U-F10-36 |
| U-F10-48 | Initiative hierarchy service + handlers (add parent, remove, reorder, list; advisory lock; cycle, depth and project-link conflict checks (RULE-73, default `422 initiative_project_conflict` with the 4.2a body; the `resolve` path is U-F10-69); events `initiative.parent_added/removed`; atom `initiative.relation.manage`; idempotency) | api | | `internal/planning/initiatives/relations/{service,repo,walk,lock,project_conflict,handler_list,handler_create,handler_patch,handler_delete}.go` | U-F10-47, U-F10-36, U-F10-52 | RULE-63..66, 70, 73 (an edge that would put a linked project under an initiative and its ancestor is `422 initiative_project_conflict`, same lock); two concurrent requests that would close a cycle: exactly one succeeds (race test, 200 iterations); depth 5 accepted and 6 rejected through any parent (diamond); archived or deleted end `initiative_not_linkable`; flag off `404 feature_disabled`; guest and customer 404; replay with the same `Idempotency-Key` returns the same `201`; reorder touches only the sort key; one outbox event and two history rows per mutation | M | U-F10-49 |
| U-F10-49 | Initiative rollup read model + `GET /v1/initiatives/{id}/rollup` and the `parent_id/descendant_of/ancestor_of/root` filters | api | | `internal/planning/initiatives/rollup/{query,distinct_projects,handler_get}.go`, `internal/planning/initiatives/filter_hierarchy.go` | U-F10-48, U-F10-04, U-F10-52 | RULE-67..69, 74 (joins `initiative_projects`); DISTINCT project set per initiative (a project under two children counts once; under two parents counts once in each); `direct` vs `all`; counts use the shared visibility function (restricted-team project and guest matrices); nothing stored; p95 < 150 ms with 500 initiatives, 5,000 projects and depth 5 | M | U-F10-50 |
| U-F10-50 | UI: initiative tree with shared children, add-parent picker, remove parent, reorder, cycle and depth errors, rollup block | ui | | `src/features/initiatives/{InitiativeTree,InitiativeTreeRow,ParentPicker,ParentChips,SubInitiativesSection,RollupBlock,useInitiativeTree}.tsx` | U-F10-39, U-F10-48, U-F10-49 | spec `ui/planning.md` 4a.4; the same child shown under each parent with an \"also under N others\" chip; the picker excludes the initiative itself and its descendants and shows the resulting depth; `422 initiative_cycle` and `initiative_depth_exceeded` shown as inline errors naming only readable initiatives; collapse with `T` (own view only); keyboard alternative to Alt-drag nesting; optimistic add with rollback; axe 0 serious | M | U-F10-51 |
| U-F10-51 | Tests: initiative hierarchy (cycle races, depth, tenant, visibility, rollup no double count, restore, sync) and E2E | infra | | `tests/planning/initiative_hierarchy_test.go`, `tests/planning/initiative_rollup_test.go`, `e2e/initiative-hierarchy.spec.ts` | U-F10-48, U-F10-49, U-F10-50, U-F10-38 | (project-link conflicts and multi-initiative rollups have their own suite, U-F10-57) cycle and depth race suites; diamond rollup counts a shared project once per parent and once in the common ancestor; guest and customer 404; restricted-team project never counted for an outsider; delete then restore brings links back; a link with a deleted end cannot be used to close a cycle after restore; sync leak matrix; flows of `ui/planning.md` 4a.4 pass on Chromium and WebKit | M | none |
| U-F10-52 | Migration: `initiative_projects` (+ `initiative_projects_guard`, extension of `initiative_relations_guard`, indexes, RLS); a plain new-table migration: no legacy column, no backfill, no dual-write, no read-only trigger, no equality job (Dec 3 2026, owner-approved W1B7-Q1 and W1B7-O6) | infra | | `db/migrations/planning/<ts>_initiative_projects.sql` | U-F10-47, U-F10-34, 04 5.16 | up/down on empty seed; composite FKs and RLS test (workspace B cannot link or read workspace A rows, missing GUC fails closed); triggers reject a project linked to an initiative and its ancestor or descendant, and a hierarchy edge that would create that state, in SQL tests that bypass the service (diamond with the project under two parents accepted); soft-deleted and archived ends still counted by the walks; `projects` has no `initiative_id` column; `migrationlint` clean | S | U-F10-53 |
| U-F10-53 | API: project-initiative link service and handlers (add and remove from both sides, reorder, list, ancestor-conflict guard under the `initiative_relations` advisory lock, events `initiative.project_added/removed`, atom `initiative.project.manage`, idempotency, `Project.initiatives[]`, filter `initiative` multi-value) | api | | `internal/planning/initiatives/projects/{service,repo,conflict,lock,handler_list,handler_add,handler_patch,handler_remove}.go`, `internal/planning/projects/initiatives_field.go`, `catalogs/addenda/F10c-*.md` | U-F10-52, U-F10-36, U-F10-48 | RULE-71, 72, 74, section 4.2; project in two unrelated initiatives accepted, in an initiative and its ancestor or descendant (any depth) `422 initiative_project_conflict` with the 4.2a `extensions` (readable items only); the opt-in `resolve` is U-F10-69; two concurrent requests (one link, one hierarchy edge) that would together create a conflict: exactly one succeeds (race test, 200 iterations); replay with the same `Idempotency-Key` returns the same `201`; flag off `404 feature_disabled`; guest and customer 404; deleting an initiative removes its links (job above 250); without the opt-in the server never removes links; one outbox event and two history rows per mutation; `initiative` filter on projects matches descendants and unions several values | L | U-F10-55 |
| U-F10-55 | UI: project Initiatives property (multi-select checklist with type-to-filter, add and remove, ancestor-conflict error state that opens the resolve dialog of U-F10-70), project breadcrumb with several initiatives, `Project.initiatives[]` in list rows | ui | | `src/features/projects/properties/InitiativesProperty.tsx`, `src/features/initiatives/{InitiativeMultiPicker,useProjectInitiatives,ConflictError}.tsx`, `src/features/projects/ProjectBreadcrumb.tsx` | U-F10-21, U-F10-53 | spec `ui/planning.md` 4a.1; the picker lists every readable initiative with the linked ones checked and stays open for several choices (Linear behaviour, `review/linear-menu-audit/LINEAR-INITIATIVES-OBSERVED.md`); `422 initiative_project_conflict` shown inline naming only readable initiatives; the "Resolve..." action opens the dialog of U-F10-70 (owner-approved W1B7-P7); optimistic toggle with rollback; breadcrumb shows the first initiative and a "+N" popover when several; hidden while the flag is off; keyboard and axe 0 serious | M | U-F10-56 |
| U-F10-56 | UI: initiative detail Projects tab (add and remove project, reorder inside the initiative, project rows show their other initiatives as chips) | ui | | `src/features/initiatives/{AddProjectPicker,ProjectInitiativeChips}.tsx` (extend the Projects tab component of U-F10-39) | U-F10-39, U-F10-53 | spec `ui/planning.md` 4a.1; picker excludes projects that would conflict (linked to an ancestor or descendant) and says why; `scope=all` toggle shows the distinct set without duplicates; drag and keyboard reorder; axe 0 serious | S | U-F10-57 |
| U-F10-57 | Tests: project-initiative links (ancestor and descendant conflict at any depth, diamond, edge-add re-check, resolve option, rollup no double count, tenant, visibility, sync) and E2E | infra | | `tests/planning/initiative_projects_test.go`, `tests/planning/initiative_projects_rollup_test.go`, `e2e/initiative-projects.spec.ts` | U-F10-52, U-F10-53, U-F10-55, U-F10-56, U-F10-49, U-F10-38, U-F10-69, U-F10-70 | a project in a diamond counts once per initiative and once in the common ancestor (never summed); a project linked to two siblings counts once in the parent; edge add that would sit a project under an initiative and its ancestor rejected with the project ids and the initiative to unlink from, edge add without such project accepted; resolve removes exactly the listed links in one transaction (race and stale tests are in U-F10-69), the dialog and toast flows pass, cancel leaves every link unchanged, without the opt-in the server never removes a link; delete then restore of an initiative leaves no conflict; guest and customer 404; restricted-team project never counted for an outsider; sync leak matrix for `InitiativeProject`; flows of `ui/planning.md` 4a.1 pass on Chromium and WebKit | M | none |
| U-F10-58 | Migration: `project_labels.applies_to` (+ check, default `{project}`), `initiative_label_assignments` (+ index, RLS, scope guard trigger) and the `saved_views.entity_type` check extended with `initiative` (Dec 3 2026, first release; decision owner-approved W1B7-O7, one shared label set decided by the assistant on the owner's delegation, W1B7-P9) | infra | | `db/migrations/planning/<ts>_initiative_parity.sql` | U-F10-34, 04 5.17 and 9.1 | up/down on empty seed; composite FKs and RLS test (workspace B cannot assign or read workspace A rows, missing GUC fails closed); unique pair; `applies_to` check rejects an empty array and unknown values, existing labels backfill to `{project}`; the guard trigger rejects an initiative assignment of a label without `initiative` in `applies_to` (and the project side symmetrically); an `initiative` saved view row is accepted and any other unknown type rejected; `migrationlint` clean (expand only) | S | U-F10-59 |
| U-F10-59 | API: initiative status, priority and labels (PATCH fields, label assignment set, label `applies_to` on label CRUD and `merge_into`, filters `status`, `priority`, `label_id`, sort and group by priority, events through `initiative.updated` and `initiative.status_changed`) | api | | `internal/planning/initiatives/{properties,status,priority}.go`, `internal/planning/initiatives/labels/{service,repo,handler_set}.go`, `internal/planning/labelscope/scope.go`, `internal/planning/initiatives/filter_properties.go` | U-F10-58, U-F10-36, U-F10-12 | RULE-75, 76, section 4.1a; unknown, archived, unreadable or `applies_to`-mismatched label `422 label_not_found`; removing a scope in use `409 label_scope_in_use`; `merge_into` refused when the target scope is narrower; set replace is idempotent; more than 20 labels `422 too_many_labels`; `started_at`, `completed_at`, `canceled_at` follow the status; no new atom or event; flag off `404 feature_disabled`; guest and customer 404 | M | U-F10-60 |
| U-F10-60 | API: saved views of initiatives (F07 registry for `initiative`, compiler, system views `initiatives.active|planned|all`, `/v1/views` accepts `entity_type=initiative`) | api | | `internal/filter/{registry_initiative,compile_initiative}.go`, `internal/views/seed_initiatives.go` | U-F10-58, F07-U02, F07-U14, U-F10-59 | RULE-77; every filter key of section 4.1a compiles and the Go evaluator equals SQL on the initiative fixtures; the three system views are seeded idempotently on `system_key`; a view returns only initiatives the caller can read; a view cannot be created while the flag is off | M | U-F10-61 |
| U-F10-61 | UI: initiative status, priority and label properties (pickers, list columns, group by, filter chips, create dialog fields) | ui | | `src/features/initiatives/properties/{StatusPicker,PriorityPicker,InitiativeLabelPicker,StatusIcon}.tsx`, `src/features/initiatives/{InitiativeColumns,useInitiativeFilters}.ts` | U-F10-39, U-F10-59 | spec `ui/planning.md` 4a.1; the five statuses with icons, priority as for projects, label picker reuses the project label chips; optimistic edit with rollback; keyboard and axe 0 serious; hidden while the flag is off | M | U-F10-62 |
| U-F10-62 | UI: initiative view tabs (Active, Planned, All) and custom views (Add new view, save, edit, delete) | ui | | `src/features/initiatives/views/{InitiativeViewTabs,useInitiativeViews}.tsx` | U-F10-39, U-F10-60, F07-U21 | spec `ui/planning.md` 4a.1; the three built-in tabs always first; custom views reuse the F07 save dialog; tab counts are viewer-computed; axe 0 serious | S | U-F10-63 |
| U-F10-63 | Tests: initiative parity (status set, priority sort, label union filter and `applies_to` scope, view tabs, tenant, visibility, sync) and E2E | infra | | `tests/planning/initiative_properties_test.go`, `tests/planning/initiative_views_test.go`, `e2e/initiative-properties.spec.ts` | U-F10-59, U-F10-60, U-F10-61, U-F10-62, U-F10-71, U-F10-38 | any status change allowed and timestamps correct; priority None sorts last; `label_id` union without duplicates; the three tabs return the expected sets; an unreadable initiative never appears in a view or count; guest and customer 404; sync of the new fields; flows of `ui/planning.md` 4a.1 pass on Chromium and WebKit | M | none |
| U-F10-64 | Migration: `initiatives.lead_team_id` and `initiatives.visibility` (+ checks, index) (after first release, Dec 3 2026, owner-approved in principle W1B7-O8; no new table) | infra | after | `db/migrations/planning/<ts>_initiative_lead_team_visibility.sql` | U-F10-34, 04 5.13 | up/down; check `visibility = 'workspace' or lead_team_id is not null`; composite FK to `teams`; RLS test; `migrationlint` clean (expand only) | S | U-F10-65 |
| U-F10-65 | API: initiative lead team (PATCH, filter `lead_team`, event through `initiative.updated`) (after first release, Dec 3 2026, proposal awaiting owner) | api | after | `internal/planning/initiatives/leadteam/{service,handler_set}.go`, `internal/planning/initiatives/filter_lead_team.go` | U-F10-64, U-F10-36 | RULE-78; a team the caller cannot read is `422 team_not_found`; clearing the lead team of a `team` visibility initiative is `422 validation_failed`; filter by lead team; no new atom or event | S | U-F10-66 |
| U-F10-66 | API: private and team-visibility initiatives (visibility function applied to list, get, rollup, relation walks, project links, sync, search, webhooks and notifications) (after first release, Dec 3 2026, owner-approved in principle W1B7-O8) | api | after | `internal/planning/initiatives/visibility/{function,sql,walk}.go`, `internal/planning/initiatives/{service_visibility,handler_visibility}.go`, `internal/planning/syncprov/initiative_visibility.go` | U-F10-65, U-F10-48, U-F10-49, U-F10-38 | RULE-68, 78 (the readable set is lead team members, the initiative owner and `initiative.edit` holders, never derived from project links); an unreadable initiative is never named in a cycle, depth, conflict or count; rollups and walks skip it; `access_revoked` tombstone on a visibility change; search and webhook payloads omit it; p95 of list and rollup unchanged within 10 percent at 500 initiatives | L | U-F10-67 |
| U-F10-67 | UI: lead team picker (groups No lead team, Contributing teams derived from the initiative's projects, Your teams) and visibility control (after first release, Dec 3 2026, proposal awaiting owner) | ui | after | `src/features/initiatives/leadteam/{LeadTeamPicker,useContributingTeams}.tsx`, `src/features/initiatives/VisibilityControl.tsx` | U-F10-61, U-F10-65, U-F10-66 | spec `ui/planning.md` 4a.1; Contributing teams computed from data the client already has; choosing `team` visibility asks for confirmation and explains who loses access; axe 0 serious | M | U-F10-68 |
| U-F10-68 | Tests: initiative visibility and security (leak matrix across list, get, rollup, relations, links, sync, search, webhooks, export, notifications) (after first release, Dec 3 2026, proposal awaiting owner) | infra | after | `tests/planning/initiative_visibility_test.go`, `tests/security/initiative_leak_test.go`, `e2e/initiative-visibility.spec.ts` | U-F10-66, U-F10-67 | member outside the lead team, a member of a team that only contributes a project (denied), guest, customer, group member and admin matrices; no initiative name, id or count leaks through errors, rollups, search, sync or webhooks; deny wins; flows pass on Chromium and WebKit | M | none |
| U-F10-69 | API: resolve option for hierarchy and link conflicts (body object `resolve {strategy, link_ids}` on `POST /v1/initiative-relations`, `POST /v1/initiatives/{id}/projects`, `POST /v1/projects/{id}/initiatives/{initiative_id}`; conflict set, exact `link_ids` check, same transaction and advisory lock, `initiative.project_removed` with `reason=hierarchy_resolve`, audit entry `initiative.hierarchy_resolved`, `removed_project_links[]`) (Dec 3 2026, owner-approved W1B7-P7) | api | | `internal/planning/initiatives/resolve/{plan,apply,audit,errors}.go`, `internal/planning/initiatives/relations/handler_create_resolve.go`, `internal/planning/initiatives/projects/handler_add_resolve.go`, (the `reason` value `hierarchy_resolve` is documented in `F10c-events.md`, owned by U-F10-53) | U-F10-48, U-F10-53 | RULE-72, 73, section 4.2a; without `resolve` nothing is removed; `resolve` with a `link_ids` list that differs from the recomputed set is `409 resolve_stale` and changes nothing; removal, edge or link insert, events and audit entry are one transaction (a failure after the delete rolls everything back); two concurrent resolves and a concurrent link write: exactly one set of removals (race test, 200 iterations); an unreadable conflicting project or initiative makes `resolve_available` false and the request `422` without naming it; missing atom `403`; relation resolve needs both atoms, link resolve needs `initiative.project.manage`; more than 100 links `422` with `resolve_available=false`; replay with the same `Idempotency-Key` returns the same `201` and `removed_project_links[]`, a body with and without `resolve` never share a replay; `resolve` with no conflict is an ordinary create with an empty list; one `initiative.project_removed` per removed link with `change_group_id` equal to the main event; guest and customer 404; flag off `404 feature_disabled` | M | U-F10-55 |
| U-F10-70 | UI: conflict resolve dialog and removed-links toast (dialog shows the conflict and the projects that will be removed; toast names how many links were removed; no Undo in the first release) (Dec 3 2026, owner-approved W1B7-P7; layout a proposal awaiting owner) | ui | | `src/features/initiatives/resolve/{ResolveConflictDialog,ConflictProjectList,RemovedLinksToast,useResolveConflict}.tsx` | U-F10-69, U-F10-55, U-F10-50 | spec `ui/planning.md` 4a.1; the dialog opens from the inline conflict error of the add-parent picker and of the project Initiatives property and reads `extensions.conflicts[]` and `resolve`; text "N projects will be removed from <initiative> to keep <A> as parent of <B>" (link case: "N links of <project> will be removed to add it to <X>"), list of at most 10 projects with a "+N more" line, Cancel changes nothing and is the default focus, the confirm button is labelled with the count; hidden when `resolve_available` is false and the plain error stays; after success a toast "N projects removed from <initiative>" (no Undo, a Details popover lists the projects); focus returns to the invoking control; keyboard and axe 0 serious; Chromium and WebKit | M | U-F10-57 |
| U-F10-71 | UI: Settings > Initiative labels page (a view of the shared label table filtered by `applies_to`, scope toggle "Also usable on projects", create defaults to initiative, rename, recolour, archive, merge) (Dec 3 2026, decided by the assistant on the owner's delegation W1B7-P9, confirmed by the owner Dec 3 2026, batch 39) | ui | | `src/features/admin-workspace/initiatives/{InitiativeLabelsPage,LabelScopeToggle}.tsx` | U-F10-41, U-F10-59 | spec `ui/admin-workspace.md` 3d; route `/admin/initiative-labels`, atom `project.label.manage`, hidden while the flag is off; shows only labels whose `applies_to` contains `initiative`; removing a scope in use shows the count and the 409; a label used by both shows a "Projects and initiatives" chip and a delete confirmation naming both counts; axe 0 serious | S | U-F10-63 |
| U-F10-72 | API and UI: undo of a resolve (server undo token valid 10 minutes: removes the new edge or link and restores the removed links with their positions in one transaction; Undo action on the toast) (after first release, Dec 3 2026, accepted by the owner Dec 3 2026 (batch 39), W1B7-P7) | api | after | `internal/planning/initiatives/resolve/undo.go`, `src/features/initiatives/resolve/UndoAction.tsx` | U-F10-69, U-F10-70 | restore is refused with `409 undo_stale` when any restored link would now conflict or an initiative was archived or deleted; idempotent; same atoms as the resolve; the token is single use and bound to the caller | M | U-F10-73 |
| U-F10-73 | Migration: `project_labels.parent_id` (self composite FK, one level, checks) for label groups (after first release, Dec 3 2026, REQUIRED parity, accepted by the owner Dec 3 2026 (batch 39), W1B7-O9) | infra | after | `db/migrations/planning/<ts>_label_groups.sql` | U-F10-58, 04 5.4 | up/down; a group cannot have a parent, a child's `applies_to` must be a subset of its group's; archive cascade rule tested; RLS; `migrationlint` clean (expand only) | S | U-F10-74 |
| U-F10-74 | API: label groups (create group, move label into or out of a group, archive group, picker listing grouped) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | api | after | `internal/planning/labelgroups/{groups,handler_groups}.go` | U-F10-73, U-F10-59 | RULE-79; one level only; the group itself is not assignable; assignments survive a move; both project and initiative pickers receive the grouped list | M | U-F10-75 |
| U-F10-75 | UI: label groups on both label pages and in the pickers (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | ui | after | `src/features/admin-workspace/labels/{LabelGroupRow,GroupDialog}.tsx`, `src/features/labels/GroupedLabelPicker.tsx` | U-F10-74, U-F10-71, U-F10-41 | drag a label into a group, group heading in pickers, keyboard alternative, axe 0 serious | M | U-F10-76 |
| U-F10-76 | Migration and API: initiative id `I-n` (counter column, `initiatives.number`, ordered backfill, lookup by `I-12`, filter and search) (after first release, Dec 3 2026, REQUIRED parity, owner-accepted Dec 3 2026, batch 39, W1B7-O9) | api | after | `db/migrations/planning/<ts>_initiative_number.sql`, `internal/planning/initiatives/number/{alloc,lookup}.go` | U-F10-34, U-F10-36 | RULE-80; two concurrent creates never get the same number (race test); numbers never reused after delete; backfill in creation order is idempotent; `I-12` resolves in every `{id}` route; no new table | M | U-F10-77 |
| U-F10-77 | UI: initiative id display and search (`I-n` in list, detail header, copy id, command palette lookup) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | ui | after | `src/features/initiatives/InitiativeIdentifier.tsx` | U-F10-76, U-F10-39 | id shown beside the name, copy action, palette finds `I-12`, axe 0 serious | S | U-F10-78 |
| U-F10-78 | Migration and API: initiative resources (documents and links; `project_resources.initiative_id`, exactly-one check, routes, events `initiative.resource_added|removed` through `catalogs/addenda/F10d-events.md`) (after first release, Dec 3 2026, REQUIRED parity, owner-accepted Dec 3 2026, batch 39, W1B7-O9) | api | after | `db/migrations/planning/<ts>_initiative_resources.sql`, `internal/planning/initiatives/resources/{service,repo,handler_*}.go`, `catalogs/addenda/F10d-events.md` | U-F10-34, U-F10-36, U-F10-12 | RULE-81; the exactly-one-parent check holds in SQL tests; project resources unchanged; flag off `404 feature_disabled`; guest and customer 404; no new table; file kind reuses the `files` purpose `project_resource` (R20) | M | U-F10-79 |
| U-F10-79 | UI: initiative Resources section (add link or file, reorder, remove) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | ui | after | `src/features/initiatives/resources/{ResourcesSection,AddResourceDialog}.tsx` | U-F10-78, U-F10-39 | reuses the project resources components; keyboard reorder; axe 0 serious | S | U-F10-80 |
| U-F10-80 | Tests: after-release initiative parity (undo, label groups, `I-n` race, resources, visibility with groups) and E2E (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | infra | after | `tests/planning/initiative_after_parity_test.go`, `e2e/initiative-after-parity.spec.ts` | U-F10-72, U-F10-75, U-F10-77, U-F10-79 | each unit's acceptance passes together; tenant, visibility and sync leak checks for the new fields | M | none |
| U-F10-81 | Migration: `initiative_issue_labels` (+ unique `(workspace_id, label_id)`, composite FKs, guard trigger for group and archived labels, index, RLS) (after first release, Dec 3 2026, owner-adopted Dec 3 2026, batch 39; +1 table, 380) | infra | after | `db/migrations/planning/<ts>_initiative_issue_labels.sql` | U-F10-34, `data-model/02` 3.8 | up/down on empty seed; second initiative for one label rejected by the unique constraint; group, archived and cross-workspace labels rejected by the trigger and the FKs; RLS test (workspace B cannot read or write); `migrationlint` clean | S | U-F10-82 |
| U-F10-82 | API: attach, detach and list issue labels of an initiative (4.3), label delete and merge guard, sync provider `InitiativeIssueLabel`, picker field `include=initiative` (after first release, Dec 3 2026, owner-approved permission and set semantics, mechanics adopted with the owner's answers, batch 39) | api | after | `internal/planning/initiatives/issuelabels/{service,repo,guard,handler_*}.go`, `internal/planning/syncprov/initiative_issue_label.go` | U-F10-81, U-F10-36, U-F10-38, F04-U10 | RULE-83, 84; `initiative.edit` required (viewer role `403`, no atom `403`); `200` repeat on the same initiative, `409 label_already_attached` on another; 20-label cap; archived and group labels `422`; delete and merge of an attached label `409`; detach touches no issue row (row count and `updated_at` unchanged); `initiative.updated` carries `issue_label_ids`; idempotent replay; guest and customer `404`; tenant isolation | M | U-F10-85 |
| U-F10-83 | API: initiative rollup issue block (`issues {total, completed, by_status_category, overdue}` over the RULE-82 set, `scope=all` and `direct`) (after first release, Dec 3 2026, set semantics owner-approved, rest owner-adopted, batch 39) | api | after | `internal/planning/initiatives/rollup/{issues_union,issues_query}.go` | U-F10-49, U-F10-82 | an issue in a project of X that also carries an attached label counts once; an issue with two attached labels counts once; diamond and sibling cases follow RULE-74; viewer-computed (a restricted issue is not counted for a viewer without access, no hidden count); detach changes the numbers in the next read; `EXPLAIN` uses `issue_labels (label_id, issue_id)` and the project index; measured p95 at 100,000 issues recorded against the 300 ms proposal | M | U-F10-85 |
| U-F10-84 | API: computed `Initiative` filter and `initiatives` column for issues (registry field, SQL compile through projects and attached labels with descendants, Go evaluator, page-level lookup for the column) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | api | after | `internal/filter/{registry_issue_initiative,compile_initiative_issue}.go`, `internal/issueviews/initiatives_column.go` | U-F10-82, F07-U02, F07-U04, F07-U07, F08-U19 | RULE-86; `initiative = X` equals the SQL on the conformance fixtures including descendants, a diamond, a project link plus an attached label (one row), detach and a restricted issue; the column lookup is one query per page (no N+1, tested with a query counter); the JS form in F07-U18 is part of U-F10-86 | M | U-F10-86 |
| U-F10-85 | UI: initiative page Labels section (attach picker with type-to-filter, labels already on another initiative greyed with the initiative name when readable, chips with **Detach label**, **See issues** link, issue block of the rollup, no issue rows) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | ui | after | `src/features/initiatives/issuelabels/{IssueLabelsSection,AttachLabelPicker,DetachLabelAction,IssueRollupBlock}.tsx` | U-F10-82, U-F10-83, U-F10-39 | spec `ui/planning.md` 4a.5; Detach asks no confirmation but shows an Undo toast that re-attaches; keyboard path for attach and detach; viewers without `initiative.edit` see the chips without actions; empty state; axe 0 serious | M | U-F10-89 |
| U-F10-86 | UI: `Initiative` filter chip, filter builder entry and list column in the issue screens, JS query engine form (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | ui | after | `src/features/filters/fields/InitiativeField.tsx`, `packages/query-engine/src/fields/initiative.ts`, `src/features/issue-list/columns/InitiativesColumn.tsx` | U-F10-84, F07-U18, F07-U19 | JS engine equals the Go evaluator on the conformance suite; column shows the first initiative and `+N`; the filter is hidden while the flag is off; See issues from the initiative page lands on a list with this chip applied; axe 0 serious | S | U-F10-89 |
| U-F10-87 | API: delete with Convert to a label (preview, start, job `initiative.convert_to_label`, chunked idempotent apply, finalise, progress SSE, status, cancel, audit entry, `converted_to_label_id` on `initiative.deleted`) (after first release, Dec 3 2026, concept owner-approved, mechanics adopted with the owner's answers, batch 39) | api | after | `internal/planning/initiatives/convert/{preview,start,job,apply,finalize,cancel,progress}.go`, `internal/planning/initiatives/convert/handler_*.go` | U-F10-36, U-F10-53, U-F10-82, F00-U14, F04-U18 | RULE-87; the label is applied before any removal; kill the worker after every chunk and after finalise step N: the resume ends in the same state, a second full run changes nothing; cancel keeps the label; frozen sets and `drift` reported; name clash `409 label_name_taken` and reuse path; atoms `initiative.delete` plus `label.create` plus `label.assign` required; bulk origin suppresses notifications and rules; per-issue events carry `via=initiative_convert`; more than 5,000 projects `422 convert_too_large`; tenant isolation; projects, sub-initiatives and issues are not deleted or moved | L | U-F10-88 |
| U-F10-88 | UI: delete dialog with Convert to a label (three steps, summary counts, progress toast and final toast, Archive instead link, name clash handling) (after first release, Dec 3 2026, concept owner-approved, layout adopted with the owner's answers, batch 39) | ui | after | `src/features/initiatives/convert/{DeleteInitiativeDialog,ConvertOptionsStep,ConvertSummaryStep,ConvertProgressToast,useConvertToLabel}.tsx` | U-F10-87, U-F10-39 | spec `ui/planning.md` 4a.5; default is Delete only; step list visible; counts from the preview; progress toast survives navigation and shows done of total; cancel from the toast; failure state names what is kept; footnote about issues the actor cannot see; mobile layout; axe 0 serious | M | U-F10-90 |
| U-F10-89 | Tests: attached issue labels (no double counting in the four overlap cases, detach, permission matrix, tenant isolation, label lifecycle, concurrent attach of one label to two initiatives (exactly one wins), filter parity, sync) and E2E | infra | after | `tests/planning/initiative_issue_labels_test.go`, `tests/planning/initiative_issue_rollup_test.go`, `e2e/initiative-issue-labels.spec.ts` | U-F10-82, U-F10-83, U-F10-84, U-F10-85, U-F10-86 | each acceptance of the units passes together; leak matrix (restricted issue, private team label, guest, customer); 200-iteration race for the unique rule; E2E attach, see counts, filter, detach on Chromium and WebKit | M | none |
| U-F10-90 | Tests: delete with Convert to a label (resume after kill, idempotent rerun, cancel, drift, permission, tenant, restore, large set with 100,000 issues, no data loss assertions) and E2E | infra | after | `tests/planning/initiative_convert_test.go`, `tests/planning/initiative_convert_scale_test.go`, `e2e/initiative-convert.spec.ts` | U-F10-87, U-F10-88 | row counts of projects, sub-initiatives and issues equal before and after; every issue of the sets carries the label exactly once; the 100,000-issue run finishes with bounded memory and records its time; E2E three steps and progress toast on Chromium and WebKit | M | none |
| U-F10-91 | API and UI: Promote to initiative (create an initiative named after the project and link the project; one request through existing services, idempotent, nothing moved) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39, owner accepted RULE-88, batch 39) | api | after | `internal/planning/initiatives/promote/{service,handler}.go`, `src/features/projects/menu/PromoteToInitiative.tsx` | U-F10-36, U-F10-53, U-F10-55 | `POST /v1/projects/{id}/promote-to-initiative` needs `initiative.create` and `initiative.project.manage`; creates the initiative and the link in one transaction; the project keeps its issues and every field; a name clash gets a numeric suffix; replay returns the same initiative; flag off `404` | S | none |
| U-F10-44 | E2E: initiatives, project statuses, roadmap by initiative | infra | | `e2e/initiatives.spec.ts`, `e2e/project-statuses.spec.ts` | U-F10-39, U-F10-40, U-F10-41 | flows of `ui/planning.md` 4a pass on Chromium and WebKit (hierarchy flows are in U-F10-51, project-link flows in U-F10-57); flag off hides every entry point | M | none |
| U-F10-92 | Planning base migrations: data-model 04 section 19 steps 1 to 20 and 041a, 041b (71 tables of domain 04 across nine module folders; size L is the largest class, a split is listed in COUNT-CHANGE-PROPOSAL.md) | api | | `db/migrations/planning/<ts>_{extensions_and_helpers,projects,project_children,issue_planning_fks,planning_events,claim_functions}.sql`, `db/migrations/cycles/<ts>_cycles.sql`, `db/migrations/releases/<ts>_versions_releases.sql`, `db/migrations/{views,dashboards,analytics,docs,collab,kb}/<ts>_*.sql` (views: share_links, saved_views, favorites_recents, view_matcher_columns, saved_view_user_state; dashboards: dashboards; analytics: rollups, rollup_backfill, security_level_dimension; docs: documents; collab: collab; kb: kb_core, kb_public_path, kb_feedback_stats) (names from 04 section 19; timestamps: Missing specification; 04 numbers 001 to 095 are history) | F00-U06, F00-U58 | creates the 71 planning tables listed in COUNT-CHANGE-PROPOSAL.md as 04 sections 3 to 15 define them (not the 13 that U-F10-34, U-F10-47, U-F10-52, U-F10-58, F12-U01, F12-U31, F12-U40, KB-01 and F23-U19 create, nor `initiative_issue_labels`, which an after-first-release unit creates), partitioned tables with their first partitions, `btree_gist` exclusion on `cycles`, acyclic trigger on `project_dependencies`, grants of step 1 to the roles `draqen_rollup` and `draqen_public` (this unit does not create roles; `draqen_public` already exists in platform migration `20260101000500`, and lane A creates `draqen_rollup` in a small `platform` migration, decision G), `reporting` schema views and REVOKE writes of step 12, the four `planning.claim_*` functions of step 19, RLS on every tenant table; the F12, F13, F23 and F10 additions then apply on top | L | none |

## 11. Test plan

**Unit**: status machine timestamps; slug; dates order; fractional `sort_key`; health suggestion table (gap 0.09/0.10/0.11/0.25/0.26, overdue); progress calc (count/estimate, zero scope, coverage); forecast date; CSV escaping; template schema; filter compile; position resolver; scope-change calc; conflict days.
**Contract**: every operation of `contract/projects.yaml` against the running API (200/201/4xx shapes, `problem+json` codes, pagination, `expected_version` 409, Idempotency-Key replay returns identical body).
**Integration (Floci/docker Postgres 16)**: counters consumer after issue create/complete/cancel/move project/security level change; hourly reconcile corrects injected drift; snapshots nightly idempotent re-run; template apply atomic rollback when issue creation fails (no orphan milestone/rule); reminder rule created disabled; project delete -> rules paused `broken_reference`; team archive keeps projects; user removal cleanup; roadmap share render through `/v1/share/{token}`; expiry sweeper.
**Security**: tenant isolation (project id from workspace B returns 404; RLS missing GUC fails closed); IDOR on `{id}`, `milestone_id`, `update_id`, `resource_id`, `dependency_id` across projects; customer token 403 on all F10 routes; guest link sees only `customer_visible`, no internal projects, no restricted issue counts (compare `scope_count` with and without a restricted issue in the project), `hide_fields` really absent in JSON, `lead_id`/`custom_fields`/members absent; SQL injection through filter AST fields and `custom_fields.<key>`; URL scheme injection in resources (`javascript:`); CSV injection; token entropy and hash-only storage; timing equality of unknown vs revoked token; `own_only` enforcement (non-owner edit 403, owner OK); lead change needs `project.member.manage`; deny wins over allow; plan gating (`projects_adv`, `roadmap`, `share_links` -> 402).
**Performance** (budget `15-performance-budget.md`): list endpoint p95 < 150 ms with 5,000 projects, 1M issues; roadmap 500 bars p95 < 200 ms; graph p95 < 150 ms with 730 snapshot rows x 3 levels; counters recompute single project at 50k issues < 150 ms using `ix_issues_project_cat`; UI: list of 2,000 rows scroll 60 fps; roadmap drag INP < 100 ms with 300 bars, long task < 50 ms; initial JS of projects module < 150 KB gz, roadmap lazy chunk < 120 KB gz.
**Initiative hierarchy (Dec 2 2026)**: cycle and depth races (two transactions, 200 iterations), diamond rollup counts, tenant isolation of `initiative_relations`, guest and customer 404, restricted-team projects excluded from an outsider's rollup, soft delete and restore keep links, trigger backstop proven by direct SQL inserts that bypass the service, idempotent replay of `POST /v1/initiative-relations` (U-F10-47..51).

**Project-initiative links (Dec 3 2026)**: ancestor and descendant conflict at depth 1 to 5, the same conflict created by a hierarchy edge (race with a link insert, 200 iterations), diamond and sibling rollup counts (a project counted once per initiative, never summed), trigger backstop proven by direct SQL inserts, `InitiativeProject` sync leak matrix, idempotent replay of both POST routes (U-F10-52..57).
**Accessibility**: axe on list, detail tabs, roadmap, share dialog; keyboard-only drag alternative; screen reader labels on bars; contrast of health colors; reduced motion.
**i18n pseudo-locale**: `en-XA` and RTL (`ar`) render without overflow in pickers, bars truncate with tooltip; date formats follow locale; all keys exist in `en`.
**Migration**: up/down/up on seeded DB; expand-contract (GIN built `CONCURRENTLY` outside tx); no lock > 1 s on `projects`.
**E2E scenarios**: (1) create project from template -> milestones, issues, role defaults, disabled reminder rule; (2) post update at risk -> list health chip, notification to members; (3) add dependency -> conflict badge -> change dates -> badge clears; (4) cycle attempt rejected with message; (5) drag bar on roadmap -> dates saved, audit event `via=roadmap_drag`, undo; (6) create share link restricted to org with hide fields -> open anonymously -> no hidden fields -> revoke -> 404; (7) offline: change status, reload, queue flushes; (8) restricted issue added -> viewer without level sees `hidden_count` on graph.

## 12. Observability

- **Logs** (structured): `workspace_id, user_id, request_id, project_id, op, atoms, duration_ms, rows, via, warnings`; share access logs `link_id, outcome` (never token, never IP).
- **Metrics**: `planning_project_requests_total{op,status}`, `planning_roadmap_items`, `planning_roadmap_query_ms`, `planning_counter_lag_seconds` (outbox to counter write), `planning_counter_drift_total`, `planning_snapshot_rows_written`, `planning_snapshot_job_seconds`, `planning_auto_health_applied_total`, `planning_template_apply_seconds`, `planning_template_apply_failures_total{step}`, `planning_share_access_total{outcome=ok|expired|revoked|unknown}`, `planning_export_rows`.
- **Traces**: spans `projects.patch`, `projects.counters.recompute`, `roadmap.query`, `roadmap.share.render`, `templates.apply` with child spans per step.
- **Alarms**: counter lag p95 > 30 s for 10 min; drift total > 50/h; snapshot job not run in 26 h; roadmap p95 > 400 ms 15 min; template apply failure rate > 5%; share unknown-token rate spike (> 20/min per IP via WAF rate).
- **Dashboards**: "Planning health" (lag, drift, snapshots), "Projects API" (latency per op), "Roadmap" (items, shares, exports).

## 13. Rollout

- **Entitlements**: `core` (projects), `projects_adv` (dependencies, templates), `roadmap` (roadmap, exports), `share_links` (roadmap shares). Plan matrix per `16-editions-and-plans.md` (roadmap Pro+). Free plan: projects without roadmap/dependencies/templates; UI hides `G R` and shows upsell where applicable.
- **Flags**: `planning.projects` (default on), `planning.roadmap` (default on in dev, staged per workspace), `planning.roadmap_shares` (kill switch: when off all `/r/{token}` return 404 and create returns 503), `planning.auto_health` (job guard), `planning.project_custom_fields` (UI only).
- **Order**: migrations -> counters consumer + snapshots job deploy -> API -> UI flags. Backfill: run `planning.counter_reconcile --all` once per workspace after deploy to fill counters for imported issues; snapshots start from deploy day (history not backfilled; the graph shows "history starts <date>"; optional later `analytics_rebuild` for projects).
- **Kill switches**: flag per module; consumer `ProjectCounters` can be paused (counts fall back to live predicate query, slower).
- **Docs to update**: `ui/planning.md` (note final shortcuts and project custom fields), `08-keyboard-shortcuts.md` (`G R`, roadmap-local), `catalogs/events.md` index (F10 addendum), `catalogs/permissions.md` addendum list, admin guide pages (Templates, Share links), API reference (`contract/projects.yaml`), release notes.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F10-1 | Who may create a project spanning several teams? | (a) `project.create` on workspace or on at least one team and read on all; (b) on every team | (a) | (b) is stricter: change check in `Create`; no schema impact |
| D-F10-2 | Template issues limit and sync vs job | (a) <= 100 issues synchronous in one tx; (b) job for > 25 | (a) | large templates slow: switch to job and 202 response, contract change |
| D-F10-3 (ANSWERED Nov 17: (b) `customer_projects` link; plus cross-company grants) | Restrict roadmap share to one customer org: per-project link or all `customer_visible` | (b) require `customer_projects` link (R-F10-7 now accepted, DDL in F14) | (b), no fallback to all | empty roadmaps until staff link projects; cross-company authorisation handled by `organization_grants` (F02 7.9) |
| D-F10-4 | Slug redirects after rename | (a) none (ids resolve); (b) `project_slug_history` table | (a) | old bookmarks 404 after slug edit; slug is rarely edited |
| D-F10-5 | Required custom fields on projects | (a) not supported in v1; (b) per-field required flag | (a) | users ask for it; add `required` to project defs later (additive) |
| D-F10-6 | Roadmap PNG | (a) client-side render + server authorisation ticket; (b) server rendering with headless Chromium | (a) | large roadmaps render inconsistently across browsers; (b) adds infra |
| D-F10-7 | Reminder cadence source | (a) rule created from template (disabled) and the workspace setting is only default for new templates; (b) setting drives a built-in job | (a) | admin confusion between setting and rule; documented in settings help |
| D-F10-8 | Primary team for rule delegation on multi-team projects | (a) leads of any team of the project, setting read from primary team; (b) setting must be on for every team | (a) | a lead from a team that disabled delegation could manage rules on the project |
| D-F10-9 | Synced (imported) projects field locking | (a) lock name/status/dates with `force` escape; (b) never lock | (a) | importer resync overwrites local edits if (b) |
| D-F10-10 | May a project belong to several initiatives? (W1B7-Q1) | (a) one initiative per project (a `projects.initiative_id` column); (b) many, through join table `initiative_projects` (Linear UI picker is a multi-select; Linear's public GraphQL schema `InitiativeToProject`: a project cannot be linked to both an initiative and one of its ancestors or descendants) | **RESOLVED Dec 3 2026, owner-approved: (b) adopt** (`data-model/04` 5.16, section 4.2, RULE-71..74, U-F10-52 to U-F10-57) | none; the ancestor rule is from the GraphQL schema, not observed in the UI of a workspace without nested initiatives (UNVERIFIED there) |
| D-F10-11 | Hierarchy edge cases (W1B7-H1..P5): depth counting convention, soft-delete keeps links, link atom, no plan gate | as in ADR-015 13.3 | **Owner-approved Dec 5 2026 (batch 44, B44-13; W1B7-H1 to H8 accepted; the distinct-set rollup was approved separately, W1B7-O4)**: as in ADR-015 13.3 | docs only until built |
| D-F10-12 | Initiative parity timing (W1B7-Q2a) | status, priority, labels, saved views in the first release; lead team and private initiatives after | **RESOLVED Dec 3 2026, owner-approved (W1B7-O7):** first release units U-F10-58 to U-F10-63, after-release units U-F10-64 to U-F10-68; the status names are owner-approved (W1B7-P8), the label mechanism was decided by the assistant on the owner's delegation (W1B7-P9), the after-release shape is owner-approved in principle (W1B7-O8) | none for the timing; renaming the statuses is a check change and a data map |
| D-F10-13 | Hierarchy edge that would put a linked project under an initiative and its ancestor (W1B7-P7) | (a) reject with `422 initiative_project_conflict`, UI guided resolve by client-side unlink calls and retry; (b) `resolve` option on the server; (c) silent removal of the overlapping project links | **RESOLVED Dec 3 2026, owner-approved: (b)** reject by default, explicit opt-in `resolve` removes exactly the listed links server-side in one transaction (4.2a, RULE-73, U-F10-69, U-F10-70); (a) client-side guided resolve withdrawn; (c) never | resolve removes user links, so it needs the exact `link_ids`, both atoms, an audit entry and a confirmation dialog; Undo is after the first release (U-F10-72); Linear's behaviour for this case is UNDETERMINED |
| D-F10-14 | Initiative label mechanism (W1B7-P9) | (a) shared `project_labels` rows with an `applies_to` column plus join table `initiative_label_assignments`; (b) `label_ids uuid[]` on `initiatives`; (c) a separate initiative label set (2 more tables) | **DECIDED Dec 3 2026 by the assistant on the owner's delegation; confirmed by the owner Dec 3 2026 (batch 39): (a)** (reasons in ADR-015 13.9: foreign keys and tombstones, one admin UI, Linear's separate sets reproduced by `applies_to`, groups by `parent_id`, cheapest sync) | the table keeps its name `project_labels`; `applies_to` is checked by the service and a guard trigger |
| D-F10-15 | Private initiatives: who can read (W1B7-O8) | (a) `visibility` plus the lead team and the teams of the initiative's projects; (b) explicit `initiative_teams` join table; (c) `visibility` plus the lead team only (plus owner and `initiative.edit` holders) | **owner-approved in principle Dec 3 2026 (simple, clear, secure): (c)**; (a) rejected (audience changes silently when a project is linked, circular with project visibility); (b) not needed (+1 table, 380, would need owner reconfirmation) | only one team can see a private initiative; several teams need (b) |
| D-F10-16 | Issue labels attached to an initiative: table and rollup mechanism (batch 38; ADR-015 13.10) | (a) one link table `initiative_issue_labels` with unique `(workspace_id, label_id)`, computed rollup, no issue row touched; (b) physically move or copy issues after about five minutes; (c) many-to-many | **OWNER-ADOPTED Dec 3 2026 (batch 39):** (a), after the first release; the owner's wish (one label to one initiative, detach removes the issues, no issue list on the initiative page) is met; (b) rejected (an issue has one project, detach would lose data), (c) rejected unless it costs no extra work (it does) | (b) risks lost data; (c) widens later by dropping one constraint |
| D-F10-17 | Conversions and delete flow (batch 38; ADR-015 13.10) | (a) Initiative to label only through the delete flow, Project to initiative as Promote (link), no Initiative to project, no generic switching, no auto-created name labels (computed `Initiative` filter instead); (b) generic type switching; (c) auto-created labels | The delete flow concept is **owner-approved Dec 3 2026**; the subset (a) is **owner-adopted Dec 3 2026 (batch 39)** | (b) and (c) risk data loss, stale names and two sources of truth |

## 15. Definition of done

- [ ] All 28 work units merged; `contract/projects.yaml` linted and conformance tests green.
- [ ] RULE-1..62 each have at least one automated test (traceability table in `tests/planning/RULES.md`).
- [ ] Tenant isolation, IDOR, guest/link, restricted-issue and plan-gating tests pass.
- [ ] Counters consumer idempotent, reconcile corrects drift, snapshots idempotent.
- [ ] Performance targets of section 11 met in CI with the seed of U-F10-03.
- [ ] a11y (axe + keyboard drag alternative) and pseudo-locale checks pass; all i18n keys present in `en`.
- [ ] Events and permission addenda (`catalogs/addenda/F10-events.md`, `F10-permissions.md`) merged into the catalogue by the catalogue owner; shortcuts registered in `08`.
- [ ] Shared roadmap verified: token shown once, hash-only stored, expiry and revoke work, `hide_fields` stripped server side, no internal or restricted data reachable.
- [ ] Reminder rule created disabled by default and never auto-enabled.
- [ ] Observability dashboards and alarms deployed; flags and kill switches tested in staging.
- [ ] Docs updated (section 13) and decisions D-F10-1..9 acknowledged or changed.
