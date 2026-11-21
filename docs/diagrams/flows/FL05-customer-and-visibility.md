# FL05 Customer portal and visibility

Features: F14 (primary), F02 (shares, org grants), S1 (security levels), F04, F16. UI: `ui/customers-support.md`, `ui/issue-detail.md`. ADR-008.

Predicate order for customer reads (F14 RULE-50): **hide label beats everything**; an explicit `issue_shares` grant (user or organisation) beats mode, filter and `visibility='internal'`; otherwise `visibility='customer_shared'` AND (org mode: same customer; own mode: reporter is me) AND per-customer filter AST. Security level is evaluated on top (S1).

---

## 1. Customer creates a ticket from the portal

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer user
    participant UI as Portal
    participant API as Issues API
    participant DB as Postgres
    participant SD as Service desk consumers
    C->>UI: New request (title, description, allowed fields)
    UI->>API: POST /v1/issues as customer member
    API->>API: authz as member_type customer, only customer_visible fields
    API->>DB: type default for customer, visibility customer_shared
    API->>DB: reporter = me, customer_id from membership, channel portal
    API->>DB: number, gates, intake mapping, SLA timers
    DB-->>SD: issue.created
    SD->>DB: issue_sla set, triage entered, round robin assign
    API-->>UI: 201 ticket with public key
    UI-->>C: ticket page, confirmation email
```

**What the user sees:** a simple form with only the fields the admin exposed; after creation the ticket appears in My tickets and the organisation list (depending on mode).

**What the system does:** forces external visibility, ignores internal-only fields (403 if sent), applies SLA policy by customer pin, tier pin or team applicability, enqueues the acknowledgement mail (`ticket_received`) only for email origin.

**Touches:** tables `issues`, `customers`, `customer_contacts`, `issue_sla`, `intake_sources`; events `issue.created`, `issue_sla.set`, `issue.triage_entered`, `email_message.queued`; permissions `issue.create` (customer role atom), `issue.read`; rules RULE-17 (F04), RULE-2 (F15), RULE-4 (F16).

---

## 2. Which tickets can a customer see (predicate decision)

```mermaid
flowchart TD
    A["Issue row for customer member"] --> B{"Hide label or child label present"}
    B -- yes --> X["Hidden"]
    B -- no --> C{"Active issue_shares grant to user or organisation"}
    C -- yes --> S["Visible at share level view, comment or edit"]
    C -- no --> D{"visibility is customer_shared"}
    D -- no --> X
    D -- yes --> E{"Effective mode"}
    E -- "org" --> F{"issue.customer_id equals my customer"}
    E -- "own" --> G{"reporter is me"}
    F -- no --> X
    G -- no --> X
    F -- yes --> H{"Per-customer filter AST passes"}
    G -- yes --> H
    H -- no --> X
    H -- yes --> L{"Security level allows"}
    L -- no --> X
    L -- yes --> V["Visible, internal comments and fields stripped"]
```

**What the user sees:** exactly the tickets of their organisation (org mode) or only their own (own mode), plus anything explicitly shared; internal comments, assignee display and internal fields are never shown.

**What the system does:** one SQL predicate used by list, get, search, counts, export and realtime; mode resolves customer, then workspace, then `org`; a member without `customer_id` is forced to own mode; team-scoped values are ignored by predicates.

**Touches:** tables `customers` (`visibility_mode`, `visibility_filter`, `hide_label_id`, `assignee_display`), `issue_shares`, `issues`, `labels`; permission checks via `authz.Can` with condition `same_customer`; RULE-49..54 (F14), RULE-44..47 (F02), S-11 (S1).

---

## 3. Change hide label, mode or filter and recompute

```mermaid
flowchart TD
    A["Admin edits customer visibility settings"] --> B["PATCH settings with expected_version"]
    B --> C{"Dry preview"}
    C --> D["Show affected_estimate and newly_hidden count"]
    D --> E["Confirm"]
    E --> F["Tx: update customers row, bump visibility_filter_version"]
    F --> G["Audit before and after at level security"]
    G --> H["Outbox customer.visibility_changed"]
    H --> I["dq-jobs-bulk visibility job"]
    I --> J["Recompute demand and counters, push access_revoked tombstones"]
    J --> K["Customer clients drop newly hidden tickets"]
```

**What the user sees:** the admin sees how many tickets will disappear for the customer before confirming; customers see the list shrink.

**What the system does:** tombstones in the change log make clients purge local rows; after a customer merge the moved tickets follow the target's mode, filter and hide label.

**Touches:** tables `customers`, `audit_log`, `change_log`; events `customer.visibility_changed`, `customer.merged`; job `dq-jobs-bulk` `visibility`; permission `customer.visibility.manage`; RULE-40, 52 (F14).

---

## 4. Share one issue with a guest or customer organisation

```mermaid
sequenceDiagram
    autonumber
    participant A as Agent
    participant API as Shares API
    participant DB as Postgres
    participant N as Notifier
    participant G as Grantee
    A->>API: POST /v1/issues/id/shares with grantee and level
    API->>API: needs issue.share.guest or issue.share.customer plus entitlement
    API->>API: grantee must be guest or customer or an org, granter may grant
    API->>DB: insert issue_shares (level, expires_at)
    API->>DB: issue_share.created, audit
    DB-->>N: invitation or share email to grantee
    G->>API: open link and sign in (magic link or SSO)
    API->>DB: predicate sees active grant
    API-->>G: issue at clamped level view, comment or edit
    Note over DB: Revoke on member removal, expiry or issue delete
```

**What the user sees:** the agent adds "Share" with a level and optional expiry; the grantee gets an email and sees only that issue.

**What the system does:** the share clamps the grantee's role; `expires_at` for guests cannot exceed membership expiry; expired rows are ignored at query time and swept by a job; revocation sends no notification.

**Touches:** tables `issue_shares`, `workspace_members`, `audit_log`; events `issue_share.created|updated|revoked|expired`, `member.joined`; jobs share expiry; permissions `issue.share.guest`, `issue.share.customer`, `member.invite.guest`; RULE-44..47 (F02).

---

## 5. Security level assignment and restricted access

```mermaid
flowchart TD
    A["Agent sets security level on issue"] --> B{"security.level.assign"}
    B -- no --> X["403"]
    B -- yes --> C["Issue gets security_level_id"]
    C --> D["Visibility predicate: only level members and override holders"]
    D --> E["Subscribers without access removed, reason access_lost"]
    D --> F["Webhooks suppressed unless include_restricted"]
    D --> G["Chat posts only to bound internal targets"]
    D --> H["Search, exports and realtime filtered, access_revoked tombstones"]
    C --> I["Event issue.security_level_changed with ctx.security_level_id"]
```

**What the user sees:** a lock badge; people outside the level see "not found"; restricted titles never leak in notifications.

**What the system does:** child objects (comments, attachments, worklogs) inherit the level through event `ctx`; override use writes `security.override_used` for exports and imports; importer fails closed into `imported_unmapped`.

**Touches:** tables `security_levels`, `security_level_members`, `issues`, `issue_subscribers`; events `issue.security_level_changed`, `subscriber.removed`, `security.override_used`, `security_default.set`; permissions `security.level.assign`, `security.level.read`, `security.level.override`, `security.level.manage`; S-10, S-11 (S1), RULE-12, 13 (F19).

---

## 6. Customer admin invites a colleague

```mermaid
sequenceDiagram
    autonumber
    participant CA as Customer admin
    participant API as Customers API
    participant DB as Postgres
    participant M as Mail
    participant U as Colleague
    CA->>API: POST /v1/me/customer/contacts email and role
    API->>API: condition same_customer, domain must be verified for the customer
    API->>API: role customer_user only unless customer_admin_policy allows
    API->>DB: contact row, invitation, SetMemberCustomer on accept
    API->>DB: seat check on activation
    API->>M: invitation mail
    U->>API: redeem invitation
    API->>DB: membership active, role_assignment customer scope
    API-->>U: portal access limited to organisation
```

**What the user sees:** an invite form in the portal that rejects addresses outside the organisation's verified domains.

**What the system does:** one organisation per contact (`lower(email)` unique, advisory lock), stub contacts link to existing stubs, domain join rules in `approval` mode list pending members for customer admins and staff.

**Touches:** tables `customer_contacts`, `invitations`, `workspace_members`, `role_assignments`, `customer_domains`, `domain_join_rules`; events `customer.contact_added`, `invitation.created|accepted`, `member.joined` (`customer_invite`), `seat.changed`; permissions `customer.org.member.manage`, `member.invite.customer`; RULE-10..18 (F14), RULE-38 (F02).

---

## 7. Cross-company grants between organisations

```mermaid
flowchart TD
    A["Workspace in cross_company mode, organizations.grants.enabled true"] --> B["Org admin of grantor creates organization_grant"]
    B --> C{"Entitlement cross_company, scope owned by grantor, not self, expiry within limit"}
    C -- fail --> X["402 or 403 or 422"]
    C -- pass --> D["organization_grants row: scope issue, team or project, level, expires_at"]
    D --> E["authzcache arrays of granted ids per grantee org"]
    E --> F["Members of grantee org see scope at level"]
    F --> G["Expiry evaluated at use, job warns 7 days before and at expiry"]
    G --> H["organization_grant.expired"]
```

**What the user sees:** members of company B see the team or project company A shared with them, at view, comment or edit level; admin sees expiry warnings.

**What the system does:** issue grants do not imply sub-issues; snapshot falls back to an `EXISTS` query beyond 5,000 ids per organisation; deleting an organisation or switching mode back to single company revokes grants.

**Touches:** tables `organization_grants`, `organizations`; events `organization_grant.created|updated|revoked|expired`, `organization.linked|unlinked`, `authz.invalidated`; permissions `organization.manage`, `organization.read`; RULE-70..72 (F02).
