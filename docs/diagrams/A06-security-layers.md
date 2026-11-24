# A06 Security layers

Defence in depth for every request: **token -> realm -> account state -> membership -> authz -> RLS -> visibility predicate**. Visibility is part of the SQL (ADR-008), never post-filtered, so counts, pages and search cannot leak.
Sources: ADR-006, ADR-008, `data-model/01-identity-access.md` (4.2, 4.4, 4.5, 4.6, patches P1-P4), S1 security levels, F25 7.11.

## 1. Layer stack

```mermaid
flowchart TB
  req["Incoming request"]
  t["1 Token<br/>JWT verify via JWKS, API key hash, OAuth token,<br/>view-as token, render token"]
  r["2 Realm<br/>auth.resolve_realm(iss, aud, hint)<br/>provider allowed per member type, 2FA claim, SSO required, IP allow-list, session age"]
  m["3 Membership<br/>workspace_members active, not expired,<br/>users.status active, JIT provisioning"]
  a["3.5 Account-state gate<br/>banned scope -> 403 account_banned<br/>unless readonly_exception covers it"]
  z["4 Authz.Can / Plan<br/>entitlement, member-type ceiling,<br/>credential scopes, roles + scopes, deny wins, conditions"]
  rls["5 Postgres RLS<br/>workspace_id = app.workspace_id<br/>FORCE ROW LEVEL SECURITY, fails closed"]
  v["6 Visibility predicate in SQL<br/>L1 teams, L1b security level, L1c org + grants,<br/>L2 member type, L3 permission plan"]
  p["7 Projection<br/>field.key.view, customer_visible fields,<br/>comment visibility internal or external"]
  aud["8 Audit<br/>denied sensitive actions, overrides, view-as, exports"]

  req --> t --> r --> m --> a --> z --> rls --> v --> p
  z -.-> aud
  v -.-> aud
```

## 2. Authentication and provisioning (steps 1-3)

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant G as Authorizer / api middleware
  participant DB as Postgres (draqen_auth role)
  participant S as Authz snapshot cache
  C->>G: Authorization bearer + X-Draqen-Workspace
  G->>G: extract iss, aud, sub, verify signature (cached JWKS)
  G->>DB: auth.resolve_realm(iss, aud, hint)
  DB-->>G: realm (firebase, oidc, saml, local, magic_link)
  G->>DB: auth_identities (provider, issuer, subject)
  alt identity missing
    G->>DB: match user by verified email, attach identity
  end
  G->>DB: workspace_members (workspace, user)
  alt no membership
    G->>DB: pending invitation or domain_join_rules or placeholder claim
    DB-->>G: created, else 403 no_membership
  end
  G->>G: member type = realm type, allowed_providers, 2FA claim, sso_required, ip_allowlist, session max age
  G->>DB: user_sessions upsert and revocation check
  G->>DB: app.set_context(ws, user, member_type, actor_type)
  G->>S: load snapshot (workspace, authz_version)
  S-->>G: roles, assignments, groups, teams, closure
  G-->>C: continue to handler
```

## 3. Authz decision (`authz.Can`)

```mermaid
flowchart TB
  s["authz.Can(actor, atom, resource)"] --> g1{"Gate: member active,<br/>user active, workspace active?"}
  g1 -->|"no"| d1["deny user_suspended / workspace_suspended"]
  g1 -->|"yes"| ban{"Account state banned<br/>for the resource scope?"}
  ban -->|"yes, no exception"| d2["deny account_banned"]
  ban -->|"read-only exception, write atom"| d2
  ban -->|"ok"| ent{"Plan entitlement<br/>for atom?"}
  ent -->|"no"| d3["deny entitlement_required (402)"]
  ent -->|"yes"| ceil{"member_type in<br/>atom allowed_member_types?"}
  ceil -->|"no"| d4["deny member_type_ceiling<br/>(never overridable)"]
  ceil -->|"yes"| cred{"Credential scope covers atom?<br/>api key, OAuth, view-as read only"}
  cred -->|"no"| d5["deny scope"]
  cred -->|"yes"| col["Collect assignments:<br/>base role + role_assignments<br/>+ groups + active elevations<br/>clamp by access_level and issue_shares.level"]
  col --> deny{"Any matching deny cell?"}
  deny -->|"yes"| d6["deny explicit_deny (deny wins)"]
  deny -->|"no"| allow{"Any matching allow cell?<br/>scope + condition own_only, same_customer, status_category"}
  allow -->|"yes"| ok["allow"]
  allow -->|"no"| open{"Open-by-default family?<br/>field.key view/edit, transitions via ACL"}
  open -->|"yes"| ok
  open -->|"no"| d7["deny no_grant"]
  ok --> post["Postfix layers can only restrict:<br/>field_configs customer flags, transition gates"]
```

## 4. Visibility predicate composition for list and get queries

All layers are ANDed. A layer is omitted when trivially true (common Owner, Admin, Developer case). A non-visible single-resource GET answers 404, not 403.

```mermaid
flowchart TB
  q["SELECT ... FROM issues i"]
  q --> l0["L0 tenant<br/>i.workspace_id = ws AND deleted_at IS NULL<br/>(also RLS)"]
  l0 --> l1["L1 team visibility<br/>i.team_id in visible_team_ids<br/>public teams + member teams + assignments via team_closure"]
  l1 --> l1b["L1b security level<br/>security_level_id IS NULL OR member of security_level_members<br/>(user, group, role, dynamic reporter / assignees / customer admins)<br/>OR level_override"]
  l1b --> l1c["L1c organisation separation (cross_company only)<br/>own organisation OR shared team<br/>OR organization_grants branch"]
  l1c --> l2{"L2 member type"}
  l2 -->|"internal"| l3
  l2 -->|"customer"| cv["Customer visibility<br/>(section 5)"]
  l2 -->|"guest"| gv["Guest: mode own,<br/>share branch only"]
  cv --> l3
  gv --> l3
  l3["L3 permission plan for issue.read<br/>NOT(deny cells) AND (allow cells)<br/>scope + condition predicates"]
  l3 --> out["Keyset page, counts, board columns,<br/>search candidates, exports use the same fragment"]
```

Safety valves: more than 24 clauses or any `ANY(set)` over 500 ids switches to a temp-table join (`_vis`). The plan is memoised per `(workspace, user, authz_version, atom)`.

## 5. Customer visibility decision (L2, customer)

Precedence (S7): **hide label > explicit share > customer_shared AND mode AND filter**.

```mermaid
flowchart TB
  i["Issue i, customer member u<br/>params: cust, mode org|own, hide_ids, visibility_filter"]
  i --> a{"i not deleted, not archived,<br/>same workspace?"}
  a -->|"no"| n["Not visible"]
  a -->|"yes"| b{"Issue has hide label<br/>or a child of it?"}
  b -->|"yes"| n
  b -->|"no"| c{"Active issue_shares row<br/>for user or customer?<br/>not revoked, not expired"}
  c -->|"yes"| v["Visible<br/>(also if visibility = internal)"]
  c -->|"no"| d{"i.visibility = customer_shared?"}
  d -->|"no"| n
  d -->|"yes"| e{"mode = org and customer_id = cust<br/>OR mode = own and reporter_id = u"}
  e -->|"no"| n
  e -->|"yes"| f{"customers.visibility_filter<br/>compiled by search module matches?"}
  f -->|"yes"| v
  f -->|"no"| n
  v --> g{"Security level L1b<br/>also satisfied?"}
  g -->|"no (shares do not bypass levels)"| n
  g -->|"yes"| show["Visible: only customer_visible fields,<br/>comments with visibility external,<br/>customer-visible worklogs"]
```

## 6. Issue security levels, override, organisation grants

```mermaid
flowchart LR
  subgraph lvl["Security levels (S1, Plus+)"]
    sl["security_levels"] --> slm["security_level_members<br/>user, group, role, dynamic"]
    sl --> sdr["security_default_rules<br/>by team, issue type, project"]
    sl --> iss["issues.security_level_id"]
  end

  ov{"Actor holds security.level.override<br/>AND setting security.admins_see_all?"}
  ov -->|"yes: Owner and Admin by default"| use["Admitted via override<br/>audit security.override_used<br/>1 row per issue (as built, batch 4; was 1 per actor, level, 5 min)"]
  ov -->|"no"| mem{"Member of level?"}
  mem -->|"yes"| see["Visible"]
  mem -->|"no"| hid["404 on key lookup<br/>hidden_count only in dashboards"]

  subgraph grants["Organisation grants (cross_company, Enterprise)"]
    og["organization_grants<br/>grantor, grantee, scope issue/team/project,<br/>level view or comment, expires_at max 365 d"]
    og --> br["Adds an OR branch to L1c only<br/>not transitive, no internal data,<br/>L1 L1b L2 still apply"]
  end

  lvl --> ov
```

## 7. View-as, elevation, ban lock

```mermaid
flowchart TB
  subgraph viewas["View as (view_as_sessions)"]
    va1["Admin with view_as.use starts session<br/>target user, or role + optional customer"] --> va2["Token: read only, act_as, view_as_session_id, short TTL"]
    va2 --> va3["Effective view = INTERSECTION of target permissions and admin permissions<br/>incl. security level layer"]
    va3 --> va4["All writes rejected<br/>blocked_write_count++, audited"]
  end

  subgraph elev["Elevation (elevations)"]
    e1["Eligible user requests role<br/>with reason"] --> e2["pending"]
    e2 -->|"approver with elevation.grant<br/>(no self approval)"| e3["active<br/>role_assignments source elevation"]
    e2 -->|"deny"| e5["denied"]
    e3 -->|"expires_at or revoke"| e4["ended, assignment reverted,<br/>admins notified"]
  end

  subgraph ban["Ban lock (workspace_account_state)"]
    b1["Authorizer: base state banned?"] -->|"yes"| b2{"readonly_exception covers<br/>workspace, team or project?"}
    b2 -->|"no"| b3["403 account_banned<br/>data_extraction_prohibited flag"]
    b2 -->|"yes"| b4["Only read, view, list atoms pass<br/>export and import stay denied<br/>unless allow_export"]
    b1 -->|"no"| b5["Continue to authz.Can"]
  end
```

## 8. Where each control lives

| Control | Enforced by | Fails how |
|---|---|---|
| Tenant isolation | RLS on every `workspace_id` table, composite FKs `(workspace_id, x_id)` | Missing `app.workspace_id` raises, fail closed |
| Member-type ceiling | `authz.Can` step 3 plus atom metadata | `member_type_ceiling`; no grant, key or elevation can override |
| Customer visibility | L2 predicate plus RESTRICTIVE RLS defence in depth (recommended) | 404 |
| Issue security levels | L1b fragment `security.sql_fragment` on every issue-bearing query | 404, no existence leak |
| Instance super admin | `instance_auth_realms`, `draqen_instance` role, no tenant atoms | Separate realm, MFA required |
| DB roles | `draqen_app` (RLS), `draqen_auth` (BYPASSRLS, `auth.*` only), `draqen_system`, `draqen_migrate`, `draqen_reporting` | Least privilege per Lambda |
| Authz cache | Snapshot per `(workspace, authz_version)`; `trg_bump_authz_version` on role, assignment, grant, state changes | Revocation within seconds; SSE `access_revoke` |

## Legend

| Item | Meaning |
|---|---|
| Rectangle | Processing step |
| Diamond | Decision |
| Dotted arrow | Audit side effect |
| `L0..L3` | Predicate layers from `01-identity-access.md` 4.4 |
