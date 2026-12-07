# F09 Triage, My issues, Home, favorites/recents, sidebar layout data

Status: draft for review (conventions v2). Phase: 1 (triage, my issues, favorites, recents, navigation) and 2 (home widgets beyond the five core ones). Priority: P0 for triage + navigation + my issues, P1 for home.
Related: `ui/views-search-home.md` s3-s5, `ui/shell.md` s2-s3 and s5-s7, ADR-003, ADR-008, ADR-010, ADR-012, `08-keyboard-shortcuts.md`, `data-model/02` 3.5/3.6/3.13/3.17, `03` 3.34 and settings registry, `04` 9-11, `05` 4.12, `06` 8.2/6.3, `catalogs/addenda/F09-*.md`.

## 1. Summary and scope

**In scope**
- **Triage** per team: incoming queue (pending / snoozed / recently triaged), accept dialog (one step), decline with reason + requester notification, mark duplicate, snooze, triage SLA display (metric `triage` of 05), team triage settings, responsible users (notify or round-robin assign), auto-triage hook (rule trigger `issue_triage_entered` + rule action `triage.accept`), reopen (undo) of a triage decision, batch actions, count badge.
- **My issues** (`/my`, `G M`): tabs Assigned, Created, Subscribed, Activity, Mentioned, Reported; tab counts; per-user display/filter state per tab; reuse of the shared issue list engine.
- **Home** (`/home`): widget registry, per-user layout, role/workspace default layout, default home target resolution (user pref, role default, workspace default).
- **Favorites and recents**: CRUD, ordering (fractional `sort_key`), `Shift+F`, recents write throttle, `O I` recents list, command-menu empty-input feed.
- **Sidebar customisation data**: `GET /v1/me/navigation`, `shell_layout` merge (workspace default, role override, user override, locks), reset, admin default and lock endpoints.

**Internal requests versus customer tickets (ITSM boundary, Owner-approved Dec 4 2026, CAP-ITSM-1).** The triage queue specified here is a possible reusable building block for work that arrives without a team decision; whether customer tickets from F14 to F16 and internal workplace and IT requests (the Linear Asks equivalent, within the owner-approved parity scope) share one queue or use separate ones is **Missing specification** (owner question; F16 also leaves reuse of the queue undecided). They are distinct concepts: external tickets carry customers, SLA, the service desk and email; internal requests are workplace or IT requests. Who may raise an internal request (workspace members only, or also people without an account, as Linear Asks allows) and how a requester is authenticated are **Missing specification** (owner question). **Owner-approved Dec 5 2026 (batch 44, B44-16; Q-ITSM-1 and Q-ITSM-2):** an internal request is an **issue in triage** (as in Linear), reusing the F04 workflow and the issue key, and reusing the F16 intake sources; its plan placement is to be set later. What the owner did not state stays **Missing specification**: whether it uses this queue as a shared queue or its own, how it is told apart from an external ticket in the interface, and the remaining Q-ITSM-3 to Q-ITSM-8 (rotation, forms and templates, on-call providers, SLA and customers, alert intake, public status page). Specified here and relevant to the parity scope: triage queue and ownership (section 1 above; classification as intake and triage in the coverage matrix: Owner-approved), responsible users with notify or round-robin assignment (RULE-16), auto-triage rules as routing, prioritisation and assignment (section 5.4, plan `triage_rules`). **Missing specification** (not specified anywhere): skipping out-of-office members in the rotation; rotation by an external on-call schedule (PagerDuty, OpsGenie, Rootly, incident.io); a requirement that priority is set before an issue leaves triage; internal-request templates and forms. **Conflict to resolve (owner question):** RULE-16 assigns by fewest pending triage assignments, whereas the official Linear documentation (accessed Dec 4 2026) describes in-turn rotation that does not balance workload; which behaviour Draqen follows is not decided. Separate native ITSM modules (incident, problem, change, CMDB, IT asset management, full service catalogue, enterprise on-call platform) are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026) and are not part of triage.

**Out of scope** (owner): the shell frame, top bar, command menu implementation (L1 shell); inbox and notifications (F-inbox, 06 8.x); saved views, filter builder, search (F-views/F12); analytics dashboards (04 11, F-dashboards); customer layout pages "My tickets"/"New ticket" (05/customer portal feature; only the home-target resolution is here); AI triage suggestions (Phase 4, atom `ai.triage.suggest`, UI slot reserved); custom sidebar folders/links (later per shell s3); recent searches (F-search owns `recent_searches`).

**Launch scope**: everything in "In scope" except `review_requests` home widget (needs `integrations_git`, ships when F-git lands; widget registered but hidden when the integration is absent) and AI chips (reserved slot only).

## 2. Dependencies

### 2.1 Consumed interfaces (assumptions)
| From | Interface | Assumed behaviour |
|---|---|---|
| 02 issues service (`internal/issues`) | `Service.Update(ctx, tx pgx.Tx, id uuid.UUID, patch Patch, opts UpdateOpts) (Issue, error)` with `opts{Via string; ExpectedVersion *int; ChangeGroupID uuid.UUID; BypassGates bool}` | runs gates in-transaction (R11), writes `issue_events`, returns `*GateFailedError{RuleID, Message, Missing []MissingField}` |
| 02 | `Service.MoveTeam(ctx, tx, id, teamID, statusID *uuid.UUID, opts) (Issue, error)` | handles key change, `external_refs`, workflow remap |
| 02 | `Service.MarkDuplicate(ctx, tx, id, originalID uuid.UUID, opts) (DuplicateResult, error)` | invariant 15 (relation, status = `is_duplicate_target`, resolution `system_key='duplicate'`, subscriber merge per `workflow.duplicate_behavior`) |
| 02 | `Repo.SetTriage(ctx, tx, id, TriageUpdate{State string; EnteredAt, SnoozedUntil, TriagedAt *time.Time; TriagedByID *uuid.UUID; Clear bool}) error` | writes the 5 triage columns only; DB CHECKs of 02 3.6 apply. **Request to 02** (see 3.3) |
| 02 | calls `triage.Hook.Entered(ctx, tx, issueID, reason)` when it sets `triage_state='pending'` (before commit) | F09 provides, see 2.2 |
| 02 comments service | `comments.Service.Create(ctx, tx, in CreateComment) (Comment, error)` with `in.Visibility in internal|external`, `in.Source="web"`, `in.Template` optional | emits `comment.created`; external comments follow 05/06 customer notification rules |
| 02 | `GET /v1/resolutions?kind=decline_reason` (reads) | decline reason list (`resolutions` 3.5) |
| 03 settings | `settings.Resolver.Get(ctx, key, scope Scope) (SettingValue, error)`, `settings.Service.Set(ctx, key, scope, value, opts)` | registry keys requested in 3.3 |
| F15 SLA | `sla.Service.AttachPolicy(ctx, tx, issueID, policyID uuid.UUID) error` (**missing in F15; unit F15-U30 in INTEGRATION-REPORT**; until then triage accept relies on `ResolvePolicy` applicability rules and ignores `sla_policy_id` with the warning `sla_policy_ignored`); reads `issue_sla` rows with `metric='triage'` | timer started on `issue.triage_entered`, stopped by `issue.triage_accepted|declined|duplicate_marked` (05 4.12 consumer) |
| 06 rules engine | trigger registry `RegisterTrigger(TriggerDef)`, action registry `RegisterAction(ActionDef)` | trigger/action added by F09 (5.4) |
| 06 notifications | notification types `system_notice`, `ticket_status`; counters `inbox_counters` (8.7) | unread badge read, no counting |
| 04 | tables `favorites`, `recent_items`, `saved_view_pins`, `saved_views` (system views `my.*`); `dashboards` for `default_home='dashboard'` target validation | read/write as 04 10.1-10.2 specify |
| F-views engine | `issuelist.Engine.List(ctx, ListSpec) (Page[IssueRow], error)` with `ListSpec{ Filter FilterAST; Extra ExtraPredicate; OrderBy []Order; First int; After string; Viewer Viewer }` where `ExtraPredicate func(alias string) (sql string, args []any)` is ANDed after the non-removable visibility predicate | **Request to F-views**: expose `Extra`. Visibility (01 4.4, S1, ADR-008) always applied inside |
| 01 authz | `authz.Can(ctx, atom, scope) bool`, `authz.RolesOf(ctx) []Role` (ordered by precedence, first wins), `authz.MemberType(ctx)` | |
| platform | `fracindex.Between(a, b string) string`, `outbox.Write(tx, evt)`, `jobs.Register(kind, fn)`, `entitlements.Has(ctx, key)` | F3 core kit |

### 2.2 Provided interfaces
```go
// internal/triage/hook.go : called by 02 in the same tx
type Hook interface {
    Entered(ctx context.Context, tx pgx.Tx, issueID uuid.UUID, reason EnterReason) error // assigns responsible per team setting; never fails the caller (logs and returns nil on assign error)
}
type EnterReason string // created|intake|reopened|moved|manual (= issue.triage_entered.reason)

// internal/triage/service.go
type Service interface {
    Accept(ctx context.Context, in AcceptInput) (AcceptResult, error)
    Decline(ctx context.Context, in DeclineInput) (DeclineResult, error)
    Duplicate(ctx context.Context, in DuplicateInput) (DuplicateResult, error)
    Snooze(ctx context.Context, in SnoozeInput) (Issue, error)
    Unsnooze(ctx context.Context, issueID uuid.UUID, actor Actor) (Issue, error)
    Reopen(ctx context.Context, in ReopenInput) (Issue, error)
    Queue(ctx context.Context, q QueueQuery) (Page[TriageItem], error)
    Count(ctx context.Context, teamID uuid.UUID) (TriageCount, error)
}
// rule action entry (06 registry): key "triage.accept", params = AcceptInput subset (5.4)

// internal/navigation/api.go : used by shell, PATCH /v1/me/prefs delegate, 03 blueprint apply
type LayoutService interface {
    Resolve(ctx context.Context, viewer Viewer) (EffectiveLayout, error)
    ApplyUserPatch(ctx context.Context, viewer Viewer, doc ShellLayoutV1, expectedVersion int) (ShellLayoutV1, []string /*ignored locked ids*/, error)
    ResetUser(ctx context.Context, viewer Viewer) error
    SetDefault(ctx context.Context, scope DefaultScope, doc ShellLayoutV1) error // workspace or role
}
type HomeResolver interface { Target(ctx context.Context, viewer Viewer) (HomeTarget, error) } // used by router at app start
type RecentsWriter interface { Touch(ctx context.Context, viewer Viewer, visits []Visit) error } // used by issue detail, project page, doc page on open
```
Store entities (sync store, section 9): `favorites`, `recent_items`, `navigation`, `home_layout`, `my_issue_state`, `triage_counts`.

## 3. Data

### 3.1 Tables used (one new table in batch 33: `favorite_folders`, proposal)
| Table | Owner | Use |
|---|---|---|
| `issues` (`triage_state`, `triage_entered_at`, `triage_snoozed_until`, `triaged_at`, `triaged_by_id`, `channel`, `intake_source_id`, `reporter_id`, `created_by_id`, `resolution_id`, `status_category`, `sla_state`, `sla_next_due_at`) | 02 3.6 | triage queue, my issues |
| `issue_assignees`, `issue_subscribers`, `mentions`, `issue_events` | 02 3.7, 3.13, 3.17, 3.24 | tabs Assigned, Subscribed, Mentioned, Activity |
| `resolutions` (kind `decline_reason`) | 02 3.5 | decline reasons |
| `issue_relations` | 02 3.10 | duplicate |
| `issue_sla` (`metric='triage'`) | 05 4.12 | triage clock chip |
| `intake_sources` | 05 | source icon/name |
| `user_prefs` (`default_home`, `default_home_ref_id`, `shell_layout`) | 03 3.34 | home target and sidebar layout |
| `settings` / `setting_defs` | 03 3.29-3.30 | team triage settings, `shell.layout`, `home.*` defaults |
| `favorites`, `favorite_folders` (new, batch 33), `recent_items` | 04 10.1, 10.1b, 10.2 | favorites with folders, `O I` |
| `saved_views` (`system_key` `my.*`), `saved_view_pins` | 04 9.1, 9.6 | pinned views in sidebar and Home |
| `git_links` | 06 6.3 | `review_requests` widget |
| `inbox_counters` | 06 8.7 | unread badge in navigation |

### 3.2 Seeded system views (04 9.1, `scope='workspace'`, `is_system=true`)
`my.assigned`, `my.created`, `my.subscribed`, `my.activity`, `my.mentioned`, `my.reported`. They carry only default `display` (list, group by status, columns). They are **not executed as saved views**: tab sources are compiled by `internal/myissues` (3.4 rule). Per-user overrides live in `user_prefs.my_issues_state`.

### 3.3 Requests to other domains
| To | Table/key | Change | Reason |
|---|---|---|---|
| 02 | `Repo.SetTriage` | new narrow repo method (2.1) | single writer of triage columns, keeps invariant 16 in 02 |
| 02 | index `ix_issues_team_triage_snoozed` | `(team_id, triage_snoozed_until, id) WHERE deleted_at IS NULL AND triage_state = 'snoozed'` | Snoozed tab (existing 13 is not team scoped) |
| 02 | index `ix_issues_team_triaged` | `(team_id, triaged_at DESC, id DESC) WHERE deleted_at IS NULL AND triage_state IN ('accepted','declined','duplicate')` | Recently triaged tab |
| 02 | index `ix_issue_events_actor_issue` | `(workspace_id, actor_id, created_at DESC) WHERE actor_type = 'user'` partition-local (02 s11 lists `(actor_id, created_at desc)`; this adds `workspace_id` lead and the actor_type filter) | Activity tab |
| 03 | `user_prefs.default_home` CHECK | extend to `('inbox','my_issues','home','team','dashboard','saved_view','my_tickets')`; `default_home_ref_id` required iff value in `team`,`dashboard`,`saved_view` (team -> `teams.id`) | spec allows "a team page" and "Home dashboard"; customers default `my_tickets` |
| 03 | `user_prefs.home_layout jsonb not null default '{}'` | schema `home_layout_v1` (5.2) | per-user Home widgets |
| 03 | `user_prefs.my_issues_state jsonb not null default '{}'` | schema in 3.5 | per-tab display/filter |
| 03 | `user_prefs.version` already exists | bumps on these columns too | optimistic concurrency |
| 03 | setting keys (all `lockable` where noted, scopes `W` workspace, `T` team, `R` role) | see table 3.6 | |
| 03 | event `user_prefs.updated.keys` enum | add `home_layout`, `my_issues_state`, `default_home` | catalogue lists keys generically |
| 06 | job kinds | `triage.unsnooze` is **not new**: it is 02's `issues.unsnooze_triage` (implementation here); new `me.prune_recents` (daily) | R18 registry |
| 06 | rule engine | trigger `issue_triage_entered`, action `triage.accept` (5.4); entitlement `triage_rules` already registered (Plus) | |
| 06 | retention keys | `me.recent_items` (90 d / 100 rows), no other | |
| 06 | entitlement keys | uses existing `core`, `triage`, `triage_rules`, `sla`, `integrations_git` | none new |
| 04 | `saved_view_pins` | none; sidebar pins resolved as read | |
| 04 | **R-F09-9 (batch 33, proposal)** new table `favorite_folders {id, workspace_id, user_id, name, sort_key, created_at, updated_at}` (`data-model/04` 10.1b) and `favorites.folder_id uuid null` replacing the reserved text column `folder` (always null today, so no backfill); unique `(user_id, lower(name))`; max 50 folders per user | sidebar Favorites folders (`ui/issue-list-surfaces.md` 1.2) |
| 04 | `shell_layout` JSON schema gains `inbox_badge` (`count`, `dot`, `none`) and `favorites_open` (folder ids) | no column, inside the existing 16 KB `user_prefs.shell_layout` |
| F-views | `ExtraPredicate` (2.1) | | |

### 3.4 Tab sources (rule: never persisted as saved filters)
| Tab | Source predicate (viewer = `$me`) | Order | Index used |
|---|---|---|---|
| assigned | `EXISTS (SELECT 1 FROM issue_assignees a WHERE a.issue_id = i.id AND a.user_id = $me)` | `updated_at DESC, id DESC` (user may change) | `issue_assignees (workspace_id, user_id, issue_id)` |
| created | `i.created_by_id = $me` | `created_at DESC, id DESC` | `ix_issues_creator` |
| subscribed | `EXISTS (SELECT 1 FROM issue_subscribers s WHERE s.issue_id = i.id AND s.user_id = $me AND s.state = 'subscribed')` | `updated_at DESC, id DESC` | `issue_subscribers (workspace_id, user_id, issue_id) WHERE state='subscribed'` |
| activity | `i.id IN (SELECT issue_id FROM my_recent_actions)` (CTE below), at most 500 issues, order = my last action time | `last_action_at DESC, id DESC` | `ix_issue_events_actor_issue` |
| mentioned | `i.id IN (SELECT issue_id FROM mentions WHERE user_id=$me AND issue_id IS NOT NULL AND visibility allowed)` | latest mention time DESC | `mentions (workspace_id, user_id, created_at DESC) WHERE issue_id IS NOT NULL` |
| reported | `i.reporter_id = $me` | `created_at DESC, id DESC` | `ix_issues_reporter` |

Default display filter for all tabs: open items only (`status_category IN ('triage','backlog','unstarted','started')`) plus an "All / Closed" toggle stored in tab state. Archived hidden, trash hidden.

### 3.5 JSON schemas
`user_prefs.my_issues_state` v1: `{"v":1,"tabs":{"assigned":{"filter":{},"display":{"layout":"list","group_by":["status"],"order_by":[{"field":"updated_at","dir":"desc"}],"columns":[...],"show_closed":false}},"created":{...}}, "last_tab":"assigned"}`; `display` validates against 04 9.8 (`display` schema v1); `filter` is filter-AST v1 (04 9.7); max 16 KB; unknown tab keys rejected.

`user_prefs.home_layout` v1 = `home_layout_v1` (5.2). `shell_layout` v1 as 03 3.34 (unchanged). Extra rule (this feature): `sidebar.sections[].items` ids come from the registry in 5.1; unknown ids are ignored at render and stripped on save.

### 3.6 Setting keys requested (03 registry; type, default, scopes, lock)
| Key | Type | Default | Scopes | Lock |
|---|---|---|---|---|
| `triage.responsible_user_ids` | json `uuid[]` (max 20, must be members with `issue.triage` on the team) | `[]` | T | no |
| `triage.responsible_mode` | enum `none`,`notify`,`assign_round_robin` | `notify` | W,T | no |
| `triage.restrict_to_responsible` | bool (only responsible users or holders of `team.settings.triage.edit` may act) | `false` | W,T | yes |
| `triage.accept_status_id` | uuid_ref null (status of the team's workflow, category backlog/unstarted) | null | T | no |
| `triage.decline_requires_text` | bool | `false` | W,T | no |
| `triage.notify_requester_default` | bool (initial state of the notify toggle when the issue has an external requester) | `true` | W,T | no |
| `triage.show_decline_reason` | bool (include the reason in the external message; P-TRIAGE payload) | `true` | W,T | yes |
| `triage.snooze_max_days` | int 1..365 | 90 | W | no |
| `home.layout` | json `home_layout_v1` | code default (5.2) | W,R | yes |
| `home.default_target` | json `{kind, ref_id?}` (`kind` = home value list in 3.3) | `{"kind":"my_issues"}`; customer role seeds `my_tickets` | W,R | yes |
Events: `setting.updated` (catalogue). Plan: `triage` all plans; setting `triage.responsible_mode=assign_round_robin` and any `triage_rules` use need Plus (service check, `entitlement_required` feature `triage_rules`).

### 3.7 Migration ordering
1. 03 migration: `user_prefs` columns + CHECK, setting defs (3.3/3.6). 2. 02 migration: `SetTriage`, three indexes (CREATE INDEX CONCURRENTLY, own migration file each). 3. `views/` seed of `my.*` system views (04 seeding job, idempotent upsert on `(workspace_id, NIL, system_key)`). 4. F09 code. No data backfill (existing `user_prefs` rows get `'{}'`).

## 4. API contract

Conventions: `12-api-conventions.md` (keyset pagination `first` default 50 max 250, `application/problem+json`, `Idempotency-Key` 24 h, `expected_version`). Triage mutations require `expected_version` of the **issue** (`issues.version`); layout mutations require `expected_version` of `user_prefs.version`. Rate-limit cost: reads 1 per object (navigation flat 5, home data flat 20); triage mutation 5; triage batch `5 * n` (max 100 items, so max 500).

| Operation | Permission atoms (all must pass) | Entitlement | Notes |
|---|---|---|---|
| `GET /v1/teams/{team}/triage` | `triage.queue.read` (new, addendum), `issue.read` | `triage` | internal members only; visibility predicate appended |
| `GET /v1/teams/{team}/triage/count` | `triage.queue.read` | `triage` | capped 1000 |
| `GET /v1/teams/{team}/triage/config` | `triage.queue.read` | `triage` | effective settings + decline reasons + responsible |
| `POST /v1/issues/{id}/triage/accept` | `issue.triage` (team), per-field atoms `field.<key>.edit` for provided fields, `issue.move_team` when team changes, `comment.create.internal|external` when `note` present, `sla.policy.manage`-free (SLA policy picked from allowed list, no atom) | `triage` | gates run |
| `POST /v1/issues/{id}/triage/decline` | `issue.triage`, `comment.create.external` when `notify_requester` | `triage` | |
| `POST /v1/issues/{id}/triage/duplicate` | `issue.triage`, `issue.relation.manage`, `issue.read` on original | `triage` | |
| `POST /v1/issues/{id}/triage/snooze` and `/unsnooze` | `issue.triage` | `triage` | |
| `POST /v1/issues/{id}/triage/reopen` | `issue.triage` | `triage` | undo of accept/decline/duplicate |
| `POST /v1/teams/{team}/triage/batch` | as per action | `triage` | per-item results, one tx per item |
| `GET /v1/me/issues`, `GET /v1/me/issues/counts` | `issue.read` | `core` | customers: tabs `created`,`reported` only |
| `GET /v1/me/issues/state`, `PUT /v1/me/issues/state/{tab}`, `DELETE /v1/me/issues/state/{tab}` | `issue.read` | `core` | |
| `GET /v1/me/home`, `GET /v1/me/home/data`, `PUT /v1/me/home/layout`, `DELETE /v1/me/home/layout`, `PUT /v1/me/home/default` | `me.layout.edit` for writes, `issue.read` for data | `core` | internal members |
| `GET /v1/me/navigation` | `me.permissions.read` | `core` | |
| `PUT /v1/me/shell-layout`, `DELETE /v1/me/shell-layout` | `me.layout.edit` | `core` | |
| `GET/PUT/DELETE /v1/admin/shell-layout`, `GET/PUT/DELETE /v1/admin/home-layout` | `workspace.settings.edit` | `core` | audit `log`, event `setting.updated` |
| `GET/POST /v1/me/favorites`, `POST /v1/me/favorites/{id}/move`, `DELETE /v1/me/favorites/{id}` | `me.favorites.manage` + read of target | `core` | `GET` returns folders with nested items; `POST` and `move` accept `folder_id` (batch 33) |
| `POST /v1/me/favorites/folders`, `PATCH/DELETE /v1/me/favorites/folders/{id}`, `POST /v1/me/favorites/folders/{id}/move` | `me.favorites.manage` | `core` | folders, one level, 50 per user; delete returns items to the root (batch 33, unit F09-27) |
| `GET /v1/me/recents`, `POST /v1/me/recents` | `me.favorites.manage` | `core` | |

Error codes: `gate_failed` (422, accept/decline/duplicate status changes), `conflict` (409, version), `triage_invalid_state` (409), `triage_disabled` (409, team has `triage.enabled=false`), `triage_restricted` (403), `validation_failed` with field codes `decline_reason_required`, `decline_text_required`, `duplicate_target_invalid`, `duplicate_self`, `snooze_out_of_range`, `status_not_allowed`, `responsible_invalid`, `limit_reached`, `layout_too_large`, `unknown_widget`; `entitlement_required` (feature `triage_rules`, `integrations_git`); `forbidden`, `not_found`.

```yaml
# contract/triage-home.yaml  (F09)
openapi: 3.1.0
info: {title: Draqen F09 triage, my issues, home, navigation, favorites, version: 0.1.0}
paths:
  /v1/teams/{team}/triage:
    get:
      operationId: listTriageQueue
      summary: Triage queue of a team (oldest first)
      x-permissions: [triage.queue.read, issue.read]
      x-entitlement: triage
      x-rate-cost: per-object
      parameters:
        - {name: team, in: path, required: true, schema: {type: string}, description: team id or key}
        - {name: state, in: query, schema: {type: string, enum: [pending, snoozed, recent], default: pending}}
        - {name: source, in: query, schema: {type: string, enum: [email, form, slack, api, web, import]}}
        - {$ref: '#/components/parameters/first'}
        - {$ref: '#/components/parameters/after'}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/TriageItemPage'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {description: triage_disabled, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /v1/teams/{team}/triage/count:
    get:
      operationId: getTriageCount
      x-permissions: [triage.queue.read]
      x-entitlement: triage
      parameters: [{name: team, in: path, required: true, schema: {type: string}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/TriageCount'}}}}
  /v1/teams/{team}/triage/config:
    get:
      operationId: getTriageConfig
      x-permissions: [triage.queue.read]
      x-entitlement: triage
      parameters: [{name: team, in: path, required: true, schema: {type: string}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/TriageConfig'}}}}
  /v1/issues/{id}/triage/accept:
    post:
      operationId: triageAccept
      x-permissions: [issue.triage]
      x-entitlement: triage
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/issueId'}, {$ref: '#/components/parameters/idempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/AcceptRequest'}}}}
      responses:
        '200': {description: accepted, content: {application/json: {schema: {$ref: '#/components/schemas/TriageResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {description: gate_failed or validation_failed, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /v1/issues/{id}/triage/decline:
    post:
      operationId: triageDecline
      x-permissions: [issue.triage]
      x-entitlement: triage
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/issueId'}, {$ref: '#/components/parameters/idempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/DeclineRequest'}}}}
      responses:
        '200': {description: declined, content: {application/json: {schema: {$ref: '#/components/schemas/TriageResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/issues/{id}/triage/duplicate:
    post:
      operationId: triageDuplicate
      x-permissions: [issue.triage, issue.relation.manage]
      x-entitlement: triage
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/issueId'}, {$ref: '#/components/parameters/idempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/DuplicateRequest'}}}}
      responses:
        '200': {description: marked, content: {application/json: {schema: {$ref: '#/components/schemas/TriageResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/issues/{id}/triage/snooze:
    post:
      operationId: triageSnooze
      x-permissions: [issue.triage]
      x-entitlement: triage
      parameters: [{$ref: '#/components/parameters/issueId'}, {$ref: '#/components/parameters/idempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/SnoozeRequest'}}}}
      responses:
        '200': {description: snoozed, content: {application/json: {schema: {$ref: '#/components/schemas/TriageResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/issues/{id}/triage/unsnooze:
    post:
      operationId: triageUnsnooze
      x-permissions: [issue.triage]
      x-entitlement: triage
      parameters: [{$ref: '#/components/parameters/issueId'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/VersionOnly'}}}}
      responses:
        '200': {description: back in queue, content: {application/json: {schema: {$ref: '#/components/schemas/TriageResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/issues/{id}/triage/reopen:
    post:
      operationId: triageReopen
      summary: Undo accept, decline or duplicate; issue returns to the queue (status back to the team triage status)
      x-permissions: [issue.triage]
      x-entitlement: triage
      parameters: [{$ref: '#/components/parameters/issueId'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/VersionOnly'}}}}
      responses:
        '200': {description: reopened, content: {application/json: {schema: {$ref: '#/components/schemas/TriageResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/teams/{team}/triage/batch:
    post:
      operationId: triageBatch
      x-permissions: [issue.triage]
      x-entitlement: triage
      parameters: [{name: team, in: path, required: true, schema: {type: string}}, {$ref: '#/components/parameters/idempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/TriageBatchRequest'}}}}
      responses:
        '200': {description: per-item results, content: {application/json: {schema: {$ref: '#/components/schemas/TriageBatchResponse'}}}}
  /v1/me/issues:
    get:
      operationId: listMyIssues
      x-permissions: [issue.read]
      x-rate-cost: per-object
      parameters:
        - {name: tab, in: query, required: true, schema: {type: string, enum: [assigned, created, subscribed, activity, mentioned, reported]}}
        - {name: filter, in: query, schema: {type: string}, description: url-encoded filter AST v1}
        - {name: order_by, in: query, schema: {type: string, enum: [updated_at, created_at, priority, due_date, sla_due, my_activity]}}
        - {name: show_closed, in: query, schema: {type: boolean, default: false}}
        - {$ref: '#/components/parameters/first'}
        - {$ref: '#/components/parameters/after'}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/MyIssuePage'}}}}
        '403': {$ref: '#/components/responses/Problem'}
  /v1/me/issues/counts:
    get:
      operationId: getMyIssueCounts
      x-permissions: [issue.read]
      responses:
        '200': {description: open counts capped at 999, content: {application/json: {schema: {$ref: '#/components/schemas/MyIssueCounts'}}}}
  /v1/me/issues/state:
    get:
      operationId: getMyIssueState
      x-permissions: [issue.read]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/MyIssueState'}}}}
  /v1/me/issues/state/{tab}:
    put:
      operationId: putMyIssueTabState
      x-permissions: [issue.read]
      parameters: [{name: tab, in: path, required: true, schema: {type: string, enum: [assigned, created, subscribed, activity, mentioned, reported]}}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/MyIssueTabStatePut'}}}}
      responses:
        '200': {description: saved, content: {application/json: {schema: {$ref: '#/components/schemas/MyIssueState'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: resetMyIssueTabState
      x-permissions: [issue.read]
      parameters: [{name: tab, in: path, required: true, schema: {type: string, enum: [assigned, created, subscribed, activity, mentioned, reported]}}]
      responses:
        '204': {description: reset}
  /v1/me/home:
    get:
      operationId: getHome
      x-permissions: [issue.read]
      responses:
        '200': {description: effective layout and target, content: {application/json: {schema: {$ref: '#/components/schemas/Home'}}}}
  /v1/me/home/data:
    get:
      operationId: getHomeData
      summary: Data of all visible widgets; one failing widget never fails the response
      x-permissions: [issue.read]
      x-rate-cost: 20
      parameters:
        - {name: widgets, in: query, schema: {type: string}, description: comma list of widget ids; default all visible}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/HomeData'}}}}
  /v1/me/home/layout:
    put:
      operationId: putHomeLayout
      x-permissions: [me.layout.edit]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [expected_version, layout], properties: {expected_version: {type: integer}, layout: {$ref: '#/components/schemas/HomeLayoutV1'}}}}}}
      responses:
        '200': {description: saved, content: {application/json: {schema: {$ref: '#/components/schemas/Home'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: resetHomeLayout
      x-permissions: [me.layout.edit]
      responses:
        '200': {description: reset to inherited default, content: {application/json: {schema: {$ref: '#/components/schemas/Home'}}}}
  /v1/me/home/default:
    put:
      operationId: putDefaultHome
      x-permissions: [me.layout.edit]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [expected_version, target], properties: {expected_version: {type: integer}, target: {$ref: '#/components/schemas/HomeTargetInput'}}}}}}
      responses:
        '200': {description: saved, content: {application/json: {schema: {$ref: '#/components/schemas/HomeTarget'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/me/navigation:
    get:
      operationId: getNavigation
      x-permissions: [me.permissions.read]
      x-rate-cost: 5
      parameters:
        - {name: If-None-Match, in: header, schema: {type: string}}
      responses:
        '200': {description: ok (ETag), content: {application/json: {schema: {$ref: '#/components/schemas/Navigation'}}}}
        '304': {description: unchanged}
  /v1/me/shell-layout:
    put:
      operationId: putShellLayout
      x-permissions: [me.layout.edit]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [expected_version, layout], properties: {expected_version: {type: integer}, layout: {$ref: '#/components/schemas/ShellLayoutV1'}}}}}}
      responses:
        '200': {description: saved, content: {application/json: {schema: {$ref: '#/components/schemas/ShellLayoutResult'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: resetShellLayout
      x-permissions: [me.layout.edit]
      responses:
        '200': {description: reset, content: {application/json: {schema: {$ref: '#/components/schemas/ShellLayoutResult'}}}}
  /v1/admin/shell-layout:
    get:
      operationId: getAdminShellLayout
      x-permissions: [workspace.settings.edit]
      parameters: [{name: role_id, in: query, schema: {type: string, format: uuid}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ShellLayoutV1'}}}}
    put:
      operationId: putAdminShellLayout
      x-permissions: [workspace.settings.edit]
      parameters: [{name: role_id, in: query, schema: {type: string, format: uuid}, description: omit for workspace default}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ShellLayoutV1'}}}}
      responses:
        '200': {description: saved, content: {application/json: {schema: {$ref: '#/components/schemas/ShellLayoutV1'}}}}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteAdminShellLayout
      x-permissions: [workspace.settings.edit]
      parameters: [{name: role_id, in: query, schema: {type: string, format: uuid}}]
      responses:
        '204': {description: removed}
  /v1/admin/home-layout:
    get:
      operationId: getAdminHomeLayout
      x-permissions: [workspace.settings.edit]
      parameters: [{name: role_id, in: query, schema: {type: string, format: uuid}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/HomeLayoutV1'}}}}
    put:
      operationId: putAdminHomeLayout
      x-permissions: [workspace.settings.edit]
      parameters: [{name: role_id, in: query, schema: {type: string, format: uuid}}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/HomeLayoutV1'}}}}
      responses:
        '200': {description: saved, content: {application/json: {schema: {$ref: '#/components/schemas/HomeLayoutV1'}}}}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteAdminHomeLayout
      x-permissions: [workspace.settings.edit]
      parameters: [{name: role_id, in: query, schema: {type: string, format: uuid}}]
      responses:
        '204': {description: removed}
  /v1/me/favorites:
    get:
      operationId: listFavorites
      x-permissions: [me.favorites.manage]
      responses:
        '200': {description: ordered, dangling and inaccessible targets omitted, content: {application/json: {schema: {$ref: '#/components/schemas/FavoritePage'}}}}
    post:
      operationId: addFavorite
      summary: Idempotent on (target_type, target_id)
      x-permissions: [me.favorites.manage]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteCreate'}}}}
      responses:
        '200': {description: already existed, content: {application/json: {schema: {$ref: '#/components/schemas/Favorite'}}}}
        '201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Favorite'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/me/favorites/{id}:
    delete:
      operationId: removeFavorite
      x-permissions: [me.favorites.manage]
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        '204': {description: removed (idempotent)}
  /v1/me/favorites/{id}/move:
    post:
      operationId: moveFavorite
      x-permissions: [me.favorites.manage]
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteMove'}}}}
      responses:
        '200': {description: moved, content: {application/json: {schema: {$ref: '#/components/schemas/Favorite'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/me/favorites/folders:
    post:
      operationId: createFavoriteFolder
      summary: Idempotent by (user, lower(name)); 200 when it exists. Batch 33 proposal
      x-permissions: [me.favorites.manage]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [name], properties: {name: {type: string, minLength: 1, maxLength: 60}}}}}}
      responses:
        '200': {description: already existed, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteFolder'}}}}
        '201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteFolder'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/me/favorites/folders/{id}:
    patch:
      operationId: renameFavoriteFolder
      x-permissions: [me.favorites.manage]
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [name], properties: {name: {type: string, minLength: 1, maxLength: 60}}}}}}
      responses:
        '200': {description: renamed, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteFolder'}}}}
        '409': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: removeFavoriteFolder
      summary: Items move to the root in the same transaction; they are not deleted
      x-permissions: [me.favorites.manage]
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        '204': {description: removed (idempotent)}
  /v1/me/favorites/folders/{id}/move:
    post:
      operationId: moveFavoriteFolder
      x-permissions: [me.favorites.manage]
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteMove'}}}}
      responses:
        '200': {description: moved, content: {application/json: {schema: {$ref: '#/components/schemas/FavoriteFolder'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/me/recents:
    get:
      operationId: listRecents
      x-permissions: [me.favorites.manage]
      parameters:
        - {name: types, in: query, schema: {type: string}, description: comma list of target types}
        - {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 100, default: 30}}
      responses:
        '200': {description: newest first, content: {application/json: {schema: {$ref: '#/components/schemas/RecentPage'}}}}
    post:
      operationId: touchRecents
      summary: Batched visits; server throttles to one write per 60 s per target
      x-permissions: [me.favorites.manage]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [visits], properties: {visits: {type: array, maxItems: 50, items: {$ref: '#/components/schemas/Visit'}}}}}}}
      responses:
        '204': {description: accepted}
components:
  parameters:
    issueId: {name: id, in: path, required: true, schema: {type: string}, description: uuid or identifier (DQ-123)}
    first: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    after: {name: after, in: query, schema: {type: string}}
    idempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 128}}
  responses:
    Problem: {description: problem+json, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal, triage_invalid_state, triage_disabled, triage_restricted]}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, required: [path, message, code], properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions:
          type: object
          properties:
            gate:
              type: object
              properties:
                rule_id: {type: string, format: uuid}
                message: {type: string}
                missing: {type: array, items: {type: object, properties: {field: {type: string}, reason: {type: string}}}}
            current: {description: current object on conflict}
            feature: {type: string}
    PageInfo:
      type: object
      required: [has_next_page, has_previous_page]
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    VersionOnly:
      type: object
      required: [expected_version]
      properties: {expected_version: {type: integer}}
    UserRef:
      type: object
      required: [id, name]
      properties: {id: {type: string, format: uuid}, name: {type: string}, avatar_url: {type: [string, 'null']}}
    TriageItem:
      type: object
      required: [issue, triage, source]
      properties:
        issue: {$ref: 'issues.yaml#/components/schemas/IssueSummary'}
        triage:
          type: object
          required: [state, entered_at, age_s]
          properties:
            state: {type: string, enum: [pending, snoozed, accepted, declined, duplicate]}
            entered_at: {type: string, format: date-time}
            snoozed_until: {type: [string, 'null'], format: date-time}
            triaged_at: {type: [string, 'null'], format: date-time}
            triaged_by: {oneOf: [{$ref: '#/components/schemas/UserRef'}, {type: 'null'}]}
            age_s: {type: integer}
            outcome: {type: [string, 'null'], enum: [accepted, declined, duplicate, null]}
        source:
          type: object
          required: [channel]
          properties:
            channel: {type: [string, 'null'], enum: [email, form, slack, api, web, import, null]}
            intake_source: {type: [object, 'null'], properties: {id: {type: string, format: uuid}, kind: {type: string}, name: {type: string}}}
        requester:
          type: [object, 'null']
          properties:
            user: {$ref: '#/components/schemas/UserRef'}
            is_stub: {type: boolean}
            customer: {type: [object, 'null'], properties: {id: {type: string, format: uuid}, name: {type: string}}}
        sla:
          type: [object, 'null']
          description: issue_sla row with metric=triage; null without entitlement sla or sla.read
          properties: {state: {type: string, enum: [running, paused, met, stopped]}, due_at: {type: [string, 'null'], format: date-time}, breached_at: {type: [string, 'null'], format: date-time}, risk: {type: string, enum: [ok, at_risk, breached]}}
        responsible: {type: array, items: {$ref: '#/components/schemas/UserRef'}}
        suggestions: {type: array, items: {type: object}, description: reserved for Phase 4 (ai.triage.suggest); always empty at launch}
    TriageItemPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/TriageItem'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    TriageCount:
      type: object
      required: [pending, snoozed, capped]
      properties: {pending: {type: integer}, snoozed: {type: integer}, capped: {type: boolean, description: true when a count reached 1000}}
    TriageConfig:
      type: object
      properties:
        enabled: {type: boolean}
        responsible: {type: array, items: {$ref: '#/components/schemas/UserRef'}}
        responsible_mode: {type: string, enum: [none, notify, assign_round_robin]}
        restrict_to_responsible: {type: boolean}
        can_act: {type: boolean}
        decline_requires_text: {type: boolean}
        notify_requester_default: {type: boolean}
        show_decline_reason: {type: boolean}
        snooze_max_days: {type: integer}
        accept_status_id: {type: [string, 'null'], format: uuid}
        decline_reasons: {type: array, items: {type: object, properties: {key: {type: string}, name: {type: string}, system_key: {type: [string, 'null']}}}}
        duplicate_behavior: {type: string, enum: [move_and_link, link_only, off]}
    AcceptRequest:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        team_id: {type: string, format: uuid, description: omit to keep current team}
        issue_type_id: {type: string, format: uuid}
        priority: {type: integer, minimum: 0, maximum: 4}
        assignee_ids: {type: array, maxItems: 20, items: {type: string, format: uuid}}
        primary_assignee_id: {type: string, format: uuid}
        project_id: {type: [string, 'null'], format: uuid}
        label_ids: {type: array, items: {type: string, format: uuid}}
        component_ids: {type: array, items: {type: string, format: uuid}}
        sla_policy_id: {type: [string, 'null'], format: uuid}
        status_id: {type: string, format: uuid, description: must be in category backlog or unstarted; default per rule RULE-7}
        fields: {type: object, additionalProperties: true, description: extra builtin/custom field values, used to satisfy gates on retry}
        note: {type: object, properties: {visibility: {type: string, enum: [internal, external]}, body: {type: object, description: rich text json ADR-007}}}
    DeclineRequest:
      type: object
      required: [expected_version, reason_key]
      properties:
        expected_version: {type: integer}
        reason_key: {type: string, description: resolutions.key with kind decline_reason}
        reason_text: {type: string, maxLength: 2000}
        notify_requester: {type: boolean}
        fields: {type: object, additionalProperties: true}
    DuplicateRequest:
      type: object
      required: [expected_version, original]
      properties:
        expected_version: {type: integer}
        original: {type: string, description: uuid or identifier}
        fields: {type: object, additionalProperties: true}
    SnoozeRequest:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        until: {type: string, format: date-time}
        preset: {type: string, enum: [tomorrow, next_week, next_month]}
      description: exactly one of until or preset
    TriageResult:
      type: object
      required: [success, issue, last_sync_id]
      properties:
        success: {type: boolean}
        issue: {$ref: 'issues.yaml#/components/schemas/Issue'}
        last_sync_id: {type: integer, format: int64}
        warnings: {type: array, items: {type: object, properties: {code: {type: string, enum: [notify_skipped_no_requester, notify_skipped_no_permission, responsible_unavailable, sla_policy_ignored]}, message: {type: string}}}}
    TriageBatchRequest:
      type: object
      required: [action, items]
      properties:
        action: {type: string, enum: [accept, decline, snooze, duplicate]}
        items: {type: array, minItems: 1, maxItems: 100, items: {type: object, required: [issue_id, expected_version], properties: {issue_id: {type: string, format: uuid}, expected_version: {type: integer}}}}
        accept: {$ref: '#/components/schemas/AcceptRequest'}
        decline: {$ref: '#/components/schemas/DeclineRequest'}
        snooze: {$ref: '#/components/schemas/SnoozeRequest'}
        duplicate: {$ref: '#/components/schemas/DuplicateRequest'}
      description: payload object matching action is applied to every item (its expected_version is ignored in favour of the item's)
    TriageBatchResponse:
      type: object
      required: [results, last_sync_id]
      properties:
        last_sync_id: {type: integer, format: int64}
        results: {type: array, items: {type: object, required: [issue_id, ok], properties: {issue_id: {type: string, format: uuid}, ok: {type: boolean}, error: {$ref: '#/components/schemas/Problem'}}}}
    MyIssuePage:
      type: object
      required: [nodes, page_info, tab]
      properties:
        tab: {type: string}
        nodes: {type: array, items: {allOf: [{$ref: 'issues.yaml#/components/schemas/IssueSummary'}, {type: object, properties: {my: {type: object, properties: {last_action_at: {type: [string, 'null'], format: date-time}, mentioned_at: {type: [string, 'null'], format: date-time}}}}}]}}
        page_info: {$ref: '#/components/schemas/PageInfo'}
        capped: {type: boolean, description: true for activity (500 cap)}
    MyIssueCounts:
      type: object
      required: [assigned, created, subscribed, activity, mentioned, reported]
      properties:
        assigned: {type: integer}
        created: {type: integer}
        subscribed: {type: integer}
        activity: {type: integer}
        mentioned: {type: integer}
        reported: {type: integer}
    MyIssueTabState:
      type: object
      properties:
        filter: {type: object, additionalProperties: true}
        display: {type: object, additionalProperties: true}
        show_closed: {type: boolean}
    MyIssueState:
      type: object
      required: [v, tabs, version]
      properties:
        v: {type: integer, const: 1}
        version: {type: integer}
        last_tab: {type: string}
        tabs: {type: object, additionalProperties: {$ref: '#/components/schemas/MyIssueTabState'}}
    MyIssueTabStatePut:
      type: object
      required: [expected_version, state]
      properties: {expected_version: {type: integer}, state: {$ref: '#/components/schemas/MyIssueTabState'}, set_last_tab: {type: boolean}}
    HomeLayoutV1:
      type: object
      required: [v, widgets]
      properties:
        v: {type: integer, const: 1}
        columns: {type: integer, enum: [1, 2], default: 2}
        widgets:
          type: array
          maxItems: 12
          items:
            type: object
            required: [id, type]
            properties:
              id: {type: string, description: equals type (one instance per type in v1)}
              type: {type: string, enum: [my_open_by_priority, due_soon, sla_at_risk, recently_updated, recent_items, review_requests, pinned_views, triage_queue]}
              span: {type: integer, enum: [1, 2], default: 1}
              hidden: {type: boolean, default: false}
              config: {type: object, additionalProperties: true}
        locked: {type: array, items: {type: string}, description: only meaningful in workspace/role defaults}
    HomeTargetInput:
      type: object
      required: [kind]
      properties: {kind: {type: string, enum: [inbox, my_issues, home, team, dashboard, saved_view]}, ref_id: {type: [string, 'null'], format: uuid}}
    HomeTarget:
      type: object
      required: [kind, source]
      properties:
        kind: {type: string, enum: [inbox, my_issues, home, team, dashboard, saved_view, my_tickets]}
        ref_id: {type: [string, 'null'], format: uuid}
        route: {type: string}
        source: {type: string, enum: [user, role, workspace, code, fallback]}
    Home:
      type: object
      required: [target, layout, version, inherited]
      properties:
        target: {$ref: '#/components/schemas/HomeTarget'}
        layout: {$ref: '#/components/schemas/HomeLayoutV1'}
        version: {type: integer}
        inherited: {type: boolean, description: true when the user has no own layout}
    HomeData:
      type: object
      required: [widgets]
      properties:
        widgets:
          type: object
          additionalProperties:
            type: object
            required: [status]
            properties:
              status: {type: string, enum: [ok, error, forbidden, unavailable, timeout]}
              as_of: {type: string, format: date-time}
              data: {type: object, additionalProperties: true}
              error_code: {type: string}
    ShellLayoutV1:
      type: object
      required: [v]
      description: schema of data-model/03 3.34 shell_layout (v1)
      properties:
        v: {type: integer, const: 1}
        sidebar:
          type: object
          properties:
            collapsed: {type: boolean}
            width: {type: integer, minimum: 200, maximum: 400}
            sections: {type: array, maxItems: 8, items: {type: object, required: [id], properties: {id: {type: string, enum: [personal, favorites, teams, workspace]}, hidden: {type: boolean}, collapsed: {type: boolean}, order: {type: array, items: {type: string}}, items: {type: object, additionalProperties: true}, hidden_items: {type: array, items: {type: string}}}}}
            pinned: {type: array, maxItems: 50, items: {type: object, required: [type, id], properties: {type: {type: string, enum: [issue, saved_view_pin]}, id: {type: string}}}}
        locked: {type: array, items: {type: string}}
    ShellLayoutResult:
      type: object
      required: [layout, version, ignored_locked]
      properties: {layout: {$ref: '#/components/schemas/ShellLayoutV1'}, version: {type: integer}, ignored_locked: {type: array, items: {type: string}}}
    NavItem:
      type: object
      required: [id, kind, label, route]
      properties:
        id: {type: string}
        kind: {type: string, enum: [inbox, my_issues, home, team_issues, team_triage, team_cycles, team_projects, team_views, workspace_projects, workspace_views, customers, dashboards, roadmap, favorite, pinned_view, settings, help]}
        label: {type: string}
        icon: {type: [string, 'null']}
        route: {type: string}
        badge: {type: [integer, 'null']}
        badge_capped: {type: boolean}
        locked: {type: boolean}
        hidden: {type: boolean}
        target: {type: [object, 'null'], properties: {type: {type: string}, id: {type: string, format: uuid}}}
    NavTeam:
      type: object
      required: [id, key, name, items]
      properties: {id: {type: string, format: uuid}, key: {type: string}, name: {type: string}, collapsed: {type: boolean}, items: {type: array, items: {$ref: '#/components/schemas/NavItem'}}}
    NavSection:
      type: object
      required: [id, hidden, collapsed]
      properties: {id: {type: string, enum: [personal, favorites, teams, workspace]}, hidden: {type: boolean}, collapsed: {type: boolean}, locked: {type: boolean}, items: {type: array, items: {$ref: '#/components/schemas/NavItem'}}, teams: {type: array, items: {$ref: '#/components/schemas/NavTeam'}}}
    Navigation:
      type: object
      required: [layout_version, sections, bottom, home_target, last_sync_id]
      properties:
        layout_version: {type: integer}
        last_sync_id: {type: integer, format: int64}
        home_target: {$ref: '#/components/schemas/HomeTarget'}
        sidebar: {type: object, properties: {collapsed: {type: boolean}, width: {type: integer}}}
        sections: {type: array, items: {$ref: '#/components/schemas/NavSection'}}
        bottom: {type: array, items: {$ref: '#/components/schemas/NavItem'}}
        customer_layout: {type: boolean}
    FavoriteCreate:
      type: object
      required: [target_type, target_id]
      properties:
        target_type: {type: string, enum: [issue, project, view, dashboard, document, cycle, team, kb_article, customer, roadmap]}
        target_id: {type: string, format: uuid}
        folder_id: {type: [string, 'null'], format: uuid, description: 'batch 33: put the new favorite into a folder (null = root)'}
    FavoriteFolder:
      type: object
      required: [id, name, sort_key]
      properties:
        id: {type: string, format: uuid}
        name: {type: string}
        sort_key: {type: string}
        items: {type: array, items: {$ref: '#/components/schemas/Favorite'}}
    Favorite:
      type: object
      required: [id, target_type, target_id, sort_key]
      properties:
        id: {type: string, format: uuid}
        target_type: {type: string}
        target_id: {type: string, format: uuid}
        sort_key: {type: string}
        folder_id: {type: [string, 'null'], format: uuid}
        title: {type: string}
        icon: {type: [string, 'null']}
        route: {type: string}
        created_at: {type: string, format: date-time}
    FavoriteMove:
      type: object
      properties: {after_id: {type: [string, 'null'], format: uuid}, before_id: {type: [string, 'null'], format: uuid}, folder_id: {type: [string, 'null'], format: uuid, description: 'batch 33: destination folder (null = root); after_id and before_id are relative to the destination list'}}
      description: at least one of after_id, before_id or folder_id; all null moves nothing and returns 422
    FavoritePage:
      type: object
      required: [nodes]
      properties: {nodes: {type: array, description: 'display order; each node is a Favorite (root item) or a FavoriteFolder with nested items (batch 33)', items: {oneOf: [{$ref: '#/components/schemas/Favorite'}, {$ref: '#/components/schemas/FavoriteFolder'}]}}}
    Visit:
      type: object
      required: [target_type, target_id, visited_at]
      properties: {target_type: {type: string}, target_id: {type: string, format: uuid}, visited_at: {type: string, format: date-time}}
    Recent:
      type: object
      required: [target_type, target_id, visited_at, title, route]
      properties: {target_type: {type: string}, target_id: {type: string, format: uuid}, visited_at: {type: string, format: date-time}, visit_count: {type: integer}, title: {type: string}, subtitle: {type: [string, 'null']}, route: {type: string}}
    RecentPage:
      type: object
      required: [nodes]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Recent'}}}
```

## 5. Events, notifications, webhooks, realtime

### 5.1 Emitted (catalogue names only; payloads per catalogue unless a delta is listed)
| Event | When (F09 code path) | Delta |
|---|---|---|
| `issue.triage_accepted` | `Service.Accept` | none (`accepted_to {team_id, issue_type_id, priority, assignee_ids, project_id, label_ids, component_ids, sla_policy_id}, note_comment_id?`) |
| `issue.triage_declined` | `Service.Decline` | none; `reason_code` = `resolutions.key`; `comment_id` set when requester notified |
| `issue.duplicate_marked` | `Service.Duplicate` (02 emits through `MarkDuplicate`) | none |
| `issue.triage_snoozed` | `Service.Snooze` | none |
| `issue.triage_unsnoozed` | manual unsnooze and job `issues.unsnooze_triage` | none (`snoozed_at`) |
| `issue.triage_entered` | **02 emits**; F09 emits it only for `reopen` (reason `reopened`) | none |
| `issue.status_changed` (`via=triage`), `issue.priority_changed`, `issue.assignee_added|removed`, `issue.type_changed`, `issue.project_changed`, `issue.label_added`, `issue.component_added`, `issue.customer_changed`, `issue.moved`, `issue.resolution_changed` | produced by 02 `Update`/`MoveTeam` under one `change_group_id` | `via=triage` in `status_changed`; `source=triage` in `assignee_added` |
| `comment.created` | decline notification (external), accept note | none |
| `email_message.queued` | produced by 05/06 from the external comment/`ticket_status` notification | none |
| `favorite.added`, `favorite.removed`, `favorite.reordered` | favorites API | `target_type` enum extension already in `catalogs/addenda/04-events.md`; batch 33: `favorite.added` and `favorite.reordered` gain `folder_id` (`catalogs/addenda/M01-events.md`) |
| `favorite_folder.created`, `favorite_folder.updated`, `favorite_folder.deleted` | folders API (batch 33, proposal) | new, bookkeeping events (outbox and user-channel realtime, no webhook, no rule); payload `folder {id, name}`, `items_moved` on delete |
| `user_prefs.updated` | shell layout, default home, home layout, my issue state | `keys` may contain `shell_layout`, `default_home`, `home_layout`, `my_issues_state` |
| `setting.updated` | admin default layouts and triage settings | key names of 3.6 / `shell.layout` |

### 5.2 Consumed
| Event | By | Effect |
|---|---|---|
| `issue.triage_entered` | F09 rule dispatcher (trigger `issue_triage_entered`), notifier | rules run after commit (R11); notifier sends `system_notice` to the responsible users (02 addendum) |
| `issue_sla.at_risk`, `issue_sla.breached` (kind `triage`) | 06 notifications | `sla_warning`/`sla_breached` triggers; notify responsible users and team triage assignees (existing 05 behaviour; F09 only renders) |
| `status.deleted`, `team.archived`, `member.removed`, `project.deleted`, `view.deleted`, `dashboard.deleted`, `document.deleted`, `cycle.deleted` | favorites cleanup consumer (04 requires it; implemented here for `favorites` rows) | delete favorite rows; set `user_prefs.default_home*` to null when the target is deleted (dashboard/saved_view/team) |
| `role.deleted` | delete setting rows `shell.layout`/`home.layout`/`home.default_target` scoped to that role (03 cascades `settings` by scope; F09 verifies) | |
| `issue.*`, `favorite.*`, `user_prefs.updated`, `setting.updated` | realtime fan-out (catalogue 6): client invalidates | no new channels |

### 5.3 Notifications
No new notification types. Decline uses the existing `ticket_status` (customer, group `issue:{id}`) driven by `issue.triage_declined` and the external comment; entering triage uses `system_notice` (02 addendum). Triage SLA warnings reuse 05 types.

### 5.4 Rule hook (auto triage)
- **Trigger** `issue_triage_entered` (event `issue.triage_entered`; filters: team, source/channel, issue type). Registered in `catalogs/addenda/F09-events.md` section 2. Requires entitlement `triage_rules` (Plus). Runs after commit; the issue must still have `triage_state='pending'` when an action executes (else the action is a no-op and the run step is `skipped`, reason `not_pending`).
- **Actions available to those rules**: existing `issue.set_fields` (priority, assignee, labels, component, project, issue type, team via `team_id`), `issue.comment.add`, `notify`, plus new **`triage.accept`** with params `{team_id?, issue_type_id?, priority?, assignee_ids?, project_id?, label_ids?, component_ids?, sla_policy_id?, status_id?, note?}` (same validation as `AcceptRequest`, actor type `rule`, `triaged_by_id` null, event `origin_tag` and `chain_id` per R6, chain depth limit applies). `triage.decline` is deliberately **not** offered in v1 (customer-facing, irreversible by trust; D-F09-6).
- Gates apply to `triage.accept` (rule action as actor): a gate failure marks the step `failed` with `gate_failed`; the issue stays pending.
- Keyword/component/customer routing in the spec = rule conditions (`title contains`, `component`, `customer`), no separate engine.

## 6. Permissions and visibility
| Atom | Used for | Source |
|---|---|---|
| `triage.queue.read` | see queue, counts, config (scopes workspace,team; internal; plan `core`; grants all internal roles incl. viewer) | **new**, `catalogs/addenda/F09-permissions.md` |
| `issue.triage` | accept, decline, duplicate, snooze, unsnooze, reopen; scope team | catalogue |
| `issue.relation.manage` | duplicate | catalogue |
| `issue.move_team`, `field.<key>.edit`, `comment.create.internal`, `comment.create.external` | accept/decline side effects | catalogue |
| `issue.read` | My issues, issue payloads | catalogue |
| `me.favorites.manage` | favorites, recents (baseline) | catalogue |
| `me.layout.edit` | own sidebar layout, own home layout, default home | catalogue (internal only) |
| `me.permissions.read` | navigation | catalogue |
| `workspace.settings.edit` | admin default shell/home layouts and locks | catalogue |
| `team.settings.triage.edit` | team triage settings; also bypasses `triage.restrict_to_responsible` | catalogue |
| `ai.triage.suggest` | suggestions slot (Phase 4) | catalogue |

Visibility rules:
- Every issue-returning query goes through `issuelist.Engine` or the triage repo which appends the non-removable predicate (01 4.4 permission + S1 security level + ADR-008 customer visibility). A restricted issue in triage is invisible to non-members of its level (so counts can differ per viewer; the badge is the viewer's own count, never a team total; no hidden count in triage because it is an action queue, not a report).
- Customers and guests: no triage, no Home, no Mentioned/Activity/Subscribed tabs (My issues returns only `created`,`reported`; the customer layout uses "My tickets" from 05). Requesters see declined/duplicate tickets with the external reason (RULE-14).
- `triage.restrict_to_responsible=true`: acting needs membership in `triage.responsible_user_ids` or `team.settings.triage.edit`; queue stays readable.
- Mentions of an internal comment never appear in a customer viewer's lists (customers have no Mentioned tab; `mentions.visibility='external'` filter applied defensively).
- Audit level: `log` for admin default layouts and triage settings; triage decisions are in `issue_events` (history), no audit_log row; favorites/recents none.

## 7. Business rules and edge cases
| ID | Rule (testable) | Error / i18n key |
|---|---|---|
| RULE-1 | A queue exists only if `triage.enabled=true` for the team (setting 03). All triage endpoints on a team with it off return 409 `triage_disabled`. | `triage.error.disabled` |
| RULE-2 | Queue = `triage_state='pending'`, oldest `triage_entered_at` first, tie-break `id`. Snoozed items leave the pending list and badge and appear in the Snoozed tab. | |
| RULE-3 | Mutations require `expected_version` equal to `issues.version`; mismatch 409 `conflict` with current issue; a second accept on an already accepted issue (no idempotency key) returns 409 `triage_invalid_state` with current issue. Same `Idempotency-Key` returns the first response. | `triage.error.invalid_state` |
| RULE-4 | Accept/decline/duplicate/snooze allowed only from `pending` or `snoozed` (snooze only from `pending`; unsnooze only from `snoozed`; reopen only from `accepted`,`declined`,`duplicate`). | `triage.error.invalid_state` |
| RULE-5 | Accept sets `triage_state='accepted'`, `triaged_at=now()`, `triaged_by_id=actor` (null for rule actors), status to a non-`triage` category, stops the triage SLA timer (05 consumer). | |
| RULE-6 | Accept to another team calls `MoveTeam` first (new key, workflow remap), then applies the remaining fields against the target team; the actor needs `issue.move_team` and `issue.triage` on the source team; custom fields not defined for the target are dropped with a warning in `TriageResult.warnings`. | `triage.error.move_forbidden` |
| RULE-7 | Accept target status: `status_id` in request (must be category `backlog` or `unstarted` of the target workflow) else setting `triage.accept_status_id` else lowest-position `backlog` status else lowest-position `unstarted` status. No such status: 422 `status_not_allowed`. | `triage.error.no_target_status` |
| RULE-8 | Gates run in the same transaction as the status change (R11). Failure: 422 `gate_failed`, nothing persisted (transaction rolled back, including the move); the client re-sends the same accept with the missing values in `fields`. | `triage.error.gate_failed` |
| RULE-9 | `sla_policy_id` on accept calls `sla.AttachPolicy`; ignored with warning `sla_policy_ignored` when the workspace has no `sla` entitlement or the actor lacks `sla.read`; no new atom. | |
| RULE-10 | Decline requires `reason_key` of a non-archived `resolutions` row with `kind='decline_reason'` (else 422 `decline_reason_required`); `reason_text` required when setting `triage.decline_requires_text`. Status moves to the lowest-position `canceled`-category status that is not `is_duplicate_target`; `resolution_id` = the reason row; `triage_state='declined'`. | `triage.error.reason_required` |
| RULE-11 | `notify_requester=true` creates one **external** comment authored by the actor (template `triage.declined`, rendered in the requester's `ui_language`, else workspace default; text includes the reason name and `reason_text` only when setting `triage.show_decline_reason`) in the same transaction, plus `comment_id` in the event payload; email goes out through 06/05 `ticket_status` delivery. Without a deliverable requester (no `reporter_id`, requester is the actor, or reporter is a non-contactable `placeholder`) the decline succeeds with warning `notify_skipped_no_requester`; without `comment.create.external` the whole request is 403. Default of the flag = setting `triage.notify_requester_default` AND issue has an external requester. | `triage.decline.message` (template) |
| RULE-12 | Duplicate: original must be visible to the actor, in the same workspace, not the issue itself (`duplicate_self`), not itself a duplicate of this issue (cycle, `duplicate_target_invalid`), not in `deleted_at`. `MarkDuplicate` applies team `workflow.duplicate_behavior`. **Inside triage the issue always leaves the queue**: status moves to the workflow's `is_duplicate_target` status even for `link_only`/`off` (relation and subscriber merge follow the setting); `triage_state='duplicate'`. | `triage.error.duplicate_invalid` |
| RULE-13 | Snooze: exactly one of `until` / `preset` (`tomorrow` = next 09:00 in the actor's timezone, `next_week` = next Monday 09:00, `next_month` = first day of next month 09:00). Must be > now + 1 min and <= now + `triage.snooze_max_days`. State `snoozed`, `triage_snoozed_until` set. `triage_entered_at` unchanged, so an unsnoozed item returns to its original place in the queue. Snoozing does not pause the triage SLA unless an admin created a `sla_pause_rules` filter on `triage_state='snoozed'` (D-F09-2). | `triage.error.snooze_range` |
| RULE-14 | Declined and duplicate issues remain visible to the requester with the configured external reason; the issue keeps its customer visibility. (Visibility logic is 02/05; F09 asserts it in e2e.) | |
| RULE-15 | Reopen from accepted/declined/duplicate: sets status back to the workflow status with category `triage` flagged `is_default`, else lowest-position `triage` status, clears `triaged_*`, `triage_state='pending'`, `resolution_id` null (only when the resolution was the decline reason or duplicate), emits `issue.triage_entered` reason `reopened` (SLA restarts the triage timer with a new epoch). Never sends a requester notification. | `triage.error.no_triage_status` |
| RULE-16 | Responsible users: `Hook.Entered` with mode `notify` does nothing but let the notifier target them; with `assign_round_robin` it assigns exactly one responsible user chosen by fewest `pending` triage assignments (ties: oldest last assignment, then user id), only when the issue has no assignee; the assignment is an `issue.assignee_added` with `source=triage`. Round robin ignores suspended/deactivated members and users without `issue.triage`. | `triage.error.responsible_invalid` |
| RULE-17 | Batch: max 100 items, each item its own transaction and events; partial failure allowed; results keep request order; the same `Idempotency-Key` replays the full response; total cost `5*n`. | |
| RULE-18 | Count badge = `min(count, 1000)` of the viewer's visible pending issues; UI shows `999+` when `capped` or count > 999. | |
| RULE-19 | A team move or deletion of the status while in triage: `issue.triage_entered` reason `moved` re-enters the queue of the new team (02); deleting the issue (soft) removes it from all queues (`deleted_at` filter). | |
| RULE-20 | My issues are always the viewer's own; `me` is never client-supplied. Customers get only tabs `created` and `reported`. | `my.error.tab_forbidden` |
| RULE-21 | Activity = issues where the viewer is the actor (`actor_type='user'`) of any `issue_events` row in the last 90 days, newest own action first, cap 500, `capped=true` when more exist. Events by rules/system on the viewer's behalf are excluded. | |
| RULE-22 | Mentioned = issues with a `mentions` row for the viewer (any of issue description/AC/notes/comments), ordered by the latest mention; one row per issue. | |
| RULE-23 | Tab counts = open (non-closed) issues visible to the viewer, capped at 999, cached 30 s per user and invalidated by realtime events on the user channel. | |
| RULE-24 | Favorites: unique per `(user, target_type, target_id)`; adding an existing favorite returns 200; max 200 per user (422 `limit_reached`); adding requires read access to the target; targets later becoming unreadable are hidden from the list (not deleted) and reappear when access returns; deleted targets are removed by the cleanup consumer. `folder` is always null in v1. | `favorites.error.limit` |
| RULE-24a | (batch 33, proposal) Folders: one level (a folder cannot hold a folder); a favorite is in the root or in exactly one folder; max 50 folders and 200 favorites per user (422 `limit_reached`); folder names 1..60 chars, unique per user case-insensitively (409 `conflict` code `folder_name_taken` on rename, create is idempotent); removing a folder moves its items to the root in the same transaction (never deletes favorites); moving a favorite into a folder recomputes its `sort_key` inside that folder's list; `GET /v1/me/favorites` returns nodes in display order (folders and root items share one `sort_key` space); a favorite whose target became unreadable is hidden inside its folder too; empty folders stay. | `favorites.error.folder_name_taken` |
| RULE-25 | Favorite order = `sort_key` collate "C"; `move` computes `fracindex.Between(prev.sort_key, next.sort_key)` inside a `SELECT ... FOR UPDATE` of the two neighbours; concurrent moves converge (last writer wins, order always total because of the `(sort_key, id)` tie-break). | |
| RULE-26 | Recents: client batches visits (every 10 s and on unload); server upserts at most once per 60 s per target (04 10.2 SQL); only targets readable by the viewer are stored; list returns the newest 30 (max 100) readable targets; retention 100 rows / 90 days via job `me.prune_recents`. | |
| RULE-27 | Shell layout resolution order: code default tree -> workspace `shell.layout` -> role `shell.layout` (first role of `authz.RolesOf` that has one) -> user `user_prefs.shell_layout`. Ids in `locked` (from workspace or role level) cannot be hidden, moved out of their section or reordered by the user: user changes to them are discarded and returned in `ignored_locked`. Unknown/inaccessible ids are ignored. | `shell.error.locked` |
| RULE-28 | Layout never grants access: `GET /v1/me/navigation` computes items from permissions/entitlements first, then applies the layout; the layout endpoints never read target permissions. | |
| RULE-29 | Size limits: `shell_layout` 16 KB, `home_layout` 8 KB, `my_issues_state` 16 KB, max 12 home widgets, max 50 pinned; 422 `layout_too_large`. Concurrency by `user_prefs.version`; mismatch 409. | `prefs.error.too_large` |
| RULE-30 | Default home resolution: `user_prefs.default_home` (validated: target exists and readable) -> role `home.default_target` -> workspace `home.default_target` -> `my_issues` (`my_tickets` for customers). A stale target falls through to the next level and the response has `source=fallback` the first time. Admin locks on `home.default_target` make the user value ignored (`source=role|workspace`). | |
| RULE-31 | Home widgets are computed with the viewer's own permissions and security level; one widget failing or exceeding its timeout (2 s, 3 s for `review_requests`) returns `status=error|timeout` and never fails the page; `review_requests` returns `unavailable` without `integrations_git`; `sla_at_risk` returns `forbidden` without `sla.read` or `unavailable` without `sla`. | `home.widget.error` |
| RULE-32 | Tenant isolation: every query includes `workspace_id` (RLS also on); `user_prefs` row is the viewer's; admin endpoints never expose other users' prefs (only role/workspace defaults). | |
| RULE-33 | Import/sync origin: triage columns of imported issues are whatever the importer set (02); F09 never changes origin fields; imported issues in `triage` category appear in the queue when `triage_state='pending'`. | |
| RULE-34 | Gate prompt retry is atomic (12-api s6): the client re-sends the whole decision; no half-applied accept exists. | |

## 8. Backend design

### 8.1 Package layout (one handler per file, <= ~80 lines)
```
internal/triage/
  routes.go                  # mounts routes, authz middleware, entitlement check
  handler_queue.go           # GET /teams/{team}/triage
  handler_count.go
  handler_config.go
  handler_accept.go          # POST .../accept
  handler_decline.go
  handler_duplicate.go
  handler_snooze.go          # snooze + unsnooze
  handler_reopen.go
  handler_batch.go
  service.go                 # Service interface impl wiring
  accept.go                  # Accept algorithm
  decline.go                 # Decline algorithm + notify
  duplicate.go
  snooze.go                  # presets, range check
  reopen.go
  queue_repo.go              # SQL (8.3)
  count_repo.go
  config.go                  # effective settings reader
  status_pick.go             # RULE-7, RULE-10, RULE-15 status selection
  responsible.go             # round robin (RULE-16)
  hook.go                    # Hook.Entered
  rule_trigger.go            # trigger def issue_triage_entered
  rule_action.go             # action triage.accept
  job_unsnooze.go            # issues.unsnooze_triage
  decline_template.go        # i18n template render
  errors.go
internal/myissues/
  routes.go  handler_list.go  handler_counts.go  handler_state.go
  sources.go                 # tab -> ExtraPredicate
  source_activity.go  source_mentioned.go  source_subscribed.go  source_assigned.go
  counts_repo.go  state_repo.go  customer_tabs.go
internal/home/
  routes.go  handler_home.go  handler_data.go  handler_layout.go  handler_default.go  handler_admin.go
  target.go                  # HomeResolver
  layout.go                  # home_layout_v1 validate/merge
  widgets/registry.go  widgets/my_open_by_priority.go  due_soon.go  sla_at_risk.go
  widgets/recently_updated.go  recent_items.go  review_requests.go  pinned_views.go  triage_queue.go
internal/navigation/
  routes.go  handler_navigation.go  handler_shell_layout.go  handler_admin_shell.go
  build.go                   # item registry + permission filtering
  layout_merge.go            # RULE-27
  layout_validate.go  counts.go  etag.go
  handler_favorites.go  handler_favorite_move.go  handler_recents.go
  favorites_repo.go  recents_repo.go  favorites_resolve.go  consumer_cleanup.go
  job_prune_recents.go
db/migrations/triage/  db/migrations/navigation/   # only the indexes/seeds of 3.3 that this feature owns
```

### 8.2 Accept algorithm
```
func (s *svc) Accept(ctx, in) (AcceptResult, error):
  tx := beginTx(ctx)                              // SET LOCAL app.* GUCs (R22)
  iss := repo.LockIssue(tx, in.IssueID)           // SELECT ... FOR UPDATE, visibility predicate
  require(authz.Can(ctx,"issue.triage",team(iss.TeamID)))
  cfg := cfgRepo.Effective(tx, iss.TeamID); if !cfg.Enabled -> triage_disabled
  if cfg.RestrictToResponsible && !(isResponsible || can("team.settings.triage.edit")) -> triage_restricted
  if iss.TriageState not in (pending,snoozed) -> triage_invalid_state(current=iss)
  if iss.Version != in.ExpectedVersion -> conflict(current=iss)
  cg := newChangeGroupID()
  if in.TeamID != nil && *in.TeamID != iss.TeamID:
      require can("issue.move_team"); iss = issues.Service.MoveTx(tx, actor, iss.ID.String(), MoveInput{TeamID: *in.TeamID}, WriteOptions{Source: "triage"})
  statusID := pickAcceptStatus(tx, iss, in.StatusID, cfg)             // RULE-7
  patch := buildPatch(in)                                                 // only provided fields; field atoms checked by issues.Update
  patch.StatusID = statusID
  iss, err = issues.Service.PatchTx(tx, actor, iss.ID.String(), patch, WriteOptions{Source:"triage"})  // F04-U31 tx variant; gate failure -> 422 gate_failed (F06 shape), rollback
  if in.SLAPolicyID != nil: sla.AttachPolicy(tx, iss.ID, *in.SLAPolicyID) (warning on entitlement/permission skip)
  repo.SetTriage(tx, iss.ID, {State:"accepted", TriagedAt:now, TriagedByID:actor})
  if in.Note != nil: comments.Create(tx, {IssueID, Visibility, Body, Source:"web"})
  outbox.Write(tx, "issue.triage_accepted", payload)                       // same cg; rollup issue.updated built by 02
  commit; return result(issue, last_sync_id)
```
Decline: lock/validate as above; resolve reason (`resolutions` by `(workspace_id,'decline_reason',key)`), `status_pick.Decline`; `issues.Update` with `StatusID`, `ResolutionID`, `Via:"triage"`; `SetTriage(declined)`; if notify: render template `triage.declined` (ICU, keys in 9.9) and `comments.Create(Visibility:"external")`; outbox `issue.triage_declined{reason_code, reason_text, notify_requester, comment_id}`. Duplicate: validate (RULE-12), `issues.MarkDuplicate`, `SetTriage(duplicate)`. Snooze/unsnooze/reopen: small updates via `SetTriage` + status for reopen.

Transaction boundaries: one transaction per operation; all event rows in the same transaction through `outbox` (events D-evt-2 `sync_id` allocation inside). Rules run after commit.

### 8.3 Hot SQL and indexes
```sql
-- Queue (index ix_issues_team_triage_queue, 02 #12): :cursor = (triage_entered_at, id) of last row
SELECT i.id, i.identifier, i.title, i.priority, i.channel, i.intake_source_id, i.reporter_id, i.customer_id,
       i.triage_entered_at, i.version, i.sla_state, i.sla_next_due_at
FROM issues i
WHERE i.workspace_id = $1 AND i.team_id = $2 AND i.deleted_at IS NULL AND i.triage_state = 'pending'
  AND ($3::timestamptz IS NULL OR (i.triage_entered_at, i.id) > ($3, $4))
  AND /*visibility*/ $VIS
ORDER BY i.triage_entered_at, i.id LIMIT $5;
-- then one batched lookup each: users (reporter), customers, intake_sources, issue_sla (metric='triage') by issue_id = ANY($ids)

-- Count with cap (no count(*) over unbounded set)
SELECT count(*) FROM (SELECT 1 FROM issues i WHERE i.workspace_id=$1 AND i.team_id=$2 AND i.deleted_at IS NULL
   AND i.triage_state='pending' AND $VIS LIMIT 1000) s;

-- Unsnooze job (index ix_issues_triage_snooze, role draqen_system, cross-workspace, FOR UPDATE SKIP LOCKED)
WITH due AS (SELECT id FROM issues WHERE triage_state='snoozed' AND triage_snoozed_until <= now()
             ORDER BY triage_snoozed_until LIMIT 500 FOR UPDATE SKIP LOCKED)
UPDATE issues i SET triage_state='pending', triage_snoozed_until=NULL FROM due WHERE i.id=due.id
RETURNING i.id, i.workspace_id, i.team_id;   -- then per row: outbox issue.triage_unsnoozed

-- My issues: Activity source (candidates computed once per page request, 500 cap)
WITH my_recent_actions AS (
  SELECT issue_id, max(created_at) AS last_action_at
  FROM issue_events
  WHERE workspace_id=$1 AND actor_type='user' AND actor_id=$2 AND created_at > now() - interval '90 days'
  GROUP BY issue_id ORDER BY max(created_at) DESC, issue_id DESC LIMIT 500)
SELECT i.*, m.last_action_at FROM my_recent_actions m JOIN issues i ON i.id=m.issue_id
WHERE i.deleted_at IS NULL AND i.archived_at IS NULL AND $VIS AND $FILTER
ORDER BY m.last_action_at DESC, i.id DESC;     -- paginated in memory by (last_action_at,id): <= 500 rows

-- Mentioned (index mentions (workspace_id,user_id,created_at DESC) WHERE issue_id IS NOT NULL)
SELECT i.*, mm.mentioned_at FROM (
  SELECT issue_id, max(created_at) AS mentioned_at FROM mentions
  WHERE workspace_id=$1 AND user_id=$2 AND issue_id IS NOT NULL AND visibility IN ('internal','external')
  GROUP BY issue_id) mm JOIN issues i ON i.id=mm.issue_id
WHERE $VIS AND $FILTER AND (mm.mentioned_at, i.id) < ($cur_t, $cur_id) ORDER BY mm.mentioned_at DESC, i.id DESC LIMIT $n;
-- counts for Mentioned bound the inner select to the newest 2000 mentions (LIMIT in a sub-select on the index)

-- Assigned (default order updated_at; engine adds the keyset and visibility)
EXTRA: EXISTS (SELECT 1 FROM issue_assignees a WHERE a.workspace_id=i.workspace_id AND a.issue_id=i.id AND a.user_id=$me)
```
Subscribed at very large subscription sets (> 20k) is the only query not bounded by an index on the sort key; mitigated by default filter `show_closed=false` and 14-day closed window when `show_closed=true` unless a filter narrows (D-F09-4). Tab counts use `LIMIT 1000` inner queries on the same sources.

Home widget SQL (all `$VIS`-restricted, single round trip each, <= 100 rows):
- `my_open_by_priority`: `SELECT i.priority, count(*) FROM issue_assignees a JOIN issues i ON i.id=a.issue_id WHERE a.workspace_id=$1 AND a.user_id=$2 AND i.completed_at IS NULL AND i.canceled_at IS NULL AND i.deleted_at IS NULL AND i.archived_at IS NULL AND $VIS GROUP BY i.priority`.
- `due_soon`: same join + `i.due_date <= current_date + $days` (default 7, config 1..30) `ORDER BY i.due_date, i.id LIMIT $limit` (overdue first). Support `ix_issues_ws_due_open`.
- `sla_at_risk`: `i.sla_state IN ('at_risk','breached')` + assigned to me, `ORDER BY i.sla_next_due_at NULLS LAST LIMIT n`, support `ix_issues_ws_sla`.
- `recently_updated`: assigned or subscribed (UNION of two index-driven id lists, top 50 each by `updated_at`) joined, `ORDER BY updated_at DESC LIMIT n`.
- `recent_items`: `recent_items` newest 10 readable.
- `review_requests`: `git_links g JOIN issues i ON i.id=g.issue_id` where `g.kind='pr' AND g.state IN ('open','draft') AND g.review_state IN ('review_requested','changes_requested') AND (g.author_user_id=$me OR EXISTS assigned to me)`, `ORDER BY g.opened_at DESC LIMIT n`.
- `pinned_views`: `saved_view_pins` (sidebar, mine + defaults) and favorites of type `view`, titles only plus open-issue counts computed lazily (`first=1&count=true` per view, max 5 views, 1 s budget).
- `triage_queue`: per team the viewer can triage: capped count + 3 oldest.
All widget handlers implement `type Widget interface { Type() string; Needs() []string /*atoms*/; Entitlement() string; Timeout() time.Duration; Fetch(ctx, v Viewer, cfg json.RawMessage) (any, error) }`; `handler_data.go` runs them with `errgroup` in parallel, per-widget `context.WithTimeout`, recover from panics.

### 8.4 Navigation build
```
func Build(ctx, v) Navigation:
  perms := authz.Snapshot(ctx)                       // me.permissions.read data, 1 query cached per request
  base := registry.Items(v.MemberType)                // personal: inbox, my_issues, home; workspace items; bottom
  teams := teamsRepo.ListMine(v)                       // team_members + public teams, with settings triage.enabled, cycles.enabled
  for t in teams: children := filter(["issues","triage"?,"cycles"?,"projects","views"], perms, t.settings)
  counts := {inbox: inbox_counters.unread, triage[t]: capped count only for teams where can triage.queue.read}  // one grouped query
  fav := favoritesRepo.Resolved(v)                     // batched title/route lookup per target_type, drops unreadable
  pins := saved_view_pins (sidebar) readable
  eff := layoutService.Resolve(v)                      // layout_merge.go
  nav := apply(eff, base, teams, fav, pins)            // order, hidden, collapsed, locked
  etag := hash(layout_version, perms.version, counts, fav.max(updated), last_sync_id)
```
`layout_merge.Merge(base, workspace, role, user ShellLayoutV1, locked map[string]bool) EffectiveLayout`: start from base order; apply each level in turn: `order`, `hidden`, `hidden_items`, `collapsed`; for ids in `locked` at workspace/role level, force `hidden=false` and keep the level's position (user cannot override). Pure function, table-driven tests.

### 8.5 Jobs and schedulers
| Kind | Cadence | Owner | Work |
|---|---|---|---|
| `issues.unsnooze_triage` | 1 min (`tick-snooze`) | 02 registry, code here | SQL 8.3, 500 per tick, loop until none due (max 5 batches per tick) |
| `me.prune_recents` | daily | here | `DELETE FROM recent_items WHERE (workspace_id, user_id, target_type, target_id) IN (rows beyond newest 100 per user or visited_at < now()-90 d)` in batches of 5000 |
| favorites cleanup | event consumer | here | on `<entity>.deleted` delete `favorites` by `(target_type, target_id)` via `(workspace_id,target_type,target_id)` index |

## 9. UI design

Feature folders: `src/features/triage/`, `src/features/my-issues/`, `src/features/home/`, `src/features/navigation/` (data + sections consumed by the shell frame of L1; the frame is not here).

### 9.1 Components
| Component | Props / behaviour | States |
|---|---|---|
| `TriagePage` (`/teams/:key/triage`, `G T`) | route `team`, tab (`pending`/`snoozed`/`recent`) from URL; virtualised list of `TriageRow` (fixed row height 52 px), details side panel (issue peek, `Mod+I`) | loading skeleton only on very first load; empty ("Inbox zero" illustration, sources hint); error with retry + request id; forbidden (no `triage.queue.read`) -> 403 page; offline: read from cache, actions queued disabled with tooltip; disabled team -> empty state with link to team settings if `team.settings.triage.edit` |
| `TriageRow` | source icon (email/form/Slack/API/web), identifier, title, requester + customer chip, age (`2h`), `SlaChip` (triage metric: ok/at-risk/breached, uses `sla`), priority, responsible avatars | hover shows action buttons with shortcut hints; selected highlight; a11y role `option` in `listbox` |
| `TriageActions` | keys `1`,`2`,`3`,`H`; multi-select (`X`, `Shift+X`, `Mod+A`) acts on the selection via batch endpoint | disabled when `can_act=false` (config), tooltip explains why (`triage.restrict_to_responsible`) |
| `AcceptDialog` | one step: team, issue type, priority, assignees (multi + primary), project, labels, component, SLA policy, status (collapsed "Advanced"), note (internal/external toggle, rich editor); prefilled from issue and from field defaults (03 `default_kind`); submit `Mod+Enter`; on 422 `gate_failed` shows the missing fields inline in the same dialog and re-submits atomically (12-api s6) | submitting, gate_failed, conflict (reload issue and keep edits), forbidden fields hidden |
| `DeclineDialog` | reason select (from config `decline_reasons`), free text (`required` per config), notify requester toggle with preview of the external message (rendered client-side from the same template keys), warning when no requester | validation errors; skipped-notify warning toast |
| `DuplicateDialog` | search-as-you-type original (reuses search quick results, filters out self and closed-as-duplicate chains), shows original status and subscriber count, behaviour hint from `duplicate_behavior` | |
| `SnoozeMenu` | presets tomorrow/next week/next month + date-time picker (<= `snooze_max_days`) | |
| `TriageUndoToast` | after each decision, toast "Accepted DQ-12 . Undo" (`Mod+Z`) -> `POST /reopen` | rollback of optimistic move |
| `TriageSettingsPanel` | team settings tab (admin UI owner `ui/admin-teams.md`; this component is exported to it): enabled, responsible users, mode, restrict, accept status, decline settings, notify defaults | gated `team.settings.triage.edit`, entitlement notes for Plus options |
| `MyIssuesPage` (`/my`, `G M`) | tab bar (Assigned, Created, Subscribed, Activity, Mentioned, Reported) with counts, filter (`F`), display (`Shift+V`), `Alt+V` saves a normal view from the current filter; reuses `IssueList` from F-views with `source="my:<tab>"` | per tab empty states ("Nothing assigned to you"); activity cap banner; customers see only two tabs |
| `HomePage` (`/home`) | CSS grid 1-2 columns of `HomeWidget` cards; edit mode (button + `E`): toggle hidden, change span, reorder with drag handle or `Alt+Up/Down`; "Reset to default" | each card has its own loading/error/forbidden/unavailable state; edit disabled when `locked` |
| `HomeWidget*` (8 types) | data from `GET /v1/me/home/data` once, then per-widget refresh on realtime invalidation of relevant entities (debounced 2 s) | |
| `DefaultHomePicker` | in Preferences > Home (host page `ui/preferences.md`) and in `HomePage` menu: options My issues, Inbox, Home dashboard, a team page, a view, a dashboard | |
| `SidebarSections` (navigation) | renders `Navigation` for the shell: Personal, Favorites, Teams tree, Workspace; sections collapsible; items with badge | skeleton only first load; instant from cache afterwards |
| `FavoritesSection` | drag to reorder (pointer capture, snap, keyboard `Alt+Up/Down`), remove via context menu, `Shift+F` toggle on current page (issue, project, view, dashboard, document, cycle, team) | optimistic add/remove/move |
| `SidebarCustomizeMode` | entered from sidebar menu "Customize sidebar": reorder sections/teams, hide/show items, collapse groups, pin; locked items show a lock icon and are not draggable; "Reset to default" confirm | save debounced 800 ms, 409 -> reload and replay |
| `RecentsDialog` (`O I`) | list of recent items (issues, projects, docs, views...), type-ahead filter, Enter opens, empty input also feeds command menu | empty: "Nothing opened yet" |
| `AdminShellDefaults` (Admin > Workspace > Navigation) | same editor as customize mode against `/v1/admin/shell-layout` with role selector and lock toggles; plus `AdminHomeDefaults` | gated `workspace.settings.edit` |

### 9.2 Sync-store entities and local indexes
| Entity | Read | Written | Local index |
|---|---|---|---|
| `issues` | triage rows and My issues rows (same entity cache as F-views) | optimistic triage patch (`triage_state`, `status_id`, `version`) | `by_team_triage(team_id, triage_state, triage_entered_at)`; `by_assignee`, `by_creator`, `by_reporter`, `by_subscriber` (rebuilt from `issue_assignees`/subscribers entities) |
| `triage_counts` | `GET /count` + derived from local index | derived | per team |
| `favorites` | `GET /v1/me/favorites` | optimistic add/remove/move | `(sort_key,id)` |
| `recent_items` | `GET /v1/me/recents` | local-first, flushed in batches | `(visited_at desc)`; offline copy in IndexedDB (04 10.2) |
| `navigation` | `GET /v1/me/navigation` (ETag) | recomputed locally after layout edits | none |
| `home_layout`, `home_data` | `/v1/me/home`, `/home/data` | optimistic layout | none |
| `my_issue_state` | `/v1/me/issues/state` | optimistic | none |
Queue and My issues first paint from the local index and are then reconciled with the server page (server is authoritative for membership in activity/mentioned/subscribed lists because those sources are not fully local); realtime events `issue.*` and `issue.triage_*` update rows in place; a row that leaves a list animates out (200 ms) without moving focus.

### 9.3 Mutations: optimistic behaviour and rollback
| Action | Optimistic | Rollback / server fallback |
|---|---|---|
| accept, decline, duplicate | row removed from the pending list immediately, issue patched locally, focus moves to the next row | 409/422 (not gate): row restored at the same index, toast with message; `gate_failed`: dialog reopens with missing fields (no local removal until success); `conflict`: merge server issue, reopen dialog |
| snooze/unsnooze/reopen | move between tabs | restore |
| favorite add/remove/move | immediate | restore on error; `limit_reached` shows toast |
| layout edits | immediate | on 409 refetch `navigation` and re-apply local ops once; `layout_too_large` message |
| recents | local only, flush | retry with backoff, drop after 3 failures (non-critical) |

### 9.4 Keyboard shortcuts (`08-keyboard-shortcuts.md`, all existing, none new)
`G T` triage, `G M` my issues, `1` accept, `2` decline, `3` mark duplicate, `H` snooze (Triage), `J/K` or arrows move, `Enter` open, `X`/`Shift+X`/`Mod+A` selection, `F` filter, `Shift+V` display, `Alt+V` save as view, `Shift+F` toggle favorite, `O then I` recent issues, `O then F` favorites, `Mod+Z` undo, `Mod+I` details sidebar, `Esc` close dialog. Shortcut ids in `shortcuts.json`: `triage.accept`, `triage.decline`, `triage.duplicate`, `triage.snooze`, `nav.triage`, `nav.my_issues`, `favorite.toggle`, `nav.recents`. Home edit mode uses `E` (**proposed**, add to 08 as M; D-F09-8). Single-letter keys never fire while focus is in an input/dialog editor (keymap provider rule).

### 9.5 i18n keys (namespace `triage`, `my`, `home`, `nav`, `favorites`)
`triage.title`, `triage.tab.pending`, `triage.tab.snoozed`, `triage.tab.recent`, `triage.empty.title`, `triage.empty.body`, `triage.empty.disabled`, `triage.action.accept`, `triage.action.decline`, `triage.action.duplicate`, `triage.action.snooze`, `triage.action.reopen`, `triage.accept.title`, `triage.accept.note.placeholder`, `triage.accept.note.internal`, `triage.accept.note.external`, `triage.accept.gate_missing`, `triage.decline.title`, `triage.decline.reason`, `triage.decline.text`, `triage.decline.notify`, `triage.decline.notify.preview`, `triage.decline.notify.none`, `triage.decline.message` (ICU, template body), `triage.duplicate.title`, `triage.duplicate.search`, `triage.snooze.tomorrow`, `triage.snooze.next_week`, `triage.snooze.next_month`, `triage.snooze.custom`, `triage.toast.accepted`, `triage.toast.declined`, `triage.toast.duplicate`, `triage.toast.snoozed`, `triage.toast.undo`, `triage.sla.ok`, `triage.sla.at_risk`, `triage.sla.breached`, `triage.error.disabled`, `triage.error.invalid_state`, `triage.error.reason_required`, `triage.error.duplicate_invalid`, `triage.error.snooze_range`, `triage.error.no_target_status`, `triage.error.no_triage_status`, `triage.error.responsible_invalid`, `triage.error.restricted`, `triage.error.gate_failed`, `triage.error.move_forbidden`, `triage.source.email|form|slack|api|web|import`, `my.title`, `my.tab.assigned|created|subscribed|activity|mentioned|reported`, `my.empty.*` (6), `my.activity.capped`, `my.error.tab_forbidden`, `home.title`, `home.widget.<type>.title` (8), `home.widget.<type>.empty` (8), `home.widget.error`, `home.widget.unavailable`, `home.edit`, `home.reset`, `home.default.title`, `home.default.option.*`, `nav.customize`, `nav.reset`, `nav.locked`, `nav.section.personal|favorites|teams|workspace`, `nav.item.*`, `shell.error.locked`, `prefs.error.too_large`, `favorites.add`, `favorites.remove`, `favorites.error.limit`, `recents.title`, `recents.empty`. Pluralisation uses ICU; dates via workspace regional formats; pseudo-locale test (section 11) must not truncate buttons or overflow rows.

### 9.6 Accessibility, responsive, smoothness, Shadow DOM
- Lists: `role=listbox` with roving tabindex, `aria-selected`, live region announces "DQ-12 accepted, 14 remaining". Dialogs trap focus, restore focus to the next row; all actions available by keyboard and the command menu; badges have text alternatives; drag has keyboard alternative; colour is never the only SLA signal (icon + text); respects `prefers-reduced-motion`.
- Responsive (`ui/responsive-pwa.md`): on mobile the queue is a single list with swipe actions (accept right, decline left, snooze long-press) and bottom-sheet dialogs; sidebar is a drawer; Home is one column; customise mode is available on desktop and tablet only.
- ADR-012: 100 ms local response, no spinner for cached data, transform/opacity animations 120-200 ms, virtualised lists with fixed row height, row exit animation 200 ms, route change instant with prefetch on hover of sidebar items and `G` chord, INP < 100 ms budget enforced in Playwright traces (accept flow, queue scroll of 5,000 rows, home render).
- Shadow DOM: dialogs, popovers and the drag layer render in the `<draqen-app>` portal root; key events use `composedPath()`; focus return targets are resolved inside the shadow root; the recents/favorite drag ghost is positioned relative to the shadow host.

## 10. Work units

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F09-01 | Contract + mocks | docs | `draqen-api/contract/triage-home.yaml` (section 4), `draqen-ui/mocks/f09/*.json` | F2 | spec lints; mock server serves every path with examples; `IssueSummary` refs resolve | M | all |
| F09-02 | Migrations and registry requests | api | `db/migrations/triage/*_indexes.sql` (3 indexes), 03 setting defs and `user_prefs` columns migration (as requested), seed `my.*` views | 02/03/04 tables merged | migrations apply forward on 1M-row fixture; `EXPLAIN` uses new indexes | S | 01 |
| F09-03 | Triage queue read API | api | `internal/triage/{routes,handler_queue,handler_count,handler_config,queue_repo,count_repo,config}.go` | 02-03 | RULE-1,2,18; p95 < 150 ms on 1M issues with 5,000 pending; visibility predicate present | M | 04 |
| F09-04 | Status pick + settings reader | api | `internal/triage/{status_pick,errors}.go` | 02-02 | RULE-7,10,15 table tests across blueprints (Software, Support, Blank) | S | 03 |
| F09-05 | Accept (incl. move, gates, SLA, note) | api | `internal/triage/{handler_accept,accept,service}.go` | 03-04, F15-U30 | RULE-3..9, 34; gate_failed returns nothing persisted; events with one `change_group_id` | L | 06,07 |
| F09-06 | Decline + requester notification | api | `internal/triage/{handler_decline,decline,decline_template}.go` | 03-04 | RULE-10,11,14; external comment created; skipped warning; locales en + pseudo | M | 05,07 |
| F09-07 | Duplicate, snooze, unsnooze, reopen | api | `internal/triage/{handler_duplicate,handler_snooze,handler_reopen,duplicate,snooze,reopen}.go` | 03-04 | RULE-12,13,15; snooze presets by timezone; reopen emits `issue.triage_entered` | M | 05,06 |
| F09-08 | Batch endpoint | api | `internal/triage/handler_batch.go` | 05,06,07 | RULE-17; 100 items partial failure; cost 5n | S | 09 |
| F09-09 | Responsible + Hook + unsnooze job | api | `internal/triage/{responsible,hook,job_unsnooze}.go` | 03-04 | RULE-16; job handles 10k due rows in batches without lock waits; skip-locked test | M | 08 |
| F09-10 | Rule trigger + `triage.accept` action | api | `internal/triage/{rule_trigger,rule_action}.go` | 05, 06 rules engine registry | trigger fires after commit; no-op when not pending; entitlement `triage_rules`; chain depth respected | M | 11 |
| F09-11 | My issues backend | api | `internal/myissues/*` | F-views engine `Extra`, 02 indexes | RULE-20..23; each tab p95 < 150 ms at 1M issues, 5k assigned, 20k subscribed; customers restricted | L | 10,12 |
| F09-12 | Favorites + recents backend | api | `internal/navigation/{handler_favorites,handler_favorite_move,handler_recents,favorites_repo,recents_repo,favorites_resolve,consumer_cleanup,job_prune_recents}.go` | 04 tables | RULE-24..26; 200 cap; write throttle 60 s; cleanup on delete | M | 11 |
| F09-13 | Layout merge + navigation API | api | `internal/navigation/{handler_navigation,build,layout_merge,layout_validate,counts,etag,routes}.go` | 12, 06 inbox_counters | RULE-27,28; `navigation` p95 < 100 ms with 40 teams; ETag 304; no item without permission | L | 14 |
| F09-14 | Shell layout + admin defaults API | api | `internal/navigation/{handler_shell_layout,handler_admin_shell}.go` | 13, 03 settings | RULE-27,29; locks enforced; `ignored_locked`; audit log | M | 15 |
| F09-15 | Home API (target, layout, widgets) | api | `internal/home/**` | 11,12,14 | RULE-30,31; 8 widgets; widget timeout isolation; `review_requests` unavailable without git | L | 16 |
| F09-16 | Triage UI: queue, row, actions | ui | `src/features/triage/{TriagePage,TriageRow,TriageActions,SlaChip,useTriageQueue,triageStore}.tsx/ts` | 01 mocks | list 5,000 rows 60 fps; `1/2/3/H`; optimistic removal + rollback; a11y live region | L | 17,18 |
| F09-17 | Triage dialogs | ui | `src/features/triage/{AcceptDialog,DeclineDialog,DuplicateDialog,SnoozeMenu,TriageUndoToast}.tsx` | 01 mocks | gate_failed inline retry; decline preview; duplicate search excludes self | L | 16,18 |
| F09-18 | Triage settings panel | ui | `src/features/triage/TriageSettingsPanel.tsx` | 01 | writes the 3.6 keys; disabled states by plan | S | 16,17 |
| F09-19 | My issues UI | ui | `src/features/my-issues/**` | 01, F-views list component | tabs, counts, tab state persistence, customer variant | M | 20 |
| F09-20 | Home UI + default home picker | ui | `src/features/home/**` | 01 | widget cards, edit mode, reset, default picker | L | 19 |
| F09-21 | Navigation, favorites, recents UI | ui | `src/features/navigation/{SidebarSections,FavoritesSection,SidebarCustomizeMode,RecentsDialog,useNavigation,useFavorites,useRecents}.tsx/ts` | 01 | optimistic favorites; `Shift+F`; `O I`; locked items; reset | L | 19,20 |
| F09-22 | Admin defaults UI | ui | `src/features/navigation/{AdminShellDefaults,AdminHomeDefaults}.tsx` | 14, 15 | role selector, lock toggles, preview | M | 21 |
| F09-23 | Fixtures and seeds | infra | `tests/fixtures/f09/{triage_5000,my_issues_1m,favorites}.sql`, `tools/seed/f09.go` | 02 | seeds deterministic; reused by perf and e2e | S | any |
| F09-24 | Contract tests | api | `tests/contract/f09/{triage,myissues,home,navigation}_contract_test.go` | 01, handlers | every operation validated against `triage-home.yaml` (status, schema, error codes) | M | after handlers |
| F09-25 | E2E | ui | `tests/e2e/f09/{triage,my-issues,home,sidebar}.spec.ts` | UI units | scenarios in section 11 pass on Floci + docker | M | last |
| F09-26 | Docs update | docs | `docs/ui/views-search-home.md` addendum section links, shortcut `E` row proposal | all | doc links resolve | S | any |
| F09-27 | Favorites folders backend (`favorite_folders`, `folder_id`, endpoints, RULE-24a, events, cleanup) | api | `internal/navigation/{handler_favorite_folders,favorite_folders_repo,favorites_tree}.go`, migration request R-F09-9 | F09-12 | One level, limits 50 and 200, idempotent create, delete moves items to the root, move with `folder_id` and relative ids, tree order, unreadable targets hidden, RLS and own-rows tests, events `favorite_folder.*` | M | F09-28 |
| F09-28 | Sidebar Favorites tree UI (folders, nested items, drag in and out, folder menu, item menu with Move to, Create new folder, keyboard) | ui | `src/features/navigation/{FavoritesTree,FavoriteFolderRow,FavoriteItemMenu,FolderMenu,useFavoritesTree}.tsx` | F09-21, F09-27 | Linear-style menus (Copy URL, Move to, Remove favorite; Copy URLs, Rename, Remove folder); drag and keyboard reorder with announcements; optimistic moves with rollback on `limit_reached`; open state in `shell_layout.favorites_open`; axe 0 serious | M | F09-27 |
| F09-29 | Drafts page and sidebar item (`/drafts`, `G Shift+D`, count badge, resume, delete) | ui | `src/features/drafts/{DraftsPage,DraftRow,useDrafts}.tsx` | F09-21, F04-U49, F04-U24 | Lists server drafts newest first; Resume opens the composer with the draft; Delete with undo toast; hidden for customers; badge hidden at zero; empty state | M | F09-30 |
| F09-30 | Sidebar Inbox badge (count, dot, none) and sidebar item and section menus (Visibility, Customize, Copy link, Mark all as read, team header menu) | ui | `src/features/navigation/{InboxBadge,SidebarItemMenu,SectionMenu,TeamHeaderMenu}.tsx` | F09-21, F17-U18, F17-U07 | Badge from `inbox_counters` realtime, capped at 99+; `shell_layout.inbox_badge` persisted; Mark all as read calls F17 `all_read`; locked items cannot be hidden (RULE-27); menu entries omitted without their atom | S | F09-29 |
| F09-31 | Tests: favorites folders, drafts page, sidebar badge | infra | `tests/e2e/f09/{favorites-folders,drafts,sidebar-badge}.spec.ts`, `tests/contract/f09/folders_test.go` | F09-27, F09-28, F09-29, F09-30 | Limits, idempotency, tenant isolation (RLS), cross-user isolation, folder delete keeps items, order after concurrent moves, drafts count equals list, badge updates on realtime | S | |

## 11. Test plan

**Unit**: `layout_merge` table tests (workspace/role/user precedence, locks, unknown ids, hidden + collapsed, >50 pinned); `status_pick` (blueprints without backlog; two default candidates; canceled statuses with duplicate target); snooze presets across timezones and DST; round-robin tie-break; template rendering en/pt-BR/ar with ICU; fractional index `Between` with 10k inserts at the same spot; home target fall-through; filter-AST compile for tab sources.
**Contract**: every path and status in section 4 against the OpenAPI file; error `code` enum values; `Idempotency-Key` replay returns identical body; `expected_version` mismatch returns current object.
**Integration (Floci/docker, Postgres 16)**:
1. Accept with team change: key changes, workflow remap, one `change_group_id`, SLA triage timer stopped, outbox rows in order.
2. Accept blocked by a gate requiring `custom:environment`: 422 with `missing`; retry with `fields` succeeds; no event rows from the failed attempt.
3. Decline with notify: external comment exists, `email_message.queued` produced via `ticket_status`, requester sees ticket with reason, internal viewer sees history; without requester: warning only.
4. Two moderators accept the same issue concurrently: one 200, one 409 `triage_invalid_state`/`conflict`.
5. Snooze for 61 s: job returns it to pending, `issue.triage_unsnoozed` emitted once (job re-run idempotent), original queue position retained.
6. Duplicate with `workflow.duplicate_behavior=off`: issue leaves queue, relation not created per setting, status is duplicate target.
7. Round robin among 3 responsibles with one suspended: only active ones get assignments evenly over 30 issues.
8. Rule `issue_triage_entered` + `triage.accept` on `channel=email AND title contains "invoice"`: accepted after commit by actor type `rule`; rule loop depth enforced.
9. My issues: each tab returns exact expected ids for a fixture of 50 issues mixing assignee/creator/reporter/subscriber/mentions/events; closed hidden by default; customer user gets 403 for `tab=mentioned`.
10. Navigation: user without `cycle.read` sees no Cycles; locked `inbox` stays visible after user layout hides it; deleting a project removes its favorite; ETag changes after a favorite add.
11. Home: kill git integration, `review_requests` becomes `unavailable`; slow widget (injected 5 s) yields `timeout` while others return within 400 ms.
12. Default home: set to a dashboard, delete the dashboard, resolution falls to role default.
**Security**: tenant isolation (workspace A user cannot see/act on B triage, favorites, layouts; RLS test with `app.workspace_id` mismatch); IDOR on `/issues/{id}/triage/*` with an issue of a team the user lacks `issue.triage` for returns 403/404 consistent with 01 (no existence leak for restricted issues: S1 level); security-level issue never appears in queue/count/my issues/recents/favorites for non-members; customer/guest tokens get 403 on triage and home; admin cannot read another user's `my_issues_state`/`home_layout`; layout JSON with oversize/depth bombs and script strings rejected (422) and rendered escaped; SQL injection in `filter`, `reason_text`, `source`; decline `reason_text` is sanitised plain text in the external message; rate limit headers and cost values asserted; `Idempotency-Key` cannot cross users.
**Performance** (1M issues, 10k users, fixtures F09-23): queue page p95 < 150 ms with 5,000 pending; count p95 < 50 ms; accept p95 < 300 ms server; My issues tabs p95 < 150 ms (assigned 5k, subscribed 20k with `show_closed=false`, activity 500 cap < 200 ms); navigation p95 < 100 ms (40 teams, 200 favorites); home data p95 < 400 ms for 8 widgets in parallel; recents write 10k users x 1 visit/s sustained without lock contention; unsnooze job drains 10k rows < 30 s; UI: 5,000-row queue scroll 60 fps, accept to next-row focus < 100 ms.
**Accessibility**: axe on queue, dialogs, home edit mode, customise mode; screen reader announcement test; full keyboard flow without mouse for accept/decline/duplicate/snooze/favorite/reorder; contrast of SLA chips in light/dark/high-contrast.
**i18n pseudo-locale**: `en-XA` expansion (+40%) in queue rows, dialogs and sidebar; RTL (`ar`) mirrored layout and shortcut hints; decline template rendered in requester language with fallback.
**Migration**: forward-only apply on populated DB; indexes created concurrently without blocking writes (lock timeout test); `user_prefs` new columns default and CHECK extension accept old rows; rollback script drops indexes only.

## 12. Observability

- **Log fields** (JSON): `module=triage|myissues|home|navigation`, `workspace_id`, `user_id`, `team_id`, `issue_id`, `action`, `outcome`, `gate_rule_id`, `widget`, `duration_ms`, `request_id`, `change_group_id`.
- **Metrics**: `triage_actions_total{action,outcome,source}`, `triage_queue_depth{workspace}` (sampled by job, per team capped), `triage_oldest_pending_age_seconds`, `triage_time_to_decision_seconds` (histogram, entered to triaged), `triage_gate_failed_total`, `triage_unsnooze_lag_seconds`, `triage_notify_skipped_total{reason}`, `triage_rule_accept_total`, `myissues_request_seconds{tab}`, `home_widget_seconds{type,status}`, `navigation_build_seconds`, `navigation_etag_hit_ratio`, `favorites_total_per_user` (histogram), `recents_write_throttled_total`, `layout_conflict_total`.
- **Traces**: spans `triage.accept` with children `issues.update`, `sla.attach`, `comments.create`; `home.data` with one child span per widget.
- **Alarms**: unsnooze lag > 3 min (page), `triage_oldest_pending_age_seconds` is informational only (customer-facing queue age is a product metric, dashboard not alarm), `home_widget_seconds` p95 > 2 s for 15 min, 5xx on `/v1/me/navigation` > 1% (shell breaks), job `me.prune_recents` failed twice.
- **Dashboards**: "Triage health" (queue depth, age, decisions per outcome, time to decision, SLA triage breaches from `issue_sla`), "Shell and home" (navigation latency, widget status mix, ETag ratio).

## 13. Rollout

- Entitlements: `triage` (all plans, always on), `triage_rules` (Plus, trigger/action and round-robin mode), `sla` (SLA chip), `integrations_git` (`review_requests`). Per-workspace feature flags (06 feature flags): `f09_triage_queue`, `f09_home`, `f09_sidebar_customize`, `f09_my_issues_server_tabs` (fallback to filter-only `assigned`/`created`/`reported`). Kill switch: flag off hides the UI route and returns 404 from the F09 handlers; data stays.
- Order: migrations (3.7) -> backend triage read -> accept/decline -> UI queue -> My issues -> navigation/favorites -> Home -> admin defaults. Triage can ship before Home.
- Backfills: none required. Optional job `triage.backfill_entered_at` (ops) sets `triage_entered_at=created_at` for imported issues in `triage` category with null state (02 may already do it at import; otherwise run once).
- Docs to update: `ui/views-search-home.md` (link to this doc, decisions D-F09-1..8), `ui/shell.md` s3 (`pinned` semantics), `08-keyboard-shortcuts.md` (`E` proposal), admin help for team triage settings, API reference examples for triage and navigation.

## 14. DECISIONS-NEEDED
| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F09-1 | Favorites source of truth vs `shell_layout.pinned` of type `issue` | (a) `favorites` table is the only store, `pinned` carries only `saved_view_pin`; (b) both | (a); `pinned[].type='issue'` is accepted for backward compatibility but ignored | UI shows two pinned lists; small migration to merge |
| D-F09-2 | Does snooze pause the triage SLA clock? | (a) no, admin can add a pause rule on `triage_state='snoozed'`; (b) always pause | (a) | SLA numbers of triage differ from team expectations; fix by a pause rule, no code change |
| D-F09-3 | Role layout/home default when a user has several roles | (a) first role of `authz.RolesOf` by precedence; (b) union/merge; (c) admin picks a primary role | (a) | Users with several roles may see another role's default; switch to (c) needs a column |
| D-F09-4 | Subscribed tab at > 20k subscriptions | (a) default open-only plus 14-day closed window; (b) denormalise `issue_subscribers.issue_updated_at` (02) for keyset | (a) | Slow query for extreme subscribers; (b) costs a trigger on every issue update |
| D-F09-5 | Duplicate inside triage when `workflow.duplicate_behavior` is `off` or `link_only` | (a) always move to the duplicate-target status so the issue leaves triage; (b) leave status, only triage_state changes | (a) (RULE-12) | Teams with `off` see status moves they did not expect; (b) leaves issues stuck in a triage-category status |
| D-F09-6 | Offer `triage.decline` as a rule action | (a) not in v1; (b) yes with mandatory reason | (a) | Customers get automated declines only after a later release; no data impact |
| D-F09-7 | Where per-user tab/home state lives | (a) two new `user_prefs` jsonb columns (requested); (b) new tables `my_issue_tab_state`, `home_layouts` | (a) | If 03 refuses, move to (b): same JSON schemas, extra migration |
| D-F09-8 | Shortcut for Home edit mode | `E` (proposed) / none (menu only) | `E` as `M` source in 08 | Conflict with an issue-level key; remove binding, keep menu and command menu entry |
| D-F09-9 | Who sees the triage queue | (a) any internal member with `triage.queue.read` (Linear-like); (b) only holders of `issue.triage` | (a) | Viewers can read items they cannot act on; (b) is a one-line grant change in the addendum |

## 15. Definition of done
- [ ] `contract/triage-home.yaml` merged, mocks served, SDKs regenerated.
- [ ] All RULE-1..34 have automated tests; section 11 scenarios 1-12 pass in CI on Floci/docker.
- [ ] Migrations of 3.3 applied (indexes concurrently), setting defs and `user_prefs` columns merged by 03; seeds for `my.*` views.
- [ ] Atoms and events in `catalogs/addenda/F09-*.md` accepted by the catalogue merge step (R12/T5).
- [ ] Performance targets of section 11 met on the F09-23 fixtures; INP and bundle budgets green.
- [ ] Axe clean, keyboard-only flows pass, pseudo-locale and RTL screenshots reviewed.
- [ ] Tenant isolation, IDOR, security-level and customer-role tests green.
- [ ] Metrics, alarms and dashboards of section 12 deployed; kill-switch flags tested.
- [ ] Docs of section 13 updated; D-F09-1..9 acknowledged by the reviewer.

## Addenda (Dec 7 2026)
- `F09b-internal-requests.md`: internal request intake, forms, rotation mode, on-call responsibility, SLA and CSAT applicability (B44-16, B50-4).
