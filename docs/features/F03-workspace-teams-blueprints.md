# F03 Workspace, teams, blueprints, settings framework, draft/publish framework, usage and limits

Status: draft (v2 conventions). Phase 1, priority P0 (Wave 0/1 boundary: the settings and draft/publish frameworks are consumed by F-workflow, F-fields, F-roles, F-rules). Stream: 3 (platform kit part) + admin UI.
Depends on: F2 contract, F3 core kit (router, authz, RLS middleware, outbox, entitlements), 01 (teams, workspaces, roles), 06 (plans, usage, audit, outbox). Blocks: every feature that reads settings, terminology, branding or drafts.
Related docs: `ui/admin.md`, `ui/admin-workspace.md`, `ui/admin-teams.md`, ADR-003 (Shadow DOM), ADR-008, ADR-009, ADR-010, ADR-012, `data-model/01` 3.1/3.12-3.14/5.1, `data-model/03` 3.19-3.33/4.3/4.4/5.1-5.4/7, `data-model/06` 13, `16-editions-and-plans.md`.

## 1. Summary and scope

**Blueprint or template (batch 28, `glossary.md`).** A **Blueprint** is a whole workspace or team configuration package (the appliers below; the applier part kind `team_template` is an internal identifier and means a team blueprint). A **Template** is prefilled content (issue, project, document, update). Blueprints may ship templates; never the other way round.

### In scope
| Area | What ships |
|---|---|
| Workspace bootstrap | `config.Init(ws)`, blueprint application at creation, `POST /v1/workspaces` (self-service where allowed) |
| Workspace | General (name, slug, status read-only), Danger zone (delete with grace, owner transfer trigger) |
| Teams | CRUD, private teams, sub-teams (max 5 levels, plan-limited: Plus 1, Enterprise 5), re-parent with inheritance preview, key rules + aliases + impact preview, archive with issue disposition, soft delete, reorder, tree |
| Team settings | All 10 tabs of `ui/admin-teams.md` as a registry-driven form (value + source + lock), sub-team inheritance toggles |
| Terminology | 14 terms x language, preview, `useTerm`, lookup contract for backend (emails, shortcuts help) |
| Branding | instance default -> workspace override, theme tokens, contrast check, email templates, footer/legal, custom domain add/verify/activate |
| Regional | languages, default language, timezone, formats, first weekday, working days, RTL (derived), business hours (delegated to 05 calendar API) |
| Workspace security page | UI + endpoint over `workspaces.security_policy` (schema owned by 01 3.1.1) |
| Blueprints | built-ins (`software-team`, `support`, `blank`), custom (save as), export/import signed package, preview, merge preview, additive re-apply, signature verified/unverified, "newer version available" |
| Settings registry framework | `internal/config/settings`: registry sync, resolver (4.3), lock, API, Go interface for all other domains, admin UI `SettingsPanel` |
| Draft/publish framework | `internal/config/drafts`: draft CRUD, validate, rebase, publish, versions, diff, restore; `DomainAdapter` interface used by workflow/fields/roles/rules/blueprint |
| Usage & limits page | read-only view over 06 (`workspace_plans`, entitlements, `usage_counters`, limits) |
| Epochs | `config_epochs` bump helper and ETag/refetch contract |

### Out of scope (owned elsewhere, only integrated)
Workflow/status editor and gates (F-workflow, domain 03 tables but own feature), field matrix (F-fields), roles matrix and members tab content (F01), rules builder (F-rules), SLA/calendar editors (05 feature), billing checkout/vouchers (06 feature; this page is read-only and links out), auth realms (F01), audit viewer (data feature), translation/glossary (06), per-user preferences page (`ui/preferences.md`), instance super-admin console.

### Launch scope
Everything above except: hosted blueprint gallery (later, decided), blueprint registry URL import is **in** (file + URL), workspace-to-workspace live sync of blueprints (never), user-defined settings keys (never; keys are added by code release only).

## 2. Dependencies

### 2.1 Consumed
| From | Interface | Assumption |
|---|---|---|
| F3 kit | `authz.Can(ctx, atom, Scope) (bool, error)`, `authz.Require(ctx, atom, Scope) error` | scope = `{Type string; ID uuid.UUID}`; `workspace` scope has zero ID |
| F3 kit | `db.WithTenantTx(ctx, func(tx pgx.Tx) error)` sets GUCs via `app.set_context` (01 3.0.1) | first statement in every tx |
| F3 kit | `outbox.Emit(ctx, tx, event.Envelope)`; `audit.Write(ctx, tx, audit.Entry)` | same tx as the change |
| 06 | `entitlements.Has(ctx, ws, key) bool`, `entitlements.Limit(ctx, ws, key) (n *int64, err)`; denial -> `ErrEntitlementRequired{Feature}` | keys: `core`, `terminology`, `custom_branding`, `custom_domain`, `draft_publish`, `blueprint_custom`, `blueprint_share`, `private_teams`, `teams.max`, `sub_teams.max_depth`, `ip_allowlist`, `email_branding`, `config_as_code` |
| 06 | `platform.InitWorkspace(ctx, tx, ws, planKey, source)` runs **before** `config.Init` | inserts `workspace_plans`, `workspace_sync`, notification defaults |
| 06 | `usage.Snapshot(ctx, ws, period) ([]UsageRow, error)` (reads `usage_counters`, `limit_snapshot`, entitlements) | used by plan page |
| 06 | `AutomationSeeder.Apply(ctx, tx, ws, items []MergeItem, scope)` | blueprint parts `rules`, `notifications` |
| 05 | `calendars.SeedDefaults(ctx, tx, ws, tz string) error`; REST `GET/PUT /v1/calendars/default`; `slaPresets.Apply(...)` | R10 |
| 01 | `identity.BumpAuthzVersion(ctx, tx, ws)`; tables `teams`, `team_closure`, `team_members`, `team_key_aliases`; function `teams` DB triggers (key/alias, depth, private inheritance) | F03 owns the **teams service and REST**, 01 owns the schema |
| 01 | `roles.Snapshot/Validate/Apply` (draft domain `roles`), `roles.SeedBuiltins(ctx, tx, ws, blueprintKey)` | built-in 12 roles seeded before `config.Init` |
| 02 | `issues.port.CountByTeam(ctx, ws, teamID) (n int64)`, `issues.port.MoveAllToTeam(ctx, tx, ws, from, to) (jobID uuid)`, `issues.port.SetTeamReadonly(ctx, tx, ws, team)`, `SecurityLevels.ApplyBlueprint(...)`, `issue_types` appliers, `issue_templates` applier | team archive and blueprint parts |
| 04 | presets applier `presets.Apply(ctx, tx, ws, kind, key, params)` | blueprint parts dashboards/project_templates/document_templates/system_views |
| files (02) | `files.Get(ctx, id)`, signed upload for logo/favicon (`purpose='branding'`) | logo is a `files` row |
| DNS/infra | `domains.Resolver.CheckTXT(host, token) (bool, error)`, `domains.Certs.Request(host) (arn string, err)`, `domains.Certs.Status(arn)` | infra adapter, interface here, implementation in infra unit (CloudFront/ACM) |

### 2.2 Provided (Go, package `internal/config`, frozen signatures for parallel work)
```go
package config

// Bootstrap: called by workspaces.Create inside its tx, after roles seed and platform.InitWorkspace.
type InitInput struct {
	WorkspaceID  uuid.UUID
	BlueprintKey string        // "software-team" | "support" | "blank" | custom key in BlueprintPackage
	Package      *BlueprintPackage // optional imported package (already previewed); nil for built-ins
	Language     string        // default "en"
	Timezone     string        // IANA, default "UTC"
	ActorUserID  *uuid.UUID    // creator; nil for instance bootstrap
}
func Init(ctx context.Context, tx pgx.Tx, in InitInput) (ApplyResult, error)

// Epochs
type EpochKind string // fields workflow terminology settings branding regional roles rules
func BumpEpoch(ctx context.Context, tx pgx.Tx, ws uuid.UUID, kinds ...EpochKind) error

// Settings (consumed by every domain; reads are cached per settings_epoch)
type ScopeRef struct{ Type string; ID uuid.UUID } // workspace|team|role|user
type ResolveCtx struct{ Workspace uuid.UUID; Team *uuid.UUID; User *uuid.UUID; RoleIDs []uuid.UUID }
type Resolved struct {
	Key       string
	Value     json.RawMessage
	Source    ScopeRef  // scope that supplied Value; {Type:"default"} for code default
	Locked    bool
	LockedAt  *ScopeRef
	Inherited *struct{ Value json.RawMessage; Source ScopeRef }
	Default   json.RawMessage
}
type Settings interface {
	Get(ctx context.Context, rc ResolveCtx, key string) (Resolved, error)
	GetMany(ctx context.Context, rc ResolveCtx, keys []string) (map[string]Resolved, error)
	Bool(ctx context.Context, rc ResolveCtx, key string) bool          // panics-free: returns registry default on error
	Int(ctx context.Context, rc ResolveCtx, key string) int64
	Set(ctx context.Context, tx pgx.Tx, at ScopeRef, key string, value json.RawMessage, o SetOpts) (Resolved, error)
	Reset(ctx context.Context, tx pgx.Tx, at ScopeRef, key string) error
	SetLock(ctx context.Context, tx pgx.Tx, at ScopeRef, key string, locked bool) error
	DeleteScope(ctx context.Context, tx pgx.Tx, scopeType string, scopeID uuid.UUID) error // offboarding hook (01)
}
type SetOpts struct{ ExpectedVersion *int; Locked *bool; Origin event.Origin }

// Terminology
type Terms interface {
	Term(ctx context.Context, ws uuid.UUID, lang string, key string, plural bool) string // fallback chain 6.12
	All(ctx context.Context, ws uuid.UUID, lang string) map[string]TermPair
}

// Branding
type BrandingResolver interface {
	Effective(ctx context.Context, ws uuid.UUID) (BrandingEffective, error) // workspace attr else instance attr else code default
}
func ResolveHost(ctx context.Context, host string) (ws uuid.UUID, purpose string, ok bool) // wraps resolve_custom_domain()

// Draft / publish framework
type Domain string // workflow fields roles rules blueprint
type DomainAdapter interface {
	Domain() Domain
	Snapshot(ctx context.Context, tx pgx.Tx, ws uuid.UUID, subject *uuid.UUID) (doc json.RawMessage, baseVersion int, err error)
	Validate(ctx context.Context, tx pgx.Tx, ws uuid.UUID, subject *uuid.UUID, doc json.RawMessage) (Validation, error)
	Apply(ctx context.Context, tx pgx.Tx, ws uuid.UUID, subject *uuid.UUID, live, proposed json.RawMessage, o ApplyOpts) (ApplyEffects, error) // runs inside publish tx
	EditAtom(subject *uuid.UUID) (atom string, scope ScopeRef)    // e.g. "workflow.edit"
	PublishAtom(subject *uuid.UUID) (atom string, scope ScopeRef) // e.g. "workflow.publish"
	Rebase(live, base, draft json.RawMessage) (merged json.RawMessage, conflicts []Conflict) // three-way; nil = default JSON merge
}
func RegisterAdapter(a DomainAdapter) // called from each domain's init()
type Drafts interface {
	Open(ctx context.Context, d Domain, subject *uuid.UUID) (Draft, error)          // returns existing open draft or creates from live
	Get(ctx context.Context, id uuid.UUID) (Draft, error)
	Update(ctx context.Context, id uuid.UUID, doc json.RawMessage, expectedVersion int) (Draft, error)
	Validate(ctx context.Context, id uuid.UUID) (Validation, error)
	Rebase(ctx context.Context, id uuid.UUID) (Draft, []Conflict, error)
	Publish(ctx context.Context, id uuid.UUID, o PublishOpts) (ConfigVersion, error) // PublishOpts{Comment string, Resolutions []Resolution}
	Discard(ctx context.Context, id uuid.UUID) error
	// Below draft_publish entitlement: one call, no persisted draft visible to the user.
	PublishDirect(ctx context.Context, d Domain, subject *uuid.UUID, doc json.RawMessage, o PublishOpts) (ConfigVersion, error)
}
type Versions interface {
	List(ctx context.Context, d Domain, subject *uuid.UUID, page Page) ([]ConfigVersion, PageInfo, error)
	Diff(ctx context.Context, id uuid.UUID) (json.RawMessage /*RFC 6902*/, error)
	Restore(ctx context.Context, id uuid.UUID) (Draft, error) // opens a draft from the old snapshot (4.4)
}

// Blueprints: part appliers registered by domains (see 8.3)
type PartApplier interface {
	Part() string // issue_types workflows fields roles terminology notifications templates rules settings sla dashboards project_templates document_templates dashboard_templates system_views security_levels team_template
	Plan(ctx context.Context, tx pgx.Tx, ws uuid.UUID, content json.RawMessage, in PlanInput) ([]MergeItem, error)
	Apply(ctx context.Context, tx pgx.Tx, ws uuid.UUID, items []MergeItem, in ApplyInput) error
	Export(ctx context.Context, tx pgx.Tx, ws uuid.UUID, sel ExportSelection) (json.RawMessage, error)
	Order() int // application order (8.3)
}
func RegisterPartApplier(p PartApplier)

// Teams service (used by 02 for key lock, by 01 for visibility)
type Teams interface {
	Get(ctx context.Context, id uuid.UUID) (Team, error)
	ResolveKey(ctx context.Context, key string) (teamID uuid.UUID, canonicalKey string, viaAlias bool, err error) // teams.key else team_key_aliases
	LockKey(ctx context.Context, tx pgx.Tx, ws, team uuid.UUID) error // called by 02 on first issue creation (sets key_locked_at once)
	Ancestors(ctx context.Context, ws, team uuid.UUID) ([]uuid.UUID, error) // from team_closure
}
```
### 2.3 Provided (events, REST, store)
- REST: section 4. Events: section 5 (all in catalogue). Sync-store entities: `workspace`, `team`, `terminology`, `branding_effective`, `regional`, `setting_value`, `config_epochs` (section 9.3).
- Realtime channel `workspace.config_changed {epochs}` (06 outbox topic) consumed by UI to refetch changed kinds.

## 3. Data

### 3.1 Tables used (owner file + section)
| Table | Owner | F03 access |
|---|---|---|
| `workspaces` | 01 3.1 | R/W (name, slug, status via lifecycle, `security_policy`) |
| `teams`, `team_closure`, `team_key_aliases`, `team_members` | 01 3.12-3.14 | R/W teams service; `team_members` read only here (F01 owns member CRUD) |
| `terminology`, `workspace_regional`, `workspace_languages`, `languages` | 03 3.19, 3.26-3.28 | R/W (`languages` read-only) |
| `branding`, `custom_domains` | 03 3.24-3.25 | R/W |
| `blueprints`, `blueprint_versions`, `blueprint_trusted_keys`, `workspace_blueprint_applications` | 03 3.20-3.23 | R/W (trusted keys read-only) |
| `setting_defs`, `settings`, `config_epochs` | 03 3.29-3.31 | R/W |
| `config_drafts`, `config_versions` | 03 3.32-3.33 | R/W |
| `workspace_plans`, `plans`, `plan_entitlements`, `workspace_entitlement_overrides`, `usage_counters`, `usage_events` | 06 13 | read-only |
| `audit_log`, `outbox`, `jobs` | 06 | via kit |

### 3.2 Requests (never redefine others' tables)
| To | Request | Reason |
|---|---|---|
| 03 (own registry) | Register in `setting_defs` the keys `team.inherit.workflow`, `team.inherit.cycles`, `team.inherit.labels`, `team.inherit.templates`, `team.inherit.sla`, `team.inherit.access` (type bool, default true, scopes `team`, `lockable=false`, no `inherit_group`). Reconciles D-wfc-6 with 01 3.12.1 (01 is authoritative: no `teams.inherit_flags`; see D-F03-1) | sub-team inheritance toggles |
| 03 | Registry keys for team-tab settings not yet listed: `triage.default_assignee_id` (uuid_ref, W,T), `triage.who_can_triage` (json role/group ids, W,T), `triage.snooze_options_days` (json int[], W,T), `defaults.assignee_id`, `defaults.priority`, `defaults.label_ids`, `git.branch_format` (string default `{key}-{slug}`), `git.auto_link_by_key` (bool true), `git.status_map` (json), `notifications.team_defaults` is owned by 06 prefs (link only). Each with `inherit_group` as in table 9.5 | Team tabs Triage/Defaults/Git in `ui/admin-teams.md` need keys |
| 01 | `teams.sort_key` unique per `(workspace_id, parent_team_id)` not required; add index hint only | reorder |
| 01 | Expose DB function `teams_subtree(ws, team)` or use `team_closure` (preferred, no request) | |
| 03 | `blueprints.workspace_id NULL` rows seeded by migration for built-ins, plus instance-bootstrap blueprint (`bootstrap.blueprint`) | deployment bootstrap |
| 06 | Job kinds: `config.domain_verify_poll`, `config.team_archive_move`, `config.blueprint_update_check` (timer emits `blueprint.update_available`), `config.versions_prune`, `config.drafts_purge` | Registry contributions |
| 06 | Entitlement keys used here that must exist in `feature_registry`: `private_teams`, `teams.max`, `sub_teams.max_depth`, `email_branding`, `blueprint_custom`, `blueprint_share`, `custom_domain`, `custom_branding`, `terminology`, `draft_publish` (all listed in 06 24.1/catalogue 1.7). No new keys | |
New columns requested: none. New indexes requested: `settings (workspace_id, scope_type, scope_id)` (exists in 03), `config_drafts (workspace_id, domain, subject_id) WHERE status IN ('open','publishing','conflicted')` (exists). F03 adds only a **query** `team_closure` descendant check; no schema.

### 3.3 Migration ordering
03 migrations 0001 (languages, setting_defs, config_epochs), 0008 (terminology, regional, languages, domains, branding), 0009 (settings), 0010 (drafts, versions), 0011 (blueprints) must be merged before F03 code runs. 01 `0008_teams` precedes 03 0002 FK. F03 itself ships **no DDL**; it ships seeds only: `db/migrations/wfc/0015_f03_registry_keys.sql` (registry rows above), `0016_builtin_blueprints.sql` (loaded from `internal/config/blueprints/builtin/*.json`, checksum + product signature).

## 4. API contract

Conventions: `/v1`, problem+json errors (12 section 7), keyset pagination for lists, `Idempotency-Key` honoured 24 h on every POST/PUT/PATCH, `expected_version` on aggregates (409 `conflict` with current object), `entitlement_required` (402/403 with `feature`), `setting_locked` (409), `gate_failed` is never returned by F03 (no gates here; PATCH of workflow/field drafts is owned by those features). Rate-limit cost points: read 1, write 5, preview 20, import 50, export 20, apply/publish 100, verify-domain 5 (max one per 10 s per domain, `ratelimited`). Permission atoms are in `x-permission`, entitlement in `x-entitlement`.

### 4.1 Prose summary
| Method + path | Atom | Entitlement |
|---|---|---|
| `POST /v1/workspaces` | `instance.workspace.manage` (instance super admin only); an authenticated user only when instance flag `workspaces.self_service_create` is on (default off) | plan from host |
| `GET /v1/workspace` | `workspace.read` | core |
| `PATCH /v1/workspace` | `workspace.settings.edit` | core |
| `POST /v1/workspace/transfer-ownership` | `workspace.owner.transfer` | core (delegates to 01 `members.TransferOwnership`) |
| `DELETE /v1/workspace`, `POST /v1/workspace/cancel-deletion` | `workspace.delete` | core |
| `GET/PUT /v1/workspace/terminology` | `workspace.read` / `workspace.terminology.manage` | terminology (all plans, RULE-21) |
| `GET/PUT /v1/workspace/branding` | `workspace.read` / `workspace.branding.manage` | custom_branding, email_branding |
| `GET/POST/DELETE /v1/workspace/domains`, `POST /v1/workspace/domains/verify` | `workspace.domain.manage` | custom_domain |
| `GET/PUT /v1/workspace/regional` | `workspace.read` / `workspace.regional.manage` (+ `sla.calendar.manage` for business hours section) | core |
| `GET/PUT /v1/workspace/security-policy` | `security_policy.read` / `security_policy.manage` | core (+`ip_allowlist` for that block) |
| `GET /v1/workspace/usage` | `plan.usage.read` | core |
| `GET /v1/settings/defs` | `workspace.read` | core |
| `GET /v1/workspace/settings`, `PUT/DELETE /v1/workspace/settings/{key}` | `workspace.settings.edit` (read: `workspace.read`), lock needs `workspace.settings.lock` | per key `feature_key` |
| teams CRUD, settings, archive, reparent | see contract | `private_teams`, `teams.max`, `sub_teams.max_depth` |
| blueprints | see contract | `blueprint_custom`, `blueprint_share` |
| `/v1/config/drafts`, `/v1/config/versions` | domain atoms + `config.version.read` | `draft_publish` (below Plus: direct publish, no drafts API) |

### 4.2 `contract/config.yaml` (OpenAPI 3.1 fragment, content of the file)
```yaml
openapi: 3.1.0
info: { title: Draqen config module (F03), version: 0.1.0 }
servers: [{ url: /v1 }]
tags:
  - { name: workspace }
  - { name: teams }
  - { name: settings }
  - { name: blueprints }
  - { name: config-drafts }
paths:
  /workspaces:
    post:
      tags: [workspace]
      operationId: createWorkspace
      summary: Create a workspace and apply a blueprint (no workspace context required)
      x-permission: "instance.workspace.manage (instance super admin); flag workspaces.self_service_create (default OFF) would additionally allow authenticated users"
      x-rate-cost: 100
      parameters: [{ $ref: '#/components/parameters/IdempotencyKey' }]
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/WorkspaceCreate' }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/WorkspaceCreated' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '409': { $ref: '#/components/responses/Conflict' }
        '429': { $ref: '#/components/responses/RateLimited' }
  /workspace:
    get:
      tags: [workspace]
      operationId: getWorkspace
      x-permission: workspace.read
      x-rate-cost: 1
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Workspace' } } } }
        '401': { $ref: '#/components/responses/Unauthenticated' }
        '403': { $ref: '#/components/responses/Forbidden' }
    patch:
      tags: [workspace]
      operationId: updateWorkspace
      x-permission: workspace.settings.edit
      x-rate-cost: 5
      x-events: [workspace.updated]
      parameters: [{ $ref: '#/components/parameters/IdempotencyKey' }]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/WorkspacePatch' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Workspace' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '403': { $ref: '#/components/responses/Forbidden' }
        '409': { $ref: '#/components/responses/Conflict' }
    delete:
      tags: [workspace]
      operationId: requestWorkspaceDeletion
      x-permission: workspace.delete
      x-events: [workspace.delete_requested]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [confirm_slug], properties: { confirm_slug: { type: string }, reason: { type: string, maxLength: 500 } } } } }
      responses:
        '202': { description: Deletion scheduled, content: { application/json: { schema: { type: object, properties: { grace_until: { type: string, format: date-time } } } } } }
        '403': { $ref: '#/components/responses/Forbidden' }
        '422': { $ref: '#/components/responses/Validation' }
  /workspace/cancel-deletion:
    post:
      tags: [workspace]
      operationId: cancelWorkspaceDeletion
      x-permission: workspace.delete
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Workspace' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
  /workspace/transfer-ownership:
    post:
      tags: [workspace]
      operationId: transferOwnership
      x-permission: workspace.owner.transfer
      x-events: [member.ownership_transferred]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [to_user_id], properties: { to_user_id: { type: string, format: uuid } } } } }
      responses:
        '200': { description: OK }
        '403': { $ref: '#/components/responses/Forbidden' }
        '409': { $ref: '#/components/responses/Conflict' }
  /workspace/terminology:
    get:
      tags: [workspace]
      operationId: getTerminology
      x-permission: workspace.read
      parameters:
        - { name: language, in: query, schema: { type: string }, description: "omit = all enabled languages" }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Terminology' } } } }
    put:
      tags: [workspace]
      operationId: putTerminology
      x-permission: workspace.terminology.manage
      x-entitlement: terminology
      x-events: [terminology.updated]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/TerminologyPut' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Terminology' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /workspace/branding:
    get:
      tags: [workspace]
      operationId: getBranding
      x-permission: workspace.read
      parameters: [{ name: view, in: query, schema: { enum: [effective, workspace, instance], default: effective } }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Branding' } } } }
    put:
      tags: [workspace]
      operationId: putBranding
      x-permission: workspace.branding.manage
      x-entitlement: custom_branding
      x-events: [branding.updated]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/BrandingPut' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Branding' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '409': { $ref: '#/components/responses/Conflict' }
  /workspace/domains:
    get:
      tags: [workspace]
      operationId: listDomains
      x-permission: workspace.domain.manage
      responses:
        '200': { description: OK, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/CustomDomain' } } } } } } }
    post:
      tags: [workspace]
      operationId: addDomain
      x-permission: workspace.domain.manage
      x-entitlement: custom_domain
      x-events: [workspace_domain.added]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [hostname]
              properties:
                hostname: { type: string, maxLength: 253 }
                purpose: { enum: [app, customer_links, email], default: customer_links }
                verification_method: { enum: [txt, cname], default: txt }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/CustomDomain' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /workspace/domains/verify:
    post:
      tags: [workspace]
      operationId: verifyDomain
      x-permission: workspace.domain.manage
      x-rate-cost: 5
      x-events: [workspace_domain.verified, workspace_domain.activated]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [domain_id], properties: { domain_id: { type: string, format: uuid } } } } }
      responses:
        '200': { description: Current status after one check, content: { application/json: { schema: { $ref: '#/components/schemas/CustomDomain' } } } }
        '429': { $ref: '#/components/responses/RateLimited' }
  /workspace/domains/{id}:
    delete:
      tags: [workspace]
      operationId: removeDomain
      x-permission: workspace.domain.manage
      x-events: [workspace_domain.removed]
      parameters: [{ $ref: '#/components/parameters/Id' }]
      responses:
        '204': { description: Removed }
        '404': { $ref: '#/components/responses/NotFound' }
  /workspace/regional:
    get:
      tags: [workspace]
      operationId: getRegional
      x-permission: workspace.read
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Regional' } } } }
    put:
      tags: [workspace]
      operationId: putRegional
      x-permission: workspace.regional.manage
      x-events: [regional.updated]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/RegionalPut' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Regional' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '409': { $ref: '#/components/responses/Conflict' }
  /workspace/security-policy:
    get:
      tags: [workspace]
      operationId: getSecurityPolicy
      x-permission: security_policy.read
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SecurityPolicyDoc' } } } }
    put:
      tags: [workspace]
      operationId: putSecurityPolicy
      x-permission: security_policy.manage
      x-events: [security_policy.updated]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/SecurityPolicyDoc' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SecurityPolicyDoc' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '409': { description: "conflict, or lockout_risk when the change would lock out the acting admin" , content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /workspace/usage:
    get:
      tags: [workspace]
      operationId: getUsage
      x-permission: plan.usage.read
      parameters: [{ name: period, in: query, schema: { type: string, pattern: '^\d{4}-\d{2}$' }, description: "default current month UTC" }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/PlanUsage' } } } }
  /settings/defs:
    get:
      tags: [settings]
      operationId: listSettingDefs
      x-permission: workspace.read
      parameters:
        - { name: category, in: query, schema: { type: string } }
        - { name: scope, in: query, schema: { enum: [workspace, team, role, user] } }
        - { name: q, in: query, schema: { type: string }, description: "key or i18n label contains" }
      responses:
        '200': { description: OK, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/SettingDef' } } } } } } }
  /workspace/settings:
    get:
      tags: [settings]
      operationId: getWorkspaceSettings
      x-permission: workspace.read
      parameters: [{ $ref: '#/components/parameters/SettingCategory' }, { $ref: '#/components/parameters/SettingKeys' }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValues' } } } }
  /workspace/settings/{key}:
    parameters: [{ $ref: '#/components/parameters/SettingKey' }]
    put:
      tags: [settings]
      operationId: putWorkspaceSetting
      x-permission: "workspace.settings.edit (lock flag: workspace.settings.lock)"
      x-events: [setting.updated, setting.locked, setting.unlocked]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/SettingWrite' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValue' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '404': { $ref: '#/components/responses/NotFound' }
        '409': { $ref: '#/components/responses/Conflict' }
    delete:
      tags: [settings]
      operationId: resetWorkspaceSetting
      x-permission: workspace.settings.edit
      x-events: [setting.updated]
      responses:
        '200': { description: Reset to inherited/default, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValue' } } } }
  /teams:
    get:
      tags: [teams]
      operationId: listTeams
      x-permission: team.read
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: include_private, in: query, schema: { type: boolean }, description: "needs team.private.view_all" }
        - { name: include_archived, in: query, schema: { type: boolean } }
        - { name: parent_team_id, in: query, schema: { type: string, format: uuid } }
        - { name: tree, in: query, schema: { type: boolean }, description: "nodes carry depth and are ordered root-first by sort_key" }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/TeamPage' } } } }
    post:
      tags: [teams]
      operationId: createTeam
      x-permission: team.create
      x-entitlement: "teams.max; private_teams when is_private; sub_teams.max_depth when parent_team_id"
      x-events: [team.created]
      parameters: [{ $ref: '#/components/parameters/IdempotencyKey' }]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/TeamCreate' } } }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Team' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '409': { $ref: '#/components/responses/Conflict' }
  /teams/{id}:
    parameters: [{ $ref: '#/components/parameters/Id' }]
    get:
      tags: [teams]
      operationId: getTeam
      x-permission: team.read
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Team' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
    patch:
      tags: [teams]
      operationId: updateTeam
      x-permission: "team.edit; key -> team.key.change; parent_team_id -> team.reparent"
      x-events: [team.updated, team.key_changed, team.reparented, team.visibility_changed]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/TeamPatch' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Team' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '409': { description: "conflict | key_change_requires_confirmation | key_taken | reparent_cycle | max_depth", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    delete:
      tags: [teams]
      operationId: deleteTeam
      summary: Soft delete a team that has no issues (issue count must be 0)
      x-permission: team.archive
      x-events: [team.deleted]
      responses:
        '204': { description: Deleted }
        '409': { description: team_has_issues, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /teams/{id}/key-impact:
    get:
      tags: [teams]
      operationId: teamKeyImpact
      x-permission: team.key.change
      parameters:
        - { $ref: '#/components/parameters/Id' }
        - { name: key, in: query, required: true, schema: { type: string, pattern: '^[A-Z][A-Z0-9]{1,9}$' } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/KeyImpact' } } } }
  /teams/{id}/reparent-preview:
    get:
      tags: [teams]
      operationId: teamReparentPreview
      x-permission: team.reparent
      parameters:
        - { $ref: '#/components/parameters/Id' }
        - { name: new_parent_id, in: query, schema: { type: string, format: uuid }, description: "omit = make root" }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ReparentPreview' } } } }
        '409': { description: reparent_cycle | max_depth | private_parent_mismatch, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /teams/{id}/archive:
    post:
      tags: [teams]
      operationId: archiveTeam
      x-permission: team.archive
      x-events: [team.archived]
      parameters: [{ $ref: '#/components/parameters/Id' }, { $ref: '#/components/parameters/IdempotencyKey' }]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/TeamArchive' } } }
      responses:
        '202': { description: Archived; issue move runs as a job, content: { application/json: { schema: { type: object, properties: { team: { $ref: '#/components/schemas/Team' }, job_id: { type: [string, 'null'], format: uuid } } } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '409': { description: archive_blocked (has non-archived sub-teams, or target invalid), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /teams/{id}/restore:
    post:
      tags: [teams]
      operationId: restoreTeam
      x-permission: team.archive
      x-events: [team.restored]
      parameters: [{ $ref: '#/components/parameters/Id' }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Team' } } } }
  /teams/{id}/settings:
    parameters: [{ $ref: '#/components/parameters/Id' }]
    get:
      tags: [teams, settings]
      operationId: getTeamSettings
      x-permission: team.settings.read
      parameters: [{ $ref: '#/components/parameters/SettingCategory' }, { $ref: '#/components/parameters/SettingKeys' }]
      responses:
        '200': { description: Effective value + source + lock per key, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValues' } } } }
    patch:
      tags: [teams, settings]
      operationId: patchTeamSettings
      summary: Batch write; atom per key category (RULE-14); all-or-nothing
      x-permission: "team.settings.<area>.edit per key"
      x-events: [setting.updated, setting.locked, setting.unlocked]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [changes]
              properties:
                changes:
                  type: array
                  maxItems: 50
                  items:
                    type: object
                    required: [key]
                    properties:
                      key: { type: string }
                      value: { description: "omit with reset=true" }
                      reset: { type: boolean }
                      locked: { type: boolean }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValues' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '403': { $ref: '#/components/responses/Forbidden' }
        '409': { description: setting_locked | conflict, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /teams/{id}/settings/{key}:
    parameters: [{ $ref: '#/components/parameters/Id' }, { $ref: '#/components/parameters/SettingKey' }]
    put:
      tags: [teams, settings]
      operationId: putTeamSetting
      x-permission: "team.settings.<area>.edit; lock flag needs workspace.settings.lock"
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/SettingWrite' } } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValue' } } } }
        '409': { description: setting_locked, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    delete:
      tags: [teams, settings]
      operationId: resetTeamSetting
      x-permission: "team.settings.<area>.edit"
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/SettingValue' } } } }
  /blueprints:
    get:
      tags: [blueprints]
      operationId: listBlueprints
      x-permission: blueprint.read
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: source, in: query, schema: { enum: [builtin, custom, imported, registry] } }
        - { name: include_archived, in: query, schema: { type: boolean } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintPage' } } } }
    post:
      tags: [blueprints]
      operationId: createBlueprint
      summary: Save current workspace/team configuration as a custom blueprint (new key = v1, existing custom key = new version)
      x-permission: blueprint.manage
      x-entitlement: blueprint_custom
      x-events: [blueprint.created]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintCreate' } } }
      responses:
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/Blueprint' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /blueprints/import:
    post:
      tags: [blueprints]
      operationId: importBlueprint
      x-permission: blueprint.import
      x-entitlement: blueprint_share
      x-rate-cost: 50
      x-events: [blueprint.imported]
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/BlueprintImport' }
          multipart/form-data:
            schema: { type: object, properties: { file: { type: string, format: binary }, accept_unverified: { type: boolean } }, required: [file] }
      responses:
        '201': { description: Stored as imported blueprint (not applied), content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintImportResult' } } } }
        '400': { description: "package_invalid | checksum_mismatch | signature_invalid | forbidden_content | too_large", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '409': { description: unverified_requires_confirmation | signature_required, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /blueprints/{id}:
    parameters: [{ $ref: '#/components/parameters/Id' }]
    get:
      tags: [blueprints]
      operationId: getBlueprint
      x-permission: blueprint.read
      parameters: [{ name: version, in: query, schema: { type: integer } }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Blueprint' } } } }
    delete:
      tags: [blueprints]
      operationId: archiveBlueprint
      summary: Archive a custom/imported blueprint (built-ins cannot be archived)
      x-permission: blueprint.manage
      x-events: [blueprint.archived]
      responses:
        '204': { description: Archived }
        '409': { $ref: '#/components/responses/Conflict' }
  /blueprints/{id}/export:
    get:
      tags: [blueprints]
      operationId: exportBlueprint
      x-permission: blueprint.export
      x-entitlement: blueprint_share
      x-rate-cost: 20
      x-events: [blueprint.exported]
      parameters:
        - { $ref: '#/components/parameters/Id' }
        - { name: version, in: query, schema: { type: integer } }
        - { name: sign, in: query, schema: { type: boolean, default: true }, description: "instance signing key if configured" }
      responses:
        '200':
          description: Package (.draqen-blueprint.json)
          headers: { Content-Disposition: { schema: { type: string } }, ETag: { schema: { type: string } } }
          content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintPackage' } } }
  /blueprints/{id}/preview-apply:
    post:
      tags: [blueprints]
      operationId: previewApplyBlueprint
      x-permission: blueprint.apply
      x-rate-cost: 20
      parameters: [{ $ref: '#/components/parameters/Id' }]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintApplyRequest' } } }
      responses:
        '200': { description: Merge report; stores application row status=previewed, content: { application/json: { schema: { $ref: '#/components/schemas/MergeReport' } } } }
        '400': { $ref: '#/components/responses/Validation' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /blueprints/{id}/apply:
    post:
      tags: [blueprints]
      operationId: applyBlueprint
      summary: "Additive apply. With draft_publish: creates blueprint draft (status=draft) unless publish=true. Below Plus: applies at once."
      x-permission: blueprint.apply
      x-rate-cost: 100
      x-events: [blueprint.applied, blueprint.apply_failed, config_version.published]
      parameters: [{ $ref: '#/components/parameters/Id' }, { $ref: '#/components/parameters/IdempotencyKey' }]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintApplyRequest' } } }
      responses:
        '200': { description: Applied or drafted, content: { application/json: { schema: { $ref: '#/components/schemas/BlueprintApplyResult' } } } }
        '409': { description: preview_stale (workspace config changed since preview) | conflict, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { description: apply_failed with merge_report, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /blueprints/{id}/versions:
    get:
      tags: [blueprints]
      operationId: listBlueprintVersions
      x-permission: blueprint.read
      parameters: [{ $ref: '#/components/parameters/Id' }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/BlueprintVersion' } } } } } } }
  /config/drafts:
    get:
      tags: [config-drafts]
      operationId: listConfigDrafts
      x-permission: config.version.read
      x-entitlement: draft_publish
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: domain, in: query, schema: { enum: [workflow, fields, roles, rules, blueprint] } }
        - { name: status, in: query, schema: { enum: [open, publishing, published, discarded, conflicted] } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigDraftPage' } } } }
    post:
      tags: [config-drafts]
      operationId: openConfigDraft
      summary: Open (or return the existing open) draft for a subject
      x-permission: "adapter.EditAtom(subject)"
      x-entitlement: draft_publish
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [domain], properties: { domain: { enum: [workflow, fields, roles, rules] }, subject_id: { type: [string, 'null'], format: uuid }, title: { type: string } } } } }
      responses:
        '200': { description: Existing open draft, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigDraft' } } } }
        '201': { description: Created, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigDraft' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /config/drafts/{id}:
    parameters: [{ $ref: '#/components/parameters/Id' }]
    get:
      tags: [config-drafts]
      operationId: getConfigDraft
      x-permission: config.version.read
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigDraft' } } } }
    patch:
      tags: [config-drafts]
      operationId: updateConfigDraft
      summary: Replace document (or apply RFC 6902 patch). expected_version required.
      x-permission: "adapter.EditAtom(subject)"
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version]
              properties:
                expected_version: { type: integer }
                title: { type: string }
                document: { type: object }
                patch: { type: array, items: { type: object } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigDraft' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        '413': { description: draft_too_large (5 MB), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    delete:
      tags: [config-drafts]
      operationId: discardConfigDraft
      x-permission: "adapter.EditAtom(subject)"
      x-events: [config_draft.discarded]
      responses:
        '204': { description: Discarded }
  /config/drafts/{id}/validate:
    post:
      tags: [config-drafts]
      operationId: validateConfigDraft
      x-permission: "adapter.EditAtom(subject)"
      x-rate-cost: 20
      parameters: [{ $ref: '#/components/parameters/Id' }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Validation' } } } }
  /config/drafts/{id}/rebase:
    post:
      tags: [config-drafts]
      operationId: rebaseConfigDraft
      x-permission: "adapter.EditAtom(subject)"
      parameters: [{ $ref: '#/components/parameters/Id' }]
      responses:
        '200': { description: Draft rebased onto live; conflicts listed, content: { application/json: { schema: { type: object, properties: { draft: { $ref: '#/components/schemas/ConfigDraft' }, conflicts: { type: array, items: { $ref: '#/components/schemas/Conflict' } } } } } } }
  /config/drafts/{id}/publish:
    post:
      tags: [config-drafts]
      operationId: publishConfigDraft
      x-permission: "adapter.PublishAtom(subject)"
      x-rate-cost: 100
      x-events: [config_version.published]
      parameters: [{ $ref: '#/components/parameters/Id' }, { $ref: '#/components/parameters/IdempotencyKey' }]
      requestBody:
        content: { application/json: { schema: { type: object, properties: { comment: { type: string, maxLength: 500 }, resolutions: { type: array, items: { type: object, required: [code, option], properties: { code: { type: string }, option: { type: string }, params: { type: object } } } } } } } }
      responses:
        '200': { description: Published version, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigVersion' } } } }
        '409': { description: "draft_conflicted (live version moved; call rebase)", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { description: "validation_failed with Validation in extensions.validation", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /config/versions:
    get:
      tags: [config-drafts]
      operationId: listConfigVersions
      x-permission: config.version.read
      x-entitlement: draft_publish
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: domain, in: query, required: true, schema: { enum: [workflow, fields, roles, rules] } }
        - { name: subject_id, in: query, schema: { type: string, format: uuid } }
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigVersionPage' } } } }
  /config/versions/{id}:
    get:
      tags: [config-drafts]
      operationId: getConfigVersion
      x-permission: config.version.read
      parameters: [{ $ref: '#/components/parameters/Id' }, { name: include, in: query, schema: { enum: [snapshot, diff] } }]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigVersion' } } } }
  /config/versions/{id}/restore:
    post:
      tags: [config-drafts]
      operationId: restoreConfigVersion
      summary: Opens a draft from the old snapshot (publish creates version n+1, source=restore)
      x-permission: config.version.restore
      x-events: [config_version.restored]
      parameters: [{ $ref: '#/components/parameters/Id' }]
      responses:
        '201': { description: Draft created, content: { application/json: { schema: { $ref: '#/components/schemas/ConfigDraft' } } } }
        '409': { description: restore_blocked (e.g. deleted status cannot be revived), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
components:
  parameters:
    Id: { name: id, in: path, required: true, schema: { type: string, format: uuid } }
    IdempotencyKey: { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 128 } }
    First: { name: first, in: query, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, schema: { type: string } }
    SettingKey: { name: key, in: path, required: true, schema: { type: string, pattern: '^[a-z][a-z0-9_.]*$' } }
    SettingCategory: { name: category, in: query, schema: { type: string } }
    SettingKeys: { name: keys, in: query, schema: { type: string }, description: "comma separated, max 100" }
  responses:
    Validation: { description: validation_failed, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Unauthenticated: { description: unauthenticated, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Forbidden: { description: forbidden, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    NotFound: { description: not_found, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Conflict: { description: "conflict (current object in extensions.current)", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    EntitlementRequired: { description: "entitlement_required (extensions.feature)", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    RateLimited: { description: ratelimited, headers: { Retry-After: { schema: { type: integer } } }, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { type: object, properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
        extensions: { type: object, additionalProperties: true }
    PageInfo:
      type: object
      properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, 'null'] }, end_cursor: { type: [string, 'null'] } }
    Workspace:
      type: object
      required: [id, slug, name, status, mode, version, plan_key]
      properties:
        id: { type: string, format: uuid }
        slug: { type: string, pattern: '^[a-z0-9][a-z0-9-]{1,38}$' }
        name: { type: string, minLength: 1, maxLength: 80 }
        status: { enum: [active, suspended, pending_deletion, deleted] }
        mode: { enum: [single_company, cross_company] }
        plan_key: { type: string }
        blueprint: { type: [object, 'null'], properties: { key: { type: string }, version: { type: integer }, newer_version_available: { type: boolean } } }
        deletion_grace_until: { type: [string, 'null'], format: date-time }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
        archived_at: { type: [string, 'null'], format: date-time }
    WorkspaceCreate:
      type: object
      required: [name, slug]
      properties:
        name: { type: string, minLength: 1, maxLength: 80 }
        slug: { type: string, pattern: '^[a-z0-9][a-z0-9-]{1,38}$' }
        blueprint_key: { type: string, default: software-team }
        blueprint_package: { $ref: '#/components/schemas/BlueprintPackage' }
        language: { type: string, default: en }
        timezone: { type: string, default: UTC }
        first_team: { type: object, properties: { key: { type: string }, name: { type: string } } }
    WorkspaceCreated:
      type: object
      properties: { workspace: { $ref: '#/components/schemas/Workspace' }, application: { $ref: '#/components/schemas/BlueprintApplyResult' } }
    WorkspacePatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        name: { type: string, minLength: 1, maxLength: 80 }
        slug: { type: string, pattern: '^[a-z0-9][a-z0-9-]{1,38}$' }
        confirm_slug_change: { type: boolean, description: "required when slug changes (old URLs stop resolving)" }
    TermPair:
      type: object
      required: [singular, plural]
      properties:
        singular: { type: string, minLength: 1, maxLength: 60 }
        plural: { type: string, minLength: 1, maxLength: 60 }
        forms: { type: [object, 'null'] }
    Terminology:
      type: object
      properties:
        epoch: { type: integer }
        terms:
          type: array
          items:
            type: object
            required: [term_key, language, singular, plural]
            properties:
              term_key: { enum: [issue, sub_issue, team, project, milestone, cycle, customer, label, component, version, workspace, status, priority, resolution] }
              language: { type: string }
              singular: { type: string }
              plural: { type: string }
              forms: { type: [object, 'null'] }
              is_default: { type: boolean, description: "true = falls back to catalogue" }
    TerminologyPut:
      type: object
      required: [terms]
      properties:
        terms:
          type: array
          maxItems: 420
          items:
            type: object
            required: [term_key, language]
            properties:
              term_key: { type: string }
              language: { type: string }
              singular: { type: [string, 'null'], maxLength: 60 }
              plural: { type: [string, 'null'], maxLength: 60 }
              forms: { type: [object, 'null'] }
    Branding:
      type: object
      properties:
        view: { enum: [effective, workspace, instance] }
        version: { type: integer }
        app_name: { type: [string, 'null'] }
        logo_url: { type: [string, 'null'] }
        logo_dark_url: { type: [string, 'null'] }
        favicon_url: { type: [string, 'null'] }
        accent_color: { type: [string, 'null'], pattern: '^#[0-9A-Fa-f]{6}$' }
        tokens: { type: [object, 'null'] }
        allow_follow_host_theme: { type: [boolean, 'null'] }
        email_templates: { type: [object, 'null'] }
        footer_i18n: { type: [object, 'null'] }
        legal_i18n: { type: [object, 'null'] }
        contrast_report: { type: [object, 'null'], properties: { min_ratio: { type: number }, failing: { type: array, items: { type: object } } } }
        sources: { type: object, additionalProperties: { enum: [workspace, instance, default] }, description: "per attribute (effective view only)" }
    BrandingPut:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        app_name: { type: [string, 'null'], maxLength: 60 }
        logo_file_id: { type: [string, 'null'], format: uuid }
        logo_dark_file_id: { type: [string, 'null'], format: uuid }
        favicon_file_id: { type: [string, 'null'], format: uuid }
        accent_color: { type: [string, 'null'] }
        tokens: { type: [object, 'null'] }
        allow_follow_host_theme: { type: [boolean, 'null'] }
        email_templates: { type: [object, 'null'] }
        footer_i18n: { type: [object, 'null'] }
        legal_i18n: { type: [object, 'null'] }
      description: "null clears the workspace override (inherit); absent = unchanged"
    CustomDomain:
      type: object
      properties:
        id: { type: string, format: uuid }
        hostname: { type: string }
        purpose: { enum: [app, customer_links, email] }
        verification_method: { enum: [txt, cname] }
        instructions: { type: object, properties: { record_type: { type: string }, name: { type: string }, value: { type: string } } }
        status: { enum: [pending, verified, cert_pending, active, failed, disabled] }
        failure_reason: { type: [string, 'null'] }
        last_check_at: { type: [string, 'null'], format: date-time }
        verified_at: { type: [string, 'null'], format: date-time }
        cors_allowed: { type: boolean }
    Regional:
      type: object
      properties:
        version: { type: integer }
        default_language: { type: string }
        languages: { type: array, items: { type: object, properties: { code: { type: string }, name_native: { type: string }, rtl: { type: boolean }, is_enabled: { type: boolean }, completeness_pct: { type: integer }, sort_key: { type: string } } } }
        timezone: { type: string }
        formats: { type: object, properties: { v: { type: integer }, date: { enum: [locale, YYYY-MM-DD, DD/MM/YYYY, MM/DD/YYYY] }, time: { enum: [locale, 12h, 24h] }, number_locale: { type: string }, datetime_pattern: { type: [string, 'null'] } } }
        first_weekday: { type: integer, minimum: 0, maximum: 6 }
        working_days: { type: array, items: { type: integer, minimum: 0, maximum: 6 } }
    RegionalPut:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        default_language: { type: string }
        enabled_languages: { type: array, items: { type: string } }
        language_order: { type: array, items: { type: string } }
        timezone: { type: string }
        formats: { type: object }
        first_weekday: { type: integer, minimum: 0, maximum: 6 }
        working_days: { type: array, items: { type: integer, minimum: 0, maximum: 6 }, minItems: 1 }
    SecurityPolicyDoc:
      type: object
      required: [policy, version]
      properties:
        version: { type: integer, description: "workspaces.version" }
        policy: { type: object, description: "security_policy v1, JSON Schema schemas/security_policy.v1.json (owner 01 3.1.1); unknown keys rejected", required: [v], properties: { v: { const: 1 } }, additionalProperties: true }
        locked_by_instance: { type: array, items: { type: string }, description: "policy keys forced by instance config" }
    PlanUsage:
      type: object
      properties:
        plan: { type: object, properties: { key: { type: string }, name: { type: string }, status: { type: string }, source: { type: string }, valid_until: { type: [string, 'null'], format: date-time }, trial_ends_at: { type: [string, 'null'], format: date-time }, seats: { type: [integer, 'null'] }, over_limit_since: { type: [string, 'null'], format: date-time } } }
        period: { type: string }
        limits:
          type: array
          items:
            type: object
            required: [key, kind]
            properties:
              key: { type: string }
              kind: { enum: [limit, quota, boolean, enum] }
              unit: { type: [string, 'null'] }
              limit: { description: "null = unlimited" }
              used: { type: [number, 'null'] }
              pct: { type: [integer, 'null'] }
              source: { enum: [plan, override, license, default] }
              state: { enum: [ok, warning, reached, locked] }
              upgrade_plan: { type: [string, 'null'] }
        features: { type: array, items: { type: object, properties: { key: { type: string }, enabled: { type: boolean }, required_plan: { type: string } } } }
        billing_url: { type: [string, 'null'] }
    SettingDef:
      type: object
      properties:
        key: { type: string }
        category: { type: string }
        value_type: { enum: [bool, int, string, enum, json, uuid_ref] }
        json_schema: { type: object }
        default_value: {}
        scopes: { type: array, items: { enum: [workspace, team, role, user] } }
        inherit_group: { type: [string, 'null'] }
        lockable: { type: boolean }
        feature_key: { type: [string, 'null'] }
        is_sensitive: { type: boolean }
        instance_max: { type: [object, 'null'] }
        label_key: { type: string }
        description_key: { type: string }
    SettingValue:
      type: object
      required: [key, value, source, locked]
      properties:
        key: { type: string }
        value: {}
        source: { type: object, required: [scope], properties: { scope: { enum: [default, instance, workspace, role, team, user] }, id: { type: [string, 'null'], format: uuid }, name: { type: [string, 'null'] } } }
        locked: { type: boolean }
        locked_at: { type: [object, 'null'], properties: { scope: { type: string }, id: { type: [string, 'null'], format: uuid } } }
        inherited: { type: [object, 'null'], properties: { value: {}, source: { type: object } } }
        default: {}
        editable: { type: boolean, description: "caller may write this key at this scope" }
        ignored_overrides: { type: array, items: { type: object, properties: { scope: { type: string }, id: { type: string, format: uuid }, value: {} } } }
        version: { type: [integer, 'null'] }
    SettingValues:
      type: object
      properties:
        epoch: { type: integer }
        values: { type: array, items: { $ref: '#/components/schemas/SettingValue' } }
    SettingWrite:
      type: object
      properties:
        value: {}
        locked: { type: boolean }
        expected_version: { type: integer }
    Team:
      type: object
      required: [id, key, name, is_private, sort_key, version]
      properties:
        id: { type: string, format: uuid }
        key: { type: string, pattern: '^[A-Z][A-Z0-9]{1,9}$' }
        name: { type: string }
        description: "{ type: [string, 'null'] }"
        icon: { type: [string, 'null'] }
        color: { type: [string, 'null'], pattern: '^#[0-9A-Fa-f]{6}$' }
        sort_key: { type: string }
        is_private: { type: boolean }
        parent_team_id: { type: [string, 'null'], format: uuid }
        depth: { type: integer }
        key_locked: { type: boolean }
        previous_keys: { type: array, items: { type: string } }
        member_count: { type: integer }
        issue_count: { type: [integer, 'null'], description: "only with permission team.settings.read" }
        default_workflow_id: { type: [string, 'null'], format: uuid }
        inherit: { type: object, properties: { workflow: { type: boolean }, cycles: { type: boolean }, labels: { type: boolean }, templates: { type: boolean }, sla: { type: boolean }, access: { type: boolean } } }
        archived_at: { type: [string, 'null'], format: date-time }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
    TeamPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Team' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    TeamCreate:
      type: object
      required: [key, name]
      properties:
        key: { type: string, pattern: '^[A-Z][A-Z0-9]{1,9}$' }
        name: { type: string, minLength: 1, maxLength: 80 }
        description: "{ type: string }"
        icon: { type: string }
        color: { type: string }
        is_private: { type: boolean, default: false }
        parent_team_id: { type: [string, 'null'], format: uuid }
        copy_settings_from_team_id: { type: [string, 'null'], format: uuid }
        sort_after_id: { type: [string, 'null'], format: uuid }
    TeamPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        key: { type: string, pattern: '^[A-Z][A-Z0-9]{1,9}$' }
        confirm_key_change: { type: boolean }
        name: { type: string }
        description: "{ type: [string, 'null'] }"
        icon: { type: [string, 'null'] }
        color: { type: [string, 'null'] }
        is_private: { type: boolean }
        parent_team_id: { type: [string, 'null'], format: uuid }
        confirm_reparent: { type: boolean }
        sort_after_id: { type: [string, 'null'], format: uuid }
    KeyImpact:
      type: object
      properties:
        from_key: { type: string }
        to_key: { type: string }
        available: { type: boolean }
        unavailable_reason: { enum: [taken_by_team, taken_by_alias, reserved, null] }
        issue_count: { type: integer }
        key_locked: { type: boolean }
        redirects: { type: object, properties: { issue_links: { enum: [redirect_via_alias] }, branch_names: { type: string }, saved_views_with_key: { type: integer }, rules_with_key: { type: integer } } }
    ReparentPreview:
      type: object
      properties:
        from_parent_id: { type: [string, 'null'], format: uuid }
        to_parent_id: { type: [string, 'null'], format: uuid }
        new_depth: { type: integer }
        subtree_size: { type: integer }
        becomes_private: { type: boolean, description: "child of private parent must be private" }
        inheritance:
          type: array
          items:
            type: object
            properties:
              group: { enum: [workflow, cycles, labels, templates, sla, access] }
              inherits: { type: boolean }
              changes:
                type: array
                items: { type: object, properties: { key: { type: string }, before: {}, after: {}, before_source: { type: object }, after_source: { type: object } } }
        access_changes: { type: object, properties: { assignments_gained: { type: integer }, assignments_lost: { type: integer }, members_gaining_view: { type: integer }, members_losing_view: { type: integer } } }
        blocked_by: { type: array, items: { enum: [cycle, max_depth, plan_sub_teams, org_mismatch, archived_parent] } }
    TeamArchive:
      type: object
      required: [issue_handling]
      properties:
        issue_handling: { enum: [move, readonly] }
        target_team_id: { type: [string, 'null'], format: uuid }
        archive_subteams: { type: boolean, default: false }
    Blueprint:
      type: object
      properties:
        id: { type: string, format: uuid }
        key: { type: string }
        name_i18n: { type: object }
        description_i18n: { type: [object, 'null'] }
        source: { enum: [builtin, custom, imported, registry] }
        source_url: { type: [string, 'null'] }
        is_builtin: { type: boolean }
        latest_version: { type: integer }
        verification: { enum: [verified, unverified, none], description: "signature check result of latest version" }
        parts: { type: array, items: { type: string } }
        content: { type: [object, 'null'], description: "only with ?version= or detail GET; same schema as package content" }
        applied: { type: [object, 'null'], properties: { version: { type: integer }, applied_at: { type: string, format: date-time }, newer_version_available: { type: boolean } } }
        archived_at: { type: [string, 'null'], format: date-time }
    BlueprintPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Blueprint' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    BlueprintVersion:
      type: object
      properties: { id: { type: string, format: uuid }, version: { type: integer }, format_version: { type: integer }, parts: { type: array, items: { type: string } }, checksum: { type: string }, signed: { type: boolean }, signing_key_id: { type: [string, 'null'] }, changelog: { type: [string, 'null'] }, min_app_version: { type: [string, 'null'] }, created_at: { type: string, format: date-time } }
    BlueprintCreate:
      type: object
      required: [key, name_i18n, parts]
      properties:
        key: { type: string, pattern: '^[a-z][a-z0-9-]{1,39}$' }
        name_i18n: { type: object }
        description_i18n: { type: object }
        parts: { type: array, minItems: 1, items: { type: string } }
        team_id: { type: [string, 'null'], format: uuid, description: "source team for team_template/team-scoped settings; null = workspace" }
        changelog: { type: string }
    BlueprintPackage:
      type: object
      required: [format, format_version, key, version, parts, content, checksum]
      properties:
        format: { const: draqen.blueprint }
        format_version: { const: 1 }
        key: { type: string }
        name_i18n: { type: object }
        description_i18n: { type: object }
        version: { type: integer }
        min_app_version: { type: string }
        publisher: { type: object, properties: { name: { type: string }, key_id: { type: string } } }
        created_at: { type: string, format: date-time }
        parts: { type: array, items: { type: string } }
        content: { type: object }
        checksum: { type: string, pattern: '^sha256:[0-9a-f]{64}$' }
        signature: { type: [object, 'null'], properties: { alg: { const: ed25519 }, key_id: { type: string }, value: { type: string } } }
    BlueprintImport:
      type: object
      properties:
        package: { $ref: '#/components/schemas/BlueprintPackage' }
        url: { type: string, format: uri, description: "https only; max 2 MB; no redirects to private IP ranges" }
        accept_unverified: { type: boolean, default: false }
      oneOf: [{ required: [package] }, { required: [url] }]
    BlueprintImportResult:
      type: object
      properties:
        blueprint: { $ref: '#/components/schemas/Blueprint' }
        verification: { enum: [verified, unverified] }
        skipped: { type: array, items: { type: object, properties: { ref: { type: string }, reason: { enum: [unknown_key, unknown_gate, unknown_atom, entitlement_missing, forbidden_content, min_version] } } } }
        unknown: { type: array, items: { type: string } }
    BlueprintApplyRequest:
      type: object
      properties:
        version: { type: integer, description: "default latest" }
        parts: { type: array, items: { type: string }, description: "default all parts of the package" }
        team_ids: { type: array, items: { type: string, format: uuid }, description: "targets for team_template" }
        selections: { type: array, items: { type: string }, description: "merge item ids ticked by the admin (apply only); items with action add are selected by default unless listed in deselect" }
        deselect: { type: array, items: { type: string } }
        overwrite: { type: array, items: { type: string }, description: "item ids with action change the admin explicitly allows to overwrite" }
        application_id: { type: string, format: uuid, description: "from preview; apply fails 409 preview_stale if epochs moved" }
        publish: { type: boolean, default: false, description: "draft_publish plans: true = draft then publish in one call" }
    MergeReport:
      type: object
      properties:
        application_id: { type: string, format: uuid }
        v: { const: 1 }
        blueprint: { type: string, description: "key@version" }
        verification: { enum: [verified, unverified] }
        epochs: { type: object, additionalProperties: { type: integer } }
        summary: "{ type: object, properties: { add: { type: integer }, change: { type: integer }, skip_exists: { type: integer }, conflict: { type: integer }, forbidden: { type: integer }, unknown: { type: integer } } }"
        items: { type: array, items: { $ref: '#/components/schemas/MergeItem' } }
    MergeItem:
      type: object
      required: [id, kind, key, action]
      properties:
        id: { type: string }
        kind: { type: string }
        key: { type: string }
        parent: { type: string }
        action: { enum: [add, change, skip_exists, conflict, forbidden, unknown] }
        reason: { type: string }
        selected: { type: boolean }
        diff: { type: object }
    BlueprintApplyResult:
      type: object
      properties:
        application_id: { type: string, format: uuid }
        status: { enum: [previewed, applied, failed, reverted, draft] }
        draft_id: { type: [string, 'null'], format: uuid }
        config_version_ids: { type: array, items: { type: string, format: uuid } }
        merge_report: { $ref: '#/components/schemas/MergeReport' }
    Validation:
      type: object
      required: [v, ok]
      properties:
        v: { const: 1 }
        ok: { type: boolean }
        validated_at: { type: string, format: date-time }
        stats: { type: object, additionalProperties: true }
        errors: { type: array, items: { $ref: '#/components/schemas/ValidationIssue' } }
        warnings: { type: array, items: { $ref: '#/components/schemas/ValidationIssue' } }
        resolutions: { type: array, items: { type: object, properties: { code: { type: string }, options: { type: array, items: { type: string } }, job_id: { type: [string, 'null'] } } } }
    ValidationIssue:
      type: object
      properties: { code: { type: string }, path: { type: string }, message_key: { type: string }, params: { type: object } }
    Conflict:
      type: object
      properties: { path: { type: string }, base: {}, live: {}, draft: {} }
    ConfigDraft:
      type: object
      properties:
        id: { type: string, format: uuid }
        domain: { enum: [workflow, fields, roles, rules, blueprint] }
        subject_id: { type: [string, 'null'], format: uuid }
        title: { type: [string, 'null'] }
        status: { enum: [open, publishing, published, discarded, conflicted] }
        base_version: { type: integer }
        live_version: { type: integer }
        document: { type: object }
        validation: { oneOf: [{ $ref: '#/components/schemas/Validation' }, { type: 'null' }] }
        diff_summary: { type: object, properties: { added: { type: integer }, changed: { type: integer }, removed: { type: integer } } }
        version: { type: integer }
        created_by_id: { type: string, format: uuid }
        updated_by_id: { type: string, format: uuid }
        updated_at: { type: string, format: date-time }
    ConfigDraftPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ConfigDraft' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    ConfigVersion:
      type: object
      properties:
        id: { type: string, format: uuid }
        domain: { enum: [workflow, fields, roles, rules] }
        subject_id: { type: [string, 'null'], format: uuid }
        version: { type: integer }
        source: { enum: [publish, restore, blueprint, import, system, autopublish] }
        restored_from_version: { type: [integer, 'null'] }
        comment: { type: [string, 'null'] }
        checksum: { type: string }
        snapshot: { type: [object, 'null'] }
        diff: { type: [array, 'null'], items: { type: object } }
        published_by_type: { type: string }
        published_by_id: { type: [string, 'null'], format: uuid }
        published_at: { type: string, format: date-time }
    ConfigVersionPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ConfigVersion' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
```

## 5. Events, notifications, webhooks, realtime

All events exist in `catalogs/events.md` or `catalogs/addenda/*-events.md`; no new events (no F03 events addendum is needed). Every event is emitted in the same transaction as the write (outbox). All are internal visibility; none is a webhook resource unless the webhook was created with `include_internal` (06).

| Event | Emitted by | Trigger | Payload notes |
|---|---|---|---|
| `workspace.created` | `workspaces.Create` (01) after `config.Init` | bootstrap | `blueprint_key`, `plan_key`; F03 supplies `blueprint_key` |
| `workspace.updated` | `PATCH /workspace` | name/slug change | changes list; slug change also audit `security` |
| `workspace.delete_requested`, `workspace.deleted` | DELETE /workspace, purge job | | `grace_until` |
| `team.created / updated / key_changed / reparented / visibility_changed / archived / restored / deleted` | teams service | | `team.key_changed.redirected_issue_count` = issue count at change; `team.reparented.inherit` = the six toggles after |
| `setting.updated`, `setting.locked`, `setting.unlocked` | settings service | any write/reset/lock | `new=null` on reset; `ignored_override_count` on lock; user-scope writes go to the user realtime channel |
| `terminology.updated`, `branding.updated`, `regional.updated`, `security_policy.updated` | respective services | | `branding.updated` carries hashes, never file bytes |
| `workspace_domain.added / verified / activated / removed` | domains service + poller job | | `verified` payload `status` pending/verified/failed |
| `blueprint.created / exported / imported / archived / applied / apply_failed / update_available` | blueprints service, timer job | | `applied.selected` = merge item ids |
| `config_version.published`, `config_version.restored`, `config_draft.discarded` | drafts service | | one `config_version.published` per touched domain on blueprint apply (kind never `blueprint`) |
| `member.ownership_transferred` | 01 service, triggered from F03 endpoint | | |
| consumed: `plan.changed`, `entitlement.changed` | 06 | invalidate entitlement cache and push `workspace.config_changed` | |
| consumed: `usage.limit_warning/reached/cleared` | 06 | plan page badges (realtime) | |
Notifications: `system_notice` to admins for `team.archived` (job end), `workspace_domain.activated`/failed, `blueprint.applied`, `blueprint.update_available`, `security_policy.updated`, `blueprint.apply_failed` (06 notification type exists per catalogue NT column).
Realtime: bump emits `workspace.config_changed {epochs: {kind: n}}` (06 outbox topic) -> clients refetch only changed kinds (9.3). Sync: `team`, `terminology`, `branding_effective`, `regional`, `setting_value` entities are delivered by `GET /v1/sync` deltas; team deltas respect private-team visibility server-side.

## 6. Permissions and visibility

| Operation | Atoms (existing names only) | Scope | Audit |
|---|---|---|---|
| Read workspace/terminology/branding/regional | `workspace.read` | workspace | none (all member types incl. customer/guest get a **reduced view**: branding, terminology, regional; never settings/policy) |
| Edit general | `workspace.settings.edit` | workspace | log |
| Lock/unlock setting | `workspace.settings.lock` (addendum 03) | workspace, team | security |
| Terminology / branding / domain / regional | `workspace.terminology.manage`, `workspace.branding.manage`, `workspace.domain.manage`, `workspace.regional.manage` (+ `sla.calendar.manage` for the business-hours section) | workspace | log / log / security / log |
| Workspace security | `security_policy.read`, `security_policy.manage` | workspace | security |
| Usage & limits | `plan.usage.read`; `billing.read` for invoice links | workspace | none |
| Danger zone | `workspace.delete`, `workspace.owner.transfer` | workspace | security |
| Teams | `team.read`, `team.create`, `team.edit`, `team.key.change`, `team.reparent`, `team.archive`, `team.private.view_all` | workspace, team | log; key change, archive: security |
| Team members tab (consumed) | `team.member.manage` | team | log |
| Team settings | `team.settings.read`; writes `team.settings.workflow.edit` (keys `workflow.*`, `team.inherit.workflow`, duplicate behaviour), `.cycles.edit` (`cycles.*`, `team.inherit.cycles`), `.triage.edit` (`triage.*`), `.estimates.edit` (`estimates.*`, `time_tracking.*`), `.servicedesk.edit` (`service_desk.*`, `csat.*`, `customers.*`, `team.inherit.sla`), `.defaults.edit` (`defaults.*`, `team.inherit.labels`, `team.inherit.templates`), `.git.edit` (`git.*`), `.collaboration.edit` (`comments.*`, `team.inherit.access`, `regional.*`) | team | log |
| Blueprints | `blueprint.read`, `blueprint.apply`, `blueprint.manage`, `blueprint.export`, `blueprint.import` | workspace (manage also team) | apply/import: security; others log |
| Drafts and versions | `config.version.read`, `config.version.restore`, plus the adapter's edit/publish atom (`workflow.edit`/`workflow.publish`, `field.config.edit`/`field.config.publish`, `role.manage`/`role.publish`, `rule.edit`/`rule.publish`); blueprint draft: `blueprint.apply` | workspace | publish/restore: security |
| Workspace create | no workspace atom (no workspace yet): instance super admin (`instance.workspace.manage`); authenticated user only when flag `workspaces.self_service_create` is on (default off everywhere) | instance | security |
Visibility: private teams invisible to non-members in lists, search, pickers, sync, sidebar, and `GET /v1/teams/{id}` returns 404 (not 403) to non-members without `team.private.view_all`; admins see them only in admin lists with `include_private=true` (explicit, audited when first used per session as `team.private.view_all` use). Customers and guests never receive teams other than ones where the guest has an explicit assignment; they get no team settings. Issue security levels (S1) do not apply (no issues here). Instance-forced values (`instance_max`, `blueprints.require_signature`, policy keys) are returned with `locked_by_instance` and rejected on write with `setting_locked`.

## 7. Business rules and edge cases

Workspace / bootstrap
- RULE-1 `config.Init` runs in the workspace-creation transaction; if any step fails the whole workspace creation rolls back (no half-initialised tenants). A workspace row never exists without `config_epochs`, `workspace_regional`, `workspace_languages(default)`, two calendars, and a `workspace_blueprint_applications` row (`mode=creation`).
- RULE-2 Slug: `^[a-z0-9][a-z0-9-]{1,38}$`, not in the reserved list (`api`, `app`, `admin`, `www`, `static`, `assets`, `status`, `auth`, `login`, `v1`, `draqen`, `help`, `support`, `billing`, `instance`, `embed`), unique case-insensitively; error `slug_taken` / `slug_reserved`. Slug change needs `confirm_slug_change`, is rate-limited to 1 per 24 h, and the old slug is **not** kept (documented in UI: "links using the old slug stop working"). Custom-domain links are unaffected.
- RULE-3 Workspace create with an imported package validates and previews first (same pipeline as import); unverified packages require `accept_unverified` unless `blueprints.require_signature`.
- RULE-4 Delete: `confirm_slug` must equal the slug; status -> `pending_deletion` with 30-day grace; during grace the API is read-only for everyone but Owners (`workspace_pending_deletion`), `cancel-deletion` restores. Owner cannot delete while a rule-run/import job is `running` (409 `jobs_running`, lists them).
- RULE-5 Owner transfer requires the target to be an active internal member; last-owner protection is enforced by 01; F03 only shows the dialog and calls 01.

Teams
- RULE-6 Key regex `^[A-Z][A-Z0-9]{1,9}$`, upper-cased on input; unique per workspace including archived teams and `team_key_aliases`; keys are never reused (retired keys stay reserved). Error `key_taken` (409) with `taken_by: team|alias`. Reserved words list (`API`, `NEW`, `ALL`, `ME`, `SYNC` ...) rejected `key_reserved`. **D-08 (batch 15): reservation survives a purge.** When a team is hard-purged its live key and aliases are kept as `team_key_aliases.reserved_only = true` (`team_id` NULL): the key can never be taken by another team and resolves to `404`, so a reused key cannot expose another team's issues (data-model 01 3.12.2).
- RULE-7 Key is editable freely while `key_locked_at IS NULL`; once the first issue exists (`Teams.LockKey` called by 02 in the issue-create tx), changing it needs `team.key.change` and `confirm_key_change=true`; otherwise 409 `key_change_requires_confirmation` with `KeyImpact` in `extensions`. Change inserts the old key into `team_key_aliases` (max 20 per team, then `alias_limit`), emits `team.key_changed`, bumps no epoch other than settings if keyed rules exist; old identifiers (`DQ-123`) keep resolving (308 on web routes; `canonical_identifier` in API). A team may re-take its own retired key (alias row deleted).
- RULE-8 Max depth 5 levels (01 trigger, raised from 3 by D-F03-2) AND plan `sub_teams.max_depth` (Free/Pro 0, Plus 1, Enterprise 5 per 16; decided D-F03-2: the 01 trigger and closure ceiling is raised from 3 to 5, so **the plan value applies**, schema ceiling 5). Cycle -> `reparent_cycle`. A child of a private parent is private (forced; `becomes_private` in preview); making a parent private cascades to all descendants after confirmation; making a child public under a private parent is rejected (`private_parent_mismatch`).
- RULE-9 Private teams need entitlement `private_teams` (Plus+). Downgrade: existing private teams stay private and editable, creating new ones is blocked.
- RULE-10 `teams.max` plan limit (Free 2, Pro 5, Plus/Ent unlimited) counts non-archived, non-deleted teams. Over limit after downgrade: nothing deleted; creation blocked (`entitlement_required`, feature `teams.max`).
- RULE-11 Re-parent: preview is mandatory in the UI (API accepts without, but returns the same `ReparentPreview` in the response `extensions` when `confirm_reparent` is false and the inheritance would change anything -> 409 `reparent_requires_confirmation`). Applying: update `parent_team_id`, rebuild `team_closure` rows of the subtree (delete subtree rows, re-insert) in the same tx, `identity.BumpAuthzVersion`, `config.BumpEpoch(settings, workflow)`, emit `team.reparented`. Inherited values change immediately for toggled groups; overrides on the child are kept.
- RULE-12 Archive requires `issue_handling`: `move` (needs `target_team_id`, active, not the same team or its descendant, same organization) or `readonly` (issues stay, read-only, visible in the archived team's views). `move` runs job `config.team_archive_move` (batched 500 issues, resumable); the team becomes `archived_at` immediately and issues move asynchronously (`archive_pending` state visible in UI until job end). Archive is blocked while the team has non-archived sub-teams unless `archive_subteams=true` (cascades, same handling). Archive writes audit `before/after` and the disposition. Restore reverts only the team flag (moved issues stay moved).
- RULE-13 Soft delete only for teams with 0 issues ever (including archived/deleted issues); otherwise `team_has_issues` and the UI offers archive. Delete calls `settings.DeleteScope('team', id)` and removes `team_role_defaults` (hook from 01).
- RULE-14 Writes to team settings are authorised per key by category -> atom (section 6); a PATCH batch with keys from several areas needs all atoms or fails entirely (`forbidden`, `fields` lists the keys). Batch is all-or-nothing in one tx.
- RULE-15 Sub-team toggles `team.inherit.*` default true; changing `team.inherit.access` calls `identity.BumpAuthzVersion` (01 3.12.1). Toggle off keeps the child's own values and stops reading ancestors for that group.

Settings framework
- RULE-16 Keys exist only in the code registry (`internal/config/registry/*.json`), synced to `setting_defs` at boot (upsert, never delete; removed keys get `deprecated_at`). Unknown key on write -> 404 `setting_unknown`.
- RULE-17 Value must validate against the key's JSON Schema, then `instance_max` clamp is **rejected** (not silently clamped) on write (`value_exceeds_instance_max`) and **clamped** on read (instance cap reduced later). Error codes: `setting_invalid` (fields path), `setting_scope_invalid` (key does not allow that scope).
- RULE-18 Lock: only keys with `lockable=true`; lock needs `workspace.settings.lock`; a write at a lower scope while a higher scope is locked returns 409 `setting_locked` (`extensions.locked_at`). Locking never deletes lower rows; they appear in `ignored_overrides`. Unlocking makes them effective again and emits `setting.unlocked` with count; UI warns.
- RULE-19 `feature_key` on a def: writes require the entitlement (else 402 `entitlement_required`); reads always return the value (default) so existing data keeps working after downgrade.
- RULE-20 `is_sensitive` writes audit at `security` level; others `log`. Every write bumps `settings_epoch`; resolution cache is per instance keyed by `(ws, settings_epoch)`; user-scope rows are not cached globally.
- RULE-21 Terminology on every plan including Free: all 14 keys editable, no plan cap (D-F03-5: Free = Linear's Free limits only, i.e. 2 teams, 250 issues, 10 MB uploads; no extra customisation caps). The entitlement `terminology` is always granted.

Terminology / branding / regional
- RULE-22 Terms: exactly the 14 keys; singular and plural 1..60 chars, no control chars, no HTML, trimmed, NFC-normalised, `{`/`}`/`<` rejected. Term missing for `language` -> fallback chain `terminology(ws, lang)` -> `terminology(ws, default_language)` -> language catalogue default (`languages.fallback_code` chain) -> English. Empty singular and plural = delete row (revert). Issue **type** names are not terms.
- RULE-23 Terms change bumps `terminology_epoch`; clients re-render with `useTerm`; emails and help text use `Terms.Term` at send time (queued emails use the term at render, not at enqueue).
- RULE-24 Branding resolution is attribute-level: workspace non-NULL else instance non-NULL else code default; `PUT` with `null` removes the override. `tokens` keys limited to the `--dq-*` allow-list; values: colours `#RGB|#RRGGBB|rgb()|hsl()`, lengths `px|rem|em`, font stacks with allowed characters; any `url(`, `expression`, `;`, `{`, `}`, `@import` rejected (`token_invalid`, path). HTML in email templates sanitised server side (allow-list tags, no scripts/styles/forms/iframes, links https/mailto only); template variables are a closed set (`{{key}}`, `{{title}}`, `{{workspace}}`, `{{link}}`, ...); unknown variable -> validation error.
- RULE-25 Contrast check runs on save: all text/background token pairs vs WCAG AA (4.5:1 text, 3:1 large/UI); results in `contrast_report`; failures **warn** (save allowed) unless the pair is accent-on-white used for body text (still warn). `allow_follow_host_theme=true` lets the host theme win in embedded mode (R2.3).
- RULE-26 Logo/favicon: `files` purposes `branding`, png/svg/webp/ico, max 1 MB, SVG sanitised (no scripts, no external refs), logos max 1024x1024; stored via 02 files API, never inline.
- RULE-27 Custom domain: hostname lower-cased, valid FQDN, not an IP, not a public-suffix apex we serve (`*.draqen.*`), globally unique (409 `domain_taken`; the error does not reveal the owner). Verification record: TXT `_draqen-verify.<host>` = token (default) or CNAME to the deployment edge host. Poller `config.domain_verify_poll` retries every 5 min for 24 h then `failed` (`failure_reason`); manual `verify` allowed once per 10 s. Status machine `pending -> verified -> cert_pending -> active`, `failed -> pending` (re-verify), any -> `disabled` (remove). `active` adds the host to the CORS allow-list when `cors_allowed`; removal removes it. Plus+ (`custom_domain`); downgrade -> status `disabled`, DNS untouched.
- RULE-28 Regional: default language must be enabled and exist in `languages.is_enabled`; disabling a language used by users falls those users back to the default (their `user_prefs.ui_language` is kept but ignored); default timezone valid IANA (checked against `pg_timezone_names`); `first_weekday` 0..6; `working_days` non-empty subset 0..6; changing timezone emits `regional.updated` and enqueues a rollup day-boundary recompute notice (04) and warns the admin that SLA calendars have their own tz. RTL is derived from `languages.rtl` (UI mirrors per user language, not per workspace).
- RULE-29 Business hours section reads/writes 05 `GET/PUT /v1/calendars/default`; requires both atoms; failure of the 05 call fails the whole PUT (one tx where in-process, else compensating: regional saved first, calendar second, error shown "business hours not saved", regional change kept; documented D-F03-6).

Workspace security
- RULE-30 Policy document validates against `schemas/security_policy.v1.json` (01), unknown keys rejected. Saving that would lock out the acting admin (require_2fa on while admin has none, IP allow-list not containing the request IP, SSO-required domain for the admin's email without realm) -> 409 `lockout_risk` with the reason; `confirm_lockout_risk` is **not** offered. `ip_allowlist.enabled` needs entitlement `ip_allowlist` (Enterprise). `elevation.eligible[].requires_approval` must be true (D-perm-11). Max upload size is not here (registry key `files.max_upload_bytes`; the page links to it and embeds the same `SettingRow`).
- RULE-31 Writes use `workspaces.version` optimistic concurrency; they trigger `authz_version` bump via 01 trigger.

Blueprints
- RULE-32 Built-ins: `software-team`, `support`, `blank`, `is_builtin=true`, signed with the product key (`draqen-2026`), immutable, cannot be archived or edited. New app release adds new versions (never mutates).
- RULE-33 Package validation order: size <= 2 MB -> JSON parse -> `format/format_version` -> JSON Schema `draqen.blueprint.v1` -> exclusion scan (forbidden: users, issues, comments, customers, API keys, OAuth secrets, webhook URLs/secrets, integration credentials, email addresses, file contents, role assignments; any key named `password|secret|token|api_key|webhook_url` or any value matching email/URL-with-credentials regexes at non-allowed paths -> 400 `forbidden_content` listing JSON pointers) -> checksum recompute over RFC 8785 canonical `content` (mismatch `checksum_mismatch`) -> signature verify against `blueprint_trusted_keys` (non-revoked): `verified` | `unverified` (no signature or unknown key) | `invalid` (bad signature, **rejected** `signature_invalid`) -> `min_app_version` -> per-part entitlement and registry checks (unknown gate type, setting key, event name, permission atom -> item skipped with warning, never executed).
- RULE-34 Unverified imports need `accept_unverified=true` (UI confirmation dialog with the publisher claim and checksum shown) unless setting `blueprints.require_signature` (instance flag forces true) -> 409 `signature_required`. Unverified blueprints carry a persistent "Unverified" badge in lists and in the apply wizard, and applying one is audited at `security` with `signature_valid=false`.
- RULE-35 URL import: https only, host resolved server-side, private/loopback/link-local/metadata IPs blocked (SSRF), max 2 MB, 10 s timeout, no more than 3 redirects each re-checked, content type JSON; allowed hosts list from instance config optional (`blueprints.url_allowlist`).
- RULE-36 Apply at creation (`mode=creation`) applies **all** selected parts, no merge (empty workspace), no draft, all `config_versions` created with `source='blueprint'`; roles seeded by 01 first; the 12 built-in roles all exist regardless of blueprint (5.1 of 01: dormant ones disabled for invites).
- RULE-37 Additive re-apply: never overwrites unless the item is `change` **and** the admin ticked it (`overwrite[]`). Matching: seed key, else natural key (type key, workflow key, field key, status name+category). `conflict` items (same key different type) can only be skipped. A preview is valid for the epochs it recorded: if any touched kind's epoch moved, apply returns 409 `preview_stale` and the UI re-previews. Items removed from the workspace later are never recreated unless re-ticked.
- RULE-38 Plus and above (`draft_publish`): `POST /apply` creates a `blueprint` draft (document = selected items), user reviews diff/validation and publishes via `/config/drafts/{id}/publish` (or `publish=true` for one call). Below Plus: apply publishes immediately (`source=autopublish`). Either way the whole apply is one transaction across part appliers in `Order()`; any failure rolls back everything, writes an application row `status=failed` (separate tx) and emits `blueprint.apply_failed`.
- RULE-39 Applier order: issue_types(10) -> workflows(20) -> fields(30) -> roles(40) -> terminology(50) -> settings(60) -> templates(70) -> sla(80) -> rules(90) -> notifications(100) -> security_levels(110) -> dashboards/project_templates/document_templates/dashboard_templates/system_views(120) -> team_template(130, needs `team_ids`; creation mode: the seeded team).
- RULE-40 Custom blueprint "save as": `parts` chosen by admin; `Export()` of each part uses **keys not UUIDs**, drops users/groups from role members, drops anything referencing deleted/archived objects (listed in the response `skipped`), runs the same exclusion scan before storing (defence in depth). Same key again creates version n+1 (immutable previous versions); built-in keys cannot be reused (`key_reserved`). Plan: `blueprint_custom` (Pro+); export/import `blueprint_share` (Plus+, per `admin-workspace.md`).
- RULE-41 Update hint: timer job `config.blueprint_update_check` (daily) compares `workspace_blueprint_applications.blueprint_version_id` with `blueprints.latest_version`; for built-ins (shipped versions), registry-sourced (`source_url` HEAD/ETag, never auto-applied) and custom blueprints of the same workspace; emits `blueprint.update_available` once per (workspace, blueprint, available_version).
- RULE-42 Blueprint content never contains workspace-specific ids; a re-import of the same checksum into the same workspace returns the existing blueprint (idempotent, 200).

Drafts / versions
- RULE-43 One open draft per `(domain, subject)` workspace-wide (shared draft, D-wfc-1). `Open` returns the existing one with `updated_by_id` so the UI shows "draft in progress by X". Concurrent PATCH uses `expected_version` (409 -> UI shows merge/reload).
- RULE-44 Publish algorithm 4.4 of `data-model/03` (lock, base-version check, validate, apply, version, epochs, event) in one tx; conflict (live version moved) sets status `conflicted` and requires `rebase` (three-way merge: adapter.Rebase or default recursive JSON merge by ids; conflicting paths returned); after rebase status returns `open` and validation re-runs.
- RULE-45 Entitlement `draft_publish` missing: `/config/drafts*` and `/config/versions*` return 402; domain endpoints (e.g. `PATCH /workflows/{id}`) call `Drafts.PublishDirect` which still validates, versions and audits (version history exists, UI hides draft controls, restore unavailable).
- RULE-46 Draft retention: published/discarded purged after 30 days (job `config.drafts_purge`); open drafts untouched for 90 days produce a reminder notice; versions: keep last 50 per subject + anything < 12 months (job `config.versions_prune`, snapshots only).
- RULE-47 Restore opens a draft from the old snapshot; adapter validation decides what cannot be restored (e.g. deleted statuses); publishing creates version n+1 with `restored_from_version`.
- RULE-48 Epochs: every config write bumps the relevant epoch in the same tx (CI deferred-constraint test); ETag for GET config endpoints = epoch, `If-None-Match` honoured -> 304.

Usage & limits
- RULE-49 Page is read-only: limits are rendered from `entitlements` (effective: override > license > plan > default) + `usage_counters`; no write endpoints in F03. `state`: `ok` < 80 %, `warning` 80-99 %, `reached` >= 100 %, `locked` for boolean features not on plan (shown with required plan and upgrade link, never hidden, per admin.md; on `internal` plan nothing locked).
- RULE-50 Usage snapshot may lag by the flush window (<= 5 s per instance); page shows `as_of`. Gauges (seats, storage) show latest value.
- RULE-51 Tenant isolation: every query in this module runs under RLS; instance rows (`branding` instance, built-in blueprints, `setting_defs`, `languages`, `blueprint_trusted_keys`) are read-only to tenants.

i18n error keys: `errors.config.slug_taken`, `slug_reserved`, `key_taken`, `key_reserved`, `key_change_requires_confirmation`, `reparent_cycle`, `max_depth`, `private_parent_mismatch`, `archive_blocked`, `team_has_issues`, `setting_locked`, `setting_invalid`, `setting_unknown`, `value_exceeds_instance_max`, `domain_taken`, `token_invalid`, `package_invalid`, `checksum_mismatch`, `signature_invalid`, `signature_required`, `forbidden_content`, `preview_stale`, `draft_conflicted`, `lockout_risk`, `jobs_running`, `workspace_pending_deletion`.

## 8. Backend design

### 8.1 Package layout (`internal/config/...`, one handler per file, <= ~80 lines)
```
internal/config/
  init.go                      config.Init (bootstrap)                     
  epochs.go                    BumpEpoch, ETag helpers
  registry/                    *.json (per category, embedded) + load.go + sync.go (upsert setting_defs at boot) + lint_test.go
  settings/  resolver.go cache.go service.go validate.go lock.go store.go scopehooks.go
  drafts/    service.go publish.go rebase.go validate.go versions.go diff.go adapters.go store.go purge_job.go
  blueprints/ package.go (struct+canonical JSON) verify.go scan.go (exclusion scan) importer.go exporter.go
             preview.go apply.go parts.go (registry) builtin.go (embed) update_job.go store.go
  teams/     service.go keys.go reparent.go archive.go closure.go settings_scope.go move_job.go store.go
  terms/     service.go cache.go
  branding/  service.go tokens.go sanitize.go contrast.go resolver.go
  domains/   service.go poller_job.go resolver.go (host->ws) cors.go
  regional/  service.go
  secpolicy/ service.go lockout.go
  usage/     view.go
  http/      one file per handler: workspace_get.go workspace_patch.go workspace_delete.go ... (≈45 files)
```
HTTP handler pattern (each file): bind -> `authz.Require` -> `db.WithTenantTx` -> service -> map errors -> JSON. Error mapping in `http/errors.go`.

### 8.2 config.Init (algorithm)
```
Init(ctx, tx, in):
  INSERT config_epochs(workspace_id) defaults
  INSERT workspace_languages for default_language (+ instance default enabled set: en plus instance.languages_default)
  INSERT workspace_regional(default_language, timezone, formats=default v1, first_weekday=lang default (en:0 Sun? use locale table), working_days={1..5})
  calendars.SeedDefaults(ctx, tx, ws, timezone)                             -- 05
  pkg := builtin(in.BlueprintKey) or in.Package                             -- verified earlier
  app := INSERT workspace_blueprint_applications(mode='creation', status='applied', applied_by_id=in.ActorUserID)
  for part in sortByOrder(pkg.parts): applier(part).Apply(ctx, tx, ws, allItems(part), ApplyInput{Mode:creation})
  settings from package.settings -> Settings.Set(workspace/team scope) (same applier)
  BumpEpoch(all kinds)
  emit blueprint.applied(mode=creation), workspace.created is emitted by 01
  return ApplyResult{ApplicationID, ConfigVersionIDs}
```
Deployment bootstrap: instance config `bootstrap.blueprint` (key or file path) is read by the instance workspace-provisioning command `dq workspace create --blueprint file.json`, which calls the same `config.Init` with `Package` (CLI path validates and previews like import).

### 8.3 Part appliers (contract with other domains)
Each domain registers one `PartApplier` in its own package (`init()`): 02 `issue_types`, `templates`, `security_levels`; workflow feature `workflows`; fields feature `fields`; 01 `roles`; 06 `rules`, `notifications`; 05 `sla`; 04 `dashboards`, `project_templates`, `document_templates`, `dashboard_templates`, `system_views`; F03 `terminology`, `settings`, `team_template`. F03 ships a **fake applier** set (`blueprints/testfakes`) so F03 can be built and tested before others merge; the real appliers' absence at runtime makes that part `unknown` in preview (skipped with warning), never an error.
`MergeItem.id` = `<kind>:<key>[:<parent>]`, stable across preview/apply.

### 8.4 Settings resolver (X1, `data-model/03` 4.3)
```go
func (r *resolver) resolve(def Def, rc ResolveCtx, rows rowIndex) Resolved {
  chain := []ScopeRef{{"workspace", ws}}
  if def.Scopes.has("role") && rc.RoleIDs != nil { chain = append(chain, ScopeRef{"role", topPriorityRole(rc.RoleIDs)}) }
  if rc.Team != nil && def.Scopes.has("team") {
     for _, anc := range r.ancestorsRootFirst(*rc.Team) {            // team_closure, cached per teams epoch
        if anc == *rc.Team || def.InheritGroup == "" || r.teamInherits(*rc.Team, anc, def.InheritGroup) { chain = append(chain, {"team", anc}) }
     }
  }
  if rc.User != nil && def.Scopes.has("user") { chain = append(chain, ScopeRef{"user", *rc.User}) }
  out := Resolved{Value: def.Default, Source: ScopeRef{Type:"default"}, Default: def.Default}
  for _, sc := range chain {
     row, ok := rows[sc, def.Key]; if !ok { continue }
     if out.Locked && def.Lockable { out.ignoredAdd(sc, row); continue }       // earlier lock wins
     out.Inherited = &{out.Value, out.Source}
     out.Value, out.Source, out.Locked = row.Value, sc, row.IsLocked
     if row.IsLocked { out.LockedAt = &sc }
  }
  return clampInstanceMax(def, out)
}
// teamInherits(child, anc, group): the group toggle `team.inherit.<group>` resolved at child (row at (team, child) else default true)
// AND for every team between child and anc (multi-level: each hop must inherit).
```
Load query (one per workspace, cached by `settings_epoch`; user scope lazily):
```sql
SELECT scope_type, scope_id, key, value, is_locked, version
FROM settings WHERE workspace_id = $1 AND scope_type IN ('workspace','team','role');   -- idx (workspace_id, scope_type, scope_id)
-- team page: SELECT ... WHERE workspace_id=$1 AND scope_type='team' AND scope_id = ANY($2)  -- idx unique (ws,scope_type,scope_id,key)
```
Write path: `Set` = authorise key -> validate schema/instance_max -> check lock chain (reject if any higher scope row `is_locked`) -> upsert `ON CONFLICT (workspace_id,scope_type,scope_id,key) DO UPDATE SET value=…, version=version+1 WHERE settings.version = COALESCE($expected, settings.version)` (0 rows -> 409) -> `BumpEpoch(settings)` (+`workflow`/`terminology` when the key's category requires) -> `setting.updated` -> audit. `team.inherit.access` also calls `identity.BumpAuthzVersion`.

### 8.5 Registry key additions (table of team-tab keys not in 3.29.1; `inherit_group` shown)
| Key | Type / default | Scopes | inherit_group | Tab |
|---|---|---|---|---|
| `triage.default_assignee_id` | uuid_ref, null | W,T | | Triage |
| `triage.who_can_triage` | json `{role_ids[],group_ids[]}`, `{}` (empty = anyone who can edit) | W,T | | Triage |
| `triage.snooze_options_days` | json int[], `[1,3,7]` | W,T | | Triage |
| `defaults.assignee_id` | uuid_ref, null | W,T | templates | Defaults |
| `defaults.priority` | int 0..4, 0 | W,T | templates | Defaults |
| `defaults.label_ids` | json uuid[], `[]` | W,T | labels | Defaults |
| `defaults.auto_assign_to_self` | bool, false | W,T | | Defaults |
| `git.branch_format` | string, `{key}-{slug}` | W,T | | Git |
| `git.auto_link_by_key` | bool, true | W,T | | Git |
| `git.status_map` | json `{pr_open, pr_merged}` status keys, `{}` | T | | Git |
| `team.inherit.workflow|cycles|labels|templates|sla|access` | bool, true | T | | General |
General-tab fields (key, name, icon, colour, description, private, parent) are columns on `teams` (01), not registry keys. Team default language/timezone override = `regional.language`, `regional.timezone` (T). Tab -> key mapping table is data in `internal/config/registry/team_tabs.json` (`tab -> [keys]`, plus layout hints), served inside `GET /v1/settings/defs` as `ui.tab`.

### 8.6 Teams: key change, reparent preview, archive
```
ChangeKey(team, newKey, confirm):
  require regex, not reserved
  tx: SELECT teams FOR UPDATE; if key_locked_at IS NOT NULL and !confirm -> 409 key_change_requires_confirmation(KeyImpact)
      check unique (teams.key, aliases.key except own) -> key_taken
      INSERT team_key_aliases(team_id, old_key) ; (delete alias row if newKey equals an alias of same team)
      UPDATE teams SET key=newKey, version=version+1
      emit team.key_changed(from,to,redirected_issue_count=issues.CountByTeam)
ReparentPreview(team, newParent):
  checks: cycle (newParent not in subtree via team_closure), depth: depth(newParent)+1+height(subtree) <= 3 and <= plan cap, privacy, org
  for each inherit group g in {workflow,cycles,labels,templates,sla}:
      before = resolve(keys with inherit_group=g) at team with old ancestors; after = same with new ancestors (resolver with hypothetical closure)
      changes = keys where before.value != after.value (+ source)
  access: compute assignments in old/new ancestor chain when team.inherit.access
  returns ReparentPreview
Reparent apply: UPDATE parent; DELETE FROM team_closure WHERE descendant_id IN subtree AND ancestor_id NOT IN subtree;
  INSERT closure rows (ancestor of new parent chain x subtree) ; depth recalculated
```
Subtree and ancestors SQL:
```sql
-- subtree incl. self
SELECT descendant_id FROM team_closure WHERE workspace_id=$1 AND ancestor_id=$2;      -- PK (ancestor_id, descendant_id)
-- ancestors root-first
SELECT ancestor_id, depth FROM team_closure WHERE workspace_id=$1 AND descendant_id=$2 ORDER BY depth DESC;  -- idx (workspace_id, descendant_id)
-- teams list (admin, tree)
SELECT t.* FROM teams t WHERE t.workspace_id=$1 AND t.deleted_at IS NULL AND ($2 OR t.archived_at IS NULL)
  AND ($3 OR t.is_private = false OR t.id = ANY($4))               -- $4 = actor's team_ids
ORDER BY t.parent_team_id NULLS FIRST, t.sort_key COLLATE "C", t.id LIMIT $5;       -- idx (workspace_id,parent_team_id,sort_key,id)
```
Sort key: fractional index between neighbours via `fracindex.Between(prev, next)`; on collision re-key siblings (rare).

### 8.7 Draft/publish engine
Implements 4.4 of `data-model/03`. Key points: `SELECT … FOR UPDATE` on draft, `publishing` status in separate short tx to block concurrent publish (visible to others), real work in one tx; `adapter.Apply(live, proposed)` receives snapshots; `config_versions.diff` = RFC 6902 diff computed with `jsondiff` on id-keyed arrays (arrays of objects normalised into maps by `id` before diff so reordering is `move`, not replace); checksum sha256 of canonical JSON; after commit enqueue `fields.recompute` etc. via outbox (adapter returns `ApplyEffects{Jobs []JobSpec}`). `PublishDirect` = Open + replace document + Publish in one tx for plans without `draft_publish`.

### 8.8 Blueprint pipeline pseudocode
```
Import(pkgBytes|url, acceptUnverified):
  bytes := fetch(url) with ssrf guard | body; reject > 2MB
  pkg := parse; schema.validate(pkg); scan.Forbidden(pkg.content)  -> 400
  assert sha256(canonical(pkg.content)) == pkg.checksum
  v := verify(pkg.signature, trustedKeys) // verified | unverified | invalid(reject)
  if v==unverified && (requireSignature || !acceptUnverified) -> 409
  for part in pkg.parts: report skipped/unknown by registry & entitlements (no DB writes)
  tx: upsert blueprints(source='imported'|'registry'), insert blueprint_versions(content, checksum, signature, parts)
  emit blueprint.imported
Preview(bp, req): tx(read-only): for part in parts (ordered): items += applier.Plan(...)
  mark selected: add => true, change => false, others false ; summary counts
  INSERT workspace_blueprint_applications(status='previewed', merge_report, selections) ; record epochs
Apply(bp, req):
  load application (preview) ; if epochs moved -> 409 preview_stale
  selected := (add items - deselect) ∪ (change items ∩ overwrite)
  if draft_publish && !req.publish: create config_drafts(domain='blueprint', subject=application.id, document={selected items}) ; status stays 'previewed'->'draft'
  else tx: for part ordered: applier.Apply(selected items of part); create config_versions per touched domain (source='blueprint');
           UPDATE application status='applied', config_version_ids; BumpEpoch(kinds); emit blueprint.applied + config_version.published per domain
  on error: rollback; INSERT application status='failed' (new tx); emit blueprint.apply_failed
```
Canonical JSON: RFC 8785 library (`internal/platform/jcs`); Ed25519 via `crypto/ed25519`; private product key in KMS, signing only in release pipeline (`dq blueprint sign`), never in the app (app only verifies; export "sign" with instance key optional, `instance_config.blueprint_signing_key_ref`).

### 8.9 Domains and certificates
Adapter `domains.Certs` (infra): request ACM cert (DNS validation records shown in UI once `verified`), attach to CloudFront alias, status polled by `config.domain_verify_poll` (5 min). Host -> workspace resolution at edge via `resolve_custom_domain(hostname)`; result cached 60 s; negative cache 10 s.

### 8.10 Usage view
`usage.View(ctx, ws, period)`: join `plan_entitlements`/overrides/license (via `entitlements.Effective(ws)`), `usage_counters` for the period (`WHERE workspace_id=$1 AND period_start=$2`, index `(workspace_id, period_start)`), seats from gauges, limit `teams.max` vs `count(teams)`, `issues.max` vs `issues` count (cached 60 s count from 02 stats). Response cached 30 s per workspace.

### 8.11 Transactions and outbox
Every write: one tenant tx; outbox rows inserted in that tx; epoch bump in that tx; audit in that tx. Jobs (move, poller, update check, prune, purge) are idempotent and resumable (cursor in `jobs.payload`).

## 9. UI design

### 9.1 Folder: `src/features/`
```
admin-workspace/   GeneralPage TerminologyPage BlueprintsPage BrandingPage RegionalPage SecurityPolicyPage PlanUsagePage DangerZonePage
admin-teams/       TeamsListPage TeamTree TeamSettingsPage tabs/{General,Members(embeds F01),Workflow(link),Cycles,Triage,Estimates,ServiceDesk,Defaults,Git,Collaboration}Tab
                   ReparentDialog ArchiveDialog KeyChangeDialog CreateTeamDialog
settings-kit/      SettingsPanel SettingRow SourceBadge LockToggle OverridesIgnored ResetButton useSetting useSettings useTerm registrySearch
config-drafts/     DraftBar DiffViewer ValidationList ConflictResolver VersionHistory RestoreDialog useDraft usePublish
blueprints/        BlueprintCard ApplyWizard MergePreviewTree ImportDialog ExportDialog SaveAsDialog VerificationBadge
```
Shared with other admin features: `settings-kit` and `config-drafts` are the public UI API (props below frozen).

### 9.2 Component contracts and states
| Component | Props | States |
|---|---|---|
| `AdminSettingsLayout` | menu from `ui/admin.md` 2, filtered by permission + plan | loading skeleton only on first-ever load (menu cached), forbidden page for no permission (shows request-access link from F01), locked items show padlock + required plan, never hidden (internal plan: nothing locked) |
| `SettingRow` | `{def: SettingDef, value: SettingValue, scope: ScopeRef, canEdit, onChange(value), onReset(), onLock(bool)}` | shows label, control by `value_type` (switch, number stepper with min/max from schema, select for enum, JSON editor for `json` with schema validation, entity picker for `uuid_ref`), `SourceBadge` ("Workspace default", "Overridden here", "Inherited from Parent team X", "Locked by Workspace"), reset link only when source == this scope, lock toggle when `lockable` and `workspace.settings.lock`, disabled + tooltip when locked above (409 `setting_locked` never needed in normal flow), upgrade chip when `feature_key` not entitled, error inline from `fields` |
| `SettingsPanel` | `{scope, keys|category, layout}` | groups rows; search filter; "N overrides ignored due to lock" expandable (`OverridesIgnored`); offline: read-only with banner |
| `TeamSettingsPage` | route `/settings/teams/:key/:tab` | tabs per `ui/admin-teams.md`; tab visibility by atoms (`team.settings.*.edit` else read-only view); tab badge "Draft in progress" for Workflow when drafts exist |
| `ReparentDialog` | `{team}` | pick parent (tree picker excluding subtree), debounced `GET reparent-preview`, renders per-group before/after with source badges, access deltas, blockers; confirm button disabled while blockers; two-step undo toast |
| `KeyChangeDialog` | `{team}` | live `key-impact` check (availability, issue count, redirect note), type-to-confirm when locked |
| `ArchiveDialog` | `{team}` | radio move/read-only, target picker, subteam checkbox, issue count; progress row after (job) |
| `TeamTree` | virtualised (> 100 teams), drag-and-drop reorder/re-parent with keyboard alternative (move up/down/indent/outdent actions in row menu); private teams show lock icon; archived section collapsed |
| `TerminologyPage` | language tabs, 14-row grid (term, singular, plural, default shown as placeholder), live `PreviewPanel` (sidebar mock, list header, sample issue, email subject) | validation inline; Free shows "3 of 14 customisable" meter |
| `BrandingPage` | sections Logo/Favicon, Colours + tokens (inherited values shown greyed with "Instance default" badge and "Override"), `ContrastChecker` (live ratios), Email templates editor with preview and test-send (06), Footer/Legal per language, Domains table with `DomainVerifyCard` (record to add, copy button, "Check now", status timeline) | |
| `RegionalPage` | language list (enable, default, order), timezone combobox (search IANA), format selects with live sample, first weekday, working days, `BusinessHoursEmbed` (05 component) | RTL badge on RTL languages |
| `SecurityPolicyPage` | sectioned form over policy v1 (2FA per member type, providers, SSO-required domains, session age, IP allow-list with "your IP is X" check, guest invites, customer self-signup, API key/webhook policy, upload limit row via `SettingRow`) | save bar with diff summary; lockout warning from 409 |
| `PlanUsagePage` | plan card, usage meters (colour by state), features table with locked rows + upgrade links, over-limit banner (Free fall-back) | live via `usage.limit_*` realtime |
| `BlueprintsPage` | tabs Built-in / Custom / Imported; cards with verification badge, applied version + "newer version available" chip; actions Apply, Export, Save current as…, Import | |
| `ApplyWizard` | steps: 1 choose parts/teams -> 2 `MergePreviewTree` (virtualised tree grouped by part; tri-state checkboxes; add=ticked, change=unticked with diff expander, conflict/forbidden/unknown disabled with reason) -> 3 summary + draft/publish choice -> 4 result (links to affected admin pages, draft link) | stale-preview banner re-runs preview keeping ticks by item id |
| `DraftBar` | `{domain, subjectId, onPublished}` sticky bar: status, "Draft by X (updated 2 min ago)", Validate, Diff, Publish (opens publish dialog with comment + resolutions), Discard, History; below Plus renders a single "Save" (direct publish) | `conflicted` -> `ConflictResolver` (per path choose live/draft/edit) |
| `DiffViewer` | RFC 6902 + snapshots | side by side, group by entity (statuses, transitions, fields), collapse unchanged |
| `VersionHistory` | list with restore | |

### 9.3 Sync store and caching
| Entity | Slice | Source | Notes |
|---|---|---|---|
| `workspace` | `workspaceSlice` | bootstrap + sync | name, slug, plan_key, blueprint |
| `team` | entity adapter | bootstrap + sync | visible teams only (server-side privacy); tree selectors |
| `terminology` | `termsSlice` (map by language) | bootstrap, refetch on `terminology_epoch` | `useTerm('issue',{plural:true})` pure, memoised, no network; falls back like backend RULE-22 |
| `branding_effective` | | bootstrap | feeds CSS variables into Shadow DOM root (`:host { --dq-… }`) |
| `regional` | | bootstrap | formats, first weekday, RTL derived with user language |
| `setting_value` | entity adapter keyed `scope:id:key` | bootstrap = workspace map + my teams' settings; user scope | read by feature code through `useSetting(key,{team})` (local resolver identical to 8.4, so no server round trip) |
| `config_epochs` | | `/me`, realtime | compares and refetches changed kinds only |
Admin pages (non-synced): RTK Query endpoints with tags per epoch kind; cache key includes epoch; admin lists are small so no virtualisation except teams > 100, blueprint tree, domains.
Local indexes: teams by key (including aliases for identifier resolution), teams by parent (tree), settings by key.

### 9.4 Mutations
| Mutation | Optimistic | Rollback |
|---|---|---|
| Setting set/reset/lock | yes: store value + source updated at once (local resolver recomputes dependants) | on 4xx revert + toast with message; 409 `setting_locked` reloads values; each write queued with `Idempotency-Key` + `expected_version` from row |
| Team create/edit/reorder/private toggle | yes (temp id for create, replaced on response) | toast with Undo for reorder/edit; create failure removes temp row |
| Key change, re-parent, archive | **no** (confirm dialogs, server first) then store updates from response + realtime | n/a |
| Terminology, branding, regional, security policy, workspace general | form-level: save bar, optimistic apply to store after success within 100 ms of response; unsaved-changes guard on route change | field errors from `fields[]` |
| Draft edits | local document edits debounced 600 ms autosave `PATCH` with `expected_version`; 409 -> `ConflictResolver` | |
| Blueprint apply/import/export, domain verify | server first, progress | |
Server fallbacks: every list works without the sync store (direct REST) when IndexedDB is unavailable; offline: admin pages read-only with banner (config mutations are not queued offline except plain settings, which are, per ADR-012; security-sensitive writes are online-only).

### 9.5 Keyboard shortcuts (`08-keyboard-shortcuts.md`)
Reuse only: `G X` (team archive page = Archived teams list), `Mod+K` (command menu finds settings via `registrySearch` over `setting_defs` labels and admin pages, incl. "Terminology", "Apply blueprint", "Team settings: <team>"). In dialogs: `Enter` confirm, `Esc` cancel (documented in 08 general rules). No new shortcuts introduced.

### 9.6 i18n keys (catalogue prefix)
`admin.workspace.{general,terminology,blueprints,branding,regional,security,plan,danger}.*`, `admin.teams.{list,create,archive,reparent,keychange}.*`, `admin.teams.tabs.{general,members,workflow,cycles,triage,estimates,servicedesk,defaults,git,collaboration}`, `settings.source.{default,instance,workspace,team,role,user,locked_by,inherited_from,override_here,reset}`, `settings.def.<key>.label|description` (one pair per registry key, CI-enforced), `terms.<term_key>.{singular,plural}` (catalogue defaults), `blueprints.{verified,unverified,newer_available,merge.add,merge.change,merge.skip_exists,merge.conflict,merge.forbidden,merge.unknown}`, `config.draft.{bar,validate,publish,discard,conflict,restore}`, `usage.{ok,warning,reached,locked,upgrade}`, `errors.config.*` (section 7). Pseudo-locale tested.

### 9.7 A11y, responsive, Shadow DOM, smoothness
- Forms: label/description association, `aria-describedby` for source and lock text, error summary focus, source badges have text not colour only, lock icon `aria-label`. Tree: `role="tree"`, roving tabindex, `aria-level/expanded`, keyboard reorder (Alt+Up/Down), live region announces move results. Tabs: `role="tablist"` arrow nav. Diff viewer: not colour-only (+/- glyphs). Contrast checker output is readable text.
- Responsive: settings layout collapses menu to a drawer < 768 px; tab bar becomes a select; tables become cards; merge tree and diff stack; admin is usable (not optimised) on phone, editing config is allowed but bulk apply wizard warns "best on larger screen".
- Shadow DOM: dialogs/popovers render inside the shadow root (portal target = root); focus trap within root; combobox listboxes anchored in root; custom domain and logo previews use `<img>` (no host CSS leakage); theme tokens set on `:host`; no `document.title`/global key handlers; clipboard copy uses `navigator.clipboard` with fallback `execCommand` inside root.
- ADR-012 smoothness: setting toggles apply < 100 ms locally; no spinners for cached admin data; skeleton only on first load of a page; tab switches prefetch on hover; popover 120 ms; tree reorder snap without layout thrash; `prefers-reduced-motion` honoured; undo toast for reversible edits; max two stacked modals (wizard step dialogs are one modal with steps).

## 10. Work units

Legend: A=api, U=ui, I=infra, D=docs. All sizes assume one focused session.

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F03-01 | Contract + mocks | D/I | | `contract/config.yaml`, `mocks/config/*.json` | F2 | spec lints (spectral), generates Go stubs + TS client, mock server serves every operation with examples | M | all |
| F03-02 | Seeds, fixtures, test factories | A | | `internal/config/testkit/{factory,fixtures}.go`, `testdata/blueprints/*.json`, `testdata/packages/{valid,bad_checksum,forbidden,unsigned}.json` | 03 tables | factories create ws/teams/settings/drafts; fixtures load in <1 s | S | 03..08 |
| F03-03 | Epochs + registry loader/sync | A | | `internal/config/epochs.go`, `registry/*.json` (existing 3.29.1 keys + 8.5 keys), `registry/{load,sync}.go`, `registry/lint_test.go` | 03 0001 | boot upserts `setting_defs`; lint: unique keys, default validates, i18n keys exist, scopes non-empty | M | 04 |
| F03-04 | Settings resolver + store + cache | A | | `settings/{resolver,cache,store,validate}.go` | F03-03 | table-driven tests for chain, lock, inherit toggles (multi-level), instance_max clamp, 100 keys resolve < 1 ms from cache | M | 03-05 |
| F03-05 | Settings write path + locks + hooks | A | | `settings/{service,lock,scopehooks}.go` | F03-04 | Set/Reset/SetLock, optimistic version, `DeleteScope`, events, audit, authz-version bump on `team.inherit.access` | M | |
| F03-06 | Settings HTTP | A | | `http/settings_{defs,ws_get,ws_put,ws_delete,team_get,team_patch,team_put,team_delete}.go` | F03-05, F03-01 | contract tests pass; per-key atom mapping RULE-14; 409 `setting_locked` | M | 07 |
| F03-07 | Draft/publish engine | A | | `drafts/{service,publish,rebase,validate,versions,diff,adapters,store}.go` | 03 0010 | publish tx atomic with fake adapter; conflict+rebase; PublishDirect path; diff reorder=move | L | 05 |
| F03-08 | Drafts HTTP + jobs | A | | `http/config_{drafts_*,versions_*}.go`, `drafts/{purge_job}.go`, `versions_prune` job | F03-07 | contract tests; entitlement 402 below Plus; retention jobs | M | |
| F03-33 | Reference registry and remapper | api | | `internal/config/refs/{replace,remap,registry}.go` | 03 3.16 table | `refs.Replace(ctx, tx, referrerType string, referrerID uuid.UUID, targets []Ref) error` and `refs.Remapper` registry: `Register(targetType string, r Remapper)` where `Remapper.Remap(ctx, tx, targetType string, oldID, newID uuid.UUID) (changed int, err error)`; `refs.Remap(ctx, tx, targetType, oldID, newID)` fans out to all registered referrers (rules, views, widgets, webhooks, templates, SLA, macros, channel routes). Test: status deletion remaps 3 referrer kinds in one tx and reports counts | M | F06-07 |
| F03-09 | Teams service core | A | | `teams/{service,keys,closure,store}.go` | 01 `0008_teams` | create/update/key rules/alias/closure; tenant+privacy tests | L | 10 |
| F03-10 | Reparent + archive + move job | A | | `teams/{reparent,archive,move_job,settings_scope}.go` | F03-09, F03-04 | preview matches applied result; archive move job resumable; closure rebuilt; 02 stub for issues | L | |
| F03-11 | Teams HTTP | A | | `http/team_{list,create,get,patch,delete,archive,restore,keyimpact,reparentpreview}.go` | F03-09/10, F03-01 | contract tests incl. 404 privacy and error codes | M | |
| F03-12 | Terminology service + HTTP | A | | `terms/{service,cache}.go`, `http/terminology_{get,put}.go` | F03-03 | RULE-21/22; fallback chain; epoch bump; backend `Terms` used by email renderer stub | S | |
| F03-13 | Branding service + HTTP + sanitizer | A | | `branding/{service,tokens,sanitize,contrast,resolver}.go`, `http/branding_{get,put}.go` | 02 files API | RULE-24..26, XSS corpus rejected, contrast math tested | M | |
| F03-14 | Domains service + poller + resolver | A/I | | `domains/{service,poller_job,resolver,cors}.go`, `http/domains_*.go`, infra adapter `infra/domains/{dns,acm}.go` | F03-13 | status machine; poller retries; host resolution function test; CORS list updated | L | |
| F03-15 | Regional + security policy | A | | `regional/service.go`, `secpolicy/{service,lockout}.go`, `http/{regional,secpolicy}_*.go` | 01 schema, 05 calendar API (mock) | RULE-28..31; lockout detection tests | M | |
| F03-16 | Workspace general, delete, transfer, create | A | | `http/workspace_*.go`, `init.go` | F03-03, F03-18 | creation tx rolls back on failure; delete grace; slug rules | M | |
| F03-17 | Usage & limits view | A | | `usage/view.go`, `http/usage_get.go` | 06 usage/entitlements (mock) | meters, states, locked features list, <=30 s cache | S | |
| F03-18 | Blueprint core: package, verify, scan, import/export | A | | `blueprints/{package,verify,scan,importer,exporter,builtin,store}.go`, `http/blueprint_{list,get,import,export,create,archive,versions}.go`, built-in JSON embed from 03 section 7 | F03-01, 03 0011 | RULE-33..35/40 test corpus; built-ins verify; SSRF tests | L | |
| F03-19 | Blueprint merge preview + apply + appliers + Init | A | | `blueprints/{preview,apply,parts,update_job}.go`, `parts_f03/{terminology,settings,team_template}.go`, `testfakes/*.go`, `http/blueprint_{preview,apply}.go` | F03-18, F03-07, F03-05 | preview/apply parity test; additive idempotent (apply twice = second all `skip_exists`); stale preview 409; failure rolls back | L | |
| F03-20 | UI settings-kit | U | | `src/features/settings-kit/**` | F03-01 mocks | storybook states; resolver parity test with backend vectors (JSON fixtures shared) | L | 21 |
| F03-21 | UI config-drafts kit | U | | `src/features/config-drafts/**` | F03-01 mocks | DraftBar/Diff/Conflict/History with mock server; below-Plus single Save | L | 20 |
| F03-22 | UI workspace pages A: General, Terminology, Regional, Danger | U | | `src/features/admin-workspace/{General,Terminology,Regional,DangerZone}Page.tsx`, `useTerm`, `PreviewPanel` | F03-20 | `useTerm` pure; preview panel updates < 100 ms; dirty guard | M | 23, 24 |
| F03-23 | UI Branding + domains + Workspace security | U | | `.../{Branding,SecurityPolicy}Page.tsx`, `DomainVerifyCard`, `ContrastChecker` | F03-20 | contrast shown live; domain flow with mock; lockout error displayed | M | |
| F03-24 | UI Usage & limits | U | | `.../PlanUsagePage.tsx` | F03-01 | meters + locked rows + realtime update | S | |
| F03-25 | UI Teams list, tree, dialogs | U | | `src/features/admin-teams/{TeamsListPage,TeamTree,CreateTeamDialog,ReparentDialog,ArchiveDialog,KeyChangeDialog}.tsx` | F03-20 | DnD + keyboard reorder; preview rendering; virtualised at 500 teams 60 fps | L | |
| F03-26 | UI Team settings tabs | U | | `src/features/admin-teams/{TeamSettingsPage,tabs/*}.tsx` | F03-20, F03-25 | every `ui/admin-teams.md` key editable with source/lock; Members tab embeds F01 component | L | |
| F03-27 | UI Blueprints (list, import/export, apply wizard) | U | | `src/features/blueprints/**`, `admin-workspace/BlueprintsPage.tsx` | F03-21, F03-01 | wizard flow against mock incl. stale preview, unverified confirm | L | |
| F03-28 | Sync-store slices + command menu registry search | U | | `src/store/slices/{workspace,teams,terms,branding,regional,settings,epochs}.ts`, `registrySearch.ts` | F03-01 | bootstrap hydrates; epoch change refetches only that kind; Mod+K finds settings | M | |
| F03-29 | Contract tests | A | | `internal/config/contract_test.go` | F03-06/08/11/16/18/19 | every operation validated against `contract/config.yaml` (request+response), errors problem+json | M | |
| F03-30 | Security + tenant isolation + perf tests | A | | `internal/config/security_test.go`, `perf/config_bench_test.go` | all API | section 11 security and perf cases green | M | |
| F03-31 | E2E (Playwright, Floci) | U/A | | `e2e/f03/{bootstrap,teams,settings-lock,blueprint,drafts,domain}.spec.ts` | UI + API | section 11 e2e scenarios | L | |
| F03-32 | Docs and runbook | D | | `docs/ops/config-runbook.md`, update admin page links in the ui docs (no file ownership) | all | blueprint authoring guide, domain DNS guide, key rules | S | |
| F03-34 | Sync provider for team | api | | `internal/config/syncprov/team.go` | F03-09, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Team with `authz.SQL` projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test: leak matrix (guest, team change) and Hydrate(500 ids) p95 < 120 ms | S | F17-U14 |
| F03-35 | Plan checks: sub-team depth and Free no-extra-caps; workspace-create guard | A | | `internal/config/teams/depth_plan.go`, `internal/config/http/workspace_create_guard.go`, `internal/config/teams/depth_plan_test.go` | F03-09, F03-16 | depth: Free/Pro 0, Plus 1, Enterprise 5 (6th level rejected `sub_team_depth_exceeded`); `POST /v1/workspaces` returns 403 for non-super-admin while `workspaces.self_service_create` is off; Free terminology edit of all 14 keys succeeds (no 402) | S | F03-12 |
| F03-36 | Team permission defaults (workspace baseline a team may only tighten; Enterprise entitlement `team_permission_defaults`) (after first release, batch 27, proposal) | api | after | `internal/workspace/teamdefaults/{resolve,tighten,handler}.go`, `src/features/admin-workspace/TeamPermissionDefaults.tsx` | F03-09, F02-13 | settings `team_defaults.*` resolve workspace to team with a tighten-only check (`409 team_default_loosened`); locked state with `EntitlementLock`; off by default | M | none |
| F03-37 | Workflow, fields and config base migrations: data-model 03 section 12 steps 1, 3 to 6, 8, 11 to 14 (25 tables of domain 03, F06-01 keeps 0002 and 0007, U96 settings, F00-U105 config tables; size L) | api | | `db/migrations/config/<ts>_{languages_registry,transitions_acl_gates,team_issue_types_visibility,custom_fields,field_lifecycle,terminology_regional,blueprints,prefs_ui_strings,rls_and_grants,indexes_late}.sql` (names from 03 section 12; `setting_defs` is U96 and `config_epochs` is F00-U105, so step 1 here is `languages` plus the shared helper functions (the SQL function "config.bump(ws uuid, kind text)", the tenant RLS template and the `sort_key` collation check), not a file; timestamps: Missing specification) | F00-U06, F00-U58, F00-U105 | creates the 25 tables of domain 03 listed in COUNT-CHANGE-PROPOSAL.md as 03 section 3 defines them, `workflow_gates` without the `gate_type` FK-by-value to `gate_types(key)` (B47-3: F00-U108 adds that FK, after both tables exist, because `db/migrations-order.md` applies 03 before 06; this unit does not depend on U108), the SECURITY INVOKER helper function "config.bump(ws uuid, kind text)" in schema `config` of step 1 (kinds fields, workflow, terminology, settings, branding, regional, roles, rules; unknown kind, missing epoch row and a workspace other than the context raise coded errors; EXECUTE for `draqen_app` only; the realtime event is not part of the function), `resolve_custom_domain()` SECURITY DEFINER function of step 14, ENABLE and FORCE RLS, instance-row policies and the DELETE revoke on `statuses` of step 13; F03 section 3.3 prerequisites (0001, 0008 to 0011) hold; UNVERIFIED: F06-01 names `0002 ... 0007` and may already cover steps 3 to 6 (then the unit shrinks to steps 1 and 8 to 14); steps 15 and 16 (registry keys, built-in blueprints) are not in this unit | L | F03-01 |

## 11. Test plan

Unit
- Resolver: workspace+team+role+user chain; lock at workspace with team override ignored then appears after unlock; multi-level inherit with middle team toggled off; `instance_max` read clamp; deprecated alias keys (`service_desk.show_sla_to_customers` -> `customers.show_sla_due`).
- Key rules table (50 cases: regex, reserved, alias collisions, re-take own alias, 20-alias cap), slug rules, token sanitiser corpus (100 injection strings), HTML sanitiser, contrast math vs reference values, canonical JSON (RFC 8785 vectors), Ed25519 verify, exclusion scan (emails, URLs with credentials, `webhook_url` keys, nested arrays).
- Merge matching: seed key, natural key, conflict, never-overwrite property test (random workspaces x random packages: no existing row changes unless ticked).
Contract (OpenAPI conformance): every operation of section 4.2 against responses/requests, incl. problem+json codes `setting_locked`, `key_taken`, `preview_stale`, `entitlement_required`, `ratelimited`.
Integration (docker/Floci, Postgres 16 + RLS):
1. Create workspace with each built-in: all expected rows, epochs, calendars, application row; rerun creation of same slug 409.
2. Failure injection in applier N -> no workspace row, no leftover teams/settings.
3. Additive apply twice: second preview all `skip_exists`; ticked change overwrites exactly selected item; stale preview 409.
4. Draft publish with two concurrent publishers: one wins, other `draft_conflicted`; rebase merges disjoint edits, reports overlapping.
5. Re-parent preview equals post-apply resolved values for 200 random settings; closure matches recursive CTE after 1000 random moves.
6. Team archive `move` with 20k issues (stub 02): job resumes after kill, final counts equal.
7. Domain verify: DNS mock returns token after N polls -> `active`; 24 h timeout simulated -> `failed`.
8. Downgrade Plus -> Free: private teams remain; creation blocked; `draft_publish` off: PublishDirect still versions.
Security
- Tenant isolation: for every endpoint, user of workspace B gets 404 on workspace A ids (teams, drafts, versions, blueprints custom, domains); RLS test with `app.workspace_id` of another tenant returns zero rows; `resolve_custom_domain` returns only active rows and leaks nothing about other tenants.
- Private-team IDOR: non-member GET/PATCH/archive/settings of private team -> 404; `include_private` without atom ignored (403); sync stream never contains the team.
- Atom matrix test: each role x each operation vs `catalogs/permissions.md` grants (Developer lead can edit team settings areas per grants only).
- Injection: blueprint package with `__proto__`, huge depth (JSON depth > 64 rejected), billion-laughs-style repeated refs, 2 MB+ rejected, zip not supported; SSRF URL import (`http://169.254.169.254`, DNS rebinding, redirect to private) blocked; stored XSS via team name/description/term/branding/footer (rendered escaped in UI; HTML only through sanitiser); CSS token injection.
- Audit entries exist for security-level operations; no secrets in logs/audit (blueprint content logged by checksum only).
- Lockout: policy changes that would lock out admin rejected.
Performance (budget 15)
| Scenario | Target |
|---|---|
| `GET /v1/teams?tree=true` with 500 teams | p95 < 50 ms server |
| `GET /v1/teams/{id}/settings` (80 keys) | p95 < 30 ms (cached epoch) |
| Settings write | p95 < 60 ms |
| Merge preview, 4 parts, 400 items | p95 < 800 ms; apply < 3 s |
| Publish draft 1.5 MB fields doc | p95 < 2 s |
| `GET /v1/workspace/usage` | p95 < 100 ms |
| UI: toggle a setting visible change | < 100 ms; teams tree 500 rows 60 fps; settings page route change < 100 ms warm |
| Bundle: admin features lazy chunks, settings-kit in shell chunk < 8 KB gz | CI budget |
Accessibility: axe on every page and dialog; keyboard-only run through team creation, re-parent (keyboard alternative), apply wizard; screen reader names for source badges; contrast checks on both themes; reduced motion.
i18n pseudo-locale: every string in the new pages expands 40 %, no truncation breakage; RTL (`ar`) mirrored layout snapshot for settings pages and tree; term interpolation with Russian-style plural forms (`forms`) falls back correctly.
Migration tests: registry sync idempotent across two boots; removed key -> `deprecated_at`; built-in blueprint seed checksums stable; seeds run on empty and populated DB.
E2E: (1) new workspace via Software blueprint -> teams, statuses, terminology visible; (2) rename "Issue"->"Ticket", sidebar and list header change without reload; (3) lock `comments.allow_threads` at workspace, team page shows locked + ignored override; (4) re-parent team with preview; (5) export blueprint, import into second workspace (unverified path with confirm); (6) workflow draft edit by user A, user B sees banner, publish, restore; (7) add custom domain through verify mock; (8) plan page upgrade chips on Free.

## 12. Observability

- Logs (structured): `workspace_id, actor_type, actor_id, request_id, module=config, op, domain, subject_id, setting_key, scope_type, team_id, blueprint_key, blueprint_version, application_id, draft_id, config_version, epoch_kind, entitlement_key, result`. Never log setting values for `is_sensitive` keys or blueprint content.
- Metrics (Prometheus/CloudWatch EMF): `config_settings_write_total{scope,key_category,result}`, `config_settings_resolve_duration_ms`, `config_settings_cache_hit_ratio`, `config_epoch_bumps_total{kind}`, `config_draft_publish_total{domain,result}`, `config_draft_publish_duration_ms`, `config_draft_conflicts_total`, `config_team_ops_total{op}`, `config_team_archive_move_issues_total`, `config_blueprint_apply_total{mode,result,verification}`, `config_blueprint_import_total{result,reason}`, `config_blueprint_apply_duration_ms`, `config_domain_status{status}`, `config_domain_poll_failures_total`, `config_usage_view_duration_ms`.
- Traces: span per publish step (lock, validate, apply per adapter, version insert, outbox), per blueprint part applier, `Init`.
- Alarms: publish failure rate > 5 % 15 min; blueprint apply failure > 0 for built-ins at creation (page: workspace creation broken); domain poller stuck (`pending` > 24 h count rising); `archive_move` job age > 1 h; settings resolve p95 > 5 ms; epoch bump contention (lock wait > 500 ms); registry sync failure at boot (deploy blocks).
- Dashboards: "Config health" (publishes, conflicts, rollbacks, apply results, domain statuses, archive jobs, cache hit ratio, p95s).
- Audit queries: `audit_log` filter `entity in (setting, team, blueprint, config_version, workspace_domain, security_policy)`.

## 13. Rollout

- Entitlements/flags: no new entitlement keys. Flags: `workspaces.self_service_create` (instance, default OFF in every deployment, D-F03-4; only the instance super admin creates workspaces), `blueprints.url_import` (default on), `config.drafts_enabled` mirrors `draft_publish` (not a flag; entitlement). Instance setting `blueprints.require_signature` (default false), `blueprints.url_allowlist`.
- Migration order: 03 migrations 0001, 0008-0011 (prerequisites) -> `0015_f03_registry_keys` -> `0016_builtin_blueprints` -> deploy API -> deploy UI. Registry sync runs at boot; a new registry key ships only with its i18n label/description (CI).
- Backfills: existing dev workspaces get missing `config_epochs`, `workspace_languages`, `workspace_regional` rows and `team.inherit.*` defaults (absent row = true, no backfill needed) via idempotent job `config.backfill_f03` run once.
- Kill switches: `blueprints.apply_enabled` instance flag (disables additive apply and import, not creation), `domains.verify_enabled` (stops poller), `config.drafts_enabled=false` forces direct publish. Rollback: settings/drafts schemas are additive; code rollback safe.
- Docs to update: `ui/admin-workspace.md` (terminology not plan-limited; slug policy), `ui/admin-teams.md` (inheritance toggles as keys), `data-model/03` (D-wfc-6 resolution, new keys), `16-editions-and-plans.md` (sub-team depth Plus 1 / Enterprise 5, schema ceiling 5), runbook (F03-32).

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F03-1 | Where sub-team inheritance toggles live (03 D-wfc-6 says `teams.inherit_flags`, 01 3.12.1 and its migration say registry keys `team.inherit.*` and no column) | registry keys (01) / jsonb column (03) | **Registry keys `team.inherit.*` (01 is the schema owner and its migration is later)**; 03 resolver text changes to read keys | If column chosen, add 01 migration + change resolver `teamInherits`; API shape unchanged |
| D-F03-2 | Sub-team depth | raise 01 cap to 5 / keep 3 | **ANSWERED (batch 6): Plus 1 level, Enterprise 5 levels; 01 trigger and closure cap raised to 5** | none |
| D-F03-3 | Slug change keeps old slug as redirect? | no / alias for 30 days | **No redirect; 1 change per 24 h; warn** | Broken bookmarks/integrations; alias table later (additive) |
| D-F03-4 | Self-service workspace creation | flag / instance-admin only | **ANSWERED (batch 6): only the instance super admin creates workspaces; flag exists but is off** | none |
| D-F03-5 | Free plan terminology limit | 3 terms / none / all | **ANSWERED (batch 6): no extra Free limits (Linear's only); RULE-21 cap removed** | none |
| D-F03-6 | Regional PUT with business hours: atomic across 05 or sequential | atomic (in-process call, one tx) / sequential with partial-success message | **Sequential** (05 is its own module, API call), error text if second fails | Admin sees partial save; make atomic when 05 exposes a tx-scoped function |
| D-F03-7 | Blueprint registry URL: allow any https host or allow-list | any with SSRF guard / allow-list only | **Any https with SSRF guard; optional allow-list** | Allow-list-only is safer for on-prem; flip default via instance setting |
| D-F03-8 | Team archive `move`: synchronous for small teams | always job / sync under 500 issues | **Always job** (consistent UX, resumable) | Slight delay for tiny teams |
| D-F03-9 | Restoring an archived team: bring moved issues back | no / optional undo within 7 days | **No** (restore flips flag only) | Support requests; add journal-based undo later |
| D-F03-10 | Who may create custom blueprints on Pro | `blueprint_custom` from Pro (per catalogue) / Plus | **Pro** (catalogue value) | Commercial only |

## 15. Definition of done

- [ ] Contract `contract/config.yaml` merged; mocks serve all operations; generated clients used by UI.
- [ ] All 15 data-model prerequisites present; no DDL shipped by F03 except seeds; registry keys (3.29.1 + 8.5) synced with i18n labels.
- [ ] Every RULE-1..51 has at least one automated test referencing its id in the test name.
- [ ] `config.Init` creates a fully usable workspace for each built-in blueprint; failure rolls back everything.
- [ ] Settings API returns value + source + lock for every key; lock behaviour and ignored overrides verified; resolver parity vectors shared between Go and TS pass.
- [ ] Draft/publish engine used by at least one real adapter (workflow or fields) in staging; below-Plus direct publish works.
- [ ] Teams: private, sub-team, re-parent preview == applied result, key change with alias redirects, archive with disposition, tenant/private-team IDOR tests green.
- [ ] Terminology (14 terms) re-renders live; backend `Terms.Term` used by emails.
- [ ] Branding inheritance, token/HTML sanitising, contrast report, custom domain full flow incl. CORS allow-list.
- [ ] Regional (languages, tz, formats, weekday, RTL derived) and security policy page incl. lockout protection.
- [ ] Blueprint: built-ins signed and verified, custom save-as, export/import with verified/unverified paths, merge preview, additive re-apply idempotent, update-available hint.
- [ ] Usage & limits page shows limits, locked features, realtime warnings.
- [ ] Security tests (tenant isolation, IDOR, SSRF, injection) green; audit levels as section 6.
- [ ] Performance targets of section 11 met in CI; bundle budget respected.
- [ ] Accessibility, RTL, pseudo-locale checks pass; Shadow DOM portal tests pass.
- [ ] Observability dashboard and alarms deployed; runbook merged; docs listed in section 13 updated.
- [ ] No open questions other than D-F03-1..10 (all implemented with the stated default).

### Batch 27 notes (Nov 24 2026)
- **Blueprints:** the Software blueprint now ships the Epic type **disabled** per team (ADR-015 R4); admins switch Epics on in team settings. Support and Blank were already without it.
- **Team nesting with settings inheritance is already specified** (checked, no new unit): `teams.parent_team_id`, `team_closure`, depth cap 3 and plan cap, settings resolution workspace to ancestors to team (`ancestorsRootFirst`), re-parent preview RULE-11, F03-09, F03-25. Observed Linear: sub-teams inherit settings and roll up into the parent's views.
- **Team permission defaults that teams can only tighten** (observed Linear, Enterprise-gated): proposal awaiting owner, entitlement `team_permission_defaults` (Enterprise), settings `team_defaults.*` (`data-model/03`), unit F03-36 (`after`).
- **Create-team dialog:** spec in `ui/admin-teams.md` 1b (F03-25).
