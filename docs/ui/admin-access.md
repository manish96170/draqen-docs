# UI: Admin / Members, roles and access (reviewed)

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: ADR-008, `11-data-model.md` 3.13, `ui/admin.md`, `permissions.md` (to write).

## 1. Pages
Members, Invitations, Groups, Roles and permissions (matrix), Customers and customer admins, Auth realms, Access tools (View as, Explainer, Access requests, Elevation, Reviews).

## 2. Built-in roles (default blueprints; all editable, clonable, deletable unless system-protected)
| Role | Member type | Notes |
|---|---|---|
| Owner | internal | Billing, plan, delete workspace, manage admins; at least one required |
| Admin | internal | All configuration except billing/ownership transfer |
| Developer | internal | Work on issues; sees internal data |
| Developer lead | internal | Developer + manage team workflow suggestions, approve gates, reassign, manage components |
| QA | internal | Create/verify issues, move through test statuses, manage versions/environments fields |
| Product manager | internal | Projects, roadmap, cycles, priorities, views, dashboards |
| Support agent | internal | Tickets, external+internal comments, canned responses, SLA view |
| Support lead | internal | Support agent + queues, SLA policies, canned responses, CSAT, customer management |
| Viewer | internal | Read-only incl. dashboards (ops/management) |
| Customer admin | customer | Manage own org's users, see org tickets, create tickets |
| Customer user | customer | Create/see tickets per visibility mode, external comments only |
| Guest | guest | Time-boxed, read and/or comment on shared items |
Rules: Customer and guest roles can never be granted internal-only permissions (hard check, ADR-008). Role names/descriptions localisable.

## 3. Roles and permissions editor (matrix)
- Columns = roles (selectable subset, compare mode), rows = **17 permission groups defined in `catalogs/permissions.md` section 5** (supersedes the earlier 11-group list) expandable to atoms (`issue.create`, `issue.comment.internal`, `workflow.transition.<from>.<to>`, `field.<key>.edit`, ...).
- Cell states: **Allow, Deny, Inherit/not set** (+ condition badge: own only, same customer, status category in...). Explicit deny wins.
- Search/filter rows; "show only differences"; bulk toggle for a group; clone role; reset to blueprint default; export/import role JSON.
- Draft and publish with diff, version history, restore (decided); publishing shows impact: number of users per role affected.
- **Scopes (decided):** a grant or restriction can be set at workspace, **team, project, issue type, status transition, field, customer organisation, label**. UI: the matrix works at workspace level; "Add scoped override" opens a panel choosing scope type + target + permission changes; overrides listed per role with filter by scope. Examples: Developers cannot move UAT -> In Progress (transition); only Support lead may edit `Resolution notes` on type Support Request (field + type); customer org Acme sees only issues matching its filter (customer).
- Default for transitions remains open for everyone until restricted (R7.6).

## 4. Members
List with filters (role, team, type internal/customer/guest, status active/invited/suspended, last active); invite by email (role, teams, expiry for guests), bulk invite CSV, resend/revoke, change role, suspend, remove, transfer ownership, per-member scoped assignments panel (workspace/team/project/customer with expiry). Groups (manual; SCIM later) can hold roles.

## 5. Access tools (decided)
| Tool | Behaviour |
|---|---|
| **View as** | Admin picks a user or role and sees the app as they would (read-only, banner, all writes disabled, audit logged); includes customer mode preview |
| **Why-can't-I explainer** | On any 403 or from Members page: shows the permission, the matching grants/denies, scope chain, and which role/override decided; copyable for support |
| **Access requests** | A user hitting a forbidden page can request access with a reason; routed to team owner/admins in Inbox; approve with role and optional expiry; audit logged |
| **Temporary elevation** | Time-boxed role grant (max duration set by policy), auto-revert, notifies admins, reason required, audit logged |
| **Access review report** | Scheduled/periodic report: users by role, inactive users, guests nearing expiry, elevated grants, overrides; export CSV; reviewer sign-off recorded |

## 6. Customers and realms
Customer orgs list (name, domains, tier, visibility mode, visibility filter, hidden label, assignee-name display, SLA policy), customer admins, domain auto-join rules, per-customer saved visibility filter editor (same filter builder as views). **Customer admin invites (decided Nov 17):** customer admins invite customer users only (promotion to customer admin is staff-only; policy `can_grant_admin` default off), and only addresses on the customer's verified domains. The instance superadmin can enable `customers.invite_any_domain` per workspace (default off; workspace Owners cannot change it; audited). The invite dialog shows the allowed domains and the error `invite_domain_not_allowed` inline.
Auth realms page (ADR-006): add/edit realm per member type with provider and config, test login, enforce 2FA/SSO policy.

## 6a. Organisation sharing (cross-company mode, Enterprise; decided Nov 17)
Admin > Organisations > **Sharing** tab (only when workspace mode is cross-company, `organizations.grants.enabled` is on and the actor has `org.grant.manage`). Lets company A authorise company B to see A's items at **issue, team or project** level with level **View** or **Comment** and a mandatory expiry (default 90 days); company C sees nothing; grants are not transitive. Views: **Shared by us / Shared with us**; table (scope, company, level, expires, granted by); **Grant dialog** (scope type and picker, company picker, level, expiry, note, live exposure preview "Company B will see N issues; M restricted stay hidden", confirm for team/project); **Revoke dialog** with 10 s Undo; row action "View audit" (audit level `security`). Entry points: "Share with company" in the issue Share dialog, team settings and project settings. Granted items show a "Shared by <company>" badge and are read-only (comment level adds internal comments only). Full spec: `features/F02-members-roles-access.md` 4.4, 7.9, 9.10.

## 7. API
`GET/POST /v1/roles`, `PATCH /v1/roles/{id}` (draft), `POST /v1/roles/{id}/publish`, `GET /v1/permissions` (atom catalogue), `GET/POST /v1/members`, `POST /v1/invitations`, `GET /v1/me/permissions`, `POST /v1/authz/explain`, `POST /v1/access-requests`, `POST /v1/elevations`, `GET /v1/access-reviews`, `POST /v1/view-as` (returns a scoped token with `act_as`), `GET/POST /v1/organization-grants`, `PATCH/DELETE /v1/organization-grants/{id}`, `POST /v1/organization-grants/preview` (cross-company, atom `org.grant.manage`; events `organization_grant.created|updated|revoked|expired`).

## 8. Security notes
View-as tokens are read-only, short-lived, logged. Role/override changes take effect within seconds (cache invalidation event). Last-owner and lockout protection. All changes audited with before/after.

## 9. Decisions (Nov 16, all proposals accepted)
1. Developer lead approval powers are team-scoped by default.
2. Maximum elevation duration defaults to 24 h, admin configurable.
3. Customers cannot file access requests. Status: **reviewed**.
4. (Nov 17) Customer admins invite customer users only; `can_grant_admin` stays off by default; invite domains enforced unless the instance superadmin enables `customers.invite_any_domain` (D-F02-6, D-F14-7).
5. (Nov 17) Cross-company authorisation via `organization_grants` (view/comment, issue/team/project, expiry), Enterprise, default off (D-F10-3).

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Group, Status, Workflow, IssueType, Label, Component, CustomFieldDef, FieldConfig, Setting, Branding, Terminology are synced metadata: after an admin change the delta refreshes them (config epochs), the admin page does not write them locally |
| On demand / RTK Query | admin lists and editors are server-driven RTK Query endpoints (`api` in `defineFeature`); drafts, publish and impact previews are server calls |
| Mutations | admin saves are online-only (not queued), with the effective value and source taken from the response |
| Server fallback | server only |
