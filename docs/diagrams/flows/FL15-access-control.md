# FL15 Access control

Features: F02 (primary), F01 (view-as token verification, step-up), F03 (team inheritance), S1 (security levels), F22 (audit). ADR-008. UI: `ui/admin-access.md`, `ui/admin-teams.md`.

Single entry point: `authz.Can(actor, permission, resource) -> allow/deny + reason`. List queries use the same rules as SQL predicates; RLS is only the tenant safety net.

---

## 1. Role resolution and deny-wins evaluation

```mermaid
flowchart TD
    A["authz.Can actor, atom, resource"] --> B{"Member type ceiling: atom allows this member type"}
    B -- no --> X["Deny member_type_ceiling"]
    B -- yes --> C{"Membership active, not expired or suspended, workspace active"}
    C -- no --> X2["Deny membership state"]
    C -- yes --> D["Collect grants: base role chain depth 3, direct role_assignments, group assignments, active elevations, shares"]
    D --> E["Filter by scope: workspace, team (with inheritance), project, customer"]
    E --> F{"Any explicit deny cell matching atom, scope, condition"}
    F -- yes --> X3["Deny wins"]
    F -- no --> G{"Any allow cell matches"}
    G -- no --> X4["Deny no_grant"]
    G -- yes --> H{"Conditions: own_only, same_customer, status_category in list"}
    H -- fail --> X5["Deny condition"]
    H -- pass --> I{"Security level and ban checks"}
    I -- fail --> X6["Deny or not found"]
    I -- pass --> OK["Allow"]
```

**What the user sees:** hidden or disabled actions; 403 with a reason for explicit denies, 404 for resources outside visibility.

**What the system does:** union of allows with explicit deny winning; child role cells override base cells with the same `(permission, scope, condition)`; dynamic atoms `field.<key>.view|edit` use pattern rows; `workflow.transition.*` atoms are evaluated from the workflow, never stored in roles; snapshot cached by `authz_version` (under 60 s staleness, invalidated by `authz.invalidated`).

**Touches:** tables `roles`, `role_permissions`, `role_assignments`, `groups`, `group_members`, `workspace_members`, `workspaces.authz_version`; events `authz.invalidated`, `role_assignment.created|updated|revoked|expired`; permissions all atoms; RULE-13, 18, 20..25 (F02), ADR-008.

---

## 2. Role change takes effect: draft, publish, impact, cache invalidation

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant UI as Roles matrix
    participant API as Roles API
    participant DB as Postgres
    participant Z as authzinv
    participant CL as Clients
    A->>UI: edit cells Allow, Deny, Inherit (shared draft)
    UI->>API: PUT draft with expected_version
    API->>DB: compute impact: distinct users per changed role
    API-->>UI: impact and validation (member type ceiling, conditions, orphaned field atoms)
    A->>UI: publish (all or role_ids subset)
    UI->>API: POST publish
    API->>DB: tx: apply diff, config_versions, bump workspaces.authz_version
    API->>Z: MarkDirty coalesced one per tx
    DB-->>Z: role.published, authz.invalidated with scopes and user_ids up to 100
    Z-->>CL: realtime Config and access invalidation
    CL->>API: refetch permissions, drop newly inaccessible data via access_revoked
```

**What the user sees:** an impact banner ("42 users affected"), validation messages, and permission changes taking effect within seconds across open sessions.

**What the system does:** owner role is read-only (clone allowed); built-ins editable only with entitlement `custom_roles`; deleting a role needs `reassign_to_role_id` when referenced (`role_in_use`); granter may only grant what they hold or have the manage atoms for (no escalation).

**Touches:** tables `config_drafts`, `config_versions`, `roles`, `role_permissions`, `audit_log`; events `role.created|updated|published|deleted|version_restored`, `authz.invalidated`, `config_version.published`; permissions `role.manage`, `role.publish`, `role.read`, `member.role.assign`, `member.admin.manage`, `member.owner.manage`; RULE-14, 17..30, 33 (F02).

---

## 3. View as another user (read-only impersonation)

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant UI as Members page
    participant API as Access API
    participant DB as Postgres
    participant AU as Authenticator
    A->>UI: View as Jane
    UI->>API: POST view-as target user
    API->>API: needs view_as.use and security_policy.view_as.enabled, ttl at most view_as.max_ttl_s
    API->>DB: view_as_sessions row, audit
    API-->>UI: token typ view_as with act_as and view_as_session_id
    UI->>AU: requests with view-as token
    AU->>AU: verify, then any non GET or HEAD, non query POST gets 403 view_as_read_only
    AU->>DB: blocked_write_count + 1
    Note over UI: Banner You are viewing as Jane, exit button
    A->>UI: Exit
    UI->>API: end session
    API->>DB: view_as.ended event
```

**What the user sees:** the app exactly as the target user sees it, with a persistent banner and no ability to change anything.

**What the system does:** effective permissions are the target's (including visibility predicates), never the admin's; token TTL defaults to one hour; every start and end is audited with blocked write counts.

**Touches:** tables `view_as_sessions`, `audit_log`; events `view_as.started`, `view_as.ended`, `auth.sign_in_succeeded` (not emitted for view-as); permission `view_as.use`; RULE-53 (F02), RULE-39 (F01).

---

## 4. Time-boxed elevation: request, approve, revert

```mermaid
stateDiagram-v2
    [*] --> Requested: elevation.requested, role must be in security_policy.elevation.eligible
    Requested --> Denied: approver denies, elevation.denied
    Requested --> Granted: approver with elevation.grant approves, duration clamped to max_duration_s
    Granted --> Reverted: expires or elevation.revoke, elevation.reverted
    Granted --> Reverted: member removed or suspended
    Denied --> [*]
    Reverted --> [*]
    note right of Granted
        role_assignment with expiry created
        authz_version bumped, step up auth may apply
    end note
```

**What the user sees:** a request form with reason and duration; the approver sees a queue; during the elevation a badge shows the remaining time.

**What the system does:** reason required by default; approval creates a `role_assignments` row with `expires_at` through the normal assignment path (no-escalation rule applies); expiry job reverts and emits events.

**Touches:** tables `elevations`, `role_assignments`, `security_policy`; events `elevation.requested|granted|denied|reverted`, `role_assignment.created|expired`, `authz.invalidated`; permissions `elevation.use`, `elevation.grant`, `elevation.revoke`, `elevation.read`; RULE-15, 56 (F02).

---

## 5. Access request for a private team or resource

```mermaid
sequenceDiagram
    autonumber
    participant R as Requester (internal member)
    participant API as Access API
    participant DB as Postgres
    participant N as Notifier
    participant O as Team owner
    R->>API: POST access request resource, reason
    API->>API: internal members only, one pending per requester and resource, max 10 pending
    API->>DB: access_requests row, access_request.created
    DB-->>N: notify owners and approvers
    O->>API: approve or deny
    alt approve
        API->>API: granter must hold what is granted (no escalation)
        API->>DB: role_assignments row with optional expiry, access_request.approved
        API->>DB: bump authz_version
    else deny
        API->>DB: access_request.denied
    end
    N-->>R: result notification
    Note over DB: Pending requests expire by job, access_request.expired
```

**What the user sees:** a "Request access" button on a private team or restricted item; a notification with the decision.

**What the system does:** routing to team owners (or workspace admins for workspace-level resources); customers and guests are refused (`member_type_ceiling`).

**Touches:** tables `access_requests`, `role_assignments`; events `access_request.created|approved|denied|canceled|expired`, `role_assignment.created`, `authz.invalidated`; permissions `access.request.create`, `access.request.read`, `access.request.review`; RULE-14, 55 (F02).

---

## 6. Member lifecycle and cascades (suspend, remove, expire, merge)

```mermaid
flowchart TD
    A["Action on member"] --> B{"Kind"}
    B -- suspend --> C["status suspended, seat freed, sessions revoked, content kept"]
    B -- unsuspend --> D["Seat check then active"]
    B -- remove --> E["status removed in same tx: revoke assignments, elevations, shares, team and group memberships, API keys"]
    B -- expire --> F["identity.expire_members hourly: guest_expired or expired"]
    B -- merge --> G["Source placeholder, stub or duplicate into target, reassign_user batches of 1000, resumable"]
    C --> H["member.suspended and auth.revoke_sessions_for_member"]
    E --> I["member.removed, role_assignment.revoked reason member_removed"]
    F --> J["member.guest_expired or member.expired"]
    G --> K["member.merged"]
    E --> L{"Last active Owner"}
    L -- yes --> X["Refused, owner required"]
    H --> M["authz.invalidated, seat.changed"]
    I --> M
    J --> M
```

**What the user sees:** members list status changes; guests expire on schedule; the last owner cannot be removed or demoted.

**What the system does:** ownership transfer requires fresh authentication (`auth_time` within 10 minutes) and `confirm_email`; cascades are in the same transaction, never async; customers' tickets stay with the organisation.

**Touches:** tables `workspace_members`, `role_assignments`, `issue_shares`, `api_keys`, `user_sessions`, `seat` ledger; events `member.suspended|unsuspended|removed|expired|guest_expired|merged|ownership_transferred|role_changed`, `role_assignment.revoked`, `issue_share.revoked`, `seat.changed`, `authz.invalidated`; jobs `identity.expire_members`, `auth.revoke_sessions_for_member`, `identity.sweep_scopes`; permissions `member.suspend`, `member.remove`, `member.merge`, `workspace.owner.transfer`; RULE-3, 4, 6..8, 11, 60 (F02).

---

## 7. Organisation grants and team inheritance (cross reference)

```mermaid
flowchart LR
    A["Team hierarchy up to 5 levels"] --> B{"team.inherit.access true on child"}
    B -- yes --> C["Parent scoped assignments apply to descendants"]
    B -- no --> D["Child uses own assignments only"]
    E["organization_grants (cross company mode)"] --> F["Grantee org sees issue, team or project at level"]
    C --> G["authz snapshot"]
    D --> G
    F --> G
    G --> H["Visibility predicate in every list query"]
```

**What the user sees:** nested teams inherit access by default; admins can switch inheritance per team.

**What the system does:** changing `team.inherit.access` bumps `authz_version`; archived or deleted teams trigger `identity.sweep_scopes`; org grant flow is drawn in FL05 diagram 7.

**Touches:** tables `teams`, `team_settings`, `organization_grants`, `role_assignments`; events `team.reparented`, `team.archived`, `organization_grant.*`, `authz.invalidated`; permissions `team.reparent`, `team.private.view_all`, `organization.manage`; RULE-15 (F03), RULE-70..72 (F02).
