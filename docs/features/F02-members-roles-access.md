# F02 Members, roles and access

Status: draft (conventions v2)
Phase: 1     Priority: P0     Stream: S1 (Identity and access) + UI `admin-access`, `customer-people`, `issue-share`
Depends on: F1 (repo/CI), F2 (contract kit), F3 (core backend kit: router, `authz.Can`, RLS middleware, outbox, entitlements, `config_drafts` framework), F4 (UI kit), F26 (sync store; this doc declares its entities)
Blocks: F03 (auth realms and login call `identity.*`), customers/service desk (05 streams), every feature that calls `authz.Can`/`authz.Plan`

---

## 1. Summary and scope

### 1.1 What this feature delivers
The whole "who can do what" surface of a workspace, end to end (API + admin UI + customer-admin UI + share dialog):

| Area | Delivered |
|---|---|
| Members | list/filter/search, profile edit (title, expiry, customer, organisation), role change, suspend/unsuspend, remove (with reassign), approve/deny pending (domain-join approval), ownership transfer, last-owner protection |
| Invitations | single, bulk CSV (<= 500 rows, dry-run validation), guests with mandatory expiry, resend/revoke, accept flow (`identity.RedeemInvitation`), share-by-email (invite a guest straight from an issue) |
| Groups | manual groups (internal, customer, guest-homogeneous), members, roles assigned to groups |
| Roles | 12 built-in roles + custom roles (clone, base role chain), blueprint reset |
| Permission matrix editor | draft/publish with diff, impact, validation, version history, restore, export/import JSON, compare mode, scoped overrides (team, project, issue type, customer, label; field and transition are dynamic atoms) |
| Role assignments | scoped, optionally time-boxed grants to users and groups (`role_assignments`) |
| Customers (admin side) | customer admins manage the users of their own organisation; staff manage any organisation's people |
| Issue shares | guest/customer shares at View/Comment/Edit with expiry |
| Access tools | View as (intersection), why-can't-I explainer, access requests (internal only), temporary elevation (admin approval), access review report with per-item decisions and sign-off |
| Hooks | seat accounting (`seats.Check`, `GET /v1/seats`), placeholder claim and user merge (`reassign_user` job), cross-company organisations, authz cache invalidation (`authz.invalidated`, SSE sys channel, `authz_version`) |

### 1.2 Out of scope (owned elsewhere)
- Login, realms, SAML/OIDC, sessions, SCIM, API keys, Applications, security policy editor (F03 "auth and security"; Stage 1 review: no F03 document with that scope exists and the owner assigned SCIM to this feature on Dec 5 2026 (batch 44, B44-9; Phase 3, beside SAML; the SCIM specification itself - routes, contract, units - is a Missing specification and is not written yet); this feature only reads `security_policy` and requests two additions, section 3.3).
- The evaluator itself (`authz.Can`, `authz.Plan`, `authz.SQL`) is delivered by F3; F02 supplies its data source (`authzcache` snapshot loader) and the explain/what-if layer.
- Workflow transition restrictions (`workflow_transition_acl`, workflow editor, F-workflow). The matrix shows transitions as a read-through link ("restricted in workflow X", deep link), never as editable cells (D-identity-11).
- Issue security levels (S1 doc, 02 tables). Customers, contacts, visibility modes (05 / F-servicedesk): F02 only manages **membership** of customer organisations.
- Billing proration (06): F02 provides `seats.Check` and the `seat.changed` trigger contract; 06 consumes.
- Instance admin console and organisations at instance level (F-instance): F02 provides the workspace-side organisation page (cross-company mode).

### 1.3 Launch scope
Everything above ships at launch except: (a) Developer-lead "team-scoped admin" UI for access requests ships in Phase 2 of this feature but the API supports it from day one; (b) org-owned custom roles (D-F02-9) and SCIM-synced groups UI (read-only display only).

### 1.4 Links
UI: `ui/admin-access.md` (binding), `ui/customers-support.md` (customer detail > Contacts), `ui/shell.md` (view-as banner slot), `ui/issue-detail.md` (share button). ADR-006 (auth realms), ADR-008 (authorization), ADR-012 (sync store), ADR-010 (API style). Data model: `data-model/01-identity-access.md` sections 3.9-3.11, 3.14-3.19, 3.23-3.27, 4.1-4.8, 11; `data-model/99-reconciliation.md` R1, R9, R14, R21-R23, S7-S10; `catalogs/permissions.md` 1.x; `catalogs/addenda/01-*.md`; `features/S1-issue-security-levels.md` (layer L1b).

---

## 2. Dependencies

### 2.1 Interfaces consumed
| From | Interface (exact) | Assumption |
|---|---|---|
| F3 | `authz.Can(ctx, actor Actor, atom string, res Resource) (Decision, error)`; `authz.Plan(ctx, actor, atom) (Plan, error)`; `authz.SQL(plan Plan, alias string, cols Cols) (frag string, args []any)` | F3 owns the evaluator algorithm of 01 section 4.2; it asks F02 for `authzcache.Snapshot` (below) and must expose `Decision.Matched []Match` for explain |
| F3 | `tx.Run(ctx, ws, actor, fn func(tx Tx) error)` which calls `app.set_context(...)`, gives `tx.Outbox().Emit(evt)` and `tx.Audit(rec)` | outbox write is in the same transaction; audit rows written for events whose catalogue audit level is `log` or `security` |
| F3 | `entitlements.Has(ctx, ws, key string) bool`, `entitlements.Limit(ctx, ws, key string) (int64, bool)` | keys: `custom_roles`, `groups`, `guest_access`, `customers`, `access_tools`, `access_reviews`, `cross_company`; limit `members.max` |
| F3 / 03 | `config.Drafts.Get/Put/Discard(ws, domain="roles", subject=nil)`, `config.Versions.List/Get/Append`, `config.Bump(ws, "roles")` | `config_drafts` row per workspace for domain `roles` (R23); optimistic `version`; `base_version` conflict -> 409 |
| 03 | `settings.Get(ws, key, scope)` for `security.admins_see_all`, `rules.leads_can_manage`, `team.inherit.access`; `settings.DeleteScope(tx, scope, id)` | readable from the snapshot; writers call `identity.BumpAuthz` |
| 03 | `workflow_transition_acl` (read only, deep link) | |
| 02 | `files.Put(ctx, purpose, bytes) FileID` (access review CSV, role export), `issues.port.GetHeader(ctx, id) IssueHeader{ID, Identifier, TeamID, CustomerID, Visibility, SecurityLevelID}` | share dialog reads issue header through 02 service interface, never the repo |
| 02 | `issues.port.CountOpenAssignedTo(ctx, ws, userID)`, `issues.port.ReassignOpen(tx, ws, from, to)` (offboard) | via `reassign_user` registry (R21), not direct SQL |
| 05 | `customers.Get(ctx, id) Customer{ID, Name, OrganizationID, VisibilityMode}`, `identity.set_member_customer` is **ours** (05 calls it) | |
| 06 | `billing.seat_policy(ws) jsonb` (SQL fn), `notifications.Enqueue(tx, type, user_ids, payload)`, `jobs.Register(kind, schedule, handler)`, `email.Queue(tx, template, to, vars)` | notification types `access_request`, `system_notice` already exist |
| F03 | `auth.Reauth(ctx, maxAgeS int) error` (checks `auth_time`), `auth.IssueViewAsToken(claims) (string, error)`, `auth.RevokeSessions(tx, ws, user_id)` | |
| F26 | sync store API: `store.registerEntity(name, schema, indexes)`, `store.applyTombstone(entity,id)` | |

### 2.2 Interfaces provided (Go; package `internal/identity`)

**Frozen by F00-U00 (PR 1, Nov 23):** `identity.Principal`, `identity.Workspace` and `identity.Membership` are declared in `internal/identity/ports.go` (the types `tenancy.Resolution` and `tenancy.Middleware` use); F02 extends them by fields only and does not rename them. `tenancy.Middleware` is implemented in a separate adapter package, not inside `identity` (import cycle). `authz.SnapshotLoader` gains `Epochs(ctx, q, ws, user) (reqctx.Epochs, error)` instead of `Version`; `WorkspaceSnapshot` carries `RolesEpoch`, `ActorSnapshot` carries `Epochs`.
```go
// authzcache: data source for F3's evaluator and for explain
package authzcache
type Snapshot struct {
    Workspace   uuid.UUID
    Version     int64                       // workspaces.authz_version it was built from
    Roles       map[uuid.UUID]*Role         // flattened base chain, cells grouped
    Teams       TeamIndex                   // closure, privacy, inherit.access, org
    Atoms       map[string]AtomMeta         // from permission_atoms (cached forever per deploy)
    ClosedFields ClosedSet                  // 01 4.2 step 10, per scope chain
    Settings    SnapshotSettings            // security.admins_see_all, rules.leads_can_manage per team
    Policy      SecurityPolicy              // workspaces.security_policy (v1)
}
type Loader interface {
    Get(ctx context.Context, ws uuid.UUID) (*Snapshot, error)               // checks version, reloads on mismatch
    ActorView(ctx context.Context, s *Snapshot, m Member) (*ActorView, error) // per-user: assignments, groups, team memberships (lazy, per-request)
    Invalidate(ws uuid.UUID)                                                // drop local entry (called on authz.invalidated)
    WithDraft(s *Snapshot, doc RolesDraftDoc) *Snapshot                     // what-if for explain
}

// transactional helper every identity mutation calls once per tx
package authzinv
func MarkDirty(tx Tx, scopes []Scope, userIDs []uuid.UUID)  // coalesced; at commit: bump workspaces.authz_version once + emit ONE authz.invalidated
```
```go
// seats
package seats
type Usage struct{ Units decimal.Decimal; ByType map[string]int; Limit *int64; Policy json.RawMessage; PendingInvites int }
func Check(ctx context.Context, tx Tx, ws uuid.UUID, memberType string) error   // returns *ErrSeatLimit{Used, Limit} (HTTP 403 seat_limit_reached)
func Current(ctx context.Context, ws uuid.UUID) (Usage, error)

// provisioning (called by F03 login and by 05/importers)
package provision
func RedeemInvitation(ctx, tokenHash []byte, identity AuthIdentity) (Member, error)
func ClaimPlaceholderOrStub(ctx, tx Tx, ws uuid.UUID, user User, verifiedEmail string) (Member, claimedAs string, err error) // may return merge into existing active user
func JoinByDomain(ctx, tx Tx, ws uuid.UUID, email string, realm Realm) (*Member, error)  // approval/auto_join rule
func SetMemberCustomer(ctx, tx Tx, ws, userID uuid.UUID, customerID *uuid.UUID) error   // 05 R-1 contract (identity.set_member_customer)
func CreatePlaceholder(ctx, tx Tx, ws uuid.UUID, in PlaceholderIn) (User, error)         // identity.create_placeholder
func CreateStub(ctx, tx Tx, ws uuid.UUID, email, name string, customerID *uuid.UUID) (User, error)

// membership directory for pickers / mentions (L1c applied inside)
package directory
func Search(ctx, actor Actor, q string, types []string, first int, after Cursor) (Page[PersonLite], error)

// shares (called by 02 issue endpoints for the "shared with" chip, and predicates in 4.4 read the table directly)
package shares
func ForIssue(ctx, actor Actor, issueID uuid.UUID) ([]Share, error)
```
Events and REST: sections 4 and 5. Store entities: `me_permissions`, `roles`, `groups`, `people` (directory), `seat_usage`; tombstone change type `access_revoked`.

---

## 3. Data

### 3.1 Tables used (no redefinition)
| Table | Owner | Used for |
|---|---|---|
| `users`, `workspace_members`, `invitations`, `invitation_teams`, `domain_join_rules` | 01 §3.2, 3.9, 3.10, 3.8 | members, invitations, domain approval |
| `roles`, `role_permissions`, `role_assignments`, `permission_atoms` | 01 §3.15-3.18 | matrix, overrides, assignments |
| `groups`, `group_members` | 01 §3.19 | groups |
| `teams`, `team_members`, `team_closure` | 01 §3.12-3.14 | scope pickers, owner routing |
| `access_requests`, `elevations`, `view_as_sessions`, `access_reviews` | 01 §3.23-3.26 | access tools |
| `issue_shares` | 01 §3.27 | shares |
| `organizations`, `workspace_organizations` | 01 §3.11 | cross-company |
| `organization_grants(grantor_org_id, grantee_org_id, scope_type, scope_id, level, expires_at, granted_by_id)` | 01 (added by the data-model owner; Enterprise, cross-company mode) | cross-company authorisation, 4.4 and 7.9 |
| `workspaces` (`security_policy`, `authz_version`, `mode`) | 01 §3.1 | policy, cache version |
| `config_drafts`, `config_versions`, `config_epochs` | 03 | roles draft/publish |
| `customers`, `customer_contacts` | 05 | customer-admin side |
| `audit_log`, `outbox`, `jobs`, `entitlements`, `workspace_plans` | 06 | audit, events, jobs, limits |

### 3.2 New tables (owned by F02, migrations under `db/migrations/identity/`; request to 01 owner to adopt into `01-identity-access.md`)
**`invitation_shares`** (share-by-email: a guest invited from an issue gets the share on acceptance)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | |
| invitation_id | uuid | no | composite FK `(workspace_id, invitation_id) -> invitations` ON DELETE CASCADE |
| issue_id | uuid | no | composite FK `(workspace_id, issue_id) -> issues` (deferred migration) |
| level | text | no | `view`,`comment`,`edit` |
| note | text | yes | <= 500 |
Constraints: unique(invitation_id, issue_id); unique(workspace_id,id). Index `(workspace_id, issue_id)`. RLS tenant. Retention cascades with the invitation (180 d after non-pending). Trigger: invitation `member_type` must be `guest` or `customer`.

**`access_review_items`** (per-row evidence and reviewer decisions; `access_reviews.summary` stays the roll-up)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | |
| review_id | uuid | no | composite FK to `access_reviews` ON DELETE CASCADE |
| kind | text | no | CHECK in `member`, `inactive_user`, `guest_expiring`, `elevation_active`, `scoped_override`, `admin_or_owner`, `external_no_expiry`, `stale_invitation`, `assignment_expiring` |
| user_id | uuid | yes | subject user |
| role_id | uuid | yes | |
| ref_id | uuid | yes | assignment / override / elevation / invitation id |
| detail | jsonb | no | schema v1 `{"v":1,"role":"Developer","last_active_at":..., "scope":{"type":"team","id":...,"name":"ENG"}, "expires_at":..., "days_inactive":n}` (no secrets) |
| decision | text | yes | CHECK in (`keep`,`revoke`,`flag`) |
| decided_by_id | uuid | yes | |
| decided_at | timestamptz | yes | |
| decision_note | text | yes | <= 500 |
| applied_at | timestamptz | yes | set when a `revoke` decision was executed |
Indexes: `(workspace_id, review_id, kind, id)` (items list keyset, tab per kind); `(workspace_id, review_id) WHERE decision IS NULL` (sign-off blocker count). RLS tenant. Retention = review.

### 3.3 New columns / policy keys requested from other owners
| To | Table.column / key | Type | Reason |
|---|---|---|---|
| 01 | `view_as_sessions.target_customer_id` | uuid null, composite FK `customers` | customer-mode preview of a customer role for a given organisation |
| 01 | `groups.organization_id` | uuid null, composite FK `workspace_organizations`; trigger: null unless `workspaces.mode='cross_company'` | L1c group separation (01 4.4 mentions it, column absent) |
| 01 | `security_policy` v1 keys `customer_admin_policy: {"can_invite": true, "can_grant_admin": false, "max_pending_invites": 50, "can_approve_domain_joins": true}` and `bulk_invite: {"max_rows": 500}` | jsonb | customer-admin limits (D-F02-6); schema file `schemas/security_policy.v1.json` gets the keys with those defaults (additive, no version bump) |
| 01 | index `users (lower(name), id)` | | Members default sort `name` keyset |
| 01 | index `workspace_members (workspace_id, member_type, expires_at) WHERE expires_at IS NOT NULL AND status='active'` | | contractor/guest expiry job |
| 06 | entitlement limit `groups.max` (existing in 01 §12), plus `bulk_invite` per-day rate class `invite` | | abuse control |

### 3.4 Indexes relied on (all exist in 01 unless in 3.2/3.3)
`workspace_members (workspace_id,status,member_type,role_id)` members list; `(workspace_id,last_active_at DESC NULLS LAST,id)`; `(workspace_id,customer_id) WHERE customer_id IS NOT NULL` customer admin list; `(workspace_id,role_id)` role delete guard and publish impact; `role_assignments (workspace_id,user_id) WHERE revoked_at IS NULL`, `(workspace_id,role_id) WHERE revoked_at IS NULL`, `(expires_at) WHERE revoked_at IS NULL AND expires_at IS NOT NULL`; `role_permissions (workspace_id,permission)` explainer and impact; `(workspace_id,scope_type,scope_id)` override list; `invitations (workspace_id,status,created_at DESC,id)`; `access_requests (workspace_id,status,created_at DESC,id)`, `(workspace_id,resource_type,resource_id) WHERE status='pending'`; `elevations (workspace_id,status,expires_at) WHERE status='active'`; `issue_shares (workspace_id,issue_id)`.

### 3.5 Migration ordering
F02 owns no DDL of 01's tables. Own migrations (after 01's `0013_authz_triggers`, before `0014_deferred_fks` completes for `invitation_shares.issue_id`):
1. `identity/0019_invitation_shares` (table; issue FK deferred to `0014`).
2. `identity/0020_access_review_items`.
3. `identity/0021_view_as_target_customer`, `0022_groups_organization`, `0023_member_directory_indexes` (`CREATE INDEX CONCURRENTLY`).
4. `identity/0024_security_policy_keys` (schema + backfill defaults into `workspaces.security_policy`, expand/contract: keys optional at read, defaults in code).

---

## 4. API contract

Conventions: `12-api-conventions.md` (keyset `first/after`, `page_info`, problem+json, `expected_version`, `Idempotency-Key` 24 h on POST/PATCH). Members are addressed by **user id** (`{user_id}`), unique per workspace. All mutations return `{ success, <object>, last_sync_id }`. `x-draqen` per operation: `permission` (atoms, ANY of; scope in brackets), `entitlement`, `rate_cost` (points), `idempotent`, `expected_version`.

### 4.1 Error codes added by this feature (problem `code`)
| code | HTTP | meaning |
|---|---|---|
| `seat_limit_reached` | 403 | `extensions {seats_used, seats_limit}` |
| `last_owner` | 409 | operation would leave no active Owner |
| `member_type_ceiling` | 422 | atom/role not allowed for member type (`fields[]` names the atoms) |
| `protected_atom` | 422 | tried to deny/remove an `is_protected` atom on Owner |
| `role_in_use` | 409 | role referenced by members/assignments/invitations/domain rules (`extensions.counts`) |
| `draft_conflict` | 409 | `base_version` of the roles draft differs from live (`extensions.live_version`) |
| `draft_invalid` | 422 | publish blocked by validation (`extensions.validation` per 03 schema) |
| `guest_expiry_required` / `guest_expiry_too_long` | 422 | guest without expiry / beyond `guest_invites.max_days` |
| `policy_disabled` | 403 | feature switched off in `security_policy` (`extensions.policy`) |
| `reauth_required` | 401 | step-up needed (ownership transfer, owner role changes) |
| `self_approval_forbidden` | 403 | requester = approver |
| `escalation_forbidden` | 403 | approver/granter would grant atoms they do not hold |
| `elevation_not_eligible` | 403 | role/user not in `elevation.eligible` |
| `view_as_read_only` | 403 | write attempted with a view-as token |
| `merge_precondition_failed` | 409 | `reassign_user` preconditions (`extensions.reason`) |
| `invitation_invalid` | 410/404 | token expired/revoked/unknown (same body for unknown and revoked) |
| `member_exists` | 409 | email already an active member |
| `cross_company_disabled` | 403 | workspace not in cross-company mode |
Standard: `forbidden`, `not_found`, `conflict`, `validation_failed`, `entitlement_required`, `ratelimited`, `gate_failed` (never produced here; listed for client generic handling of `422` bodies).

### 4.2 Rate-limit costs
List endpoints: 1 per object returned (cap by `first`). Single read 1. Writes 5. `POST /invitations` 5 per invitation; `bulk` 20 + 0.2 per row; draft `PUT` 20; publish 50; explain 10; access-review generate 100; CSV export 50.

### 4.3 `contract/identity.yaml` (OpenAPI 3.1 fragment; merged by tooling)
**Permission convention for this fragment (owner decisions A3 and A4, Dec 10 2026; tool support api #166; sweeps api #176, #177, #178):** `x-permissions` lists ALL atoms an operation needs or accepts, never only the first atom plus a comment. With two or more atoms set `x-permissions-mode: any|all` (canonical extension, default `all`; `any` where the doc says ANY-of or "own | broader"); the mode is invalid on a single atom and `dq gen` rejects any other value. Public operations use `[none]` (only with `x-auth: public` or `security: []`); operations any signed-in user may call use `[authenticated]` (only with `x-auth: bearer`; it is not an atom). Both must be the only entry of the list. Where the atom depends on a body value, record the stricter `all` and note the reading in `contract/PASTE-LOG/<fragment>.md`; `x-permissions-conditional` is not decided (OWNER). Detail: `docs/build/PARALLEL-LANES.md` section 10. The as-built `contract/identity.yaml` (api #146, 26 multi-atom operations) is swept by lane B (not started as of Dec 11 2026); until then an operation that lists one atom here may need a second atom and a mode in the contract.

```yaml
openapi: 3.1.0
info: { title: Draqen identity and access, version: 0.1.0 }
tags: [ {name: members}, {name: invitations}, {name: groups}, {name: roles}, {name: assignments}, {name: shares}, {name: customer-people}, {name: organizations}, {name: access-tools} ]
paths:
  /v1/members:
    get:
      tags: [members]
      operationId: listMembers
      summary: "List members with filters"
      x-draqen: { permission: ["member.read"], rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: q, in: query, schema: { type: string, maxLength: 120 }, description: name or email trigram search }
        - { name: member_type, in: query, schema: { type: array, items: { enum: [internal, customer, guest] } }, style: form, explode: false }
        - { name: status, in: query, schema: { type: array, items: { enum: [active, pending, suspended, placeholder, removed, invited] } }, style: form, explode: false, description: "invited is derived from invitations" }
        - { name: role_id, in: query, schema: { type: string, format: uuid } }
        - { name: team_id, in: query, schema: { type: string, format: uuid } }
        - { name: group_id, in: query, schema: { type: string, format: uuid } }
        - { name: customer_id, in: query, schema: { type: string, format: uuid } }
        - { name: organization_id, in: query, schema: { type: string, format: uuid } }
        - { name: inactive_days, in: query, schema: { type: integer, minimum: 1 } }
        - { name: expiring_within_days, in: query, schema: { type: integer, minimum: 1, maximum: 365 } }
        - { name: order_by, in: query, schema: { enum: [name, last_active, created_at, expires_at], default: name } }
        - { name: count, in: query, schema: { type: boolean } }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/MemberPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}:
    parameters: [ { $ref: '#/components/parameters/UserId' } ]
    get:
      tags: [members]
      operationId: getMember
      x-draqen: { permission: ["member.read"], rate_cost: 1 }
      responses:
        "200": { description: member with access panel, content: { application/json: { schema: { $ref: '#/components/schemas/MemberDetail' } } } }
        default: { $ref: '#/components/responses/Problem' }
    patch:
      tags: [members]
      operationId: updateMember
      description: "title, expires_at, customer_id, organization_id need member.update. role_id needs member.role.assign (owner or admin role also member.owner.manage or member.admin.manage and a fresh re-auth)."
      x-draqen: { permission: ["member.update", "member.role.assign"], rate_cost: 5, idempotent: true, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/MemberPatch' } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/suspend:
    post:
      tags: [members]
      operationId: suspendMember
      x-draqen: { permission: ["member.suspend"], rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/UserId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { reason: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: suspended, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/unsuspend:
    post:
      tags: [members]
      operationId: unsuspendMember
      description: "runs seats.Check first (403 seat_limit_reached)"
      x-draqen: { permission: ["member.suspend"], rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/UserId' } ]
      responses:
        "200": { description: active, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/remove:
    post:
      tags: [members]
      operationId: removeMember
      description: "offboard; reassign open work with reassign_user mode offboard (job when large)"
      x-draqen: { permission: ["member.remove"], rate_cost: 10, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/UserId' } ]
      requestBody: { content: { application/json: { schema: { $ref: '#/components/schemas/RemoveMemberBody' } } } }
      responses:
        "200": { description: removed, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        "202": { description: reassignment job queued, content: { application/json: { schema: { $ref: '#/components/schemas/JobRef' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/approve:
    post:
      tags: [members]
      operationId: approveMember
      description: "approve a pending (domain-join approval) membership; seat check applies"
      x-draqen: { permission: ["invitation.manage", "member.invite.customer", "customer.org.member.manage"], rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/UserId' } ]
      responses:
        "200": { description: active, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/deny:
    post:
      tags: [members]
      operationId: denyMember
      x-draqen: { permission: ["invitation.manage", "member.invite.customer", "customer.org.member.manage"], rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/UserId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { reason: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: removed, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/merge-preview:
    get:
      tags: [members]
      operationId: previewMerge
      description: "counts per registered user-reference column that would move (no writes)"
      x-draqen: { permission: ["member.merge"], rate_cost: 20 }
      parameters:
        - { $ref: '#/components/parameters/UserId' }
        - { name: into, in: query, required: true, schema: { type: string, format: uuid } }
      responses:
        "200": { description: counts, content: { application/json: { schema: { $ref: '#/components/schemas/MergePreview' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/members/{user_id}/merge:
    post:
      tags: [members]
      operationId: mergeMember
      description: "runs identity.merge_members job (reassign_user mode merge); resumable"
      x-draqen: { permission: ["member.merge"], rate_cost: 50, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/UserId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [into_user_id], properties: { into_user_id: { type: string, format: uuid } } } } } }
      responses:
        "202": { description: job queued, content: { application/json: { schema: { $ref: '#/components/schemas/JobRef' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/workspace/ownership-transfer:
    post:
      tags: [members]
      operationId: transferOwnership
      description: "makes the target an Owner and optionally demotes the caller; needs fresh re-auth (reauth_required)"
      x-draqen: { permission: ["workspace.owner.transfer", "member.owner.manage"], rate_cost: 10, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/OwnershipTransfer' } } } }
      responses:
        "200": { description: done, content: { application/json: { schema: { type: object, properties: { success: { type: boolean }, owners: { type: array, items: { type: string, format: uuid } }, last_sync_id: { type: integer } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/seats:
    get:
      tags: [members]
      operationId: getSeats
      x-draqen: { permission: ["member.invite", "member.invite.guest", "member.invite.customer", "billing.read"], rate_cost: 1 }
      responses:
        "200": { description: usage, content: { application/json: { schema: { $ref: '#/components/schemas/SeatUsage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/invitations:
    get:
      tags: [invitations]
      operationId: listInvitations
      x-draqen: { permission: ["invitation.manage", "customer.org.member.manage"], rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: status, in: query, schema: { type: array, items: { enum: [pending, accepted, revoked, expired] } }, style: form, explode: false }
        - { name: member_type, in: query, schema: { enum: [internal, customer, guest] } }
        - { name: customer_id, in: query, schema: { type: string, format: uuid } }
        - { name: batch_id, in: query, schema: { type: string, format: uuid } }
        - { name: q, in: query, schema: { type: string } }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/InvitationPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [invitations]
      operationId: createInvitations
      description: "one or many (max 50 per call) invitations with the same role/type; guests need member_expires_at"
      x-draqen: { permission: ["member.invite", "member.invite.guest", "member.invite.customer", "customer.org.member.manage"], entitlement: "guest_access|customers by member_type", rate_cost: 5_per_invitation, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/InvitationCreate' } } } }
      responses:
        "201": { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/InvitationCreateResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/invitations/bulk:
    post:
      tags: [invitations]
      operationId: bulkInvite
      description: "CSV rows parsed by the client; dry_run=true validates without writing and returns row errors; max rows from security_policy.bulk_invite.max_rows (500)"
      x-draqen: { permission: ["member.invite", "member.invite.guest", "member.invite.customer"], rate_cost: "20+0.2_per_row", idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/BulkInvite' } } } }
      responses:
        "200": { description: dry-run result, content: { application/json: { schema: { $ref: '#/components/schemas/BulkInviteResult' } } } }
        "201": { description: batch created, content: { application/json: { schema: { $ref: '#/components/schemas/BulkInviteResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/invitations/{invitation_id}/resend:
    post:
      tags: [invitations]
      operationId: resendInvitation
      description: "max 5 sends"
      x-draqen: { permission: ["invitation.manage", "customer.org.member.manage"], rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/InvitationId' } ]
      responses:
        "200": { description: resent, content: { application/json: { schema: { $ref: '#/components/schemas/InvitationResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/invitations/{invitation_id}/revoke:
    post:
      tags: [invitations]
      operationId: revokeInvitation
      x-draqen: { permission: ["invitation.manage", "customer.org.member.manage"], rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/InvitationId' } ]
      responses:
        "200": { description: revoked, content: { application/json: { schema: { $ref: '#/components/schemas/InvitationResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/invite/{token}:
    get:
      tags: [invitations]
      operationId: previewInvitation
      description: "public; returns workspace name inviter role realm hint; no email address of other people; identical 404 for unknown and revoked"
      security: []
      x-draqen: { permission: [], rate_cost: 1, ip_limit: "30/min" }
      parameters: [ { name: token, in: path, required: true, schema: { type: string } } ]
      responses:
        "200": { description: preview, content: { application/json: { schema: { $ref: '#/components/schemas/InvitationPreview' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/invite/{token}/accept:
    post:
      tags: [invitations]
      operationId: acceptInvitation
      description: "authenticated by the realm token; verified email must equal the invitation email; seat check; creates membership shares assignments"
      x-draqen: { permission: [], rate_cost: 5, idempotent: true }
      parameters: [ { name: token, in: path, required: true, schema: { type: string } } ]
      responses:
        "200": { description: joined, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/groups:
    get:
      tags: [groups]
      operationId: listGroups
      x-draqen: { permission: ["group.read"], entitlement: groups, rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: member_type, in: query, schema: { enum: [internal, customer, guest] } }
        - { name: q, in: query, schema: { type: string } }
        - { name: include_archived, in: query, schema: { type: boolean } }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/GroupPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [groups]
      operationId: createGroup
      x-draqen: { permission: ["group.manage"], entitlement: groups, rate_cost: 5, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/GroupCreate' } } } }
      responses:
        "201": { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/GroupResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/groups/{group_id}:
    parameters: [ { $ref: '#/components/parameters/GroupId' } ]
    get:
      tags: [groups]
      operationId: getGroup
      x-draqen: { permission: ["group.read"], entitlement: groups, rate_cost: 1 }
      responses:
        "200": { description: group, content: { application/json: { schema: { $ref: '#/components/schemas/Group' } } } }
        default: { $ref: '#/components/responses/Problem' }
    patch:
      tags: [groups]
      operationId: updateGroup
      description: "rename, describe; scim-sourced groups are read-only for membership"
      x-draqen: { permission: ["group.manage"], entitlement: groups, rate_cost: 5, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/GroupPatch' } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/GroupResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [groups]
      operationId: archiveGroup
      description: "archive; assignments held by the group are revoked in the same transaction"
      x-draqen: { permission: ["group.manage"], entitlement: groups, rate_cost: 5 }
      responses:
        "200": { description: archived, content: { application/json: { schema: { $ref: '#/components/schemas/GroupResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/groups/{group_id}/members:
    parameters: [ { $ref: '#/components/parameters/GroupId' } ]
    get:
      tags: [groups]
      operationId: listGroupMembers
      x-draqen: { permission: ["group.read"], entitlement: groups, rate_cost: per_object }
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/PersonPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [groups]
      operationId: addGroupMembers
      description: "max 200 user ids; users must have the group's member type"
      x-draqen: { permission: ["group.manage"], entitlement: groups, rate_cost: 10, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [user_ids], properties: { user_ids: { type: array, maxItems: 200, items: { type: string, format: uuid } } } } } } }
      responses:
        "200": { description: added, content: { application/json: { schema: { $ref: '#/components/schemas/GroupResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/groups/{group_id}/members/{user_id}:
    delete:
      tags: [groups]
      operationId: removeGroupMember
      x-draqen: { permission: ["group.manage"], entitlement: groups, rate_cost: 5 }
      parameters: [ { $ref: '#/components/parameters/GroupId' }, { $ref: '#/components/parameters/UserId' } ]
      responses:
        "200": { description: removed, content: { application/json: { schema: { $ref: '#/components/schemas/GroupResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/permissions:
    get:
      tags: [roles]
      operationId: listPermissionAtoms
      description: "atom catalogue for the matrix (groups, scopes, member types, entitlement, conditions, requires); ETag = deploy hash"
      x-draqen: { permission: ["role.read"], rate_cost: 5 }
      responses:
        "200": { description: catalogue, content: { application/json: { schema: { $ref: '#/components/schemas/AtomCatalogue' } } } }
        "304": { description: not modified }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles:
    get:
      tags: [roles]
      operationId: listRoles
      description: "published roles with published cells (summary unless include=cells), and member counts"
      x-draqen: { permission: ["role.read"], rate_cost: per_object }
      parameters:
        - { name: member_type, in: query, schema: { enum: [internal, customer, guest] } }
        - { name: include, in: query, schema: { type: array, items: { enum: [cells, counts] } }, style: form, explode: false }
      responses:
        "200": { description: roles, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Role' } }, published_version: { type: integer } } } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [roles]
      operationId: createRole
      description: "creates a custom role inside the draft (response is the draft role); published only by publish"
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 5, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RoleCreate' } } } }
      responses:
        "201": { description: draft role, content: { application/json: { schema: { $ref: '#/components/schemas/DraftResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/draft:
    get:
      tags: [roles]
      operationId: getRolesDraft
      description: "current open draft (404 when none) with live base_version"
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 10 }
      responses:
        "200": { description: draft, content: { application/json: { schema: { $ref: '#/components/schemas/RolesDraft' } } } }
        default: { $ref: '#/components/responses/Problem' }
    put:
      tags: [roles]
      operationId: putRolesDraft
      description: "replace the whole draft document (autosave); validation result returned"
      x-draqen: { permission: ["role.manage", "role.override.manage"], entitlement: custom_roles, rate_cost: 20, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RolesDraftPut' } } } }
      responses:
        "200": { description: saved, content: { application/json: { schema: { $ref: '#/components/schemas/DraftResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [roles]
      operationId: discardRolesDraft
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 5 }
      responses:
        "200": { description: discarded, content: { application/json: { schema: { type: object, properties: { success: { type: boolean } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/draft/validate:
    post:
      tags: [roles]
      operationId: validateRolesDraft
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 10 }
      responses:
        "200": { description: validation, content: { application/json: { schema: { $ref: '#/components/schemas/DraftValidation' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/draft/diff:
    get:
      tags: [roles]
      operationId: diffRolesDraft
      description: "structured diff draft vs live plus impact (users per role affected)"
      x-draqen: { permission: ["role.publish"], entitlement: custom_roles, rate_cost: 20 }
      responses:
        "200": { description: diff, content: { application/json: { schema: { $ref: '#/components/schemas/RoleDiff' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/publish:
    post:
      tags: [roles]
      operationId: publishRoles
      description: "publish the whole draft or only role_ids; one transaction; bumps authz_version once"
      x-draqen: { permission: ["role.publish"], entitlement: custom_roles, rate_cost: 50, idempotent: true, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/PublishRequest' } } } }
      responses:
        "200": { description: published, content: { application/json: { schema: { $ref: '#/components/schemas/PublishResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/versions:
    get:
      tags: [roles]
      operationId: listRoleVersions
      x-draqen: { permission: ["role.read"], rate_cost: per_object }
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        "200": { description: versions, content: { application/json: { schema: { $ref: '#/components/schemas/RoleVersionPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/versions/{version}:
    get:
      tags: [roles]
      operationId: getRoleVersion
      x-draqen: { permission: ["role.read"], rate_cost: 10 }
      parameters: [ { name: version, in: path, required: true, schema: { type: integer } } ]
      responses:
        "200": { description: snapshot and diff, content: { application/json: { schema: { $ref: '#/components/schemas/RoleVersion' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/versions/{version}/restore:
    post:
      tags: [roles]
      operationId: restoreRoleVersion
      description: "loads that snapshot into the open draft (replaces it when confirm_replace_draft); publish is a separate step"
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 20 }
      parameters: [ { name: version, in: path, required: true, schema: { type: integer } } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { confirm_replace_draft: { type: boolean } } } } } }
      responses:
        "200": { description: draft, content: { application/json: { schema: { $ref: '#/components/schemas/DraftResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/import:
    post:
      tags: [roles]
      operationId: importRoles
      description: "merge role JSON into the draft (mode add or replace); atoms validated"
      x-draqen: { permission: ["role.import_export", "role.manage"], entitlement: custom_roles, rate_cost: 30 }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RoleImport' } } } }
      responses:
        "200": { description: draft, content: { application/json: { schema: { $ref: '#/components/schemas/DraftResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/{role_id}:
    parameters: [ { $ref: '#/components/parameters/RoleId' } ]
    get:
      tags: [roles]
      operationId: getRole
      description: "published role with cells and scoped overrides (filter overrides with scope_type)"
      x-draqen: { permission: ["role.read"], rate_cost: 5 }
      parameters: [ { name: scope_type, in: query, schema: { enum: [team, project, issue_type, customer, label] } } ]
      responses:
        "200": { description: role, content: { application/json: { schema: { $ref: '#/components/schemas/Role' } } } }
        default: { $ref: '#/components/responses/Problem' }
    patch:
      tags: [roles]
      operationId: updateRoleMeta
      description: "name/description (and i18n) of any role; applied immediately (metadata only; role.updated)"
      x-draqen: { permission: ["role.manage"], rate_cost: 5, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RoleMetaPatch' } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/Role' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [roles]
      operationId: deleteRole
      description: "custom roles and non-protected built-ins; 409 role_in_use unless reassign_to_role_id given"
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 10 }
      parameters: [ { name: reassign_to_role_id, in: query, schema: { type: string, format: uuid } } ]
      responses:
        "200": { description: deleted, content: { application/json: { schema: { type: object, properties: { success: { type: boolean }, reassigned: { type: integer } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/{role_id}/clone:
    post:
      tags: [roles]
      operationId: cloneRole
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 10, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/RoleId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string, maxLength: 60 } } } } } }
      responses:
        "201": { description: draft role, content: { application/json: { schema: { $ref: '#/components/schemas/DraftResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/{role_id}/publish:
    post:
      tags: [roles]
      operationId: publishRole
      description: "sugar for POST /v1/roles/publish with role_ids [role_id]"
      x-draqen: { permission: ["role.publish"], entitlement: custom_roles, rate_cost: 50, idempotent: true, expected_version: true }
      parameters: [ { $ref: '#/components/parameters/RoleId' } ]
      requestBody: { content: { application/json: { schema: { $ref: '#/components/schemas/PublishRequest' } } } }
      responses:
        "200": { description: published, content: { application/json: { schema: { $ref: '#/components/schemas/PublishResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/{role_id}/reset:
    post:
      tags: [roles]
      operationId: resetRoleToBlueprint
      description: "puts the blueprint default cells of the role into the draft (blueprint_ref)"
      x-draqen: { permission: ["role.manage"], entitlement: custom_roles, rate_cost: 20 }
      parameters: [ { $ref: '#/components/parameters/RoleId' } ]
      responses:
        "200": { description: draft, content: { application/json: { schema: { $ref: '#/components/schemas/DraftResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/roles/{role_id}/export:
    get:
      tags: [roles]
      operationId: exportRole
      x-draqen: { permission: ["role.import_export"], entitlement: custom_roles, rate_cost: 20 }
      parameters: [ { $ref: '#/components/parameters/RoleId' } ]
      responses:
        "200": { description: role json v1, content: { application/json: { schema: { $ref: '#/components/schemas/RoleExport' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/role-assignments:
    get:
      tags: [assignments]
      operationId: listRoleAssignments
      x-draqen: { permission: ["member.read", "member.role.assign"], rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: user_id, in: query, schema: { type: string, format: uuid } }
        - { name: group_id, in: query, schema: { type: string, format: uuid } }
        - { name: role_id, in: query, schema: { type: string, format: uuid } }
        - { name: scope_type, in: query, schema: { enum: [workspace, team, project, issue_type, customer, label] } }
        - { name: scope_id, in: query, schema: { type: string, format: uuid } }
        - { name: source, in: query, schema: { enum: [direct, invitation, elevation, access_request, group, scim, blueprint] } }
        - { name: expiring_within_days, in: query, schema: { type: integer } }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/AssignmentPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [assignments]
      operationId: createRoleAssignment
      description: "checked at the target scope; owner role requires workspace scope and member.owner.manage; escalation check for non-admins"
      x-draqen: { permission: ["member.role.assign", "member.admin.manage", "member.owner.manage"], rate_cost: 5, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/AssignmentCreate' } } } }
      responses:
        "201": { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/AssignmentResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/role-assignments/{assignment_id}:
    parameters: [ { name: assignment_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    patch:
      tags: [assignments]
      operationId: updateRoleAssignment
      description: "change expiry or reason only (scope and role are immutable: revoke and recreate)"
      x-draqen: { permission: ["member.role.assign"], rate_cost: 5, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { expires_at: { type: [string, "null"], format: date-time }, reason: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/AssignmentResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [assignments]
      operationId: revokeRoleAssignment
      x-draqen: { permission: ["member.role.assign"], rate_cost: 5 }
      responses:
        "200": { description: revoked, content: { application/json: { schema: { $ref: '#/components/schemas/AssignmentResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/issues/{issue_id}/shares:
    parameters: [ { name: issue_id, in: path, required: true, schema: { type: string }, description: uuid or identifier } ]
    get:
      tags: [shares]
      operationId: listIssueShares
      x-draqen: { permission: ["issue.share.guest", "issue.share.customer", "issue.read"], rate_cost: per_object }
      responses:
        "200": { description: shares, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Share' } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [shares]
      operationId: createIssueShare
      description: "grantee is user_id (guest or customer member) or customer_id; or email to invite a guest and attach the share to the invitation"
      x-draqen: { permission: ["issue.share.guest", "issue.share.customer"], entitlement: "guest_access|customers", rate_cost: 5, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ShareCreate' } } } }
      responses:
        "201": { description: share or pending invitation, content: { application/json: { schema: { $ref: '#/components/schemas/ShareResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/issue-shares/{share_id}:
    parameters: [ { name: share_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    patch:
      tags: [shares]
      operationId: updateIssueShare
      x-draqen: { permission: ["issue.share.guest", "issue.share.customer"], rate_cost: 5, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { level: { enum: [view, comment, edit] }, expires_at: { type: [string, "null"], format: date-time }, note: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/ShareResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [shares]
      operationId: revokeIssueShare
      x-draqen: { permission: ["issue.share.guest", "issue.share.customer"], rate_cost: 5 }
      responses:
        "200": { description: revoked, content: { application/json: { schema: { $ref: '#/components/schemas/ShareResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/shares/grantees:
    get:
      tags: [shares]
      operationId: searchShareGrantees
      description: "guests customer users and customer organisations matching q that the actor may share to"
      x-draqen: { permission: ["issue.share.guest", "issue.share.customer"], rate_cost: 5 }
      parameters:
        - { name: q, in: query, required: true, schema: { type: string, minLength: 1, maxLength: 120 } }
        - { name: issue_id, in: query, schema: { type: string } }
      responses:
        "200": { description: grantees, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Grantee' } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/customers/{customer_id}/members:
    parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
    get:
      tags: [customer-people]
      operationId: listCustomerMembers
      description: "customer admins and customer users of one organisation (customer members see only their own org)"
      x-draqen: { permission: ["customer.org.read", "customer.read"], rate_cost: per_object }
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: status, in: query, schema: { type: array, items: { enum: [active, pending, suspended, invited] } }, style: form, explode: false }, { name: q, in: query, schema: { type: string } } ]
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/MemberPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/customers/{customer_id}/members/{user_id}:
    parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/UserId' } ]
    patch:
      tags: [customer-people]
      operationId: updateCustomerMember
      description: "switch customer_user and customer_admin (policy customer_admin_policy.can_grant_admin for customer admins)"
      x-draqen: { permission: ["customer.org.member.manage"], rate_cost: 5, expected_version: true }
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { role_system_key: { enum: [customer_user, customer_admin] } } } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [customer-people]
      operationId: removeCustomerMember
      description: "removes the membership; the last customer admin may be removed only by staff"
      x-draqen: { permission: ["customer.org.member.manage", "member.remove"], rate_cost: 5 }
      responses:
        "200": { description: removed, content: { application/json: { schema: { $ref: '#/components/schemas/MemberResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/organizations:
    get:
      tags: [organizations]
      operationId: listOrganizations
      x-draqen: { permission: ["organization.read"], entitlement: cross_company, rate_cost: per_object }
      responses:
        "200": { description: orgs with member and team counts, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Organization' } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [organizations]
      operationId: createOrganization
      description: "creates (SECURITY DEFINER fn) and links a company to this workspace; 403 cross_company_disabled in single-company mode"
      x-draqen: { permission: ["organization.manage"], entitlement: cross_company, rate_cost: 10, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [name], properties: { name: { type: string }, slug: { type: string } } } } } }
      responses:
        "201": { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Organization' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/organizations/{organization_id}:
    parameters: [ { name: organization_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    patch:
      tags: [organizations]
      operationId: updateOrganization
      x-draqen: { permission: ["organization.manage"], entitlement: cross_company, rate_cost: 5 }
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { name: { type: string } } } } } }
      responses:
        "200": { description: updated, content: { application/json: { schema: { $ref: '#/components/schemas/Organization' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      tags: [organizations]
      operationId: unlinkOrganization
      description: "409 conflict while members teams or customers reference it"
      x-draqen: { permission: ["organization.manage"], entitlement: cross_company, rate_cost: 10 }
      responses:
        "200": { description: unlinked, content: { application/json: { schema: { type: object, properties: { success: { type: boolean } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/organizations/{organization_id}/assign:
    post:
      tags: [organizations]
      operationId: assignToOrganization
      description: "moves members and teams into the organisation (guests cannot belong); null organisation_id semantics via organization_id=none"
      x-draqen: { permission: ["organization.manage", "member.update"], entitlement: cross_company, rate_cost: 20, idempotent: true }
      parameters: [ { name: organization_id, in: path, required: true, schema: { type: string } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { user_ids: { type: array, maxItems: 500, items: { type: string, format: uuid } }, team_ids: { type: array, maxItems: 100, items: { type: string, format: uuid } } } } } } }
      responses:
        "200": { description: done, content: { application/json: { schema: { type: object, properties: { members_updated: { type: integer }, teams_updated: { type: integer } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/me/permissions:
    get:
      tags: [access-tools]
      operationId: getMyPermissions
      description: "effective atoms for UI gating; ETag is authz_version; honours view-as token"
      x-draqen: { permission: [], rate_cost: 2 }
      responses:
        "200": { description: permissions, content: { application/json: { schema: { $ref: '#/components/schemas/MyPermissions' } } } }
        "304": { description: not modified }
        default: { $ref: '#/components/responses/Problem' }
  /v1/authz/explain:
    post:
      tags: [access-tools]
      operationId: explainAuthz
      description: "why allowed or denied. Self-explain is baseline (reduced detail for customers and guests); other users need authz.explain.any; draft=true evaluates against the open roles draft (role.manage)"
      x-draqen: { permission: ["authz.explain.any"], entitlement: access_tools, rate_cost: 10 }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ExplainRequest' } } } }
      responses:
        "200": { description: explanation, content: { application/json: { schema: { $ref: '#/components/schemas/Explanation' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/view-as:
    post:
      tags: [access-tools]
      operationId: startViewAs
      description: "returns a read-only token with act_as; effective access is the intersection of target and admin"
      x-draqen: { permission: ["view_as.use"], entitlement: access_tools, rate_cost: 10 }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ViewAsStart' } } } }
      responses:
        "201": { description: session and token, content: { application/json: { schema: { $ref: '#/components/schemas/ViewAsSession' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/view-as/sessions:
    get:
      tags: [access-tools]
      operationId: listViewAsSessions
      x-draqen: { permission: ["view_as.use", "access_review.read"], entitlement: access_tools, rate_cost: per_object }
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: target_user_id, in: query, schema: { type: string, format: uuid } } ]
      responses:
        "200": { description: sessions, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ViewAsSession' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/view-as/{session_id}/end:
    post:
      tags: [access-tools]
      operationId: endViewAs
      x-draqen: { permission: ["view_as.use"], rate_cost: 2, idempotent: true }
      parameters: [ { name: session_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      responses:
        "200": { description: ended, content: { application/json: { schema: { $ref: '#/components/schemas/ViewAsSession' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-requests:
    get:
      tags: [access-tools]
      operationId: listAccessRequests
      description: "scope=mine (requester) or scope=queue (requests routed to me or all for admins)"
      x-draqen: { permission: ["access.request.create", "access.request.read"], entitlement: access_tools, rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: scope, in: query, schema: { enum: [mine, queue], default: mine } }
        - { name: status, in: query, schema: { type: array, items: { enum: [pending, approved, denied, canceled, expired] } }, style: form, explode: false }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/AccessRequestPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [access-tools]
      operationId: createAccessRequest
      description: "internal members only; customers and guests get 403 member_type_ceiling"
      x-draqen: { permission: ["access.request.create"], entitlement: access_tools, rate_cost: 5, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/AccessRequestCreate' } } } }
      responses:
        "201": { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/AccessRequestResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-requests/{request_id}/approve:
    post:
      tags: [access-tools]
      operationId: approveAccessRequest
      description: "creates a role_assignment (source access_request); escalation check applies"
      x-draqen: { permission: ["access.request.review"], entitlement: access_tools, rate_cost: 10, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/RequestId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [role_id], properties: { role_id: { type: string, format: uuid }, expires_at: { type: [string, "null"], format: date-time }, note: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: approved, content: { application/json: { schema: { $ref: '#/components/schemas/AccessRequestResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-requests/{request_id}/deny:
    post:
      tags: [access-tools]
      operationId: denyAccessRequest
      x-draqen: { permission: ["access.request.review"], entitlement: access_tools, rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/RequestId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { note: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: denied, content: { application/json: { schema: { $ref: '#/components/schemas/AccessRequestResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-requests/{request_id}/cancel:
    post:
      tags: [access-tools]
      operationId: cancelAccessRequest
      x-draqen: { permission: ["access.request.create"], entitlement: access_tools, rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/RequestId' } ]
      responses:
        "200": { description: canceled, content: { application/json: { schema: { $ref: '#/components/schemas/AccessRequestResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/elevations:
    get:
      tags: [access-tools]
      operationId: listElevations
      x-draqen: { permission: ["elevation.read", "elevation.use"], entitlement: access_tools, rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: status, in: query, schema: { type: array, items: { enum: [pending, active, ended, denied] } }, style: form, explode: false }
        - { name: mine, in: query, schema: { type: boolean } }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/ElevationPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [access-tools]
      operationId: requestElevation
      description: "request only; becomes active when an elevation.grant holder approves (never self-approved)"
      x-draqen: { permission: ["elevation.use"], entitlement: access_tools, rate_cost: 5, idempotent: true }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ElevationRequest' } } } }
      responses:
        "201": { description: pending, content: { application/json: { schema: { $ref: '#/components/schemas/ElevationResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/elevations/{elevation_id}/approve:
    post:
      tags: [access-tools]
      operationId: approveElevation
      x-draqen: { permission: ["elevation.grant"], entitlement: access_tools, rate_cost: 10, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/ElevationId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { duration_s: { type: integer, minimum: 60 }, note: { type: string } } } } } }
      responses:
        "200": { description: active, content: { application/json: { schema: { $ref: '#/components/schemas/ElevationResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/elevations/{elevation_id}/deny:
    post:
      tags: [access-tools]
      operationId: denyElevation
      x-draqen: { permission: ["elevation.grant"], entitlement: access_tools, rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/ElevationId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { note: { type: string } } } } } }
      responses:
        "200": { description: denied, content: { application/json: { schema: { $ref: '#/components/schemas/ElevationResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/elevations/{elevation_id}/revoke:
    post:
      tags: [access-tools]
      operationId: revokeElevation
      description: "early end by the elevated user (no atom needed for own) or by elevation.revoke"
      x-draqen: { permission: ["elevation.revoke", "elevation.use"], entitlement: access_tools, rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/ElevationId' } ]
      responses:
        "200": { description: ended, content: { application/json: { schema: { $ref: '#/components/schemas/ElevationResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews:
    get:
      tags: [access-tools]
      operationId: listAccessReviews
      x-draqen: { permission: ["access_review.read"], entitlement: access_reviews, rate_cost: per_object }
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/AccessReviewPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      tags: [access-tools]
      operationId: generateAccessReview
      description: "manual run; returns 202 and the review in status generating"
      x-draqen: { permission: ["access_review.manage"], entitlement: access_reviews, rate_cost: 100, idempotent: true }
      requestBody: { content: { application/json: { schema: { type: object, properties: { period_days: { type: integer, minimum: 1, maximum: 365, default: 90 } } } } } }
      responses:
        "202": { description: generating, content: { application/json: { schema: { $ref: '#/components/schemas/AccessReview' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews/schedule:
    get:
      tags: [access-tools]
      operationId: getAccessReviewSchedule
      x-draqen: { permission: ["access_review.read"], entitlement: access_reviews, rate_cost: 1 }
      responses:
        "200": { description: schedule, content: { application/json: { schema: { $ref: '#/components/schemas/ReviewSchedule' } } } }
        default: { $ref: '#/components/responses/Problem' }
    put:
      tags: [access-tools]
      operationId: putAccessReviewSchedule
      description: "writes security_policy.access_review (validated by the schema)"
      x-draqen: { permission: ["access_review.manage"], entitlement: access_reviews, rate_cost: 5 }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ReviewSchedule' } } } }
      responses:
        "200": { description: saved, content: { application/json: { schema: { $ref: '#/components/schemas/ReviewSchedule' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews/{review_id}:
    get:
      tags: [access-tools]
      operationId: getAccessReview
      x-draqen: { permission: ["access_review.read"], entitlement: access_reviews, rate_cost: 2 }
      parameters: [ { $ref: '#/components/parameters/ReviewId' } ]
      responses:
        "200": { description: review, content: { application/json: { schema: { $ref: '#/components/schemas/AccessReview' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews/{review_id}/items:
    get:
      tags: [access-tools]
      operationId: listAccessReviewItems
      x-draqen: { permission: ["access_review.read"], entitlement: access_reviews, rate_cost: per_object }
      parameters:
        - { $ref: '#/components/parameters/ReviewId' }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: kind, in: query, schema: { type: string } }
        - { name: undecided, in: query, schema: { type: boolean } }
      responses:
        "200": { description: page, content: { application/json: { schema: { $ref: '#/components/schemas/ReviewItemPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews/{review_id}/items/{item_id}:
    patch:
      tags: [access-tools]
      operationId: decideAccessReviewItem
      description: "decision keep|revoke|flag; revoke executes the matching action (revoke assignment or elevation or suspend member) with its own permission check"
      x-draqen: { permission: ["access_review.manage"], entitlement: access_reviews, rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/ReviewId' }, { name: item_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [decision], properties: { decision: { enum: [keep, revoke, flag] }, note: { type: string, maxLength: 500 } } } } } }
      responses:
        "200": { description: decided, content: { application/json: { schema: { $ref: '#/components/schemas/ReviewItem' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews/{review_id}/export:
    get:
      tags: [access-tools]
      operationId: exportAccessReview
      description: "CSV (file link valid 15 minutes)"
      x-draqen: { permission: ["access_review.export"], entitlement: access_reviews, rate_cost: 50 }
      parameters: [ { $ref: '#/components/parameters/ReviewId' } ]
      responses:
        "200": { description: link, content: { application/json: { schema: { type: object, properties: { url: { type: string, format: uri }, expires_at: { type: string, format: date-time } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /v1/access-reviews/{review_id}/sign-off:
    post:
      tags: [access-tools]
      operationId: signOffAccessReview
      description: "blocked while flagged items lack a decision unless allow_undecided=true"
      x-draqen: { permission: ["access_review.manage"], entitlement: access_reviews, rate_cost: 5, idempotent: true }
      parameters: [ { $ref: '#/components/parameters/ReviewId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { note: { type: string, maxLength: 1000 }, allow_undecided: { type: boolean } } } } } }
      responses:
        "200": { description: signed off, content: { application/json: { schema: { $ref: '#/components/schemas/AccessReview' } } } }
        default: { $ref: '#/components/responses/Problem' }
components:
  parameters:
    First: { name: first, in: query, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, schema: { type: string } }
    UserId: { name: user_id, in: path, required: true, schema: { type: string, format: uuid } }
    GroupId: { name: group_id, in: path, required: true, schema: { type: string, format: uuid } }
    RoleId: { name: role_id, in: path, required: true, schema: { type: string, format: uuid } }
    CustomerId: { name: customer_id, in: path, required: true, schema: { type: string, format: uuid } }
    InvitationId: { name: invitation_id, in: path, required: true, schema: { type: string, format: uuid } }
    RequestId: { name: request_id, in: path, required: true, schema: { type: string, format: uuid } }
    ElevationId: { name: elevation_id, in: path, required: true, schema: { type: string, format: uuid } }
    ReviewId: { name: review_id, in: path, required: true, schema: { type: string, format: uuid } }
  responses:
    Problem:
      description: "problem+json (codes in section 4.1 of the feature doc and 12-api-conventions section 7)"
      content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } }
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
      properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, "null"] }, end_cursor: { type: [string, "null"] } }
    JobRef:
      type: object
      properties: { success: { type: boolean }, job_id: { type: string, format: uuid }, status_url: { type: string } }
    Person:
      type: object
      properties: { user_id: { type: string, format: uuid }, name: { type: string }, email: { type: string }, avatar_url: { type: [string, "null"] }, member_type: { enum: [internal, customer, guest] }, status: { type: string } }
    PersonPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Person' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    Member:
      type: object
      required: [user_id, member_type, role_id, status, version]
      properties:
        id: { type: string, format: uuid }
        user_id: { type: string, format: uuid }
        name: { type: string }
        email: { type: [string, "null"] }
        avatar_url: { type: [string, "null"] }
        member_type: { enum: [internal, customer, guest] }
        role_id: { type: string, format: uuid }
        role_name: { type: string }
        status: { enum: [active, pending, suspended, placeholder, removed] }
        title: { type: [string, "null"] }
        customer_id: { type: [string, "null"], format: uuid }
        organization_id: { type: [string, "null"], format: uuid }
        expires_at: { type: [string, "null"], format: date-time }
        last_active_at: { type: [string, "null"], format: date-time }
        joined_at: { type: [string, "null"], format: date-time }
        counts_as_seat: { type: boolean }
        origin: { type: object, properties: { kind: { enum: [native, imported, synced] }, source: { type: string } } }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
        archived_at: { type: [string, "null"], format: date-time }
    MemberPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Member' } }, page_info: { $ref: '#/components/schemas/PageInfo' }, total_count: { type: integer } }
    MemberDetail:
      allOf:
        - { $ref: '#/components/schemas/Member' }
        - type: object
          properties:
            team_memberships: { type: array, items: { type: object, properties: { team_id: { type: string, format: uuid }, team_role: { enum: [owner, member] } } } }
            groups: { type: array, items: { type: object, properties: { id: { type: string, format: uuid }, name: { type: string } } } }
            assignments: { type: array, items: { $ref: '#/components/schemas/Assignment' } }
            active_elevation: { type: [object, "null"] }
            shares_count: { type: integer }
    MemberPatch:
      type: object
      properties:
        title: { type: [string, "null"], maxLength: 120 }
        expires_at: { type: [string, "null"], format: date-time }
        customer_id: { type: [string, "null"], format: uuid }
        organization_id: { type: [string, "null"], format: uuid }
        role_id: { type: string, format: uuid }
        expected_version: { type: integer }
    MemberResult:
      type: object
      properties: { success: { type: boolean }, member: { $ref: '#/components/schemas/Member' }, last_sync_id: { type: integer } }
    RemoveMemberBody:
      type: object
      properties: { reassign_to_user_id: { type: [string, "null"], format: uuid }, reason: { type: string, maxLength: 500 } }
    MergePreview:
      type: object
      properties: { from_user_id: { type: string, format: uuid }, into_user_id: { type: string, format: uuid }, counts: { type: object, additionalProperties: { type: integer } }, conflicts: { type: array, items: { type: string } }, blockers: { type: array, items: { type: string } } }
    OwnershipTransfer:
      type: object
      required: [to_user_id, confirm_email]
      properties: { to_user_id: { type: string, format: uuid }, confirm_email: { type: string }, demote_self_to_role_id: { type: [string, "null"], format: uuid } }
    SeatUsage:
      type: object
      properties: { seats_used: { type: number }, seats_limit: { type: [integer, "null"] }, by_type: { type: object, additionalProperties: { type: integer } }, policy: { type: object }, pending_invitations: { type: integer }, at_limit: { type: boolean } }
    Invitation:
      type: object
      properties:
        id: { type: string, format: uuid }
        email: { type: string }
        member_type: { enum: [internal, customer, guest] }
        role_id: { type: string, format: uuid }
        team_ids: { type: array, items: { type: string, format: uuid } }
        customer_id: { type: [string, "null"], format: uuid }
        organization_id: { type: [string, "null"], format: uuid }
        member_expires_at: { type: [string, "null"], format: date-time }
        status: { enum: [pending, accepted, revoked, expired] }
        expires_at: { type: string, format: date-time }
        send_count: { type: integer }
        batch_id: { type: [string, "null"], format: uuid }
        invited_by_id: { type: string, format: uuid }
        shares: { type: array, items: { type: object, properties: { issue_id: { type: string, format: uuid }, identifier: { type: string }, level: { enum: [view, comment, edit] } } } }
        created_at: { type: string, format: date-time }
    InvitationPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Invitation' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    InvitationCreate:
      type: object
      required: [emails, member_type, role_id]
      properties:
        emails: { type: array, minItems: 1, maxItems: 50, items: { type: string, format: email } }
        member_type: { enum: [internal, customer, guest] }
        role_id: { type: string, format: uuid }
        team_ids: { type: array, items: { type: string, format: uuid } }
        team_role: { enum: [owner, member], default: member }
        customer_id: { type: string, format: uuid }
        organization_id: { type: string, format: uuid }
        realm_id: { type: string, format: uuid }
        member_expires_at: { type: string, format: date-time }
        message: { type: string, maxLength: 1000 }
        shares: { type: array, maxItems: 10, items: { type: object, required: [issue_id, level], properties: { issue_id: { type: string }, level: { enum: [view, comment, edit] } } } }
    InvitationResult:
      type: object
      properties: { success: { type: boolean }, invitation: { $ref: '#/components/schemas/Invitation' } }
    InvitationCreateResult:
      type: object
      properties:
        success: { type: boolean }
        invitations: { type: array, items: { $ref: '#/components/schemas/Invitation' } }
        skipped: { type: array, items: { type: object, properties: { email: { type: string }, reason: { enum: [member_exists, pending_exists, seat_warning, domain_blocked] } } } }
        seat_warning: { type: object, properties: { seats_used: { type: number }, seats_limit: { type: integer } } }
    BulkInvite:
      type: object
      required: [rows]
      properties:
        dry_run: { type: boolean, default: false }
        rows: { type: array, maxItems: 500, items: { type: object, required: [email], properties: { email: { type: string }, member_type: { enum: [internal, customer, guest] }, role: { type: string, description: system_key or role name }, teams: { type: array, items: { type: string }, description: team keys }, customer: { type: string, description: customer name or id }, expires_at: { type: string }, guest_days: { type: integer }, message: { type: string } } } }
        defaults: { type: object, properties: { member_type: { type: string }, role: { type: string }, teams: { type: array, items: { type: string } }, guest_days: { type: integer } } }
    BulkInviteResult:
      type: object
      properties:
        batch_id: { type: [string, "null"], format: uuid }
        valid: { type: integer }
        invalid: { type: integer }
        rows: { type: array, items: { type: object, properties: { line: { type: integer }, email: { type: string }, ok: { type: boolean }, errors: { type: array, items: { type: object, properties: { code: { type: string }, message_key: { type: string } } } } } } }
    InvitationPreview:
      type: object
      properties: { workspace_name: { type: string }, workspace_slug: { type: string }, inviter_name: { type: string }, member_type: { type: string }, role_name: { type: string }, email_masked: { type: string }, realm_hint: { type: object }, expires_at: { type: string, format: date-time } }
    Group:
      type: object
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        description: "{ type: [string, \"null\"] }"
        member_type: { enum: [internal, customer, guest] }
        source: { enum: [manual, scim, oidc, saml] }
        customer_id: { type: [string, "null"], format: uuid }
        organization_id: { type: [string, "null"], format: uuid }
        member_count: { type: integer }
        role_assignments: { type: array, items: { $ref: '#/components/schemas/Assignment' } }
        version: { type: integer }
        archived_at: { type: [string, "null"], format: date-time }
    GroupPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Group' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    GroupCreate:
      type: object
      required: [name]
      properties: { name: { type: string, maxLength: 80 }, description: { type: string, maxLength: 500 }, member_type: { enum: [internal, customer, guest], default: internal }, customer_id: { type: string, format: uuid }, user_ids: { type: array, maxItems: 200, items: { type: string, format: uuid } } }
    GroupPatch:
      type: object
      properties: { name: { type: string }, description: { type: [string, "null"] }, expected_version: { type: integer } }
    GroupResult:
      type: object
      properties: { success: { type: boolean }, group: { $ref: '#/components/schemas/Group' }, last_sync_id: { type: integer } }
    AtomCatalogue:
      type: object
      properties:
        version: { type: string }
        groups: { type: array, items: { type: object, properties: { key: { type: string }, label_key: { type: string }, atoms: { type: array, items: { $ref: '#/components/schemas/Atom' } } } } }
        patterns: { type: array, items: { type: object, properties: { atom: { type: string }, regex: { type: string }, referent: { type: string } } } }
    Atom:
      type: object
      properties:
        id: { type: string }
        description_key: { type: string }
        scopes: { type: array, items: { enum: [workspace, team, project, issue_type, customer, label] } }
        conditions: { type: array, items: { enum: [own_only, same_customer, status_category_in] } }
        member_types: { type: array, items: { enum: [internal, customer, guest] } }
        entitlement_key: { type: string }
        audit_level: { enum: [none, log, security] }
        is_protected: { type: boolean }
        requires: { type: array, items: { type: string } }
    RoleCell:
      type: object
      required: [permission, effect]
      properties:
        id: { type: string, format: uuid }
        permission: { type: string }
        effect: { enum: [allow, deny, inherit], description: inherit exists only in drafts }
        condition: { type: [object, "null"], description: "01 3.17.1 v1" }
        scope_type: { enum: [workspace, team, project, issue_type, customer, label], default: workspace }
        scope_id: { type: [string, "null"], format: uuid }
        note: { type: [string, "null"], maxLength: 300 }
    Role:
      type: object
      properties:
        id: { type: string, format: uuid }
        system_key: { type: [string, "null"] }
        name: { type: string }
        name_i18n: { type: object, additionalProperties: { type: string } }
        description: "{ type: [string, \"null\"] }"
        description_i18n: { type: object, additionalProperties: { type: string } }
        member_type: { enum: [internal, customer, guest] }
        base_role_id: { type: [string, "null"], format: uuid }
        is_protected: { type: boolean }
        blueprint_ref: { type: [string, "null"] }
        sort_key: { type: string }
        member_count: { type: integer }
        cells: { type: array, items: { $ref: '#/components/schemas/RoleCell' } }
        published_version: { type: integer }
        version: { type: integer }
    RoleCreate:
      type: object
      required: [name, member_type]
      properties: { name: { type: string, maxLength: 60 }, description: { type: string }, member_type: { enum: [internal, customer, guest] }, base_role_id: { type: string, format: uuid } }
    RoleMetaPatch:
      type: object
      properties: { name: { type: string, maxLength: 60 }, name_i18n: { type: object }, description: { type: [string, "null"] }, description_i18n: { type: object }, expected_version: { type: integer } }
    RolesDraftDoc:
      type: object
      required: [v, roles]
      properties:
        v: { const: 1 }
        roles: { type: array, items: { type: object, required: [id, name, member_type, cells], properties: { id: { type: string, format: uuid }, name: { type: string }, name_i18n: { type: object }, description: { type: [string, "null"] }, member_type: { enum: [internal, customer, guest] }, base_role_id: { type: [string, "null"], format: uuid }, sort_key: { type: string }, cells: { type: array, items: { $ref: '#/components/schemas/RoleCell' } } } } }
    RolesDraft:
      type: object
      properties: { id: { type: string, format: uuid }, document: { $ref: '#/components/schemas/RolesDraftDoc' }, base_version: { type: integer }, live_version: { type: integer }, version: { type: integer }, validation: { $ref: '#/components/schemas/DraftValidation' }, changed_role_ids: { type: array, items: { type: string, format: uuid } }, updated_at: { type: string, format: date-time } }
    RolesDraftPut:
      type: object
      required: [document, expected_version]
      properties: { document: { $ref: '#/components/schemas/RolesDraftDoc' }, expected_version: { type: integer }, base_version: { type: integer } }
    DraftResult:
      type: object
      properties: { success: { type: boolean }, draft: { $ref: '#/components/schemas/RolesDraft' }, role_id: { type: string, format: uuid } }
    DraftValidation:
      type: object
      properties:
        ok: { type: boolean }
        errors: { type: array, items: { type: object, properties: { code: { type: string }, path: { type: string }, message_key: { type: string }, params: { type: object } } } }
        warnings: { type: array, items: { type: object, properties: { code: { type: string }, path: { type: string }, message_key: { type: string }, params: { type: object } } } }
    RoleDiff:
      type: object
      properties:
        roles: { type: array, items: { type: object, properties: { role_id: { type: string, format: uuid }, name: { type: string }, change: { enum: [created, updated, deleted, meta_only] }, atoms_added: { type: array, items: { type: string } }, atoms_removed: { type: array, items: { type: string } }, effect_changed: { type: array, items: { type: object, properties: { permission: { type: string }, from: { type: string }, to: { type: string }, scope_type: { type: string }, scope_id: { type: [string, "null"] } } } }, overrides_changed: { type: integer }, users_affected: { type: integer } } } }
        totals: { type: object, properties: { atoms_added: { type: integer }, atoms_removed: { type: integer }, denies_changed: { type: integer }, overrides_changed: { type: integer }, users_affected: { type: integer } } }
        validation: { $ref: '#/components/schemas/DraftValidation' }
    PublishRequest:
      type: object
      properties: { role_ids: { type: array, items: { type: string, format: uuid } }, expected_version: { type: integer }, base_version: { type: integer }, note: { type: string, maxLength: 500 } }
    PublishResult:
      type: object
      properties: { success: { type: boolean }, published_version: { type: integer }, diff_totals: { type: object }, impacted_user_count: { type: integer }, remaining_draft_role_ids: { type: array, items: { type: string, format: uuid } }, last_sync_id: { type: integer } }
    RoleVersion:
      type: object
      properties: { version: { type: integer }, published_at: { type: string, format: date-time }, published_by_id: { type: string, format: uuid }, note: { type: [string, "null"] }, diff_totals: { type: object }, snapshot: { $ref: '#/components/schemas/RolesDraftDoc' } }
    RoleVersionPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/RoleVersion' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    RoleExport:
      type: object
      properties: { v: { const: 1 }, kind: { const: draqen.role }, role: { type: object }, cells: { type: array, items: { $ref: '#/components/schemas/RoleCell' } }, scope_refs: { type: array, items: { type: object, properties: { scope_type: { type: string }, scope_id: { type: string }, name: { type: string }, key: { type: string } } } } }
    RoleImport:
      type: object
      required: [mode, roles]
      properties: { mode: { enum: [add, replace] }, roles: { type: array, items: { $ref: '#/components/schemas/RoleExport' } }, map_scopes_by: { enum: [key, name, drop], default: key } }
    Assignment:
      type: object
      properties:
        id: { type: string, format: uuid }
        subject_type: { enum: [user, group] }
        user_id: { type: [string, "null"], format: uuid }
        group_id: { type: [string, "null"], format: uuid }
        role_id: { type: string, format: uuid }
        role_name: { type: string }
        scope_type: { enum: [workspace, team, project, issue_type, customer, label] }
        scope_id: { type: [string, "null"], format: uuid }
        scope_name: { type: [string, "null"] }
        access_level: { enum: [read, comment, full, null] }
        source: { enum: [direct, invitation, elevation, access_request, group, scim, blueprint] }
        expires_at: { type: [string, "null"], format: date-time }
        reason: { type: [string, "null"] }
        granted_by_id: { type: [string, "null"], format: uuid }
        created_at: { type: string, format: date-time }
    AssignmentPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Assignment' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    AssignmentCreate:
      type: object
      required: [subject_type, role_id]
      properties:
        subject_type: { enum: [user, group] }
        user_id: { type: string, format: uuid }
        group_id: { type: string, format: uuid }
        role_id: { type: string, format: uuid }
        scope_type: { enum: [workspace, team, project, issue_type, customer, label], default: workspace }
        scope_id: { type: string, format: uuid }
        access_level: { enum: [read, comment, full] }
        expires_at: { type: string, format: date-time }
        reason: { type: string, maxLength: 500 }
    AssignmentResult:
      type: object
      properties: { success: { type: boolean }, assignment: { $ref: '#/components/schemas/Assignment' }, last_sync_id: { type: integer } }
    Share:
      type: object
      properties:
        id: { type: string, format: uuid }
        issue_id: { type: string, format: uuid }
        user_id: { type: [string, "null"], format: uuid }
        customer_id: { type: [string, "null"], format: uuid }
        grantee_name: { type: string }
        grantee_kind: { enum: [guest, customer_user, customer_org, pending_invitation] }
        invitation_id: { type: [string, "null"], format: uuid }
        level: { enum: [view, comment, edit] }
        expires_at: { type: [string, "null"], format: date-time }
        note: { type: [string, "null"] }
        created_by_id: { type: string, format: uuid }
        version: { type: integer }
        revoked_at: { type: [string, "null"], format: date-time }
    ShareCreate:
      type: object
      required: [level]
      properties: { user_id: { type: string, format: uuid }, customer_id: { type: string, format: uuid }, email: { type: string, format: email }, level: { enum: [view, comment, edit] }, expires_at: { type: string, format: date-time }, note: { type: string, maxLength: 500 } }
    ShareResult:
      type: object
      properties: { success: { type: boolean }, share: { $ref: '#/components/schemas/Share' }, invitation: { $ref: '#/components/schemas/Invitation' }, last_sync_id: { type: integer } }
    Grantee:
      type: object
      properties: { kind: { enum: [guest, customer_user, customer_org] }, user_id: { type: [string, "null"], format: uuid }, customer_id: { type: [string, "null"], format: uuid }, name: { type: string }, detail: { type: string }, already_shared: { type: boolean } }
    Organization:
      type: object
      properties: { id: { type: string, format: uuid }, slug: { type: string }, name: { type: string }, status: { enum: [active, archived] }, member_count: { type: integer }, team_count: { type: integer }, customer_count: { type: integer }, joined_at: { type: string, format: date-time } }
    MyPermissions:
      type: object
      properties:
        authz_version: { type: integer }
        member_type: { enum: [internal, customer, guest] }
        role_ids: { type: array, items: { type: string, format: uuid } }
        view_as: { type: [object, "null"], properties: { session_id: { type: string }, target_name: { type: string }, expires_at: { type: string, format: date-time } } }
        workspace_atoms: { type: array, items: { type: string }, description: atoms allowed at workspace scope without condition }
        grants: { type: array, items: { type: object, properties: { atom: { type: string }, effect: { enum: [allow, deny] }, scope_type: { type: string }, scope_id: { type: [string, "null"] }, condition: { type: [object, "null"] }, expires_at: { type: [string, "null"] } } } }
        closed_fields: { type: array, items: { type: string } }
        entitlements: { type: array, items: { type: string } }
    ExplainRequest:
      type: object
      required: [atom]
      properties:
        atom: { type: string }
        user_id: { type: string, format: uuid, description: default is the caller }
        resource: { type: object, properties: { team_id: { type: string }, project_id: { type: string }, issue_id: { type: string }, issue_type_id: { type: string }, customer_id: { type: string }, label_ids: { type: array, items: { type: string } }, field_key: { type: string } } }
        draft: { type: boolean, default: false }
    Explanation:
      type: object
      properties:
        allowed: { type: boolean }
        reason: { enum: [allowed, no_grant, explicit_deny, member_type_ceiling, entitlement_required, setting_disabled, membership_inactive, credential_scope, view_as_intersection, security_level, customer_visibility, field_closed, transition_restricted] }
        atom: { type: string }
        steps: { type: array, items: { type: object, properties: { layer: { type: string }, outcome: { enum: [pass, deny, skip] }, detail_key: { type: string }, params: { type: object } } } }
        matched: { type: array, items: { type: object, properties: { effect: { enum: [allow, deny] }, role_id: { type: string }, role_name: { type: string }, assignment_id: { type: [string, "null"] }, cell_id: { type: [string, "null"] }, source: { type: string }, scope_chain: { type: array, items: { type: object } }, condition: { type: [object, "null"] } } } }
        suggestions: { type: array, items: { type: object, properties: { kind: { enum: [request_access, ask_admin, upgrade_plan, elevate, change_setting, contact_admin] }, target: { type: object } } } }
        copy_text: { type: string }
    ViewAsStart:
      type: object
      required: [target_kind]
      properties: { target_kind: { enum: [user, role] }, user_id: { type: string, format: uuid }, role_id: { type: string, format: uuid }, customer_id: { type: string, format: uuid, description: customer-mode preview for a customer role }, reason: { type: string, maxLength: 500 } }
    ViewAsSession:
      type: object
      properties: { id: { type: string, format: uuid }, token: { type: string, description: returned once on start }, target_kind: { type: string }, target_name: { type: string }, target_member_type: { type: string }, started_at: { type: string, format: date-time }, expires_at: { type: string, format: date-time }, ended_at: { type: [string, "null"] }, blocked_write_count: { type: integer } }
    AccessRequestCreate:
      type: object
      required: [resource_type, reason]
      properties: { resource_type: { enum: [team, project, issue, customer, page, role] }, resource_id: { type: string, format: uuid }, resource_key: { type: string }, permission: { type: string }, requested_role_id: { type: string, format: uuid }, reason: { type: string, minLength: 1, maxLength: 1000 } }
    AccessRequest:
      type: object
      properties:
        id: { type: string, format: uuid }
        requester_user_id: { type: string, format: uuid }
        resource_type: { type: string }
        resource_id: { type: [string, "null"] }
        resource_name: { type: [string, "null"] }
        permission: { type: [string, "null"] }
        requested_role_id: { type: [string, "null"] }
        reason: { type: string }
        status: { enum: [pending, approved, denied, canceled, expired] }
        routed_to: { type: array, items: { type: string, format: uuid } }
        decided_by_id: { type: [string, "null"] }
        decision_note: { type: [string, "null"] }
        granted_expires_at: { type: [string, "null"], format: date-time }
        expires_at: { type: string, format: date-time }
        created_at: { type: string, format: date-time }
    AccessRequestPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/AccessRequest' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    AccessRequestResult:
      type: object
      properties: { success: { type: boolean }, request: { $ref: '#/components/schemas/AccessRequest' }, assignment: { $ref: '#/components/schemas/Assignment' } }
    ElevationRequest:
      type: object
      required: [role_id, duration_s, reason]
      properties: { role_id: { type: string, format: uuid }, scope_type: { enum: [workspace, team, project], default: workspace }, scope_id: { type: string, format: uuid }, duration_s: { type: integer, minimum: 60 }, reason: { type: string, maxLength: 1000 } }
    Elevation:
      type: object
      properties: { id: { type: string, format: uuid }, user_id: { type: string, format: uuid }, user_name: { type: string }, role_id: { type: string, format: uuid }, role_name: { type: string }, scope_type: { type: string }, scope_id: { type: [string, "null"] }, reason: { type: string }, status: { enum: [pending, active, ended, denied] }, requested_at: { type: string, format: date-time }, starts_at: { type: [string, "null"], format: date-time }, expires_at: { type: string, format: date-time }, approved_by_id: { type: [string, "null"] }, ended_reason: { enum: [expired, revoked, null] } }
    ElevationPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Elevation' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    ElevationResult:
      type: object
      properties: { success: { type: boolean }, elevation: { $ref: '#/components/schemas/Elevation' } }
    AccessReview:
      type: object
      properties:
        id: { type: string, format: uuid }
        status: { enum: [generating, generated, signed_off, canceled] }
        trigger: { enum: [scheduled, manual] }
        period_start: { type: string, format: date-time }
        period_end: { type: string, format: date-time }
        summary: "{ type: object, description: \"01 3.26 summary v1\" }"
        undecided_count: { type: integer }
        reviewer_user_id: { type: [string, "null"] }
        signed_off_at: { type: [string, "null"], format: date-time }
        reviewer_note: { type: [string, "null"] }
        created_at: { type: string, format: date-time }
    AccessReviewPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/AccessReview' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    ReviewItem:
      type: object
      properties: { id: { type: string, format: uuid }, kind: { type: string }, user_id: { type: [string, "null"] }, user_name: { type: [string, "null"] }, role_id: { type: [string, "null"] }, ref_id: { type: [string, "null"] }, detail: { type: object }, decision: { enum: [keep, revoke, flag, null] }, decided_by_id: { type: [string, "null"] }, decided_at: { type: [string, "null"], format: date-time }, decision_note: { type: [string, "null"] }, applied_at: { type: [string, "null"], format: date-time } }
    ReviewItemPage:
      type: object
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ReviewItem' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    ReviewSchedule:
      type: object
      properties: { cadence_days: { type: integer, minimum: 7, maximum: 365 }, inactive_after_days: { type: integer, minimum: 7 }, reviewer_role_keys: { type: array, items: { type: string } } }
```

### 4.4 Cross-company grants API (D-F10-3; module `identity/orggrants`; contract `contract/org_grants.yaml`)
Exists only when `workspaces.mode='cross_company'` (else `409 cross_company_disabled`), entitlement `cross_company` (Enterprise, else `402 entitlement_required` with `feature=cross_company`) and workspace setting `organizations.grants.enabled` (default **false**, workspace Owner switches it on; request to 03). Backing table (owned by `data-model/01`, added there): `organization_grants(grantor_org_id, grantee_org_id, scope_type, scope_id, level, expires_at, granted_by_id)` plus the standard `id`, `workspace_id`, `created_at`, `version` columns; `scope_type in (issue, team, project)`, `level in (view, comment)`. F02 uses the table only through `orggrants.Repo`.

| Method and path | Atom | Behaviour |
|---|---|---|
| `GET /v1/organization-grants?direction=outgoing\|incoming&org_id&scope_type&scope_id&state=active\|expired&first&after` | `org.grant.manage` (outgoing, own org); `organization.read` (incoming, read-only view of what others share with the actor's org) | keyset list; each row carries `scope_label` (issue key/title, team name, project name; only if the actor can read the scope), `grantee`, `level`, `expires_at`, `granted_by_id`, `state`. |
| `POST /v1/organization-grants` | `org.grant.manage` | body `{grantee_org_id, scope_type, scope_id, level, expires_at?, note?}`; idempotent on `(grantor_org_id, grantee_org_id, scope_type, scope_id)` (a repeat updates `level`/`expires_at`, 200). The `grantor_org_id` is **derived** from the scope's owning organisation (issue -> its team's org, team -> `teams.organization_id`, project -> owning team's org) and must equal the actor's organisation, else `403 grant_scope_not_owned`. A workspace Owner/Admin with null organisation may pass `grantor_org_id` explicitly. `expires_at` default `organizations.grants.default_expiry_days` (90), max `organizations.grants.max_expiry_days` (365, else `422 grant_expiry_too_long`); no never-expiring grant at launch. `Idempotency-Key` honoured. |
| `PATCH /v1/organization-grants/{id}` | `org.grant.manage` | `level`, `expires_at`, `note`; `expected_version`; narrowing takes effect at once, widening is audited the same. |
| `DELETE /v1/organization-grants/{id}` | `org.grant.manage` | revoke = row deleted; history stays in `audit_log` and the event stream. Effect within seconds (RULE-62), open SSE connections get `access_revoke`. |
| `POST /v1/organization-grants/preview` | `org.grant.manage` | `{scope_type, scope_id}` -> `{items_exposed: n, restricted_excluded: n}` (counts only, no titles); used by the dialog before saving. |

Errors added: `cross_company_disabled`, `grant_scope_not_owned` (403), `grant_scope_not_found` (404), `grant_self` (422, grantee equals grantor), `grant_expiry_too_long` (422), `grant_limit_reached` (422, `organizations.grants.max_per_org` default 500). Rate cost 10 for writes, per object for lists. Events (same transaction via outbox): `organization_grant.created`, `organization_grant.updated`, `organization_grant.revoked`, `organization_grant.expired` (job); audit level `security` for all (SIEM export). `403`s for atoms use the usual explain payload.

**New atom** `org.grant.manage` (request to `catalogs/permissions.md`; default grant: Owner and Admin at workspace scope, plus any role the Owner adds at scope `organization`; the grantor org's admin acts only on own organisation's scopes). Customers, guests and staff of the grantee org cannot call write endpoints.


---

## 5. Events, notifications, webhooks, realtime

### 5.1 Emitted (names exactly as catalogues; module `identity`; all in the same transaction via outbox)
| Event | Emitted by operation | Payload deltas vs catalogue |
|---|---|---|
| `member.joined` | invitation accept, domain auto-join/approve, placeholder claim, customer invite | none (`source` enum incl. `customer_invite`; approval of a pending membership uses `auto_join`) |
| `member.role_changed`, `member.updated`, `member.suspended`, `member.unsuspended`, `member.removed`, `member.ownership_transferred`, `member.merged`, `member.expired`, `member.guest_expiring`, `member.guest_expired`, `member.placeholder_claimed` | member ops and jobs | `member.guest_expiring` gains `member_type` (guest or contractor); see addendum F02-events |
| `invitation.created`, `invitation.bulk_created`, `invitation.resent`, `invitation.revoked`, `invitation.accepted`, `invitation.expired` | invitation ops | none |
| `organization_grant.created`, `organization_grant.updated`, `organization_grant.revoked`, `organization_grant.expired` | `/v1/organization-grants` ops, expiry job, hooks | payload `{grant_id, grantor_org_id, grantee_org_id, scope_type, scope_id, level, expires_at, actor_id}`; audit `security`; consumers: F10 (project list refresh), sync (access_revoke), notifications (granting admins) |
| `group.created`, `group.updated`, `group.deleted`, `group.member_added`, `group.member_removed` | group ops (bulk add emits one `group.member_added` per user, batched in one outbox write) | none |
| `role.created`, `role.updated`, `role.published`, `role.deleted`, `role.version_restored` | metadata edit, publish, delete, restore (restore emits when published, not on loading into draft) | none |
| `role_assignment.created|updated|revoked|expired` | assignment ops, jobs, access request approve, elevation approve | none |
| `access_request.created|approved|denied|canceled|expired`, `elevation.requested|granted|denied|reverted` | access tools | none |
| `view_as.started`, `view_as.ended` | view-as | none |
| `access_review.generated`, `access_review.signed_off` | job / sign-off | none |
| `issue_share.created|updated|revoked|expired` | shares, member removal cascade, job | none |
| `organization.linked|unlinked`, `organization.created` | organisation ops | none |
| `domain_join_rule.*` | not emitted here (F03) | |
| `authz.invalidated` | **one per transaction** that bumped `authz_version` (coalesced by `authzinv.MarkDirty`) | `reason` is the first cause code; `scopes` union; `user_ids` only when <= 100 users affected (else omitted and clients refetch) |
| `seat.changed` | DB trigger of 01 (not emitted by Go code) | |
| new (addendum F02-events): `member.approval_denied`, `seat.limit_reached`, `access_review.item_decided` | pending denied; seat check failed on an activation path; review item decision | see `catalogs/addenda/F02-events.md` |

### 5.2 Consumed
| Event | By | Action |
|---|---|---|
| `member.removed`, `member.guest_expired`, `member.expired`, `member.suspended` | identity cascade (same transaction, not async) | revoke assignments (`role_assignment.revoked` reason `member_removed`), revoke shares (`issue_share.revoked` cause `member_removed` or `member_expired`), end elevations, cancel pending access requests, delete `team_members` owner rows, call `settings.DeleteScope('user', id)` and role default cleanup, revoke sessions; for `member.removed` and `member.suspended` F19 (consumer, R2-S7) clears the webhook opt-ins of every webhook created or enabled by the member and disables it with `disabled_reason='owner_removed'` when an opt-in was set |
| `team.deleted`, `team.archived` | `identity.sweep_scopes` | remove overrides and assignments scoped to the team |
| `project.deleted`, `customer.deleted`, `label.deleted`, `issue_type.deleted` (`*.deleted` of 04/05/02/03) | `identity.sweep_scopes` | same for their scope type; also `role_permissions.orphaned_at` for `field.<key>.*` when `custom_field.deleted` |
| `issue.deleted` / `issue.purged` | share cleanup | `issue_share.revoked` cause `issue_deleted` |
| `customer.created`, `customer.merged` | customer-people | on merge: customer memberships repointed by 05 through `SetMemberCustomer`; F02 revokes duplicates of `issue_shares` (dedupe keep higher level) |
| `workflow_transition_acl` / `setting.updated` (`security.admins_see_all`, `rules.leads_can_manage`, `team.inherit.access`) | `authzcache` | invalidate snapshot (writer already bumped `authz_version`) |
| `workspace.suspended`, `workspace.delete_requested` | gate in `authzcache` | snapshot marks workspace not active |
| `job.*` for `identity.*` kinds | observability only | |

### 5.3 Notifications (types exist; `06` renders)
`access_request`: new request -> team owners / holders of `access.request.review` (Inbox + optional email, per prefs); decision -> requester; `elevation.requested` -> holders of `elevation.grant`; `system_notice`: guest expiring (inviter, admins), elevation granted/reverted (admins), ownership transferred (both owners), member merged, review generated (reviewers), invitation emails (via `email.Queue`, template `invitation`, `invitation_reminder`, `issue_share`), seat limit reached (admins, max once per 24 h per workspace), role publish summary to admins is **not** sent (audit only).

### 5.4 Webhooks
Catalogue mappings stay (Member create/update/remove for member events). No payload delta. `include_internal` irrelevant here (identity data is internal; webhooks of model `Member` are admin-only subscriptions). Never include emails of customers to webhooks of non-admin owners (06 rule).

### 5.5 Realtime and sync
- SSE `sys` channel carries `authz.invalidated` to every connected client of the workspace; clients refetch `GET /v1/me/permissions` (ETag = `authz_version`, 304 when unchanged).
- Sync packets: entities `roles` (metadata only), `groups`, `people` (directory: id, name, avatar, member_type, status; email only for internal viewers), `me_permissions`. Tombstone change type `access_revoked` for any entity the actor lost access to (issue, project, team, customer) emitted when `authz.invalidated` removes visibility; the sync engine (F26) computes it by re-evaluating visibility for the actor's cached ids server-side during the next delta.
- `GET /v1/sync/bootstrap` includes `me_permissions` and `roles` metadata (cheap, <20 KB).

---

## 6. Permissions and visibility

### 6.1 Atoms (existing names only; none new, see `catalogs/addenda/F02-permissions.md`)
Members: `member.read`, `member.update`, `member.invite`, `member.invite.guest`, `member.invite.customer`, `invitation.manage`, `member.suspend`, `member.remove`, `member.role.assign`, `member.admin.manage`, `member.owner.manage`, `member.merge`, `customer.org.read`, `customer.org.member.manage` (condition `same_customer`), `customer.read`. Groups: `group.read`, `group.manage`. Roles: `role.read`, `role.manage`, `role.override.manage`, `role.publish`, `role.import_export`. Ownership: `workspace.owner.transfer`. Sharing: `issue.share.guest`, `issue.share.customer`, `issue.read`. Access tools: `access.request.create|read|review`, `elevation.use|grant|revoke|read`, `view_as.use`, `authz.explain.any`, `access_review.read|manage|export`. Organisations: `organization.read|manage`. **One new atom:** `org.grant.manage` (cross-company grants, 4.4; to be added to `catalogs/permissions.md` addendum). Baseline: `me.*`, own explain, own permissions.

### 6.2 Scopes
`member.role.assign` and `member.invite.guest` are evaluated at the target scope (team, project, customer). `access.request.review` and `elevation.grant` at `workspace`/`team`/`project`. `team.member.manage` is not used here. Developer lead holds `access.request.read|review` at team scope only (default grant per 01 §5.3).

### 6.3 Member-type behaviour
- Customers: may read their org's people (`customer.org.read`), manage them only as Customer admin (`customer.org.member.manage` + `same_customer`). Never see staff members, other orgs, roles, groups or the matrix. Cannot file access requests, elevate, view-as, or be in internal groups.
- Guests: see nothing in this feature except their own profile and share chips.
- Members directory visible to internal members with `member.read`; people pickers (`directory.Search`) apply L1c (organisation separation) and never return customers/guests to non-staff unless the picker is customer-scoped.

### 6.4 Audit
Every operation that emits an event with catalogue audit level `log` or `security` writes `audit_log` with `before`/`after` (role cell diffs summarised; full diff stored in `config_versions`). Denied checks of `security`-level atoms audit with the explain payload (done by F3). `authz.explain.any` use against another user is itself audited (`security`). View-as start/end and each blocked write counter flush audited. Ownership transfer, owner/admin role changes, publish, and review sign-off are `security` and also go to SIEM export.

### 6.5 Security guards worth stating
Escalation check (RULE-14), member-type ceiling at write and read time, `role.publish` cannot be used to give the actor a protected atom they lack when they are not Owner (Admin cannot edit the Owner role: `owner` role cells are read-only except via Owner with `member.owner.manage`), tokens of view-as sessions carry `scope=read` and are rejected on mutating routes with `view_as_read_only`, invitation tokens are 256-bit, hashed (sha256), never logged.

---

## 7. Business rules and edge cases

Numbering is global for tests (`RULE-n`). i18n keys listed in UI section 9.9 (`err.*`).

### 7.1 Members and ownership
- RULE-1 `member_type` is immutable; to change it, remove and re-invite (error `err.member_type_immutable`).
- RULE-2 A user has at most one membership per workspace (`unique(workspace_id,user_id)`). Inviting an email that is already an `active` member -> skipped with `member_exists`.
- RULE-3 At least one **active Owner** (human, internal, status active, with base role `owner` or an active workspace-scope `owner` assignment) must exist after every transaction. Checked in service (`owners.Guard`) before the DB trigger `trg_ensure_owner_exists`; violations -> 409 `last_owner` with `extensions.owner_count=1`. Applies to suspend, remove, role change, expiry job, role delete, assignment revoke, merge, user deactivation.
- RULE-4 Ownership transfer: caller must be Owner with fresh authentication (`auth_time` <= 10 min else 401 `reauth_required`); `confirm_email` must equal target email (case-insensitive); target must be active internal human; transaction: add target to Owner (`member.owner.manage`), optionally demote caller to `demote_self_to_role_id` (default none: caller stays Owner), emit `member.ownership_transferred` and `member.role_changed` for both. An Owner cannot demote themselves while sole owner.
- RULE-5 Role changes: base role replace is atomic (`PATCH role_id` with `expected_version`). Assigning `owner` needs `member.owner.manage`; assigning `admin` needs `member.admin.manage`; both need fresh auth. Admins cannot change their own role or an Owner's.
- RULE-6 Suspend frees the seat immediately (`seat.changed`), blocks sign-in (`user_suspended` via membership gate), keeps assignments, shares, and authored content. Unsuspend calls `seats.Check`; on failure 403 `seat_limit_reached` and `seat.limit_reached` event.
- RULE-7 Remove: sets `status='removed'`, `removed_at`; in the same transaction revokes assignments/elevations/shares (see 5.2), deletes team memberships, group memberships and API keys owned by the user within the workspace are revoked by F03 on `member.removed` (consumer). Optional `reassign_to_user_id` runs `reassign_user` mode `offboard` (inline when < 200 affected rows else job `identity.merge_members` variant, 202). Without target, open issues keep assignee shown as "Removed user"; no data deleted.
- RULE-8 Seat check runs at every activation path: invite accept, unsuspend, approve pending, domain auto-join, placeholder/stub claim (for the member types the seat policy weights > 0). Sending an invitation never blocks (warns with `seat_warning`); acceptance blocks.
- RULE-9 Pending (domain-approval) members can authenticate only to a "waiting for approval" page; approve needs `invitation.manage` (staff) or `customer.org.member.manage` (same org) per `customer_admin_policy.can_approve_domain_joins`; deny emits `member.approval_denied` and sets `removed`.
- RULE-10 `PATCH` of `customer_id`/`organization_id` is allowed only for the matching member type (`customer` for customer_id; non-guest for organization); changing `customer_id` calls `provision.SetMemberCustomer` so 05's contact row stays equal (single transaction).
- RULE-11 Members with an expired `expires_at` are removed by `identity.expire_members` (hourly): guests -> `member.guest_expired`, others -> `member.expired`; the sign-in gate rejects an expired membership immediately without waiting for the job.
- RULE-12 Members list never returns `placeholder`/`stub` users unless `status=placeholder` is requested; stubs are shown only on the customer page (05).

### 7.2 Roles, assignments, escalation
- RULE-13 Customer/guest roles and groups may only hold atoms whose `allowed_member_types` include their type; `allow` cells violating it fail with `member_type_ceiling` (write-time) and are ignored at read time (defence in depth). `deny` cells are always accepted.
- RULE-14 No privilege escalation: for `createRoleAssignment`, access request approval, share creation and invitation with a role, the granter must be allowed to grant: either holds `member.admin.manage` (any non-owner role) / `member.owner.manage` (any role), or the target role's allow-cells at the target scope are a subset of the granter's own effective allow-set at that scope (computed by `authz.PlanSet`). Else 403 `escalation_forbidden` with the first missing atom. Developer leads therefore can only hand out roles at most equal to theirs inside their team. **Batch 15 (D-02): this check is shared.** F19 reuses it (`authz.CheckEscalation`, error `escalation_forbidden`) at app-user role choice, workspace-key creation, OAuth consent for `actor=app` and role changes of app users; role assignment of app users is approver-only; each refusal writes an `audit_log` row `escalation.refused` (security level; an audit action, not a catalogue event).
- RULE-15 Assignment scopes must reference existing same-workspace targets (`trg_scope_target_exists`); expiry required for guests' scoped grants beyond membership expiry and for `elevation`; a guest assignment cannot outlive membership expiry (clamped).
- RULE-16 Groups: homogeneous member type; group role assignments apply to every current member and future joiners immediately; deleting (archiving) a group revokes its assignments and removes memberships; SCIM/oidc-sourced groups: membership read-only (`err.group_source_readonly`).
- RULE-17 Built-in roles are editable only with entitlement `custom_roles` (Plus and above). Free/Pro: matrix is read-only with upgrade CTA; invitations and assignments of built-in roles still work. `403 entitlement_required feature=custom_roles` on draft endpoints.
- RULE-18 Protected role `owner`: **read-only** in the matrix (cells cannot be edited, the role cannot be deleted or renamed away from `system_key`); cloning it is allowed. Deny rows for `is_protected` atoms cannot exist on `owner` (`protected_atom`); other roles may deny them (that cannot lock out Owners).
- RULE-19 Role delete: blocked with `role_in_use` while members, active assignments, pending invitations, domain join rules or group assignments reference it, unless `reassign_to_role_id` of the same member type is given (job-less transactional update <= 5,000 rows, otherwise 202). Built-in roles may be deleted unless protected (Owner) or last role of a member type that has `domain_join_rules`/defaults (`err.role_last_of_type`). Deleting a role used as `base_role_id` by others is blocked.
- RULE-20 Base role chain depth <= 3, no cycles, same member type; child cells override base cells with the same `(permission,scope,condition)`; union and deny-wins apply between role and base.
- RULE-21 Cell uniqueness per role: at most one allow and one deny per `(permission, scope_type, scope_id, condition)`; the draft editor represents the three states Allow/Deny/Inherit (Inherit = no row).
- RULE-22 Condition vocabulary per atom is the catalogue column "Conds"; unknown condition on write -> `validation_failed` `roles.condition_not_allowed`.
- RULE-23 `workflow.transition.*` atoms are never stored (rejected with `roles.transition_atom_not_storable`); the matrix links to the workflow editor.
- RULE-24 Dynamic atoms `field.<key>.view|edit` validated against pattern rows and existing field keys or `*`; deleting a field marks rows `orphaned_at`; publish warns (`roles.field_orphaned`) and offers cleanup.
- RULE-25 Scoped overrides limited to scopes listed in the atom's `applicable_scopes`; a team-scoped override on a role applies to descendants only when `team.inherit.access` is true on the descendant; label scope uses issue labels at evaluation time.

### 7.3 Draft and publish
- RULE-26 One open roles draft per workspace (`config_drafts` domain `roles`); all admins share it (D-wfc-1). `PUT` requires `expected_version` of the draft; mismatch -> 409 `conflict` with the current draft (editor offers merge/reload). Autosave debounced 800 ms.
- RULE-27 Draft starts from live (`base_version = live published_version`). Publish fails with 409 `draft_conflict` if live moved (another admin published a partial publish) unless the server can rebase automatically (disjoint role ids) -> rebase silently and report `rebased=true`.
- RULE-28 Publish validation (errors block, warnings do not): atoms known, member-type ceiling, scope targets exist, conditions allowed, protected atoms, no base cycle/depth, role names unique (case-insensitive) per workspace, Owner unchanged, **no lockout**: after publish at least one active Owner still has every protected atom, and the publishing admin retains `role.publish` (else error `roles.self_lockout`). Warnings: orphaned field cells, a role with zero allow cells, wide deny on `issue.read`.
- RULE-29 Publish is one DB transaction: apply diff to `roles`/`role_permissions`, write `config_versions` (entity `roles`, snapshot + diff), set `roles.published_version`, bump `authz_version` exactly once, call `config.Bump(ws,'roles')`, emit `role.published` per changed role (diff counts + `impacted_user_count`), enqueue `authz.invalidated`. Takes effect for all in-flight requests at the next request start (<= 1 s typical).
- RULE-30 Partial publish (`role_ids`) applies only those roles; the remaining changes stay in the draft (with `base_version` advanced). Deleting a role in the draft is publishable only when RULE-19 passes at publish time.
- RULE-31 Restore of a version loads the snapshot into the draft; ids that no longer exist are recreated as new roles (new ids) only if the role was deleted live (flag `restored_deleted=true` in the response).
- RULE-32 Export JSON `kind=draqen.role v=1` contains cells with scope references by `key`/`name` (team key, project key, label name), never raw ids; import maps by `map_scopes_by` and reports unmapped scopes as warnings and drops those cells (`drop`) or fails (`key|name`) per option.
- RULE-33 Impact numbers = distinct active users per changed role (base members + direct assignments + group assignments + active elevations), computed in SQL (8.4), cached with the draft version for 60 s.
- RULE-34 Reset to blueprint: replaces the role's cells in the draft with `blueprint_ref` cells (additive blueprint merge keeps admin-added scoped overrides unless `discard_overrides=true`).

### 7.4 Invitations and guests
- RULE-35 Token: 256-bit random, only sha256 stored, emailed once; `GET /v1/invite/{token}` returns the same 404-like `invitation_invalid` for unknown, revoked and expired (no enumeration); accept requires verified email equality (citext) and a realm of the invitation's member type.
- RULE-36 One pending invitation per `(workspace,email)`; re-inviting resends (counts `send_count`, max 5, then `validation_failed` `err.invite_resend_limit`) and may change role/teams while pending.
- RULE-37 Guest invitations: `member_expires_at` required (default now+30 d, max `guest_invites.max_days` default 90); `guest_invites.enabled=false` -> 403 `policy_disabled`; entitlement `guest_access`. Guests cannot have teams (`invitation_teams` rows rejected), organisations, or customer ids.
- RULE-38 Customer invitations need `customer_id` (one organisation); Customer admins can invite only into their own customer (condition `same_customer`), only roles `customer_user` (and `customer_admin` only if `customer_admin_policy.can_grant_admin`), at most `max_pending_invites` pending, and their invitation emails use the customer realm and customer branding.
- RULE-39 Domain-rule interplay: an invitation to an address whose domain matches a customer `domain_join_rules` row for a different customer than `customer_id` -> warning `invite_domain_mismatch` (staff can force; customer admins blocked).
- RULE-40 Bulk CSV: client parses (RFC 4180, UTF-8, BOM tolerated, headers `email,role,member_type,teams,customer,expires_at,guest_days,message`, case-insensitive, `;` separates teams); max 500 rows; per-row validation errors (`invalid_email`, `unknown_role`, `role_member_type_mismatch`, `unknown_team`, `unknown_customer`, `guest_expiry_required`, `duplicate_in_file`, `member_exists`, `pending_exists`, `domain_blocked`, `policy_disabled`); `dry_run=true` returns all errors without writes; real run is all-valid-rows-or-none by default? Decision: **valid rows are created, invalid rows reported** (`partial=true`) with a `batch_id`; each created invitation shares `batch_id`; emails sent through the outbox in batches of 50/s per workspace (rate class `invite`: 1,000 invitations per hour per workspace).
- RULE-41 Accepting creates, in one transaction: user (if `invited`) -> `active`, `workspace_members`, `team_members` (internal only), `invitation_shares` -> `issue_shares` (level, expiry = member expiry), `role_assignments` source `invitation` when the role differs from base (not used at launch: invitation carries only the base role), `member.joined` source `invitation` (or `customer_invite`), `invitation.accepted`, seat check first.
- RULE-42 Share-by-email: `POST /issues/{id}/shares` with `email`: if the email is already a guest/customer member -> plain share; if unknown -> creates a guest invitation (needs `member.invite.guest` + `issue.share.guest`), attaches `invitation_shares`; if the email is an **internal** member -> `validation_failed` `err.share_internal_member` (they already have access by role).
- RULE-43 Guest default access: guest role has no `issue.read` at workspace scope; visibility is only via `issue_shares` (and optional `role_assignments` with `access_level` on project/team scope created by admins). Guests never get internal comments/fields (ceiling).

### 7.5 Shares
- RULE-44 Share levels `view` < `comment` < `edit`; edit = customer-editable fields only; admin and internal data unreachable. Level is a clamp on the grantee's role (`issue_shares.level` evaluated by `authz`).
- RULE-45 Grantee must be a `guest` or `customer` membership, or a customer organisation; internal members are rejected. `expires_at` for guest grantees defaults to and may not exceed the member's expiry. Customer admins can share only to users/org of their own organisation, and only issues visible to them (`issue.read` with their visibility predicate).
- RULE-46 Share creation needs `issue.share.guest` (guest grantee) or `issue.share.customer` (customer grantee) at the issue's scopes, plus entitlement; makes a `visibility='internal'` issue visible to that grantee (S7); hide-label always wins (checked at creation: warning `share_blocked_by_hide_label`, share still stored but inert, UI flags it); security levels: share does **not** bypass L1b; creating a share on a restricted issue by someone who can see it succeeds but the dialog warns the grantee will not see it unless they are level members.
- RULE-47 Revocation: manual, member removal/expiry cascade, issue delete; revoked rows kept; predicates ignore revoked; `expires_at` also checked at query time. Notification to grantee on create (email link); none on revoke.
- RULE-48 One live share per `(issue,user)` and `(issue,customer)`; creating again upgrades/downgrades the level (updates the existing row, event `issue_share.updated`).

### 7.6 Customer admins
- RULE-49 A customer admin sees/manages only members with `customer_id` equal to their own; the API filters in SQL (`customer_id = actor.customer_id`) regardless of the path parameter (path mismatch -> 404).
- RULE-50 A customer admin cannot remove or demote themselves if they are the last active customer admin of the org (409 `last_customer_admin`); staff can.
- RULE-51 Customer-admin actions never touch staff roles, groups, or other orgs; they cannot change email, name or title of members; they can suspend/remove (policy flag `can_remove` default true) and resend/revoke their org invitations.
- RULE-52 `customer.org.member.manage` is `security` audited; every action also writes to the customer's Activity tab through 05 events (`customer.contact_added|updated|removed` emitted by 05 consuming `member.joined`/`member.role_changed`/`member.removed`).

### 7.7 Access tools
- RULE-53 View-as: needs `view_as.use` and `security_policy.view_as.enabled`; session TTL <= `view_as.max_ttl_s` (default 3600); token read-only: any non-GET/HEAD, non-`query` POST -> 403 `view_as_read_only` (increments `blocked_write_count`); effective access = target ∩ admin (including L1b security layer and hidden customer data); targets: user, role (synthetic subject at workspace scope), customer-mode (role of customer type + `customer_id`); cannot target an Owner unless the admin is Owner; cannot chain (view-as inside view-as); sync store runs in-memory only, no IndexedDB, no offline queue; banner non-dismissable; `view_as.started|ended` audited.
- RULE-54 Explain: returns the layer trace of 01 §4.2 with matched cells; for customers/guests (self) only `{allowed, reason, suggestions}` (no role names, no atom internals); `draft=true` evaluates the open draft (needs `role.manage`); output is deterministic and identical to `Can` (single code path: explain re-runs `Can` with tracing, never a second implementation).
- RULE-55 Access requests: internal members only (customers/guests 403 `member_type_ceiling`); one pending request per `(requester, resource_type, resource_id/key)`; max 10 pending per requester; routed to team owners (resource in a team) else holders of `access.request.review` at workspace; requester excluded from approvers; auto-expire after 14 days (job); approval creates `role_assignments` (source `access_request`, `source_ref_id`), scope derived from the resource (team -> team scope, project -> project scope, issue -> its team scope unless role scope given, customer -> customer scope, page/role -> workspace), default expiry suggestion 30 days (blank = permanent allowed only for approvers with workspace-level `member.role.assign`); RULE-14 applies; customers never routed.
- RULE-56 Elevation: only roles listed in `security_policy.elevation.eligible` for the requester (by role or group); `duration_s <= max_duration_s` (default 86,400) clamped; reason required by default; approval by an `elevation.grant` holder who is not the requester (`self_approval_forbidden`), RULE-14 applies; on approve: `elevations.status='active'`, `starts_at=now`, `expires_at=min(now+duration, max)`, create `role_assignments(source='elevation')`, emit `elevation.granted`; `identity.expire_elevations` (every minute) ends them (`ended_reason='expired'`) and revokes the assignment; early end via revoke; a pending request older than its requested duration (min 1 h) lapses to `denied` with `elevation.denied` note `lapsed`; at most one pending/active per `(user, role)`; elevation never adds atoms beyond the member-type ceiling; owner role is never eligible.
- RULE-57 Access review: generate (scheduled per `access_review.cadence_days` or manual) a snapshot into `access_reviews` + `access_review_items` + CSV; item kinds per 3.2; `inactive_user` = no activity for `inactive_after_days`; `guest_expiring` within 14 days; `external_no_expiry` = customer/guest with `expires_at` null where policy requires one; decisions `keep`, `flag`, `revoke` (revoke performs the action with the decider's own permission check: revoke assignment needs `member.role.assign`, suspend needs `member.suspend`, end elevation needs `elevation.revoke`); sign-off requires reviewer in `reviewer_role_keys`, cannot be the sole subject of the review items, blocked while any `flag` item lacks a follow-up decision unless `allow_undecided`; signed reviews are immutable (items read-only).
- RULE-58 Access review is entitlement `access_reviews` (Enterprise); manual run limited to 1 per 10 minutes; generation is a job and idempotent (`review.id` stable), 10k members within 60 s.

### 7.8 Placeholders, merge, cross-company, cache
- RULE-59 Placeholder claim (done at login by F03 calling `provision.ClaimPlaceholderOrStub`): policy `placeholder_claim` (`auto_verified_email` default / `invite_required` / `off`); claim keeps the same `users.id`; if an `active` user already owns the verified email, it becomes a merge into that user (job); seat check applies (internal).
- RULE-60 Merge: `member.merge`; source must be `placeholder`, `stub` or an active duplicate with same member type; target active; `reassign_user` runs in batches (1,000 rows per transaction), idempotent and resumable, cursor in job payload; preview shows per-column counts and blockers (instance admin source, both have local credentials, active elevations ended first); verification must show zero non-attribution references else the job fails with `table.column` and leaves the source untouched except already moved rows (safe to rerun); `issue_events`/`audit_log` attribution is never rewritten (D-identity-13); emits `member.merged`.
- RULE-61 Cross-company: `organization.*` endpoints exist only when `workspaces.mode='cross_company'` (else `cross_company_disabled`); a member belongs to at most one organisation, guests none; assigning a member to an organisation requires that none of their team memberships conflict (team org owner differs) -> 409 with the conflicting teams; directory, group, customer lists add `organization_id IS NULL OR = actor_org` (L1c); inviting with `organization_id` is available only to actors whose own `organization_id` equals it or is null; switching mode back requires all `organization_id` null.
- RULE-62 Authz invalidation: every mutation of roles, cells, assignments, groups, group members, memberships (role/status/type/expiry/customer/org), team members, team tree, elevations, shares, security policy, key settings (via 03 writers) bumps `workspaces.authz_version` exactly once per transaction and emits one `authz.invalidated`; consumers must never rely on TTL; a request that started before the bump completes with the old snapshot (acceptable, < 1 s window) but its writes are re-checked by DB constraints (member type, tenant); long-lived SSE/stream connections re-check permissions per event send.
- RULE-63 Time-based expiry (assignments, elevations, shares, memberships, view-as) is evaluated at use against `now()`; jobs only clean up and emit events, so a delayed job never extends access.
- RULE-64 Concurrency: member and group PATCH use `expected_version` (409 `conflict` with current object); assignment create is idempotent on the partial unique (second identical call returns the existing row, 200); two simultaneous owner demotions are serialised by `SELECT ... FOR UPDATE` on the Owner member rows inside `owners.Guard`.
- RULE-65 Undo: suspend/unsuspend, share revoke and assignment revoke are reversible by the toast Undo (client sends the inverse op within 10 s; server needs no special state). Remove, merge, role delete are not undoable (confirm dialogs).
- RULE-66 Import/sync origin: members created by importers appear with `origin`; placeholders show a "Placeholder (not a seat)" chip; imported role mappings arrive as assignments with `source='blueprint'` or `direct`; SCIM-created members cannot change role in the UI if the IdP group mapping owns it (`err.managed_by_scim`).
- RULE-67 Tenant isolation: every query runs under `app.set_context`; IDs from other workspaces return 404; the invitation public endpoints resolve the workspace only from the token hash via the SECURITY DEFINER function.
- RULE-68 Limits by plan: Free 10 members (`members.max`), groups need `groups` (Pro+), custom roles Plus+, access tools Plus+ (`access_tools`), reviews Enterprise, cross-company Enterprise, guests need `guest_access`, customers need `customers`; limits return `entitlement_required` with `feature` and `upgrade_hint`.
- RULE-69 Customer-admin invites (D-F02-6, D-F14-7 answered): a customer admin invites **customer users only**; the `can_grant_admin` flag of `customer_admin_policy` stays **false by default** and only staff promote to `customer_admin` (staff with `member.role.assign`) unless an Owner flips the policy. **Invite domain enforcement:** the invited address must be on a **verified** domain of the inviter's customer (F14 `IsDomainVerified`), else `422 invite_domain_not_allowed` with `extensions.allowed_domains`; staff are not restricted. Workspace setting `customers.invite_any_domain` (bool, default **false**, scope workspace, changeable **only by the instance superadmin**, not by workspace Owner; audit `security` with before/after; request to 03) lifts the check for that workspace. Bulk CSV invites by customer admins apply the same per-row check (row error `invite_domain_not_allowed`).

### 7.9 Cross-company authorisation (organisation grants; D-F10-3 answered)
Scenario: workspace in `cross_company` mode with organisations A, B, C. Company A authorises company B to see A's items; C sees nothing of A. Off by default, Enterprise only (entitlement `cross_company`, setting `organizations.grants.enabled`).
- RULE-70 **Grant semantics.** `organization_grants(grantor_org_id, grantee_org_id, scope_type, scope_id, level, expires_at, granted_by_id)`: scope `issue` (that issue and its sub-issues are **not** implied; sub-issues need their own grant or a team/project grant), `team` (all current and future issues owned by that team), `project` (the project, its milestones and updates, and issues in it that belong to teams of the **grantor** organisation; issues of other organisations in the same project are never exposed by this grant). `level=view` allows read atoms only; `level=comment` adds comment creation. A grant never adds a permission the grantee's own role lacks: effective = (grantee role atoms) AND (grant level ceiling). View: `issue.read`, `project.read`, `team.read`. Comment: view plus `issue.comment.internal` (not `.external`, never customer-facing). Nothing else (no edit, assign, transition, delete, relations writes, field edits).
- RULE-71 **Isolation properties.** (a) C sees nothing of A or B's items through any surface (issue get/list/search/count/group-by/board, sync, SSE, exports, notifications, mentions, link unfurls, relation chips, activity, attachments, saved views, dashboards, webhooks). (b) Grants are **not transitive** (A->B and B->C gives C nothing) and B cannot re-share. (c) Customers and guests of B are never covered (only members with `member_type='internal'` and `organization_id = grantee_org_id`). (d) Restricted (security-level, S1) issues stay hidden even under a grant (`restricted_excluded` in preview). (e) A grantee sees A's items but **not** A's `internal` comments or A's internal-only fields; it sees `external` comments and comments authored by members of B (grantee comments are stored `internal` with `author_org_id = B`, so A staff see them and A's customers never do; decision D-F02-12). (f) A's people directory stays hidden to B except display name and avatar of authors on visible items.
- RULE-72 **Lifecycle.** Expiry evaluated at use (RULE-63), job `expire_org_grants` only emits `organization_grant.expired` and notifies the granting admin 7 days before and at expiry. Deleting an organisation, moving a team to another organisation, switching mode back to `single_company` (blocked while grants exist, 409 `grants_exist`), or removing the scope revokes the affected grants (event + audit per grant). Moving an issue to a team of another organisation ends issue-level grants on it. Every create/update/revoke bumps `authz_version` once (RULE-62).
- RULE-73 **Visibility predicate extension (contract with the L1c provider, 01 section 4.4).** Today L1c is `row.organization_id IS NULL OR row.organization_id = actor.organization_id`. The extension adds an OR branch evaluated only when the actor is internal, has an organisation, and the snapshot holds active grants:
  `OR (row.organization_id = ANY(snapshot.grantor_orgs_for_scope) AND (row.team_id = ANY(snapshot.granted_team_ids) OR row.project_id = ANY(snapshot.granted_project_ids) OR row.id = ANY(snapshot.granted_issue_ids)))`
  where the three arrays come from `authzcache` (loaded from `organization_grants` with `expires_at IS NULL OR expires_at > now()`, capped at 5,000 ids per organisation, beyond which the snapshot falls back to `EXISTS (SELECT 1 FROM organization_grants g WHERE g.grantee_org_id = $actor_org AND g.grantor_org_id = row.organization_id AND ...)`). Contract: `authz.OrgGrantFragment(ctx, actor) (visibility.Fragment, GrantLevelResolver, error)` is called by the L1c provider; it returns an empty fragment (no extra rows) when the feature is off. `GrantLevelResolver.Level(rowRef) (none|view|comment)` is used by write-path checks so that `Can(issue.comment.internal)` on a granted row passes only at `comment`. The resolved level is the maximum over matching grants. Every other layer (L0 tenant, L1a customer, L1b security level, L2 role scope) still applies unchanged; the extension can only add rows to L1c, never bypass L0/L1b. F04/F10 list queries and the sync providers call the shared `visibility` function only; none builds its own grant SQL.
- RULE-74 **Roadmap/project integration.** A `project` grant makes the project appear in the grantee's project list and roadmap read-only with a "Shared by <Org A>" badge (F10 section 7); roadmap share links (guest principal) are unaffected and never use grants. A `team` grant exposes the team's issues in search and the Issues list under a "Shared with us" filter (`shared_with_me=true`); no team entity is added to the grantee's sidebar except via explicit pinning.
- RULE-75 **Admin UI and audit.** Admin > Organisations > Sharing tab (9.10) lists outgoing and incoming grants; entry points "Share with company" in the issue Share dialog (F02 9.5), team settings and project settings. Every create/update/revoke/expire writes `audit_log` level `security` (`before`/`after`, grantor, grantee, scope label, level, expiry, actor); the grantee organisation's admins can see incoming grants and their audit rows (read-only, without notes).

---

## 8. Backend design

### 8.1 Package layout (`draqen-api/internal/identity/`; one handler per file, <= ~80 lines; services <= ~250 lines split by verb)
```
internal/identity/
  http/                      # handlers only: decode, authz.Can, call service, encode
    members_list.go members_get.go members_update.go members_suspend.go members_unsuspend.go
    members_remove.go members_approve.go members_deny.go members_merge.go members_merge_preview.go
    ownership_transfer.go seats_get.go
    invitations_list.go invitations_create.go invitations_bulk.go invitations_resend.go invitations_revoke.go
    invite_preview.go invite_accept.go
    groups_list.go groups_create.go groups_get.go groups_update.go groups_archive.go groups_members.go
    permissions_catalogue.go roles_list.go roles_get.go roles_create.go roles_meta.go roles_delete.go roles_clone.go
    roles_draft_get.go roles_draft_put.go roles_draft_discard.go roles_draft_validate.go roles_draft_diff.go
    roles_publish.go roles_versions.go roles_restore.go roles_import.go roles_export.go roles_reset.go
    assignments_list.go assignments_create.go assignments_update.go assignments_revoke.go
    shares_list.go shares_create.go shares_update.go shares_revoke.go shares_grantees.go
    customer_members.go orgs.go orgs_assign.go
    me_permissions.go explain.go viewas.go access_requests.go elevations.go access_reviews.go review_items.go
    routes.go                # registers everything with permission+entitlement metadata from the contract
  members/    service.go list.go update.go lifecycle.go approve.go remove.go repo.go dto.go
  owners/     guard.go transfer.go
  invites/    service.go create.go bulk.go validate_row.go token.go accept.go preview.go repo.go mail.go
  groups/     service.go repo.go
  roles/      catalogue.go service.go repo.go meta.go delete.go
  matrix/     doc.go validate.go diff.go impact.go apply.go publish.go versions.go importexport.go blueprint.go
  assign/     service.go escalation.go repo.go
  shares/     service.go repo.go grantees.go invite_attach.go
  customerpeople/ service.go policy.go
  orgs/       service.go repo.go
  authzcache/ snapshot.go loader.go actorview.go version.go cache.go whatif.go
  authzinv/   dirty.go commit_hook.go sse.go
  explain/    explain.go trace.go suggestions.go render.go
  viewas/     service.go token.go middleware.go
  requests/   service.go routing.go repo.go
  elevations/ service.go policy.go repo.go
  reviews/    generate.go items.go csv.go decide.go signoff.go
  seats/      check.go usage.go
  provision/  redeem.go claim.go domain_join.go placeholder.go stub.go
  merge/      preview.go job.go registry.go
  jobs/       expire_members.go expire_assignments.go expire_elevations.go expire_invitations.go
              expire_requests.go expire_shares.go sweep_scopes.go access_review_run.go merge_members.go
  events/     emit.go payloads.go
```
Handlers: `func (h *Handlers) UpdateMember(w, r)`: parse -> `h.az.Require(ctx, atom, res)` -> `h.members.Update(ctx, in)` -> `render`. Services take `tx.Run`. No handler touches SQL.

### 8.2 `authzcache`: snapshot, version check, invalidation
```go
func (l *loader) Get(ctx, ws) (*Snapshot, error) {
    v := currentVersion(ctx, ws)                    // SELECT authz_version FROM workspaces WHERE id=$1  (first statement of every request, same txn)
    if s, ok := l.local.Get(ws); ok && s.Version == v { return s, nil }
    s, err := l.singleflight.Do(key(ws, v), func() { return l.build(ctx, ws, v) })
    l.local.Put(ws, s)                              // keep only newest version per workspace
    return s, err
}
// build: 6 queries (all index-backed) executed at REPEATABLE READ so version and data agree:
// roles+role_permissions (join by role_id), role base chains (flatten in Go), teams+closure+privacy, settings (3 keys), policy json,
// closed-field sets per scope chain, workflow_transition_acl rows are NOT loaded here (F-workflow reads them)
// If workspaces.authz_version at the end != v, retry once (a bump raced the load).
func (l *loader) ActorView(ctx, s, m) (*ActorView, error) {   // per request, lazily, memoised in ctx
    // assignments (user) + group_members->assignments(group) + team_members + elevations as assignments
    // 3 point queries by (workspace_id, user_id)
}
```
Size: 12 roles x ~420 atoms plus overrides (hundreds) -> < 2 MB per workspace; local LRU of 200 workspaces; ActorView per request O(tens of rows). Cold build target < 40 ms p95.

Invalidation:
```go
func MarkDirty(tx Tx, scopes []Scope, users []uuid.UUID) {
    d := tx.Local("authz.dirty")                 // one struct per tx
    d.addScopes(scopes); d.addUsers(users)       // union
    tx.OnCommitBefore(func() { UPDATE workspaces SET authz_version = authz_version + 1 WHERE id = $ws })  // exactly once, same tx
    tx.Outbox().Emit(AuthzInvalidated{...})      // exactly once (idempotency key authz:<ws>:<new_version>)
}
// after commit: outbox -> SSE sys channel (cache-invalidator consumer) -> every API node drops local entry; clients refetch /v1/me/permissions
```
The DB trigger `trg_bump_authz_version` of 01 is the backstop (statement-level); the service flag prevents multiple bumps, and `MarkDirty` is the only place that emits the event.

### 8.3 Key algorithms
**Escalation check** (`assign.CanGrant`):
```go
func CanGrant(ctx, actor, role Role, scope Scope) error {
    if role.SystemKey == "owner" { return need(actor, "member.owner.manage") }
    if role.SystemKey == "admin" { return need(actor, "member.admin.manage") }
    if has(actor, "member.admin.manage") || has(actor, "member.owner.manage") { return nil }
    need(actor, "member.role.assign", scopeResource(scope))
    mine := authz.EffectiveAllowSet(ctx, actor, scope)     // set of atoms (cond-free) allowed at scope, from snapshot
    for _, c := range role.AllowCells(scope) { if !mine.Covers(c) { return ErrEscalation{Atom: c.Permission} } }
    return nil
}
```
**Publish** (`matrix.Publish`):
```go
tx.Run(ws, func(tx) {
  draft := drafts.LockOpen(tx, ws, "roles")                       // SELECT ... FOR UPDATE
  live  := roles.Snapshot(tx, ws)                                  // 01 roles.Snapshot(ws)
  doc   := selectRoles(draft.Document, in.RoleIDs)                 // all or subset
  if draft.BaseVersion != live.Version { if !rebasable(draft, live, doc) { return Conflict } ; draft = rebase(...) }
  val := Validate(tx, doc, live, actor)                            // codes in 7.3
  if !val.OK { return DraftInvalid(val) }
  diff := Diff(live, doc)
  apply(tx, diff)                                                  // insert/update/delete roles + role_permissions (single batch each, COPY for >500 cells)
  guardOwners(tx); guardActorLockout(tx, actor)
  ver := versions.Append(tx, "roles", snapshotAfter(tx), diff, in.Note)
  UPDATE roles SET published_version = ver WHERE id = ANY(changed)
  drafts.AdvanceOrClose(tx, draft, remaining)                      // remaining roles stay in draft with base_version=ver
  impact := Impact(tx, changedRoleIDs)                             // 8.4 SQL
  config.Bump(tx, ws, "roles"); authzinv.MarkDirty(tx, ScopeWorkspace, nil)
  for each changed role: emit(role.published{role_id, version: ver, diff: counts, impacted_user_count})
})
```
**Explain**: `explain.Run(req)` builds `ActorView` for the subject (self or `user_id`, view-as: both), calls `authz.CanTrace` (F3 provides the tracing variant of `Can`, same code path, `Trace` collects each layer outcome and matched cells), maps reason codes, adds `suggestions` (request_access when internal member and `access_requests.enabled` and atom grantable by an eligible role; elevate when subject is the caller and an eligible elevation exists; upgrade_plan for entitlement; change_setting for `setting_disabled`; contact_admin otherwise), renders `copy_text` (markdown block: atom, subject, scope chain, deciding rule, request id).

**View-as middleware**: token claims `{sub: admin_id, act_as: target_user_id|synthetic_role, vas: session_id, scope: "read", jti, exp}`; middleware (a) loads session row (cache 5 s), rejects if ended/expired, (b) rejects non-read methods, (c) sets `app.user_id` = target and `app.view_as_session_id`, (d) builds `Actor{ViewAs: &VA{Admin: adminActor, Target: targetActor}}`; `Can` = `Can(target) && Can(admin)`; `Plan` = AND of both plans (intersection at SQL level, including L1b: `$level_override` forced false unless both qualify).

**Elevation approve**: `elevations.Approve(id, approver)`: lock row; check `status='pending'`, `approver != user`, eligibility (policy), `CanGrant`, duration clamp; insert assignment(source `elevation`, `expires_at`); update row (`approved_by_id`, `approved_at`, `starts_at`, `expires_at`, `assignment_id`, `status='active'`); `MarkDirty(users=[user])`; emit `elevation.granted`; notify.

**Ownership transfer** and **last-owner guard**:
```sql
-- owners.Guard: lock candidate owner rows, count survivors
SELECT wm.user_id FROM workspace_members wm JOIN users u ON u.id = wm.user_id AND u.kind='human' AND u.status='active'
JOIN roles r ON r.id = wm.role_id AND r.workspace_id = wm.workspace_id
WHERE wm.workspace_id = $1 AND wm.status='active' AND (wm.expires_at IS NULL OR wm.expires_at > now())
  AND (r.system_key = 'owner'
       OR EXISTS (SELECT 1 FROM role_assignments ra JOIN roles ro ON ro.id=ra.role_id AND ro.system_key='owner'
                  WHERE ra.workspace_id=wm.workspace_id AND ra.user_id=wm.user_id AND ra.scope_type='workspace'
                    AND ra.revoked_at IS NULL AND (ra.expires_at IS NULL OR ra.expires_at > now())))
FOR UPDATE OF wm;
-- survivors := rows minus the user(s) being changed; if len(survivors)=0 -> ErrLastOwner
```

**Bulk invite**:
```go
func Bulk(ctx, in) (Result, error) {
  rows := normalise(in)                     // trim, lower-case email, apply defaults, resolve role/teams/customer by name (one query each, maps)
  errs := validateAll(rows)                 // pure, per row; DB lookups batched: existing members by email = ANY, pending invites, domain rules
  if in.DryRun || len(valid)==0 { return summarize(errs) }
  tx.Run(func(tx){
     seats.WarnOnly(tx, ...)
     batchID := uuidv7()
     insertInvitations(tx, valid, batchID)   // multi-row INSERT .. ON CONFLICT DO NOTHING on the pending unique; users rows status='invited' for unknown emails
     insertInvitationTeams(tx, ...)
     emit invitation.bulk_created{batch_id,count,member_type}; emit invitation.created per row (outbox bulk insert)
     enqueue email jobs in chunks of 50 (rate-limited sender, 06)
  })
}
```
**Accept** (`provision.RedeemInvitation`): `auth.redeem_invitation(token_hash)` (SECURITY DEFINER) -> row `FOR UPDATE`; statuses; verified email check; `seats.Check`; create/activate user + membership; teams; shares; events; mark accepted. Idempotent (second accept by same user returns membership).

**Merge job** (`merge.Job`): loop `SELECT identity.reassign_user(ws, from, to, 'merge', 1000, cursor)` until `done`; between batches update job payload; on finish `verify_no_user_refs`; then flip membership/user status; `authzinv.MarkDirty`. Preview = `SELECT count(*)` per registry column with `WHERE col = $from` (registry from `identity.user_reference_columns`), bounded by `statement_timeout 5s` per column (reports `approx`).

### 8.4 Hot SQL
Members list (keyset, default `order_by=name`):
```sql
SELECT wm.id, wm.user_id, u.name, u.email, u.avatar_url, wm.member_type, wm.role_id, r.name AS role_name, wm.status,
       wm.customer_id, wm.organization_id, wm.expires_at, wm.last_active_at, wm.version
FROM workspace_members wm
JOIN users u ON u.id = wm.user_id
JOIN roles r ON r.workspace_id = wm.workspace_id AND r.id = wm.role_id
WHERE wm.workspace_id = $1
  AND wm.status = ANY($2)                                  -- default {active,pending,suspended}
  AND ($3::text[] IS NULL OR wm.member_type = ANY($3))
  AND ($4::uuid IS NULL OR wm.role_id = $4)
  AND ($5::uuid IS NULL OR wm.customer_id = $5)
  AND ($6::uuid IS NULL OR wm.organization_id = $6)
  AND ($7::uuid IS NULL OR EXISTS (SELECT 1 FROM team_members tm WHERE tm.team_id=$7 AND tm.user_id=wm.user_id))
  AND ($8::uuid IS NULL OR EXISTS (SELECT 1 FROM group_members gm WHERE gm.group_id=$8 AND gm.user_id=wm.user_id))
  AND ($9::text IS NULL OR u.name ILIKE '%'||$9||'%' OR u.email ILIKE '%'||$9||'%')         -- uses gin trigram on users
  AND ($10::timestamptz IS NULL OR wm.last_active_at IS NULL OR wm.last_active_at < $10)   -- inactive_days
  AND (wm.organization_id IS NULL OR $11::uuid IS NULL OR wm.organization_id = $11)        -- L1c actor org (cross_company only)
  AND (lower(u.name), wm.id) > ($12, $13)                                                   -- keyset (name order)
ORDER BY lower(u.name), wm.id
LIMIT $14 + 1;
```
last-active order keyset (two phases): non-null phase `AND wm.last_active_at IS NOT NULL AND (wm.last_active_at, wm.id) < ($ts,$id) ORDER BY wm.last_active_at DESC, wm.id DESC`, then null phase `AND wm.last_active_at IS NULL AND wm.id < $id ORDER BY wm.id DESC`; cursor carries `phase`. Relies on `(workspace_id,status,member_type,role_id)` and `(workspace_id,last_active_at DESC NULLS LAST,id)`; at 10k members the query is a bounded index scan + sort of <= 10k rows (< 40 ms).

Publish impact (distinct users per role):
```sql
WITH affected(role_id, user_id) AS (
  SELECT wm.role_id, wm.user_id FROM workspace_members wm
   WHERE wm.workspace_id=$1 AND wm.status='active' AND wm.role_id = ANY($2)
  UNION
  SELECT ra.role_id, ra.user_id FROM role_assignments ra
   WHERE ra.workspace_id=$1 AND ra.subject_type='user' AND ra.revoked_at IS NULL
     AND (ra.expires_at IS NULL OR ra.expires_at > now()) AND ra.role_id = ANY($2)
  UNION
  SELECT ra.role_id, gm.user_id FROM role_assignments ra
   JOIN group_members gm ON gm.workspace_id=ra.workspace_id AND gm.group_id=ra.group_id
   WHERE ra.workspace_id=$1 AND ra.subject_type='group' AND ra.revoked_at IS NULL
     AND (ra.expires_at IS NULL OR ra.expires_at > now()) AND ra.role_id = ANY($2)
)
SELECT role_id, count(*) AS users FROM affected GROUP BY role_id;
```
Expiry sweeps (jobs, `FOR UPDATE SKIP LOCKED`, batch 500, loop until empty):
```sql
-- members (guests and contractors)
SELECT id FROM workspace_members WHERE status='active' AND expires_at <= now() ORDER BY expires_at LIMIT 500 FOR UPDATE SKIP LOCKED;
-- assignments
SELECT id FROM role_assignments WHERE revoked_at IS NULL AND expires_at <= now() ORDER BY expires_at LIMIT 500 FOR UPDATE SKIP LOCKED;
-- elevations
SELECT id FROM elevations WHERE status='active' AND expires_at <= now() LIMIT 200 FOR UPDATE SKIP LOCKED;
-- warnings 7 days / 1 day ahead (guest_expiring): dedupe with outbox idempotency key member.guest_expiring:<member_id>:<days>
SELECT id, user_id FROM workspace_members WHERE status='active' AND expires_at BETWEEN now() AND now() + interval '7 days' AND NOT notified_7d ...
```
(`notified_*` is tracked by outbox idempotency keys, no new column.) Access review inactive users:
```sql
SELECT wm.user_id, wm.role_id, wm.last_active_at FROM workspace_members wm
WHERE wm.workspace_id=$1 AND wm.status='active' AND wm.member_type='internal'
  AND COALESCE(wm.last_active_at, wm.joined_at) < now() - make_interval(days => $2);
```
Access request routing (owners of the resource's team, falling back to ancestors then admins):
```sql
SELECT tm.user_id FROM team_members tm JOIN team_closure tc ON tc.workspace_id=tm.workspace_id AND tc.ancestor_id=tm.team_id
WHERE tm.workspace_id=$1 AND tc.descendant_id=$2 AND tm.team_role='owner' AND tm.user_id <> $3;
```
Seat query: `identity.seat_units(ws)` (01 §4.1.1).

### 8.5 Transactions and outbox
Every service method is one `tx.Run` with: `app.set_context` first; business checks; writes; `authzinv.MarkDirty` when applicable; outbox emits; audit rows (same tx). Emails and notifications are outbox-driven (never inside the tx). External calls (none) happen after commit. Bulk operations chunk transactions at 500 rows except where atomicity matters (publish, ownership transfer).

### 8.6 Jobs and schedulers (registered with 06 `jobs.Register`)
| Kind | Schedule | Notes |
|---|---|---|
| `identity.expire_members` | hourly | RULE-11, also 7-day and 1-day warnings daily at 08:00 workspace tz |
| `identity.expire_assignments` | every 5 min | revoke + `role_assignment.expired` |
| `identity.expire_elevations` | every minute | RULE-56 |
| `identity.expire_invitations` | hourly | `invitation.expired` |
| `identity.expire_access_requests` | hourly | 14 d |
| `identity.expire_shares` | every 15 min | event only; predicates already enforce |
| `identity.sweep_scopes` | nightly + on `*.deleted` events | orphan overrides/assignments |
| `identity.access_review_run` | daily check per workspace cadence | generate review |
| `identity.merge_members` | on demand (queue `jobs-bulk`) | resumable |

### 8.7 Security notes
Invitation token compare is constant-time on hashes; `GET /v1/invite/{token}` rate-limited per IP; invitation emails use workspace branding but never include the list of other members; CSV injection: exports prefix cells starting with `= + - @` with `'`; role JSON import is size-limited (2 MB) and validated against the atom catalogue (no code); explain output for external users is stripped; all identifiers in `fields[]` paths are server-generated.

---

## 9. UI design

Feature folders: `src/features/admin-access/` (staff admin pages), `src/features/customer-people/` (Customer admin in customer layout and Customer detail > Contacts reuse), `src/features/issue-share/` (share dialog), `src/features/access-tools/` (403 request-access panel, explainer drawer, view-as banner, elevation menu). Pages live in the `<draqen-app>` shell (F4), lazily loaded, prefetched on hover of the Admin nav and the command menu.

### 9.1 Page map and components
| Route | Page component | Main children (props) |
|---|---|---|
| `/admin/access/members` | `MembersPage` | `MembersToolbar({filters,onChange,seatUsage})`, `MembersTable({query,onOpen})` (virtualised, fixed 44 px rows), `MemberRow({member,selected})`, `MemberPanel({userId})` (right side panel: profile, role select, teams, groups, assignments with expiry, shares count, sessions link, activity, actions), `ChangeRoleMenu`, `AssignmentDialog({subject})`, `SuspendDialog`, `RemoveDialog({member})` (reassign picker), `MergeDialog({from})` (preview counts), `OwnershipTransferDialog`, `SeatMeter({usage})` |
| `/admin/access/invitations` | `InvitationsPage` | `InviteDialog({defaultType})` (emails chips, type, role, teams, expiry for guests, message), `BulkInviteDialog` (drop CSV, preview table with row errors, template download, "fix and re-upload"), `InvitationsTable` (resend/revoke bulk select), `InvitationRow` |
| `/admin/access/groups` | `GroupsPage` | `GroupList`, `GroupDetail({groupId})` (members virtual list, role assignments), `GroupDialog`, `AddMembersPicker` (people picker with type filter) |
| `/admin/access/roles` | `RoleMatrixPage` | see 9.2 |
| `/admin/access/customers` | `CustomerPeoplePage` (staff) | customers list is 05; this page = customer admins per organisation + domain note links; reuses `CustomerMembersTable` |
| `/admin/access/organizations` | `OrganizationsPage` (cross-company only; nav hidden otherwise) | `OrgList`, `OrgDetail` (members, teams, customers), `AssignDialog` |
| `/admin/access/tools` (tabs) | `AccessToolsPage` | `ViewAsTab`, `ExplainerTab`, `RequestsTab` (queue), `ElevationsTab`, `ReviewsTab` |
| `/admin/access/reviews/:id` | `AccessReviewPage` | `ReviewSummary`, `ReviewItemsTable({kind})`, `DecisionBar`, `SignOffDialog` |
| customer layout `/people` | `CustomerPeopleRoute` | `CustomerMembersTable` (own org), `InviteCustomerDialog`, `PendingApprovals` |
| issue detail Share button | `ShareDialog({issueId})` | `GranteePicker`, `ShareRow({share})` (level select, expiry, revoke), `InviteByEmailRow`, `RestrictionWarnings` |
| global | `ViewAsBanner` (shell slot), `RequestAccessPanel` (in 403 pages), `ExplainDrawer`, `ElevateMenuItem` | |

Standard states for every list/page: **loading** (skeleton only on first-ever load, else stale data shown), **empty** (illustration + primary action), **error** (retry, request id copy), **forbidden** (role-appropriate: internal -> `RequestAccessPanel` when `access_requests.enabled`; external -> "Contact your administrator"), **offline** (read from IndexedDB cache for directory/roles, write buttons disabled with tooltip; matrix editor keeps local draft and syncs on reconnect), **entitlement** (upgrade CTA with `feature` key from the problem body).

### 9.2 Permission matrix editor (`RoleMatrixPage`)
- Layout: sticky header row of selected roles (default: all internal roles; type switch tabs Internal / Customer / Guest; "Compare" mode selects 2-4 roles side by side with differences highlighted), sticky first column with permission names, 17 group sections (catalogue section 5) collapsible, expandable to atoms (about 420 rows total).
- Virtualisation: rows windowed (36 px each, overscan 8), group headers sticky; columns not virtualised up to 14 roles (measured once). 60 fps scroll target with 5,000 visible cells possible: cells are pure components `PermCell` memoised by `(roleId, atom, scopeKey, version)`; selection state in a ref + CSS var, not React state.
- `PermCell({state: 'allow'|'deny'|'inherit', effectiveSource?, condition?, lock?: 'protected'|'ceiling'|'entitlement'|'owner_readonly', onSet})`: shows icon+text (not color only), a condition badge (`own`, `same org`, `status in…`), a faint inherited marker when the effective state comes from the base role. Click/Space cycles Inherit -> Allow -> Deny -> Inherit; `A`, `D`, `I` set state directly; `Enter` opens `CellPopover` (condition editor limited to the atom's allowed conditions, note, "Add scoped override for this atom…"). Locked cells: tooltip with reason key (`ceiling`: "Customer roles cannot hold internal-only permissions").
- Group-level cell: shows aggregate (all/some/none) and a bulk toggle (applies to all unlocked atoms in the group for that role; one undo step).
- Toolbar: role multi-select, search (atoms and groups, local, `/` focuses), "Show only differences" (compare mode), scope filter (workspace/overrides by type), `DraftBar` (dirty count, "Saved" indicator, Discard, Review changes), overflow: Version history, Import JSON, Export selected.
- `ScopedOverridePanel({roleId, atomId?})`: right panel: scope type select (team, project, issue type, customer, label), target picker (async, uses sync-store lists for teams/projects/types/labels, server search for customers), atom multi-select limited to atoms whose `scopes` include the type, per-atom state Allow/Deny + condition, list of existing overrides of the role grouped by scope with filter chips and "Remove". Field-scoped examples are built by picking atom `field.<key>.edit` with issue-type scope; the panel offers a "Field and type" wizard shortcut. Transition rows are shown read-only with a link "Edit in workflow".
- Draft handling: local-first. Edits mutate an in-memory `RolesDraftDoc` (Immer) immediately; autosave `PUT /v1/roles/draft` debounced 800 ms with `expected_version`; unsaved doc also persisted to IndexedDB (`drafts` store, key `roles`) so a reload or offline session restores it; on 409 show `DraftConflictBar` (Reload theirs / Keep mine and merge: three-way per role by id using `base_version` snapshot). Entitlement without `custom_roles`: grid read-only, `DraftBar` replaced by upgrade banner.
- `PublishDialog` (opened by "Review changes", `Mod+Enter` inside): tabs Summary (per role: atoms added/removed, denies changed, overrides changed, **users affected** from `/draft/diff`), Changes (virtual list of cell diffs with before/after), Validation (errors block the Publish button, warnings listed; each error links to its cell), note field, role subset checkboxes (partial publish), `Publish` button (focus-trapped; on success toast "Published v12 (234 users affected)" with Undo = restore previous version into draft; the actual revert is a second publish). Publishing is optimistic only for the draft bar (clears); the live matrix updates when the response arrives.
- `VersionHistoryDrawer`: list (version, who, when, totals), view diff vs live, "Restore into draft".
- Keyboard: grid navigation `role="grid"` with roving tabindex (arrows, Home/End, Ctrl+Home), `A/D/I/Space/Enter/Esc`, `Mod+F` focus search (does not steal host shortcuts: handlers live in the module keymap), `Mod+Enter` publish dialog, `Mod+Z` undo last cell change (local undo stack of 100 ops). No new global shortcuts; commands in the command menu: "Admin: Members", "Admin: Invite people", "Admin: Permissions", "Admin: Access tools", "Elevate access…", "Request access…" (entries registered in `shortcuts.json` without key bindings so docs, help dialog and menu share one source, `08-keyboard-shortcuts.md`).

### 9.3 Members page behaviour
- Data: **server-driven** (RTK Query, keyset `first=100`, windowed list; prefetch next page when 70% scrolled). Local directory (`people` entity from bootstrap) powers pickers and the instant search over already-synced people; the Members page search is server-side (`q`) merged with the local hits for instant feedback (local results shown immediately, replaced when the server answers).
- Filters (URL state): type, status (incl. `invited` tab merges invitations), role, team, group, customer, organisation, last active (inactive N days), expiring within N days. Saved as URL so it can be pinned as a favourite.
- Mutations (optimistic, rollback on failure with actionable toast): change role (cell updates at once; server errors `last_owner`, `escalation_forbidden`, `seat_limit_reached` roll back and show the specific message), suspend/unsuspend (toast Undo 10 s), assignment add/revoke (Undo), group add. Remove, merge, ownership transfer, role delete are confirm dialogs (typed confirmation for transfer/merge).
- `SeatMeter` in the header: "42 / 50 seats" with by-type tooltip; at limit the invite button shows "Upgrade plan" (admins with `billing.manage`) or "Ask an owner".
- Placeholder tab: rows show "Placeholder (not a seat)", source, external id, "Merge into…" action and "Send invitation".
- Bulk select (shift-click, `Mod+A` in list): bulk role change, suspend, add to group (capped 200, chunked sequential requests with a single progress toast).

### 9.4 Invitations
`InviteDialog`: chips input accepts paste of many emails (split on comma/space/newline); type select (Internal/Customer/Guest, only allowed ones per atoms and entitlements); role select filtered by type; teams multi-select (internal); customer picker (customer type); expiry date for guests (default +30 d, max from policy; quick chips 7/30/90 d); message. Footer shows "You will use N of M seats when they accept". `BulkInviteDialog`: CSV parsed in a Web Worker (`csv.worker.ts`), template download, preview virtual table (500 rows max) with inline error badges, "Fix errors" toggle filters invalid rows, defaults row (role, type, teams, guest days) applied to blank cells, `Validate` -> dry run (server authority), `Send N invitations` -> real run; result screen with created/skipped/error counts and a CSV download of failed rows.

### 9.5 Customer admin side (`customer-people`)
Customer layout nav "People" shown when the actor holds `customer.org.member.manage`; read-only list when only `customer.org.read`. Table: name, email, role (User/Admin), status (active/invited/pending/suspended), last active. Actions: invite (up to 20 emails at once, role User or Admin per policy), change role, remove, resend/revoke, approve/deny pending domain joins. All server-driven (small lists, server fallback only; no IndexedDB). Staff view reuses the same components inside Customer detail > Contacts with staff permissions (and extra columns: realm, seat). Copy avoids internal terms ("workspace" -> terminology override `customer_portal_name`).

### 9.6 Access tools
- `RequestAccessPanel({denied: {atom, resource}})`: mounted by the router on 403 for internal members (props from `extensions.why`): shows what is missing in plain words, "Why?" opens `ExplainDrawer`, form (role suggested from `suggestions`, reason required 1..1000), submit -> `POST /v1/access-requests`; after submit shows pending state and links to "My requests". External members see "contact your administrator" and no form.
- `ExplainDrawer`: opened from 403 pages, Members panel ("Why can't they…?" uses `user_id`), command menu "Why can't I…" (prompts atom). Renders ordered layers (pass/deny/skip with plain-language sentences from `detail_key` + params), matched cells with links to the role/override in the matrix (deep link sets scroll + highlight), suggestions as actions, `Copy for support` (markdown). Admins get a "Test against draft" toggle.
- `ViewAsTab`: pick user (people picker), role (and customer for customer roles) or customer-mode; reason optional; start -> new top-level `ViewAsBanner` (fixed bar, non-dismissable: "Viewing as Alex (read-only) · expires in 54 min · Exit", `Esc` focuses Exit). Implementation: the app swaps its fetch auth provider to the view-as token, switches the sync store to an **in-memory namespace** (no IndexedDB writes, no offline queue), disables all mutation UI (via `ViewAsContext` consumed by buttons through the shared `useCan` hook returning false) and tags requests; exit restores the admin token and namespace, flushes `blocked_write_count`. Past sessions table with filter by target.
- `RequestsTab`: queue (pending first) with requester, resource, reason, age; row actions Approve (opens `ApproveDialog`: role select (limited by escalation rule via `GET`-time filtering: roles the approver may grant; others disabled with tooltip), scope readout, expiry presets 1 d/7 d/30 d/none), Deny with note. Same queue appears in Inbox (type `access_request`) with inline actions.
- `ElevationsTab` and profile menu `ElevateMenuItem` (visible only when `elevation.use` and eligible): request dialog (role, scope, duration chips up to policy max, reason); approvers see pending requests with Approve/Deny; active elevations table with countdown and Revoke; the user sees an "Elevated until 14:20" chip in the shell header.
- `ReviewsTab`/`AccessReviewPage`: list of reviews, "Run now", schedule form (cadence, inactive days, reviewer roles); review page tabs per item kind (counts as badges), rows with Keep/Revoke/Flag segmented control (keyboard `K`,`R`,`F` on focused row), note, progress bar of decided items, `Export CSV`, `Sign off` (enabled when no undecided flagged items). Signed reviews render read-only with a seal line (who/when).

### 9.7 Sync-store entities, indexes, mutations
| Entity | Source | Local indexes | Notes |
|---|---|---|---|
| `me_permissions` | bootstrap + SSE `authz.invalidated` refetch | none (single record) | `useCan(atom, resource?)` evaluates against `workspace_atoms`/`grants`/`closed_fields` locally for UI gating; server remains authoritative; on mismatch (403) triggers refetch |
| `roles` (metadata) | bootstrap, delta | by `member_type`, by `system_key` | pickers; not cells |
| `groups` | bootstrap (internal visibility) | by `member_type` | |
| `people` | bootstrap + delta | by name prefix (trie), by email prefix (internal viewers only), by `member_type`, by `customer_id` | feeds mention/assignee/people pickers; L1c applied server-side |
| `seat_usage` | RTK Query, 60 s stale | none | |
Admin tables (`members`, `invitations`, `assignments`, `access_requests`, `elevations`, `reviews`) are RTK Query only (ADR-012 item 6). Mutations: optimistic patches to the RTK cache entries and, for `people`/`roles`/`groups`, to the entity slices; every mutation sends `Idempotency-Key` (uuid per user action) and `expected_version` when the row carries `version`; failure -> rollback + toast; `409 conflict` -> refresh row and ask to retry. `access_revoked` tombstones purge local copies of issues/projects the actor can no longer see; the router redirects open views of those to the 404 state.

### 9.8 Smoothness (ADR-012), responsive, Shadow DOM, a11y
- No spinners for locally available data; skeletons only first load; popovers/panels animate 120-180 ms transform/opacity; `prefers-reduced-motion` disables animation; matrix scroll has no animation; long tasks < 50 ms (publish diff computed in a worker for drafts > 200 changes; CSV parse in worker).
- Prefetch on hover: members page chunks and first page; roles page prefetches `/v1/permissions` (ETag cached in IndexedDB) and `/v1/roles?include=cells`.
- Responsive: members and invitations tables collapse to cards below 720 px; matrix is desktop-first (min 1024 px); below that it shows a read-only "compare two roles" list view and an "Open on a larger screen to edit" note; share dialog and request-access panel are fully usable on mobile (bottom sheet).
- Shadow DOM: styles scoped via adoptable stylesheets; dialogs/popovers rendered into the module's portal root inside the shadow tree (not `document.body`) so host CSS cannot leak; focus trap and `aria-modal` work inside shadow root (use the F4 `Dialog`); keyboard handlers attach to the module root, never `window`; IndexedDB name `draqen:<workspace>:<user>` (view-as uses in-memory only); no host storage keys.
- A11y: matrix is an ARIA grid (`aria-rowcount`, `aria-colcount`, `aria-label` per cell "Developer, Create issues, Allow, inherited from Viewer"); states conveyed by text/icon and not color; focus never lost on re-render (stable row keys, focus restoration after publish); all dialogs return focus to the invoker; toasts `role="status"`, errors `role="alert"`; WCAG 2.2 AA contrast; touch targets >= 44 px on mobile; tables use `role="table"` with sortable `aria-sort` headers.

### 9.9 i18n keys (all under `identity.` namespace; strings never in code; role names/descriptions localisable via `name_i18n`)
`admin.access.nav.{members,invitations,groups,roles,customers,organizations,tools}`; `members.{title,search_placeholder,filters.*,col.*,status.*,type.*,empty,seat_meter,seat_limit,placeholder_chip,not_a_seat}`; `members.actions.{change_role,suspend,unsuspend,remove,merge,transfer,approve,deny,assign,revoke}`; `members.confirm.{remove,merge,transfer,suspend}.{title,body,typed}`; `invites.{title,dialog.*,bulk.*,csv.errors.*,expiry.chips.*,resend,revoke,status.*,seat_warning,share_by_email}`; `groups.{title,empty,add_members,source_readonly}`; `roles.{title,matrix.*,state.{allow,deny,inherit},condition.{own_only,same_customer,status_category_in},lock.{protected,ceiling,entitlement,owner_readonly},override.*,draft.{saved,saving,conflict,discard},publish.*,history.*,import.*,export.*,upsell}`; `roles.validation.<code>` for every code of 7.3; `shares.{title,level.{view,comment,edit},expiry,invite_by_email,warning.{hide_label,security_level,visibility_internal}}`; `access.{request.*,explain.*,viewas.*,elevation.*,review.*}`; `explain.layer.<layer>.{pass,deny,skip}`, `explain.reason.<reason>`; `customer_people.*`; `orgs.*`; `err.{last_owner,seat_limit_reached,member_type_ceiling,protected_atom,role_in_use,draft_conflict,draft_invalid,guest_expiry_required,guest_expiry_too_long,policy_disabled,reauth_required,self_approval_forbidden,escalation_forbidden,elevation_not_eligible,view_as_read_only,merge_precondition_failed,invitation_invalid,member_exists,cross_company_disabled,member_type_immutable,invite_resend_limit,group_source_readonly,managed_by_scim,share_internal_member,role_last_of_type,last_customer_admin}`. Pseudo-locale test must show no clipped text in the matrix header (role names truncate with tooltip) and CSV template headers are **not** translated (machine contract).

### 9.10 Organisation sharing (cross-company mode, Enterprise)
Route `/admin/organizations/sharing` (tab of `OrganizationsPage`; hidden unless `workspaces.mode='cross_company'`, feature enabled and `org.grant.manage`/`organization.read`). Segmented control **Shared by us / Shared with us**. Table columns: scope (type icon + label), company, level chip (View / Comment), expires (relative + absolute, warning chip under 7 days), granted by, actions (edit, revoke). Filters: company, scope type, state (active/expired), search. Empty state explains the model in two sentences and offers "Share with a company".
- **Grant dialog** (`GrantDialog`): scope type radio (Issue / Team / Project) -> scope picker limited to scopes owned by the actor's organisation; company picker (all organisations except own; for Owner/Admin without organisation a "Grantor" picker first); level radio View / Comment with one-line effect text; expiry date (default +90 days, max per setting, quick chips 30/90/365); optional note. Below the form a live **exposure preview** ("Company B will see 128 issues; 3 restricted issues stay hidden") from the preview endpoint; team and project scopes need a confirm checkbox. Primary button "Share"; Esc closes; focus returns to the trigger.
- **Revoke dialog**: states what the company loses at once; reversible only by granting again. Toast "Sharing ended" with Undo for 10 s (re-creates the grant with the same values).
- **Audit**: row menu "View audit" opens the audit log filtered to the grant; the grantee sees incoming rows with a read-only drawer.
- States: loading skeleton, forbidden (`403` explain link), feature-disabled page with upgrade hint (`entitlement_required`), offline (read cache, writes disabled). Components: `OrgSharingTab`, `GrantsTable`, `GrantDialog`, `GrantPreview`, `RevokeDialog`, `IncomingGrantDrawer`, `ShareWithCompanyMenu`, `SharedByBadge`. i18n keys `identity.orggrants.*`. Mobile: table becomes cards.

---

## 10. Work units

Sizes: S <= 0.5 day, M ~ 1-2 days, L ~ 3-4 days (one focused session). "Parallel with" lists units that may run concurrently given only interfaces (mocks) are needed.

| ID | Title | Side | Slice | Files to create (exact paths) | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F02-01 | OpenAPI contract + mock handlers | api | | `draqen-api/contract/identity.yaml`, `draqen-api/internal/identity/http/routes.go`, `draqen-api/testdata/identity/mocks/*.json` | F2 | spec section 4.3 lints (spectral) and generates Go stubs + JS SDK; every op has `x-draqen` and error refs; mock server serves fixtures | M | all |
| F02-02 | Migrations: invitation_shares, access_review_items, requested columns/indexes | api | | `db/migrations/identity/0019_invitation_shares.sql`, `0020_access_review_items.sql`, `0021_view_as_target_customer.sql`, `0022_groups_organization.sql`, `0023_member_directory_indexes.sql`, `0024_security_policy_keys.sql`, `schemas/security_policy_identity.v1.json` (fragment referenced by the base schema owned by F01-U17) | 01 migrations | apply/rollback clean; RLS + FORCE on new tables; cross-tenant test fails closed; schema validates new keys | S | 01 |
| F02-03 | `authzcache` snapshot loader + versioned cache | api | | `internal/identity/authzcache/{snapshot,loader,actorview,version,cache,whatif}.go` + tests | F3 (Can iface), 01 tables | build < 40 ms p95 for seeded 12 roles x 420 atoms + 300 overrides; version mismatch reloads; singleflight; raced bump retried; `WithDraft` works | L | 04, 07 |
| F02-04 | `authzinv` coalesced bump + `authz.invalidated` + SSE sys hookup | api | | `internal/identity/authzinv/{dirty,commit_hook,sse}.go` | F3 outbox, F02-03 | N mutations in one tx -> 1 bump, 1 event; cross-node cache drop < 1 s in compose test | M | 03, 05 |
| F02-05 | Seats: `seats.Check`, usage, `GET /v1/seats` | api | | `internal/identity/seats/{check,usage}.go`, `http/seats_get.go` | 01 `seat_units`, F3 entitlements | weights policies tested; limit returns `seat_limit_reached` + event; usage p95 < 20 ms at 10k members | S | all |
| F02-06 | Owners guard + ownership transfer + member lifecycle services (suspend/unsuspend/remove/update/approve/deny) | api | | `internal/identity/owners/{guard,transfer}.go`, `internal/identity/members/{service,update,lifecycle,approve,remove,repo,dto}.go`, `internal/identity/http/ownership_transfer.go` | F02-04, F02-05 | RULE-3..10 tests; concurrent last-owner race test; cascade revocations in same tx | L | 07, 10 |
| F02-35 | Member lifecycle HTTP handlers (get, update, suspend, unsuspend, remove, approve, deny) | api | | `internal/identity/http/members_{get,update,suspend,unsuspend,remove,approve,deny}.go` | F02-06 | handlers map RULE-3..10 errors to problem+json; permission atoms and ETag/`expected_version` per contract; handler tests with fake services | M | 07, 10 |
| F02-07 | Members list + directory search | api | | `internal/identity/members/list.go`, `directory/search.go`, `http/members_list.go` | F02-03 | keyset correct across both order modes; p95 < 150 ms at 10k members with all filters; L1c applied in cross-company test | M | 06, 08 |
| F02-08 | Invitations: create, resend, revoke, preview, accept (+ provision.RedeemInvitation) | api | | `internal/identity/invites/{service,create,token,accept,preview,repo,mail}.go`, `provision/redeem.go`, `http/invitations_{list,create,resend,revoke}.go`, `http/invite_{preview,accept}.go` | F02-05, F02-04 | RULE-35..39,41; token never logged; same error for unknown/revoked; seat check on accept; email via outbox | L | 06, 09 |
| F02-09 | Bulk CSV invite (validate + create) | api | | `internal/identity/invites/{bulk,validate_row}.go`, `http/invitations_bulk.go` | F02-08 | dry run returns all row errors; 500 rows < 3 s; partial create with batch id; rate class enforced | M | 08 (after skeleton) |
| F02-10 | Groups CRUD + members | api | | `internal/identity/groups/{service,repo}.go`, `http/groups_{list,create,get,update,archive,members}.go` | F02-04 | RULE-16; archive revokes assignments; scim read-only | M | 06-09 |
| F02-11 | Roles catalogue + role CRUD + delete/reassign + metadata | api | | `internal/identity/roles/{catalogue,service,repo,meta,delete}.go`, `http/{permissions_catalogue,roles_list,roles_get,roles_create,roles_meta,roles_delete,roles_clone}.go` | F02-03 | catalogue ETag; RULE-17,18,19,20; clone creates in draft | M | 12 |
| F02-12 | Matrix draft/validate/diff/impact/publish/versions/restore/import-export/reset services | api | | `internal/identity/matrix/{doc,validate,diff,impact,apply,publish,versions,importexport,blueprint}.go` | F02-03, F02-04, F02-11, 03 drafts | RULE-21..34; single `authz_version` bump per publish; partial publish; rebase; publish 500-cell diff < 2 s; no-lockout test | L | 11 |
| F02-36 | Matrix HTTP handlers (draft, validate, diff, publish, versions, restore, import, export, reset) | api | | `internal/identity/http/roles_{draft_get,draft_put,draft_discard,draft_validate,draft_diff,publish,versions,restore,import,export,reset}.go` | F02-12 | handlers return `authz_version` and diff summaries per contract; 409 on stale draft; permission atoms enforced; handler tests with fake matrix service | M | 11 |
| F02-13 | Role assignments + escalation check | api | | `internal/identity/assign/{service,escalation,repo}.go`, `http/assignments_{list,create,update,revoke}.go` | F02-03, F02-06 | RULE-14,15; idempotent create; owner scope rules; Dev lead cannot grant above own set | M | 12 |
| F02-14 | Issue shares + share-by-email | api | | `internal/identity/shares/{service,repo,grantees,invite_attach}.go`, `http/shares_{list,create,update,revoke,grantees}.go` | F02-08, 02 `issues.port.GetHeader` | RULE-42..48; predicates in 01 §4.4 pass with created shares; hide-label and L1b warnings | M | 15 |
| F02-15 | Customer people (admin side) | api | | `internal/identity/customerpeople/{service,policy}.go`, `http/customer_members.go` | F02-08, F02-06, 05 customers | RULE-49..52; customer admin cannot touch other org; last-admin protection; `SetMemberCustomer` sync | M | 14 |
| F02-16 | Explain + `GET /v1/me/permissions` | api | | `internal/identity/explain/{explain,trace,suggestions,render}.go`, `http/{explain,me_permissions}.go` | F02-03, F3 `CanTrace` | RULE-54; explain result == `Can` for 2,000 randomised cases; external stripped; ETag 304 | L | 17 |
| F02-37 | Field access matrix | api | | `internal/identity/authz/fieldmatrix.go`, `internal/identity/authz/fieldmatrix_test.go` | F00-U10, F02-03 | `authz.FieldMatrix(ctx, actor reqctx.Actor, scope Scope, keys []string) (map[string]FieldAccess, error)` with `FieldAccess{View, Edit bool}` (one indexed query per request, open-by-default families and closure per `permissions.md` 1.6) and `authz.EvaluateForRole(ctx, roleID uuid.UUID, scope Scope, keys []string) (map[string]FieldAccess, error)` for the matrix preview. Test: golden matrix of 3 roles x 20 field keys equals the per-key `Can()` result | M | F06-10 |
| F02-17 | View-as service, token, middleware | api | | `internal/identity/viewas/{service,token,middleware}.go`, `http/viewas.go` | F02-16, F03 token signer | RULE-53; intersection property test (view-as never reveals what admin cannot see); writes blocked and counted; ttl | L | 16, 18 |
| F02-18 | Access requests + elevations | api | | `internal/identity/requests/{service,routing,repo}.go`, `elevations/{service,policy,repo}.go`, `http/{access_requests,elevations}.go` | F02-13, F02-04 | RULE-55,56; self-approval refused; lapses; assignment lifecycle; notifications emitted | L | 17, 19 |
| F02-19 | Access reviews (generate, items, decide, sign-off, CSV) (after first release, batch 27) | api | after | `internal/identity/reviews/{generate,items,csv,decide,signoff}.go`, `http/{access_reviews,review_items}.go`, `jobs/access_review_run.go` | F02-13, F02-18 | RULE-57,58; 10k members generate < 60 s; CSV injection-safe; signed review immutable | L | 18 |
| F02-20 | Jobs: expiry/sweep + provision (claim, domain join, placeholder, stub) | api | | `internal/identity/jobs/{expire_members,expire_assignments,expire_elevations,expire_invitations,expire_requests,expire_shares,sweep_scopes}.go`, `provision/{claim,domain_join,placeholder,stub}.go` | F02-06, F02-08 | RULE-11,59,63; time-travel tests; SKIP LOCKED multi-worker safety | L | 19 |
| F02-21 | Merge job + preview | api | | `internal/identity/merge/{registry,preview,job}.go`, `jobs/merge_members.go`, `http/members_{merge,merge_preview}.go` | F02-06, 01 `reassign_user` | RULE-60; resumable after kill -9; verify step; attribution untouched | M | 20 |
| F02-22 | Organisations (cross-company) (after first release, batch 27) | api | after | `internal/identity/orgs/{service,repo}.go`, `http/{orgs,orgs_assign}.go` | F02-06 | RULE-61; disabled in single mode; conflicting-team check | M | 21 |
| F02-23 | Seed, fixtures and UI mocks | infra | | `draqen-api/testdata/identity/{workspace_software.json,workspace_support.json,members_10k.sql,roles_overrides.json}`, `draqen-ui/mocks/identity/*.ts`, `cmd/dq/seed_identity.go` | F02-01 | seeds 12 roles, 10k members, 300 overrides in < 30 s; mocks cover every state (empty, error, forbidden, entitlement) | M | all |
| F02-24 | UI: Members page + panel + dialogs | ui | | `src/features/admin-access/members/{MembersPage,MembersToolbar,MembersTable,MemberRow,MemberPanel,ChangeRoleMenu,AssignmentDialog,SuspendDialog,RemoveDialog,MergeDialog,OwnershipTransferDialog,SeatMeter}.tsx`, `src/features/admin-access/api/members.ts` | F02-01, F02-23, F4 | RULE-1..12 UI behaviour; optimistic role change with rollback; 10k rows scroll 60 fps; a11y audit pass | L | 25-27 |
| F02-25 | UI: Invitations + bulk CSV | ui | | `src/features/admin-access/invitations/{InvitationsPage,InviteDialog,BulkInviteDialog,InvitationsTable}.tsx`, `src/features/admin-access/invitations/csv.worker.ts` | F02-01, F02-23 | paste 50 emails; CSV 500 rows preview < 300 ms (worker); error download; guest expiry chips | M | 24, 26 |
| F02-26 | UI: Groups + Organisations pages | ui | | `src/features/admin-access/groups/{GroupsPage,GroupList,GroupDetail,GroupDialog,AddMembersPicker}.tsx`, `src/features/admin-access/orgs/{OrganizationsPage,OrgDetail,AssignDialog}.tsx` | F02-01, F02-23 | CRUD flows with mocks; org nav hidden outside cross-company | M | 24, 25 |
| F02-27 | UI: Permission matrix grid + draft state | ui | | `src/features/admin-access/roles/{RoleMatrixPage,MatrixToolbar,MatrixGrid,PermCell,CellPopover,GroupRow,CompareMode}.tsx`, `roles/state/{draftSlice,undoStack,localDraft}.ts`, `roles/lib/{effective,conditions}.ts` | F02-01, F02-23 | RULE-13,21,22 UI; ARIA grid keyboard map; 420 rows x 12 cols scroll 60 fps (trace in CI); autosave + IndexedDB restore; undo | L | 24-26 |
| F02-28 | UI: Scoped overrides panel + publish/diff/history/import-export | ui | | `src/features/admin-access/roles/{ScopedOverridePanel,OverrideList,PublishDialog,DiffList,ValidationList,VersionHistoryDrawer,RoleHeaderMenu,RoleImportDialog,DraftConflictBar}.tsx` | F02-27 | publish dialog shows users affected; validation errors deep-link to cells; partial publish; conflict three-way merge | L | 29 |
| F02-29 | UI: Access tools (explainer, request access, view-as, elevation, reviews) | ui | | `src/features/access-tools/{RequestAccessPanel,ExplainDrawer,ViewAsBanner,ViewAsContext,ElevateMenuItem}.tsx`, `src/features/admin-access/tools/{AccessToolsPage,ViewAsTab,ExplainerTab,RequestsTab,ElevationsTab,ReviewsTab,AccessReviewPage,ReviewItemsTable,SignOffDialog}.tsx` | F02-01, F02-23 | RULE-53..57 UI; view-as swaps to memory store and disables writes; banner not dismissable; review decisions with K/R/F keys | L | 28 |
| F02-30 | UI: Customer people + share dialog + me_permissions store | ui | | `src/features/customer-people/{CustomerPeopleRoute,CustomerMembersTable,InviteCustomerDialog,PendingApprovals}.tsx`, `src/features/issue-share/{ShareDialog,GranteePicker,ShareRow,InviteByEmailRow,RestrictionWarnings}.tsx`, `src/sync/entities/{mePermissions,roles,groups,people}.ts`, `src/lib/useCan.ts` | F02-01, F02-23, F26 | RULE-44..52 UI; `useCan` unit-tested against fixtures from the server; people index search < 10 ms for 10k | L | 28, 29 |
| F02-31 | Contract tests (OpenAPI conformance) | api | | `internal/identity/contract_test/{members,invitations,roles,assignments,shares,accesstools}_test.go` | F02-06..22 | every operation validated against `contract/identity.yaml` incl. error bodies; CI gate | M | 32 |
| F02-32 | Security + performance test suites | api | | `internal/identity/sec_test/{tenant_isolation,idor,escalation,viewas_intersection,token_enum,csv_injection}_test.go`, `perf/identity_k6.js` | F02-06..22, F02-23 | scenarios of section 11 pass; k6 budgets met | L | 31 |
| F02-33 | E2E (Playwright, Floci stack) | ui | | `e2e/identity/{invite_accept,bulk_invite,matrix_publish,override_scope,view_as,access_request,elevation,review_signoff,customer_admin,share_guest,ownership_transfer,merge_placeholder}.spec.ts` | F02-24..30, F02-06..22 | all specs green; traces within INP/long-task budget | L | - |
| F02-34 | Docs and runbooks | docs | | `docs/runbooks/identity-lockout.md`, `docs/admin/access-guide.md`, `docs/api/identity-changes.md` | all | lockout recovery (instance-admin path) documented and rehearsed; API examples compile | S | 33 |
| F02-38 | Sync providers for member, group, role (lite) | api | | `internal/identity/syncprov/{member,group,role}.go` | F02-07, F02-10, F02-11, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Member, Group and Role-lite with `authz.SQL` projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F17-U14 |
| F02-39 | Org grants contract, mocks, migration request (after first release, batch 27) | docs | after | `draqen-api/contract/org_grants.yaml`, `draqen-api/testdata/identity/org_grants/mocks.json`, `draqen-ui/mocks/org-grants/orgGrants.ts` | F02-01 | section 4.4 lints (spectral), Go stubs + TS types generate; mock bodies validate; table `organization_grants(grantor_org_id, grantee_org_id, scope_type, scope_id, level, expires_at, granted_by_id)` confirmed present in data-model/01 | S | F02-23 |
| F02-40 | Grants service, repo and handlers (after first release, batch 27) | api | after | `internal/identity/orggrants/{service,repo,validate,derive_grantor,preview}.go`, `internal/identity/http/org_grants_{list,create,update,revoke,preview}.go` | F02-22, F02-39, 01 `organization_grants` | RULE-70, 72, 75; grantor derived from scope owner (`grant_scope_not_owned`); idempotent upsert; expiry max enforced; feature off -> `cross_company_disabled`; events `organization_grant.created|updated|revoked` + audit `security` in the same tx; `authz_version` bump once | L | F02-41 |
| F02-41 | L1c grant extension and authzcache grants (after first release, batch 27) | api | after | `internal/identity/authz/l1c_grants.go`, `internal/identity/authzcache/grants.go`, `internal/identity/orggrants/oracle.go` | F02-03, F02-39, 01 L1c provider | RULE-71, 73; `authz.OrgGrantFragment` returns empty fragment when disabled; level ceiling = intersection property test; 5,000-id array path and EXISTS fallback both match the oracle; snapshot build still < 40 ms p95 | L | F02-40 |
| F02-42 | Grant expiry job, revocation hooks, notices (after first release, batch 27) | api | after | `internal/identity/jobs/expire_org_grants.go`, `internal/identity/orggrants/hooks.go` | F02-40, F02-20 | RULE-72; fake-clock expiry emits `organization_grant.expired`; 7-day warning notification once; team move / org delete / mode switch revoke or block (409 `grants_exist`) | M | F02-43 |
| F02-43 | UI: Organisation sharing tab, grant and revoke dialogs (after first release, batch 27) | ui | after | `src/features/admin-access/orgs/sharing/{OrgSharingTab,GrantsTable,GrantDialog,GrantPreview,RevokeDialog,IncomingGrantDrawer}.tsx`, `src/features/admin-access/orgs/sharing/hooks/useOrgGrants.ts` | F02-39, F02-23, F02-26 | section 9.10 states (loading, empty, forbidden, disabled, offline); exposure preview before save; Undo for revoke within 10 s; axe 0 serious; keyboard-only flow | L | F02-40 |
| F02-44 | UI: Share-with-company entry points and shared-by badge (after first release, batch 27) | ui | after | `src/features/org-sharing/{ShareWithCompanyMenu,SharedByBadge,SharedWithMeFilter}.tsx` | F02-39, F02-43 | menu shown only with `org.grant.manage` in cross-company mode; badge on granted items; `shared_with_me` filter chip; i18n `identity.orggrants.*` en + de | S | F02-45 |
| F02-45 | Cross-org leakage matrix and property tests (after first release, batch 27) | api | after | `internal/identity/sec_test/org_grants_leakage_test.go`, `internal/identity/sec_test/org_grants_property_test.go`, `internal/identity/sec_test/org_grants_surfaces_test.go` | F02-40, F02-41, F02-42 | section 11.8: matrix of actors x grant sets x surfaces equals oracle; C sees 0 rows everywhere; restricted and internal-comment cases; revoke < 2 s on live SSE | L | F02-44 |
| F02-46 | Customer-admin invite domain enforcement | api | | `internal/identity/invites/domain_guard.go`, `internal/identity/customerpeople/invite_any_domain.go` | F02-08, F02-15, F14-U07 | RULE-69; 422 `invite_domain_not_allowed` with `allowed_domains`; `customers.invite_any_domain` writable only by instance superadmin (workspace Owner gets 403); audit `security` before/after; CSV rows enforce per row; `can_grant_admin=false` default test | S | F02-45 |
| F02-47 | E2E: org sharing journey (after first release, batch 27) | ui | after | `e2e/identity/org_grants.spec.ts` | F02-43, F02-44, F02-45 | A grants team to B (view), B sees it, C does not; revoke removes it live; expiry via fake clock; customer admin invite blocked on foreign domain | M | F02-34 |
| F02-48 | Identity base migrations: data-model 01 section 9 steps 2 to 18 (owner F02 because F02-02 continues this folder at 0019; 43 tables of domain 01, size L is the largest class) | api | | `db/migrations/identity/<ts>_*.sql` (17 files named workspaces_users, permission_atoms, roles, members, auth_realms, invitations, teams, groups_assignments, api_access, oauth, access_tools, authz_triggers, deferred_fks, user_reference_registry, indexes_late, rls_force, seat_policy_saml_instance, in the order of 01 section 9; step 1 roles, helpers and `app.set_context` are F00-U06, U58 and U66; timestamps: Missing specification) | F00-U06, F00-U58, F00-U112 | creates the identity tables of `db/schema.json` domain 01 except the two F02-02 creates (`invitation_shares`, `access_review_items`) as 01 section 3 defines them, in the tier order of `db/migrations-order.md` (launch 0002, GA 0008, later 0014); `trg_bump_authz_version` on the 01 section 4 table list, `trg_ensure_owner_exists`, protected-atom triggers; the deferred FKs of step 14 land after the 02, 03, 04 and 05 base units; ENABLE and FORCE RLS on every tenant table; apply and the RLS test suite of step 17 (cross-tenant read and write fail closed, missing GUC fails closed) pass; F02-02 then applies on top | L | F02-02 |

---

## 11. Test plan

### 11.1 Unit (Go / TS)
- Escalation: Dev lead (team ENG) grants Developer at ENG ok; Admin role denied; role whose allow set exceeds own -> `escalation_forbidden` naming the first atom. Table-driven with 40 role/scope combos.
- Last owner: sole owner demotes self, is suspended, is removed, role deleted, assignment revoked, expiry job, merge as source: all 409 `last_owner`; two concurrent demotions with two owners leave exactly one owner (serialisable outcome).
- Matrix validation: each code of 7.3 triggered by a crafted draft; member-type ceiling (customer allow `comment.read.internal` rejected; deny accepted); `workflow.transition.*` rejected; condition not in atom's list rejected; base chain depth 4 rejected; lockout (admin removes own `role.publish`) rejected.
- Draft merge: rebase with disjoint roles succeeds; overlapping role conflicts -> `draft_conflict`.
- CSV rules: BOM, CRLF, quoted commas, duplicate emails, 501 rows, mixed types, unknown team keys, guest without expiry, formula-prefixed message.
- Invitations: token hashing, 6th resend rejected, accept with different verified email rejected, accept twice idempotent, expired/revoked/unknown identical response and timing (+/- 5%).
- Shares: dedupe/upgrade, guest expiry clamp, internal grantee refused, customer admin outside own org refused, hide label warning.
- View-as: intersection property (random role matrices; for each atom `Can(viewas) == Can(target) && Can(admin)`), write blocked, TTL, no nesting.
- `useCan`: client evaluation equals server `Can` on 1,000 fixtures (workspace/team/project/issue_type/customer/label scopes, conditions, deny wins).

### 11.2 Contract (OpenAPI conformance)
Every operation in `contract/identity.yaml` exercised for 2xx and each documented error; response schema validation (`kin-openapi`/`schemathesis`); ETag/304 on `/v1/permissions` and `/v1/me/permissions`; pagination via `first/after` returns stable keysets under concurrent inserts; `Idempotency-Key` replay returns the same body; `expected_version` mismatch returns 409 with current object.

### 11.3 Integration (Floci/docker, real Postgres 16 with RLS)
- Publish at scale: workspace with 12 roles x 420 atoms + 300 overrides; edit 500 cells; publish < 2 s; second admin PUT during publish -> 409; `authz_version` incremented once; another API node sees the new matrix within 1 s (compose, two API containers) and a request already in flight completes consistently.
- Invitation to accept to first request: guest invited with share to issue DQ-12, accepts, can read DQ-12 only, cannot read DQ-13; after expiry job (time-travel) gets 404 and share revoked.
- Member removal cascade: assignments, elevation, shares, team memberships, pending requests all cleaned in the same transaction; `member.removed` consumed by F03 revokes API keys.
- Merge: placeholder with 10k referenced rows across registry columns merges in batches, kill the worker at batch 3, resume completes, verify passes, attribution rows unchanged.
- Cross-company: two organisations A/B in one workspace; A admin cannot list B members, customers, groups, teams; shared team visible to both; assign to organisation with conflicting team memberships -> 409.
- Seat policy: weights `{"internal":1,"customer":0.25,"guest":0}`; 4 customer accepts = 1 seat; limit enforcement at accept; unsuspend at limit blocked.
- Domain approval: pending member approval by customer admin when allowed, by staff always.

### 11.4 Security
- Tenant isolation/IDOR: for every `{id}` path, use another workspace's id -> 404; cross-tenant read of `invitation_shares`, `access_review_items` under RLS with missing context errors; `GET /v1/invite/{token}` enumeration (1,000 random tokens: identical responses, rate-limited at 30/min/IP).
- Visibility: customer admin of org A requests `/v1/customers/B/members` -> 404; customer user cannot list members; guest cannot call any admin endpoint (403); customers get no role names in explain output.
- Privilege: Admin cannot edit Owner role cells or assign Owner without `member.owner.manage`; `PATCH /v1/members` role change to Owner without fresh auth -> 401 `reauth_required`; view-as token on any POST -> 403 `view_as_read_only` and counter increments; view-as of Owner by non-Owner refused.
- Injection: CSV export neutralises formula cells; role names with HTML render escaped in UI; JSON import fuzz (invalid atoms, 5 MB payload -> 413).
- Search leak: Members search `q` with customers as actor returns nothing outside own org; `directory.Search` never returns internal emails to customers.
- Security-level interplay: view-as a user who is a level member while admin is not: restricted issue absent (intersection); explain for such an issue returns `security_level` reason without leaking the level name to non-members.

### 11.5 Performance (10k members, 1M issues seeded, p95)
| Scenario | Budget |
|---|---|
| `GET /v1/members` (filters, first=100) | < 150 ms |
| `GET /v1/members/{id}` with access panel | < 100 ms |
| snapshot cold build | < 40 ms; warm check = one indexed read |
| `GET /v1/me/permissions` | < 60 ms (304 < 15 ms) |
| `POST /v1/authz/explain` | < 120 ms |
| draft PUT (500 cells changed in 8k-cell doc) | < 400 ms |
| publish | < 2 s |
| bulk invite 500 rows (dry run / real) | < 1 s / < 3 s |
| access review generate (10k members) | < 60 s (job) |
| UI: Members list scroll 10k rows | 60 fps, long tasks < 50 ms; matrix 420x12 scroll 60 fps; open Members page from cache < 100 ms |

### 11.6 Accessibility and i18n
axe-core zero serious violations on every page; keyboard-only run-through of matrix (set 10 cells, open override panel, publish) recorded in Playwright; screen-reader labels asserted by role/name queries; contrast tokens; pseudo-locale (`en-XA`, +40% length) shows no overlap in members table, matrix header, dialogs; RTL locale (`ar`) mirrors the grid without breaking sticky columns; role names in `name_i18n` render by user language.

### 11.7 Migration tests
Up/down for each F02 migration on empty and on a 10k-member dataset; `0024_security_policy_keys` leaves existing policies valid and applies defaults; RLS verification suite (0017) includes new tables; backfill idempotent; expand/contract checks (old code reading new schema).

### 11.8 Cross-org leakage matrix (security suite `sec_test/org_grants_leakage_test.go`)
Fixture: organisations A, B, C; A has teams A1, A2 and projects PA1 (A1) and PA2 (A1 + one issue of B's team); issues IA1 (A1), IA2 (A2, restricted level), IA3 (A1, internal comment present). Actors: A staff, B staff, C staff, B customer, B guest, workspace Owner (no org), instance admin. Grant sets: none; issue(IA1, B, view); team(A1, B, view); team(A1, B, comment); project(PA1, B, view); expired team grant; revoked team grant; chain A->B plus B->C. Surfaces: issue get/list/count/group-by/board/search/typeahead, sync bootstrap + hydrate, SSE, export, saved views, dashboards, notifications and mentions, link unfurl, relation chips, activity, attachments, comments, webhooks payloads, roadmap, project list, people directory. Expected result table is generated from a pure-Go oracle (`orggrants/oracle.go`); a property test builds random grant graphs (up to 6 orgs, 200 grants, random expiry via fake clock) and asserts the SQL visibility equals the oracle for every actor/row, and that C-type actors always get 0 rows. Explicit cases: IA2 never visible under any grant; IA3 internal comment never visible to B; B's comment visible to A staff but not A customers; view level cannot comment (403); sub-issue not implied by issue grant; cross-org project issue of B not exposed to B via A's grant for others; grant create by B staff for A's scope -> 403 `grant_scope_not_owned`; revoke takes effect < 2 s on a live SSE stream; 404 (not 403) for B probing a non-granted A issue; cross-tenant workspace isolation; mode switch blocked while grants exist; plan downgrade removes the extension (fragment empty) without data loss. Performance: list p95 < 150 ms with 5,000 granted ids and < 250 ms in the EXISTS fallback at 1M issues.

---

## 12. Observability
- Log fields (structured): `workspace_id`, `user_id`, `actor_type`, `request_id`, `authz_version`, `atom`, `decision`, `reason`, `role_id`, `target_user_id`, `view_as_session_id`, `invitation_batch_id`, `draft_version`, `published_version`. Never log tokens, emails of customers, or CSV contents.
- Metrics: `identity_authz_snapshot_build_seconds` (histogram), `identity_authz_snapshot_cache_hit_ratio`, `identity_authz_version_bumps_total{cause}`, `identity_authz_invalidation_lag_seconds` (bump to last node drop), `identity_authz_denied_total{reason}`, `identity_publish_duration_seconds`, `identity_publish_cells_changed`, `identity_draft_conflicts_total`, `identity_invitations_total{type,result}`, `identity_invite_accept_failures_total{code}`, `identity_bulk_invite_rows_total{result}`, `identity_seat_limit_hits_total`, `identity_last_owner_blocks_total`, `identity_escalation_blocks_total`, `identity_view_as_active`, `identity_view_as_blocked_writes_total`, `identity_access_requests_pending`, `identity_elevations_active`, `identity_jobs_lag_seconds{kind}`, `identity_merge_rows_total`, `identity_share_active_total`.
- Traces: spans `identity.authz.snapshot.load`, `identity.publish`, `identity.explain`, `identity.invite.accept`, `identity.merge.batch`; attributes workspace and counts only.
- Alarms: invalidation lag p95 > 3 s (page); snapshot build p95 > 150 ms; `jobs_lag{kind=expire_elevations}` > 3 min (expired elevations lingering is a security issue, though enforcement is at use time); `last_owner_blocks` spike (possible bug/abuse); `view_as` sessions > 20 concurrent per workspace; invitation accept failures > 5%; publish duration p95 > 5 s; any `member_type_ceiling` violation found at read time (data integrity, page).
- Dashboards: "Identity health" (cache hit, build time, lag, bumps by cause), "Access changes" (publishes, assignments, elevations, view-as, owner transfers, from audit), "Invitations funnel" (sent, accepted, expired, per type), "Seats".

---

## 13. Rollout
- Entitlement keys (existing): `custom_roles`, `groups`, `guest_access`, `customers`, `access_tools`, `access_reviews`, `cross_company`, `core`; limits `members.max`, `groups.max`. Feature flags (server, per workspace, default on after beta): `identity.matrix_editor` (until F02-28 complete), `identity.bulk_invite`, `identity.view_as`, `identity.access_reviews`, `identity.share_by_email`. Instance setting `cross_company_workspaces` unchanged.
- Kill switches: flag `identity.view_as` off blocks start of new sessions and ends active ones (`view_as.ended` reason `killed`); `identity.matrix_editor` off makes the matrix read-only (publish endpoints 503 `feature_disabled`); policy keys `access_requests.enabled`, `elevation.enabled`, `view_as.enabled`, `guest_invites.enabled` are per-workspace switches.
- Migration order: 01 migrations (0001-0018) -> F02 `0019-0024` -> deferred FKs (`0014`) -> seed roles for existing workspaces (`identity.seed_builtin_roles` idempotent) -> enable flags. Backfills: none required (new tables empty); optional job to generate a first access review per Enterprise workspace.
- Deployment: authz snapshot rollout is backwards compatible (new loader reads same tables); deploy API before UI; sync bootstrap adds `me_permissions` (UI tolerates absence by calling `/v1/me/permissions`).
- Docs to update: `ui/admin-access.md` (status -> reviewed; add pages Organisations, Invitation bulk, review items), `data-model/01-identity-access.md` (adopt 3.2 tables and 3.3 requests), `catalogs/addenda/F02-*.md` folded by catalogue merge (T5), `12-api-conventions.md` (error codes of 4.1), `16-editions-and-plans.md` (no change), runbook for lockout recovery (instance admin invites themselves as owner per 01 §3.28 rule 4).

---

## 14. DECISIONS-NEEDED
The doc is written with the recommended default of each.

- **D-F02-1: Draft scope and partial publish.** Options: (a) single workspace-wide roles draft, publish all or a chosen subset of roles (default); (b) one draft per role. Impact if wrong: (b) is simpler to reason about but cross-role edits (clone + override) become multi-step; switching later changes `config_drafts` subject semantics.
- **D-F02-2: Bulk CSV size and processing.** Options: (a) 500 rows, client-parsed JSON, partial success (default); (b) async file upload job up to 10k rows. Impact: (b) needs file storage and a job UI; 500 covers launch customers; raising the limit is a policy value.
- **D-F02-3: Guest defaults.** Options: (a) default expiry 30 d, max 90 d, extend by editing `expires_at` while active (default); (b) allow expired guests to be reactivated for 30 d. Impact: re-invites vs support load.
- **D-F02-4: Ownership transfer flow.** Options: (a) immediate with fresh auth + typed email, email notice to both (default); (b) two-step with acceptance by the new owner within 7 d. Impact: (b) is safer for mis-typed targets but needs a pending state table.
- **D-F02-5: View-as token.** Options: (a) signed short-lived JWT-like token bound to a server session row (default); (b) opaque token only. Impact: (a) enables stateless verification plus revocation by session lookup (5 s cache); (b) simpler but every request hits the DB.
- **D-F02-6 (ANSWERED, Nov 17: default (a); see RULE-69; invite domain enforcement `customers.invite_any_domain` instance-superadmin only, D-F14-7).** Customer-admin powers. Options: (a) invite `customer_user` only; promote to admin requires staff, unless policy `can_grant_admin` (default false); (b) customer admins may create other admins. Impact: org-takeover risk vs support burden. Needs the `security_policy` keys of 3.3.
- **D-F02-7: Approver escalation rule.** Options: (a) approver may grant only roles whose allow-set is a subset of their own at that scope (default); (b) any holder of `access.request.review` may grant any non-admin role. Impact: (b) lets a Dev lead grant Support lead rights.
- **D-F02-8: Organisation creation path.** Options: (a) workspace Owner creates organisations through a SECURITY DEFINER function in cross-company mode (default); (b) instance admin only (01 §3.11 text). Impact: (b) forces a support round-trip per new company. Needs 01 to confirm the function.
- **D-F02-9: Org-owned custom roles.** Options: (a) none at launch, roles are workspace-wide (default); (b) `roles.organization_id` with L1c filtering. Impact: (a) means one company's role names are visible to others in a shared workspace.
- **D-F02-10: Access review item decisions execute actions.** Options: (a) `revoke` executes immediately (default, audited); (b) revoke only records intent and creates a task. Impact: (b) slower remediation, simpler permissions.
- **D-F02-11: Seat check on invitation.** Options: (a) warn at send, block at accept (default); (b) block at send. Impact: (b) prevents unusable invites but fails when another member is suspended meanwhile.
- **D-F02-12: What a grantee sees of a granted item (cross-company grants, D-F10-3 answered).** Options: (a) item fields and `external` comments plus own-org comments; the grantor's internal comments and internal-only fields hidden (default); (b) full staff view. Impact: (b) exposes A's internal discussion to B; (a) may hide context B needs (A can post an external comment).
- **D-F02-13: Grant levels and expiry.** Options: (a) `view`/`comment` only, expiry required, default 90 d, max 365 d (default); (b) allow never-expiring grants. Impact: (b) leaves stale access; owner answer lists only view/comment and expiry.

---

## 15. Definition of done
- [ ] `contract/identity.yaml` merged, lints clean, SDKs regenerated (JS, Python, Go), mock server serves fixtures.
- [ ] Migrations `0019-0024` applied on CI and rehearsal DB; RLS suite includes the new tables; requests of 3.3 acknowledged by owners 01/06.
- [ ] RULE-1..68 each covered by at least one automated test (traceability table `tests/identity/RULES.md`).
- [ ] `authz_version` bump is exactly once per transaction (property test) and cache invalidation lag p95 < 1 s measured on two nodes.
- [ ] Matrix editor: draft autosave, conflict handling, publish with impact, version restore, import/export, scoped overrides for all 5 scope types, field and transition representation as specified.
- [ ] Access tools: view-as (intersection proven by property test), explainer (identical to `Can`), requests (internal only), elevation (no self-approval), reviews (items, decisions, sign-off) working end to end with e2e specs.
- [ ] Customer admin side limited to own organisation (security tests green); shares View/Comment/Edit with expiry verified against 01 §4.4 predicates.
- [ ] Seat hooks: `seats.Check` on all activation paths; `seat.changed` observed by 06 in integration test.
- [ ] Placeholder claim and merge resumable and verified; last-owner protection verified under concurrency.
- [ ] Cross-company mode tests green (L1c) behind entitlement `cross_company`.
- [ ] Performance budgets of 11.5 met; ADR-012 smoothness rules checked in CI traces; a11y/axe and pseudo-locale checks green.
- [ ] i18n keys of 9.9 added with English strings; no hard-coded text; role names localisable.
- [ ] Permission atoms: none new; traceability table in addendum matches routes metadata; entitlement keys enforced server-side.
- [ ] Observability: metrics, alarms, dashboards created; runbook for lockout recovery reviewed.
- [ ] Docs updated (13) and feature status set to `reviewed`.


## Round 3 alignment (batch 20)

Applied from the round 3 decisions (Q2, Q3, DEC-2; `data-model/01` 3.1.2, 4.5):
- **Q2:** removing or suspending a member revokes their API keys, grants and sessions; unsuspend does not revive them.
- **Q3:** a granter must hold every atom they grant at that scope; the `owner` role is never eligible for assignment through the role-assignment path.
- Role assignment bumps the per-subject epoch `workspace_members.authz_epoch`; role definition changes bump `workspaces.roles_epoch`.

### Batch 27 tier note (Nov 24 2026; the deferral is an owner decision, the wording a proposal awaiting owner)
Cross-company mode (F02-22, F02-39 to F02-45, F02-47), access reviews (F02-19) and the role scopes `issue_type` and `label` are **deferred**: units tagged `after` in the work-unit table (Slice column added), tables tier **later**. Launch role scopes are `workspace`, `team`, `project`, `customer`. *Project lead* and *Project member* are seeded role templates granted at project scope through F02-13 (F10-U42). A user in two workspaces counts as one seat in each workspace (owner-approved Nov 24). See `multi-company-deployment.md` 1.1.
