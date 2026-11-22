# ADR-008: Authorization model

Status: **Accepted** (Nov 22, owner: "take your picks"; role list decided: `ui/admin-access.md` section 2 is the list)

## Requirements
Global users; per-workspace access level; configurable roles such as developer, customer support, guest, customer admin; external people invited with permissions; maximum flexibility, access control and security; internal vs external comments; per-field control.

## Decision
**Configurable RBAC with scoped grants, plus attribute conditions, plus Postgres RLS as a safety net.** Everything goes through one function: `authz.Can(actor, permission, resource) -> allow/deny + reason`.

### Layers
1. **Member type** (hard boundary): `internal`, `customer`, `guest`. Customer and guest types can never receive internal-only permissions (e.g. `comment.internal.read`), enforced in code, not only config.
2. **Roles** = named sets of permission atoms. Built-in templates (the 12 roles of `ui/admin-access.md` section 2: Owner, Admin, Developer, Developer lead, QA, Product manager, Support agent, Support lead, Viewer, Customer admin, Customer user, Guest) are copied per workspace; admins clone and edit. Atoms are fixed in code (`issue.create`, `issue.transition`, `issue.comment.external`, `field.<key>.edit`, `workflow.transition.<id>`, `project.manage`, `admin.roles`, ...).
3. **Scoped assignments:** a role is granted at workspace, team, project or customer scope, optionally time-boxed (guests). Effective permissions are the union; explicit `deny` wins.
4. **Conditions** on a permission: `own_only` (creator/assignee), `same_customer`, `status_category in [...]`. Small fixed vocabulary, not arbitrary code.
5. **Visibility rules:** issue/comment/field visibility is evaluated as part of every list/get query (as SQL predicates), not filtered after the fact, so pagination and counts do not leak.
6. **RLS in Postgres** enforces tenant isolation (workspace) regardless of app bugs. Row-level checks for member type are in queries; RLS keeps the tenant boundary.
7. **Audit:** every permission change and every denied sensitive action logged.

### Customer-facing model
- A `customer` org has a **customer admin** who invites/removes users in their org only, within limits set by our admins.
- Customers see only issues shared with their org (`issue_shares` or `reporter_customer_id`), only fields marked `customer_visible`, only comments with `visibility = external`, only worklogs marked customer-visible.
- Internal comment UI is visually distinct; the composer defaults to the safe choice (external for customers, remembers last choice for staff with a warning when switching to external).
- An external comment cannot be edited into internal after customers have seen it (and vice versa needs audit entry).

## Why not a policy engine now
| Option | Verdict |
|---|---|
| Casbin (Go lib) | Flexible, but models get complex; weak SQL pushdown for list filtering |
| OpenFGA / SpiceDB (Zanzibar, ReBAC) | Very powerful for sharing graphs; extra service to run (bad for serverless/on-prem simplicity) |
| AWS Cedar (`cedar-go`) | Nice policy language and analysis; worth evaluating later; also hard to push down to SQL |
| Own RBAC + conditions in Postgres | Simple, fast, on-prem friendly, SQL pushdown easy. **Chosen.** Interface `authz.Can` lets us swap later |

## Security notes
Principle of least privilege defaults; no wildcard roles for customers; permission atoms versioned; role changes take effect immediately (cache TTL under 60 s or invalidation event); API keys carry a subset of the creator's permissions; SCIM groups map to roles (A5).

## Impacts
Tables in `11-data-model.md` 3.13. Feature docs for every module must list required permission atoms.

## Addendum (Nov 20, batch 15): visibility backstop and derived values (D-09, D-08)
Owner decision (option a in both): (1) **Backstop.** Application code reads issues only through a typed query, `VisibleIssues(actor)` (in `internal/visibility`), whose result type cannot be built without the composed predicate; customer and level rows are additionally protected by a **restrictive RLS policy or a security-barrier view** (customer predicate, security level L1b), so a hand-written query that forgets the predicate returns no restricted rows. Code that runs on the system pool (workers, limiter, fan-out, purge) goes through `platform.WorkspaceTx(ctx, ws, fn)` which sets `app.workspace_id` and exposes typed repositories only, with a lint rule against free-form SQL on tenant tables (F19 8.6). The cost of the restrictive policy is unmeasured and goes to the S8 re-run. (2) **Derived-values rule.** Any value derived from other rows (relations, counts, group counts, `moved_to`, search suggestions, resolver candidates, template payload ids, event `changed[]`) is computed with the viewer's predicate or omitted: no placeholders, no "N hidden" counters, and filters, sorts and search are validated against the viewer's field registry (F04 section 6). (3) **Escalation.** The F02 RULE-14 check is the single escalation check for roles, keys, apps and consents (`escalation_forbidden`, F19 D-02).

## Addendum (Nov 22, batch 18): one visibility sentence (R2-X1)
Owner decision ("take your picks"): **every derived value, join, filter hop, count, placeholder and replayed body uses the viewer's predicate, or it is not returned. A reference the viewer cannot resolve answers exactly like one that does not exist. Checks may read all rows; responses carry only what the viewer may see.** Enforcement: the viewer-computed counts and generic `409` of F04 (R2-S3), the event reference closure of F19 (R2-S2), the MCP visibility ceiling (R2-S4), stub delivery rows (R2-S7), no hidden-count figure (R2-S11), replay that re-reads under the caller's predicate (R2-X3), and the database backstop above, which **fails closed**: an unset `app.workspace_id` or actor context returns no rows (F04-U36). The shared oracle suite F00-U57 asserts byte-identical status, body and size class for hidden versus nonexistent references.
